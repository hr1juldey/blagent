"""CPU cost read of the film file: evaluated faces per scene and the arch walls' face counts (proof the multifoil cuts landed)."""
import bpy, os
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)
for sc in bpy.data.scenes:
    with bpy.context.temp_override(scene=sc):
        dg = bpy.context.evaluated_depsgraph_get()
    tot = 0; worst = (0, '')
    for o in sc.objects:
        if o.type != 'MESH': continue
        me = o.evaluated_get(dg).to_mesh(); n = len(me.polygons); tot += n
        if n > worst[0]: worst = (n, o.name)
        o.evaluated_get(dg).to_mesh_clear()
    print(f'COST {sc.name}: objects {len(sc.objects)}, faces {tot}, heaviest {worst[1]} {worst[0]}')
sc = bpy.data.scenes['Munshi_Ghat']
for n in ('pavilion_front', 'pavilion_side_0', 'boat_0'):
    with bpy.context.temp_override(scene=sc):
        o = sc.objects[n]; me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    print('CHK', n, 'faces', len(me.polygons), 'verts', len(me.vertices))
