"""The room's driver (Hermes side). Watches message.json from the Room panel in Blender, resolves the person's words on
the control mesh through the element resolver, applies the placements through the blender-mcp add-on (port 9876), and
answers in say.txt. The words it knows: window, door, post, beam, pier, plank, shingle, cut N by M; a number sets a size."""
import json, os, re, socket, time, pathlib, sys
sys.path.insert(0, '/home/riju279/Documents/code/blagent/src')
import numpy as np
from blagent.smith import elements as E
from blagent.smith import housekeeping as H
ROOM = pathlib.Path(os.environ.get('ROOM', '/home/riju279/Documents/code/blagent/out/room')); ROOM.mkdir(parents=True, exist_ok=True)
CODE = pathlib.Path(__file__).parent            # the snippets and the tree live with the code; ROOM holds only state
mesh = E.ControlMesh.from_parts(json.load(open(ROOM / 'model_parts.json'))['parts'])
KINDS = dict(window=dict(kind='face', size=dict(w=0.8, h=1.0, d=0.12), color='#15110c'), door=dict(kind='face', size=dict(w=0.95, h=2.0, d=0.14), color='#3c302c'),
            post=dict(kind='edge', size=dict(w=0.22, h=2.2, l=0.22), color='#5e524a'), beam=dict(kind='edge', size=dict(w=0.18, h=0.2, l=1.0), color='#5e524a'),
            pier=dict(kind='vertex', size=dict(w=0.5, h=1.2), color='#7d7267'),
            shingle=dict(construction=True), tile=dict(construction=True), plank=dict(construction=True), frame=dict(construction=True), rail=dict(construction=True), walls=dict(construction=True), gable=dict(construction=True), stair=dict(construction=True))
CONSTRUCTIONS = ('shingle', 'tile', 'plank', 'frame', 'rail', 'walls', 'gable', 'stair')
def rt(code, port=9876, timeout=120):
    s = socket.create_connection(('127.0.0.1', port), timeout=timeout); s.sendall(json.dumps(dict(type='execute_code', params=dict(code=code))).encode())
    buf = b''
    while True:
        try: chunk = s.recv(65536)
        except socket.timeout: break
        if not chunk: break
        buf += chunk
        try: return json.loads(buf.decode())
        except json.JSONDecodeError: continue
    s.close(); return json.loads(buf.decode()) if buf else None
def result(r):
    """the last JSON line a call printed (a call may print lines before its result)"""
    txt = ((r or {}).get('result') or {}).get('result') or ''
    for line in reversed([l for l in txt.splitlines() if l.strip()]):
        try: return json.loads(line)
        except json.JSONDecodeError: continue
    return dict(error=str(r)[:200])
def apply(placements, snippets=('apply_snippet.py', 'organize_snippet.py', 'housekeeping_snippet.py')):
    code = ''.join(open(CODE / s).read() + '\n' for s in snippets) + f'\nprint(json.dumps(dict(made=apply_placements({json.dumps(placements)}), filed=organize())))'
    return rt(code)
def _j(x):
    """a value for a call string: the JSON text as a Python literal, parsed inside Blender (so True and None arrive as themselves)"""
    return f'json.loads({json.dumps(x)!r})'
