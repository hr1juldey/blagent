"""Pass v39c (29 Dec): A + B together: the v39a daub (micro ~1 deg: the judge passed it as smooth hand-troweled limewash)
on the v39b plinth (joints and faces as geometry). Builds materials_v39c.blend from v39b."""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'


def main():
    t0 = time.time()
    dc = matclaim.load(str(CLAIMS / 'daub_wall_v39a.json')); dc['name'] = 'daub_wall_v39c'
    sc = matclaim.load(str(CLAIMS / 'stone_plinth_v38.json')); sc['name'] = 'stone_plinth_v39c'
    for c in (dc, sc):
        assert not matclaim.validate(c) and matclaim.audit(c)['ok']
        matclaim.save(c, str(CLAIMS / (c['name'] + '.json')))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v39b.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v39c.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v39c.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v38')
    for o in scn.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v39c.blend'), compress=True)
    print('saved materials_v39c.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
