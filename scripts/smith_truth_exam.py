"""Generalisation evidence for the HITCH / smith harness: rooms NEVER tuned on, ground truth known, code frozen.

One scene per process. For each:
  1. builds a plain room (boxes/cylinders, plain lights; NO harness builders) from explicit metres,
  2. renders the photo,
  3. computes the 'perfect answer' (the answer a model would give if it were infallible: boxes and wall rows from
     projecting the true 3D geometry through the true camera) and drives the harness's OWN steps.answer and
     do_build with it (no model calls),
  4. compares the built 3D objects with the ground-truth 3D positions, plus the harness's own scores and gates.
Usage: python truth_exam.py <scene name> <out dir> [--box-mode tight|corners]

--box-mode (recorded in the result JSON) selects how an item's GT photo box is drawn:
  tight (default): a tight silhouette box (a 64-point circle polygon at the top and bottom heights for a
    cylinder; the 8 corners for a box: its silhouette IS its convex hull's projection),
  corners: the old 8-corner projection of a square around the circle (wider than a cylinder's silhouette),
    kept only for comparison with the v1 baseline.
"""
import json, math, os, sys, time
from pathlib import Path

import bpy
from mathutils import Vector

ARGS = [a for a in sys.argv[1:]]
BOX_MODE = 'tight'
if '--box-mode' in ARGS:
    i = ARGS.index('--box-mode')
    BOX_MODE = ARGS[i + 1]
    del ARGS[i:i + 2]
if BOX_MODE not in ('tight', 'corners'):
    raise SystemExit('--box-mode must be tight or corners')
SCENE = ARGS[0]
OUT = Path(ARGS[1]); OUT.mkdir(parents=True, exist_ok=True)

W, H = 720, 960
LENS_MM = 26.0
F_PX = LENS_MM / 36.0 * W          # 520 px exact
VX, VY = W / 2.0, H / 2.0          # camera looks along +Y, level: horizon at the image centre

