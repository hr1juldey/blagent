"""Pass v29 (28 Dec 2026): sunlit plaster still measured flat at 960 px (v28 tile std .013-.022, gradient
.0073 vs the consult's band .05-.085 / .010-.025). Two changes:
- matclaim: grain albedo speckle now rides the 22 mm + 9 mm band (0.65 mid + 0.35 fine) at 2.4 x grain.
- daub_wall_v29: L4 becomes a trowel mottle / age stain field (noise .14 m detail 5, coverage .65, colours
  #93876f..#c2b38f) instead of the invisible wattle layer; grain 1.2.
Builds out/room/lab/materials_v29.blend from v28. Run: PYTHONPATH=src .venv/bin/python scripts/weather_v29.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v29 (28 Dec: plaster patch std target .05-.085)'


def C(v, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': S}


def main():
    t0 = time.time()
    c = matclaim.load(str(CLAIMS / 'daub_wall_v28.json'))
    c['name'] = 'daub_wall_v29'
    c['grain'] = C(1.2)
    L = c['layers']
    L[3] = dict(name='L4 trowel mottle and age stains', color=[{'v': '#93876f', 'tag': 'assumed', 'src': S},
                                                               {'v': '#c2b38f', 'tag': 'assumed', 'src': S}],
                field=dict(kind='noise', size=C(0.14), detail=C(5), rough=C(0.65),
                           stretch=[C(1.0), C(1.0), C(1.0)]),
                rough=C(0.78), metal={'v': 0.0, 'tag': 'adopted', 'src': 'dielectric'}, rvar=C(0.25),
                coverage=C(0.65), soft=C(0.35), relief=C(0.8), thick=C(0.0))
    errs = matclaim.validate(c); a = matclaim.audit(c)
    print('daub_wall_v29 validate', errs[:3] or 'OK', '| cost', matclaim.cost(c), 'of', matclaim.BUDGET, '| audit', a['ok'])
    assert not errs and a['ok'], (errs, a)
    matclaim.save(c, str(CLAIMS / 'daub_wall_v29.json'))

    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v28.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v29.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    print('WallPanel panel+cut ->', md.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v29.blend'), compress=True)
    print('saved materials_v29.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