def valley_claims(claims, parts):
    """the valley as a rule: two shingled roof masses whose boxes intersect cut each other (each one's slopes are carved by the other's
    solid; the claims re-claimed with carve). Returns the ids re-claimed."""
    masses = {p['id']: p for p in parts if p.get('asset') in (None, 'mass', 'roof_slab')}
    def box(p):
        a, q = p['at'], p['params']
        if p.get('asset') == 'roof_slab':
            L, S, h = q['length'], q['span'], q['rise']
            if p.get('yaw', 0) == 0: return (a[0] - L / 2, a[1] - S / 2, a[2], a[0] + L / 2, a[1] + S / 2, a[2] + h)
            return (a[0] - S / 2, a[1] - L / 2, a[2], a[0] + S / 2, a[1] + L / 2, a[2] + h)
        w, d, h = q['w'], q['d'], q['h']; return (a[0] - w / 2, a[1] - d / 2, a[2], a[0] + w / 2, a[1] + d / 2, a[2] + h)
    def hit(A, B): return A[0] < B[3] - 1e-6 and B[0] < A[3] - 1e-6 and A[1] < B[4] - 1e-6 and B[1] < A[4] - 1e-6 and A[2] < B[5] - 1e-6 and B[2] < A[5] - 1e-6
    shingled = {}
    for c in claims:
        if c.get('asset') in ('shingle', 'tile') and not c.get('superseded') and c['on'].split('/')[0] in masses: shingled.setdefault(c['on'].split('/')[0], []).append(c)
    done = []
    for m in shingled:
        partners = [n for n in shingled if n != m and hit(box(masses[m]), box(masses[n]))]
        if not partners: continue
        tall = max(partners, key=lambda n: box(masses[n])[5])
        for c in shingled[m]:
            if c.get('carve') == tall: continue
            H.append_claim(ROOM, dict(c, carve=tall)); done.append(c['id'])          # the same id: the last line wins
    return done
def rederive_claims(claims, parts):
    """a construction's frame and sizes come from its block's CURRENT box at every build, never from the numbers frozen at claim time
    (27 Dec: the owner widened the porch deck by hand and its planks kept the old length, crossing the side deck's). Planks and frames from
    the face, shingles from the roof box, the same formulas the builders use. Re-claims what changed; the last line wins."""
    from blagent.smith import elements as E
    mesh = E.ControlMesh.from_parts(parts); masses = {m.name: m for m in mesh.masses.values()}; done = []
    for c in claims:
        if c.get('superseded') or not (c.get('construction') or c.get('shell')): continue
        a, on = c.get('asset'), c.get('on', ''); mass = on.split('/')[0]; new = None
        if c.get('shell') and a in ('walls', 'stair') and mass in masses:      # a shell's box from its block's CURRENT box (it kept claim-time numbers: the ground wall stayed 1.89 m)
            m = masses[mass]; lo, hi = m.lo, m.hi; dx, dy, dz = [float(v) for v in (hi - lo)[:3]]
            if a == 'walls': new = dict(c, inputs=dict(c['inputs'], Cx=round(float((lo[0] + hi[0]) / 2), 4), Cy=round(float((lo[1] + hi[1]) / 2), 4), Cz=round(float((lo[2] + hi[2]) / 2), 4), L=round(dx, 4), D=round(dy, 4), H=round(dz, 4)))
            else: new = dict(c, inputs=dict(c['inputs'], Run=round(dx, 4), Width=round(dy, 4), Rise=round(dz, 4)), lo=[round(float(v), 4) for v in lo], hi=None)
        elif a in ('window', 'door') and c.get('at') and 'u' in c['at']:          # an opening's frame from its (u, v) on the face: x along u, y the normal, z down v
            p = mesh.resolve(c)
            if p.refused: continue
            al, nm = np.array(p.along, float), np.array(p.normal, float); r4 = lambda v: [round(float(x), 4) for x in v]
            new = dict(c, origin=r4(p.position), axes=[r4(al), r4(nm), r4(-np.cross(nm, al))])
        elif a in ('plank', 'frame') and on in mesh.faces:
            f = mesh.face(on); n, tu, tv = f.normal, f.tu, f.tv; r4 = lambda v: [round(float(x), 4) for x in v]
            size = {'W': round(float(f.height), 3)} if a == 'plank' else {'H': round(float(f.height), 3)}
            new = dict(c, origin=r4(f.centre), axes=[r4(tu), r4(n), r4(-tv)], inputs=dict(c['inputs'], L=round(float(f.width), 3), **size))
        elif a in ('shingle', 'tile') and mass in masses:
            m = masses[mass]; lo, hi = m.lo, m.hi; dx, dy, dz = [float(v) for v in (hi - lo)[:3]]
            L, S, R = (dx, dy, dz) if dx >= dy else (dy, dx, dz); cx, cy, ze = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
            if dx >= dy: A = dict(origin=[cx, cy - S / 2, ze], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]); B = dict(origin=[cx, cy + S / 2, ze], axes=[[-1, 0, 0], [0, -1, 0], [0, 0, 1]])
            else: A = dict(origin=[cx - S / 2, cy, ze], axes=[[0, 1, 0], [1, 0, 0], [0, 0, 1]]); B = dict(origin=[cx + S / 2, cy, ze], axes=[[0, -1, 0], [-1, 0, 0], [0, 0, 1]])
            new = dict(c, inputs=dict(c['inputs'], L=round(L, 3), S=round(S, 3), R=round(R, 3)), **(A if c['id'].rsplit('_', 1)[-1] == 'A' else B))
        if new and any(new[k] != c.get(k) for k in ('origin', 'axes', 'inputs')):
            H.append_claim(ROOM, new); done.append(c['id'])
    return done
