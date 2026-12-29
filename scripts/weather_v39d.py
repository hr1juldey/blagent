"""Pass v39d (29 Dec 2026): v39b with the joint band that actually exists: distance-to-edge = (F2 - F1) / 2, since the Voronoi node's DISTANCE_TO_EDGE output reads 0 inside Geometry Nodes on this build (v39b/v39c had no joint band at all; the judge saw only the per-cell face steps as raised lines). Was: hypothesis B, the joints are geometry, not a bump.
The judge read the plinth's joints as "thin ink lines" in v37 and v38: a 12 mm recess drawn by a Bump node under a
near-frontal light does not shade. Real joints are geometry: this pass adds a Geometry Nodes modifier (BL_StoneRelief)
after the stone objects' existing stack that mirrors the claim's lattice in GEOMETRY: Voronoi distance-to-edge on the same
scaled object coordinate (pitch .22 m, stretch z .5), an 18 mm joint band pushed 12 mm in along the normal, and a per-cell
random face offset of +-3 mm (Voronoi F1 colour), on a subdivided mesh (long_base level 9 = 1.5 cm cells; footings level 7).
The shader claim stays v38 (its own recess now doubles as the mortar's own surface relief). Builds materials_v39d.blend.
"""
import math, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from mathutils import Vector

LAB = ROOT / 'out' / 'room' / 'lab'
SIZE, STRETCH_Z, JOINT, RECESS, FACE = 0.22, 0.5, 0.018, 0.012, 0.006


