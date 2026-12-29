"""Hold the eroded ground at any frame, as an input of the group, the simulation intact (the owner's order, 29 Dec 2026).

Mechanism, verified in this Blender build (background and GUI): a Switch node at the END of the Terrain group. False is
the live, fully detailed simulation output; True is an Object Info of a frozen proxy ('Erosion_Frozen_Cache', hidden
from rendering). Exposed on the ground's modifier: 'Freeze Sim' (bool), 'Frozen State' (object) and 'Hold Frame' (int).
Changing 'Hold Frame' re-takes the snapshot at that frame through a frame-change handler saved INSIDE the .blend (Text
block 'erosion_hold_handler.py', registered on load), so in the GUI it is one number in the modifier panel; headless,
this script does the same without the handler:

    PYTHONPATH=src .venv/bin/python scripts/erosion_hold.py out/room/lab/materials_v44.blend --frame 450
    PYTHONPATH=src .venv/bin/python scripts/erosion_hold.py out/room/lab/materials_v44.blend --unlock

What did NOT hold here (measured, so nobody retries it blind): the zone's Skip after a frame; zeroing the forces after a
frame; the bake's custom simulation frame range and STILL mode (Gemini's 5.3 recipe) in background evaluation; and the
modifier's 'Pin to Last' (that is about the modifier stack, not the sim). Every modifier input edit must be followed by
obj.update_tag(), or the depsgraph never sees it (the cause of tonight's 'dead controls').
"""
import os, sys
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
path = args[0]
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']; live = scn.objects['P_terrain_ground']; m = live.modifiers['GN']
lock = scn.objects.get('P_terrain_ground_lock')                        # a leftover mesh freeze of the earlier approach hides the live ground: remove it
if lock is not None: bpy.data.objects.remove(lock, do_unlink=True)
live.hide_render = False; live.hide_set(False); live.hide_viewport = False
T = m.node_group; TN = T.nodes; TL = T.links
nt = [n.node_tree for n in TN if n.bl_idname == 'GeometryNodeGroup' and n.node_tree and any(x.bl_idname == 'GeometryNodeSimulationOutput' for x in n.node_tree.nodes)][0]
N = nt.nodes; L = nt.links
# the earlier hold attempts come out of the erosion group: Skip back to the frame-1 compare only, the forces direct again
sim_out = N['Simulation Output']
first = [n for n in N if n.bl_idname == 'FunctionNodeCompare' and n.operation == 'LESS_EQUAL' and n.inputs['B'].default_value == 1.5]
for l in list(sim_out.inputs['Skip'].links): L.remove(l)
if first: L.new(first[0].outputs['Result'], sim_out.inputs['Skip'])
gi = [n for n in N if n.bl_idname == 'NodeGroupInput'][0]
for n in [x for x in N if x.name.startswith('Hold ') or x.name in ('Hold Frame Compare', 'Hold Frame OR', 'Hold Force Factor', 'Hold Force Compare')]:
    for s in n.outputs:
        for l in list(s.links): L.remove(l)
    N.remove(n)
for pname in ('Erosion', 'Deposit', 'Rate', 'Weather', 'Wind', 'WindRemoval', 'Repose'):
    s = gi.outputs.get(pname)
    if s is not None:
        for l in list(s.links):
            if 'x hold factor' in (l.to_node.label or ''): L.remove(l)
        if s.links == [] and pname in [x.name for x in N]:      # the direct consumers were cut by the forces attempt: find them by their label
            for dst in [x for x in N if x.name == pname]:
                for s2 in dst.inputs:
                    if s2.name == pname and not s2.links: L.new(s, s2)

