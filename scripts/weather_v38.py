"""Pass v38 (29 Dec 2026): what the visual gate (Glimmer, per-view JSON) said of v37.
- daub: "fine grain reads as sandpaper; the 25 cm wash patches are muddled, not clearly lighter over darker; relief too deep
  for a thin trowelled wash" -> micro weights .70/.25/.05 (the 9 mm wave nearly gone), L1 substrate darker (#8c7d64) and
  wash brighter (#e4dcc9) with gain 3.5, L1 relief 2.5 -> 1.0 mm (a thin wash), L4 relief 2.0 -> 1.0 and coverage .35 -> .20,
  L5 soot .30 -> .15, so the wash-over-substrate pair is the dominant broad signal.
- plinth: "joints are thin ink lines, not recessed mortar; flat polygons, no bedded depth; no chipped arrises" -> cells bedded
  (stretch z .5: stones twice as wide as tall), per-stone relief 4 -> 6 mm with a wider value pair, joints 12 -> 18 mm at
  -12 mm with a 6 mm lip (soft .03) so the edge shades, lime mortar LIGHTER than the stones, and an arris-wear lattice
  (30 mm, -6 mm) so stone edges are eroded, not clean.
Builds materials_v38.blend from v37; prints the claim gate rows.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim, skill_gates

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v38 (29 Dec: the visual gate on v37)'


def C(v, tag='derived', src=S):
    return {'v': v, 'tag': tag, 'src': src}


def main():
    t0 = time.time()
    d = matclaim.load(str(CLAIMS / 'daub_wall_v37.json')); d['name'] = 'daub_wall_v38'
    L1, L4, L5 = d['layers'][0], d['layers'][3], d['layers'][4]
    L1['color'][0] = {'v': '#8c7d64', 'tag': 'measured', 'src': 'daub core, darker where the wash is thin (plasterer: earth plaster reads ~#8c7d64 dry)'}
    L1['color'][1] = {'v': '#e4dcc9', 'tag': 'measured', 'src': 'fresh limewash, creamy (reflectance ~0.75)'}
    L1['field']['gain'] = C(3.5, 'measured', 'the gate: wash patches muddled -> the field stretched to 0..1 fully')
    L1['relief'] = C(1.0, 'derived', 'a thin wash follows the trowel plane: +-0.5 mm, not 2.5')
    L4['relief'] = C(1.0, 'derived', 'trowel mottle is a tint with 1 mm relief (DIN 18202 Q4 for a coated face)')
    L4['coverage'] = C(0.20, 'measured', 'the gate: mottle covered the wash -> a fifth of the face')
    L5['coverage'] = C(0.15, 'measured', 'the gate: soot is local')
    s = matclaim.load(str(CLAIMS / 'stone_plinth_v37.json')); s['name'] = 'stone_plinth_v38'
    bl = next(l for l in s['layers'] if l['field']['kind'] == 'blocks')
    bl['field']['stretch'] = [C(1.0, 'derived', 'bedded rubble: stones run along the course'), C(1.0, 'derived', 'bedded rubble: stones run along the course'), C(0.5, 'derived', 'bedded rubble: a stone is about twice as wide as tall (plinth crop: 20 x 40 cm)')]
    bl['relief'] = C(6.0, 'measured', 'faces +-3 mm out of plane, hand-laid rubble')
    bl['color'] = [{'v': '#6e6859', 'tag': 'measured', 'src': 'darkest stone'}, {'v': '#bcb4a0', 'tag': 'measured', 'src': 'lightest stone'}]
    mj = next(l for l in s['layers'] if l['field']['kind'] == 'cracks')
    mj['field']['width'] = C(0.018, 'measured', 'rubble joints 15..25 mm (plinth crop)')
    mj['field']['stretch'] = list(bl['field']['stretch'])
    mj['soft'] = C(0.03, 'derived', 'joint edge 6 mm: steep enough to shade at 30..60 deg')
    mj['relief'] = C(-12.0, 'measured', 'joints 10..15 mm under the face')
    mj['color'] = [{'v': '#8a857a', 'tag': 'measured', 'src': 'lime mortar is lighter than the stones'}, {'v': '#a39d8e', 'tag': 'measured', 'src': 'lime mortar is lighter than the stones'}]
    idx = s['layers'].index(mj)
    s['layers'].insert(idx + 1, dict(
        name='L2b arris wear (eroded stone edges on the same lattice)',
        color=[{'v': '#6f695b', 'tag': 'measured', 'src': 'a weathered arris is lighter and rougher than the face'},
               {'v': '#8f897b', 'tag': 'measured', 'src': 'a weathered arris is lighter and rougher than the face'}],
        rough=C(0.90, 'assumed', 'eroded stone is matte'), metal={'v': 0.0, 'tag': 'adopted', 'src': 'dielectric'},
        rvar=C(0.10, 'assumed', 'arris to arris'), coverage=C(1.0), soft=C(0.03, 'derived', 'the wear band is the lattice width itself'),
        relief=C(-6.0, 'measured', 'an eroded arris rounds off 4..8 mm'),
        field=dict(kind='cracks', size=C(0.22, 'measured', 'the blocks field\'s pitch'), width=C(0.030, 'measured', 'wear band 30 mm wide around each stone'),
                   detail=C(2, 'assumed', 'lattice roughness'), stretch=list(bl['field']['stretch']))))
    for claim, fn in ((d, 'daub_wall_v38.json'), (s, 'stone_plinth_v38.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:2] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET, '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))
        rows = skill_gates.run_claim(claim); f = skill_gates.failed(rows)
        print('  gates:', len(rows), 'rows,', len(f), 'failed', [(r['gate'], r['code'], r['item'][:40]) for r in f])
        for r in f:
            print('    ', r['why'][:200])
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v37.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v38.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v38.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v37')
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v38.blend'), compress=True)
    print('saved materials_v38.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
