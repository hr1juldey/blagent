"""probe_see_math: numeric checks of the pure-math half of Claude's blagent_see.py (no Blender).

Run from the repo root:  taskset -c 0-7 .venv/bin/python docs/design/materials_2026-12-28/probe_see_math.py
blagent_see imports bpy at module level; here bpy is a stub, load() is replaced by a PIL loader with the
same layout (top-down rows, sRGB 0..1), and measure()/rectify()/delight()/shape_stats() are the file's own.
Every check prints the number it measured, so the study's claims can be re-run.
"""
import sys, types, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules["bpy"] = types.ModuleType("bpy")          # stub: nothing in the measured path touches bpy
import blagent_see as S                               # noqa: E402
from PIL import Image                                 # noqa: E402

rng = np.random.default_rng(7)
W, H = 320, 320


def load(path):
    a = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255.0
    return a


S.load = load


def save(name, a):
    p = os.path.join(HERE, "probe_out", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(p)
    return p


def to_srgb(lin):
    return np.where(lin <= .0031308, lin * 12.92, 1.055 * np.clip(lin, 0, 1) ** (1 / 2.2) - .055)


def blobs(n, size, stretch_y=1.0, seed=1):
    """Round (or y-stretched) blobs on a flat field, linear light, coverage about 25 percent."""
    r = np.random.default_rng(seed)
    lin = np.full((H, W, 3), .45, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    m = np.zeros((H, W), bool)
    for _ in range(n):
        cx, cy = r.uniform(0, W), r.uniform(0, H)
        m |= ((xx - cx) ** 2 + ((yy - cy) / stretch_y) ** 2) < size ** 2
    lin[m] = .12
    return to_srgb(lin), m


print("== 1. square quad, ISOTROPIC blobs: is the measured stretch 1.0? ==")
img, m = blobs(260, 9)
p = save("iso_square.png", img)
meas = S.measure(p)
for i, l in enumerate(meas["layers"]):
    print(f"  layer {i}: coverage {l['coverage']:.3f}  stretch {l['stretch']:.2f}  size_frac {l['size_frac']:.4f}  soft {l['soft']:.2f}  dark {np.round(l['dark'], 3)} light {np.round(l['light'], 3)}")

print("== 2. the SAME world surface, quad 2:1 (image 320 x 160), rectified to a 160 square ==")
img2, m2 = blobs(260, 9, seed=1)
img2 = np.repeat(img2[:160], 2, axis=0)             # the world surface is squashed 2x vertically in the photo
p2 = save("iso_quad_2to1.png", img2)
meas2 = S.measure(p2, quad=((0, 0), (1, 0), (1, .5), (0, .5)))
for i, l in enumerate(meas2["layers"]):
    print(f"  layer {i}: coverage {l['coverage']:.3f}  stretch {l['stretch']:.2f}  size_frac {l['size_frac']:.4f}  soft {l['soft']:.2f}")

print("== 3. square quad, vertical streaks (blobs stretched x4 along y): is stretch < 1 (vertical)? ==")
img3, m3 = blobs(260, 9, stretch_y=4.0, seed=3)
p3 = save("streak_square.png", img3)
meas3 = S.measure(p3)
for i, l in enumerate(meas3["layers"]):
    print(f"  layer {i}: coverage {l['coverage']:.3f}  stretch {l['stretch']:.2f}  size_frac {l['size_frac']:.4f}  soft {l['soft']:.2f}")

print("== 4. how many layers does the k rule pick? 1, 2, 3 colours ==")
for name, cols in (("one colour + noise", [(1.0, (.45, .45, .45))]),
                   ("two colours", [(.8, (.5, .5, .5)), (.2, (.15, .15, .15))]),
                   ("three colours", [(.7, (.5, .5, .5)), (.2, (.15, .15, .15)), (.1, (.1, .25, .08))])):
    r = np.random.default_rng(11)
    lin = np.zeros((H, W, 3), np.float32)
    # paint by coverage, random blobs
    lin[:] = cols[0][1]
    for cov, c in cols[1:]:
        mm = r.random((H // 4, W // 4)) < cov
        mm = np.repeat(np.repeat(mm, 4, 0), 4, 1)                       # 4 px grains
        lin[mm] = c
    lin *= (1 + .05 * r.standard_normal((H, W, 1)))                       # 5 percent sensor noise
    p4 = save(f"k_{len(cols)}.png", to_srgb(np.clip(lin, 0, 1)))
    fits = {k: S.kmeans(np.stack([S.lowpass(to_srgb(np.clip(lin, 0, 1))[..., i], 1.0) for i in range(3)], -1).reshape(-1, 3), k) for k in range(1, 5)}
    print(f"  {name}: inertia k=1..4 = " + ", ".join(f"{fits[k][1]:.5f}" for k in range(1, 5)))
    m4 = S.measure(p4)
    print(f"     measure() kept {len(m4['layers'])} layers: " + ", ".join(f"{l['coverage']:.2f}" for l in m4["layers"]))

print("== 5. delight(): REAL dark stains of two widths (albedo) on a flat lit surface, at the pipeline's 160 px scale ==")
a = np.full((S.N, S.N, 3), .5, np.float32)
yy, xx = np.mgrid[0:S.N, 0:S.N]
wide = ((xx - 50) ** 2 + (yy - 80) ** 2) < 30 ** 2                 # 60 px: 3/8 of the patch
narrow = ((xx - 115) ** 2 + (yy - 80) ** 2) < 7.5 ** 2              # 15 px: 1/10 of the patch
a[wide] = .25; a[narrow] = .25                                        # true albedo ratio 0.5 for both
p5 = save("stain.png", to_srgb(a))
patch = load(p5)
before = np.where(patch <= .04045, patch / 12.92, ((patch + .055) / 1.055) ** 2.4)
after = S.delight(patch)
lum_b = before @ S.LUMA; lum_a = after @ S.LUMA
field = ~(wide | narrow)
print(f"  lowpass sigma = {S.N / 5:.0f} px of a {S.N} px patch; true albedo ratio stain/field = 0.50 for both")
print(f"  60 px stain: before delight {lum_b[wide].mean() / lum_b[field].mean():.3f}  after delight {lum_a[wide].mean() / lum_a[field].mean():.3f}")
print(f"  15 px stain: before delight {lum_b[narrow].mean() / lum_b[field].mean():.3f}  after delight {lum_a[narrow].mean() / lum_a[field].mean():.3f}")

print("== 6. the fit's loss is blind to PLACEMENT: same histograms, different layout ==")
r = np.random.default_rng(5)
base = to_srgb(np.clip(np.full((160, 160, 3), .5) * (1 + .1 * r.standard_normal((160, 160, 3))), 0, 1))
base[:40] *= .5                                                   # dark band at the TOP
moved = base[::-1].copy()                                         # same pixels, band at the BOTTOM
shuffled = base.ravel().reshape(-1, 3)[r.permutation(160 * 160)].reshape(160, 160, 3)   # same histogram, no structure
print(f"  loss(base, moved)    = {S.loss(S.stats(base), S.stats(moved)):.4f}")
print(f"  loss(base, shuffled) = {S.loss(S.stats(base), S.stats(shuffled)):.4f}")
print(f"  loss(base, base)     = {S.loss(S.stats(base), S.stats(base)):.4f}")