# ---- ground-truth scene definitions (metres; floor top z = 0; camera at (0, 0, H_cam))
SCENES = {
    'bath': dict(back=2.6, left=-1.3, right=1.3, ceil=2.4, cam_h=1.35,
                 holes=[('back_wall', -0.45, 0.45, 0.95, 1.95)],
                 items=[
                     ('drum1', 'barrel', ('cyl', 0.55, 2.10, 0.0, 0.28, 0.88), (0.15, 0.35, 0.75)),
                     ('bucket1', 'bucket', ('cyl', -0.35, 1.85, 0.0, 0.17, 0.30), (0.85, 0.8, 0.2)),
                     ('box1', 'block', ('box', -0.85, 2.20, 0.0, 0.45, 0.35, 0.55), (0.7, 0.2, 0.2)),
                     ('pipe1', 'rod', ('rod', -1.22, 2.30, 0.02, 1.85, 0.025), (0.9, 0.9, 0.9)),
                 ], stairs=None),
    'stair_R': dict(back=4.2, left=-1.5, right=1.6, ceil=2.85, cam_h=1.5,
                    holes=[('back_wall', -0.8, 0.0, 1.0, 2.0)],
                    items=[
                        ('drum1', 'barrel', ('cyl', -0.85, 2.80, 0.0, 0.27, 0.85), (0.12, 0.3, 0.7)),
                        ('bucket1', 'bucket', ('cyl', -0.95, 1.95, 0.0, 0.16, 0.30), (0.8, 0.3, 0.5)),
                        ('can1', 'block', ('box', 1.05, 1.85 + 3 * 0.25 + 0.125, 4 * 0.17, 0.28, 0.16, 0.38), (0.85, 0.7, 0.15), 'stairs'),
                        ('sari1', 'cloth', ('cloth', 0.25, 4.2, 2.0, 1.0, 0.45), (0.7, 0.1, 0.15)),
                    ],
                    stairs=dict(x0=0.55, x1=1.55, y0=1.85, steps=9, rise=0.17, run=0.25)),
    'tight': dict(back=3.1, left=-0.85, right=1.85, ceil=2.3, cam_h=1.25,
                  holes=[('left_wall', 1.6, 2.4, 1.0, 1.9)],
                  items=[
                      ('table1', 'table', ('box', -0.10, 2.35, 0.0, 0.90, 0.60, 0.75), (0.45, 0.3, 0.2)),
                      ('drum1', 'barrel', ('cyl', 1.10, 2.40, 0.0, 0.28, 0.88), (0.1, 0.4, 0.8)),
                      ('bucket1', 'bucket', ('cyl', -0.45, 2.00, 0.0, 0.17, 0.30), (0.9, 0.85, 0.3)),
                  ], stairs=None),
    'stair_L': dict(back=4.35, left=-1.7, right=1.5, ceil=2.75, cam_h=1.4,
                    holes=[('right_wall', 2.2, 3.0, 1.05, 1.95), ('back_wall', 0.1, 1.05, 0.0, 2.05)],
                    items=[
                        ('bucket1', 'bucket', ('cyl', -0.35, 2.15, 0.0, 0.17, 0.30), (0.85, 0.8, 0.2)),
                        ('barrel1', 'barrel', ('cyl', 0.85, 2.85, 0.0, 0.28, 0.88), (0.15, 0.35, 0.75)),
                        ('block1', 'block', ('box', -1.05, 3.00, 0.48, 0.42, 0.20, 0.36), (0.7, 0.2, 0.2), 'stairs'),
                        ('slab1', 'slab', ('box', 0.85, 2.15, 0.0, 0.28, 0.30, 1.10), (0.55, 0.5, 0.45)),
                    ],
                    stairs=dict(x0=-1.55, x1=-0.60, y0=2.40, steps=8, rise=0.16, run=0.24)),
    'landing': dict(back=4.55, left=-1.4, right=1.4, ceil=2.6, cam_h=1.35,
                    holes=[('back_wall', -1.0, -0.1, 0.66, 2.5)],
                    platform=dict(x0=-1.35, x1=0.25, y0=3.35, y1=4.55, z=0.66, t=0.12),
                    items=[
                        ('bucket1', 'bucket', ('cyl', 0.75, 2.90, 0.0, 0.17, 0.30), (0.9, 0.85, 0.3)),
                        ('barrel1', 'barrel', ('cyl', 1.05, 3.80, 0.0, 0.27, 0.85), (0.12, 0.3, 0.7)),
                        ('block1', 'block', ('box', -0.87, 2.70, 0.33, 0.40, 0.20, 0.38), (0.7, 0.2, 0.2), 'stairs'),
                        ('slab1', 'slab', ('box', 0.85, 2.60, 0.0, 0.28, 0.30, 1.10), (0.55, 0.5, 0.45)),
                    ],
                    stairs=dict(x0=-1.35, x1=-0.40, y0=2.31, steps=4, rise=0.165, run=0.26)),
    'alcove_R': dict(back=3.6, left=-1.2, right=1.6, ceil=2.45, cam_h=1.35,
                     niche=dict(x0=0.25, x1=1.35, z0=0.0, z1=2.05, depth=0.6),
                     items=[
                         ('table1', 'table', ('box', -0.45, 2.55, 0.0, 0.90, 0.60, 0.75), (0.45, 0.3, 0.2)),
                         ('drum1', 'barrel', ('cyl', 0.55, 3.10, 0.0, 0.27, 0.85), (0.12, 0.3, 0.7)),
                         ('bucket1', 'bucket', ('cyl', -0.20, 2.00, 0.0, 0.17, 0.30), (0.9, 0.85, 0.3)),
                         ('block1', 'block', ('box', 0.92, 2.75, 0.0, 0.45, 0.35, 0.50), (0.7, 0.2, 0.2)),
                     ], stairs=None),
}


def mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs['Roughness'].default_value = 0.8
    return m


