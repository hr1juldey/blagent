"""R5 (the recovery design, Q4 The recovery system: the fix cards, one per failure class; Q6 task 5; Q2 Vocabulary: the
missing entry, built-in masonry). Synthetic: a ledge feature's back sits inside the wall and the gate reads it as a
solid, never as a subject (the same slab as a loose item penetrates the wall); the detector proposes a ledge (a slab across
an opening's top edge) and a post (a tall block in a jamb) and refuses a square slab, one outside the frame and a door's
panel; a left-of-opening cloth whose pointed depth lies behind the back wall gets the ANCHOR card (the candidates with
their pixel columns, the image) and, unanswered, anchors to the jamb's plane by default (ANCHORED_DEFAULT, conf 0.5); a
cloth declared attached to its solid touches it within 2 cm without a pair (the solver places it, the gate reads none).
Then the exam photo: the spec through the steps, full_build, the replay reads the build's pairs, recover.run with the
Expert answers the fix cards and the gate reads <= 2 distinct PENETRATES pairs (the bar; the ones left are listed with
their cause: with the left wall at the room card's -0.82, the owner's correction of R3's move, the two buckets clipped
by the frame's edge and the pipe standing in one of them remain); report['fixes'] lists every fix with its before and
after pairs, and the ledger has one row per fix."""
import json, os, time
from collections import Counter
import pytest

from conftest import exam_project, pin, pin_close
from blagent.smith import build, features, gates, place, recover, steps
from blagent.smith.camera import Camera
from blagent.smith.examples import reference_answers as ra
from blagent.smith.models import Expert

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
ROOM = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=[60, 703])
RM = dict(left_wall=-0.823, right_wall=0.949, back=4.25, ceiling=2.773)
OPEN = [265, 340, 385, 500]            # x -0.30..0.30 m, z 0.80..1.60 m on the back wall's plane (200 px per metre)
# the pairs the exam still reads after R5 with the left wall at the room card's -0.82 (the owner's correction of R3's
# move, 26 Dec), each with its cause
LEFT = {('tray', 'table'): 'the tray\'s bottom row is 2 cm below the table\'s top as pointed (Q1\'s degenerate case): the atop '
                          'seating moves it 4 px and the IoU filter drops it; 2.1 cm is over the 2 cm an attachment may touch',
        ('white_pipe', 'meter_box'): 'the pipe enters its box by 3.2 cm (the design\'s \'attached\' example): over the 2 cm an '
                                     'attachment may touch, so it stays until a card answers with a shorter pipe'}
BAR = 2


def spec_with(feats, items=(), room=None):
    return dict(camera=CAM, room=dict(room or ROOM, features=list(feats)), items=list(items))


def picture(path, dark=(), light=0.6, shade=0.1):
    """a grey 675x899 photo: a lit back wall (light) with dark rectangles [u0,v0,u1,v1] on it"""
    import numpy as np
    from PIL import Image
    im = np.full((899, 675), light, np.float32)
    for r in dark:
        u0, v0, u1, v1 = r[:4]
        im[v0:v1 + 1, u0:u1 + 1] = r[4] if len(r) > 4 else shade
    Image.fromarray((im * 255).astype(np.uint8)).save(str(path))
    return str(path)


def boxes_of(spec):
    """the builders' analytic boxes of a spec, placed by the solver (what Blender builds, without Blender)"""
    cam = Camera(**spec['camera'])
    R = build.room_dims(cam, spec['room'])
    feats, _ = features.derive(cam, R, dict(spec, room=spec['room']), None)
    bx = {}
    spec, rows = place.solve(cam, R, spec, feats, bx)
    return cam, R, feats, bx, rows


