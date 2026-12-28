"""Harness-built daub wall v16 (matclaim claim -> compile -> probe -> assign -> render).

Numbers taken from the sample study (SAMPLE_MEDIEVAL_STUDY.md):
- physical colours: limewash lin 0.30-0.43 (#b0a898..#8f897d sRGB); core daub 0.05-0.14; moss/damp 0.03-0.09
- sparse masks: lost plaster 22% (cells 0.25 m, soft 0.04), damp/moss 0..0.5 m 45%, soot streak 5%
- relief: micro 6 mm, macro 12 mm (consult: trowel 12 mm, grain 1.5-6 mm)
Run: PYTHONPATH=src .venv/bin/python scripts/harness_plaster.py
"""
import json, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy

from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'
CLAIMS = LAB / 'claims'; CLAIMS.mkdir(parents=True, exist_ok=True)


def C(v, tag='assumed', src='harness v16 (sample study 28 Dec)'):
    return {'v': v, 'tag': tag, 'src': src}


def claim_plaster():
    return {
        'name': 'daub_wall_v16',
        'macro': C(0.12), 'micro': C(0.006), 'grain': C(0.0), 'warp': C(0.35), 'vary': C(0.10),
        'layers': [
            dict(name='limewash', color=[C('#8f897d'), C('#b0a898')],
                 field=dict(kind='noise', size=C(0.45), detail=C(3), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.84), metal=C(0.0, 'adopted', 'dielectric'), rvar=C(0.10),
                 coverage=C(1.0), soft=C(0.18)),
            dict(name='plaster lost, daub core', color=[C('#4a3f30'), C('#6e5e48')],
                 field=dict(kind='cells', size=C(0.28), detail=C(1), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.92), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.22), soft=C(0.04),
                 rvar=C(0.08)),
            dict(name='damp and moss', color=[C('#3a3e2a'), C('#55543a')],
                 field=dict(kind='noise', size=C(0.16), detail=C(3), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.90), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.45), soft=C(0.10),
                 placement={'axis': 'z', 'lo': C(1.35), 'hi': C(1.95)}),
            dict(name='soot under eaves', color=[C('#35322c'), C('#4a453c')],
                 field=dict(kind='noise', size=C(0.35), detail=C(1), stretch=[C(1.0), C(1.0), C(1.0)]),
                 rough=C(0.80), metal=C(0.0, 'adopted', 'dielectric'), coverage=C(0.05), soft=C(0.12),
                 placement={'axis': 'z', 'lo': C(3.10), 'hi': C(3.70)}),
        ],
    }


def main():
    t0 = time.time()
    cl = claim_plaster()
    errs = matclaim.validate(cl)
    print('validate:', errs[:6] if errs else 'OK')
    if errs:
        return
    a = matclaim.audit(cl)
    print('audit ok', a['ok'], '| cost', matclaim.cost(cl), '|', a['line'][:140])
    m = matclaim.compile_material(cl)
    print('compiled', m.name, 'nodes', len(m.node_tree.nodes), '| cost', m.get('bl_cost'))
    print('image nodes:', sum(1 for mm in bpy.data.materials if mm.node_tree for n in mm.node_tree.nodes if n.bl_idname == 'ShaderNodeTexImage'))
    px = matclaim.probe_render(m, 128, 1.0, wall=True)
    import numpy as np
    l = px[..., :3].mean(2)
    print('probe mean %.3f std %.3f  rgb mean %s' % (l.mean(), l.std(), np.round(px[..., :3].reshape(-1, 3).mean(0), 3)))
    matclaim.save(cl, str(CLAIMS / 'daub_wall_v16.json'))
    print('claim saved', CLAIMS / 'daub_wall_v16.json')
    # assign in the lab file
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v16.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    # rebuild the compiled material inside this file (BL_Layer group is created by layer_group())
    m2 = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v16.json')))
    hit = []
    for o in sc.objects:
        if o.type == 'MESH' and any(sl.material and sl.material.name == 'own_daub' for sl in o.material_slots):
            for sl in o.material_slots:
                if sl.material and sl.material.name == 'own_daub':
                    sl.material = m2; hit.append(o.name)
    print('assigned to', len(hit), 'objects:', hit[:8])
    wp = bpy.data.node_groups.get('WallPanel')
    if wp:
        for n in wp.nodes:
            if n.bl_idname == 'GeometryNodeSetMaterial':
                n.inputs['Material'].default_value = m2; print('WallPanel SetMaterial ->', m2.name)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v17.blend'), compress=True)
    print('saved materials_v17.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
