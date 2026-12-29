"""Cut the erosion loose from the scene clock, without baking (the owner's order, 29 Dec 2026).

The TerrainErosion group ran a Simulation zone: one frame = one pass of the body, the state lived in the timeline (frame 1
un-eroded, frame 60 eroded) and in a packed bake on the ground's modifier. Blender 5 lets Python neither delete that bake
nor dissolve a Simulation zone in background mode (both crash), so: a COPY of the group is made, the Simulation zone is
lifted out of the copy, and a Repeat zone is built around the whole body: Steps passes of terrain and particles in ONE
evaluation. The ground is then a pure function of (base geometry, Steps, Seed, the parameters): the same on every frame,
evaluated once and cached until a control changes. The Terrain group points at the copy; the old group (and its bake) stay
unused for the owner to delete in the Bake panel. Controls on the ground's modifier: Steps, Seed, Substeps.

    PYTHONPATH=src .venv/bin/python scripts/erosion_clock.py out/room/lab/materials_v44.blend [--steps 60]
"""
import hashlib, os, sys, time
import bpy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1]
steps_default = int(sys.argv[sys.argv.index('--steps') + 1]) if '--steps' in sys.argv else 60
bpy.ops.wm.open_mainfile(filepath=path)
scn = bpy.data.scenes['Room']
old = bpy.data.node_groups['TerrainErosion']; T = bpy.data.node_groups['Terrain']
for g in list(bpy.data.node_groups):
    if g.name.startswith('TerrainErosion_StepsClock'):
        for n in T.nodes:                                          # a copy from an earlier run: unhook it first, then drop it
            if n.bl_idname == 'GeometryNodeGroup' and n.node_tree == g: n.node_tree = old
        bpy.data.node_groups.remove(g)
nt = old.copy(); nt.name = 'TerrainErosion_StepsClock'; N = nt.nodes; L = nt.links


def sock(node, which, name):
    for s in getattr(node, which):
        if s.name == name: return s
    return None


# 1. lift the Simulation zone out of the copy
sim_in, sim_out = N['Simulation Input'], N['Simulation Output']
sim_out.state_items.clear()
for name in ('Geometry', 'Particles'):
    si, oi, so_, oo = sock(sim_in, 'inputs', name), sock(sim_in, 'outputs', name), sock(sim_out, 'inputs', name), sock(sim_out, 'outputs', name)
    if si is not None and si.links and oi is not None:
        for l in list(oi.links): L.new(si.links[0].from_socket, l.to_socket)
    if so_ is not None and so_.links and oo is not None:
        for l in list(oo.links): L.new(so_.links[0].from_socket, l.to_socket)
for l in [l for s in sim_out.inputs for l in s.links]: L.remove(l)
N.remove(sim_out); N.remove(sim_in)
# 2. the clock: a Repeat zone around the whole body, Steps passes in one evaluation
ri = N.new('GeometryNodeRepeatInput'); ri.name = 'Steps Repeat Input'; ri.label = 'the clock: Steps passes of the whole body, one evaluation'
ro = N.new('GeometryNodeRepeatOutput'); ro.name = 'Steps Repeat Output'; ro.label = 'end of a pass'
ri.pair_with_output(ro)
ro.repeat_items.new('GEOMETRY', 'Terrain'); ro.repeat_items.new('GEOMETRY', 'Particles')
gi = [n for n in N if n.bl_idname == 'NodeGroupInput'][0]; go = [n for n in N if n.bl_idname == 'NodeGroupOutput'][0]
terr_src, part_src, terr_end, part_end = N['Store Named Attribute.003'], N['Store Named Attribute.007'], N['Set Position.002'], N['Store Named Attribute.020']
for l in list(terr_src.outputs['Geometry'].links):
    if l.to_node != ri: L.new(ri.outputs['Terrain'], l.to_socket)
for l in list(part_src.outputs['Geometry'].links):
    if l.to_node != ri: L.new(ri.outputs['Particles'], l.to_socket)