def test_synthetic_masonry_anchor_and_contact(tmp_path):
    cam, R = Camera(**CAM), dict(RM)
    # a ledge cast into the wall: its back inside the wall, its ends into the jambs; the validator accepts it
    ledge = dict(type='ledge', wall='back_wall', box=[150, 330, 420, 350])
    slab = dict(id='ledge', kind='slab', box=[160, 332, 410, 348], on='back_wall', nudge=-0.12)
    spec = spec_with([dict(type='opening', wall='back_wall', box=OPEN, depth='shallow'), ledge], [slab])
    feats, q = features.derive(cam, R, spec, None)
    assert q is None and [f['type'] for f in feats] == ['opening', 'ledge'] and feats[1]['item'] == 'ledge'
    assert feats[1]['derived'] == 'item' and features.masonry_items(feats) == {'ledge'}
    assert features.validate(cam, R, feats, spec['items'], None) == []
    m = features.masonry_m(cam, R, feats[1])
    assert m[1] == pytest.approx(R['back'] - features.PROUD, abs=1e-6) and m[4] == pytest.approx(R['back'] + features.MASONRY_T, abs=1e-6)
    assert m[0] == pytest.approx(R['left_wall'], abs=1e-6) and m[3] == pytest.approx((420 - 325) * 4.25 / 850, abs=1e-6)   # clipped to the wall, its right end in the jamb
    assert m[2] == pytest.approx(1.35 + 40 * 4.25 / 850, abs=1e-6) and m[5] == pytest.approx(1.35 + 60 * 4.25 / 850, abs=1e-6)
    assert features.masonry_boxes(cam, R, feats) == {'ledge': m}
    S = gates.solids(R, None, None, feats, cam)
    assert S['ledge'] == dict(kind='prism', boxes=[m], labels=['ledge']) and 'ledge' not in gates.solids(R, None, None, feats, cam, masonry=False)
    # the same slab as a loose item, built as pointed, penetrates the wall; as masonry it is a solid, never a subject
    spec0 = spec_with([dict(type='opening', wall='back_wall', box=OPEN, depth='shallow')], [slab])
    cam0, R0, feats0, _, _ = boxes_of(spec0)
    pointed = {slab['id']: recover.pointed_boxes(cam0, R0, slab)}
    pen0 = [r for r in gates.run(cam0, spec0, R0, (), boxes=pointed, feats=feats0) if r['code'] == 'PENETRATES' and r['item'] == 'ledge']
    assert pen0 and pen0[0]['against'] == 'back_wall' and pen0[0]['value'] == pytest.approx(0.12, abs=0.01), pen0
    cam1, R1, feats1, bx1, rows1 = boxes_of(spec)
    assert 'place' not in spec['items'][0] and 'ledge' not in bx1 and features.masonry_items(feats1) == {'ledge'}
    rows = gates.run(cam1, spec, R1, (), boxes=bx1, feats=feats1)
    assert not [r for r in rows if r['item'] == 'ledge'], rows                       # not a subject
    block = dict(id='under', kind='block', box=[290, 560, 360, 690], on='floor')      # a floor block inside the opening's
    spec2 = dict(spec, items=spec['items'] + [block])                                # columns, under the ledge
    cam2, R2, feats2, bx2, _ = boxes_of(spec2)
    rows = gates.run(cam2, spec2, R2, (), boxes=bx2, feats=feats2)
    assert not [r for r in rows if r['code'] == 'PENETRATES'], rows                 # clear of the masonry above it
    # the validator's rules for a masonry feature, each with its fix message
    rules = features.validate(cam, R, [dict(ledge, box=[150, 330, 160, 420])])
    assert rules[0]['code'] == 'OPENING_INVALID' and 'taller than wide' in rules[0]['msg']
    rules = features.validate(cam, R, [dict(ledge, proud=0.9)])
    assert 'proud' in rules[0]['msg'] and rules[0]['code'] == 'OPENING_INVALID'
    rules = features.validate(cam, R, [dict(ledge, box=[560, 330, 600, 350])])
    assert 'lies off the back_wall' in rules[0]['msg']
    rules = features.validate(cam, R, [dict(type='post', wall='back_wall', box=[150, 330, 420, 334])])
    assert rules[0]['code'] == 'OPENING_INVALID' and 'at least' in rules[0]['msg'] and rules[0]['bar'] == features.MIN_MASONRY
    assert features.validate(cam, R, [dict(type='post', wall='back_wall', box=[388, 150, 406, 500])]) == []   # 9 cm wide, tall
    # the build: build_room makes the ledge under the item's id (one box, its back inside the wall), not the slab builder
    import bpy
    cam3, R3, errors = build.build(spec)
    assert errors == {} and 'ledge' in bpy.data.objects and 'ledge' not in errors
    me = bpy.data.objects['ledge'].evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    ys = [v.co.y for v in me.vertices]
    assert min(ys) == pytest.approx(R['back'] - features.PROUD, abs=0.01) and max(ys) == pytest.approx(R['back'] + 0.06, abs=0.01)
    assert len([n for n in bpy.data.objects['ledge'].modifiers[0].node_group.nodes if n.type == 'GROUP']) == 1
    # the detector's proposals: a ledge across the opening's top edge, a post in a jamb; a square slab, one outside the
    # frame and a door's panel are not masonry
    items = [slab,
             dict(id='pillar', kind='slab', box=[392, 150, 410, 500], on='back_wall'),
             dict(id='square', kind='slab', box=[280, 300, 380, 335], on='back_wall'),
             dict(id='away', kind='slab', box=[470, 600, 560, 620], on='back_wall'),
             dict(id='door', kind='panel', box=[280, 380, 370, 495], on='back_wall')]
    spec3 = spec_with([dict(type='opening', wall='back_wall', box=OPEN, depth='shallow')], items)
    feats3, _ = features.derive(cam, R, spec3, None)
    props = {m['item']: m for m in features.masonry(cam, R, feats3, items)}
    assert set(props) == {'ledge', 'pillar'}, props
    assert props['ledge']['type'] == 'ledge' and props['pillar']['type'] == 'post' and props['ledge']['proud'] == features.PROUD
    assert props['ledge']['opening'] == 0 and 'top edge of opening 0' in props['ledge']['why'] and 'right jamb' in props['pillar']['why']
    assert props['ledge']['box'] == slab['box'] and props['ledge']['conf'] >= 0.8
    assert features.masonry(cam, R, feats, spec['items']) == []                     # already a feature's item
    # a window of the shell: a shutter leaf with its frame on the wall's face, its rod item linked to it (R5)
    win = dict(ra.WINDOW)
    shut = dict(id='window_shutter', kind='rod', points=[[578, 252], [520, 350]], thick=14, on='right_wall')
    specw = dict(camera=CAM, room=dict(ROOM, features=[dict(win)]), items=[shut])
    fw, _ = features.derive(cam, R, specw, None)
    assert fw[0]['item'] == 'window_shutter' and fw[0]['derived'] == 'item' and features.masonry_items(fw) == {'window_shutter'}
    assert features.validate(cam, R, fw, specw['items'], None) == []
    wm = features.window_m(cam, R, fw[0])
    assert wm[0] == pytest.approx(0.949 - 0.03, abs=1e-6) and wm[3] == pytest.approx(0.949, abs=1e-6)   # 3 cm into the room
    assert wm[1] == pytest.approx(0.949 * 850 / (585 - 325), abs=0.01) and wm[4] == pytest.approx(R['back'], abs=0.01)   # along the wall: its far end clipped to the back wall (4.29 reads past it)
    assert features.masonry_boxes(cam, R, fw) == {'window_shutter': wm} and 'window_shutter' in gates.solids(R, None, None, fw, cam)
    assert features.validate(cam, R, [dict(win, in_=3)])[0]['code'] == 'DOOR_NEEDS_OPENING'
    rules = features.validate(cam, R, [dict(win, box=[300, 245, 400, 357], in_=0)])
    assert {r['code'] for r in rules} == {'OPENING_INVALID', 'DOOR_NEEDS_OPENING'} and any('leaves the right_wall' in r['msg'] for r in rules)
    camw, Rw, errw = build.build(specw)
    assert errw == {} and 'window_shutter' in bpy.data.objects
    assert len([n for n in bpy.data.objects['window_shutter'].modifiers[0].node_group.nodes if n.type == 'GROUP']) == 5   # leaf + frame
    assert ra.card_answer('room', '')['features'][-1] == ra.WINDOW
    # two recessed openings on one wall: each gets its own back wall (the first keeps the name alcove_back)
    two = spec_with([dict(type='opening', wall='back_wall', box=[170, 340, 230, 500], depth='shallow'),
                     dict(type='opening', wall='back_wall', box=[300, 340, 420, 500], depth='shallow')])
    ft, _ = features.derive(cam, R, two, None)
    S2 = gates.solids(R, None, None, ft, cam)
    assert 'alcove_back' in S2 and 'alcove_back_0' in S2 and 'alcove_back_1' in S2
    assert S2['alcove_back']['box'][0] == pytest.approx((170 - 325) * 4.25 / 850, abs=1e-6) and S2['alcove_back_1']['box'][0] == pytest.approx((300 - 325) * 4.25 / 850, abs=1e-6)
    assert 'nudge' not in steps.HINTS['HIDDEN'] and 'nudge' not in steps.HINTS['PENETRATES']           # no metres on a card
    # a declared attachment names an item; typed relations are validated, the read ones act like "on"
    pj = steps.Project.new(str(tmp_path / 'attach'), PHOTO)
    pj.spec['camera'] = dict(CAM)
    rod = dict(id='pipe', kind='rod', points=[[24, 390], [92, 720]], thick=27, on='grey_bucket')
    pj.spec['items'] = [dict(id='grey_bucket', kind='bucket', box=[4, 715, 136, 874]), rod]
    with pytest.raises(ValueError, match='not an item id'):
        steps.check_item(pj, dict(rod, attached='grey_buket'), 'rod')
    with pytest.raises(ValueError, match='attach entries are'):
        steps.check_item(pj, dict(rod, attached='grey_bucket', attach=[dict(rel='stands_in', target='nobody')]), 'rod')
    ok = dict(rod, attached='grey_bucket', attach=[dict(rel='stands_in', target='grey_bucket'), dict(rel='rests_on', target='floor')])
    steps.check_item(pj, ok, 'rod')
    # 26 Dec 2026: several targets (a cloth hangs from its line and dips into what stands under it): the list is read
    # name by name; one unknown name in it is refused as one wrong string is
    steps.check_item(pj, dict(rod, attached=['grey_bucket', 'floor']), 'rod')
    with pytest.raises(ValueError, match='not an item id'):
        steps.check_item(pj, dict(rod, attached=['grey_bucket', 'nobody']), 'rod')
    assert ok['attach_notes'] == ['stands_in grey_bucket: read like "on"', 'rests_on floor: accepted, not used yet']
    rod2 = dict(id='rod2', kind='rod', points=[[30, 390], [40, 720]], thick=20, attach=[dict(rel='hangs_from', target='grey_bucket')])
    spec7 = dict(camera=CAM, room=dict(ROOM, features=[]), items=[dict(id='grey_bucket', kind='bucket', box=[4, 715, 136, 874]), rod2])
    cam7 = Camera(**CAM)
    R7 = build.room_dims(cam7, spec7['room'])
    f7, _ = features.derive(cam7, R7, spec7, None)
    spec7, rows7 = place.solve(cam7, R7, spec7, f7)
    blocked = next((r for r in rows7 if r['item'] == 'rod2' and r['code'] == 'BLOCKED_BY'), None)   # read like "on": a
    assert blocked and blocked['against'] == 'grey_bucket' and 'place' not in rod2, rows7                 # child of the unplaced bucket
    # a left-of-opening cloth whose pointed depth lies behind the back wall: the ANCHOR card, the default anchor
    photo = picture(tmp_path / 'synth.png', [OPEN])
    cloth = dict(id='dark', kind='cloth', top_left=[225, 300], top_right=[255, 310], bottom=520, on='left_wall')
    spec4 = dict(camera=CAM, room=dict(ROOM, ceiling='none', features=[]), items=[cloth])
    p = steps.Project.new(str(tmp_path / 'proj'), photo)
    p.spec['camera'] = dict(CAM)
    p.spec['room'] = dict(spec4['room'])
    p.spec['items'] = [dict(cloth)]
    p.save()
    behind = recover.behind_back(cam, build.room_dims(cam, spec4['room']), cloth)
    assert behind == pytest.approx(2.94, abs=0.05)
    st = recover.replay(spec4, photo)
    assert st['feats'][0]['type'] == 'opening' and ('dark', 'back_wall') in st['pairs']   # unplaced: built as pointed
    assert 'place' not in spec4['items'][0] and next(r for r in st['placed'] if r['code'] == 'NO_FIT')['item'] == 'dark'
    cs = recover.cards(p, spec4, st, photo)
    kinds = Counter(c['kind'] for c in cs)
    assert kinds['anchor'] == 1 and 'masonry' not in kinds, [(c['step'], c['kind']) for c in cs]
    c = next(c for c in cs if c['kind'] == 'anchor')
    assert c['step'] == 'fix:anchor:dark' and c['cls'] == 'placement' and c['code'] == 'ANCHOR' and len(c['sig']) == 10
    assert 'ANCHOR: dark (a cloth) is on the left_wall' in c['text'] and f'{behind:.2f} m behind the back wall' in c['text']
    assert "opening 0's left jamb" in c['text'] and 'column 265' in c['text'] and 'the back wall (columns' in c['text']
    assert c['image'] == os.path.join(p.root, 'fix_anchor_dark.jpg') and os.path.exists(c['image'])
    assert len(c['text']) <= 2400 and 'Reply with ONE JSON object' in c['text']
    a, edit = recover.answer(c, None)                 # no backend: the default
    assert a is None and edit == dict(on='back_wall', depth=None, tag='ANCHORED_DEFAULT')
    assert cloth['on'] == 'back_wall' and cloth['anchor']['conf'] == 0.5 and cloth['anchor']['tag'] == 'ANCHORED_DEFAULT'
    st = recover.replay(spec4, photo)
    assert st['pairs'] == set() and 'place' in cloth and cloth['place']['anchor'] == 'ANCHORED_DEFAULT'
    anch = [r for r in st['rows'] if r['code'] == 'ANCHORED']
    assert len(anch) == 1 and anch[0]['item'] == 'dark' and anch[0]['conf'] == 0.5 and anch[0]['source'] == 'rule'
    assert 'ANCHORED 1' in st['gate_line']
    assert not [c for c in recover.cards(p, spec4, st, photo) if c['kind'] == 'anchor']   # anchored: not asked again
    # a cloth declared attached to what it touches within 2 cm. Measured 26 Dec 2026 22:58 (the old floor block had
    # stopped touching anything: a 2 cm slide clears a wall cloth, and a line-hung cloth always finds an in_front pose
    # over anything on the floor): the solid is a slab flush on the wall BEHIND the line, its top just under the
    # cloth's bottom; the cloth hangs from a line 10 cm off the wall. With its bottom at row 565 the gate reads the
    # touch against the slab at 16.6 mm and against its own line at 12.5 mm, and the solver refuses the cloth at 7.9 mm
    # (NO_FIT; rows 566 and deeper leave the 2 cm band). Both pairs are on the card, the reply names both, the item
    # then carries both targets, the solver places it and the gate reads no penetration
    ln = dict(id='line', kind='rod', points=[[300, 480], [360, 478]], thick=3, on='back_wall', nudge=-0.10)
    blk = dict(id='stand', kind='slab', box=[280, 560, 400, 620], on='back_wall')
    cl = dict(id='rag', kind='cloth', top_left=[304, 481], top_right=[340, 480], bottom=565, on='line')
    spec5 = dict(camera=CAM, room=dict(ROOM, features=[]), items=[ln, blk, cl])
    cam5, R5, feats5, bx5, rows5 = boxes_of(spec5)
    rows = gates.run(cam5, spec5, R5, (), boxes=bx5, feats=feats5) + rows5
    pen = sorted((r for r in rows if r['code'] == 'PENETRATES' and r['item'] == 'rag'), key=lambda r: r['against'])
    assert [(r['against'], r['value']) for r in pen] == [('line', pytest.approx(0.0125, abs=2e-4)), ('stand', pytest.approx(0.0166, abs=2e-4))], pen
    nofit5 = next(r for r in rows5 if r['code'] == 'NO_FIT')
    assert 'place' not in cl and nofit5['item'] == 'rag' and nofit5['against'] == 'stand'
    assert gates.SKIN < nofit5['evidence']['blockers']['stand'] <= gates.CONTACT        # 0.0079: the least any variant reached
    st5 = recover.replay(spec5, PHOTO)          # the exam photo: the replay derives the room from the picture it is given
    cs5 = recover.cards(p, spec5, st5, PHOTO)
    c5 = next(c for c in cs5 if c['kind'] == 'attached')
    assert c5['step'] == 'fix:attached' and '[["rag", "stand"], ["rag", "line"]]' in c5['text'] and c5['cls'] == 'placement', c5['text'][:330]
    with pytest.raises(ValueError, match='not one of the pairs'):
        c5['apply'](dict(attached=[['rag', 'blk']]))
    a, edit = recover.answer(c5, lambda card, err: dict(attached=[['rag', 'stand'], ['rag', 'line']]))
    assert edit == dict(attached=[['rag', 'stand'], ['rag', 'line']])
    assert cl['attached'] == ['stand', 'line'], cl['attached']     # both kept: the second pair used to overwrite the first
    cam5, R5, feats5, bx5, rows5 = boxes_of(spec5)
    rows = gates.run(cam5, spec5, R5, (), boxes=bx5, feats=feats5) + rows5
    assert not [r for r in rows if r['code'] == 'PENETRATES'], rows
    assert 'place' in cl and not [r for r in rows5 if r['item'] == 'rag'], rows5
    # the attachment hides at most CONTACT: a cloth 3 cm into its solid is still a pair (the gate on hand-made boxes)
    bx = {'stand': [[-0.1, 3.95, 0.0, 0.2, 4.25, 0.56]], 'rag': [[-0.07, 3.92, 0.3, 0.12, 3.98, 1.8]]}
    deep = [r for r in gates.run(cam5, spec5, R5, (), boxes=bx, feats=feats5) if r['code'] == 'PENETRATES']
    assert len(deep) == 1 and deep[0]['value'] == pytest.approx(0.03, abs=1e-6) and deep[0]['bar'] == gates.CONTACT
    assert deep[0]['evidence']['attached'] == 'stand' and deep[0]['item'] == 'rag'
    del cl['attached']
    loose = [r for r in gates.run(cam5, spec5, R5, (), boxes=bx, feats=feats5) if r['code'] == 'PENETRATES']
    assert len(loose) == 1 and loose[0]['bar'] == gates.SKIN and 'attached' not in loose[0]['evidence']
    # the owner's rule (R5): a cloth on a side wall sits ON the wall's plane, 1..3 cm inside the room, never a fraction
    # of the wall's x; at the moved wall (-1.083) its depth from its columns stays before the back wall
    assert place.WALL_OFF == (0.01, 0.02, 0.03) and not hasattr(place, 'CLOTH_X')
    near = dict(id='scarf', kind='cloth', top_left=[60, 300], top_right=[100, 310], bottom=520, on='left_wall')
    spec6 = dict(camera=CAM, room=dict(ROOM, features=[]), items=[near])
    cam6 = Camera(**CAM)
    R6 = dict(build.room_dims(cam6, spec6['room']), left_wall=-1.083)
    feats6, _ = features.derive(cam6, R6, spec6, None)
    spec6, rows6 = place.solve(cam6, R6, spec6, feats6, bx := {})
    assert near['place']['x'] == pytest.approx(-1.083 + 0.02, abs=0.011) and near['place']['tag'].startswith('line off=')
    assert gates.union(bx['scarf'])[4] < R6['back'] and not [r for r in rows6 if r['item'] == 'scarf'], rows6
    assert gates.union(recover.pointed_boxes(cam6, R6, near))[4] < R6['back']
    steps.answered(p, dict(step='room', wall='right_wall', q='where?'))
    steps.ask(p, dict(step='room', wall='right_wall', q='where?'))
    assert p.d['questions'] == [] and len(p.d['answered']) == 1
    steps.ask(p, dict(step='room', wall='right_wall', q='where now?'))    # new evidence: asked
    assert len(p.d['questions']) == 1


