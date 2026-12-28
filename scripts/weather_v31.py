"""Pass v31 (28 Dec 2026): fix the two claims against the merged skill gates (skills/material-realism
6abca0e) and get to zero claim findings:
- daub_wall_v31: L5 renamed 'L5 soot and age mottle' (a 'damp' word without coat was a real gate hit),
  algae layer relief -3 mm -> +0.5 mm (a 3 mm dip over a 60 mm soft lip read 3 deg, and algae is a film,
  not a fracture: gate G_BUMP_SLOPE).
- stone_plinth_v31: base detail 5 -> 6 (stone face wants 6..8), wet line and splash layers cause low ->
  walllow (metres above the masonry's own base; the footings get BL_PanelLocal like the daub walls).
Builds materials_v31.blend from v30. Prints the claim gate rows for both claims.
"""
import pathlib, sys, time, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim, skill_gates

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'v31 (28 Dec: claim fixes against the merged skill gates)'


def C(v, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': S}


def main():
    t0 = time.time()
    d = matclaim.load(str(CLAIMS / 'daub_wall_v30.json'))
    d['name'] = 'daub_wall_v31'
    d['layers'][4]['name'] = 'L5 soot and age mottle'
    d['layers'][6]['relief'] = C(0.5)
    s = matclaim.load(str(CLAIMS / 'stone_plinth_v27.json'))
    s['name'] = 'stone_plinth_v31'
    s['layers'][0]['field']['detail'] = C(6)
    for i in (2, 3):
        s['layers'][i]['cause'] = 'walllow'
    for claim, fn in ((d, 'daub_wall_v31.json'), (s, 'stone_plinth_v31.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:2] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET, '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))
        rows = skill_gates.run_claim(claim)
        f = skill_gates.failed(rows)
        print('  gates:', len(rows), 'rows,', len(f), 'failed', [(r['gate'], r['code']) for r in f])
        for r in f:
            print('   ', skill_gates.fmt(r)[:200] if hasattr(skill_gates, 'fmt') else r.get('why'))

    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v30.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v31.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v31.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v27')
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    grp = bpy.data.node_groups.get('BL_PanelLocal')
    added = 0
    for o in sc.objects:
        if o.type != 'MESH':
            continue
        if any(sl.material is ms for sl in o.material_slots):
            if not any(m.type == 'NODES' and m.node_group is grp for m in o.modifiers):
                mod = o.modifiers.new('BL_PanelLocal', 'NODES'); mod.node_group = grp; added += 1
    print('stone objects given BL_PanelLocal:', added)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v31.blend'), compress=True)
    print('saved materials_v31.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
