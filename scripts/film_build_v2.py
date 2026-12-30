"""Build out/film/hitch_film.blend v2 in ONE bpy process: MASTER (assets) + Munshi_Ghat + Millennium_Park blockouts, then the cameras.
Scene frame: bank along X, river toward -Y, palaces toward +Y. Landing top z = 0, water z = -2.4. Matcap and random colours; no EEVEE, no Cycles.
Layout from frame r-005 (KF-03): a landing with a flight down to the water and flights rising to the palaces; an open pavilion (chhatri)
on the landing near the river edge with arches on its river face AND on its side faces (two perpendicular faces, the trap the owner named);
a tall palace left with a corner tower, a long palace right with a tower, a nagara temple further along, boats at the foot of the flight.
Asset separation: docs/design/FILM_ASSETS_MUNSHI_GHAT.md + FILM_ASSETS_KOLKATA.md; real-place additions of 30 Dec (retaining wall, props, chhatris, jharokha, canopy boats, skiffs; park benches, lantern posts, fence, planters, palms, brick ring, red band, jetty, launches, highrise)."""
import bpy, math, os, sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_parts as FP
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.read_homefile(use_empty=True)
WATER_Z = -4.0   # FR-028/L02d: 24 steps x 0.167 rise (slope 0.370 just under the frame-bottom ray 0.372); the grid search over H/N/tread vs the KF-01 masks gave H 4.0, N 24, tread 0.45 as best steps IoU 0.52

def coll(name, parent):
    c = bpy.data.collections.new(name); parent.children.link(c); return c

def _finish(o, name, c, col):
    o.name = name
    for x in list(o.users_collection): x.objects.unlink(o)
    c.objects.link(o); o.color = col; return o

def box(name, c, size, loc, rot=(0, 0, 0), col=(0.75, 0.65, 0.5, 1)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    return _finish(o, name, c, col)

def cyl(name, c, r, h, loc, rot=(0, 0, 0), n=24, r2=None, col=(0.75, 0.65, 0.5, 1)):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r2, depth=h, location=loc, rotation=rot)
    return _finish(bpy.context.object, name, c, col)

def mesh_obj(name, c, bm, loc=(0, 0, 0), rot=(0, 0, 0), col=(0.75, 0.65, 0.5, 1)):
    import bmesh
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); c.objects.link(o); o.location = loc; o.rotation_euler = rot; o.color = col; return o

def scallop_arch(name, c, R=1.05, depth=1.0, lobes=7, amp=0.16, leg=0.6, col=(0.5, 0.42, 0.33, 1), rot=(0, 0, 0)):
    """A multifoil arch cutter: a prism whose profile is a scalloped semicircle on two short legs (the face of Indian palace arches)."""
    import bmesh
    bm = bmesh.new()
    pts = [(-R, -leg)]
    n = lobes * 8
    for i in range(n + 1):
        th = math.pi - math.pi * i / n            # left to right over the top
        r = R + amp * (1 if (i // 4) % 2 == 0 else -1)
        pts.append((r * math.cos(th), r * math.sin(th)))
    pts.append((R, -leg))
    verts = [bm.verts.new((x, 0, z)) for x, z in pts]
    f = bm.faces.new(verts)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]: v.co.y += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, c, bm, rot=rot, col=col)

def hull_mesh(name, c, L=7.0, W=1.6, H=0.9, col=(0.5, 0.42, 0.33, 1)):
    """A sheared boat hull: a box whose ends rise and narrow (the prow and the stern)."""
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= L; v.co.y *= W; v.co.z *= H
        if abs(v.co.x) > L * 0.4:
            v.co.z += 0.45 * (abs(v.co.x) / (L / 2)); v.co.y *= 0.35
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, c, bm, col=col)

def part(name, coll, mesh, col):
    """An object from a film_parts mesh datablock (section 7.1 families)."""
    o = bpy.data.objects.new(name, mesh); coll.objects.link(o); o.color = col; return o

def matcap(scene):
    sh = scene.display.shading; sh.light = 'MATCAP'; sh.color_type = 'RANDOM'; sh.show_cavity = True

