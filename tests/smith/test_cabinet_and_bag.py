"""owner 26 Dec 2026, faults 2 and 9, red first (pure: the builders through build_boxes_of, no Blender):

(2) "The power box or the place where the meter stays is just a box in your render; it has some inset inside which
    equipment or things can be kept. You did not make that; you made just a simple cube": a CABINET is a box with
    an opening in its front (the card gives it as `inset`, the opening's pixel box), built as walls around a
    cavity: back, two sides, top, bottom (five boxes), so the cavity is empty space the gate's solids do not fill.
(9) "The plastic packet that holds some junk on the top shelves on the left side is just a round blob; it is not a
    proper packet and it is not transparent or translucent to show what is inside, the jars and stuff ... is
    missing": a BAG is a rounded packet (a rounded body plus a slight bulge) with a gathered neck at its top, of a
    translucent family (materials_clear.plastic_clear, the Blender test), showing `contents` things through it.
"""
import pytest

from blagent.smith import gates, parts, place, steps
from test_geometry_general import CAM, box_corners, build_boxes_of, cam, pbox

R2 = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
CABINET_HELP = 'meter box, fuse box, cabinet: a box with an opening in its front; give the opening as inset'
CONTENTS = 'count of things visible inside, 0 if none'


def inside(p, b):
    return all(b[i] < p[i] < b[i + 3] for i in range(3))


def within(q, b, eps=1e-6):
    """box q lies inside box b on all six sides"""
    return all(b[i] - eps <= q[i] and q[i + 3] <= b[i + 3] + eps for i in range(3))