L.new(terr_src.outputs['Geometry'], ri.inputs['Terrain']); L.new(part_src.outputs['Geometry'], ri.inputs['Particles'])
L.new(terr_end.outputs['Geometry'], ro.inputs['Terrain']); L.new(part_end.outputs['Geometry'], ro.inputs['Particles'])
for l in list(go.inputs['Geometry'].links): L.remove(l)
L.new(ro.outputs['Terrain'], go.inputs['Geometry'])
if go.inputs.get('Droplets') is not None:
    for l in list(go.inputs['Droplets'].links): L.remove(l)
    L.new(ro.outputs['Particles'], go.inputs['Droplets'])
if 'Steps' not in [s.name for s in nt.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT']:
    nt.interface.new_socket(name='Steps', in_out='INPUT', socket_type='NodeSocketInt')
L.new(gi.outputs['Steps'], ri.inputs['Iterations'])
inner = N['Repeat Input']
for l in list(inner.inputs['Iterations'].links): L.remove(l)
L.new(N['Float to Integer.004'].outputs[0], inner.inputs['Iterations'])          # the inner loop stays the particle substeps
for nm in ('Scene Time', 'Scene Time.001', 'Math.081'):
    n = N.get(nm)
    if n is not None and not any(l for s in n.outputs for l in s.links): N.remove(n)
# 3. the Terrain group points at the copy and passes Steps through: the control sits on the ground's modifier
g = [n for n in T.nodes if n.bl_idname == 'GeometryNodeGroup' and n.node_tree == old][0]; g.node_tree = nt
if 'Steps' not in [s.name for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT']:
    T.interface.new_socket(name='Steps', in_out='INPUT', socket_type='NodeSocketInt')
tgi = [n for n in T.nodes if n.bl_idname == 'NodeGroupInput'][0]
if not g.inputs['Steps'].links: L.new(tgi.outputs['Steps'], g.inputs['Steps'])
users = [(o, m) for o in scn.objects for m in o.modifiers if m.type == 'NODES' and getattr(m, 'node_group', None) == T]
sid = [s.identifier for s in T.interface.items_tree if getattr(s, 'item_type', '') == 'SOCKET' and s.in_out == 'INPUT' and s.name == 'Steps'][0]
for o, m in users:
    m.properties.inputs[sid]['value'] = steps_default
    print('GROUND', o.name, 'modifier', m.name, 'Steps =', steps_default, '| bakes', len(m.bakes), flush=True)


def checksum(frame):
    t0 = time.time(); scn.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get(); h = hashlib.sha1(); zs = []
    for o, m in users:
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        for i in range(0, len(me.vertices), 7):
            p = me.vertices[i].co; h.update(b'%.4f%.4f%.4f' % (p.x, p.y, p.z)); zs.append(p.z)
        ev.to_mesh_clear()
    return (h.hexdigest()[:10], round(min(zs), 2), round(max(zs), 2), round(time.time() - t0, 1))


for o, m in users: m.properties.inputs[sid]['value'] = 2
low = checksum(5)
for o, m in users: m.properties.inputs[sid]['value'] = steps_default * 4
high = checksum(5)
for o, m in users: m.properties.inputs[sid]['value'] = steps_default
results = [checksum(f) for f in (1, 60, 7)]
print('CLOCK Steps 2 ->', low, '| Steps', steps_default * 4, '->', high, '|', 'CONTROL WORKS' if low[0] != high[0] else 'CONTROL DEAD', flush=True)
print('CLOCK frames 1, 60, 7 at Steps', steps_default, '->', results, '|', 'FRAME-INDEPENDENT' if len({r[0] for r in results}) == 1 else 'STILL FRAME-DEPENDENT', flush=True)
scn.frame_set(60)
bpy.ops.wm.save_as_mainfile(filepath=path)
print('CLOCK saved', path, flush=True)
