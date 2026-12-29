"""Hold the eroded ground at any frame, cheaply (the owner's cost law: 29 Dec 2026, 'don't blow up the geometry budget').

The first hold froze the WHOLE evaluated ground with its instances realized: 2.1 M faces for the ground alone. The right
cut is at the two things the simulation moves: the terrain MESH and the erosion's DROPLET points. Everything the ground
scatters on them (pebbles, stones, vegetation: Distribute Points with static seeds) is deterministic from the frozen
attributes, so it stays live as instances, held and cheap (the ground back to about 150 k faces of mesh plus instances).

Two Switches inside the Terrain group: A after the detailed mesh (False the live mesh, True the frozen mesh proxy),
B on the erosion group's Droplets output (False the live droplets, True the frozen droplet proxy). Group inputs on the
ground's modifier: Freeze Sim, Frozen State (mesh proxy), Frozen Droplets (points proxy), Hold Frame. The handler saved in
the .blend re-takes both snapshots when Hold Frame changes.

    PYTHONPATH=src .venv/bin/python scripts/erosion_hold2.py out/room/lab/materials_v44.blend --frame 120
    PYTHONPATH=src .venv/bin/python scripts/erosion_hold2.py out/room/lab/materials_v44.blend --unlock
"""
import os, sys
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
path = args[0]
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; live = scn.objects['P_terrain_ground']; m = live.modifiers['GN']; T = m.node_group; TN = T.nodes; TL = T.links
g = [n for n in TN if n.bl_idname == 'GeometryNodeGroup' and n.node_tree and any(x.bl_idname == 'GeometryNodeSimulationOutput' for x in n.node_tree.nodes)][0]
nt = g.node_tree
# the earlier hold's switch and proxies come out
go = [n for n in TN if n.bl_idname == 'NodeGroupOutput'][0]
for nm in ('Freeze Switch', 'Frozen State Info', 'Frozen Droplets Info', 'Mesh Freeze Switch', 'Hold Realize'):
    if nm in TN: TN.remove(TN[nm])
for l in list(go.inputs['Geometry'].links): TL.remove(l)
TL.new(TN['Join Geometry.004'].outputs['Geometry'], go.inputs['Geometry'])
for nm in ('Erosion_Frozen_Cache', 'Erosion_Frozen_Droplets', 'Erosion_Frozen_Mesh'):
    o = scn.objects.get(nm)
    if o is not None: bpy.data.objects.remove(o, do_unlink=True)
