"""Pass v30 (28 Dec 2026): v29 gradient .0110 is inside the consult's band (.010-.025) but std is .022 against
.05-.085: the mid-scale albedo contrast is too small. v30:
- L1 limewash palette widened #a89b83..#dcd4c1;
- L4 trowel mottle contrast up (#6f6550..#cdbf9d), coverage .55 soft .22;
- L5 straw flecks (never visible at 960 px) replaced by a broad soot/damp mottle field (noise .5 detail 6,
  coverage .50 soft .35, #8f8571..#c4b798, rough .80).
Builds materials_v30.blend from v29.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v30 (28 Dec: ROI std target .05-.085)'


def C(v, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': S}


def main():
    t0 = time.time()
    c = matclaim.load(str(CLAIMS / 'daub_wall_v29.json'))
    c['name'] = 'daub_wall_v30'
    L = c['layers']
    L[0]['color'][0]['v'] = '#a89b83'; L[0]['color'][1]['v'] = '#dcd4c1'
    L[3]['color'][0]['v'] = '#6f6550'; L[3]['color'][1]['v'] = '#cdbf9d'
    L[3]['coverage'] = C(0.55); L[3]['soft'] = C(0.22)
    L[4] = dict(name='L5 broad soot and damp mottle',
                color=[{'v': '#8f8571', 'tag': 'assumed', 'src': S}, {'v': '#c4b798', 'tag': 'assumed', 'src': S}],
                field=dict(kind='noise', size=C(0.50), detail=C(6), rough=C(0.65),
                           stretch=[C(1.0), C(1.0), C(1.0)]),
                rough=C(0.80), metal={'v': 0.0, 'tag': 'adopted', 'src': 'dielectric'}, rvar=C(0.20),
                coverage=C(0.50), soft=C(0.35), relief=C(0.5), thick=C(0.0))
    errs = matclaim.validate(c); a = matclaim.audit(c)
    print('daub_wall_v30 validate', errs[:3] or 'OK', '| cost', matclaim.cost(c), 'of', matclaim.BUDGET, '| audit', a['ok'])
    assert not errs and a['ok'], (errs, a)
    matclaim.save(c, str(CLAIMS / 'daub_wall_v30.json'))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v29.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v30.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    print('WallPanel panel+cut ->', md.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v30.blend'), compress=True)
    print('saved materials_v30.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