# the Switch and the proxy at the end of the Terrain chain
go = [n for n in TN if n.bl_idname == 'NodeGroupOutput'][0]
tgi = [n for n in TN if n.bl_idname == 'NodeGroupInput'][0]
if 'Freeze Switch' in TN:
    prev = TN['Freeze Switch'].inputs['False'].links[0].from_socket
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    TL.new(prev, go.inputs['Geometry']); TN.remove(TN['Freeze Switch'])
if 'Frozen State Info' in TN: TN.remove(TN['Frozen State Info'])
orig = go.inputs['Geometry'].links[0].from_socket
for l in list(go.inputs['Geometry'].links): TL.remove(l)
sw = TN.new('GeometryNodeSwitch'); sw.name = 'Freeze Switch'; sw.input_type = 'GEOMETRY'; sw.label = 'Freeze Sim: True holds the frozen state, False is the live simulation'
oi = TN.new('GeometryNodeObjectInfo'); oi.name = 'Frozen State Info'; oi.label = 'the frozen erosion state'; oi.transform_space = 'RELATIVE'
TL.new(orig, sw.inputs['False']); TL.new(oi.outputs['Geometry'], sw.inputs['True']); TL.new(sw.outputs[0], go.inputs['Geometry'])
for name, stype in (('Freeze Sim', 'NodeSocketBool'), ('Frozen State', 'NodeSocketObject'), ('Hold Frame', 'NodeSocketInt')):
    if name not in [s.name for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT']:
        T.interface.new_socket(name=name, in_out='INPUT', socket_type=stype)
    for s in T.interface.items_tree:
        if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT' and s.name == name:
            s.description = 'Hold Frame: read by the frame-change handler saved in this .blend (change it, the ground re-freezes at that frame)' if name == 'Hold Frame' else s.description
TL.new(tgi.outputs['Freeze Sim'], sw.inputs['Switch']); TL.new(tgi.outputs['Frozen State'], oi.inputs['Object'])


def sid(name):
    return [s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT' and s.name == name][0]


def set_input(name, value):
    m.properties.inputs[sid(name)]['value'] = value; live.update_tag()


def zr(frame):
    scn.frame_set(frame); dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg); me = ev.to_mesh()
    r = (len(me.vertices), round(min(me.vertices[i].co.z for i in range(0, len(me.vertices), 7)), 2), round(max(me.vertices[i].co.z for i in range(0, len(me.vertices), 7)), 2)) if len(me.vertices) else (0, None, None); ev.to_mesh_clear(); return r


def snapshot(frame):
    """The live simulation walked to the frame through its history, copied into the hidden proxy WITH its instances
    realized (new_from_object keeps only the mesh component: without this the frozen ground loses its pebbles)."""
    set_input('Freeze Sim', False)
    for f in range(1, frame):                                     # step through: a simulation zone only advances frame by frame
        scn.frame_set(f)
    scn.frame_set(frame); bpy.context.view_layer.update()
    go = [n for n in TN if n.bl_idname == 'NodeGroupOutput'][0]; sw = TN['Freeze Switch']
    if 'Hold Realize' not in TN:
        rz = TN.new('GeometryNodeRealizeInstances'); rz.name = 'Hold Realize'; rz.label = 'snapshot only: instances realized'
    rz = TN['Hold Realize']
    for l in list(rz.inputs['Geometry'].links): TL.remove(l)
    TL.new(sw.inputs['False'].links[0].from_socket, rz.inputs['Geometry'])
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    TL.new(rz.outputs['Geometry'], go.inputs['Geometry']); live.update_tag(); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); ev = live.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg); me.name = 'Erosion_Frozen_Cache'
    for l in list(go.inputs['Geometry'].links): TL.remove(l)
    TL.new(sw.outputs[0], go.inputs['Geometry']); TN.remove(rz); live.update_tag()   # back to the switch
    proxy = bpy.data.objects.get('Erosion_Frozen_Cache')
    if proxy is not None:
        old = proxy.data; proxy.data = me; bpy.data.meshes.remove(old)
    else:
        proxy = bpy.data.objects.new('Erosion_Frozen_Cache', me)
        for c in live.users_collection: c.objects.link(proxy)
    proxy.matrix_world = live.matrix_world.copy(); proxy.data.materials.clear()
    for s in live.material_slots: proxy.data.materials.append(s.material)
    for mt in [n.inputs['Material'].default_value for n in nt.nodes if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value]:
        if mt is not None and mt.name not in [m.name for m in proxy.data.materials if m]: proxy.data.materials.append(mt)
    proxy.hide_render = True; proxy.hide_set(True); proxy.visible_camera = False     # hidden everywhere: Object Info still reads it (measured)
    return proxy


