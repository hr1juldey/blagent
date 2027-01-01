"""The validation loop, inside Blender, for ANY scene (sent after geom.py, which supplies Body, BOX_TRIS, box_verts, gap,
check). One rule, no case list:

  an object that fills a hole (asset window or door, or a custom property 'void') owns a KEEP-OUT VOLUME: its own local
  box, grown 2 mm in the wall's plane and `void_reach` (12 cm) out of both wall faces. No other body may be in it.

It does not matter what is in the way (a wall panel, a frame member, a rail, a plank layer, a plain block, a neighbour):
the check reads the BUILT triangles, and the fix is one generic modifier, VoidCarve (realize, boolean difference with the
void boxes), put last on whatever intrudes. Mesh data is never edited: deleting the modifier undoes it."""
import bpy, json
import numpy as np

VOID_ASSETS = ('window', 'door')
CARVE = 'VoidCarve'
MARGIN, REACH = 0.002, 0.12            # just inside the builders' 3 mm cut (TOL.cut), so a correct cut reads clean

def _fills(o):
    return o.get('asset') in VOID_ASSETS or bool(o.get('void'))

def _helper(o):
    return o.get('kind') == 'data' or o.type != 'MESH' or o.hide_get() or o.hide_viewport

def _tris(me, matrix):
    me.calc_loop_triangles()
    return [list(matrix @ v.co) for v in me.vertices], [list(t.vertices) for t in me.loop_triangles]

def _islands(owner, v, t):
    parent = list(range(len(v)))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for tri in t:
        a = find(tri[0])
        for k in tri[1:]:
            parent[find(k)] = a
    groups = {}
    for tri in t:
        groups.setdefault(find(tri[0]), []).append(tri)
    for ts in groups.values():
        used = sorted({k for tri in ts for k in tri}); at = {k: i for i, k in enumerate(used)}
        yield Body(owner, [v[k] for k in used], [[at[k] for k in tri] for tri in ts])

def bodies(scene):
    """every visible built island in world space, instances included"""
    layer = scene.view_layers[0]
    with bpy.context.temp_override(scene=scene, view_layer=layer):
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    mine = {o.name for o in scene.objects if not _helper(o)}
    out = []
    for i in dg.object_instances:
        top = i.parent.original if i.is_instance and i.parent else i.object.original
        if top.name not in mine:
            continue
        ob = i.object
        if ob.type != 'MESH':
            continue
        me = ob.data if i.is_instance else ob.to_mesh()
        if me is not None and len(me.polygons):
            out.extend(_islands(top.name, *_tris(me, i.matrix_world)))
        if not i.is_instance:
            ob.to_mesh_clear()
    return out

def voids(scene, parts):
    """{filler name: Body of its keep-out box}. The wall's normal is the thinner of the filler's local x and y."""
    out = {}
    for o in scene.objects:
        if _helper(o) or not _fills(o):
            continue
        mine = [b.v for b in parts if b.name == o.name]
        if not mine:
            continue
        inv = np.array(o.matrix_world.inverted())
        local = np.concatenate(mine) @ inv[:3, :3].T + inv[:3, 3]; lo, hi = local.min(0), local.max(0)
        axis = int(o.get('void_axis', 0 if hi[0] - lo[0] < hi[1] - lo[1] else 1))
        grow = np.full(3, float(o.get('void_margin', MARGIN))); grow[axis] = float(o.get('void_reach', REACH))
        m = np.array(o.matrix_world)
        corners = box_verts((lo + hi) / 2, hi - lo + 2 * grow) @ m[:3, :3].T + m[:3, 3]
        out[o.name] = Body(o.name, corners, BOX_TRIS)
    return out

def intrusions(scene, parts, holes):
    """[(void's owner, intruder, islands, worst mm)]"""
    found = {}
    fillers = set(holes)
    for name, hole in holes.items():
        for b in parts:
            if b.owner == name or (b.hi <= hole.lo).any() or (b.lo >= hole.hi).any():
                continue
            g = gap(hole, b, limit=0.001)
            if g < -0.0005:
                key = (name, b.owner, b.owner in fillers)
                n, worst = found.get(key, (0, 0.0))
                found[key] = (n + 1, min(worst, g))
    return [dict(void=a, by=b, islands=n, mm=round(-g * 1000, 1), overlapping_opening=f) for (a, b, f), (n, g) in sorted(found.items())]

