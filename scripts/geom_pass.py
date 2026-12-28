"""Geometry first pass (28 Dec 2026), v9: before texture and material work the geometry itself must be imperfect.
1. Bevel on every block (walls, gables, posts, steps, decks, floors, footings, piles): no perfect edges.
2. Displacement into real geometry: Subdivision (SIMPLE) + Displace (CLOUDS) at rock / plaster / wood distances, so the
   faces are no longer flat and boxes are no longer boxes.
3. Puddles as their OWN geometry: the deepest local minima of the yard get a water disc (a shallow body at the low
   level), own_water (murky, silty at the rim); the ground material gets a damp fringe around each body (passed in).
Saves materials_v9.blend; renders close + front.
Run: PYTHONPATH=src .venv/bin/python scripts/geom_pass.py [--render]"""
import sys, math, time, pathlib
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
LAB = ROOT / 'out' / 'room' / 'lab'
from own_materials import NB, new_mat      # noqa: E402
from own_materials2 import NB2, ground8    # noqa: E402


def tex(bpy, name, size, depth=2, contrast=1.0):
    t = bpy.data.textures.get(name) or bpy.data.textures.new(name, 'CLOUDS')
    t.noise_scale = size; t.noise_depth = depth; t.contrast = contrast
    return t


def shape(o, bpy, bevel_w, subdiv, disps):
    """add Bevel -> SUBSURF(SIMPLE) -> Displace(s) after the object's own modifiers"""
    bev = o.modifiers.new('bev', 'BEVEL')
    bev.width = bevel_w; bev.segments = 2; bev.limit_method = 'ANGLE'; bev.angle_limit = math.radians(32)
    if subdiv:
        sub = o.modifiers.new('sub', 'SUBSURF'); sub.subdivision_type = 'SIMPLE'; sub.levels = subdiv; sub.render_levels = subdiv
    for i, (size, strength) in enumerate(disps):
        d = o.modifiers.new('disp%d' % i, 'DISPLACE')
        d.texture = tex(bpy, 'disp_%.2f' % size, size, 2)
        d.texture_coords = 'GLOBAL'; d.direction = 'NORMAL'; d.mid_level = 0.5; d.strength = strength


def water_mat():
    m = new_mat('own_water'); b = NB2(m)
    P = b.wpos()
    n1 = b.noise(P, 0.9, 4, 0.55)
    n2 = b.noise(P, 4.0, 4, 0.6)
    col = b.mixc(b.ss(n1, 0.45, 0.62), '#20261a', '#33361f')          # murky green-brown, darker
    col = b.mixc(b.m('MULTIPLY', b.ss(n2, 0.5, 0.75), 0.5), col, '#4a4630')   # silt scum patches
    rough = b.mixf(b.ss(n1, 0.4, 0.6), 0.015, 0.07)
    h = b.m('MULTIPLY', b.noise(P, 14.0, 3, 0.5), 0.25)               # faint ripple relief
    nrm = b.bump(h, 0.3, 0.004)
    p = b.bsdf(col, rough, nrm, coat=0.85, coat_rough=0.01)
    p.inputs['IOR'].default_value = 1.33
    return m


def local_minima(co, x0, x1, y0, y1, n=5):
    """deepest low spots in the yard from the evaluated terrain vertices"""
    sel = (co[:, 0] > x0) & (co[:, 0] < x1) & (co[:, 1] > y0) & (co[:, 1] < y1)
    sub = co[sel]
    grid = 1.0
    best = []
    for gx in np.arange(x0 + 1, x1 - 1, grid):
        for gy in np.arange(y0 + 1, y1 - 1, grid):
            m = (np.abs(sub[:, 0] - gx) < 0.9) & (np.abs(sub[:, 1] - gy) < 0.9)
            if m.sum() < 4:
                continue
            z = sub[m, 2]
            best.append((float(np.percentile(z, 10)), float(gx), float(gy), float(np.percentile(z, 90) - np.percentile(z, 10))))
    best.sort()
    out = []
    for z10, gx, gy, spread in best:
        if spread > 0.35:            # steep spots are not puddles
            continue
        if all((gx - ox) ** 2 + (gy - oy) ** 2 > 9.0 for _, ox, oy, _ in out):
            out.append((z10, gx, gy, spread))
        if len(out) >= n:
            break
    return out