def new_scene(name, lens):
    sc = bpy.data.scenes.new(name); sc.world = bpy.data.worlds.new(name + '_world')
    cd = bpy.data.cameras.new(name + '_cam'); cd.lens = lens; cd.sensor_width = 36; cd.sensor_fit = 'HORIZONTAL'
    co = bpy.data.objects.new(name + '_cam', cd); sc.collection.objects.link(co); sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 1344, 756
    sun = bpy.data.lights.new(name + '_sun', 'SUN'); sun.energy = 2.5
    so = bpy.data.objects.new(name + '_sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(55), 0, math.radians(-30))
    matcap(sc); return sc

def link(scene, name, src, loc=(0, 0, 0), rot=(0, 0, 0)):
    """A linked duplicate of a MASTER mesh: the scene owns the placement, MASTER owns the geometry."""
    o = bpy.data.objects.new(name, src.data); scene.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.color = src.color; return o

def array(o, count, offset):
    a = o.modifiers.new('array', 'ARRAY'); a.count = count; a.use_relative_offset = False; a.use_constant_offset = True; a.constant_offset_displace = offset; return a

# ---- MASTER: asset families (one object per component; the scenes link these meshes) --------------------
master = bpy.context.scene; master.name = 'MASTER'
A = coll('Assets', master.collection); G = coll('Ghat', A); P = coll('Park', A); W = coll('Water', A); S = coll('Sky', A)
sand, dark, iron, ochre = (0.78, 0.68, 0.52, 1), (0.5, 0.42, 0.33, 1), (0.12, 0.12, 0.12, 1), (0.72, 0.42, 0.22, 1)
M = {}
M['step_dn'] = box('step_flight_unit', G, (10, 0.5, 0.3), (0, 0, 0), col=sand)
M['step_up'] = box('step_rise_unit', G, (20, 0.5, 0.3), (0, 0, 0), col=sand)
M['landing'] = box('landing', G, (60, 14, 2.4), (0, 4, -1.2), col=sand)
M['plinth'] = box('pavilion_plinth', G, (9, 9, 1.0), (0, 0, 0), col=sand)
M['pillar'] = box('pavilion_pillar', G, (0.6, 0.6, 3.2), (0, 0, 0), col=sand)
M['front'] = box('pavilion_arch_front', G, (9, 0.4, 3.2), (0, 0, 0), col=sand)
M['side'] = box('pavilion_arch_side', G, (0.4, 9, 3.2), (0, 0, 0), col=sand)
M['cutf'] = scallop_arch('arch_cut_front', G)                 # profile in XZ, extruded along Y: the river-facing cutters
M['cuts'] = scallop_arch('arch_cut_side', G, rot=(0, 0, math.pi / 2))   # turned 90 degrees: the side faces' cutters
M['roof'] = box('pavilion_roof', G, (10, 10, 0.5), (0, 0, 0), col=sand)
M['drum'] = cyl('pavilion_drum', G, 1.8, 1.0, (0, 0, 0), n=16, col=sand)
M['spire'] = cyl('pavilion_spire', G, 1.5, 4.5, (0, 0, 0), n=16, r2=0.15, col=sand)
M['fin'] = cyl('finial', G, 0.18, 0.8, (0, 0, 0), n=8, r2=0.02, col=ochre)
M['pal_l'] = box('palace_left', G, (19.75, 14, 21.2), (0, 0, 0), col=sand)   # L02r: ref sky bottom -> z at y 14: x -20 -> 21.2, x -17 -> 18.2, x -11 -> 17.5: left mass 21.2, right mass 18.0
M['pal_lr'] = box('palace_left_r', G, (6.25, 14, 18.0), (0, 0, 0), col=sand)   # L02r: x -17.5..-11.25
M['pal_r'] = box('palace_right', G, (7.5, 12, 17.5), (0, 0, 0), col=sand)  # L02r: ref sky bottom: x -8 -> 17.5, x -5 -> 15.5, x -2 -> 14.3, x 1 -> 13.8
M['pal_rb'] = box('palace_right_b', G, (5.7, 12, 14.8), (0, 0, 0), col=sand)  # L02r: x -5..0.7
M['tower'] = cyl('tower_oct', G, 2.45, 14.1, (0, 0, 0), n=8, col=sand)   # L02/FR-025: central tower x -4.2..0.7, body top 14.1, crown to 17.8
M['dome'] = cyl('tower_dome', G, 2.5, 1.6, (0, 0, 0), n=16, r2=0.3, col=sand)
M['tspire'] = cyl('tower_spire', G, 0.5, 3.0, (0, 0, 0), n=12, r2=0.05, col=ochre)
M['shikhara'] = cyl('temple_shikhara', G, 2.4, 9.0, (0, 0, 0), n=8, r2=0.7, col=ochre)   # L02/FR-025: 4.8 m wide, top row 172 -> z 10.2 at 52.4 m
M['amalaka'] = cyl('temple_amalaka', G, 1.1, 0.4, (0, 0, 0), n=16, col=ochre)
M['hull'] = part('boat_hull', G, FP.hull('boat_hull', L=7.0, W=2.0, H=1.9, n=12, rise=0.45), (0.5, 0.42, 0.33, 1))   # L02m: lofted hull (7.1.6)
M['thwart'] = box('boat_thwart', G, (0.25, 1.3, 0.06), (0, 0, 0), col=dark)
M['shed_post'] = box('shed_post', G, (0.08, 0.08, 2.4), (0, 0, 0), col=iron)
M['shed_roof'] = box('shed_roof', G, (3.0, 2.6, 0.05), (0, 0, 0), col=(0.2, 0.45, 0.5, 1))
M['poster'] = box('poster', G, (0.6, 0.02, 0.9), (0, 0, 0), col=(0.85, 0.8, 0.6, 1))
M['wire'] = cyl('wire', G, 0.025, 30.0, (0, 0, 0), (0, math.pi / 2, 0), n=6, col=dark)
M['pole'] = cyl('wire_pole', G, 0.12, 8.0, (0, 0, 0), n=8, col=dark)
M['tpillar'] = box('temple_pillar', G, (0.3, 0.3, 2.6), (0, 0, 0), col=ochre)
M['troof'] = box('temple_porch_roof', G, (5.0, 4.0, 0.3), (0, 0, 0), col=ochre)
M['flagpost'] = cyl('flag_post', G, 0.05, 7.0, (0, 0, 0), n=8, col=dark)
M['flag'] = box('flag', G, (0.02, 0.9, 0.6), (0, 0, 0), col=(0.8, 0.15, 0.1, 1))
M['rod'] = cyl('lightning_rod', G, 0.03, 0.9, (0, 0, 0), n=6, r2=0.005, col=(0.7, 0.7, 0.72, 1))
M['bank'] = box('bank_far', S, (320, 4, 7), (0, 0, 0), col=(0.55, 0.58, 0.6, 1))
# park
M['rail'] = box('rail_unit', P, (1.5, 0.15, 1.05), (0, 0, 0), col=iron)
M['pier'] = box('rail_pier', P, (0.45, 0.45, 1.25), (0, 0, 0), col=sand)
M['paver'] = box('paver_unit', P, (1.5, 6.0, 0.15), (0, 0, 0), col=(0.42, 0.42, 0.43, 1))
M['post'] = cyl('lamp_post', P, 0.07, 4.5, (0, 0, 0), n=10, col=iron)
M['head'] = cyl('lamp_head', P, 0.28, 0.5, (0, 0, 0), n=8, r2=0.05, col=(0.95, 0.8, 0.45, 1))
M['column'] = cyl('colonnade_column', P, 0.4, 5.5, (0, 0, 0), n=16, col=(0.86, 0.86, 0.83, 1))
M['ceiling'] = box('colonnade_ceiling', P, (6.0, 5.0, 0.3), (0, 0, 0), col=(0.86, 0.86, 0.83, 1))
M['back'] = box('colonnade_backwall', P, (6.0, 0.4, 6.2), (0, 0, 0), col=(0.8, 0.8, 0.77, 1))
# L02l: foliage part family (7.1.5) replaces the solid cone: clump canopy, same envelope (R 2.6, H 4.0, top 1.2), 44 clumps x 7 cards
import sys as _sys; _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_parts as _FP
_mt = _FP.canopy('tree_canopy', R=2.6, H=4.0, top_r=1.2, clumps=44, cards=7, csize=1.25, seed=3)
_o = bpy.data.objects.new('tree_canopy', _mt); P.objects.link(_o); _o.color = (0.22, 0.34, 0.2, 1)
M['tree'] = _o
M['trunk'] = cyl('tree_trunk', P, 0.18, 3.0, (0, 0, 0), n=8, col=(0.3, 0.22, 0.15, 1))
M['bay'] = box('window_bay', G, (1.4, 0.35, 2.0), (0, 0, 0), col=dark)
M['cornice'] = box('cornice_band', G, (1.0, 0.5, 0.3), (0, 0, 0), col=sand)
M['slab'] = box('balcony_slab', G, (1.0, 1.4, 0.25), (0, 0, 0), col=sand)
M['merlon'] = box('parapet_merlon', G, (0.5, 0.3, 0.5), (0, 0, 0), col=sand)
M['bar'] = box('balcony_bar', G, (0.06, 0.06, 0.9), (0, 0, 0), col=iron)
# --- real-place additions (Street View sweep 30 Dec): retaining wall, wall dressing, props, chhatris, jharokha, canopy boats, skiffs; park furniture
M['ret_wall'] = box('retaining_wall', G, (46, 0.6, 5.35), (0, 0, 0), col=(0.62, 0.55, 0.42, 1))   # L02h: was 72 wide; the reference stone ends at col 763 -> world x 10 at y 13.7 (raycasts at cols 1000/1100 row 300 hit retaining_wall)
M['sign'] = box('wall_sign', G, (7.0, 0.12, 2.0), (0, 0, 0), col=(0.9, 0.88, 0.8, 1))
M['notice'] = box('wall_notice', G, (0.7, 0.05, 0.9), (0, 0, 0), col=(0.85, 0.8, 0.6, 1))
M['ladder'] = box('ladder', G, (6.0, 0.42, 0.1), (0, 0, 0), col=(0.6, 0.5, 0.3, 1))
M['bin'] = box('litter_bin', G, (0.5, 0.5, 0.8), (0, 0, 0), col=(0.1, 0.55, 0.5, 1))
M['cloth'] = box('red_cloth', G, (2.2, 1.4, 0.04), (0, 0, 0), col=(0.6, 0.1, 0.1, 1))
M['stall'] = box('stall_tarp', G, (2.6, 2.0, 0.12), (0, 0, 0), col=(0.9, 0.75, 0.2, 1))
M['chhatri'] = box('roof_chhatri', G, (2.6, 2.6, 0.4), (0, 0, 0), col=sand)
M['chhatri_dome'] = cyl('roof_chhatri_dome', G, 1.2, 0.9, (0, 0, 0), n=12, r2=0.15, col=sand)
M['jharokha'] = box('jharokha', G, (1.0, 0.6, 1.6), (0, 0, 0), col=sand)
M['canopy'] = part('boat_canopy', G, FP.boat_canopy('boat_canopy', L=3.0, W=1.5, H=1.1, nx=8, na=10), (0.7, 0.2, 0.15, 1))   # L02n: vault shell replaces the box
M['skiff'] = part('skiff_hull', G, FP.hull('skiff_hull', L=4.0, W=1.3, H=1.0, n=8, rise=0.28), dark)   # L02m
M['bench'] = box('bench_green', P, (1.6, 0.55, 0.45), (0, 0, 0), col=(0.1, 0.4, 0.2, 1))
M['bench_w'] = box('bench_white', P, (1.6, 0.55, 0.45), (0, 0, 0), col=(0.88, 0.88, 0.85, 1))
M['ring'] = box('brick_ring_step', P, (3.0, 1.5, 0.45), (0, 0, 0), col=(0.55, 0.2, 0.12, 1))
M['lpost'] = cyl('lantern_post', P, 0.06, 3.5, (0, 0, 0), n=8, col=iron)
M['lantern'] = box('lantern', P, (0.35, 0.35, 0.5), (0, 0, 0), col=(0.95, 0.85, 0.6, 1))
M['palm_t'] = cyl('palm_trunk', P, 0.14, 5.0, (0, 0, 0), n=8, col=dark)
M['palm_c'] = cyl('palm_crown', P, 1.8, 0.8, (0, 0, 0), n=8, r2=1.2, col=(0.2, 0.35, 0.15, 1))
M['fence'] = box('picket_fence', P, (1.4, 0.06, 0.9), (0, 0, 0), col=(0.9, 0.9, 0.88, 1))
M['planter'] = box('planter_wall', P, (1.5, 0.45, 0.5), (0, 0, 0), col=(0.6, 0.28, 0.16, 1))
M['redband'] = box('red_brick_band', P, (1.5, 0.6, 0.02), (0, 0, 0), col=(0.6, 0.22, 0.12, 1))
M['jetty'] = box('jetty_pontoon', P, (8, 3, 0.6), (0, 0, 0), col=(0.5, 0.55, 0.6, 1))
M['launch'] = box('launch', P, (8, 2.4, 1.2), (0, 0, 0), col=(0.85, 0.9, 0.95, 1))
M['launch_roof'] = box('launch_roof', P, (6, 2.0, 0.15), (0, 0, 0), col=(0.3, 0.5, 0.75, 1))
M['highrise'] = box('highrise', P, (10, 10, 40), (0, 0, 0), col=(0.6, 0.62, 0.65, 1))
bpy.ops.mesh.primitive_plane_add(size=2000, location=(0, 0, 0)); M['water'] = _finish(bpy.context.object, 'water_plane', W, (0.35, 0.45, 0.5, 1))   # L02: 600 m ended at row 431 from the KF-01 camera; 2000 reaches the horizon (row 340)
for c in (G, P, W, S):
    for o in c.objects: o.name = 'A_' + o.name      # assets carry the A_ prefix, so the scene links keep clean names
M['deck'] = box('bridge_deck', P, (14, 340, 2), (0, 0, 0), col=(0.6, 0.62, 0.66, 1))   # 340 long, y -10..330: spans left to x 0.18 in r-003
M['pylon'] = cyl('bridge_pylon', P, 3.0, 60, (0, 0, 0), n=6, col=(0.6, 0.62, 0.66, 1))
matcap(master)

# ---- Munshi_Ghat: placement of the linked assets --------------------------------------------------------
mg = new_scene('Munshi_Ghat', 24)
# L02 loop c: foreground from the KF-01 masks: oblique waterline (world (-2.2,-18.7) -> (9.7,-26.8) at z -2.4,
# dx/dy -1.47). u = unit along the waterline (-0.83, 0.56), w = unit land->water (0.56, 0.83).
U = (0.888, -0.461); Wd = (0.461, 0.888); P0 = (4.66, -28.11); TH = math.atan2(U[1], U[0])   # L02d: waterline = LSQ line of the 165 mask boundary pixels (cols 694-949) at z -4.0 heading 27.8 deg; P0 = ray(694,660) hit; camera 0.73 m landward of the flight top on the terrace
M['terrace'] = box('landing_terrace', G, (130.8, 70, 3.0), (0, 0, 0), rot=(0, 0, TH), col=sand)
link(mg, 'landing_terrace', M['terrace'], (P0[0] - Wd[0] * 45.8 + U[0] * (-57.75), P0[1] - Wd[1] * 45.8 + U[1] * (-57.75), -1.5))   # L02q: same s 5.6 cut   # rot baked in the mesh data (FR-027); terrace from w -10.8 landward
FL_L, FL_S = 130.8, (4.5 - 120) / 2   # L02q: right end cut at s 5.6 along U (ray(937,750)->step 23 top s 5.58; ref steps end col 937 at the bottom, cols 960+ none); length 240 -> 125.6, centre -57.2 along U
for k in range(24):   # L02d: 24 steps, rise 0.167 (=4.0/24), tread 0.45, from water z -4.0 up to the terrace at z 0
    top = WATER_Z + 0.1667 * (k + 1); base = WATER_Z - 0.2; h = top - base
    nm = f'ghat_step_{k}'; M[nm] = box(nm, G, (FL_L, 0.45, h), (0, 0, 0), rot=(0, 0, TH), col=sand)
    link(mg, nm, M[nm], (P0[0] - Wd[0] * (k + 0.5) * 0.45 + U[0] * FL_S, P0[1] - Wd[1] * (k + 0.5) * 0.45 + U[1] * FL_S, (top + base) / 2))
PX, PY = -2.0, 1.0                      # the pavilion: arches on the river face and on both side faces (perpendicular)
link(mg, 'pavilion_plinth', M['plinth'], (PX, PY, 0.5))
for i, (dx, dy) in enumerate(((-3.8, -3.8), (3.8, -3.8), (-3.8, 3.8), (3.8, 3.8))):
    link(mg, f'pavilion_pillar_{i}', M['pillar'], (PX + dx, PY + dy, 2.6))
fw = link(mg, 'pavilion_front', M['front'], (PX, PY - 4.3, 2.6))
for k, dx in enumerate((-2.9, 0, 2.9)):
    c = link(mg, f'cut_front_{k}', M['cutf'], (PX + dx, PY - 4.3, 2.6)); c.hide_render = True; c.display_type = 'WIRE'
    b = fw.modifiers.new(f'arch{k}', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
for i, sx in enumerate((-1, 1)):
    sw = link(mg, f'pavilion_side_{i}', M['side'], (PX + sx * 4.3, PY, 2.6))
    for k, dy in enumerate((-2.2, 2.2)):
        c = link(mg, f'cut_side_{i}{k}', M['cuts'], (PX + sx * 4.3, PY + dy, 2.6), (0, 0, math.pi / 2)); c.hide_render = True; c.display_type = 'WIRE'
        b = sw.modifiers.new(f'arch{k}', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
link(mg, 'pavilion_roof', M['roof'], (PX, PY, 4.45)); link(mg, 'pavilion_drum', M['drum'], (PX, PY, 5.2))
link(mg, 'pavilion_spire', M['spire'], (PX, PY, 7.95)); link(mg, 'pavilion_finial', M['fin'], (PX, PY, 10.6))
link(mg, 'palace_left', M['pal_l'], (-27.375, 21, 10.6))   # L02r: x -37.25..-17.5, z 0..21.2
link(mg, 'palace_left_r', M['pal_lr'], (-14.375, 21, 9.0))   # L02r: x -17.5..-11.25, z 0..18.0
link(mg, 'tower_left', M['tower'], (-1.75, 15.5, 7.05)); link(mg, 'chhatri_left', M['chhatri'], (-1.75, 15.5, 14.3)); link(mg, 'dome_left', M['chhatri_dome'], (-1.75, 15.5, 14.95)); link(mg, 'tspire_left', M['tspire'], (-1.75, 15.5, 16.3))   # L02s: crown was at x -2.9, 1.15 m off the tower axis (-1.75) -> floating crown seen in the DIAG render   # L02/FR-025: body 0..14.1, chhatri 14.1..14.5, crown top 17.8
link(mg, 'palace_right', M['pal_r'], (-8.75, 22, 8.75))   # L02r: x -12.5..-5.0, z 0..17.5
link(mg, 'palace_right_b', M['pal_rb'], (-2.15, 22, 7.4))   # L02r: x -5.0..0.7, z 0..14.8
TX, TY = 6.15, 10.9   # L02 (KF-01 masks): temple spire x 3.8..8.5 (4.8 m wide), top z 17.4 at D 52.4 m from C=(4.37,-41.47,2.99)
link(mg, 'temple_shikhara', M['shikhara'], (TX, TY, 4.5)); link(mg, 'temple_amalaka', M['amalaka'], (TX, TY, 9.2)); link(mg, 'temple_finial', M['fin'], (TX, TY, 9.8))
for i, (dx, dy) in enumerate(((-1.8, -3.2), (1.8, -3.2), (-1.8, -1.6), (1.8, -1.6))):
    link(mg, f'temple_pillar_{i}', M['tpillar'], (TX + dx, TY + dy - 1.0, 1.3))
link(mg, 'temple_porch_roof', M['troof'], (TX, TY - 3.1, 2.75))
link(mg, 'flag_post', M['flagpost'], (TX + 3.5, TY - 2.5, 3.5)); link(mg, 'flag', M['flag'], (TX + 3.5, TY - 2.0, 6.4)); link(mg, 'lightning_rod', M['rod'], (TX + 3.5, TY - 2.5, 7.45))
# L02: the old right-side tower (x 27.5) removed: the KF-01 sky mask reaches row 0 at cols 1001 so no tall mass there
for i, (dx, dy) in enumerate(((-1.3, -1.0), (1.3, -1.0), (-1.3, 1.0), (1.3, 1.0))):
    link(mg, f'shed_post_{i}', M['shed_post'], (-14 + dx, 6 + dy, 1.2))
link(mg, 'shed_roof', M['shed_roof'], (-14, 6, 2.55), (math.radians(-8), 0, 0))
po = link(mg, 'posters', M['poster'], (-36, 13.78, 2.2)); array(po, 6, (4.2, 0, 0.3))
for k, z in enumerate((6.4, 6.6, 6.8)):
    link(mg, f'wire_{k}', M['wire'], (-26, 13.4, z))
link(mg, 'wire_pole_0', M['pole'], (-40, 13.3, 4)); link(mg, 'wire_pole_1', M['pole'], (-12, 13.3, 4))
def facade(name, x0, x1, yface, storeys_z, balconies=False):
    n = int((x1 - x0) / 2.0)
    for k, z in enumerate(storeys_z):
        w = link(mg, f'{name}_bays_{k}', M['bay'], (x0 + 1.0, yface - 0.18, z)); array(w, n, (2.0, 0, 0))
        c = link(mg, f'{name}_cornice_{k}', M['cornice'], (x0 + 0.5, yface - 0.25, z - 1.3)); array(c, int((x1 - x0) / 1.0), (1.0, 0, 0))
        if balconies:
            sl = link(mg, f'{name}_slab_{k}', M['slab'], (x0 + 0.5, yface - 0.7, z - 1.0)); array(sl, int((x1 - x0) / 1.0), (1.0, 0, 0))
            br = link(mg, f'{name}_bar_{k}', M['bar'], (x0 + 0.5, yface - 1.35, z - 0.4)); array(br, int((x1 - x0) / 0.25), (0.25, 0, 0))
    m = link(mg, f'{name}_merlons', M['merlon'], (x0 + 0.25, yface - 0.2, storeys_z[-1] + 1.9)); array(m, int((x1 - x0) / 1.0), (1.0, 0, 0))
facade('palace_left', -37.2, -17.5, 14.0, (3.0, 6.0, 9.0, 12.0, 15.0, 18.0))
facade('palace_left_r', -17.5, -11.3, 14.0, (3.0, 6.0, 9.0, 12.0, 15.0))   # L02r: right mass roof 18.0 -> merlons 16.9 (top 17.15 vs ref 18.2..17.5)
facade('palace_right', -12.5, -5.0, 16.0, (3.0, 6.0, 9.0, 12.0, 15.0), balconies=True)   # L02r: merlons 16.9 vs ref 17.5
facade('palace_right_b', -5.0, 0.7, 16.0, (3.0, 6.0, 9.0, 12.0), balconies=True)   # L02r: merlons 13.9 vs ref 14.3..13.8
link(mg, 'boat_0', M['hull'], (11.8, -3.0, WATER_Z + 0.90), (0, 0, math.radians(28)))   # L02d: boats pixel cluster (883,426) -> world (-7,7) at z -4.0   # L02d: boats pixel cluster (883,426) -> world (-7,7) at z -4.0
link(mg, 'boat_1', M['hull'], (13.8, -1.0, WATER_Z + 0.90), (0, 0, math.radians(24)))
for i, (x, y, rz) in enumerate(((11.8, -3.0, 28), (13.8, -1.0, 24))):
    for k, dx in enumerate((-2.0, 0.0, 2.0)):
        link(mg, f'boat_{i}_thwart_{k}', M['thwart'], (x + dx * math.cos(math.radians(rz)), y + dx * math.sin(math.radians(rz)), WATER_Z + 0.15), (0, 0, math.radians(rz)))
link(mg, 'water', M['water'], (0, 0, WATER_Z)); link(mg, 'bank_far', M['bank'], (0, -130, WATER_Z + 2.5))
# --- real-place placement: the retaining wall between steps and palaces, its dressing, props, chhatris, jharokha, boats
link(mg, 'retaining_wall', M['ret_wall'], (-13, 13.7, 2.475))   # L02i: bottom was z 1.95 floating: water visible beneath it (rows 324-432 cols 0-672 water FP 6,719 px)
M['ret_pier'] = box('retaining_pier', G, (4.2, 1.6, 3.6), (0, 0, 0), col=(0.62, 0.55, 0.42, 1))   # L02e: pier at pixel (724,410) -> (7.58, 18.24) z -4.0..-0.4
link(mg, 'retaining_pier', M['ret_pier'], (7.58, 18.24, -2.2))
link(mg, 'wall_sign', M['sign'], (2, 13.36, 4.3))
no = link(mg, 'wall_notices', M['notice'], (-34, 13.36, 3.0)); array(no, 9, (4.2, 0, 0.15))
link(mg, 'ladder', M['ladder'], (-20, 12.9, 2.05))
link(mg, 'litter_bin', M['bin'], (31, 12.4, 2.35))
link(mg, 'red_cloth', M['cloth'], (-9, 4.0, 0.03))
for k, (sx, sy, sz) in enumerate(((-18, 2.0, 1.1), (8, 5.5, 1.1), (22, 1.5, 1.1))):
    link(mg, f'stall_tarp_{k}', M['stall'], (sx, sy, sz), (math.radians(6), 0, 0))
for k, (cx, cy, cz) in enumerate(((-34, 20, 16.4), (-20, 20, 16.4), (12, 22, 14.4))):
    link(mg, f'roof_chhatri_{k}', M['chhatri'], (cx, cy, cz)); link(mg, f'roof_chhatri_dome_{k}', M['chhatri_dome'], (cx, cy, cz + 0.65))
for k, (jx, jy, jz) in enumerate(((-30, 13.5, 8.0), (-22, 13.5, 8.0), (-14, 13.5, 8.0), (8, 15.5, 8.0), (14, 15.5, 8.0), (20, 15.5, 8.0))):
    link(mg, f'jharokha_{k}', M['jharokha'], (jx, jy, jz))
link(mg, 'boat_canopy_0', M['canopy'], (11.8, -3.0, WATER_Z + 1.65))
link(mg, 'boat_canopy_1', M['canopy'], (13.8, -1.0, WATER_Z + 1.65))
link(mg, 'boat_2', M['hull'], (15.2, 0.5, WATER_Z + 0.90), (0, 0, math.radians(20)))
link(mg, 'boat_canopy_2', M['canopy'], (15.2, 0.5, WATER_Z + 1.65), (0, 0, math.radians(20)))
# L02f: the far flight across the water inlet. Water left boundary (mask) at z -4.0: (0.19,-26.79) col 414 row 630
# to (9.2,5.09) col 769 row 430 -> waterline line Q0 + u2*t, u2 = (0.269,0.962) heading 74.4; landward w2 = (-0.962,0.269).
# 8 steps chosen so the top edge projects to row ~430 (eq: 0.66+0.1667N = 0.1235*(14.54+0.121N) -> N 7.5).
Q0 = (0.19, -26.79); U2 = (0.269, 0.962); TH2 = math.atan2(U2[1], U2[0])
FL2_L, FL2_S = 158.0, (38.0 - 120) / 2   # L02q: N 30 steps (ref steps mask re-prompted: top rows 305..333 cols 0..540), right end cut at l 10 along U2 (top edge end col ~575)
for k in range(30):
    top = WATER_Z + 0.1667 * (k + 1); base = WATER_Z - 0.2; h = top - base
    nm = f'ghat_fstep_{k}'; M[nm] = box(nm, G, (FL2_L, 0.45, h), (0, 0, 0), rot=(0, 0, TH2), col=sand)
    link(mg, nm, M[nm], (Q0[0] - U2[1] * (k + 0.5) * 0.45 + U2[0] * FL2_S, Q0[1] + U2[0] * (k + 0.5) * 0.45 + U2[1] * FL2_S, (top + base) / 2))

# L02e: foliage from the KF-01 foliage mask (bbox cols 80..861 rows 0..307): cluster A cols 60..320 rows 0..64
# -> roofline trees at y 18, x -32..-22, z 20.5..21.5 (top z 24.5 = mask top z 23.6); cluster B cols 720..860
# rows 246..307 -> trees at the bank in front of the buildings, x 12.6..16.4, z 2.4..2.8.
# L02e fix: the first placement was at y 18 = inside the palace box (y 14..26) -> hidden; now y 12 (in front of the facade),
# centre = ray(mask pixel) at y 12: cluster A pixels (110,30) (180,25) (250,30) (310,50); cluster B (750,275) (800,265) (850,290)
# L02k: measured with evaluated depsgraph projection (probe7): tree 4 cols 723..779 rows 254..293, 5 772..832 243..283,
# 6 821..883 269..308 vs ref foliage band rows 226..302 cols 772..859 and far-right clump rows 302..378 cols 942..1083.
# 17.5 px per metre at this depth; 18.7 rows per metre.  z scale 0.52 -> 0.85 (ref band 76 rows = 3.4 m tall canopy).
# L02k foliage trials (all measured, KF-01 G1 foliage): loop j 0.398 | bank trees z 0.85 0.316 | bank z 1.0 2 trees 0.350 |
# + far-right tree 0.348 | roofline -1.4 up 0.282 | roofline -0.7 0.333 | trees 2,3 lower only 0.373. Best stays loop j, restored:
# L02o trial (roofline sx 0.56 x +0.7; bank 2 trees sx 0.5 sz 0.42; + far-right tree x 22.5 z 2.6): foliage 0.374
# (inter 889 vs 1066; top-left inter 774 -> 688, bank inter 280 -> 201, far tree 163 FP 0 inter) -> reverted to loop l.
# L02p: sx 0.62 -> 0.56 on the roofline trees only measured foliage 0.421 (worse than 0.437) -> reverted; next: cards 7 -> 11.
for k, (x, z) in enumerate(((-29.99, 19.46), (-25.73, 19.77), (-21.46, 19.45), (-17.79, 18.21), (8.83, 4.53), (11.82, 5.13), (14.80, 3.63))):
    _t = link(mg, f'ghat_tree_{k}', M['tree'], (x, 12.0, z)); _t.scale = (0.62, 0.62, 0.52)
for k, (x, y) in enumerate(((11.2, -4.5), (13.4, -5.5), (15.6, -3.0), (17.4, 1.5))):
    link(mg, f'skiff_{k}', M['skiff'], (x, y, WATER_Z + 0.80), (0, 0, math.radians(15 * k)))
# L02u (owner: start the blockout): the standing figure of KF-01. ref figures mask bbox [750,523,813,649] (126 px tall);
# ray(781,649) at z -3.1665 (top of step 4) -> world (5.70,-30.34), 11.1 m from the lens; a 1.65 m figure projects rows 517..649, col 781.
M['figure'] = part('figure_standin', G, FP.figure('figure_standin', 1.65), (0.35, 0.30, 0.28, 1))
_fg = link(mg, 'figure_0', M['figure'], (5.70, -30.34, -3.1665)); _fg.scale = (1.15, 1.15, 0.95)   # L02u: ref mask 63 px wide x 126 tall; figure 1.65 m at 11.1 m = 133 px tall -> z scale 0.95 (head row 517 -> 523), xy 1.15 (shoulder cols 750..812)


# ---- Millennium_Park: the Hooghly on +Y here (both park frames look along the bank with the bridge ahead, river left in KF-05) ----
mp = new_scene('Millennium_Park', 28)
array(link(mp, 'rail', M['rail'], (-9, 1.0, 0.52)), 12, (1.5, 0, 0))
array(link(mp, 'rail_pier', M['pier'], (-9.75, 1.0, 0.62)), 13, (1.5, 0, 0))
array(link(mp, 'pavers', M['paver'], (-9, -2.0, -0.075)), 12, (1.5, 0, 0))
array(link(mp, 'lamp_post', M['post'], (-8, -0.3, 2.25)), 4, (6, 0, 0))
array(link(mp, 'lamp_head', M['head'], (-8, -0.3, 4.75)), 4, (6, 0, 0))
for i, (x, y) in enumerate(((4.0, -5.5), (8.0, -5.5), (4.0, -9.5), (8.0, -9.5))):
    link(mp, f'column_{i}', M['column'], (x, y, 2.75))
link(mp, 'colonnade_ceiling', M['ceiling'], (6, -7.5, 5.65)); link(mp, 'colonnade_backwall', M['back'], (6, -10.2, 3.1))
for i, x in enumerate((-10, -2, 10)):
    link(mp, f'tree_trunk_{i}', M['trunk'], (x, -5.5, 1.5)); link(mp, f'tree_canopy_{i}', M['tree'], (x, -5.5, 5.5))
link(mp, 'park_water', M['water'], (0, 0, -1.4))
link(mp, 'park_bridge_deck', M['deck'], (-150, 160, 10))                     # r-003 zoom 30 Dec: the bridge is seen looking -X (river right); deck at 13 m to sit at y 0.40
link(mp, 'pylon_60', M['pylon'], (-150, 60, 30)); link(mp, 'pylon_300', M['pylon'], (-150, 300, 30))
# --- real-place park furniture (Street View 30 Dec): benches, lantern posts, fence, planters, palm, brick ring, red band, jetty, launches, highrise
for k, x in enumerate((-7.5, -5.0, -2.5, 2.5)):
    b = link(mp, f'bench_{k}', M['bench'], (x, 0.35, 0.225), (0, 0, math.pi)); b.scale = (1, 1, 1)          # green slat benches facing the river (+Y)
for k, x in enumerate((-6.0, -3.5)):
    link(mp, f'bench_white_{k}', M['bench_w'], (x, 0.9, 0.225))
for k, x in enumerate((-9, -3, 3, 9)):
    link(mp, f'lantern_post_{k}', M['lpost'], (x, -0.3, 1.75)); link(mp, f'lantern_{k}', M['lantern'], (x, -0.3, 3.75))
fe = link(mp, 'picket_fence', M['fence'], (-9, -4.4, 0.45)); array(fe, 13, (1.5, 0, 0))
pl = link(mp, 'planter_wall', M['planter'], (-9, -5.2, 0.25)); array(pl, 6, (3.0, 0, 0))
for k, (x, y) in enumerate(((-8, -6.5), (18, -6.5), (22, -8.5), (26, -6.5))):
    link(mp, f'palm_trunk_{k}', M['palm_t'], (x, y, 2.5)); link(mp, f'palm_crown_{k}', M['palm_c'], (x, y, 5.2))
for k, z in enumerate((0.225, 0.675, 1.125)):
    link(mp, f'brick_ring_{k}', M['ring'], (14, -9.5, z))
rb = link(mp, 'red_brick_band', M['redband'], (-9, -0.8, 0.012)); array(rb, 12, (1.5, 0, 0))
link(mp, 'jetty_pontoon', M['jetty'], (24, 9.0, -0.9))
link(mp, 'launch_0', M['launch'], (20, 11.5, -0.3)); link(mp, 'launch_roof_0', M['launch_roof'], (20, 11.5, 0.45))
link(mp, 'launch_1', M['launch'], (29, 11.0, -0.3), (0, 0, math.radians(6))); link(mp, 'launch_roof_1', M['launch_roof'], (29, 11.0, 0.45))
link(mp, 'highrise', M['highrise'], (42, -40, 20))


bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('FILM v2 saved', OUT, 'objects per scene', {s.name: len(s.objects) for s in bpy.data.scenes})
# the cameras, in the same process
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'film_cameras_v2.py')).read())