def stone_relief_group():
    ng = bpy.data.node_groups.get('BL_StoneRelief')
    if ng:
        return ng
    ng = bpy.data.node_groups.new('BL_StoneRelief', 'GeometryNodeTree')
    ng.description = 'Rubble joints and faces as geometry: Voronoi distance-to-edge on the claim\'s scaled object coordinate (pitch, stretch z), joint band recessed, per-cell face offset.'
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')          # FIRST: the geometry input leads, or the modifier feeds nothing (measured 29 Dec)
    for name, st, default in (('Size', 'NodeSocketFloat', SIZE), ('Stretch Z', 'NodeSocketFloat', STRETCH_Z), ('Joint', 'NodeSocketFloat', JOINT),
                              ('Recess', 'NodeSocketFloat', RECESS), ('Face', 'NodeSocketFloat', FACE), ('Level', 'NodeSocketInt', 3)):   # 7+ returns EMPTY geometry from Subdivide Mesh (measured 29 Dec)
        s = ng.interface.new_socket(name, in_out='INPUT', socket_type=st); s.default_value = default
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = ng.nodes; L = ng.links
    gi = n.new('NodeGroupInput'); go = n.new('NodeGroupOutput')
    sub = n.new('GeometryNodeSubdivideMesh'); L.new(gi.outputs['Geometry'], sub.inputs['Mesh']); L.new(gi.outputs['Level'], sub.inputs['Level'])
    pos = n.new('GeometryNodeInputPosition')
    scale = n.new('ShaderNodeCombineXYZ')
    for i, sock in enumerate(('Size', 'Size', 'Stretch Z')):
        m = n.new('ShaderNodeMath'); m.operation = 'DIVIDE'; m.inputs[0].default_value = 1.0; L.new(gi.outputs[sock], m.inputs[1]); L.new(m.outputs[0], scale.inputs[i])
    vm = n.new('ShaderNodeVectorMath'); vm.operation = 'MULTIPLY'; L.new(pos.outputs[0], vm.inputs[0]); L.new(scale.outputs[0], vm.inputs[1])
    edge = n.new('ShaderNodeTexVoronoi'); edge.feature = 'F1'; edge.inputs['Scale'].default_value = 1.0; edge.inputs['Randomness'].default_value = 1.0
    L.new(vm.outputs[0], edge.inputs['Vector'])
    edge2 = n.new('ShaderNodeTexVoronoi'); edge2.feature = 'F2'; edge2.inputs['Scale'].default_value = 1.0; edge2.inputs['Randomness'].default_value = 1.0
    L.new(vm.outputs[0], edge2.inputs['Vector'])
    # distance to the cell edge = (F2 - F1) / 2 (measured 29 Dec: the Voronoi node's DISTANCE_TO_EDGE output reads 0 inside
    # Geometry Nodes on this build, so the joint band never existed in v39b/v39c; F1 and F2 distances do evaluate)
    half = n.new('ShaderNodeMath'); half.operation = 'SUBTRACT'; L.new(edge2.outputs['Distance'], half.inputs[0]); L.new(edge.outputs['Distance'], half.inputs[1])
    edge_d = n.new('ShaderNodeMath'); edge_d.operation = 'MULTIPLY'; L.new(half.outputs[0], edge_d.inputs[0]); edge_d.inputs[1].default_value = 0.5
    ws = n.new('ShaderNodeMath'); ws.operation = 'DIVIDE'; L.new(gi.outputs['Joint'], ws.inputs[0]); L.new(gi.outputs['Size'], ws.inputs[1])      # joint width in scaled units
    mr = n.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs['From Min'].default_value = 0.0
    L.new(ws.outputs[0], mr.inputs['From Max']); mr.inputs['To Min'].default_value = 1.0; mr.inputs['To Max'].default_value = 0.0
    L.new(edge_d.outputs[0], mr.inputs['Value'])                                                                                         # 1 in the joint band, 0 on the face
    cell = n.new('ShaderNodeTexVoronoi'); cell.feature = 'F1'; cell.inputs['Scale'].default_value = 1.0; cell.inputs['Randomness'].default_value = 1.0
    L.new(vm.outputs[0], cell.inputs['Vector'])
    try:
        sep = n.new('FunctionNodeSeparateColor'); L.new(cell.outputs['Color'], sep.inputs[0]); cellv = sep.outputs[0]   # the cell colour's red is a random per-cell value
    except RuntimeError:                                                                                                                 # last resort: luminance by hand
        sep = n.new('ShaderNodeSeparateXYZ'); L.new(cell.outputs['Color'], sep.inputs[0]); cellv = sep.outputs[0]
    face = n.new('ShaderNodeMath'); face.operation = 'MULTIPLY_ADD'; L.new(cellv, face.inputs[0]); face.inputs[1].default_value = FACE; face.inputs[2].default_value = -FACE / 2   # (v-.5)*Face
    inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(mr.outputs[0], inv.inputs[1])
    face_f = n.new('ShaderNodeMath'); face_f.operation = 'MULTIPLY'; L.new(face.outputs[0], face_f.inputs[0]); L.new(inv.outputs[0], face_f.inputs[1])
    rec = n.new('ShaderNodeMath'); rec.operation = 'MULTIPLY'; L.new(mr.outputs[0], rec.inputs[0]); L.new(gi.outputs['Recess'], rec.inputs[1])
    tot = n.new('ShaderNodeMath'); tot.operation = 'SUBTRACT'; L.new(face_f.outputs[0], tot.inputs[0]); L.new(rec.outputs[0], tot.inputs[1])
    nrm = n.new('GeometryNodeInputNormal')
    off = n.new('ShaderNodeVectorMath'); off.operation = 'SCALE'; L.new(nrm.outputs[0], off.inputs[0]); L.new(tot.outputs[0], off.inputs['Scale'])
    sp = n.new('GeometryNodeSetPosition'); L.new(sub.outputs['Mesh'], sp.inputs['Geometry']); L.new(off.outputs[0], sp.inputs['Offset'])
    L.new(sp.outputs['Geometry'], go.inputs['Geometry'])
    return ng


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v38.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    ng = stone_relief_group()
    ms = bpy.data.materials.get('stone_plinth_v38')
    added = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in sc.objects:
        if o.type == 'MESH' and any(s.material is ms for s in o.material_slots):
            mod = o.modifiers.new('BL_StoneRelief', 'NODES'); mod.node_group = ng
            mod.show_viewport = False; dg.update()
            ev = o.evaluated_get(dg); me = ev.to_mesh(); nf = max(len(me.polygons), 6); ev.to_mesh_clear()
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            longest = max(max(v[i] for v in bb) - min(v[i] for v in bb) for i in range(3))
            along = (nf / 6.0) ** 0.5                                   # faces along an edge of a box-ish mesh
            level = max(0, min(5, int(math.ceil(math.log2(max(longest / 0.02 / along, 1.0))))))   # ~2 cm cells, never above 5 (4^5 = 1024x)
            # Blender 5.2: a GN modifier's inputs live in mod.properties.inputs[<socket identifier>]['value'] (mod[ident] is gone)
            ident = next(s.identifier for s in ng.interface.items_tree if getattr(s, 'in_out', '') == 'INPUT' and s.name == 'Level')
            mod.properties.inputs[ident]['value'] = level
            mod.show_viewport = True
            added.append((o.name, level, nf))
    print('BL_StoneRelief on', len(added), 'objects (name, level, faces before):', added)
    dg.update(); tot = 0
    for nm, _, _ in added:
        ev = bpy.data.objects[nm].evaluated_get(dg); me = ev.to_mesh(); tot += len(me.polygons); ev.to_mesh_clear()
    print('evaluated faces on the stone objects:', tot)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v39d.blend'), compress=True)
    print('saved materials_v39d.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