def _templates():
    """the templates with the stamp of their text: a group in the file whose stamp differs is rebuilt (a stale template is never reused)"""
    import hashlib
    t = (CODE / 'templates_snippet.py').read_text(); return "TEMPLATES_SHA = '%s'\n" % hashlib.sha1(t.encode()).hexdigest() + t
def housekeeping(claims, parts, call):
    problems = H.check_nodes((CODE / 'templates_snippet.py').read_text(), CODE / 'node_catalog.json')
    if problems: return {'status': 'refused', 'message': 'pre-flight: ' + '; '.join(problems[:6])}
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + _templates() + '\n' + open(CODE / 'housekeeping_snippet.py').read() + f'\nprint(json.dumps({call}))'
    return rt(code)
def focus_of(text):
    m = re.search(r'focus\s+(?:on\s+)?(.+)', text)
    if not m: return None
    want = m.group(1).strip().lower(); paths = H.tree_paths(json.load(open(ROOM / 'tree.json')))
    hit = [p for p in paths if p.lower() == want] or [p for p in paths if p.lower().endswith('/' + want)] or [p for p in paths if want in p.lower()]
    return hit[0] if hit else None
def adopt_live_edits():
    """a part OR BLOCK the owner moved, turned or resized by hand LEADS: its live box is written back into its claim or its part
    (the append-only way for parts, a new parts version for blocks), so a rebuild never undoes a hand edit"""
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + '''
import json
from mathutils import Vector
out = []; blocks = []
for ob in bpy.data.scenes['Room'].objects:
    if ob.name.startswith('P_') and 'on' in ob.keys():
        m = ob.matrix_world; ax = [list(m.col[i][:3]) for i in range(3)]
        out.append(dict(id=ob.name[2:], origin=[round(float(v), 4) for v in m.translation], axes=[[round(c, 4) for c in a] for a in ax]))
    elif 'lo' in ob.keys() and ob.get('kind') in (None, 'block') and not ob.modifiers:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        blocks.append(dict(id=ob.name, lo=[round(min(p[i] for p in pts), 4) for i in range(3)], hi=[round(max(p[i] for p in pts), 4) for i in range(3)]))
print(json.dumps(dict(parts=out, blocks=blocks)))
'''
    live = result(rt(code)); live = live if isinstance(live, dict) else {}
    adopted = []
    for c in H.read_claims(ROOM):
        o = next((x for x in live.get('parts', []) if x['id'] == c['id']), None)
        if not o or not c.get('origin'): continue
        d = sum((a - b) ** 2 for a, b in zip(o['origin'], c['origin'])) ** 0.5
        if d > 0.001:
            H.append_claim(ROOM, dict(c, origin=o['origin'], axes=o['axes'], adopted=True)); adopted.append((c['id'], round(d, 3)))
    parts_doc = json.load(open(ROOM / 'model_parts.json')); changed = []
    for b in live.get('blocks', []):
        p = next((x for x in parts_doc['parts'] if x['id'] == b['id']), None)
        if not p or p.get('asset') not in ('mass', None): continue
        lo, hi = b['lo'], b['hi']; at = [round((lo[0] + hi[0]) / 2, 4), round((lo[1] + hi[1]) / 2, 4), round(lo[2], 4)]; sz = dict(w=round(hi[0] - lo[0], 4), d=round(hi[1] - lo[1], 4), h=round(hi[2] - lo[2], 4))   # a mass's at is (centre x, centre y, BOTTOM z)
        if any(abs(p['at'][i] - at[i]) > 0.001 for i in range(3)) or any(abs(p['params'].get(k, 0) - v) > 0.001 for k, v in sz.items()):
            p['at'] = at; p['params'].update(sz); p['adopted'] = True; changed.append(b['id'])
    if changed:
        parts_doc['version'] = parts_doc.get('version', 1) + 1; parts_doc['note'] += '; hand edits of blocks adopted: ' + ', '.join(changed)
        json.dump(parts_doc, open(ROOM / 'model_parts.json', 'w'), indent=1)
    return adopted, changed

