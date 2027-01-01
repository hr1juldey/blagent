"""Clay render of the plinth_close view (geometry only: every stone material replaced by a plain grey) to see whether the
BL_StoneRelief geometry reads: joints recessed, faces out of plane. usage: python scripts/clay_plinth.py <blend> <out.png>"""
import sys, math, pathlib, time
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ROOT = pathlib.Path(_ROOT)
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from mathutils import Vector
blend, outp = sys.argv[1], sys.argv[2]
bpy.ops.wm.open_mainfile(filepath=blend)
scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
ms = [m for m in bpy.data.materials if m.name.startswith('stone_plinth')]
clay = bpy.data.materials.new('clay'); clay.use_nodes = True
clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.55, 0.52, 0.48, 1); clay.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8
for o in scn.objects:
    for s in o.material_slots:
        if s.material in ms:
            s.material = clay
    if o.type == 'MESH' and 'BL_StoneRelief' in o.modifiers:
        print(o.name, 'scale', [round(v, 3) for v in o.scale], 'level', o.modifiers['BL_StoneRelief'].properties.inputs['Socket_6']['value'] if 'Socket_6' in o.modifiers['BL_StoneRelief'].properties.inputs else '?')
camd = bpy.data.cameras.new('ClayCam'); cam = bpy.data.objects.new('ClayCam', camd); scn.collection.objects.link(cam)
cam.location = (7.1, 10.45, 0.72); cam.rotation_euler = (math.radians(88), 0, 0); camd.lens = 35; scn.camera = cam
scn.render.engine = 'CYCLES'; scn.cycles.device = 'CPU'; scn.render.threads_mode = 'FIXED'; scn.render.threads = 8
scn.cycles.samples = 24; scn.cycles.use_denoising = True; scn.cycles.denoiser = 'OPENIMAGEDENOISE'; scn.cycles.denoising_use_gpu = False
scn.render.resolution_x = 1280; scn.render.resolution_y = 720; scn.render.resolution_percentage = 100
scn.render.image_settings.file_format = 'PNG'; scn.view_settings.exposure = 0.3; scn.render.filepath = outp
if len(sys.argv) > 4 and sys.argv[4] == 'flip':          # hypothesis (29 Dec): the raking clay shows RAISED ridges on the cell borders -> flip the recess sign
    for o in scn.objects:
        if o.type == 'MESH' and 'BL_StoneRelief' in o.modifiers:
            m = o.modifiers['BL_StoneRelief']; ng = m.node_group
            ident = next(s.identifier for s in ng.interface.items_tree if getattr(s, 'in_out', '') == 'INPUT' and s.name == 'Recess')
            m.properties.inputs[ident]['value'] = -0.012
    print('recess flipped to -0.012')
if len(sys.argv) > 3 and sys.argv[3].startswith('rake'):   # the sun lives in the World's Sky Texture (no light objects): rake it along the wall
    for n in scn.world.node_tree.nodes:
        if n.bl_idname == 'ShaderNodeTexSky':
            n.sun_elevation = math.radians(8.0); n.sun_rotation = math.radians(float(sys.argv[3][4:] or 90))
            print('sky sun -> elevation 8, rotation', n.sun_rotation)
dg = bpy.context.evaluated_depsgraph_get()
o = bpy.data.objects['long_base']; ev = o.evaluated_get(dg); me = ev.to_mesh()
co = [o.matrix_world @ v.co for v in me.vertices]
print('long_base evaluated faces', len(me.polygons), 'world z range %.3f..%.3f' % (min(c.z for c in co), max(c.z for c in co)), 'y range %.3f..%.3f' % (min(c.y for c in co), max(c.y for c in co)))
ev.to_mesh_clear()
t0 = time.time(); bpy.ops.render.render(write_still=True); print('CLAY %.0fs %s' % (time.time() - t0, outp))
