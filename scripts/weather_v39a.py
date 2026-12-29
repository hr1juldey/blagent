"""Pass v39a (29 Dec 2026): HYPOTHESIS A, the physics band itself is the sandpaper.
Two passes (v37, v38) kept the micro tilt at the derived 4.2..7.2 deg and the judge kept reading "sandpaper / roughcast".
A real limewash face is smooth (about 1..2 deg of micro tilt) and its contrast comes from the wash patches, not relief.
v39a: micro 0.2 -> Distance .010 m -> about 1.0 deg of micro tilt (the calibrated curve: +1.47 deg at .010), the wash
pair untouched (gain 3.5), trowel mottle relief 0.5 mm. The claim gate G_NORMAL_CHAIN will refuse the micro Distance:
that refusal IS the hypothesis under test (the band, not the material, may be wrong).
Builds materials_v39a.blend from v38 (plinth unchanged = v38).
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim, skill_gates

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v39a (29 Dec: hypothesis A, the micro band is the sandpaper)'


def C(v, tag='derived', src=S):
    return {'v': v, 'tag': tag, 'src': src}


def main():
    t0 = time.time()
    d = matclaim.load(str(CLAIMS / 'daub_wall_v38.json')); d['name'] = 'daub_wall_v39a'
    d['micro'] = C(0.2, 'derived', 'tilt ~1.0 deg: the calibrated curve gives +1.47 deg at Distance .010 m; a limewash face is smooth')
    d['layers'][3]['relief'] = C(0.5, 'derived', 'trowel mottle relief 0.5 mm')
    s = matclaim.load(str(CLAIMS / 'stone_plinth_v38.json')); s['name'] = 'stone_plinth_v39a'
    for claim, fn in ((d, 'daub_wall_v39a.json'), (s, 'stone_plinth_v39a.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:2] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET, '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))
        rows = skill_gates.run_claim(claim); f = skill_gates.failed(rows)
        print('  gates:', len(rows), 'rows,', len(f), 'failed', [(r['gate'], r['code']) for r in f])
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v38.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v39a.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v39a.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v38')
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v39a.blend'), compress=True)
    print('saved materials_v39a.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