def after(msg, said, vocabulary):
    """rule 1 and 4: the scene filed, audited, and the state written after every step"""
    claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    adopted, blocks = adopt_live_edits()
    if adopted or blocks: said.append('Adopted (edited by hand): ' + ', '.join([f'{i} by {d} m' for i, d in adopted] + blocks) + '.'); claims = H.read_claims(ROOM)
    rederived = rederive_claims(claims, parts)
    if rederived: said.append('Re-derived from their blocks: ' + ', '.join(rederived) + '.'); claims = H.read_claims(ROOM)
    r = housekeeping(claims, parts, 'dict(audit=audit(%s), focus=set_focus(%s))' % (_j(claims), _j(json.load(open(ROOM / 'focus.json')).get('focus', 'House') if (ROOM / 'focus.json').exists() else 'House')))
    try:
        res = result(r); a = res['audit']
        if a['missing']: said.append(f"Re-applying {len(a['missing'])} claim(s) that had no part."); housekeeping(claims, parts, f'rebuild({_j(claims)}, {_j(parts)})')
        if a['loose'] or a['orphan']: said.append(f"Loose: {a['loose'][:4]} orphan: {a['orphan'][:4]} (filed under House/loose until claimed)")
        if a.get('unfiled'): housekeeping(claims, parts, 'organize()'); said.append(f"Filed {len(a['unfiled'])} part(s) that were still in the master collection.")
    except Exception as e: said.append(f'(audit unreadable: {str(e)[:120]})')
    st = H.write_state(ROOM, vocabulary=vocabulary, last=dict(text=msg.get('text'), about=(msg.get('about') or {}).get('element')))
    with open(ROOM / 'history.jsonl', 'a') as f: f.write(json.dumps(dict(at=msg.get('at'), text=msg.get('text'), about=msg.get('about'), said=said)) + '\n')
    return st