def box(name, x0, x1, y0, y1, z0, z1, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.object; o.name = name
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    return o


def cyl(name, cx, cy, z0, r, h, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r, depth=h, location=(cx, cy, z0 + h / 2))
    o = bpy.context.object; o.name = name
    o.data.materials.append(material)
    return o


S = SCENES[SCENE]
# clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.device = 'CPU'
scene.render.threads_mode = 'FIXED'
scene.render.threads = 8
scene.render.resolution_x = W; scene.render.resolution_y = H; scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'AgX'          # (c)(ii): the reference photo must not burn (v1's Standard + hot lights did)

m_floor = mat('floor', (0.52, 0.50, 0.47)); m_wall = mat('wall', (0.68, 0.66, 0.60)); m_ceil = mat('ceiling', (0.72, 0.72, 0.70))
T = 0.15
back, left, right, ceil = S['back'], S['left'], S['right'], S['ceil']
box('GT_floor', left - T, right + T, -0.2, back + T, -0.12, 0.0, m_floor)
box('GT_ceiling', left - T, right + T, -0.2, back + T, ceil, ceil + 0.12, m_ceil)
# walls with openings (pieces around each hole on that wall)
def wall_pieces(name, along0, along1, z0, z1, holes):
    segs = sorted(holes, key=lambda h: h[1])
    cur = along0
    for (_, h0, h1, hz0, hz1) in segs:
        if h0 > cur:
            yield (cur, h0, z0, z1)
        if hz0 > z0:
            yield (h0, h1, z0, hz0)
        if hz1 < z1:
            yield (h0, h1, hz1, z1)
        cur = max(cur, h1)
    if cur < along1:
        yield (cur, along1, z0, z1)


hw = [h for h in (S.get('holes') or []) if h[0] == 'back_wall']
niche = S.get('niche')
if niche:                                   # the recessed niche is a mouth in the wall plus its interior (recess `depth` behind it)
    hw = hw + [('back_wall', niche['x0'], niche['x1'], niche['z0'], niche['z1'])]
for (a0, a1, z0, z1) in wall_pieces('back', left - T, right + T, 0, ceil, hw):
    box('GT_back', a0, a1, back, back + T, z0, z1, m_wall)
for side, xin, sgn in (('left_wall', left, -1), ('right_wall', right, 1)):
    xs, xe = (xin - T, xin) if sgn < 0 else (xin, xin + T)
    hs = [h for h in (S.get('holes') or []) if h[0] == side]
    for (a0, a1, z0, z1) in wall_pieces(side, -0.2, back + T, 0, ceil, hs):
        box('GT_' + side, xs, xe, a0, a1, z0, z1, m_wall)
if niche:
    n0, n1, nd = niche['x0'], niche['x1'], niche['depth']
    box('GT_niche_back', n0, n1, back + nd, back + nd + T, niche['z0'], niche['z1'], m_wall)     # the recess's back
    box('GT_niche_l', n0 - T, n0, back, back + nd + T, niche['z0'], niche['z1'], m_wall)          # its jambs
    box('GT_niche_r', n1, n1 + T, back, back + nd + T, niche['z0'], niche['z1'], m_wall)
    if niche['z1'] < ceil:
        box('GT_niche_top', n0, n1, back, back + nd + T, niche['z1'], niche['z1'] + T, m_wall)    # its soffit
    if niche['z0'] > 0:
        box('GT_niche_sill', n0, n1, back, back + nd + T, niche['z0'] - T, niche['z0'], m_wall)

st = S.get('stairs')
if st:
    for k in range(st['steps']):
        box('GT_step', st['x0'], st['x1'], st['y0'] + k * st['run'], st['y0'] + (k + 1) * st['run'], 0.0, (k + 1) * st['rise'],
            mat('stepm', (0.55, 0.54, 0.52)))
plat = S.get('platform')
if plat:                                    # the landing platform the flight climbs to (room structure, not an item)
    box('GT_platform', plat['x0'], plat['x1'], plat['y0'], plat['y1'], plat['z'], plat['z'] + plat['t'],
        mat('platm', (0.58, 0.56, 0.53)))

cam_data = bpy.data.cameras.new('GT_cam'); cam_data.lens = LENS_MM; cam_data.sensor_width = 36.0; cam_data.sensor_fit = 'HORIZONTAL'
cam = bpy.data.objects.new('GT_cam', cam_data); scene.collection.objects.link(cam)
cam.location = (0.0, 0.0, S['cam_h']); cam.rotation_euler = (math.pi / 2, 0, 0)
scene.camera = cam

world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[1].default_value = 0.6
ld = bpy.data.lights.new('sun', 'SUN'); ld.energy = 1.2; ld.angle = math.radians(25)
lo = bpy.data.objects.new('sun', ld); scene.collection.objects.link(lo)
lo.rotation_euler = (math.radians(35), 0, math.radians(20))
for (nm, loc, energy) in (('p1', (0.0, 0.9, 2.1), 25.0), ('p2', (0.0, back - 0.8, 2.2), 20.0)):
    pd = bpy.data.lights.new(nm, 'POINT'); pd.energy = energy
    po = bpy.data.objects.new(nm, pd); scene.collection.objects.link(po); po.location = loc

# ---- GT projection in the harness's own convention: camera at (0, 0, H_cam) looking along +Y
HC = S['cam_h']
def proj(x, y, z):
    return (VX + x * F_PX / y, VY - (z - HC) * F_PX / y)

def proj_box(corners):
    pts = [proj(*c) for c in corners]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]