def _closed(parts, name):
    for b in (b for b in parts if b.name == name):
        e = np.sort(np.concatenate([b.t[:, [0, 1]], b.t[:, [1, 2]], b.t[:, [2, 0]]]), axis=1)
        if (np.unique(e, axis=0, return_counts=True)[1] != 2).any():
            return False
    return True

def _carve_group(solver):
    name = f'{CARVE}_{solver}'
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Cutter', in_out='INPUT', socket_type='NodeSocketObject')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    new = g.nodes.new
    gi, go, real = new('NodeGroupInput'), new('NodeGroupOutput'), new('GeometryNodeRealizeInstances')
    info, cut = new('GeometryNodeObjectInfo'), new('GeometryNodeMeshBoolean')
    info.transform_space = 'RELATIVE'; cut.operation = 'DIFFERENCE'; cut.solver = solver
    for i, n in enumerate((gi, real, info, cut, go)):
        n.location = (i * 220, -200 if n == info else 0)
    link = g.links.new
    link(gi.outputs['Geometry'], real.inputs['Geometry']); link(gi.outputs['Cutter'], info.inputs['Object'])
    link(real.outputs['Geometry'], cut.inputs['Mesh 1']); link(info.outputs['Geometry'], cut.inputs['Mesh 2'])
    if solver == 'EXACT' and 'Self Intersection' in cut.inputs:
        cut.inputs['Self Intersection'].default_value = True
    link(cut.outputs['Mesh'], go.inputs['Geometry'])
    return g

def uncarve(scene):
    for o in list(scene.objects):
        if o.get('carve_cutter'):
            me = o.data; bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(me)
        elif o.type == 'MESH':
            for m in [m for m in o.modifiers if m.name.startswith(CARVE)]:
                o.modifiers.remove(m)

def carve(scene, rows, holes, parts):
    """one cutter and one modifier per intruding object; openings themselves are never cut"""
    todo = {}
    for r in rows:
        if not r['overlapping_opening']:
            todo.setdefault(r['by'], []).append(r['void'])
    for name, names in todo.items():
        verts, faces = [], []
        for n in names:
            base = len(verts)
            verts += holes[n].v.tolist()
            # a mirrored target sees the cutter inside out (difference turns into intersection): wind it the other way
            faces += ((BOX_TRIS[:, ::-1] if scene.objects[name].matrix_world.determinant() < 0 else BOX_TRIS) + base).tolist()
        me = bpy.data.meshes.new('cutter_' + name); me.from_pydata(verts, [], faces); me.update()
        cutter = bpy.data.objects.new(me.name, me)
        scene.objects[name].users_collection[0].objects.link(cutter)      # filed beside its target (the audit counts master-collection objects)
        cutter['kind'] = 'data'; cutter['carve_cutter'] = True; cutter['on'] = scene.objects[name].get('on', name)
        cutter.hide_set(True, view_layer=scene.view_layers[0]); cutter.hide_render = True      # the eye: hide_viewport would empty it
        mod = scene.objects[name].modifiers.new(CARVE, 'NODES'); mod.node_group = _carve_group('MANIFOLD' if _closed(parts, name) else 'EXACT')
        sock = next(i.identifier for i in mod.node_group.interface.items_tree if i.name == 'Cutter')
        getattr(mod.properties.inputs, sock).value = cutter
    return sorted(todo)

def validate(scene='Room', fix=False, collisions=False):
    """-> dict. fix: carve, then MEASURE AGAIN on the carved mesh; what is still inside is reported, never assumed gone."""
    sc = bpy.data.scenes.get(scene) or bpy.context.scene
    if fix:
        uncarve(sc)                                              # idempotent: the holes follow the openings as they move
    parts = bodies(sc)
    holes = voids(sc, parts)
    before = intrusions(sc, parts, holes)
    out = dict(openings=len(holes), before=before, carved=[])
    if fix and before:
        out['carved'] = carve(sc, before, holes, parts)
        parts = bodies(sc)
    out['left'] = intrusions(sc, parts, holes) if fix else before
    if collisions:
        out['collisions'] = [r for r in check(parts) if r['gap_mm'] < -0.5]
    out['ok'] = not out['left'] and not out.get('collisions')
    return out