def construction_for(k, about, params):
    """the level-two words -> construction dicts for apply_constructions (one object per element; the many live in the node group)"""
    on = about.get('element', ''); mass = on.split('/')[0]
    if k == 'gable' and ('gable' in mass or 'roof' in mass):
        # the gable is a wall on its wall's top: the long roof's gable on the long wall's end, the tall roof's on the upper floor's front
        name = mass if 'gable' in mass else mass + '_gable'
        roof = 'long_roof' if name.startswith('long') else 'tall_roof'; wall = 'long_wall' if name.startswith('long') else 'tall_wall_upper'
        if roof not in mesh.masses or wall not in mesh.masses: return None, f'{roof} or {wall} is not a mass of the house'
        r, w = mesh.masses[roof], mesh.masses[wall]; yaw = 0 if name.startswith('long') else 90
        half_span = ((r.hi[0] - r.lo[0]) if yaw else (r.hi[1] - r.lo[1])) / 2; rise = float(r.hi[2] - r.lo[2]); zr = float(r.hi[2])
        z0 = float(w.hi[2]) + 0.001
        if yaw == 0:   # the ridge along x: the wall's depth across; the gable at the wall's far (-x) end plane, inside the wall's footprint
            c0, c1 = float(w.lo[1]), float(w.hi[1]); width = c1 - c0; zc = zr - (width / 2) * (rise / half_span); along0, along1 = float(w.lo[0]), float(w.lo[0]) + 0.2
        else:          # the ridge along y: the wall's width across; the gable on the upper floor's front (-y) wall plane
            c0, c1 = float(w.lo[0]), float(w.hi[0]); width = c1 - c0; zc = zr - (width / 2) * (rise / half_span); along0, along1 = float(w.lo[1]), float(w.lo[1]) + 0.2
        spec = dict(base=round(width, 3), z0=round(z0, 3), zc=round(zc, 3), zr=round(zr, 3), t=0.2, yaw=yaw, c0=round(c0, 3), c1=round(c1, 3), along0=round(along0, 3), along1=round(along1, 3))
        return [dict(id=f'gable_{name}', asset='gable', on=name + '/f2', inputs=spec, gable=spec, color='#5e524a', construction=True, shell=True)], None
    if k == 'stair' and mass in mesh.masses:
        m = mesh.masses[mass]; dx, dy, dz = float(m.hi[0] - m.lo[0]), float(m.hi[1] - m.lo[1]), float(m.hi[2] - m.lo[2])
        steps = max(2, round(dz / 0.19))
        return [dict(id=f'stair_{mass}', asset='stair', on=mass + '/f2', inputs=dict(Run=round(dx, 3), Rise=round(dz, 3), Width=round(dy, 3), Steps=steps, Rail=0.95, Thick=0.08),
                      lo=[round(float(v), 4) for v in m.lo], color='#8f7d62', construction=True, shell=True)], None
    if k == 'walls' and mass in mesh.masses:
        m = mesh.masses[mass]; lo, hi = m.lo, m.hi
        inputs = dict(Cx=round(float((lo[0] + hi[0]) / 2), 3), Cy=round(float((lo[1] + hi[1]) / 2), 3), Cz=round(float((lo[2] + hi[2]) / 2), 3), L=round(float(hi[0] - lo[0]), 3), D=round(float(hi[1] - lo[1]), 3), H=round(float(hi[2] - lo[2]), 3), t=0.2, Post=0.2, N=max(2, round(float(hi[0] - lo[0]) / 2.2) + 1))
        if params.get('N'): inputs['N'] = int(params['N'])
        inputs.update({k: v for k, v in params.items() if k != 'N'})
        return [dict(id=f'walls_{mass}', asset='walls', on=mass + '/f2', inputs=inputs, color='#5e524a', construction=True, shell=True)], None
    if k in ('shingle', 'tile'):
        m = mesh.masses.get(mass)
        if m is None: return None, f'{mass} is not a mass of the house'
        other = 'tall_roof' if mass == 'long_roof' else 'long_roof' if mass == 'tall_roof' else None      # the valley partner
        lo, hi = m.lo, m.hi; dx, dy, dz = float(hi[0] - lo[0]), float(hi[1] - lo[1]), float(hi[2] - lo[2]); cx, cy, ze = float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float(lo[2])
        L, S, R = (dx, dy, dz) if dx >= dy else (dy, dx, dz); inputs = dict(L=round(L, 3), S=round(S, 3), R=round(R, 3), **params)
        if dx >= dy: A = dict(origin=[cx, cy - S / 2, ze], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]); B = dict(origin=[cx, cy + S / 2, ze], axes=[[-1, 0, 0], [0, -1, 0], [0, 0, 1]])
        else: A = dict(origin=[cx - S / 2, cy, ze], axes=[[0, 1, 0], [1, 0, 0], [0, 0, 1]]); B = dict(origin=[cx + S / 2, cy, ze], axes=[[0, -1, 0], [-1, 0, 0], [0, 0, 1]])
        return [dict(id=f'shingle_{mass}_A', asset='shingle', on=mass + '/f5', inputs=inputs, color='#d1bba8', construction=True, carve=other, **A), dict(id=f'shingle_{mass}_B', asset='shingle', on=mass + '/f5', inputs=inputs, color='#d1bba8', construction=True, carve=other, **B)], None
    if k == 'plank' and about.get('kind') == 'face':
        f = mesh.face(on); c, n, tu, tv = [float(v) for v in f.centre], [float(v) for v in f.normal], [float(v) for v in f.tu], [float(v) for v in f.tv]
        return [dict(id=f'plank_{on.replace("/", "_")}', asset='plank', on=on, inputs=dict(L=round(f.width, 3), W=round(f.height, 3), **params), color='#a89a82', construction=True, origin=c, axes=[tu, n, [-tv[0], -tv[1], -tv[2]]])], None
    if k == 'frame' and about.get('kind') == 'face':
        f = mesh.face(on); c, n, tu, tv = [float(v) for v in f.centre], [float(v) for v in f.normal], [float(v) for v in f.tu], [float(v) for v in f.tv]
        return [dict(id=f'frame_{on.replace("/", "_")}', asset='frame', on=on, inputs=dict(L=round(f.width, 3), H=round(f.height, 3), N=max(2, round(f.width / 2.2) + 1), **params), color='#3a2b1f', construction=True, origin=c, axes=[tu, n, [-tv[0], -tv[1], -tv[2]]])], None
    if k == 'rail' and about.get('kind') in ('edge', 'face'):
        name = on if about['kind'] == 'edge' else sorted(e for e in mesh.edges if e.startswith(mass + '/e'))[0]
        e = mesh.edge(name); d = [float(v) for v in e.direction]; side = [-d[1], d[0], 0] if abs(d[2]) < 1e-6 else [1, 0, 0]
        m = mesh.masses[mass]; lo, hi = m.lo, m.hi
        # the railing stands on the mass's TOP surface, on the edge's top counterpart, inset half its thickness into the mass
        start = e.start.copy(); start[2] = float(hi[2])
        inward = np.array(lo + hi) / 2 - start; inward[2] = 0; inward = inward / (np.linalg.norm(inward) or 1)
        start = start + inward * float(params.get('Thick', 0.08)) / 2
        return [dict(id=f'rail_{name.replace("/", "_")}', asset='rail', on=name, inputs=dict(L=round(e.length, 3), **params), color='#8f7d62', construction=True, origin=[float(v) for v in start], axes=[d, side, [0, 0, 1]])], None
    return None, None