def disc(name, cx, cy, cz, r, bpy, seg=28, rings=4):
    verts, faces = [], []
    verts.append((0, 0, 0))
    for k in range(1, rings + 1):
        rr = r * k / rings
        for j in range(seg):
            a = 2 * math.pi * j / seg
            wob = 1.0 + 0.18 * math.sin(3 * a + 0.7) + 0.10 * math.sin(5 * a + 2.1)      # irregular rim
            verts.append((rr * wob * math.cos(a), rr * wob * math.sin(a), 0.0))
    for j in range(seg):
        faces.append((0, 1 + j, 1 + (j + 1) % seg))
    for k in range(1, rings):
        a0 = 1 + (k - 1) * seg; a1 = 1 + k * seg
        for j in range(seg):
            faces.append((a0 + j, a1 + j, a1 + (j + 1) % seg, a0 + (j + 1) % seg))
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = (cx, cy, cz)
    return ob


def main():
    import bpy
    from mathutils import Vector
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v8.blend'))
    room = bpy.data.scenes['Room']; bpy.context.window.scene = room; room.frame_set(60)
    stone_names = [o.name for o in room.objects if o.type == 'MESH' and (o.name.startswith('footing') or o.name.startswith('side_footing') or o.name == 'long_base')]
    # ---- 1. shapes
    for o in room.objects:
        if o.type != 'MESH':
            continue
        n = o.name
        if n in stone_names:
            big = max(o.dimensions) > 3.0
            shape(o, bpy, 0.03, 4 if big else 3, [(0.5, 0.075), (0.14, 0.018)])
        elif n in ('long_wall', 'tall_wall_ground', 'tall_wall_upper', 'long_roof_gable', 'tall_roof_gable', 'tall_roof_gable_back'):
            shape(o, bpy, 0.025, 3, [(0.7, 0.012), (0.2, 0.003)])
        elif n in ('post1', 'post2', 'post3', 'steps'):
            shape(o, bpy, 0.012, 3, [(0.18, 0.005), (0.06, 0.0015)])
        elif n in ('porch_deck', 'side_deck', 'floor_long', 'floor_tall', 'floor_upper'):
            shape(o, bpy, 0.012, 3, [(0.4, 0.006), (0.1, 0.0015)])
    # ---- 2. water bodies where the yard dips (own geometry, not a material)
    dg = bpy.context.evaluated_depsgraph_get()
    terr = bpy.data.objects['P_terrain_ground']; me = terr.evaluated_get(dg).to_mesh()
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    M = np.array(terr.matrix_world)
    wco = co @ M[:3, :3].T + M[:3, 3]
    terr.evaluated_get(dg).to_mesh_clear()
    mins = local_minima(wco, 2.0, 22.0, -1.0, 11.0, n=5)
    print('low spots', [(round(z, 3), round(x, 1), round(y, 1)) for z, x, y, s in mins])
    wm = water_mat()
    puddles = []
    for i, (z, x, y, spread) in enumerate(mins):
        r = 1.6 + 0.6 * min(i, 3) - 1.3 * 0.0
        r = 1.5
        ob = disc('water_%d' % i, x, y, z + 0.035, r, bpy)
        room.collection.objects.link(ob)
        ob.data.materials.append(wm)
        puddles.append((x, y, r))
    # ---- 3. the ground material with the damp fringe around those bodies
    gm = ground8(puddles=tuple(puddles))
    gm.use_fake_user = True
    t = bpy.data.objects['P_terrain_ground']
    if t.data.materials:
        t.data.materials[0] = gm
    else:
        t.data.materials.append(gm)
    for mod in t.modifiers:
        for nd in (mod.node_group.nodes if mod.type == 'NODES' and mod.node_group else []):
            if nd.bl_idname == 'GeometryNodeSetMaterial':
                nd.inputs['Material'].default_value = bpy.data.materials['own_rock']
    print('puddles', [(round(x, 1), round(y, 1), r) for x, y, r in puddles])
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v9.blend'), compress=True)
    print('saved', LAB / 'materials_v9.blend')
    if '--render' in sys.argv:
        cam = room.camera
        for nm, loc, tgt, lens in (('front', (-1.0, -11.0, 2.2), (10.5, 12.5, 3.8), 26.0), ('close', (2.0, 3.0, 2.3), (9.5, 13.5, 3.2), 30.0), ('ground', (4.0, -6.0, 0.9), (12.0, 8.0, 0.2), 35.0)):
            cam.location = loc; cam.data.lens = lens
            d = Vector(tgt) - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
            room.render.filepath = str(LAB / 'renders' / f'geom_v9_{nm}.png')
            t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); print('render', nm, round(time.time() - t0, 1))
        bpy.ops.wm.save_mainfile()


if __name__ == '__main__':
    main()