live.hide_render = False; live.hide_set(False)
tgi = [n for n in TN if n.bl_idname == 'NodeGroupInput'][0]
for name, stype in (('Freeze Sim', 'NodeSocketBool'), ('Frozen State', 'NodeSocketObject'), ('Frozen Droplets', 'NodeSocketObject'), ('Hold Frame', 'NodeSocketInt')):
    if name not in [s.name for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT']:
        T.interface.new_socket(name=name, in_out='INPUT', socket_type=stype)
for s in T.interface.items_tree:
    if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT' and s.name == 'Hold Frame': s.description = 'Read by the frame-change handler saved in this .blend: change it, step one frame, the ground re-freezes at that frame'
# Switch A: the EROSION GROUP's geometry output, before the detail passes (which recompute deterministically on it)
mesh_src = g.outputs['Geometry']
swA = TN.new('GeometryNodeSwitch'); swA.name = 'Mesh Freeze Switch'; swA.input_type = 'GEOMETRY'; swA.label = 'Freeze Sim (erosion mesh): True the frozen erosion state, False the live simulation'
oiA = TN.new('GeometryNodeObjectInfo'); oiA.name = 'Frozen State Info'; oiA.label = 'the frozen erosion state (before the detail passes)'; oiA.transform_space = 'RELATIVE'
for l in list(mesh_src.links):                      # every consumer of the erosion output now reads through the switch
    if l.to_node in (swA, oiA): continue
    dst = l.to_socket; TL.remove(l); TL.new(swA.outputs[0], dst)
TL.new(mesh_src, swA.inputs['False']); TL.new(oiA.outputs['Geometry'], swA.inputs['True']); TL.new(tgi.outputs['Freeze Sim'], swA.inputs['Switch']); TL.new(tgi.outputs['Frozen State'], oiA.inputs['Object'])
if TN['Set Shade Smooth'].inputs['Geometry'].links == []: TL.new(TN['Store Named Attribute.017'].outputs['Geometry'], TN['Set Shade Smooth'].inputs['Geometry'])
# Switch B: the erosion group's droplets
drop_src = g.outputs['Droplets']
swB = TN.new('GeometryNodeSwitch'); swB.name = 'Freeze Switch'; swB.input_type = 'GEOMETRY'; swB.label = 'Freeze Sim (droplets): True the frozen droplet points, False the live simulation'
oiB = TN.new('GeometryNodeObjectInfo'); oiB.name = 'Frozen Droplets Info'; oiB.label = 'the frozen droplet points'; oiB.transform_space = 'RELATIVE'
for l in list(drop_src.links):
    if l.to_node in (swB, oiB): continue
    dst = l.to_socket; TL.remove(l); TL.new(swB.outputs[0], dst)
TL.new(drop_src, swB.inputs['False']); TL.new(oiB.outputs['Geometry'], swB.inputs['True']); TL.new(tgi.outputs['Freeze Sim'], swB.inputs['Switch']); TL.new(tgi.outputs['Frozen Droplets'], oiB.inputs['Object'])


def sid(name): return [s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT' and s.name == name][0]
def set_input(name, value):
    m.properties.inputs[sid(name)]['value'] = value; live.update_tag()
set_input('Freeze Sim', False); bpy.context.view_layer.update()


def snapshot(frame):
    """Walk the live simulation to the frame; copy its terrain MESH and its DROPLET points into two hidden proxies."""
    set_input('Freeze Sim', False)
    for f in range(1, frame + 1): scn.frame_set(f)          # a simulation zone advances only frame by frame
    bpy.context.view_layer.update()
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    TL.new(g.outputs['Geometry'], go.inputs['Geometry']); live.update_tag(); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg)
    meA = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg); meA.name = 'Erosion_Frozen_Mesh'      # the erosion state before the detail passes
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    p2v = TN.new('GeometryNodePointsToVertices')                       # points are not a mesh: capture them as vertices, attributes kept
    TL.new(g.outputs['Droplets'], p2v.inputs['Points']); TL.new(p2v.outputs['Mesh'], go.inputs['Geometry']); live.update_tag(); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg)
    meB = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg); meB.name = 'Erosion_Frozen_Droplets'
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    TL.new(TN['Join Geometry.004'].outputs['Geometry'], go.inputs['Geometry']); TN.remove(p2v); live.update_tag()
    proxies = []
    for name, me in (('Erosion_Frozen_Cache', meA), ('Erosion_Frozen_Droplets', meB)):
        p = scn.objects.get(name)
        if p is not None:
            old = p.data; p.data = me; bpy.data.meshes.remove(old)
        else:
            p = bpy.data.objects.new(name, me)
            for c in live.users_collection: c.objects.link(p)
        p.matrix_world = live.matrix_world.copy(); p.data.materials.clear()
        for s in live.material_slots: p.data.materials.append(s.material)
        p.hide_render = True; p.hide_set(True); p.visible_camera = False
        proxies.append(p)
    return proxies


