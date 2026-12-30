"""CPU-only check of the blockout against the camera frames: where each key object lands in the frame (x, y as image fractions)."""
import bpy, os, sys
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)
def probe(scene, cam, names):
    sc = bpy.data.scenes[scene]; co = bpy.data.objects[cam]
    from mathutils import Matrix
    EV = {}
    with bpy.context.temp_override(scene=sc):
        dg = bpy.context.evaluated_depsgraph_get()
        for o in list(sc.objects):
            if o.type == 'MESH':
                ev = o.evaluated_get(dg); me = ev.to_mesh(); EV[o.name] = [ev.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear()
        for i in dg.object_instances:                                   # GN instances: bbox corners of the instanced mesh in world space
            if i.is_instance and i.parent is not None:
                nm = i.parent.original.name; m = i.matrix_world
                EV.setdefault(nm, []).extend([m @ Vector(c) for c in i.object.bound_box])
    co.matrix_world = Matrix.LocRotScale(co.location, co.rotation_euler, co.scale)
    print('FRAME', scene, cam)
    for n in names:
        o = sc.objects.get(n)
        if o is None: print('  missing', n); continue
        pts = EV.get(n) or [o.matrix_world @ Vector(c) for c in o.bound_box]
        fwd = co.matrix_world.to_3x3() @ Vector((0, 0, -1)); org = co.matrix_world.translation
        pts = [p for p in pts if (p - org).dot(fwd) > 0.2]            # only what is in front of the lens
        if not pts: print(f'  {n:22s} behind the camera'); continue
        xs = [world_to_camera_view(sc, co, p).x for p in pts]; ys = [1 - world_to_camera_view(sc, co, p).y for p in pts]
        print(f'  {n:22s} x {min(xs):.2f}..{max(xs):.2f}  y {min(ys):.2f}..{max(ys):.2f}')
probe('Munshi_Ghat', 'KF-03_cam', ['pavilion', 'retaining_wall', 'stall_tarp_0', 'skiff_0', 'flight_down', 'facade_left', 'facade_right', 'palace_left', 'tower_left', 'palace_right', 'tower_right', 'temple_shikhara', 'boat_0', 'boat_1', 'landing', 'bank_far', 'water'])
probe('Munshi_Ghat', 'Munshi_Ghat_cam', ['pavilion', 'retaining_wall', 'palace_left', 'tower_left', 'palace_right', 'tower_right', 'temple_shikhara', 'boat_0', 'flight_down', 'bank_far', 'water'])
probe('Millennium_Park', 'KF-05_cam', ['balustrade', 'lamps', 'bench_0', 'lantern_post_0', 'pavers', 'park_bridge_deck', 'pylon_60', 'pylon_300', 'tree_canopy_0', 'column_0', 'park_water'])
probe('Millennium_Park', 'Millennium_Park_cam', ['balustrade', 'lamps', 'bench_0', 'palm_trunk_0', 'pavers', 'park_bridge_deck', 'pylon_60', 'pylon_300', 'column_0', 'park_water'])
