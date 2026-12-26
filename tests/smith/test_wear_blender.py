"""R7 wear on the side walls, the Blender half (owner 26 Dec 2026, fault 7; the pure half is tests/smith/test_wear.py).
Runs inside Blender (bpy 5.3.1 in this venv): about 6 minutes, most of it the exam's full_build.

Rules, one per case:
  1. the recipe a side wall gets (plaster, with the exam's left and right readings on the object) carries a wear mask
     whose coverage on a 5.6 x 3.2 m wall equals the measured share within COVERAGE_TOL = 0.06: its cells are chosen
     uniformly per Voronoi cell, so one wall's coverage scatters by about sqrt(p (1 - p) x 1.24 / n_cells) = 0.03 over
     its 300..500 cells (1.24: the area spread of Voronoi cells); the tolerance is two of those. A wall with no reading
     on the object (the back wall, an item) has a mask of exactly 0;
  2. the recipe without a reading renders pixel for pixel as the previous plaster recipe (max difference 1 / 255 on an
     unlit swatch): the back wall is unchanged by the wear;
  3. the exam build (full_build into out/wear_check) reads each side wall's share off the de-lighted photo within 0.03
     of the recorded reading (fixtures/exam_wear.json; the clay render is 12 samples), sets it on the left and right
     wall objects and on nothing else, and its render shows it: the share of each side wall's owned render pixels under
     75 percent of the wall's median luminance (the reading's own rule) is at least a third of the photo's share, at
     least 0.02, and at least the recorded pre-wear share (0.195 left, 0.123 right, from the lighting and the plain
     recipe's two tones) plus half the photo's share. The brief's '> 12 percent off the median colour' rule is printed,
     not asserted: the pre-wear render already read 0.30 and 0.17 under it (two median tones mixed by noise)."""
import json
import pathlib
import time

import bpy
import numpy as np
import pytest
from mathutils import Vector
from PIL import Image

from blagent.smith import build, materials, wear
from blagent.smith.camera import Camera
from conftest import PHOTO, exam_spec

FIX = pathlib.Path(__file__).with_name('fixtures')
OUT = pathlib.Path(__file__).resolve().parents[2] / 'out' / 'wear_check'      # the repo's scratch out/: the render is looked at
WALL_SIZE = (5.6, 3.2)               # m: the exam's side wall, its length along y and its height along z
COVERAGE_TOL = 0.06


