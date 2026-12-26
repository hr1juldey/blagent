"""The harness brain. A state machine picks ONE small question at a time; each question is a
self-contained card (+ one image crop if eyes are needed). No chat history exists, so a context
reset loses nothing: all memory is project.json on disk."""
import json, os
from blagent.smith.camera import calibrate
from blagent.smith.parts import PARTS

MAX_CARD = 2400          # characters (~600 tokens). Enforced.
ATTACH_REL = ('stands_in', 'hangs_from', 'leans_on', 'rests_on', 'in_front_of')   # R5: typed relations beside "on"
ATTACH_READ = ('stands_in', 'hangs_from', 'leans_on')                             # the solver reads these like "on"
APPROVE_MIN_CONF = 0.55  # `run --approve` stops before the build on an item whose identity confidence (conf) is under this

# knowledge that appears ONLY when its trigger happens
HINTS = {
    'calibrate': 'Pick straight edges that in the real world run away from the camera: where floor meets a '
                 'side wall, a step edge, a shelf edge. One on the left half and one on the right half.',
    'room': 'Rows grow downwards. A point further away on the floor has a SMALLER row number. If an object '
            'hides the floor line, follow the line from a visible part. '
            'If the top of the picture shows sky, answer ceiling: none. Name the wall\'s OWN surface under anything '
            'hanging on it: plaster, concrete, wallpaper or wood. A cloth, a curtain or a sari covering a wall is an '
            'object (name it in the inventory), never the wall\'s material.',
    'inventory': 'Name separate physical things. Skip floor, walls and ceiling. A row of different cloths '
                 'is several items. A cloth or a sari covering a wall is an item of kind cloth, not the wall. '
                 'Shoes close together are ONE item of kind shoes.',
    'block': '', 'cloth': 'top_left and top_right lie on the rope. One cloth per colour.',
    'cabinet': 'The box is the whole cabinet, its open door included. inset is the cavity you can see into (the dark '
               'recess with the equipment), not the door leaf standing open in front of it.',
    'bag': 'contents = how many separate things you can make out through the film (jars, packets); 0 if none is distinct.',
    'rod': 'Use 3 points only if it sags or bends.',
    'stairs': 'Box only the lowest vertical face, not the whole staircase.',
    'floor': 'An item on the floor is placed by the BOTTOM of its box: put it exactly where it touches. If '
             'the bottom is hidden, use "on": "<id of the thing beside it>".',
    'BUILD_FAILED': 'A row at or above the horizon cannot rest on the floor: change "on" to a wall or item.',
    'HIDDEN': 'Something nearer covers it: re-anchor "on" (the solver moves it in depth itself; no metres needed).',
    'MISMATCH': 'Re-point the pixels carefully. If it hangs or sits on something, "on" must not be floor.',
    # the geometry gate's codes (gates.py, report only until the recovery loop wires them; next_card reads
    # HINTS[f['code']] for a fix card, so a code without a line is a KeyError)
    'PENETRATES': 'It overlaps something solid: a wall, a step or another item. Re-point the box so it stands clear, '
                  'or re-anchor "on" (the solver chooses the depth; no metres needed).',
    'OUTSIDE_ROOM': 'It lies beyond a wall or the ceiling. Re-anchor "on" or re-point it inside the room.',
    'FLOATING': 'Its bottom is above what it rests on. Put the box bottom exactly where it touches; if it stands '
                'on something unlisted, set "on" to that thing or ask the human.',
    # the placement solver's findings (R2, place.py): report-only rows the recovery loop (R5) routes through here
    'NO_FIT': 'No depth, thickness or protrusion lets it stand where you pointed without entering a wall, a step or '
              'another item. Re-point its box (the bottom edge where it touches), or name what it stands on in "on".',
    'NO_SUPPORT': 'Its bottom row matches no floor or stair tread within 8 px. Put the box bottom exactly on the '
                  'edge it touches, or set "on" to the thing it rests on.',
    'BLOCKED_BY': 'It rests on an item that could not be placed. Fix that item first (its own finding); this one is '
                  'placed once its support is.',
    'SHIMMED': 'It stands this high above the floor with nothing named under it. Is it standing on something (a '
               'brick, a stand)? If so, add that thing and set "on" to it; else re-point the bottom edge.',
    'AMBIGUOUS': 'Two surfaces could carry it equally well (the floor and a step, or two steps). Look again and put '
                 'the bottom edge on the one it really touches, or set "on".',
    # R5 (recover.py): the re-anchor rule's default; a declared attachment touches its solid within 2 cm
    'ANCHORED': 'Its anchor was wrong (it lay beyond the wall it was said to hang on), so the harness anchored it to '
                'the nearest wall plane its box touches. If you know the wall and depth it really hangs at, answer '
                'them; else leave it.',
    'WALL_MUST_MOVE': 'The photo\'s wall lines (or several items) need this wall further out than you placed it. '
                      'Re-point where the wall meets the floor, following the line in from a visible part, clear of '
                      'the objects in front of it.',
    'FLIGHT_OVERRUNS': 'The built flight crosses a wall past where its steps were pointed. Re-point the first step '
                       'box and the top step (or the landing row): the flight must end where it was pointed.',
    'WRONG_RUN': 'The flight was built at a going that disagrees with what you pointed at. Re-point the first step '
                 'box and the top step (or the landing row) so the steps between them measure the going.',
    # the side wall silhouette (R3, silhouette.py): cls 'room', item = the surface; a confident move is applied to
    # the room for one build, everything else comes back as a question or a re-ask (the re-ask with the occluding
    # boxes SHADED on the crop is a later task: today the hint is text only)
    'WALL_UNCLEAR': 'This wall\'s floor and ceiling lines disagree in the photo (tile joints or beams parallel to the '
                    'junction make false peaks). Look again and re-point where the wall meets the floor, or ask the human.',
    'OCCLUDED_CLICK': 'The point you gave for this wall lies inside an item\'s box (the finding names it), so the '
                      'wall\'s floor line is hidden there. Follow the line in from a visible part and re-point the wall '
                      'clear of that item.',
    'BLOCKED_BY_WALL': 'This wall alone stops an item the solver could not place. Re-point where the wall meets the '
                       'floor, or tell us if the wall has an opening or a recess there (a later card asks).',
    # the room's features (R4, features.py): the room card rejects a bad one with its fix message; a build lists the
    # broken rules as cls 'room' rows (the recovery loop, R5, routes them through here)
    'OPENING_INVALID': 'An opening is a box [u0,v0,u1,v1] on ONE wall (back_wall, left_wall or right_wall), at least '
                       '0.3 x 0.3 m on that wall, not overlapping another opening, its recess 0.1 to 3 m deep. '
                       'Re-point its four edges where the dark region meets the wall, or drop it.',
    'LANDING_INVALID': 'The landing is the flight\'s top: point at the row of the top step\'s front edge. Its height '
                       'must match steps x rise within 0.10 m; else re-point the stairs box or the landing row.',
    'FLANK_NEEDS_OPENING': 'The stairs pass through the back wall: it needs an opening over the flight (from the open '
                           'flank to the right wall, floor to ceiling). Add it to "features" as an opening on back_wall.',
    'DOOR_NEEDS_OPENING': 'A door is a leaf inside an opening: add the opening to "features" first, then the door with '
                          '"in" set to the opening\'s index.',
    'ITEM_OUTSIDE_ROOM': 'This floor item stands through a side wall as pointed: re-point its box (the bottom edge '
                         'where it touches the floor), or give that wall an opening it stands in.',
    'ALCOVE_UNCLEAR': 'The back wall left of the stairs may have an opening or a recess (a window, an alcove) that the '
                      'photo does not settle. If there is one, add it to "features" as an opening with its box; '
                      'else reply "none".',
    'ANCHOR_CYCLE': 'These items anchor to one another in a cycle. Keep one anchor and change the others to valid supports.',
    'REANCHORED': 'The item was moved to the wall its box touches. Confirm or correct its anchor.',
    'DEFAULT': 'Review the finding and correct the item, its support, or its attachment. If unclear, ask the human.',
}