HANDLER = '''"""Saved inside the .blend (Register on): when Hold Frame changes, re-freeze the terrain mesh and the droplet points at
that frame (two small proxies read through two Switches; the scatter stays live instances on them, deterministic)."""
import bpy

def erosion_hold_handler(scene, depsgraph=None):
    if getattr(bpy.app.driver_namespace, '_erosion_hold_busy', False): return
    obj = bpy.data.objects.get('P_terrain_ground')
    if obj is None: return
    mod = obj.modifiers.get('GN'); T = mod.node_group
    ids = {s.name: s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    if 'Hold Frame' not in ids: return
    hold = int(mod.properties.inputs[ids['Hold Frame']]['value'])
    if hold <= 0 or hold == scene.get('erosion_hold_frame', -1): return
    bpy.app.driver_namespace['_erosion_hold_busy'] = True
    try:
        TN = T.nodes; TL = T.links; go = [n for n in TN if n.bl_idname == 'NodeGroupOutput'][0]
        grp = [n for n in TN if n.bl_idname == 'GeometryNodeGroup' and n.node_tree and any(x.bl_idname == 'GeometryNodeSimulationOutput' for x in n.node_tree.nodes)][0]
        mod.properties.inputs[ids['Freeze Sim']]['value'] = False; obj.update_tag()
        for f in range(1, hold + 1): scene.frame_set(f)
        scene.frame_set(hold); bpy.context.view_layer.update()
        for l in list(go.inputs['Geometry'].links): TL.remove(l)
        TL.new(grp.outputs['Geometry'], go.inputs['Geometry']); obj.update_tag(); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg)
        meshes = [('Erosion_Frozen_Cache', bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg))]
        for l in list(go.inputs['Geometry'].links): TL.remove(l)
        p2v = TN.new('GeometryNodePointsToVertices')
        TL.new(grp.outputs['Droplets'], p2v.inputs['Points']); TL.new(p2v.outputs['Mesh'], go.inputs['Geometry']); obj.update_tag(); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg)
        meshes.append(('Erosion_Frozen_Droplets', bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)))
        for l in list(go.inputs['Geometry'].links): TL.remove(l)
        TL.new(TN['Join Geometry.004'].outputs['Geometry'], go.inputs['Geometry']); TN.remove(p2v); obj.update_tag()
        for name, me in meshes:
            p = bpy.data.objects.get(name)
            if p is None:
                p = bpy.data.objects.new(name, me)
                for c in obj.users_collection: c.objects.link(p)
            else:
                old = p.data; p.data = me; bpy.data.meshes.remove(old)
            p.matrix_world = obj.matrix_world.copy(); p.data.materials.clear()
            for s in obj.material_slots: p.data.materials.append(s.material)
            p.hide_render = True; p.hide_set(True); p.visible_camera = False
        mod.properties.inputs[ids['Frozen State']]['value'] = bpy.data.objects['Erosion_Frozen_Cache']
        mod.properties.inputs[ids['Frozen Droplets']]['value'] = bpy.data.objects['Erosion_Frozen_Droplets']
        mod.properties.inputs[ids['Freeze Sim']]['value'] = True
        obj.update_tag(); scene['erosion_hold_frame'] = hold
    finally:
        bpy.app.driver_namespace['_erosion_hold_busy'] = False

for h in list(bpy.app.handlers.frame_change_pre):
    if getattr(h, '__name__', '') == 'erosion_hold_handler': bpy.app.handlers.frame_change_pre.remove(h)
bpy.app.handlers.frame_change_pre.append(erosion_hold_handler)
'''
txt = bpy.data.texts.get('erosion_hold_handler.py') or bpy.data.texts.new('erosion_hold_handler.py')
txt.clear(); txt.write(HANDLER); txt.use_module = True


def state(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = ev.to_mesh(); nv = len(me.vertices); nf = len(me.polygons)
    inst = [(tuple(round(v, 3) for v in i.matrix_world.translation), i.object.original.name if i.object else None) for i in dg.object_instances if i.is_instance and i.parent and i.parent.original == live]
    ev.to_mesh_clear(); import hashlib
    h = hashlib.sha1(repr(sorted(inst)).encode()).hexdigest()[:10]
    return (nv, nf, len(inst), h)


if '--unlock' in args:
    set_input('Freeze Sim', False); set_input('Hold Frame', 0); scn['erosion_hold_frame'] = 0
    print('HOLD unlocked: live simulation', flush=True)
else:
    frame = int(args[args.index('--frame') + 1]) if '--frame' in args else 60
    pA, pB = snapshot(frame)
    set_input('Frozen State', pA); set_input('Frozen Droplets', pB); set_input('Hold Frame', frame); set_input('Freeze Sim', True); scn['erosion_hold_frame'] = frame
    st = {f: state(f) for f in (1, 30, 150)}
    print('HOLD frame', frame, '| mesh verts', pA.data.vertices and len(pA.data.vertices), '| droplet verts', len(pB.data.vertices), '| per frame (mesh verts, faces, instances, instance-position hash):', st, '|', 'HELD: mesh, faces, every instance position identical' if len(set(st.values())) == 1 else 'NOT HELD', flush=True)
scn.frame_set(120); bpy.ops.wm.save_as_mainfile(filepath=path)
print('HOLD saved', path, flush=True)