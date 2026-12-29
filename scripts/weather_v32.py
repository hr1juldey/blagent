"""Pass v32 (29 Dec 2026): the micro band the physics derivation asks for.
The compiler's micro bump now uses the sampled band only: 22/m (45 mm) + 45/m (22 mm) + 110/m (9 mm)
at weights .45/.35/.20 and Distance .0045 m at micro 1.0 (sigma_h ~ 0.24..0.40 mm -> 4.2..7.2 deg tilt).
Builds materials_v32.blend from v31 with the same claims (daub_wall_v31, stone_plinth_v31) compiled by the new compiler.
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'


def main():
    t0 = time.time()
    dc = matclaim.load(str(CLAIMS / 'daub_wall_v31.json')); dc['name'] = 'daub_wall_v32'
    sc = matclaim.load(str(CLAIMS / 'stone_plinth_v31.json')); sc['name'] = 'stone_plinth_v32'
    for c in (dc, sc):
        assert not matclaim.validate(c), matclaim.validate(c)
        assert matclaim.audit(c)['ok'], matclaim.audit(c)
        matclaim.save(c, str(CLAIMS / (c['name'] + '.json')))
    print('claims: daub micro', dc['micro']['v'], 'stone micro', sc['micro']['v'])
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v31.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v32.json')))
    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v32.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    old = bpy.data.materials.get('stone_plinth_v31') or bpy.data.materials.get('stone_plinth_v27')
    for o in scn.objects:
        for slot in o.material_slots:
            if slot.material is old:
                slot.material = ms
    for g in bpy.data.node_groups:
        if g.bl_idname == 'GeometryNodeTree':
            for nd in g.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value is old:
                    nd.inputs['Material'].default_value = ms
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v32.blend'), compress=True)
    print('saved materials_v32.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