class Project:
    def __init__(s, root):
        s.root = root
        s.path = os.path.join(root, 'project.json')
        s.d = json.load(open(s.path))

    @classmethod
    def new(cls, root, photo):
        from PIL import Image
        os.makedirs(root, exist_ok=True)
        w, h = Image.open(photo).size
        d = dict(photo=os.path.abspath(photo), w=w, h=h, spec=dict(camera=None, room=None, items=[]),
                 todo=[], tile=0, fixes={}, questions=[], retries=0, done=False, log=[])
        json.dump(d, open(os.path.join(root, 'project.json'), 'w'))
        return cls(root)

    def save(s):
        tmp = s.path + '.tmp'
        json.dump(s.d, open(tmp, 'w'), indent=1)
        os.replace(tmp, s.path)

    @property
    def spec(s):
        return s.d['spec']


def crop(p, box, name):
    """zoomed crop with a labelled grid in ORIGINAL pixel coordinates, so weak vision can read them"""
    from PIL import Image, ImageDraw
    im = Image.open(p.d['photo']).convert('RGB')
    u0, v0, u1, v1 = [int(x) for x in box]
    # keep at least a 4 px window inside the photo so an out-of-bounds crop never has 0 width/height
    u0 = max(0, min(max(0, im.width - 4), u0))
    u1 = min(im.width, max(u0 + min(4, im.width), u1))
    v0 = max(0, min(max(0, im.height - 4), v0))
    v1 = min(im.height, max(v0 + min(4, im.height), v1))
    c = im.crop((u0, v0, u1, v1))
    k = 896 / max(c.size)
    c = c.resize((max(1, int(c.width * k)), max(1, int(c.height * k))), Image.LANCZOS)
    d = ImageDraw.Draw(c)
    step = 50 if max(u1 - u0, v1 - v0) > 350 else 25
    for u in range((u0 // step + 1) * step, u1, step):
        x = (u - u0) * k
        d.line([(x, 0), (x, c.height)], fill=(255, 255, 0), width=1)
        d.text((x + 2, 2), str(u), fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0))
    for v in range((v0 // step + 1) * step, v1, step):
        y = (v - v0) * k
        d.line([(0, y), (c.width, y)], fill=(0, 255, 255), width=1)
        d.text((2, y + 2), str(v), fill=(0, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    path = os.path.join(p.root, name + '.jpg')
    c.save(path, quality=90)
    return path


def tiles(p):
    w, h = p.d['w'], p.d['h']          # 2 columns x 3 rows, overlapping
    return [[x * w / 2 - 40, y * h / 3 - 40, (x + 1) * w / 2 + 40, (y + 1) * h / 3 + 40]
            for y in range(3) for x in range(2)]


GRID = 'Grid labels are pixel coordinates of the FULL photo (yellow = column u, cyan = row v).'

SAY = ('TASK: turn the request into edits of the scene items.\nITEMS: {items}\nREQUEST: {text}\n'
       'Ops: {{"op":"move","id":i,"dx_px":n,"dy_px":n}} (right/down positive), {{"op":"scale","id":i,"factor":f}}, '
       '{{"op":"color","id":i,"rgb":[r,g,b] 0-1}}, {{"op":"material","id":i,"name":m}} with m in {mats}, '
       '{{"op":"nearer","id":i,"metres":f}}, {{"op":"delete","id":i}}.\n'
       'Reply: {{"ops":[...]}} or {{"ask_human":"..."}}')     # the `say` card (__main__.say; the benchmark's, F4)


def card(step, task, schema, image=None, hint=''):
    def compose(task_text, schema_text, note):
        return f'TASK: {task_text}\n' + (f'NOTE: {note}\n' if note else '') + (GRID + '\n' if image else '') + \
               f'Reply with ONE JSON object shaped like: {schema_text}\n' \
               'If you cannot tell, reply {"ask_human": "<short question>"}.'
    text = compose(task, schema, hint)
    if len(text) > MAX_CARD:
        text = compose(task, schema, '')                  # drop optional hint before losing task/schema
    if len(text) > MAX_CARD:
        fixed = len(compose('', schema, ''))
        if fixed > MAX_CARD:
            schema = '{}'
            fixed = len(compose('', schema, ''))
        room = max(MAX_CARD - fixed, 0)
        task = task[:room]
        text = compose(task, schema, '')
    if len(text) > MAX_CARD:                              # guarantee the wire limit, including pathological schemas
        text = text[:MAX_CARD]
    return dict(step=step, text=text, image=image)


def next_card(p):
    d, spec = p.d, p.spec
    full = [0, 0, d['w'], d['h']]
    if d['questions']:
        q = d['questions'][0]
        return dict(step='human', text=f'QUESTION FOR THE HUMAN: {q["q"]}', image=None)
    if spec['camera'] is None:
        return card('calibrate', 'Give 2 to 4 long edges that recede into the distance.',
                    '{"lines": [[u1,v1,u2,v2], ...]}', crop(p, full, 'q_calibrate'), HINTS['calibrate'])
    if spec['room'] is None:
        return card('room', 'Describe the room shell. back_floor_row: row where the far wall meets the floor. '
                    'left_wall / right_wall: one point [u,v] where that side wall meets the floor (null if that wall '
                    'is out of frame: it is then placed at the edge of the room). ceiling: [row of the front edge of '
                    'the ceiling, floor row directly below that edge], or the string "none" if there is no ceiling '
                    '(open sky). wall_material: what the walls THEMSELVES are made of, the surface under anything '
                    'hanging on them; a cloth, a curtain or a sari covering a wall is an object (name it in the '
                    'inventory), never the wall\'s material. '
                    f'Horizon row is {spec["camera"]["vy"]:.0f}. '
                    'features (optional, a list): an opening in a wall (a window, an alcove, a doorway) as '
                    '{"type":"opening","wall":"back_wall","box":[u0,v0,u1,v1]} with the box on that wall; a door as '
                    '{"type":"door","wall":"back_wall","in":<index of its opening>}; a landing as '
                    '{"type":"landing","row":v}; a slab or a post built into the wall (a shelf cast into it, a '
                    'pilaster) as {"type":"ledge","wall":"back_wall","box":[u0,v0,u1,v1]} or {"type":"post",...}; a '
                    'window with its shutter as {"type":"window","wall":"right_wall","box":[u0,v0,u1,v1],"in":<opening index, optional>}.',
                    '{"back_floor_row": v, "left_wall": [u,v], "right_wall": [u,v], "ceiling": [v,v] or "none", '
                    f'"wall_material": "one of: {", ".join(wall_menu())}", "features": []}}',
                    crop(p, full, 'q_room'), HINTS['room'])
    T = tiles(p)
    if d['tile'] < len(T):
        x0, y0, x1, y1 = T[d['tile']]                # only what is in view, so the card stays small
        have = ', '.join([i['id'] for i in d['todo'] if x0 <= i['about'][0] <= x1 and
                          y0 <= i['about'][1] <= y1][-20:]) or 'none'
        menu = '; '.join(f'{k} = {v["help"]}' for k, v in PARTS.items())
        return card('inventory', f'Part {d["tile"] + 1} of {len(T)} of the photo. Each accepted reply moves to the '
                    f'next part. List objects in this crop not already listed (empty list if none). Listed: {have}.\n'
                    f'KINDS: {menu}',
                    '{"objects": [{"id": "blue_drum", "kind": "barrel", "about": [u,v]}]}',
                    crop(p, T[d['tile']], f'card_part{d["tile"] + 1}'), HINTS['inventory'])
    for t in d['todo']:
        if not any(i['id'] == t['id'] for i in spec['items']):
            return locate_card(p, t)
    for fid, f in d['fixes'].items():
        if f['pending']:
            it = next(i for i in spec['items'] if i['id'] == fid)
            u, v = f['about']
            return card('fix', f'Item {json.dumps(it)} is wrong. {f["msg"]}. Send the corrected item, or '
                        '{"drop": true} to delete it.', 'the same object with corrected values',
                        crop(p, [u - 170, v - 170, u + 170, v + 170], 'q_fix_' + fid),
                        HINTS.get(f['code'], HINTS['DEFAULT']))
    return dict(step='build', text='All questions answered. Run: build', image=None)


def locate_parts(t, note='', others=()):
    """the locate card's words: (step, task, schema, hint, crop box) for item t. locate_card adds the crop; the
    benchmark (F4) builds a text-only card from the same words. note: a line the harness puts first in the NOTE
    when a trigger fires (a known plane, a crop the vision cannot read); next_card passes none"""
    k = PARTS[t['kind']]
    u, v = t['about']
    R = 300 if k['place'] in ('stairs', 'line') else 190
    fields = dict(k['needs'], **k['opts'])
    fields['conf'] = '0..1: how sure you are it is this kind'          # the approval pause reads it (R2)
    anchors = ['floor', 'left_wall', 'right_wall', 'back_wall'] + list(others)[-12:]
    task = (f'Point at "{t["id"]}" (a {t["kind"]}) near ({u},{v}). Fields: ' +
            '; '.join(f'{a} = {b}' for a, b in fields.items()) +
            f'. "on" = what it rests on, hangs in front of or leans against, one of {anchors}.')
    example = {a: '...' for a in fields}
    example['on'] = 'floor'
    return ('locate:' + t['id'], task, json.dumps(example),
            ' '.join(x for x in (note, HINTS.get(t['kind'], ''), HINTS['floor']) if x), [u - R, v - R, u + R, v + R])


def locate_card(p, t, note=''):
    step, task, schema, hint, box = locate_parts(t, note, [i['id'] for i in p.spec['items']])
    return card(step, task, schema, crop(p, box, 'q_' + t['id']), hint)


# ---------------------------------------------------------------- validation
def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def id_ok(i):
    """an id names a thing: a string with at least one letter or digit. '', None, '*' and '_' are no name (the inventory
    maps every other character to '_', so an id of signs alone became the item '_' and a locate card no backend could
    answer, R4b)"""
    return isinstance(i, str) and any(c.isalnum() for c in i)


def wall_menu():
    """the wall recipes materials.py registers (its part materials, such as cement, stay off it); imported here so steps.py
    needs no bpy until a card is drawn"""
    from blagent.smith.materials import wall_menu
    return wall_menu()


def build_room_dims(cam, room):
    """build.room_dims (the room card in pixels -> metres) for a reply; imported lazily so steps.py stays importable
    without bpy until a room is answered"""
    from blagent.smith.build import room_dims
    return room_dims(cam, room)


def vec(x, n, name):
    if not (isinstance(x, list) and len(x) == n and all(num(a) for a in x)):
        raise ValueError(f'{name} must be a list of {n} numbers')
    return x


def check_item(p, it, kind):
    k, w, h = PARTS[kind], p.d['w'], p.d['h']
    if not id_ok(it.get('id')):          # R4b: an empty or '_' id is rejected where the reply lands, with a reason
        raise ValueError('id must be a short name')
    for f in k['needs']:
        if f not in it:
            raise ValueError(f'missing field "{f}"')
    for f in ('box', 'first_step_box'):
        if f in k['needs']:
            b = vec(it[f], 4, f)
            if not (b[0] < b[2] and b[1] < b[3]):
                raise ValueError(f'{f} must be [left,top,right,bottom] with left<right and top<bottom')
            if b[2] < 0 or b[0] > w or b[3] < 0 or b[1] > h:
                raise ValueError(f'{f} is outside the {w}x{h} photo')
    for f in ('top_left', 'top_right'):
        if f in k['needs']:
            vec(it[f], 2, f)
    if 'points' in k['needs']:
        if not 2 <= len(it['points']) <= 3:
            raise ValueError('points needs 2 or 3 entries')
        for q in it['points']:
            vec(q, 2, 'point')
    for f in ('thick', 'bottom', 'steps'):
        if f in k['needs'] and not (num(it[f]) and 0 < it[f] < max(w, h)):
            raise ValueError(f'{f} must be a positive number')
    on = it.get('on', 'floor')
    if on not in ['floor', 'left_wall', 'right_wall', 'back_wall'] + [i['id'] for i in p.spec['items']]:
        raise ValueError(f'"on": {on!r} is not a known anchor')
    if 'conf' in it and not (num(it['conf']) and 0 <= it['conf'] <= 1):
        raise ValueError('conf must be a number 0..1: how sure you are of the kind')
    known = [i['id'] for i in p.spec['items'] if i['id'] != it.get('id')] + ['floor', 'ceiling', 'left_wall', 'right_wall',
                                                                          'back_wall', 'front_wall']
    if 'attached' in it:                               # one target is a string (R5); several are a list (26 Dec 2026: a cloth
        tgts = it['attached'] if isinstance(it['attached'], list) else [it['attached']]   # hangs from its line and dips
        if not tgts or [t for t in tgts if t not in known]:                                # into what stands under it)
            raise ValueError(f'"attached": {it["attached"]!r} is not an item id (the solid this one touches within 2 cm)')
    if 'attach' in it:                               # R5: typed relations, read by the solver as it reads "on"
        if not isinstance(it['attach'], list):
            raise ValueError('attach must be a list of {"rel": ..., "target": id}')
        for a in it['attach']:
            if not (isinstance(a, dict) and a.get('rel') in ATTACH_REL and a.get('target') in known):
                raise ValueError(f'attach entries are {ATTACH_REL} with "target" an item id, got {a!r}')
            it.setdefault('attach_notes', []).append(f'{a["rel"]} {a["target"]}: read like "on"') if a['rel'] in ATTACH_READ \
                else it.setdefault('attach_notes', []).append(f'{a["rel"]} {a["target"]}: accepted, not used yet')


def answer(p, step, a):
    """apply one reply. Raises ValueError with a message the model can act on."""
    d, spec = p.d, p.spec
    if not isinstance(a, dict):
        raise ValueError('reply must be a JSON object')
    if 'ask_human' in a:
        d['questions'].append(dict(step=step, q=str(a['ask_human'])[:300]))
        return p.save()
    if step == 'calibrate':
        if not isinstance(a.get('lines'), list) or len(a['lines']) < 2:
            raise ValueError('need "lines" with at least 2 entries')
        cam = calibrate(d['w'], d['h'], [vec(l, 4, 'line') for l in a['lines']],
                        a.get('fov', 56), a.get('camera_height', 1.35))
        spec['camera'] = cam.dict()
    elif step == 'room':
        vy = spec['camera']['vy']
        if not (num(a.get('back_floor_row')) and a['back_floor_row'] > vy + 5):
            raise ValueError(f'back_floor_row must be below the horizon row {vy:.0f}')
        for s in ('left_wall', 'right_wall'):
            if a.get(s):
                if vec(a[s], 2, s)[1] <= vy + 5:
                    raise ValueError(f'{s} point must be on the floor (row > {vy:.0f})')
        if a.get('left_wall') and a.get('right_wall') and a['left_wall'][0] >= a['right_wall'][0]:
            raise ValueError('left_wall must be left of right_wall')
        c = a.get('ceiling')                     # never null by omission: an unasked ceiling left rooms open
        if c is None:
            raise ValueError('ceiling is required: [row above horizon, floor row below horizon] or "none" for open sky')
        if c != 'none':
            v, row = vec(c, 2, 'ceiling')
            if not (v < vy < row):
                raise ValueError('ceiling = [row above horizon, floor row below horizon] or "none"')
        if a.get('wall_material') is not None and a['wall_material'] not in wall_menu():
            raise ValueError(f'wall_material {a["wall_material"]!r} is unknown; use one of {wall_menu()}')
        feats = a.get('features')
        if feats is None:
            feats = a['features'] = []              # R4: the room's features, optional (default none)
        if not isinstance(feats, list):
            raise ValueError('features must be a list (empty when the room has no opening, landing or door)')
        from blagent.smith import features
        from blagent.smith.camera import Camera
        cam = Camera(**spec['camera'])
        rules = features.validate(cam, build_room_dims(cam, a), feats, (), None, defer=True)
        if rules:
            raise ValueError(rules[0]['msg'])
        spec['room'] = a
    elif step == 'inventory':
        new = []
        for o in a.get('objects', []):
            if o.get('kind') not in PARTS:
                raise ValueError(f'unknown kind {o.get("kind")!r}; use one of {list(PARTS)}')
            vec(o.get('about'), 2, 'about')
            if not (0 <= o['about'][0] < d['w'] and 0 <= o['about'][1] < d['h']):
                raise ValueError(f'about {o["about"]} is outside the {d["w"]}x{d["h"]} photo')
            base = ''.join(c if c.isalnum() else '_' for c in str(o.get('id') or o['kind']))[:30]
            if not id_ok(base):           # R4b: an id of signs alone ('*') became the item '_'; reject it at its card
                raise ValueError('id must be a short name')
            # duplicates only come from overlapping tiles, so never merge within one reply
            dist = lambda t: abs(t['about'][0] - o['about'][0]) + abs(t['about'][1] - o['about'][1])
            if any(t['kind'] == o['kind'] and dist(t) < (90 if t['id'] == base else 20) for t in d['todo']):
                continue
            i, n = base, 2
            while i in [t['id'] for t in d['todo'] + new] + ['floor', 'ceiling', 'left_wall', 'right_wall', 'back_wall', 'front_wall']:
                i, n = f'{base}_{n}', n + 1
            new.append(dict(id=i, kind=o['kind'], about=o['about']))
        d['todo'] += new
        d['tile'] += 1
    elif step.startswith('locate:'):
        t = next((t for t in d['todo'] if t['id'] == step[7:]), None)
        if t is None:                     # R4b: a bare next() raised StopIteration, whose str is '' (a silent rejection)
            raise ValueError(f'no item {step[7:]!r} is waiting to be pointed at')
        it = dict(a, id=t['id'], kind=t['kind'])
        it.setdefault('conf', 1.0)           # identity confidence; a reply that gives none is sure (R2 approval pause)
        check_item(p, it, t['kind'])
        spec['items'].append(it)
    elif step == 'fix':
        fid, f = next(((k, v) for k, v in d['fixes'].items() if v['pending']), (None, None))
        if f is None:                     # R4b: never a silent StopIteration
            raise ValueError('no item is waiting for a fix')
        i = next(n for n, it in enumerate(spec['items']) if it['id'] == fid)
        if a.get('drop'):
            spec['items'].pop(i)
            for it in spec['items']:
                if it.get('on') == fid:
                    it['on'] = 'floor'
        else:
            it = dict(spec['items'][i], **{k: v for k, v in a.items() if k not in ('id', 'kind')})
            check_item(p, it, it['kind'])
            spec['items'][i] = it
        f['pending'] = False
        d['done'] = False
    else:
        raise ValueError(f'no open step {step!r}')
    p.save()


# ---------------------------------------------------------------- approval (R2)
def needs_approval(p):
    """item ids a `run --approve` must stop on before the build: identity confidence under APPROVE_MIN_CONF (the locate
    reply's conf, 1.0 when it gave none; an id the human approved stays approved) and pending fixes"""
    ok = set(p.d.get('approved', []))
    ids = [it['id'] for it in p.spec['items'] if it.get('conf', 1.0) < APPROVE_MIN_CONF and it['id'] not in ok]
    return ids + [fid for fid, f in p.d['fixes'].items() if f['pending'] and fid not in ids]


def request_approval(p):
    """the pause: queue the question for the human step (so `next` shows it and `human` answers it), save, and return
    the line to print"""
    ids = needs_approval(p)
    p.d['questions'].append(dict(step='build', ids=ids,
                                 q=f'APPROVAL NEEDED: {", ".join(ids)}. Reply to approve them as they are, or '
                                   'correct them (next / answer) and run again.'))
    p.save()
    return f'APPROVAL NEEDED: {", ".join(ids)}'


def ask(p, q):
    """queue one question for the human (R3: the harness's own questions, e.g. silhouette.py's unclear wall): the same
    question (same step and the same extra fields) is queued once, so a rebuild does not repeat it; next_card shows
    it as the 'human' card and human_reply answers it. A question the backend already answered with the SAME evidence
    (recover.py, R5: d['answered'], the text included) is not asked again (Q4: an action is never repeated on the same
    sig); new evidence (another point, other lines) makes it a new question for the human."""
    same = lambda x: x['step'] == q['step'] and all(x.get(k) == v for k, v in dict(q, q=str(q['q'])[:300]).items())
    if any(same(x) for x in p.d.get('answered', [])):
        return
    if not any(x['step'] == q['step'] and all(x.get(k) == v for k, v in q.items() if k != 'q') for x in p.d['questions']):
        p.d['questions'].append(dict(q, q=str(q['q'])[:300]))
        p.save()


def answered(p, q):
    """the backend answered a harness question (R5): it leaves the queue and is not asked again while its evidence is
    unchanged; a later question with other numbers is a new one"""
    same = lambda x: x['step'] == q['step'] and all(x.get(k) == v for k, v in dict(q, q=str(q['q'])[:300]).items())
    p.d['questions'] = [x for x in p.d['questions'] if not (x['step'] == q['step'] and all(x.get(k) == v for k, v in q.items() if k != 'q'))]
    if not any(same(x) for x in p.d.setdefault('answered', [])):
        p.d['answered'].append(dict(q, q=str(q['q'])[:300]))
    p.save()


def human_reply(p, text):
    """the human answers in plain words; the answer is attached to the step that asked. To the approval question it
    approves the listed items (d['approved']), so the next `run --approve` builds"""
    q = p.d['questions'].pop(0)
    p.d.setdefault('notes', {})[q['step']] = f'Human says (to "{q["q"]}"): {text}'
    if q.get('ids'):
        p.d['approved'] = sorted(set(p.d.get('approved', [])) | set(q['ids']))
    p.save()


def with_notes(p, c):
    note = p.d.get('notes', {}).get(c['step'])
    if note:
        c['text'] += '\n' + note
    return c


def after_build(p, report):
    """queue at most 2 repair rounds per broken item, then GIVE UP on it: the item goes to d['gave_up'] (do_build
    prints it; never silent, F6) and stays there while it keeps failing; a build without a finding for it clears it"""
    items = {i['id']: i for i in p.spec['items']}
    gave = {g['id']: g for g in p.d.get('gave_up', []) if g['id'] in {f['id'] for f in report['findings']}}
    for f in report['findings']:
        it = items.get(f['id'])
        if not it:
            continue
        prev = p.d['fixes'].get(f['id'], {'n': 0})
        if prev['n'] >= 2:
            gave[f['id']] = dict(id=f['id'], code=f['code'], msg=f['msg'], rounds=prev['n'])
            continue
        t = next((t for t in p.d['todo'] if t['id'] == f['id']), None)
        p.d['fixes'][f['id']] = dict(pending=True, n=prev['n'] + 1, code=f['code'], msg=f['msg'],
                                     about=t['about'] if t else [p.d['w'] // 2, p.d['h'] // 2])
    p.d['gave_up'] = list(gave.values())
    p.d['done'] = not any(f['pending'] for f in p.d['fixes'].values())
    p.save()