def answer(msg):
    text = (msg.get('text') or '').lower().strip(); about = msg.get('about') or {}; said = []; placements = []; claims_out = []; constructions = []; handled = False
    foc = focus_of(text)
    if foc:
        json.dump(dict(focus=foc), open(ROOM / 'focus.json', 'w')); said.append(f'Focus on {foc}: {len(H.subtree_masses(json.load(open(ROOM / "tree.json")), foc))} mass(es) in context; the rest is hidden, not gone.')
        after(msg, said, list(KINDS)); return '\n'.join(said)
    if text.startswith('unfocus') or text.startswith('focus house'):
        json.dump(dict(focus='House'), open(ROOM / 'focus.json', 'w')); said.append('Focus on the whole House.'); after(msg, said, list(KINDS)); return '\n'.join(said)
    nums = [float(x) for x in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])', text)]
    n = nums[0] / 1000 if nums and nums[0] > 10 else (nums[0] if nums else None)
    words = [k for k in KINDS if k in text]
    if words and words[0] in CONSTRUCTIONS and about.get('element'):
        k = words[0]; params = dict(shingle=dict(TileW=n) if n else {}, plank=dict(PlankW=n) if n else {}, frame=dict(N=int(n)) if n else {}, rail=dict(H=n) if n else {}, walls=(dict(N=int(n)) if 'post' in text else dict(t=n)) if n else {}, gable={}, stair=dict(Steps=int(n)) if n else {})[k]
        cs, why = construction_for(k, about, params)
        if cs is None or why: said.append(why or f'A {k} needs a {"roof mass" if k in ("shingle", "tile") else "face" if k in ("plank", "frame") else "mass" if k == "walls" else "edge"}; you pressed {about.get("element")} ({about.get("kind")}).')
        else:
            constructions += cs; claims_out += [dict(id=c['id'], on=c['on'], asset=c['asset'], construction=True, shell=c.get('shell', False), inputs=c['inputs'], origin=c.get('origin'), axes=c.get('axes'), lo=c.get('lo'), hi=c.get('hi'), yaw=c.get('yaw'), carve=c.get('carve'), gable=c.get('gable'), color=c['color']) for c in cs]
            said.append(f'{k.capitalize()} on {cs[0]["on"].split("/")[0]}: ' + (f'the gable is a wall on its wall\u2019s top: {cs[0]["gable"]["base"]} m wide, ridge at {cs[0]["gable"]["zr"]:.2f} m, its edges on the roof\u2019s slopes.' if k == 'gable' else f'the block itself is now the stair: {cs[0]["inputs"]["Steps"]} steps of {cs[0]["inputs"]["Run"] / cs[0]["inputs"]["Steps"]:.2f} m, stringers and a railing on its open side.' if k == 'stair' else f'{len(cs)} slopes, {cs[0]["inputs"]["L"]} m along the ridge, rise {cs[0]["inputs"]["R"]} m; the tile size and overlap are live in the modifier.' if k in ('shingle', 'tile') else f'the block itself now generates its walls: four panels {cs[0]["inputs"]["t"]} m thick, the openings cut from its claims, the frames on them; thickness, post size and count are live in the modifier.' if k == 'walls' else f'one object, {cs[0]["inputs"]}; the parameters are live in the modifier.'))
        words = []; handled = True
    cut = re.search(r'cut\s+(\d+)\s*(?:by|x|,)\s*(\d+)', text)
    if cut and about.get('kind') == 'face':
        names = mesh.cut(about['element'], int(cut.group(1)), int(cut.group(2))); said.append(f'Cut {about["element"]} into {cut.group(1)} by {cut.group(2)}: {len(names)} faces; press one and say what goes on it.')
    elif words and about.get('element'):
        k = words[0]; spec = KINDS[k]; at = {}
        if spec['kind'] == 'face' and about['kind'] == 'face': at = dict(u=about['u'], v=about['v'])
        elif spec['kind'] == 'edge' and about['kind'] in ('edge', 'face'): at = dict(t=about.get('t', 0.5))
        size = dict(spec['size'])
        if n is not None:
            if 'wide' in text or 'window' in k: size['w'] = n
            if 'tall' in text or 'high' in text or 'door' in k or 'post' in k or 'pier' in k: size['h'] = n
        target = about['element'] if spec['kind'] == about.get('kind') or (spec['kind'] == 'edge' and about.get('kind') == 'face') else about['element']
        claim = dict(id=f'{k}_{msg["id"]}', on=target, at=at, size=size, color=spec['color'])
        if k in ('window', 'door') and about.get('kind') == 'face':
            # an opening is an asset (jambs, head, sill, mullions, a pane) in a cut 2 cm larger: never a box through the panel
            f = mesh.face(target); tu, tv, nm = [float(v) for v in f.tu], [float(v) for v in f.tv], [float(v) for v in f.normal]
            c = [float(v) for v in f.lo] + np.array(tu) * at['u'] * f.width + np.array(tv) * at['v'] * f.height
            cs = [dict(id=claim['id'], asset=k, on=target, construction=True, inputs=dict(W=size['w'], H=size['h'], t=0.2, Frame=0.08, Mullions=1 if k == 'window' else 0, PaneT=0.02 if k == 'window' else 0.05),
                      color=spec['color'], origin=[float(v) for v in c], axes=[tu, nm, [-tv[0], -tv[1], -tv[2]]])]
            constructions += cs; claims_out += [dict(id=cs[0]['id'], on=target, asset=k, construction=True, at=at, size=size, inputs=cs[0]['inputs'], origin=cs[0]['origin'], axes=cs[0]['axes'], color=spec['color'])]
            said.append(f'A {k} {size["w"]:.2f} by {size["h"]:.2f} m on {target} at u {at["u"]:.2f} v {at["v"]:.2f}: frame, sill, {"mullion and pane" if k == "window" else "board"}; the cut in the wall is 2 cm larger all round.')
            handled = True
        elif about.get('kind') == 'face' and spec['kind'] == 'edge':
            # a post on a face: stand it at the face's point, on the surface
            p = mesh.resolve(dict(id=claim['id'], on=about['element'], at=dict(u=about['u'], v=0.0), size=dict(w=size['w'], h=0.1, d=size['w'])))
            if p.refused: said.append(p.refused)
            else: placements.append(dict(id=claim['id'], kind='post', on=about['element'], asset=k, position=[float(v) for v in p.position], normal=[0, 0, 1], size=[size['w'], size['w'], size['h']], color=spec['color'])); claims_out.append(claim); said.append(f'A {k} {size["w"]:.2f} by {size["h"]:.2f} m on {about["element"]}.')
        else:
            p = mesh.resolve(claim)
            if p.refused: said.append(p.refused)
            else:
                placements.append(dict(id=claim['id'], kind=p.kind, on=target, asset=k, position=[float(v) for v in p.position], normal=[float(v) for v in p.normal], size=[float(v) for v in p.size], color=spec['color'], along=[float(v) for v in p.along] if p.along is not None else None)); claims_out.append(claim); said.append(f'A {k} on {target} at ' + (f'u {at.get("u", 0.5):.2f} v {at.get("v", 0.5):.2f}.' if at else 'its middle.'))
    elif about.get('element') and not handled:
        said.append(f'You pressed {about["element"]} ({about.get("kind")}); I know: window, door, post, beam, pier, shingle (a roof mass), plank, frame (a face), rail (an edge), walls (a mass), cut N by M, focus on <part of the tree>. Say one with a size if you like ("window 1.2 wide", "plank 0.15", "frame 6", "walls 0.3").')
    elif not handled:
        said.append('Press a part of the house first (click it), put the 3D cursor where you mean (Shift+RightClick), then write.')
    for c in claims_out: H.append_claim(ROOM, c)            # rule 1: the claim first, then the part
    if placements:
        r = apply(placements); said.append('(applied)' if r and r.get('status') == 'success' else f'(apply failed: {str(r)[:160]})')
    if constructions:
        shells = [c for c in constructions if c.get('shell')]; others = [c for c in constructions if not c.get('shell')]
        code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + _templates()
        code += f'\nmade = apply_constructions({_j(others)})\nshells = apply_shells({_j(shells)}, {_j(H.read_claims(ROOM))}, {_j(json.load(open(ROOM / "model_parts.json"))["parts"])})\nprint(json.dumps(dict(made=made, shells=shells, filed=organize())))'
        r = rt(code); said.append('(built)' if r and r.get('status') == 'success' else f'(build failed: {str(r)[:200]})')
        # a shell carries its own frame: a standalone frame on a face of a shelled mass is superseded (the append-only way back)
        shelled = {s['on'].split('/')[0] for s in shells}
        for c in H.read_claims(ROOM):
            if c.get('asset') == 'frame' and c['on'].split('/')[0] in shelled:
                H.append_claim(ROOM, dict(id=c['id'], superseded=True)); said.append(f'The standalone frame on {c["on"]} is superseded by the walls\u2019 own frame.')
    after(msg, said, list(KINDS) + ['cut', 'focus'])
    return '\n'.join(said)