gt_items = {}
for it in S['items']:
    iid, kind, geo, rgb = it[0], it[1], it[2], it[3]
    on = it[4] if len(it) > 4 else None
    m = mat('m_' + iid, rgb)
    if geo[0] == 'cyl':
        _, cx, cy, z0, r, h = geo
        cyl(iid, cx, cy, z0, r, h, m)
        if BOX_MODE == 'tight':                     # (c)(i): the cylinder's true silhouette, not the square around it
            poly = [proj(cx + r * math.cos(2 * math.pi * k / 64), cy + r * math.sin(2 * math.pi * k / 64), zz)
                    for k in range(64) for zz in (z0, z0 + h)]
            boxpx = [min(p[0] for p in poly), min(p[1] for p in poly), max(p[0] for p in poly), max(p[1] for p in poly)]
        else:
            corners = [(cx + sx * r, cy + sy * r, zz) for sx in (-1, 1) for sy in (-1, 1) for zz in (z0, z0 + h)]
            boxpx = proj_box(corners)
        centre = (cx, cy, z0 + h / 2); size = (2 * r, 2 * r, h)
    elif geo[0] == 'box':
        _, cx, cy, z0, sx, sy, h = geo
        box(iid, cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, z0, z0 + h, m)
        corners = [(cx + dx, cy + dy, zz) for dx in (-sx / 2, sx / 2) for dy in (-sy / 2, sy / 2) for zz in (z0, z0 + h)]
        boxpx = proj_box(corners)
        centre = (cx, cy, z0 + h / 2); size = (sx, sy, h)
    elif geo[0] == 'rod':
        _, x, y, z0, z1, r = geo
        o = cyl(iid, x, y, z0, r, z1 - z0, m)
        boxpx = None
        centre = (x, y, (z0 + z1) / 2); size = (2 * r, 2 * r, z1 - z0)
        pts = [list(proj(x, y, z0)), list(proj(x, y, z1))]
        thick = 2 * r * F_PX / y
        d = dict(kind=kind, points=pts, thick=thick)
        gt_items[iid] = dict(kind=kind, centre=centre, size=size, answer=d, z0=z0)
        continue
    elif geo[0] == 'cloth':
        _, cx, wy, ztop, zbot, w = geo
        o = box(iid, cx - w / 2, cx + w / 2, wy - 0.15, wy - 0.13, zbot, ztop, m)
        tl = proj(cx - w / 2, wy - 0.15, ztop); tr = proj(cx + w / 2, wy - 0.15, ztop); b = proj(cx, wy - 0.15, zbot)
        centre = (cx, wy - 0.14, (ztop + zbot) / 2); size = (w, 0.02, ztop - zbot)
        d = dict(kind=kind, top_left=[tl[0], tl[1]], top_right=[tr[0], tr[1]], bottom=b[1], on='back_wall')
        gt_items[iid] = dict(kind=kind, centre=centre, size=size, answer=d, z0=zbot)
        continue
    d = dict(kind=kind, box=boxpx)
    if on:
        d['on'] = on
    gt_items[iid] = dict(kind=kind, centre=centre, size=size, answer=d, z0=geo[3], boxpx=boxpx)

gt_stairs = None
if st:
    w = st['x1'] - st['x0']
    c1 = [(st['x0'], st['y0'], 0.0), (st['x1'], st['y0'], 0.0), (st['x1'], st['y0'], st['rise']), (st['x0'], st['y0'], st['rise'])]
    fsb = proj_box(c1)
    allc = [(x, y, z) for x in (st['x0'], st['x1']) for y in (st['y0'], st['y0'] + st['steps'] * st['run']) for z in (0.0, st['steps'] * st['rise'])]
    gt_stairs = dict(fsb=fsb, steps=st['steps'], rise=st['rise'], run=st['run'], y0=st['y0'],
                     centre=(0.5 * (st['x0'] + st['x1']), st['y0'] + st['steps'] * st['run'] / 2, st['steps'] * st['rise'] / 2),
                     corners=proj_box(allc))