@pytest.mark.exam_pin
def test_exam_photo_recovers_to_the_bar(tmp_path):
    p = exam_project(tmp_path)          # the Expert's clicks, built in one place (conftest)
    p.spec['camera'] = dict(CAM); p.save()
    assert len(p.spec['items']) == len(ra.ITEMS) and p.spec['room']['features'] == []   # the count comes from the answers
    t = time.time()
    rep = build.full_build(p.spec, PHOTO, str(tmp_path / 'out'), samples=2, save=False, recover=True)
    print(f'full_build {time.time() - t:.0f} s')
    print(rep['gate_line'])
    pairs0 = {(r['item'], r['against']) for r in rep['gates'] if r['code'] == 'PENETRATES'}
    pin('rec.pairs0', pairs0)   # round 0's intersecting pairs, measured
    pin('rec.room_m', [rep['room_m']['left_wall'], rep['room_m']['back']]); assert 'left_wall_adjusted' not in rep['room_m']
    assert all(not l['kept'] and l['hidden'] for v in rep['walls'].values() for l in v['lines'])   # hidden: no opinion
    assert rep['walls']['left_wall']['lines'][0]['visible'] < 0.5; pin('rec.left_corner_col', (rep['walls']['left_wall']['corner'] or {}).get('col'))
    assert rep['questions'] == []                                                     # no line visible enough to ask about
    pin('rec.gate_line0', rep['gate_line'])   # the whole line: its counts and its shell note
    st = recover.replay(p.spec, PHOTO)                  # the pure-Python replay reads what the Blender build's gate reads
    pin('rec.replay_same', st['pairs'] == pairs0)   # the pure replay reads what the Blender build reads (False = a parity defect, on the audit)
    pin('rec.replay_gate_line_same', st['gate_line'].split(' (box source')[0] == rep['gate_line'].split(' (box source')[0])
    t = time.time()
    out = str(tmp_path / 'out')

    def full():
        return build.full_build(p.spec, PHOTO, out, samples=2, save=False, recover=True)
    rep2 = recover.run(p, rep, Expert(), full)
    print(f'recovery {time.time() - t:.0f} s, {rep2["rebuilds"]} rebuild(s)')
    print(rep2['gate_line'])
    pairs = {(r['item'], r['against']) for r in rep2['gates'] if r['code'] == 'PENETRATES'}
    print('pairs', len(pairs), sorted(pairs))
    for pr in sorted(pairs):
        print(f'  {pr}: {LEFT.get(pr, "UNLISTED")}')
    pin('rec.pairs_after', pairs); pin('rec.unlisted_pairs', pairs - set(LEFT))   # unlisted: a pair whose cause is not yet written down
    assert len(pairs) <= BAR, f'{len(pairs)} distinct pairs, the bar is {BAR}: ' + '; '.join(f'{a} x {b}: {LEFT[(a, b)]}' for a, b in sorted(pairs))
    pin('rec.final_replay_same', sorted(rep2['replay_pairs']) == sorted(pairs))
    fixes = rep2['fixes']
    kinds = Counter(f['kind'] for f in fixes)
    pin('rec.kinds', dict(kinds))   # the cards the repair step issued
    assert 1 <= rep2['rebuilds'] <= recover.ROUND_MAX
    for fx in fixes:
        print(f'  fix {fx["card"]} ({fx["cls"]}/{fx["code"]}, round {fx["round"]}) reply {json.dumps(fx["reply"], default=str)[:80]} '
              f'-> {json.dumps(fx["edit"], default=str)[:90]} [{fx["outcome"]}] {fx["before"]} -> {fx["after"]}')
        assert fx['round'] >= 1 and len(fx['sig']) == 10, fx   # each card's outcome and result are recorded below
        assert fx['kind'] in ('room', 'masonry') or fx['before'], fx       # a placement fix starts from its pairs
        assert os.path.exists(fx['image'])
    by = {f['card']: f for f in fixes}
    pin('rec.fixes', [[f['kind'], f.get('item'), f.get('against'), f['outcome'], f['after'], f.get('edit')] for f in fixes])   # every card's edit and result, recorded
    assert rep2['errors'] == {}, rep2['errors']
    pin('rec.objects', rep2['objects']); pin('rec.features_n', len(rep2['features']))
    assert [f['type'] for f in rep2['features'][:2]] == ['ledge', 'post']
    assert all(f.get('item') not in rep2['place'] for f in rep2['features'][:2])            # built by the room, not placed
    import bpy
    assert 'ledge' in bpy.data.objects and 'pillar' in bpy.data.objects
    assert {'ledge', 'pillar', 'dark_cloth'} <= set(rep2['scores']) and 'white_bucket' in rep2['scores']
    codes = Counter((r['item'], r['code']) for r in rep2['gates'])
    assert ('jerrycan', 'NO_SUPPORT') not in codes and ('jerrycan', 'PENETRATES') not in codes
    assert ('dark_cloth', 'PENETRATES') not in codes and ('dark_cloth', 'OUTSIDE_ROOM') not in codes
    assert not [r for r in rep2['gates'] if r['code'] == 'ANCHORED'], 'the expert answered the anchor: no default'
    room = Counter(r['code'] for r in rep2['gates'] if r['cls'] == 'room')
    assert room == {}, room                                                            # no room row is left
    assert room['WALL_MUST_MOVE'] == 0 and room['WALL_UNCLEAR'] == 0 and room['OCCLUDED_CLICK'] == 0 and rep2['rebuilds'] == 2
    assert rep2['questions'] == [] and p.d['questions'] == [] and p.d.get('answered', []) == []
    assert rep2['findings'] == [] or all(f['id'] != 'dark_cloth' for f in rep2['findings'])
    print('findings', rep2['findings'], 'scores', len(rep2['scores']), {k: rep2['scores'].get(k) for k in ('ledge', 'pillar', 'dark_cloth', 'jerrycan')})
    assert [f['type'] for f in p.spec['room']['features']] == ['ledge', 'post']                 # the fixes went to the spec
    ledger = [json.loads(l) for l in open(os.path.join(p.root, 'failures.jsonl'))]
    assert len(ledger) == len(fixes) and all(r['outcome'] == f['outcome'] and r['sig'] == f['sig'] for r, f in zip(ledger, fixes))   # the ledger says what each card came to (the white cloth's attached card: still)
    assert all(r['photo_sha'] and r['round'] >= 1 and r['cls'] for r in ledger)
    saved = json.load(open(os.path.join(p.root, 'report.json')))
    assert len(saved['fixes']) == len(fixes) and saved['gate_line'] == rep2['gate_line']
    json.dumps(rep2)
