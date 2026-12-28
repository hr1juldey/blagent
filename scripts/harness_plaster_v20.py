"""Daub wall v18: the story layers (defect-story-chemistry) through the harness.

The place (hypotheses, from the geometry measured in the lab file):
- long wall: base 1.40 m (plinth top), eave 3.70 m; the roof overhangs ~0.3 m; wind and sand come
  from the open yard side (south/west); the wall takes full sun on the yard face, shade on the north;
  rain runs off the eave edge and drips down the limewash from 3.7 m; splash from the yard bounces the
  bottom 0.4-0.5 m; damp rises from the plinth; plaster fails first where the plinth holds water and
  in patches at mid height; mould lives low + in shade, not on the sun-baked upper face.
So the layers are caused, not sprinkled:
  1 limewash (base), sun-bleached warm light, rough 0.84.
  2 plaster lost -> daub core: cells 0.30 m, 10% coverage, biased LOW (cause low 1.40..3.10), soft 0.03.
  3 rain drips from the eave: noise stretched vertically (X,Y 5x, Z 0.12x), z 2.55..3.70 (last 1.15 m
    under the eave), dark damp streak colour, rough 0.70.
  4 splash-back + rising damp: z 1.40..1.90 (bottom 0.5 m), greenish mould colour, 55%, rough 0.55
    (wet sheen), noise 0.16 m.
Cost: fields 4 + 18 + 3 + 4 = 29, layers 4, +6 = 39 (budget 40).
Run: PYTHONPATH=src .venv/bin/python scripts/harness_plaster_v18.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'
CLAIMS = LAB / 'claims'; CLAIMS.mkdir(parents=True, exist_ok=True)


def C(v, tag='assumed', src='story claim v18 (long wall base 1.40, eave 3.70)'):
    return {'v': v, 'tag': tag, 'src': src}


def claim():
    return {
        'name': 'daub_wall_v20',
        'macro': C(0.12), 'micro': C(0.006), 'grain': C(0.0), 'warp': C(0.35), 'vary': C(0.08),
        'layers': [
            dict(name='limewash sun-bleached', color=[C('#978f82'), C('#b3aa99')],
                 field=dict(kind='noise', size=C(0.55), detail=C(3), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.84), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.12),
                 coverage=C(1.0), soft=C(0.18)),
            dict(name='chipped edges and corners - daub core', color=[C('#4a3f30'), C('#6e5e48')],
                 field=dict(kind='noise', size=C(0.10), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.92), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.65), soft=C(0.06),
                 cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), rvar=C(0.08)),
            dict(name='rain drips from the eave', color=[C('#5b5548'), C('#77705e')],
                 field=dict(kind='noise', size=C(0.50), detail=C(2), stretch=[C(5.0), C(5.0), C(0.12)]),
                 rough=C(0.70), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.35), soft=C(0.22),
                 placement={'axis': 'z', 'lo': C(2.55), 'hi': C(3.70)}),
            dict(name='splash-back and rising damp', color=[C('#3f4130'), C('#5c5a40')],
                 field=dict(kind='noise', size=C(0.16), detail=C(3), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.55), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.55), soft=C(0.14),
                 cause='low', cause_lo=C(1.40), cause_hi=C(1.90)),
            dict(name='windward sand scouring and hairline cracks', color=[C('#a3977f'), C('#c0b59e')],
                 field=dict(kind='cracks', size=C(0.35), detail=C(1), stretch=[C(1.0), C(1.0), C(1.6)]),
                 rough=C(0.88), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.45), soft=C(0.12),
                 cause='facing', face=[C(-0.4), C(-0.9), C(0.0)], cause_lo=C(0.35), cause_hi=C(0.85)),
        ],
    }


def main():
    t0 = time.time()
    cl = claim()
    errs = matclaim.validate(cl)
    print('validate:', errs[:5] if errs else 'OK')
    if errs:
        return
    a = matclaim.audit(cl)
    print('audit ok', a['ok'], '| cost', matclaim.cost(cl), '|', a['line'][:200])
    m = matclaim.compile_material(cl)
    print('compiled', m.name, 'nodes', len(m.node_tree.nodes))
    matclaim.save(cl, str(CLAIMS / 'daub_wall_v20.json'))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v19.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    m2 = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v20.json')))
    wp = bpy.data.node_groups['WallPanel']
    for n in wp.nodes:
        if n.bl_idname == 'GeometryNodeSetMaterial':
            n.inputs['Material'].default_value = m2
    print('WallPanel SetMaterial ->', m2.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v20.blend'), compress=True)
    print('saved materials_v20.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