def empty_scene():
    """the startup file, empty: the materials a test makes must be made AFTER this (it wipes every datablock)"""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def swatch(mat, props, path, res=(280, 160), emit=None, attrs=None):
    """render a plane WALL_SIZE at x = 0 (z from 0 to its height) carrying `props`, orthographic, 1 sample, Standard
    view, the world black; a former swatch's plane and camera are removed first. `emit` None -> the material as it is;
    else the material's surface is replaced by an Emission fed from the first output of the node named `emit`.
    `attrs`: point colour attributes on the plane (col, col2). Returns the sRGB float image (h, w, 3)."""
    for ob in [o for o in bpy.data.objects if o.name.startswith('swatch')]:
        bpy.data.objects.remove(ob)
    for w in [w for w in bpy.data.worlds if w.name.startswith('swatch')]:
        bpy.data.worlds.remove(w)
    me = bpy.data.meshes.new('swatch')
    L, H = WALL_SIZE
    me.from_pydata([(0, -L / 2 - 0.5, -0.5), (0, L / 2 + 0.5, -0.5), (0, L / 2 + 0.5, H + 0.5), (0, -L / 2 - 0.5, H + 0.5)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new('swatch', me)
    bpy.context.collection.objects.link(ob)
    for k, v in (attrs or {}).items():
        a = me.color_attributes.new(name=k, type='FLOAT_COLOR', domain='POINT')
        for i in range(4):
            a.data[i].color = v
    for k, v in (props or {}).items():
        ob[k] = v
    me.materials.append(mat)
    if emit:
        nt = mat.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(next(o for o in nt.nodes[emit].outputs if o.enabled), em.inputs['Color'])
        nt.links.new(em.outputs[0], out.inputs['Surface'])
    cd = bpy.data.cameras.new('swatch_cam')
    cd.type, cd.ortho_scale = 'ORTHO', L
    cam = bpy.data.objects.new('swatch_cam', cd)
    cam.location, cam.rotation_euler = (-6.0, 0, H / 2), Vector((1, 0, 0)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(cam)
    sc = bpy.context.scene
    sc.camera = cam
    w = bpy.data.worlds.new('swatch_world')
    sc.world = w
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs['Strength'].default_value = 0.0
    sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising = 'CYCLES', 1, False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = res[0], res[1], 100
    sc.view_settings.view_transform, sc.view_settings.exposure = 'Standard', 0.0
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return np.asarray(Image.open(path).convert('RGB'), np.float32) / 255.0


def plaster():
    build.purge()
    s = materials.S('plaster')
    materials.REG['plaster'](s)
    return s.m


def old_plaster():
    """the plaster recipe before the wear (commit 927bfec): two median tones by a noise mask"""
    def recipe(s):
        peel = s.mask(s.noise(2.5, detail=8), 0.52, 0.64, 0.6)
        s.finish(s.mix(peel, s.col, s.col2), 0.88, s.noise(30), 0.4)
    build.purge()
    s = materials.S('plaster_old')
    recipe(s)
    return s.m


def base_color(mat):
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    return bsdf.inputs['Base Color'].links[0].from_node.name


def budget_of(name):
    r = json.loads((FIX / 'exam_wear.json').read_text())['delight'][name]
    return wear.budget(r, WALL_SIZE[1])


def test_the_side_walls_recipe_carries_a_wear_mask_of_the_measured_share():
    empty_scene()
    mat = plaster()
    assert 'SX_WEAR_MASK' in mat.node_tree.nodes, 'the recipe carries no wear mask'
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ('left_wall', 'right_wall'):
        b = budget_of(name)
        img = swatch(mat, wear.props(b), OUT / f'mask_{name}.png', emit='SX_WEAR_MASK')
        cov = float((img.mean(axis=2) > 0.5).mean())
        print(f'  {name}: share {b["share"]:.3f} (low {b["low"]:.3f}; band {b["band"]:.3f} streak {b["streak"]:.3f} '
              f'flake {b["patch"]:.3f}) -> mask coverage {cov:.3f}')
        assert cov == pytest.approx(b['share'], abs=COVERAGE_TOL), (name, cov, b['share'])
    img = swatch(mat, None, OUT / 'mask_none.png', emit='SX_WEAR_MASK')       # no reading on the object
    assert float((img > 0.5).mean()) == 0.0


def test_the_recipe_without_a_reading_is_the_previous_one():
    empty_scene()
    new, old = plaster(), old_plaster()
    b = budget_of('left_wall')
    OUT.mkdir(parents=True, exist_ok=True)
    a = swatch(old, None, OUT / 'old_plain.png', emit=base_color(old))
    c = swatch(new, None, OUT / 'new_plain.png', emit=base_color(new))
    assert float(np.abs(a - c).max()) <= 1.0 / 255, 'the plain recipe moved'
    worn = swatch(new, wear.props(b), OUT / 'new_worn.png', emit=base_color(new))
    assert float(np.abs(a - worn).max()) > 0.2, 'the worn recipe is the plain one'


def test_the_exam_build_gives_its_side_walls_their_measured_wear(tmp_path):
    spec = exam_spec(tmp_path / 'exam')
    OUT.mkdir(parents=True, exist_ok=True)
    t = time.time()
    rep = build.full_build(spec, PHOTO, str(OUT), samples=8, save=False)
    print(f'full_build {time.time() - t:.0f} s')
    rec = json.loads((FIX / 'exam_wear.json').read_text())
    assert 'wear' in rep, 'the report carries no wear reading'
    print('wear_line:', rep.get('wear_line'))
    for name in ('left_wall', 'right_wall'):
        r = rep['wear'][name]
        print(f'  {name}: {json.dumps(r)}')
        assert abs(r['share'] - rec['delight'][name]['share']) <= 0.03, (name, r['share'], rec['delight'][name]['share'])
        ob = bpy.data.objects[name]
        p = wear.props(r['budget'])
        assert p and ob['sx_wear'] == pytest.approx(p['sx_wear']) and list(ob['sx_wear_dark']) == pytest.approx(p['sx_wear_dark'])
    untouched = [o.name for o in bpy.data.objects if 'sx_wear' in o.keys()]
    assert sorted(untouched) == ['left_wall', 'right_wall'], untouched          # the back wall, the items: nothing
    cam = Camera(**spec['camera'])
    names, grid = build.idmap(cam)
    ex = build.item_mask(spec, (cam.h, cam.w))
    img = np.asarray(Image.open(OUT / 'render.png').convert('RGB'), np.float32) / 255.0
    before = OUT.parent / 'exam_final' / 'render.png'                        # the owner's reference render (fault 7)
    old = np.asarray(Image.open(before).convert('RGB'), np.float32) / 255.0 if before.exists() else None
    for name in ('left_wall', 'right_wall'):
        sel = wear.owned(grid, names, name, ex)
        W = rep['wear'][name]['share']
        share, dev = wear.wear_share(img, sel), wear.render_share(img, sel)
        assert rep['wear_render'][name]['dev'] == pytest.approx(dev, abs=1e-3)
        assert rep['wear_render'][name]['share'] == pytest.approx(share, abs=1e-3)
        line = (f'  {name}: photo share {W:.3f} -> render under 75 percent of its median {share:.3f} '
                f'(recorded before the wear {rec["render_before"][name]["share"]:.3f}); render off its median colour by '
                f'more than 12 percent {dev:.3f} (before {rec["render_before"][name]["dev"]:.3f})')
        if old is not None:
            line += f'; the owner\'s exam_final render: {wear.wear_share(old, sel):.3f} / {wear.render_share(old, sel):.3f}'
        print(line)
        # the wear shows: at least a third of the photo's share, at least 0.02, and at least half the share added to
        # what the lighting and the plain recipe already put under the line (the other half may fall on dark pixels)
        assert share >= max(W / 3, 0.02, rec['render_before'][name]['share'] + W / 2), (name, share, W)
