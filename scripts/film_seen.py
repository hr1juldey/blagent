"""What each camera actually frames: for every *_cam camera, list the scene objects with at least one point-group landing inside the frame.
CPU only, no render. Usage: .venv/bin/python scripts/film_seen.py [camera name filter]"""
import bpy, os, sys
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)
flt = sys.argv[1] if len(sys.argv) > 1 else ''
for sc in bpy.data.scenes:
    if sc.name == 'MASTER': continue
    G = {}
    with bpy.context.temp_override(scene=sc):
        dg = bpy.context.evaluated_depsgraph_get()
        for o in list(sc.objects):
            if o.type == 'MESH':
                ev = o.evaluated_get(dg); me = ev.to_mesh()
                G.setdefault(o.name, []).append([ev.matrix_world @ v.co for v in me.vertices]); ev.to_mesh_clear()
        for i in dg.object_instances:
            if i.is_instance and i.parent is not None:
                m = i.matrix_world
                G.setdefault(i.parent.original.name, []).append([m @ Vector(c) for c in i.object.bound_box])
    for co in [o for o in sc.objects if o.type == 'CAMERA' and o.name.endswith('_cam')]:
        if flt and flt not in co.name: continue
        co.matrix_world = Matrix.LocRotScale(co.location, co.rotation_euler, co.scale)
        fwd = co.matrix_world.to_3x3() @ Vector((0, 0, -1)); org = co.matrix_world.translation
        seen = []
        for nm, groups in G.items():
            hit = False
            for grp in groups:
                if not grp: continue
                if any((p - org).dot(fwd) <= 0.2 for p in grp): continue
                xs = []; ys = []
                for p in grp:
                    v = world_to_camera_view(sc, co, p); xs.append(v.x); ys.append(1 - v.y)
                if max(xs) >= 0 and min(xs) <= 1 and max(ys) >= 0 and min(ys) <= 1:
                    hit = True; break
            if hit: seen.append(nm)
        print(f'SEEN {sc.name} {co.name}: {len(seen)} objects: ' + ', '.join(seen))
