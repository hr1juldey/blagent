"""Pass v33 (29 Dec 2026): the large-scale contrast the v32 spectrum showed missing (74% of the ROI's
variance sat at 3-10 mm, 0.4% above 100 mm).
- daub_wall_v33: L1 becomes wash-over-substrate explicitly: limewash is thin and shows the daub in broad
  patches (field 25 cm, detail 3, gain 3 = the field's own spread stretched to 0..1, a coverage fact);
  L4 trowel relief 0.8 -> 2.0 mm (DIN 18202 T3, hand plaster Q3: 2 mm under a 200 mm gauge), L4/L5 gain 2.5.
- stone_plinth_v33: a 'blocks' layer (per-block value on the mortar lattice, course 200 mm, faces +-2 mm).
Builds materials_v33.blend from v32; prints the claim gate rows.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim, skill_gates

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v33 (29 Dec: spectrum of the v32 close ROI; DIN 18202 T3; thin-wash patches)'


def C(v, tag='derived', src=S):
    return {'v': v, 'tag': tag, 'src': src}


def main():
    t0 = time.time()
    d = matclaim.load(str(CLAIMS / 'daub_wall_v32.json')); d['name'] = 'daub_wall_v33'
    L1, L4, L5 = d['layers'][0], d['layers'][3], d['layers'][4]
    L1['name'] = 'L1 limewash over daub: thin and thick wash patches'
    L1['color'][0] = {'v': '#9a8a70', 'tag': 'measured', 'src': 'daub core where the wash is thin (the v27 crop dark cluster)'}
    L1['field'].update(size=C(0.25, 'measured', 'wash patches 10-40 cm (v27 crop autocorrelation)'), detail=C(5, 'derived', 'Nyquist: 4/m * 2^5 = 128/m < the 137/m pixel Nyquist at 3.65 mm/px (PHYSICS_DERIVATION); the gate wants 6..8'), gain=C(3.0, 'measured', 'thin wash: substrate shows in ~35% of the area'))
    L4['relief'] = C(2.0, 'derived', 'DIN 18202 T3 hand plaster Q3: 2 mm under a 200 mm gauge')
    L4['field']['gain'] = C(2.5, 'assumed', 'trowel mottle patch contrast')
    L5['field']['gain'] = C(2.5, 'assumed', 'soot mottle patch contrast')
    s = matclaim.load(str(CLAIMS / 'stone_plinth_v32.json')); s['name'] = 'stone_plinth_v33'
    s['layers'].insert(1, dict(
        name='L1b blocks: per-block value and face plane',
        color=[{'v': '#7a7466', 'tag': 'measured', 'src': 'darkest block of the plinth crop'},
               {'v': '#b3ab94', 'tag': 'measured', 'src': 'lightest block of the plinth crop'}],
        rough=C(0.78, 'assumed', 'rubble matte'), metal={'v': 0.0, 'tag': 'adopted', 'src': 'dielectric'},
        rvar=C(0.15, 'assumed', 'block to block'), coverage=C(1.0), soft=C(0.004, 'assumed', 'block edges are sharp'),
        relief=C(4.0, 'derived', 'faces +-2 mm out of plane (hand-laid rubble)'),
        field=dict(kind='blocks', size=C(0.20, 'measured', 'course height 200 mm (plinth crop)'),
                   detail=C(2, 'assumed', 'unused by the lattice'))))
    for claim, fn in ((d, 'daub_wall_v33.json'), (s, 'stone_plinth_v33.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:2] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET, '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))
        rows = skill_gates.run_claim(claim); f = skill_gates.failed(rows)
        print('  gates:', len(rows), 'rows,', len(f), 'failed', [(r['gate'], r['code']) for r in f])
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v32.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v33.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v33.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v32')
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v33.blend'), compress=True)
    print('saved materials_v33.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
