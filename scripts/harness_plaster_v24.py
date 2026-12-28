"""Wall v24 + stone v24: the layer anatomy, with causes that GATE (28 Dec 2026).

v22 found two faults in the renders (and one in the harness):
1. matclaim: coverage + cause + bias had no gate. bias 0 left the cause dead (v22's daub core painted
   over 65 percent of the whole wall), bias > 0 only raised coverage inside the region and left the same
   patches everywhere else. Now the field makes the patches and the cause gates them (bias 1 = only inside
   the cause's region; 0 = ignored; between = leak), test_patches_keep_to_the_cause_with_bias.
2. cracks: the Voronoi edge field was a fixed 6 percent of the cell pitch wide (38 mm at 0.32 m cells) and
   v22 painted it pale: a pale Voronoi net over the whole wall (the owner's 'cobblestone'). A cracks field
   now carries its own width in metres (hairline default 4 mm) and this pass paints them dark.
3. the wall was one 5-layer mosaic with every cause ignored. Now it is the anatomy (LAYER_ANATOMY_PLAN):
   L1 limewash (base) -> L2 lime render at chipped arrises (cause corner) -> L3 daub core in the deep
   losses at the plinth (cause low 1.40..1.95) -> L4 wattle in the deepest of those (low 1.40..1.68) ->
   L5 hairline cracks in the render, dark and thin, on the weather face (cause facing, bias 0.5).
   Stone v22 gets the same gate fix (wet line, splash mud, lichen on shade face, chipped corners).

Run: PYTHONPATH=src .venv/bin/python scripts/harness_plaster_v24.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'
CLAIMS = LAB / 'claims'


def C(v, tag='assumed', src='layer anatomy v24 (28 Dec 2026)'):
    return {'v': v, 'tag': tag, 'src': src}


def daub():
    S = 'anatomy v24: limewash 0.3-1 mm over lime render 10-25 mm over daub core 60-120 mm over wattle'
    return {
        'name': 'daub_wall_v24',
        'macro': C(0.12), 'micro': C(0.5), 'grain': C(0.0), 'warp': C(0.35), 'vary': C(0.08),
        'layers': [
            # L1: limewash coat, sun-bleached, chalky (base)
            dict(name='L1 limewash sun-bleached', color=[C('#978f82'), C('#b3aa99')],
                 field=dict(kind='noise', size=C(0.55, 'adopted', S), detail=C(3, 'adopted', S),
                            stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.84), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.12),
                 coverage=C(1.0), soft=C(0.18), relief=C(2.0)),
            # L2: lime render exposed where the arrises are chipped (the cut shows the render thickness)
            dict(name='L2 lime render at chipped arrises', color=[C('#a89f8e'), C('#c0b6a2')],
                 field=dict(kind='noise', size=C(0.07, 'assumed', S), detail=C(2, 'adopted', S),
                            stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.78), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.10),
                 coverage=C(0.60), soft=C(0.08), relief=C(-1.5),
                 cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0, 'assumed', 'full gate')),
            # L3: daub core in deep losses at the plinth (rising damp, 0.55 m band above the plinth top)
            dict(name='L3 daub core - deep losses at the base', color=[C('#4a3f30'), C('#6e5e48')],
                 field=dict(kind='noise', size=C(0.28, 'assumed', S), detail=C(2, 'adopted', S),
                            stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.92), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.08),
                 coverage=C(0.12), soft=C(0.05), relief=C(-3.5),
                 cause='low', cause_lo=C(1.40), cause_hi=C(1.95), bias=C(1.0, 'assumed', 'full gate')),
            # L4: wattle/lath only in the deepest base losses (vertical rods, 25 mm pitch)
            dict(name='L4 wattle in the deepest base losses', color=[C('#2e261c'), C('#3a2f22')],
                 field=dict(kind='noise', size=C(0.025, 'assumed', S), detail=C(1, 'adopted', S),
                            stretch=[C(1.0), C(1.0), C(4.0)]),
                 rough=C(0.88), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.08),
                 coverage=C(0.05), soft=C(0.04), relief=C(-4.0),
                 cause='low', cause_lo=C(1.40), cause_hi=C(1.68), bias=C(1.0, 'assumed', 'full gate')),
            # L5: hairline cracks in the render, dark and thin, on the weather face
            dict(name='L5 hairline cracks in the render', color=[C('#5a5348'), C('#7a7364')],
                 field=dict(kind='cracks', size=C(0.32, 'assumed', S), detail=C(1, 'adopted', S),
                            width=C(0.006, 'assumed', 'hairline, 6 mm'), stretch=[C(1.0), C(1.0), C(1.5)]),
                 rough=C(0.88), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.06),
                 coverage=C(0.05), soft=C(0.05), relief=C(-1.0),
                 cause='facing', face=[C(-0.4), C(-0.9), C(0.0)], cause_lo=C(0.35), cause_hi=C(0.85),
                 bias=C(0.5, 'assumed', 'half gate: cracks concentrated windward')),
        ],
    }


def stone():
    c = matclaim.load(str(CLAIMS / 'stone_plinth_v22.json'))
    c['name'] = 'stone_plinth_v24'
    for l in c['layers']:
        if l.get('cause', 'none') in ('low', 'facing', 'corner') and 'bias' not in l:
            l['bias'] = C(1.0, 'assumed', 'full gate (v22 left bias 0: the cause was dead)')
    return c


def main():
    t0 = time.time()
    for cl in (daub(), stone()):
        errs = matclaim.validate(cl)
        a = matclaim.audit(cl)
        print(cl['name'], 'validate', errs[:3] or 'OK', '| cost', matclaim.cost(cl), '| audit', a['ok'])
        print('  ', a['line'][:260])
        assert not errs and a['ok']
        m = matclaim.compile_material(cl)
        print('   compiled', m.name, 'nodes', len(m.node_tree.nodes), 'digest', matclaim.digest(m)[:12])
        matclaim.save(cl, str(CLAIMS / (cl['name'] + '.json')))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v23.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v24.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v24.json')))
    wp = bpy.data.node_groups['WallPanel']
    # the wall's wooden frame: FramedWall (Group) -> Wood (Group.001) sets own_timber; the final
    # Set Material WallMat after the boolean was overriding EVERY face to daub (the owner: the planks
    # got the cement treatment). Assign daub to the panel slab and the opening cutters BEFORE the
    # boolean instead; the boolean keeps per-face materials: panel + cuts daub, members own_timber.
    cube = wp.nodes['Cube']; join = wp.nodes['Join Geometry']; real = wp.nodes['Realize Instances']
    mb = wp.nodes['Mesh Boolean']; out = next(n for n in wp.nodes if n.bl_idname == 'NodeGroupOutput')
    old = wp.nodes.get('Set Material WallMat')
    if old is not None:
        wp.nodes.remove(old)
    sm_panel = wp.nodes.new('GeometryNodeSetMaterial'); sm_panel.name = 'Set Material Panel'
    sm_panel.inputs['Material'].default_value = md
    for l in [l for l in list(join.inputs[0].links) if l.from_node == cube]:
        wp.links.remove(l)
    wp.links.new(cube.outputs['Mesh'], sm_panel.inputs['Geometry'])
    wp.links.new(sm_panel.outputs['Geometry'], join.inputs[0])
    sm_cut = wp.nodes.new('GeometryNodeSetMaterial'); sm_cut.name = 'Set Material Cut'
    sm_cut.inputs['Material'].default_value = md
    for l in [l for l in list(mb.inputs['Mesh 2'].links) if l.from_node == real]:
        wp.links.remove(l)
    wp.links.new(real.outputs['Geometry'], sm_cut.inputs['Geometry'])
    wp.links.new(sm_cut.outputs['Geometry'], mb.inputs['Mesh 2'])
    for l in list(out.inputs['Geometry'].links):
        wp.links.remove(l)
    wp.links.new(mb.outputs['Mesh'], out.inputs['Geometry'])
    print('WallPanel rewired: panel daub -> join; cutters daub -> boolean; boolean -> output (final override removed)')
    hit = 0
    for o in sc.objects:
        if o.type == 'MESH':
            for sl in o.material_slots:
                if sl.material and sl.material.name == 'stone_plinth_v22':
                    sl.material = ms; hit += 1
    gh = 0
    for g in bpy.data.node_groups:
        for n in g.nodes:
            if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value \
                    and n.inputs['Material'].default_value.name == 'stone_plinth_v22':
                n.inputs['Material'].default_value = ms; gh += 1
    print('stone slots replaced', hit, 'gn nodes', gh)
    for old in ('daub_wall_v22', 'stone_plinth_v22'):
        m = bpy.data.materials.get(old)
        if m is not None and m.users == 0:
            bpy.data.materials.remove(m)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v24.blend'), compress=True)
    print('saved materials_v24.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
