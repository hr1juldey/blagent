"""Pass v28 (28 Dec 2026): the consult's remaining gap after seeing v27: the sunlit plaster still read as flat
paint (2x crop: no grain, no trowel, no pitting). Measured on the v27 close sunlit patch: std 0.014-0.016.
What changes:
- matclaim compiler micro Bump: v27's Strength .27 x 1.5 mm micro gave a slope ~0.004 rad (invisible); now
  Strength 1.0 and Distance 2.5 mm at micro 1.0 (claim micro 1.0 -> .0025 m).
- daub_wall_v28: grain 0.9 (albedo speckle from the 110/m noise), micro 1.0, L1 rough .74 / rvar .38
  (roughness spread 0.38..0.96 across the layers), L1 relief 2.5 mm (trowel undulation), colours widened
  #b0a898..#d4cdbc, L2 relief -4, L6 relief -3 mm.
- light: background .16 (v27 shadows crushed: p5 .012 at bg .09 exposure -.9), exposure -.55, sun .70 rot 161.
Builds out/room/lab/materials_v28.blend from v27. Run: PYTHONPATH=src .venv/bin/python scripts/weather_v28.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v28 (28 Dec: v27 crop showed flat plaster; micro bump slope 0.004 rad, grain 0)'


def C(v, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': S}


def main():
    t0 = time.time()
    c = matclaim.load(str(CLAIMS / 'daub_wall_v27.json'))
    c['name'] = 'daub_wall_v28'
    c['grain'] = C(0.9)
    for k, v in (('micro', 1.0), ('macro', 0.12), ('warp', 0.45), ('vary', 0.08)):
        c[k] = C(v)
    L = c['layers']
    L[0]['color'][1]['v'] = '#d4cdbc'
    L[0]['rough'] = C(0.74); L[0]['rvar'] = C(0.38); L[0]['relief'] = C(2.5)
    L[1]['relief'] = C(-4.0)
    L[6]['relief'] = C(-3.0)
    errs = matclaim.validate(c); a = matclaim.audit(c)
    print('daub_wall_v28 validate', errs[:3] or 'OK', '| cost', matclaim.cost(c), 'of', matclaim.BUDGET, '| audit', a['ok'])
    assert not errs and a['ok'], (errs, a)
    matclaim.save(c, str(CLAIMS / 'daub_wall_v28.json'))

    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v27.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v28.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    print('WallPanel panel+cut ->', md.name)
    nt = sc.world.node_tree
    bg = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.16
    sc.view_settings.exposure = -0.55
    print('light: bg %.2f exposure %.2f' % (bg.inputs['Strength'].default_value, sc.view_settings.exposure))
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v28.blend'), compress=True)
    print('saved materials_v28.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