def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--check':
        c = H.check(ROOM, code=CODE); claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
        r = housekeeping(claims, parts, f'audit({_j(claims)})')
        print(json.dumps(dict(folder=c, scene=result(r)), indent=1))
        return
    if len(sys.argv) > 1 and sys.argv[1] == '--rebuild':
        claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']; rederive_claims(claims, parts); valley_claims(claims, parts); claims = H.read_claims(ROOM)
        r = housekeeping(claims, parts, f'rebuild({_j(claims)}, {_j(parts)})'); print(json.dumps(result(r))); return
    last = 0.0; print('driver up', flush=True)
    if (ROOM / 'message.json').exists(): last = (ROOM / 'message.json').stat().st_mtime      # the last message before this start is already answered
    H.write_state(ROOM, vocabulary=list(KINDS) + ['cut', 'focus'])
    while True:
        p = ROOM / 'message.json'
        if p.exists() and p.stat().st_mtime > last:
            last = p.stat().st_mtime; msg = json.load(open(p)); print('message:', msg.get('text'), '| about:', (msg.get('about') or {}).get('element'), flush=True)
            say = answer(msg); (ROOM / 'say.txt').write_text(say); print('say:', say, flush=True)
        time.sleep(0.4)
if __name__ == '__main__': main()