# (d): every GT box must be inside the frame and non-degenerate, and every item's floor projection row must sit
# between vy+20 and H-20 pixels — raise loudly if a scene is badly framed (the numbers would measure nothing)
def _assert_framed(iid, b, floor_row=None):
    assert b[0] >= 0 and b[1] >= 0 and b[2] <= W and b[3] <= H, f'{iid}: GT box {b} leaves the {W}x{H} frame'
    assert b[2] - b[0] >= 4 and b[3] - b[1] >= 4, f'{iid}: GT box {b} is degenerate'
    if floor_row is not None:
        assert VY + 20 < floor_row < H - 20, f'{iid}: floor projection row {floor_row:.0f} outside {VY + 20}..{H - 20}'


for iid, gi in gt_items.items():
    if 'boxpx' in gi:
        near_y = gi['centre'][1] - gi['size'][1] / 2
        _assert_framed(iid, gi['boxpx'], proj(0.0, near_y, 0.0)[1])
if gt_stairs and SCENE != 'stair_R':            # stair_R's flight is frozen as it is (the v1 baseline): its first
    _assert_framed('stairs_first_step', gt_stairs['fsb'])   # riser runs past the right frame edge, by the owner's order

photo = str(OUT / f'{SCENE}_photo.png')
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = photo
photo_clip, photo_ev = 1.0, 0.0                      # (c)(ii): calibrate until under 2% of pixels exceed 0.98 sRGB
for _ in range(5):
    bpy.ops.render.render(write_still=True)
    import numpy as _np
    from PIL import Image as _Image
    _a = _np.asarray(_Image.open(photo).convert('RGB'), _np.float32) / 255.0
    photo_clip = float((_a.max(axis=2) >= 0.98).mean())
    if photo_clip < 0.02:
        break
    photo_ev -= 0.5
    scene.view_settings.exposure = photo_ev
assert photo_clip < 0.02, f'reference photo burns: {photo_clip:.3f} of pixels at or over 0.98 sRGB'
for o in list(bpy.data.objects):
    o.name = 'SRC_' + o.name

# GT room card values (exact under the harness's own camera formulas)
back_floor_row = proj(0.0, back, 0.0)[1]
yl = 0.8 * back
left_click = list(proj(left, yl, 0.0)); right_click = list(proj(right, yl, 0.0))
ceil_row = proj(0.0, back, ceil)[1]
ROOM = dict(back_floor_row=back_floor_row, left_wall=left_click, right_wall=right_click,
            ceiling=[ceil_row, back_floor_row], back_floor_row_state='measured', f_state='assumed')
FEATS = []
for (wall, a0, a1, z0, z1) in (S.get('holes') or []):
    if wall == 'back_wall':
        corners = [(a0, back, z0), (a1, back, z0), (a0, back, z1), (a1, back, z1)]
    elif wall == 'left_wall':
        corners = [(left, a0, z0), (left, a1, z0), (left, a0, z1), (left, a1, z1)]
    else:
        corners = [(right, a0, z0), (right, a1, z0), (right, a0, z1), (right, a1, z1)]
    b = proj_box(corners)
    if plat and wall == 'back_wall':       # the door-sized opening above the landing: Vocabulary 'opening' (a 0.6 m recess)
        FEATS.append(dict(type='opening', wall=wall, box=b, depth='shallow'))
    else:
        FEATS.append(dict(type='window', wall=wall, box=b))
feats_note = []
if niche:
    corners = [(niche['x0'], back, niche['z0']), (niche['x1'], back, niche['z0']),
               (niche['x0'], back, niche['z1']), (niche['x1'], back, niche['z1'])]
    # the Vocabulary has no 'alcove' type: the alcove IS a back-wall 'opening' with depth 'shallow' (features.py TYPES)
    FEATS.append(dict(type='opening', wall='back_wall', box=proj_box(corners), depth='shallow'))
    feats_note.append('niche modelled as type=opening depth=shallow (no alcove type in features.TYPES)')
if plat and st:
    row = proj(st['x0'], st['y0'] + (st['steps'] - 1) * st['run'], st['steps'] * st['rise'])[1]
    FEATS.insert(0, dict(type='landing', row=round(row, 1), at='stair_top', stairs='stairs'))
    opening_i = next(i for i, f in enumerate(FEATS) if f.get('type') == 'opening')
    FEATS.append(dict(type='door', wall='back_wall', box=list(FEATS[opening_i]['box']), in_=opening_i))
    feats_note.append('landing as type=landing (row at the flight top) + type=door in the opening')