def proj_box(c, boxes):
    """the pixel box of the boxes' projected corners"""
    q = [c.pixel((x, y, z)) for b in boxes for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
    return [min(p[0] for p in q), min(p[1] for p in q), max(p[0] for p in q), max(p[1] for p in q)]


def front_face(u):
    """the face toward the camera (the nearest y) of a union box, as a flat box"""
    return [[u[0], u[1], u[2], u[3], u[1], u[5]]]


def near2(c, boxes, box):
    """the projected extent is the declared pixel box within 2 percent of its larger side on every side"""
    pb = proj_box(c, boxes)
    tol = 0.02 * max(box[2] - box[0], box[3] - box[1])
    return all(abs(pb[i] - box[i]) <= tol for i in range(4)), pb


def inset_of(box, l, t, r, b):
    """the opening's pixel box: a fraction of the declared box off each side"""
    return [box[0] + l * (box[2] - box[0]), box[1] + t * (box[3] - box[1]),
            box[2] - r * (box[2] - box[0]), box[3] - b * (box[3] - box[1])]


def cabinet(c, **f):
    box = pbox(c, box_corners(-0.45, 0.45, 2.0, 2.35, 0.0, 1.2))      # 0.9 wide, 0.35 deep, 1.2 tall, on the floor
    return dict(id='cab', kind='cabinet', box=box, on='floor', **f)


# ---------------------------------------------------------------- (2) the cabinet
def cavity(b):
    """the cavity a cabinet's five walls leave, read off the walls themselves: (x0, x1, y0, y1, z0, z1)"""
    u = gates.union(b)
    back = max(b, key=lambda q: q[1])                  # the back: the wall whose near face is deepest
    cd = back[1] - u[1]                                # the cavity's depth
    front = [q for q in b if abs((q[4] - q[1]) - cd) < 1e-9]           # the four walls around the mouth
    tb = [q for q in front if (q[5] - q[2]) < (u[5] - u[2]) - 1e-9]    # not full height: the top and the bottom
    assert len(front) == 4 and len(tb) == 2, b
    top, bottom = max(tb, key=lambda q: q[2]), min(tb, key=lambda q: q[5])
    return top[0], top[3], u[1], back[1], bottom[5], top[2]


def test_a_cabinet_is_walls_around_a_cavity_and_the_cavity_is_empty_space():
    """five boxes (back, two sides, top, bottom): a point at the cavity's centre lies in none of them; the mouth,
    1 cm behind the front face at the opening's centre, is open too (it faces the camera) and the back is solid;
    the mouth projects to the pointed inset within 2 px on every side"""
    c = cam()
    ins = inset_of(cabinet(c)['box'], 0.10, 0.08, 0.10, 0.12)
    spec, rows, bx = build_boxes_of(c, dict(camera=CAM, items=[cabinet(c, inset=ins)]), R2)
    assert 'cab' in bx, rows
    b = bx['cab']
    assert len(b) == 5, len(b)
    u = gates.union(b)
    d = spec['items'][0]['place']['d']                 # the face toward the camera, where the solver put it
    assert abs(u[1] - d) < 1e-6, (u, d)
    x0, x1, y0, y1, z0, z1 = cavity(b)
    centre = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    assert not any(inside(centre, q) for q in b), (centre, b)
    assert not any(inside((centre[0], u[1] + 0.01, centre[2]), q) for q in b), 'the mouth is blocked'
    assert any(inside((centre[0], u[4] - 0.01, centre[2]), q) for q in b), 'the back is not solid'
    mouth = [c.pixel((x0, d, z1))[0], c.pixel((x0, d, z1))[1], c.pixel((x1, d, z0))[0], c.pixel((x1, d, z0))[1]]
    assert all(abs(mouth[i] - ins[i]) <= 2 for i in range(4)), (mouth, ins)


def test_a_cabinet_fills_its_declared_box_and_the_cavity_takes_60_percent_of_its_depth_unless_told():
    """the walls fill the box the closed block would be (the same union to a micrometre) and the face toward the
    camera, the one the card points at, projects to the pointed box within 2 percent on every side; the cavity
    takes inset_depth of the depth, 0.6 unless the card gives a fraction, and the back is what is left"""
    c = cam()
    closed = cabinet(c)
    box = closed['box']
    cab = cabinet(c, inset=inset_of(box, 0.1, 0.08, 0.1, 0.12))
    _, _, b0 = build_boxes_of(c, dict(camera=CAM, items=[closed]), R2)
    _, _, bx = build_boxes_of(c, dict(camera=CAM, items=[cab]), R2)
    u, u0 = gates.union(bx['cab']), gates.union(b0['cab'])
    assert all(abs(u[i] - u0[i]) < 1e-6 for i in range(6)), (u, u0)
    ok, pb = near2(c, front_face(u), box)
    assert ok, (pb, box)
    back = max(bx['cab'], key=lambda q: q[1])          # the back wall: the box whose near face is deepest
    assert (back[4] - back[1]) / (u[4] - u[1]) == pytest.approx(0.4, abs=0.01)
    _, _, bx2 = build_boxes_of(c, dict(camera=CAM, items=[dict(cab, inset_depth=0.3)]), R2)
    u2 = gates.union(bx2['cab'])
    back2 = max(bx2['cab'], key=lambda q: q[1])
    assert (back2[4] - back2[1]) / (u2[4] - u2[1]) == pytest.approx(0.7, abs=0.01)
    with pytest.raises(ValueError, match='inset_depth'):
        place.build_boxes(parts.PARTS['cabinet']['fn'], c,
                          dict(cab, inset_depth=5, place=dict(d=2.0, z=0.0, t=1.0)), dict(room=R2, depth={}))   # 5 (cm? m?) is no fraction of the depth
    _, _, bx3 = build_boxes_of(c, dict(camera=CAM, items=[dict(cab, inset_depth='0.6')]), R2)          # a model's "0.6" is the fraction
    assert gates.union(bx3['cab']) == pytest.approx(u)


def test_a_cabinet_without_an_inset_is_one_solid_box_and_a_degenerate_inset_is_refused():
    """no inset: the plain block it used to be (one box, the declared front); an inset whose sides are crossed
    (left >= right) is a ValueError the build reports for that item, never a turned-inside-out cabinet"""
    c = cam()
    cab = cabinet(c)
    _, _, bx = build_boxes_of(c, dict(camera=CAM, items=[cab]), R2)
    assert len(bx['cab']) == 1, bx['cab']
    ok, pb = near2(c, front_face(gates.union(bx['cab'])), cab['box'])
    assert ok, (pb, cab['box'])
    bad = [cab['box'][2], cab['box'][3], cab['box'][0], cab['box'][1]]
    with pytest.raises(ValueError, match='inset'):
        place.build_boxes(parts.PARTS['cabinet']['fn'], c, dict(cab, inset=bad, place=dict(d=2.0, z=0.0, t=1.0)),
                          dict(room=R2, depth={}))
    with pytest.raises(ValueError, match='inset'):
        place.build_boxes(parts.PARTS['cabinet']['fn'], c,
                          dict(cab, inset=[400, 100, 480, 200], place=dict(d=2.0, z=0.0, t=1.0)), dict(room=R2, depth={}))   # above the box: no wall would be left


def test_the_exams_meter_box_on_its_wall_is_a_cabinet_with_its_recess():
    """the left-wall case (the exam's meter box [12,246,70,322], its dark recess [42,249,63,306]): the solver's wall
    variant hugs the wall plane and sets the depth from the box's far face; the five walls stand there, the cavity
    centre and its mouth (toward the camera) are in no box, the back is solid, and the mouth shows within the
    pointing precision (8 px) of the pointed recess"""
    c = cam()
    Rx = dict(back=4.88, left_wall=-0.98, right_wall=0.95, ceiling=2.77)
    mb = dict(id='meter_box', kind='cabinet', box=[12, 246, 70, 322], inset=[42, 249, 63, 306], on='left_wall')
    spec, rows, bx = build_boxes_of(c, dict(camera=CAM, items=[mb]), Rx)
    assert 'meter_box' in bx, rows
    b = bx['meter_box']
    assert len(b) == 5, b
    u = gates.union(b)
    pl = spec['items'][0]['place']
    assert 'far' in pl and abs(u[1] - pl['d']) < 1e-6 and abs(u[4] - pl['far']) < 1e-6, (u, pl)
    assert u[0] - Rx['left_wall'] <= 0.01 and u[3] > u[0], u                # it hugs its wall and protrudes from it
    x0, x1, y0, y1, z0, z1 = cavity(b)
    centre = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    assert not any(inside(centre, q) for q in b), (centre, b)
    assert not any(inside((centre[0], u[1] + 0.01, centre[2]), q) for q in b), 'the mouth is blocked'
    assert any(inside((centre[0], u[4] - 0.01, centre[2]), q) for q in b), 'the back is not solid'
    mu, mv = c.pixel((centre[0], u[1], centre[2]))
    assert abs(mu - 52.5) <= 8 and abs(mv - 277.5) <= 8, (mu, mv)        # within the pointing precision of the recess


# ---------------------------------------------------------------- (9) the bag
def bag(c, contents=0):
    box = pbox(c, box_corners(-0.3, 0.3, 2.0, 2.3, 0.0, 0.3))        # a packet 0.6 wide and 0.3 tall on the floor
    return dict(id='bag', kind='bag', box=box, contents=contents, on='floor')


def test_a_bag_is_a_packet_with_a_bulge_and_a_gathered_neck_at_its_top():
    """the tallest box is the body, the widest the bulge (slightly beyond the body); one narrow neck stands on the
    body's top and ends at the top of the declared box; its declared width is kept within 2 percent"""
    c = cam()
    spec, rows, bx = build_boxes_of(c, dict(camera=CAM, items=[bag(c)]), R2)
    assert 'bag' in bx, rows
    b = bx['bag']
    body = max(b, key=lambda q: q[5] - q[2])
    bulge = max(b, key=lambda q: q[3] - q[0])
    assert bulge is not body and 1.03 * (body[3] - body[0]) <= (bulge[3] - bulge[0]) <= 1.12 * (body[3] - body[0]), b
    u = gates.union(b)
    assert abs((u[3] - u[0]) / c.size(bag(c)['box'][2] - bag(c)['box'][0], spec['items'][0]['place']['d']) - 1) <= 0.02
    above = [q for q in b if q[2] >= body[5] - 0.01]
    assert len(above) == 1, b                              # one neck, nothing else above the body
    neck = above[0]
    assert neck[3] - neck[0] < 0.5 * (body[3] - body[0])   # gathered: narrower than half the body
    assert abs(neck[5] - u[5]) <= 0.02 * (u[5] - u[2])     # it ends at the box's top
    assert abs(u[2] - spec['items'][0]['place']['z']) < 0.01, (u, spec['items'][0]['place'])   # the body stands on the floor


def test_a_bag_shows_as_many_things_through_it_as_its_contents_count():
    """`contents` upright cylinders stand on the bag's bottom in the lower half of the body, each about 0.4 of the
    bag's width and a quarter of its height, their boxes inside the body's; contents 0 builds none"""
    c = cam()
    for n in (0, 1, 3):
        spec, rows, bx = build_boxes_of(c, dict(camera=CAM, items=[bag(c, n)]), R2)
        b = bx['bag']
        body = max(b, key=lambda q: q[5] - q[2])
        u = gates.union(b)
        things = [q for q in b if q is not body and within(q, body)]
        assert len(things) == n, (n, b)
        W, H = u[3] - u[0], u[5] - u[2]
        for q in things:
            assert q[2] <= u[2] + 0.01 * H and q[5] <= u[2] + 0.5 * H, (n, q, u)       # the lower half, on the bottom
            assert 0.25 <= (q[3] - q[0]) / W <= 0.5 and 0.2 <= (q[5] - q[2]) / H <= 0.3, (n, q, u)


# ---------------------------------------------------------------- the cards
def test_the_cards_ask_for_the_opening_and_for_what_is_visible_inside_never_in_metres():
    """cabinet: the owner's words, inset optional (no inset: a solid box); bag: contents, 0 if none; neither card
    speaks in metres (the box's own units: pixels and a fraction)"""
    k = parts.PARTS['cabinet']
    assert k['help'] == CABINET_HELP and 'inset' in k['opts'] and 'inset' not in k['needs']
    assert 'fraction' in k['opts']['inset_depth'] and k['mat'] == 'plastic'
    bg = parts.PARTS['bag']
    assert bg['opts']['contents'] == CONTENTS and 'contents' not in bg['needs']
    assert bg['mat'] not in ('plastic', 'fabric', 'wood', 'metal'), 'an opaque family cannot show the contents'
    assert parts.PARTS['lump']['mat'] == 'fabric' and len(parts.PARTS['lump']['opts']) == 0     # a sack, a heap, a rock: as before
    for t in (dict(id='cab', kind='cabinet', about=[40, 280]), dict(id='bag', kind='bag', about=[100, 150])):
        text = ' '.join(steps.locate_parts(t)[1:4])
        assert 'metre' not in text.lower(), text
    assert 'inset' in steps.locate_parts(dict(id='cab', kind='cabinet', about=[40, 280]))[1]
    assert 'contents' in steps.locate_parts(dict(id='bag', kind='bag', about=[100, 150]))[1]
