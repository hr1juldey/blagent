"""probe_i8: the pass lines of I8, measured in Blender 5.3 (the bpy module).

Run from the repo root:  taskset -c 0-7 .venv/bin/python docs/design/materials_2026-12-28/probe_i8.py
No GUI, nothing of the owner's scene: throwaway scenes, boxes, the module's own compile_material()
and add_masks(). The measurements use the SAME helpers as the tests (tests/smith/
test_matclaim_world.py): orthographic EXR shots of the boxes' -Y faces, the rows read bottom-up,
the bands located where the layer's coverage crosses 50 percent and where it is gone (2 percent).

The pass lines (the task card's own words):
- moss on a 3 m wall lives in the lowest 0.5 m (cause low, world metres);
- moss on a sill at 1 m lives in its lowest 5 cm — the same 5 cm on a 3 m wall;
- edge wear is 2 cm wide on a plank and on a wall alike (bl_edge_dist, never a subdivision level;
  the old band was one cell, 1.5 m at level 1 on a 3 m face, STUDY 3.9);
- 'under a ledge' is a relation to the NAMED part 'ledge' (the claim's anchors);
- from_patch(): height_in_patch + the camera-solved patch box -> world-metre claims.
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests", "smith"))
import bpy                                          # noqa: E402
from blagent.smith import matclaim                  # noqa: E402
from test_matclaim_world import (                   # noqa: E402
    LUMA, RES, C, _box, _shot, _rows_z, _cols_x, _cross_down,
    _moss_claim, _edge_claim, _base_layer, _band_layer, _cleanup,
)

print("== I8: placement in world units, measured from pixels ==")

# ---------------------------------------------------------------- 1. moss on a 3 m wall, lowest 0.5 m
ob, me = _box('i8_wall', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
bpy.context.scene.collection.objects.link(ob)
m = matclaim.compile_material(_moss_claim(0.0, 0.5, "the camera solve: moss tops at 0.5 m"))
ob.data.materials.append(m)
print("audit:", matclaim.audit(_moss_claim(0.0, 0.5, "the camera solve"))["line"])
px, cz = _shot([ob], 3.3, res=192, samples=16)
lum = px @ LUMA
zs = _rows_z(cz, 3.3, 192)
plaster = lum[(zs > 1.5) & (zs < 2.5)].mean()
moss = lum[(zs > 0.03) & (zs < 0.15)].mean()
frac = np.clip((plaster - lum.mean(axis=1)) / (plaster - moss), 0, 1)
print(f"1. wall 3 m, cause low 0.0..0.5 m: 50% crossing at z {_cross_down(zs, frac, 0.5):.3f} m, "
      f"gone (2%) at z {_cross_down(zs, frac, 0.02):.3f} m  -> the band lives in the lowest 0.5 m")
_cleanup([ob], [me], [m])

# --------------------------------------------- 2. the same 5 cm band on a 10 cm sill AND the 3 m wall
claim = _moss_claim(1.00, 1.05, "the camera solve: the moss tops 5 cm above the sill's base")
ob, me = _box('i8_sill', (-0.25, 0.25), (-0.1, 0.0), (1.0, 1.10))
bpy.context.scene.collection.objects.link(ob)
m = matclaim.compile_material(claim)
ob.data.materials.append(m)
px, cz = _shot([ob], 0.15, res=192, samples=16)
lum = px @ LUMA
zs = _rows_z(cz, 0.15, 192)
plaster = lum[(zs > 1.06) & (zs < 1.10)].mean()
moss = lum[(zs > 1.0) & (zs < 1.02)].mean()
frac = np.clip((plaster - lum.mean(axis=1)) / (plaster - moss), 0, 1)
print(f"2a. sill 10 cm at 1 m, cause low 1.00..1.05: 50% at z {_cross_down(zs, frac, 0.5):.3f} m, "
      f"gone at z {_cross_down(zs, frac, 0.02):.3f} m -> 5 cm of WORLD height (the old box-fraction "
      "'Low' covered the sill's whole 10 cm)")
_cleanup([ob], [me], [m])
ob, me = _box('i8_wall2', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
bpy.context.scene.collection.objects.link(ob)
m = matclaim.compile_material(claim)
ob.data.materials.append(m)
px, cz = _shot([ob], 3.3, res=288, samples=16)
lum = px @ LUMA
zs = _rows_z(cz, 3.3, 288)
inside = lum[int(np.argmin(np.abs(zs - 1.012)))].mean()
above = lum[int(np.argmin(np.abs(zs - 1.09)))].mean()
print(f"2b. the SAME claim on the 3 m wall: luma {inside:.3f} at z 1.01 vs {above:.3f} at z 1.09 -> "
      f"still a 5 cm band; the band does not scale with the object")
_cleanup([ob], [me], [m])

# ------------------------------------------------------- 3. edge wear 2 cm on a plank and a wall alike
claim = _edge_claim(0.01, 0.02, "the worn band reaches 2 cm from the edges")
for name, ext, scale in (('plank 0.2 m', ((-0.1, 0.1), (-0.1, 0.0), (0.0, 0.2)), 0.24),
                         ('wall 3 m', ((-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0)), 3.3)):
    ob, me = _box('i8_' + name.split()[0], *ext)
    bpy.context.scene.collection.objects.link(ob)
    matclaim.add_masks(ob, cell=0.05)
    m = matclaim.compile_material(claim)
    ob.data.materials.append(m)
    px, cz = _shot([ob], scale, res=192, samples=16)
    lum = px @ LUMA
    zs = _rows_z(cz, scale, 192)
    mid = int(np.argmin(np.abs(zs - (zs.min() + zs.max()) / 2)))
    row = lum[mid]
    edge = row[:6].mean()
    core = row[RES // 2 - 12:RES // 2 + 12].mean() if scale > 0.5 else row[RES // 2 - 8:RES // 2 + 8].mean()
    prof = np.clip((row - core) / (edge - core), 0, 1)
    xs = _cols_x(scale, 192)
    left = ext[0][0]
    x50 = None
    xgone = None
    for i in range(len(xs) - 1):
        if x50 is None and prof[i] >= 0.5 > prof[i + 1]:
            t = (prof[i] - 0.5) / max(prof[i] - prof[i + 1], 1e-9)
            x50 = xs[i] + t * (xs[i + 1] - xs[i])
        if xgone is None and prof[i] >= 0.02 > prof[i + 1]:
            t = (prof[i] - 0.02) / max(prof[i] - prof[i + 1], 1e-9)
            xgone = xs[i] + t * (xs[i + 1] - xs[i])
    print(f"3. {name}, cause edge 0.01..0.02 m: 50% at {x50 - left:.4f} m from the edge, "
          f"gone at {xgone - left:.4f} m -> the band is {(xgone - left) * 100:.1f} cm wide, "
          "whatever the object (the old one-cell band: 37 cm on this wall at level 3)")
    _cleanup([ob], [me], [m])

# ---------------------------------------------------------------- 4. 'under a ledge': a named relation
LEDGE = (-0.15, 0.15, -0.30, 0.0, 2.10, 2.15)     # the ledge's own measured box, world metres
anchors = {"ledge": {k: C(v, "measured", "the ledge part's measured box, the room claims")
                     for k, v in zip(matclaim._BOX, LEDGE)}}
claim = {"name": "i8_streaks", "anchors": anchors, "layers": [
    _base_layer(),
    _band_layer("streaks", ("#2c2a1f", "#4a4530"), "under", 0.15, 0.0,
                "the streaks reach 0.15 m below the ledge", cause_part="ledge")]}
print("audit:", matclaim.audit(claim)["line"])
wall_ob, wall_me = _box('i8_wall3', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
ledge_ob, ledge_me = _box('i8_ledge', (-0.15, 0.15), (-0.30, 0.0), (2.10, 2.15))
bpy.context.scene.collection.objects.link(wall_ob)
bpy.context.scene.collection.objects.link(ledge_ob)
m = matclaim.compile_material(claim)
wall_ob.data.materials.append(m)
px, cz = _shot([wall_ob, ledge_ob], 3.3, res=192, samples=32)
lum = px @ LUMA
zs = _rows_z(cz, 3.3, 192)
r_top = int(np.argmin(np.abs(zs - 2.08)))
r_in = int(np.argmin(np.abs(zs - 2.06)))
r_below = int(np.argmin(np.abs(zs - 1.90)))
x_in, x_out = 192 // 2, int(np.argmin(np.abs(_cols_x(3.3, 192) - 0.55)))
print(f"4. streaks under 'ledge' (underside 2.10 m, 0.15 m deep): luma at z 2.08 "
      f"{lum[r_top, x_in]:.3f}, at 2.06 {lum[r_in, x_in]:.3f}, at 1.90 (ambient only) "
      f"{lum[r_below, x_in]:.3f}; 55 cm aside at 2.06 {lum[r_in, x_out]:.3f} -> the streak starts "
      "at the NAMED part's underside, reaches its claimed depth, and only inside its footprint")
_cleanup([wall_ob, ledge_ob], [wall_me, ledge_me], [m])

# ---------------------------------------------------------------- 5. from_patch: pixels -> world metres
pb = ((-0.9, 0.9), (-0.1, 0.4), (0.4, 2.8))       # the camera-solved patch box, world metres
for frac_top in (0.75, 0.1):
    c = matclaim.from_patch(pb, frac_top,
                            "see.measure height_in_patch + the camera-solved patch box")
    print(f"5. from_patch: height_in_patch {frac_top} (0 = the patch's top, z 2.8) -> world z "
          f"{c['v']:.3f} m, tag {c['tag']}, src '{c['src'][:60]}...'")
print("   (2.8 - 0.75 * 2.4 = 1.0; 2.8 - 0.1 * 2.4 = 2.56)")
