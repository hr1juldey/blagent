"""CPU-only check of the blockout against the camera frames: where each key object lands in the frame (x, y as image fractions).
Per-group projection: a group (the evaluated mesh of an object, or the 8 bbox corners of one GN instance) is projected only when ALL
its points are in front of the lens; partially-behind groups are skipped (the old union-bbox hull was lopsided for arrays passing the camera)."""
import bpy, os
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)


def probe(scene, cam, names):
    sc = bpy.data.scenes[scene]; co = bpy.data.objects[cam]
    G = {}
    with bpy.context.temp_override(scene=sc):
        dg = bpy.context.evaluated_depsgraph_get()
        for o in list(sc.objects):
            if o.type == 'MESH':
                ev = o.evaluated_get(dg); me = ev.to_mesh()
                G.setdefault(o.name, []).append([ev.matrix_world @ v.co for v in me.vertices]); ev.to_mesh_clear()
        for i in dg.object_instances:                                    # GN instances: one group of 8 bbox corners each
            if i.is_instance and i.parent is not None:
                m = i.matrix_world
                G.setdefault(i.parent.original.name, []).append([m @ Vector(c) for c in i.object.bound_box])
    co.matrix_world = Matrix.LocRotScale(co.location, co.rotation_euler, co.scale)
    fwd = co.matrix_world.to_3x3() @ Vector((0, 0, -1)); org = co.matrix_world.translation
    print('FRAME', scene, cam)
    for n in names:
        if n not in G: print('  missing', n); continue
        xs = []; ys = []; kept = 0
        for grp in G[n]:
            if not grp: continue
            if any((p - org).dot(fwd) <= 0.2 for p in grp): continue     # group not fully in front: skip it
            kept += 1
            for p in grp:
                v = world_to_camera_view(sc, co, p); xs.append(v.x); ys.append(1 - v.y)
        if not kept: print(f'  {n:22s} behind the camera'); continue
        print(f'  {n:22s} x {min(xs):.2f}..{max(xs):.2f}  y {min(ys):.2f}..{max(ys):.2f}  ({kept}/{len(G[n])} groups)')


probe('Munshi_Ghat', 'KF-03_cam', ['pavilion', 'retaining_wall', 'stall_tarp_0', 'skiff_0', 'flight_down', 'facade_left', 'facade_right',
                                   'palace_left', 'tower_left', 'palace_right', 'tower_right', 'temple_shikhara', 'boat_0', 'boat_1', 'landing',
                                   'bank_far', 'water'])
probe('Munshi_Ghat', 'Munshi_Ghat_cam', ['pavilion', 'retaining_wall', 'palace_left', 'tower_left', 'palace_right', 'tower_right',
                                         'temple_shikhara', 'boat_0', 'flight_down', 'bank_far', 'water'])
probe('Millennium_Park', 'KF-05_cam', ['balustrade', 'lamps', 'bench_0', 'lantern_post_0', 'pavers', 'park_bridge_deck', 'pylon_60',
                                       'pylon_300', 'tree_canopy_0', 'column_0', 'park_water'])
probe('Millennium_Park', 'Millennium_Park_cam', ['balustrade', 'lamps', 'bench_0', 'palm_trunk_0', 'pavers', 'park_bridge_deck',
                                                 'pylon_60', 'pylon_300', 'column_0', 'park_water'])

probe('Munshi_Ghat', 'KF-02_cam', ['flight_down', 'landing', 'water', 'pavilion'])
probe('Millennium_Park', 'KF-12_cam', ['lantern_post_2', 'lantern_2', 'park_bridge_deck', 'pylon_60'])
probe('Munshi_Ghat', 'KF-13_cam', ['landing', 'flight_down', 'water', 'pavilion', 'flight_mid', 'flight_top'])
probe('Munshi_Ghat', 'KF-32_cam', ['boat_canopy_0', 'boat_0', 'skiff_0', 'bank_far', 'water'])
probe('Munshi_Ghat', 'KF-07_cam', ['flight_down', 'pavilion', 'bank_far', 'water', 'boat_0'])
probe('Munshi_Ghat', 'KF-15_cam', ['palace_right', 'facade_right', 'retaining_wall', 'tower_right', 'palace_left'])
probe('Munshi_Ghat', 'KF-20_cam', ['flight_down', 'boat_0', 'boat_canopy_0', 'bank_far', 'pavilion'])
