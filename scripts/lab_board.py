"""The measures board (28 Dec 2026): a Blender scene that shows the reference measurement work, for the owner.
Opens out/room/lab/materials_v2.blend, adds scene 'Measures': the reference frames as unlit image panels, the measured
colour clusters as swatches (emission, exact linear values), the texture readings (correlation length, anisotropy,
streak direction, coherence) and the camera calibration note, plus the two terrain v2 renders. Saves materials_v3.blend.
Run: PYTHONPATH=src .venv/bin/python scripts/lab_board.py"""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
REF = ROOT / 'out' / 'room' / 'claude_pkg' / 'reference'


def emission_mat(name, color=None, image=None):
    import bpy
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(em.outputs[0], out.inputs[0])
    if image:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = image
        nt.links.new(t.outputs['Color'], em.inputs['Color'])
    else:
        em.inputs['Color'].default_value = (*color, 1.0)
    return m


def panel(sc, name, x, z, w, h, mat):
    import bpy
    me = bpy.data.meshes.new(name); me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name='uv')
    uv = me.uv_layers[0].data
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv[i].uv = c
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.location = (x, 0, z); ob.data.materials.append(mat)
    return ob


def text(sc, s, x, z, size=0.34, mat=None):
    import bpy
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.size = size
    ob = bpy.data.objects.new('t', cu); sc.collection.objects.link(ob); ob.location = (x, 0, z); ob.rotation_euler = (1.5707963, 0.0, 0.0)
    if mat: ob.data.materials.append(mat)
    return ob


def main():
    import bpy, json
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v2.blend'))
    sc = bpy.data.scenes.get('Measures') or bpy.data.scenes.new('Measures')
    bpy.context.window.scene = sc
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new('board_world'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.02, 0.02, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0; sc.world = w
    white = emission_mat('txt', (0.8, 0.8, 0.8)); grey = emission_mat('txt_grey', (0.45, 0.45, 0.45))

    def pic(name, path, x, z, wd):
        im = bpy.data.images.load(str(path)); h = wd * im.size[1] / im.size[0]
        return panel(sc, name, x, z, wd, h, emission_mat('m_' + name, image=im))

    text(sc, 'the reference measurement, 28 Dec 2026', -19.0, 12.4, 0.7, white)
    pic('k1380', REF / 'k_1380.jpg', -15.0, 8.3, 8.0)
    text(sc, 'reference frame k_1380 (the video, the house asset)', -18.6, 11.2, 0.4, white)
    pic('beam', REF / 'ref_hero_beam.png', -6.0, 8.3, 6.4)
    text(sc, 'ref_hero_beam (timber)', -9.0, 11.2, 0.4, white)
    pic('wall', REF / 'ref_hero_longwall.png', 2.6, 8.3, 7.0)
    text(sc, 'ref_hero_longwall (daub)', -0.6, 11.2, 0.4, white)
    pic('v2sun', LAB / 'renders' / 'terrain_v2_into_sun.png', 11.6, 8.3, 8.0)
    text(sc, 'terrain v2 render: reverse key, sky, AgX', 8.0, 11.2, 0.4, grey)

    res = json.load(open('/home/riju279/.hermes/cache/scratch/rm_ref_hero_beam.png.json'))
    res2 = json.load(open('/home/riju279/.hermes/cache/scratch/rm_ref_hero_longwall.png.json'))
    for (d, x0, title) in ((res, -18.6, 'beam clusters: 70.7% / 14.9% / 14.3%'), (res2, -10.5, 'wall clusters: 70.1% / 25.4% / 4.4%')):
        text(sc, title, x0, 4.8, 0.4, white)
        for i, c in enumerate(d['clusters']):
            panel(sc, 'sw', x0 + 0.85 + i * 2.1, 3.0, 1.7, 1.7, emission_mat('sw', color=c['linear']))
            text(sc, '%s %.0f%%' % (c['hex'], 100 * c['coverage']), x0 + 0.85 + i * 2.1 - 0.75, 1.75, 0.35, white)

    b = res['texture']; wl = res2['texture']
    lines = [
        'beam texture: correlation length 4.3 px across, 19.1 px along the grain',
        '  anisotropy 4.47, streak direction 90 deg (vertical), coherence 0.19',
        '  high-pass energy 0.43 of the crop; green grid pitch 150 crop px',
        'wall texture: 2.3 px both ways, anisotropy 1.03, coherence 0.03',
        '  mottled daub, no direction; high-pass energy 0.47; grid pitch 125 px',
        'scale: k_1380 camera f = 748.7 px, height 5.33 m, wall depth about 15.5 m: 20.7 mm per frame px',
        'if a grid cell is 100 frame px: beam 13.8 mm/crop px (grain 59 mm across, 263 mm along), wall 16.6 (38 mm)',
        'the cell size is assumed (labels not read yet): until then every number stays in pixels',
    ]
    for i, ln in enumerate(lines):
        text(sc, ln, 0.3, 4.9 - i * 0.62, 0.42, white if i < 6 else grey)

    cam_d = bpy.data.cameras.new('board_cam'); cam_d.type = 'ORTHO'; cam_d.ortho_scale = 40.0
    cam = bpy.data.objects.new('board_cam', cam_d); sc.collection.objects.link(cam); cam.location = (-0.5, -40.0, 0.5)
    cam.rotation_euler = (1.5707963, 0.0, 0.0); sc.camera = cam
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v3.blend'), compress=True)
    print('saved', LAB / 'materials_v3.blend')


if __name__ == '__main__':
    main()
