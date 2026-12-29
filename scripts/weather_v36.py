"""Pass v36 (29 Dec 2026): micro Distance .052 (band mid) + stone blocks gain 3, sharp joint edges. Was: pass v34/v35 (29 Dec 2026): the micro Distance calibrated on the Normal pass (inlier tilt: geometry 1.24 deg, micro +1.47 deg
at .010 m; the derived band 4.2..7.2 deg needs .038 m at micro 1.0). Same claims as v33, recompiled by the calibrated compiler.
Builds materials_v36.blend from v33.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'


def main():
    t0 = time.time()
    dc = matclaim.load(str(CLAIMS / 'daub_wall_v33.json')); dc['name'] = 'daub_wall_v36'
    sc = matclaim.load(str(CLAIMS / 'stone_plinth_v33.json')); sc['name'] = 'stone_plinth_v36'
    S36 = 'v36 (29 Dec: blocks gain 3 = per-block value spread; joint edges sharp at 12 mm)'
    bl = next(l for l in sc['layers'] if l['field']['kind'] == 'blocks')
    bl['field']['gain'] = {'v': 3.0, 'tag': 'assumed', 'src': S36}
    mj = next(l for l in sc['layers'] if l['field']['kind'] == 'bricks')
    mj['soft'] = {'v': 0.012, 'tag': 'derived', 'src': S36 + ': joint edge 2-3 mm, not a 60 mm soft lip'}
    for c in (dc, sc):
        assert not matclaim.validate(c) and matclaim.audit(c)['ok']
        matclaim.save(c, str(CLAIMS / (c['name'] + '.json')))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v33.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v36.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v36.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v33')
    for o in scn.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    own = bpy.data.materials.get('own_daub')
    print('own_daub in slots:', sum(1 for o in scn.objects for s in o.material_slots if s.material is own),
          '| long_wall slots:', [s.material.name if s.material else None for s in bpy.data.objects['long_wall'].material_slots],
          '| modifiers:', [(m.name, m.type, getattr(m, 'node_group', None) and m.node_group.name) for m in bpy.data.objects['long_wall'].modifiers])
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v36.blend'), compress=True)
    print('saved materials_v36.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
