"""Pass v37 (29 Dec 2026): what the v36 pictures said the numbers could not.
- daub_wall_v37: the micro weights .60/.30/.10 (tilt belongs to the 45 and 22 mm trowel waves; the 9 mm wave at .20
  read as sandpaper); L4 trowel mottle coverage .55 -> .35 and L5 soot .50 -> .30 (both are patchy, not over half the
  wall: they were drowning the wash-over-substrate pair that carries the broad cream/tan patches).
- stone_plinth_v37: rubble, not brickwork: blocks = Voronoi cells (irregular, continuous per-cell value, pitch .22 m),
  joints = a cracks lattice at the same pitch, 12 mm wide, -10 mm; chips .60 -> .12, mud .45 -> .30, lichen .35 -> .25.
Builds materials_v37.blend from v36; prints the claim gate rows.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim, skill_gates

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v37 (29 Dec: the v36 close read as sandpaper and drawn brick lines)'


def C(v, tag='derived', src=S):
    return {'v': v, 'tag': tag, 'src': src}


def main():
    t0 = time.time()
    d = matclaim.load(str(CLAIMS / 'daub_wall_v33.json')); d['name'] = 'daub_wall_v37'
    d['layers'][3]['coverage'] = C(0.35, 'measured', S + ': trowel mottle is patchy (v27 crop)')
    d['layers'][4]['coverage'] = C(0.30, 'measured', S + ': soot mottle is patchy (v27 crop)')
    s = matclaim.load(str(CLAIMS / 'stone_plinth_v36.json')); s['name'] = 'stone_plinth_v37'
    bl = next(l for l in s['layers'] if l['field']['kind'] == 'blocks')
    bl['name'] = 'L1b rubble blocks: per-stone value (Voronoi cells, pitch .22 m)'
    bl['field'].pop('gain', None); bl['field']['size'] = C(0.22, 'measured', 'stone pitch .22 m (plinth crop)')
    mj = next(l for l in s['layers'] if l['field']['kind'] == 'bricks')
    mj['name'] = 'L2 lime mortar joints (rubble lattice, 12 mm, -10 mm)'
    mj['field'] = dict(kind='cracks', size=C(0.22, 'measured', 'the blocks field\'s pitch'), width=C(0.012, 'measured', 'joint width 12 mm (plinth crop)'),
                       detail=C(2, 'assumed', 'lattice roughness'), stretch=[C(1.0, 'derived', 'isotropic rubble'), C(1.0, 'derived', 'isotropic rubble'), C(1.0, 'derived', 'isotropic rubble')])
    mj['soft'] = C(0.08, 'derived', 'joint edge = the width itself on the lattice')
    by = {l['name'][:3]: l for l in s['layers']}
    s['layers'][4]['coverage'] = C(0.30, 'measured', S + ': splash mud reaches a third of the face')
    s['layers'][5]['coverage'] = C(0.25, 'measured', S + ': lichen on a quarter of the face')
    s['layers'][6]['coverage'] = C(0.12, 'measured', S + ': chips are local (12 percent), never 60')
    for l in s['layers']:
        print('  stone layer:', l['name'][:44], '| kind', l['field']['kind'], '| cov', l.get('coverage', {}).get('v'), '| relief', l.get('relief', {}).get('v'))
    for claim, fn in ((d, 'daub_wall_v37.json'), (s, 'stone_plinth_v37.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:2] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET, '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))
        rows = skill_gates.run_claim(claim); f = skill_gates.failed(rows)
        print('  gates:', len(rows), 'rows,', len(f), 'failed', [(r['gate'], r['code'], r['item']) for r in f])
        for r in f:
            print('    ', r['why'][:200])
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v36.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v37.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v37.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v36')
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v37.blend'), compress=True)
    print('saved materials_v37.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
