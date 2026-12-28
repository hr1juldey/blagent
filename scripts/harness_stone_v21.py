"""Stone plinth / footings v21 claim: weather story layers through the harness.

Hypotheses (ground is ~0 m at the house foot, plinth rises to ~1.4 m, yard sun south/west, rain splash 0.3 m):
  stone face   : warm grey, rough 0.80, rvar 0.10, noise 0.30 m, detail 3
  wet line     : rain + rising damp: low band 0..0.7 m, green-grey, rough 0.55 (sheen), 50 percent, 0.12 m noise
  splash mud   : yard splashes 0..0.35 m, sand/clay colour, rough 0.92, 40 percent, 0.08 m noise
  lichen north : shade face (facing +y), 0.2 m noise, pale grey-green, rough 0.95, 30 percent
  chipped edges: corner cause 0.80..0.99, fresh dark stone at corners/edges, 55 percent
Costs: fields 4+3+3+3+3 = 16 + 5 layers + 6 = 27 of 40.
Run: PYTHONPATH=src .venv/bin/python scripts/harness_stone_v21.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'; CLAIMS.mkdir(parents=True, exist_ok=True)
C = lambda v, *_a: {'v': v, 'tag': 'assumed', 'src': 'stone claim v21 (story: low 0..0.7 m, splash 0..0.35, north facing +y, corner 0.80-0.99)'}


def claim():
    return {'name': 'stone_plinth_v21', 'macro': C(0.14), 'micro': C(0.008), 'grain': C(0.0), 'warp': C(0.35), 'vary': C(0.10),
            'layers': [
                dict(name='stone face', color=[C('#6f6a5c'), C('#948c7a')],
                     field=dict(kind='noise', size=C(0.30), detail=C(3), stretch=[C(1.0), C(1.0), C(1.0)]),
                     rough=C(0.80), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.10), coverage=C(1.0), soft=C(0.18)),
                dict(name='wet line and rising damp', color=[C('#3d3e33'), C('#575442')],
                     field=dict(kind='noise', size=C(0.12), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
                     rough=C(0.55), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.50), soft=C(0.15),
                     cause='low', cause_lo=C(0.0), cause_hi=C(0.70)),
                dict(name='splash mud from the yard', color=[C('#7b6f58'), C('#9a8e73')],
                     field=dict(kind='noise', size=C(0.08), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
                     rough=C(0.92), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.40), soft=C(0.12),
                     cause='low', cause_lo=C(0.0), cause_hi=C(0.35)),
                dict(name='lichen on the shade face', color=[C('#8f8c66'), C('#a9a67c')],
                     field=dict(kind='noise', size=C(0.20), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
                     rough=C(0.95), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.30), soft=C(0.12),
                     cause='facing', face=[C(0.3), C(0.95), C(0.0)], cause_lo=C(0.40), cause_hi=C(0.90)),
                dict(name='chipped edges and corners', color=[C('#5a5548'), C('#7d7666')],
                     field=dict(kind='noise', size=C(0.08), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
                     rough=C(0.90), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.55), soft=C(0.06),
                     cause='corner', cause_lo=C(0.80), cause_hi=C(0.99)),
            ]}


def main():
    t0 = time.time()
    cl = claim(); errs = matclaim.validate(cl); print('validate:', errs[:4] if errs else 'OK')
    if errs: return
    a = matclaim.audit(cl); print('audit', a['ok'], 'cost', matclaim.cost(cl))
    m = matclaim.compile_material(cl); print('compiled', m.name, len(m.node_tree.nodes), 'nodes')
    matclaim.save(cl, str(CLAIMS / 'stone_plinth_v21.json'))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v20.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    m2 = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v21.json')))
    hit = []
    for o in sc.objects:
        if o.type != 'MESH': continue
        for sl in o.material_slots:
            if sl.material and sl.material.name == 'own_stone':
                sl.material = m2; hit.append(o.name)
    print('replaced own_stone on', len(hit), 'objects:', hit[:6])
    # GN groups that set own_stone by pointer
    for g in bpy.data.node_groups:
        for n in g.nodes:
            if n.bl_idname == 'GeometryNodeSetMaterial' and n.inputs['Material'].default_value and n.inputs['Material'].default_value.name == 'own_stone':
                n.inputs['Material'].default_value = m2; print('GN', g.name, n.name, '->', m2.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v21.blend'), compress=True)
    print('saved materials_v21.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