gt_all = dict(name=SCENE, room_gt=dict(back=back, left=left, right=right, ceil=ceil), ROOM=ROOM, FEATS=FEATS,
              items={k: dict(kind=v['kind'], centre=v['centre'], size=v['size']) for k, v in gt_items.items()},
              gt_items={k: v['answer'] for k, v in gt_items.items()},
              stairs=gt_stairs and dict(answer=dict(
                  first_step_box=gt_stairs['fsb'], steps=gt_stairs['steps'], rise=gt_stairs['rise'],
                  top_step_box=proj_box([(st['x0'], st['y0'] + (st['steps'] - 1) * st['run'], (st['steps'] - 1) * st['rise']),
                                         (st['x1'], st['y0'] + (st['steps'] - 1) * st['run'], (st['steps'] - 1) * st['rise']),
                                         (st['x0'], st['y0'] + (st['steps'] - 1) * st['run'], st['steps'] * st['rise']),
                                         (st['x1'], st['y0'] + (st['steps'] - 1) * st['run'], st['steps'] * st['rise'])])),
                  centre=gt_stairs['centre']))
(OUT / f'{SCENE}_gt.json').write_text(json.dumps(gt_all, indent=1))

# ---- run the harness (frozen code on PYTHONPATH) with GT answers and NO model
import numpy as np
from blagent.smith import steps
import blagent.smith as sm
import blagent.smith.__main__ as M

assert os.environ.get('SMITH_SRC_UNDER_TEST', '') in sm.__file__, ('set SMITH_SRC_UNDER_TEST to the src dir under test', sm.__file__)

root = str(OUT / f'{SCENE}_run')
p = steps.Project.new(root, photo)
M.calibrate(p, f'{F_PX},{VX},{VY},{HC}')

items_table = {}
if gt_stairs:
    items_table['stairs'] = dict(kind='stairs', id='stairs', answer=gt_all['stairs']['answer'])
for k, v in gt_items.items():
    items_table[k] = dict(kind=v['kind'], id=k, answer=v['answer'])
ids = list(items_table)
by_kind_centre = {k: v['centre'] for k, v in gt_all['items'].items()}

def reply(step, text):
    if step == 'room':
        return dict(ROOM, features=[dict(f) for f in FEATS])
    if step == 'inventory':
        part = int(__import__('re').search(r'Part (\d+) of', text).group(1)) - 1
        out = []
        for i in range(part, len(ids), 6):
            k = ids[i]
            a = items_table[k]['answer']
            if 'points' in a:
                about = a['points'][0]
            elif 'top_left' in a:
                about = a['top_left']
            else:
                about = (a.get('box') or a.get('first_step_box'))[:2]
            out.append(dict(id=k, kind=items_table[k]['kind'], about=[about[0], about[1]]))
        return {'objects': out}
    if step.startswith('locate:'):
        return dict(items_table[step[7:]]['answer'])
    if step.startswith('fix:masonry:'):
        return {}
    if step.startswith('fix:anchor:'):
        return {'on': 'back_wall'}
    if step == 'fix:attached':
        return {'attached': []}
    if step.startswith('fix:room:'):
        return {'none': True}
    if step == 'fix':
        return {'drop': True}
    raise ValueError(f'GT expert has no answer for {step}')

t0 = time.time()
log = []
feats_reject = []
for it_loop in range(300):
    c = steps.with_notes(p, steps.next_card(p))
    st_name = c['step']
    if st_name == 'human':
        q = p.d['questions'][0] if p.d.get('questions') else {}
        log.append('HUMAN: ' + str(q.get('q', ''))[:160])
        steps.human_reply(p, 'the ground truth stands')
        continue
    if st_name == 'build':
        break
    r = reply(st_name, c['text'])
    try:
        steps.answer(p, st_name, r)
        log.append(f'ok {st_name}')
    except Exception as e:
        if st_name == 'room' and r.get('features'):
            feats_reject.append(f'{type(e).__name__}: {e}')      # never fake a pass: record and retry without features
            log.append(f'features rejected at the room card: {e}; re-sent features=[]')
            steps.answer(p, st_name, dict(r, features=[]))
            continue
        log.append(f'REJECTED {st_name}: {type(e).__name__} {e}')
        raise

