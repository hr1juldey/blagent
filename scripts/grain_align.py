"""Grain follows the member: wood growth rings run along the plank's length (28 Dec 2026).

Measured fault (v24): every wood shader drew its grain stripes on a FIXED object axis
(own_timber / own_wood_win / own_wood_door: along Z; own_floor_pine / own_deck_grey / own_wood_x:
along X; own_wood_y: along Y), while the geometry's own axis lives in the per-point vector attribute
`grain_dir` that the Wood group stores (member_axis). Measured on long_wall: 5.77M member points have
axis Z and 1.49M have axis X -> the horizontal beams got vertical grain (rings cut across the beam,
the fibres run across its width). P_window_long_2: 6 of its 16 parts are horizontal rails (long X, up
to 0.84 m) that got vertical grain; gables had no member_axis at all (Wood defaulted grain_dir to X).

The fix:
1. Window and Door node groups store `grain_dir` per plank (their cubes are axis-aligned: the long
   side of each cube's size vector).
2. The gable prisms get member_axis = +Z (vertical boards) on their base mesh, so Wood derives rings
   around the vertical axis.
3. Every wood material's Mapping nodes are replaced by a GrainCoord group that computes
   (u, v, w) = coordinates across/cross/along the member's grain_dir, with the mapping's own scale:
   across = the larger scale, along = the smaller (the old mapping squeezed the grain axis).

Saves out/room/lab/materials_v25.blend. Run: PYTHONPATH=src .venv/bin/python scripts/grain_align.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'
WOOD_MATS = ('own_timber', 'own_wood_win', 'own_wood_door', 'own_floor_pine', 'own_deck_grey',
             'own_wood_v', 'own_wood_x', 'own_wood_y')


def grain_group():
    g = bpy.data.node_groups.get('GrainCoord')
    if g:
        bpy.data.node_groups.remove(g)          # rebuild: the group's math is the fix itself
    g = bpy.data.node_groups.new('GrainCoord', 'ShaderNodeTree')
    g.description = ('Object-space coordinates of a wood member: U along the across-grain tangent '
                     '(Normal x grain_dir), V across the normal, W along grain_dir.')
    for name in ('U', 'V', 'W'):
        g.interface.new_socket(name, in_out='OUTPUT', socket_type='NodeSocketFloat')
    g.interface.new_socket('P', in_out='INPUT', socket_type='NodeSocketVector')
    i = g.nodes.new('NodeGroupInput').outputs
    o = g.nodes.new('NodeGroupOutput').inputs
    at = g.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'grain_dir'; at.attribute_type = 'GEOMETRY'
    gm = at.outputs['Vector']
    nr = g.nodes.new('ShaderNodeNewGeometry').outputs['Normal']

    def unary(a, b):
        return g.nodes.new('ShaderNodeVectorMath').operation

    def cross(a, b):
        n = g.nodes.new('ShaderNodeVectorMath'); n.operation = 'CROSS_PRODUCT'
        g.links.new(a, n.inputs[0]); g.links.new(b, n.inputs[1])
        return n.outputs[0]

    def vlen(v):
        n = g.nodes.new('ShaderNodeVectorMath'); n.operation = 'LENGTH'
        g.links.new(v, n.inputs[0]); return n.outputs['Value']

    # t0 = Normal x grain_dir (the across-grain tangent on the face); fallback when they are parallel
    # (end-grain face): cross(grain_dir, (0,0,1)), then (1,0,0) if that is also zero
    t0 = cross(nr, gm)
    l0 = vlen(t0)
    c0 = g.nodes.new('ShaderNodeMath'); c0.operation = 'LESS_THAN'
    g.links.new(l0, c0.inputs[0]); c0.inputs[1].default_value = 0.3
    up = g.nodes.new('ShaderNodeCombineXYZ'); up.inputs['Z'].default_value = 1.0
    t1 = cross(gm, up.outputs[0])
    l1 = vlen(t1)
    c1m = g.nodes.new('ShaderNodeMath'); c1m.operation = 'LESS_THAN'
    g.links.new(l1, c1m.inputs[0]); c1m.inputs[1].default_value = 0.3
    xaxis = g.nodes.new('ShaderNodeCombineXYZ'); xaxis.inputs['X'].default_value = 1.0
    # pick t0 if fine else t1 else X, by nested mixes of vectors
    mixv = g.nodes.new('ShaderNodeMix'); mixv.data_type = 'VECTOR'
    g.links.new(c0.outputs[0], mixv.inputs[0])
    g.links.new(t0, mixv.inputs[4]); g.links.new(t1, mixv.inputs[5])       # A/B vector sockets
    norm0 = g.nodes.new('ShaderNodeVectorMath'); norm0.operation = 'NORMALIZE'
    g.links.new(mixv.outputs[1], norm0.inputs[0])
    # if both t0 and t1 are zero use X
    # (fallback arithmetic: c0 AND c1m both true is rare; a helper add keeps it simple)
    both = g.nodes.new('ShaderNodeMath'); both.operation = 'MULTIPLY'
    g.links.new(c0.outputs[0], both.inputs[0]); g.links.new(c1m.outputs[0], both.inputs[1])
    mix2 = g.nodes.new('ShaderNodeMix'); mix2.data_type = 'VECTOR'
    g.links.new(both.outputs[0], mix2.inputs[0])
    g.links.new(norm0.outputs[0], mix2.inputs[4]); g.links.new(xaxis.outputs[0], mix2.inputs[5])
    t = g.nodes.new('ShaderNodeVectorMath'); t.operation = 'NORMALIZE'
    g.links.new(mix2.outputs[1], t.inputs[0])
    b = cross(gm, t.outputs[0])
    for nm, ax in (('U', t.outputs[0]), ('V', b), ('W', gm)):
        d = g.nodes.new('ShaderNodeVectorMath'); d.operation = 'DOT_PRODUCT'
        g.links.new(i['P'], d.inputs[0]); g.links.new(ax, d.inputs[1])
        g.links.new(d.outputs['Value'], o[nm])
    return g


def align_material(mat):
    """replace every Mapping node by grain-aligned coordinates with the same scales"""
    t = mat.node_tree
    gg = grain_group()
    n_map = 0
    for mp in [n for n in list(t.nodes) if n.bl_idname == 'ShaderNodeMapping']:
        sx, sy, sz = [float(x) for x in mp.inputs['Scale'].default_value]
        across, along = max(sx, sy, sz), min(sx, sy, sz)
        if mp.inputs['Location'].is_linked or mp.inputs['Rotation'].is_linked:
            raise RuntimeError('%s: mapping has linked location/rotation' % mat.name)
        if not mp.inputs['Vector'].is_linked:
            raise RuntimeError('%s: mapping vector unlinked' % mat.name)
        src = mp.inputs['Vector'].links[0].from_socket
        grp = t.nodes.new('ShaderNodeGroup'); grp.node_tree = gg; grp.name = 'GrainCoord_' + mp.name
        t.links.new(src, grp.inputs['P'])
        comb = t.nodes.new('ShaderNodeCombineXYZ'); comb.name = 'GrainVec_' + mp.name
        for nm, sc, sock in (('U', across, 'X'), ('V', across, 'Y'), ('W', along, 'Z')):
            m = t.nodes.new('ShaderNodeMath'); m.operation = 'MULTIPLY'
            t.links.new(grp.outputs[nm], m.inputs[0]); m.inputs[1].default_value = sc
            t.links.new(m.outputs[0], comb.inputs[sock])
        outs = list(mp.outputs['Vector'].links)
        for l in outs:
            to_sock = l.to_socket
            t.links.remove(l)
            t.links.new(comb.outputs[0], to_sock)
        t.nodes.remove(mp)
        n_map += 1
    return n_map


def add_grain_to_group(gname):
    """Window / Door: every MeshCube gets grain_dir = its own long axis. The cube sizes are computed
    live from the group inputs, so the long axis is selected in the node graph (compare X, Y, Z)."""
    g = bpy.data.node_groups[gname]
    added = 0
    for cube in [n for n in list(g.nodes) if n.bl_idname == 'GeometryNodeMeshCube']:
        size = cube.inputs['Size']
        sep = g.nodes.new('ShaderNodeSeparateXYZ'); sep.name = 'grain_sep_' + cube.name
        if size.is_linked:
            g.links.new(size.links[0].from_socket, sep.inputs[0])
        else:
            sep.inputs[0].default_value = tuple(float(x) for x in size.default_value)
        X, Y, Z = sep.outputs

        def cmp(op, a, b, name):
            n = g.nodes.new('ShaderNodeMath'); n.operation = op; n.name = name
            g.links.new(a, n.inputs[0]); g.links.new(b, n.inputs[1]); return n.outputs[0]

        def m(op, a, b, name):
            n = g.nodes.new('ShaderNodeMath'); n.operation = op; n.name = name
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: g.links.new(v, n.inputs[i])
            return n.outputs[0]

        absx, absy, absz = m('ABSOLUTE', X, 0.0, 'gax_' + cube.name), m('ABSOLUTE', Y, 0.0, 'gay_' + cube.name), m('ABSOLUTE', Z, 0.0, 'gaz_' + cube.name)
        gx = m('MULTIPLY', cmp('GREATER_THAN', absx, absy, 'gx1_' + cube.name), cmp('GREATER_THAN', absx, absz, 'gx2_' + cube.name), 'gx_' + cube.name)
        gy = cmp('GREATER_THAN', absy, absz, 'gy_' + cube.name)        # only used where gx == 0

        def vmix(fac, a, b, name):
            n = g.nodes.new('ShaderNodeMix'); n.data_type = 'VECTOR'; n.name = name
            g.links.new(fac, n.inputs[0])
            for i, v in ((4, a), (5, b)):
                if isinstance(v, bpy.types.NodeSocket):
                    g.links.new(v, n.inputs[i])
                else:
                    n.inputs[i].default_value = v
            return n.outputs[1]

        v1 = vmix(gy, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), 'gv1_' + cube.name)
        v2 = vmix(gx, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), 'gv0_' + cube.name)
        v3 = vmix(gx, v1, v2, 'gv2_' + cube.name)                    # gx: X ; else: gy ? Y : Z

        links = list(cube.outputs['Mesh'].links)
        if not links:
            continue
        st = g.nodes.new('GeometryNodeStoreNamedAttribute')
        st.name = 'grain_dir_' + cube.name
        st.data_type = 'FLOAT_VECTOR'; st.domain = 'POINT'
        st.inputs['Name'].default_value = 'grain_dir'
        g.links.new(v3, st.inputs['Value'])
        for l in links:
            to_sock = l.to_socket
            g.links.remove(l)
            g.links.new(cube.outputs['Mesh'], st.inputs['Geometry'])
            g.links.new(st.outputs['Geometry'], to_sock)
        added += 1
    return added


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v24.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)

    # 1. windows and doors: grain_dir per plank (long axis of its cube)
    for gn in ('Window', 'Door'):
        n = add_grain_to_group(gn)
        print('grain_dir stored on', gn, 'cubes:', n)

    # 2. gables: member_axis = +Z on the base prism (vertical boards), so Wood derives the rings
    for nm in ('long_roof_gable', 'tall_roof_gable', 'tall_roof_gable_back'):
        o = sc.objects[nm]; me = o.data
        if 'member_axis' not in me.attributes:
            me.attributes.new('member_axis', 'FLOAT_VECTOR', 'POINT')
        a = me.attributes['member_axis']
        import numpy as np
        arr = np.zeros((len(a.data), 3), dtype=np.float32); arr[:, 2] = 1.0
        a.data.foreach_set('vector', arr.ravel())
        print('member_axis Z set on', nm, len(a.data), 'points')

    # 3. every wood material's Mapping nodes -> grain-aligned coordinates
    for mn in WOOD_MATS:
        m = bpy.data.materials.get(mn)
        if m is None:
            print('missing material', mn); continue
        n = align_material(m)
        print('aligned', mn, 'mappings:', n)

    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v25.blend'), compress=True)
    print('saved materials_v25.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
