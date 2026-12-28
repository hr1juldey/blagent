"""Pass 10 (28 Dec 2026): stronger geometry (bevels and displacements raised to visible metres), water material
rebuilt (darker murk, roughness 0.015-0.07, coat 0.85), exposure rebalanced (sun 1.5, fill 300 W, exposure -0.2) so
the sunlit daub stops clipping. Opens materials_v9.blend, saves materials_v10.blend.
Run: PYTHONPATH=src .venv/bin/python scripts/pass10.py"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from geom_pass import water_mat    # noqa: E402


def main():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v9.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    stone = [o for o in sc.objects if o.type == 'MESH' and (o.name.startswith('footing') or o.name.startswith('side_footing') or o.name == 'long_base')]
    walls = [o for o in sc.objects if o.type == 'MESH' and o.name in ('long_wall', 'tall_wall_ground', 'tall_wall_upper', 'long_roof_gable', 'tall_roof_gable', 'tall_roof_gable_back')]
    wood = [o for o in sc.objects if o.type == 'MESH' and o.name in ('post1', 'post2', 'post3', 'steps', 'porch_deck', 'side_deck', 'floor_long', 'floor_tall', 'floor_upper')]
    def tune(objs, bev, d0, d1):
        for o in objs:
            for md in o.modifiers:
                if md.type == 'BEVEL':
                    md.width = bev
                if md.type == 'DISPLACE':
                    md.strength = d0 if md.name == 'disp0' else d1
    tune(stone, 0.05, 0.17, 0.045)
    tune(walls, 0.04, 0.024, 0.007)
    tune(wood, 0.02, 0.011, 0.003)
    wm = water_mat(); wm.use_fake_user = True
    for o in sc.objects:
        if o.type == 'MESH' and o.name.startswith('water_'):
            o.data.materials.clear(); o.data.materials.append(wm)
    sc.view_settings.exposure = -0.2
    for o in sc.objects:
        if o.type == 'LIGHT' and o.name == 'lab_sun': o.data.energy = 1.5
        if o.type == 'LIGHT' and o.name == 'lab_fill': o.data.energy = 300.0
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v10.blend'), compress=True)
    print('saved', LAB / 'materials_v10.blend')


if __name__ == '__main__':
    main()