log.append(f'cards done in {time.time() - t0:.1f} s, items {len(p.spec["items"])}')
(OUT / f'{SCENE}_cards.json').write_text(json.dumps(p.spec, indent=1, default=str))

# build (frozen pipeline, no recovery model: pure placement + builders + gates + scores)
import blagent.smith.build as B
M.RECOVER_MODEL = None
rep = B.full_build(p.spec, p.d['photo'], root, None, 16, recover=True)

# ---- measure built 3D against ground-truth 3D
dg = bpy.context.evaluated_depsgraph_get()
def world_bbox(obj):
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    pts = [obj.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    if not pts:
        return None
    lo = [min(pt[i] for pt in pts) for i in range(3)]
    hi = [max(pt[i] for pt in pts) for i in range(3)]
    return lo, hi

from blagent.smith.camera import Camera
cam_h = Camera(**p.spec['camera'])
R = B.room_dims(cam_h, p.spec['room'])
res = dict(scene=SCENE, box_mode=BOX_MODE, photo_clip=round(photo_clip, 4), photo_exposure_ev=photo_ev,
           feats_sent=FEATS, feats_note=feats_note, feats_rejected=feats_reject,
           room_gt=S, room_recovered={k: R.get(k) for k in ('back', 'left_wall', 'right_wall', 'ceiling')},
           scores_mean=sum(rep['scores'].values()) / max(len(rep['scores']), 1),
           scores_min=min(rep['scores'].values()) if rep['scores'] else None,
           scores={k: round(v, 3) for k, v in rep['scores'].items()},
           overlap_vs_gt={}, items_built={}, gate_line=rep.get('gate_line'), feature_line=rep.get('feature_line'),
           findings=[dict(id=f.get('id'), code=f.get('code')) for f in rep.get('findings', [])],
           questions=len(rep.get('questions', [])) + len(rep.get('feature_questions', [])),
           human_questions=len([l for l in log if l.startswith('HUMAN')]),
           seconds=round(time.time() - t0, 1), log=log[-30:])
gates = rep.get('gates', [])
by_code = {}
for g in gates:
    by_code[g['code']] = by_code.get(g['code'], 0) + 1
res['gates_by_code'] = by_code

gt_centres = {k: tuple(v['centre']) for k, v in gt_all['items'].items()}
if gt_stairs:
    gt_centres['stairs'] = tuple(gt_stairs['centre'])
for iid, gc in gt_centres.items():
    o = bpy.data.objects.get(iid)
    if o is None:
        res['items_built'][iid] = 'NOT BUILT'
        continue
    bb = world_bbox(o)
    if bb is None:
        res['items_built'][iid] = 'NO MESH'
        continue
    lo, hi = bb
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    size = [hi[i] - lo[i] for i in range(3)]
    err = [round((c[i] - gc[i]) * 100, 1) for i in range(3)]
    e3 = round(math.sqrt(sum((c[i] - gc[i]) ** 2 for i in range(3))) * 100, 1)
    # the item's projected bbox vs the GT projected box IoU
    corners = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    px = [cam_h.pixel(q) for q in corners]
    pb = [min(q[0] for q in px), min(q[1] for q in px), max(q[0] for q in px), max(q[1] for q in px)]
    res['items_built'][iid] = dict(centre_err_m=[round(v / 100, 3) for v in err], err3d_cm=e3,
                                   size_m=[round(s, 3) for s in size], px_box=[round(v, 1) for v in pb])
    if iid in gt_all['items']:                     # (d): width and depth size error in percent against ground truth
        gs = gt_all['items'][iid]['size']
        res['items_built'][iid]['size_err_pct'] = dict(width=round((size[0] - gs[0]) / gs[0] * 100, 1),
                                                       depth=round((size[1] - gs[1]) / gs[1] * 100, 1))

# pixel IoU of built items against the GT photo boxes
def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0

for iid, info in res['items_built'].items():
    if isinstance(info, dict) and iid in gt_items and 'boxpx' in gt_items[iid]:
        res['overlap_vs_gt'][iid] = round(iou(info['px_box'], gt_items[iid]['boxpx']), 3)
if gt_stairs and isinstance(res['items_built'].get('stairs'), dict):
    res['overlap_vs_gt']['stairs'] = round(iou(res['items_built']['stairs']['px_box'], gt_stairs['corners']), 3)

# (d) stairs run and position errors — what is measured is written into the JSON itself:
#   run_err_pct (the bar): the run the builder actually used (parts.stairs_layout's `tread`, what the graph builds)
#     against the true step run;
#   run_err_raw_pct: the literal "built stairs' bounding-box depth divided by steps" against the true run. The
#     object's bbox also carries the graph's landing platform (stairs_graph.LANDING, 0.54 m), so the raw number is
#     larger than the flight's run whenever the platform is present: the v1 baseline's "run 0.31 vs 0.25" was
#     exactly (9 x 0.25 + 0.54) / 9 — a measurement artifact, not a built run;
#   stairs_pos_err_cm (the bar): the FLIGHT centre (d .. d + n x tread) against the true flight centre;
#   stairs_pos_err_raw_cm: the whole object's bbox centre (steps + landing platform) against the true flight centre
#     (the v1 baseline's 0.289 m was this artifact).
if gt_stairs:
    from blagent.smith import parts as _parts
    sit = next(it for it in p.spec['items'] if it.get('kind') == 'stairs')
    lay = _parts.stairs_layout(cam_h, sit, R)
    gt_run, n = gt_stairs['run'], gt_stairs['steps']
    bb = res['items_built'].get('stairs')
    bbox_depth = bb['size_m'][1] if isinstance(bb, dict) else None
    gt_centre_y = gt_stairs['centre'][1]
    built_centre_y = lay['d'] + n * lay['tread'] / 2
    res['stairs'] = dict(
        measure="run_err_pct: builder run (parts.stairs_layout tread) vs true step run; run_err_raw_pct: built object "
                "bbox depth / steps vs true run (the bbox also carries the graph's landing platform, up to 0.54 m); "
                "stairs_pos_err_cm: flight centre (d .. d + n*tread) vs true flight centre; stairs_pos_err_raw_cm: "
                "whole object bbox centre vs true flight centre",
        built_d=round(lay['d'], 3), built_run=round(lay['tread'], 4), built_landing=round(lay['landing'], 3),
        built_reach=round(lay['reach'], 3), gt_run=gt_run, steps=n, bbox_depth=bbox_depth,
        run_err_pct=round((lay['tread'] - gt_run) / gt_run * 100, 1),
        run_err_raw_pct=round((bbox_depth / n / gt_run - 1) * 100, 1) if bbox_depth else None,
        stairs_pos_err_cm=round(abs(built_centre_y - gt_centre_y) * 100, 1),
        stairs_pos_err_raw_cm=round(abs((lay['d'] + bbox_depth / 2) - gt_centre_y) * 100, 1) if bbox_depth else None)

# overlay image: photo with GT boxes (green) and built boxes (red)
from PIL import Image, ImageDraw
im = Image.open(photo).convert('RGB')
d = ImageDraw.Draw(im)
for iid, info in res['items_built'].items():
    if isinstance(info, dict):
        b = info['px_box']
        d.rectangle(b, outline=(255, 60, 60), width=3)
        d.text((b[0], max(0, b[1] - 14)), iid + ' built', fill=(255, 80, 80))
for iid, gi in gt_items.items():
    if 'boxpx' in gi:
        b = gi['boxpx']
        d.rectangle(b, outline=(40, 230, 60), width=2)
        d.text((b[0], b[3] + 2), iid + ' GT', fill=(60, 255, 80))
if gt_stairs:
    b = gt_stairs['fsb']
    d.rectangle(b, outline=(40, 230, 60), width=2)
    d.text((b[0], b[3] + 2), 'stairs GT first step', fill=(60, 255, 80))
im.save(str(OUT / f'{SCENE}_overlay.png'))
res['overlay'] = str(OUT / f'{SCENE}_overlay.png')
res['photo'] = photo
(OUT / f'{SCENE}_result.json').write_text(json.dumps(res, indent=1))
print('RESULT', json.dumps({k: res.get(k) for k in ('scene', 'box_mode', 'photo_clip', 'room_gt', 'room_recovered', 'scores_mean',
                                               'items_built', 'stairs', 'gates_by_code', 'feature_line', 'human_questions',
                                               'feats_rejected')}, default=str)[:4000])