HANDLER = '''"""Saved inside the .blend (Register on): when Hold Frame changes, re-freeze the erosion at that frame.
Verified mechanism: a frozen proxy read through the Freeze Switch at the end of the Terrain group."""
import bpy

def erosion_hold_handler(scene, depsgraph=None):
    if getattr(bpy.app.driver_namespace, '_erosion_hold_busy', False): return
    obj = bpy.data.objects.get('P_terrain_ground')
    if obj is None: return
    mod = obj.modifiers.get('GN')
    T = mod.node_group
    ids = {s.name: s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT'}
    if 'Hold Frame' not in ids: return
    hold = int(mod.properties.inputs[ids['Hold Frame']]['value'])
    if hold <= 0 or hold == scene.get('erosion_hold_frame', -1): return
    bpy.app.driver_namespace['_erosion_hold_busy'] = True
    try:
        mod.properties.inputs[ids['Freeze Sim']]['value'] = False; obj.update_tag()     # the live simulation must be what is evaluated while walking to the frame
        for f in range(1, hold): scene.frame_set(f)
        scene.frame_set(hold); bpy.context.view_layer.update()
        TN = T.nodes; TL = T.links; go = [n for n in TN if n.bl_idname == 'NodeGroupOutput'][0]; sw = TN.get('Freeze Switch')
        rz = TN.new('GeometryNodeRealizeInstances'); rz.name = 'Hold Realize'        # instances (pebbles, stones) realized into the snapshot
        TL.new(sw.inputs['False'].links[0].from_socket, rz.inputs['Geometry'])
        for l in list(go.inputs['Geometry'].links): TL.remove(l)
        TL.new(rz.outputs['Geometry'], go.inputs['Geometry']); obj.update_tag(); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        for l in list(go.inputs['Geometry'].links): TL.remove(l)
        TL.new(sw.outputs[0], go.inputs['Geometry']); TN.remove(rz); obj.update_tag()
        proxy = bpy.data.objects.get('Erosion_Frozen_Cache')
        if proxy is None:
            me.name = 'Erosion_Frozen_Cache'; proxy = bpy.data.objects.new('Erosion_Frozen_Cache', me)
            for c in obj.users_collection: c.objects.link(proxy)
        else:
            old = proxy.data; proxy.data = me; bpy.data.meshes.remove(old)
        proxy.matrix_world = obj.matrix_world.copy(); proxy.data.materials.clear()
        for s in obj.material_slots: proxy.data.materials.append(s.material)
        proxy.hide_render = True; proxy.hide_set(True); proxy.visible_camera = False
        mod.properties.inputs[ids['Frozen State']]['value'] = proxy
        mod.properties.inputs[ids['Freeze Sim']]['value'] = True
        obj.update_tag(); scene['erosion_hold_frame'] = hold
    finally:
        bpy.app.driver_namespace['_erosion_hold_busy'] = False

for h in list(bpy.app.handlers.frame_change_pre):
    if getattr(h, '__name__', '') == 'erosion_hold_handler': bpy.app.handlers.frame_change_pre.remove(h)
bpy.app.handlers.frame_change_pre.append(erosion_hold_handler)
'''
txt = bpy.data.texts.get('erosion_hold_handler.py') or bpy.data.texts.new('erosion_hold_handler.py')
txt.clear(); txt.write(HANDLER); txt.use_module = True          # 'Register' in the Text editor: loaded and run when the file opens

if '--unlock' in args:
    set_input('Freeze Sim', False); set_input('Hold Frame', 0); scn['erosion_hold_frame'] = 0
    for f in (1, 30): scn.frame_set(f)
    print('HOLD unlocked: live simulation, frames 1/60 ->', zr(1), zr(60), flush=True)
else:
    frame = int(args[args.index('--frame') + 1]) if '--frame' in args else 60
    proxy = snapshot(frame)
    live_state = zr(frame)
    set_input('Frozen State', proxy); set_input('Hold Frame', frame); set_input('Freeze Sim', True); scn['erosion_hold_frame'] = frame
    checks = {f: zr(f) for f in (1, 30, 150)}
    print('HOLD frame', frame, '| live state at the frame', live_state, '| rendered state at frames', checks, '|', 'HOLDS AT EVERY FRAME' if len(set(checks.values())) == 1 else 'NOT HOLDING', '| proxy materials', [s.material.name if s.material else None for s in proxy.material_slots], flush=True)
    # the handler path, as the GUI will use it: change Hold Frame and change the frame
    set_input('Hold Frame', 30); scn.frame_set(31); bpy.context.view_layer.update()
    print('HOLD handler path: Hold Frame 30 -> frames', {f: zr(f) for f in (1, 90)}, '| scene hold', scn.get('erosion_hold_frame'), flush=True)
    set_input('Hold Frame', frame); scn.frame_set(frame + 1); bpy.context.view_layer.update()
scn.frame_set(60)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('HOLD saved', path, '| modifier inputs: Freeze Sim =', m.properties.inputs[sid('Freeze Sim')]['value'], ', Hold Frame =', m.properties.inputs[sid('Hold Frame')]['value'], ', Frozen State =', m.properties.inputs[sid('Frozen State')]['value'], flush=True)