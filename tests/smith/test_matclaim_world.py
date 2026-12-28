"""I8 measured: placement in world terms — every band a metre number, every relation to a named part.

The pass lines (the card's own words), measured from rendered pixels on throwaway scenes:
- moss on a 3 m wall lives in the lowest 0.5 m (cause 'low', world metres);
- moss on a sill at 1 m lives in its lowest 5 cm — the same 5 cm on a 3 m wall: the band does not
  scale with the object (the old Generated-coordinates 'Low' was a fraction of each object's own
  box, so a sill was moss over its whole height);
- edge wear is 2 cm wide on a plank and on a wall alike (cause 'edge' reads bl_edge_dist, the true
  metric distance; the old band was one subdivision cell — 1.5 m at level 1 on a 3 m face);
- 'under a ledge' is a relation to the NAMED part 'ledge' (the claim's anchors), the streak
  starting at the ledge's measured underside;
- from_patch(): the photo's height_in_patch + the camera-solved patch box -> world-metre claims.

All Blender work is in process (bpy in the project venv) on throwaway scenes and objects; nothing
touches the owner's scene.
"""
import math
import pathlib

import bpy
import numpy as np
import pytest

from blagent.smith import matclaim

RES = 96
LUMA = np.array([.2126, .7152, .0722])


def C(v, tag, src):
    return {"v": v, "tag": tag, "src": src}


def _box(name, x, y, z):
    pts = [(a, b, c) for a in x for b in y for c in z]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    return ob, me


def _shot(objs, scale, res=RES, samples=8):
    """an orthographic shot of the boxes' -Y faces: the camera centres on the objects' own bounds,
    right +X, up +Z. Linear RGB pixels; a throwaway scene."""
    zs = [o.bound_box[i][2] for o in objs for i in range(8)]
    cz = (min(zs) + max(zs)) / 2
    sc = bpy.data.scenes.new('i8t_s')
    cam = bpy.data.cameras.new('i8t_c')
    cam.type = 'ORTHO'
    cam.ortho_scale = scale
    co = bpy.data.objects.new('i8t_c', cam)
    co.location = (0, -2, cz)
    co.rotation_euler = (math.pi / 2, 0, 0)
    w = bpy.data.worlds.new('i8t_w')
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (1, 1, 1, 1)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.world = w
    for o in objs:
        sc.collection.objects.link(o)
    r = sc.render
    r.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    r.resolution_x = r.resolution_y = res
    r.image_settings.file_format = 'OPEN_EXR'
    import tempfile, os
    path = os.path.join(tempfile.mkdtemp(prefix='i8t_'), 'p.exr')
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    for o in objs:
        sc.collection.objects.unlink(o)
    for coll, x in ((bpy.data.scenes, sc), (bpy.data.objects, co), (bpy.data.cameras, cam),
                    (bpy.data.worlds, w)):
        coll.remove(x)
    return px, cz


def _rows_z(cz, scale, res=RES):
    """the world z of each image row. EXR rows are BOTTOM-origin (row 0 = the image's bottom =
    the world's lowest z with this camera), so z RISES with the row index."""
    return cz + ((np.arange(res) + 0.5) / res - 0.5) * scale


def _cols_x(scale, res=RES):
    return ((np.arange(res) + 0.5) / res - 0.5) * scale


def _cross_up(zs, frac, level):
    """the z where the coverage crosses LEVEL, scanning upward (from small z to large)"""
    for i in range(len(zs) - 1):
        if frac[i] < level <= frac[i + 1]:
            t = (level - frac[i]) / max(frac[i + 1] - frac[i], 1e-9)
            return zs[i] + t * (zs[i + 1] - zs[i])
    return None


def _cross_down(zs, frac, level):
    """the z where the coverage falls through LEVEL, scanning upward through the rows (z rising)"""
    for i in range(len(zs) - 1):
        if frac[i] >= level > frac[i + 1]:
            t = (frac[i] - level) / max(frac[i] - frac[i + 1], 1e-9)
            return zs[i] + t * (zs[i + 1] - zs[i])
    return None


def _cleanup(objs, meshes, mats):
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    for m in meshes:
        bpy.data.meshes.remove(m)
    for m in mats:
        bpy.data.materials.remove(m)
    for g in ('BL_Masks', 'BL_Layer'):
        grp = bpy.data.node_groups.get(g)
        if grp is not None and grp.users == 0:
            bpy.data.node_groups.remove(grp)


def _base_layer():
    return {"name": "plaster",
            "color": [C("#8c8a85", "measured", "the patch's light k-means cluster"),
                      C("#a5a29c", "measured", "the patch's light k-means cluster")],
            "rough": C(0.75, "assumed", "aged painted plaster, matte"),
            "metal": C(0.0, "assumed", "substance dielectric (painted plaster)"),
            "field": {"kind": "noise", "size": C(0.25, "measured", "the autocorrelation's crossing"),
                      "detail": C(2, "adopted", "the probe's detail")}}


def _band_layer(name, colors, cause, lo, hi, src, **extra):
    l = {"name": name,
         "color": [C(colors[0], "measured", "the patch's dark cluster"),
                   C(colors[1], "measured", "the patch's light cluster")],
         "rough": C(0.8, "assumed", "the band is matte"),
         "metal": C(0.0, "assumed", "substance dielectric"),
         "coverage": C(1.0, "measured", "the layer fills its band"),
         "soft": C(0.01, "adopted", "a crisp band edge for the measurement"),
         "bias": C(0.0, "adopted", "no bias: the band is the cause's own metres"),
         "cause": cause, "cause_lo": C(lo, "measured", src), "cause_hi": C(hi, "measured", src),
         "field": {"kind": "noise", "size": C(0.09, "measured", "the clumps' spacing"),
                   "detail": C(2, "adopted", "the probe's detail")}}
    l.update(extra)
    return l


def _moss_claim(lo, hi, src):
    return {"name": "i8_moss", "layers": [
        _base_layer(),
        _band_layer("moss", ("#26310c", "#59661c"), "low", lo, hi, src)]}


def _edge_claim(lo, hi, src):
    return {"name": "i8_wear", "layers": [
        {"name": "plank",
         "color": [C("#6b4526", "measured", "the plank's dark cluster"),
                   C("#a87a4a", "measured", "the plank's light cluster")],
         "rough": C(0.55, "assumed", "weathered softwood"),
         "metal": C(0.0, "assumed", "substance dielectric (softwood)"),
         "field": {"kind": "noise", "size": C(0.12, "measured", "the grain's autocorrelation"),
                   "detail": C(2, "adopted", "the probe's detail")}},
        _band_layer("wear", ("#c9bfae", "#d9d2c4"), "edge", lo, hi, src)]}


# ---------------------------------------------------------------- schema: metres, relations, provenance

def test_a_cause_without_metres_is_refused():
    claim = _edge_claim(0.01, 0.02, "the worn band reaches 2 cm")
    del claim["layers"][1]["cause_lo"]
    errs = matclaim.validate(claim)
    assert any("WORLD metres" in e for e in errs), errs


def test_under_names_a_real_anchor():
    good = {"name": "i8_u", "anchors": {
        "ledge": {k: C(v, "measured", "the ledge's measured box") for k, v in
                  zip(matclaim._BOX, (-0.15, 0.15, -0.3, 0.0, 2.1, 2.15))}},
        "layers": [_base_layer(),
                   _band_layer("streaks", ("#2c2a1f", "#4a4530"), "under", 0.15, 0.0,
                               "the streaks reach 0.15 m down", cause_part="ledge")]}
    assert matclaim.validate(good) == []
    line = matclaim.audit(good)["line"]
    assert "under ledge (underside 2.1 m, 0.15 m deep)" in line
    bad = {"name": "i8_u2", "layers": [_base_layer(),
                                       _band_layer("streaks", ("#2c2a1f", "#4a4530"), "under", 0.15, 0.0,
                                                   "the streaks reach 0.15 m down",
                                                   cause_part="nowhere")]}
    assert any("not among the claim's anchors" in e for e in matclaim.validate(bad))


def test_reflectance_is_never_a_silent_default():
    claim = _moss_claim(0.0, 0.5, "the camera solve")
    del claim["layers"][1]["rough"]
    errs = matclaim.validate(claim)
    assert any("reflectance is never a default" in e for e in errs), errs
    del claim["layers"][1]["metal"]
    errs = matclaim.validate(claim)
    assert sum("reflectance is never a default" in e for e in errs) == 2


def test_from_patch_turns_patch_fractions_into_world_metres():
    pb = ((-0.9, 0.9), (-0.1, 0.4), (0.4, 2.8))     # the camera-solved patch box, world metres
    c = matclaim.from_patch(pb, 0.75, "see.measure height_in_patch 0.75 + the camera solve")
    assert abs(c["v"] - 1.0) < 1e-6 and c["tag"] == "measured"
    c2 = matclaim.from_patch(pb, 0.0, "the patch's top row")
    assert abs(c2["v"] - 2.8) < 1e-6                # 0 is the TOP of the patch (see.measure S 109)


# ---------------------------------------------------------------- the mask: distance in metres

def test_bl_edge_dist_is_the_true_metric_distance():
    s, t, h = 1.5, 0.05, 1.5
    ob, me = _box('i8t_wall', (-s, s), (-t, 0.0), (0.0, 2 * h))
    bpy.context.scene.collection.objects.link(ob)
    matclaim.add_masks(ob, cell=0.05)
    ob.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    m = ob.evaluated_get(dg).to_mesh()
    co = np.array([v.co[:] for v in m.vertices])
    d = np.array([x.value for x in m.attributes['bl_edge_dist'].data])
    cav = np.array([x.value for x in m.attributes['bl_cavity_dist'].data])

    def seg(p, a, b):
        ab = b - a
        tt = np.clip(np.dot(p - a, ab) / np.dot(ab, ab), 0, 1)
        return np.linalg.norm(p - (a + tt * ab))

    X, Y, Z = (-s, s), (-t, 0.0), (0.0, 2 * h)
    Cc = [np.array(c) for c in [(x, y, z) for x in X for y in Y for z in Z]]
    edges = [(Cc[i], Cc[j]) for i in range(8) for j in range(i + 1, 8)
             if int(np.sum(np.abs(Cc[i] - Cc[j]) > 1e-9)) == 1]
    td = np.array([min(seg(p, a, b) for a, b in edges) for p in co])
    ob.evaluated_get(dg).to_mesh_clear()
    assert np.abs(d - td).max() < 1e-4                 # the attribute IS the distance, in metres
    assert cav.max() > 1e5                             # no concave edge: far, not zero (the guard)
    _cleanup([ob], [me], [])


# ---------------------------------------------------------------- the pass lines, from pixels

def test_moss_on_a_3m_wall_lives_in_the_lowest_half_metre():
    ob, me = _box('i8t_w', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
    bpy.context.scene.collection.objects.link(ob)
    m = matclaim.compile_material(_moss_claim(0.0, 0.5, "the camera solve: moss tops at 0.5 m"))
    ob.data.materials.append(m)
    px, cz = _shot([ob], 3.3)
    lum = px @ LUMA
    zs = _rows_z(cz, 3.3)
    plaster = lum[(zs > 1.5) & (zs < 2.5)].mean()          # clean rows well above the band
    moss = lum[(zs > 0.03) & (zs < 0.2)].mean()            # full moss near the ground
    frac = np.clip((plaster - lum.mean(axis=1)) / (plaster - moss), 0, 1)
    z50 = _cross_down(zs, frac, 0.5)                       # moss full at the bottom, fading UP
    zgone = _cross_down(zs, frac, 0.02)
    _cleanup([ob], [me], [m])
    assert 0.20 < z50 < 0.35, z50                          # the 50% crossing in the band's lower half
    assert 0.40 < zgone < 0.55, zgone                      # gone by 0.5 m: the lowest half metre


def test_the_same_5cm_band_on_a_sill_and_on_the_wall():
    claim = _moss_claim(1.00, 1.05, "the camera solve: the moss tops 5 cm above the sill's base")
    ob, me = _box('i8t_sill', (-0.25, 0.25), (-0.1, 0.0), (1.0, 1.10))
    bpy.context.scene.collection.objects.link(ob)
    m = matclaim.compile_material(claim)
    ob.data.materials.append(m)
    px, cz = _shot([ob], 0.15)                             # the sill's own 10 cm, tight in the view
    lum = px @ LUMA
    zs = _rows_z(cz, 0.15)
    plaster = lum[(zs > 1.06) & (zs < 1.10)].mean()        # references from INSIDE the sill
    moss = lum[(zs > 1.0) & (zs < 1.02)].mean()
    frac = np.clip((plaster - lum.mean(axis=1)) / (plaster - moss), 0, 1)
    z50 = _cross_down(zs, frac, 0.5)                       # the moss fades UP through the sill
    zgone = _cross_down(zs, frac, 0.02)
    _cleanup([ob], [me], [m])
    assert 1.02 < z50 < 1.035, z50                         # 5 cm of WORLD height, not the sill's own
    assert 1.03 < zgone < 1.085, zgone                     # support ends well inside the 10 cm sill
    # (the old box-fraction behaviour covered the sill's WHOLE height: zgone 1.10)
    # the same claim on the 3 m wall: still 5 cm (the band does not scale with the object)
    ob, me = _box('i8t_w2', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
    bpy.context.scene.collection.objects.link(ob)
    m = matclaim.compile_material(claim)
    ob.data.materials.append(m)
    px, cz = _shot([ob], 3.3, res=288)                     # the 5 cm band needs the pixels
    lum = px @ LUMA
    zs = _rows_z(cz, 3.3, 288)
    inside = lum[int(np.argmin(np.abs(zs - 1.012)))].mean()
    above = lum[int(np.argmin(np.abs(zs - 1.09)))].mean()
    _cleanup([ob], [me], [m])
    assert inside < 0.6 * above, (inside, above)           # mossed at 1.01, clean at 1.09


def test_edge_wear_is_2cm_on_a_plank_and_a_wall_alike():
    claim = _edge_claim(0.01, 0.02, "the worn band reaches 2 cm from the edges")
    for name, ext, scale in (('plank', ((-0.1, 0.1), (-0.1, 0.0), (0.0, 0.2)), 0.24),
                             ('wall', ((-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0)), 3.3)):
        ob, me = _box('i8t_' + name, *ext)
        bpy.context.scene.collection.objects.link(ob)
        matclaim.add_masks(ob, cell=0.05)
        m = matclaim.compile_material(claim)
        ob.data.materials.append(m)
        px, cz = _shot([ob], scale)
        lum = px @ LUMA
        zs = _rows_z(cz, scale)
        mid = int(np.argmin(np.abs(zs - (zs.min() + zs.max()) / 2)))   # a row clear of the top and
        row = lum[mid]                                                 # bottom bands: only side edges
        edge = row[:4].mean()                                          # at the border: full wear
        core = row[RES // 2 - 8:RES // 2 + 8].mean()                   # mid-face: clean wood
        prof = np.clip((row - core) / (edge - core), 0, 1)
        xs = _cols_x(scale)
        left = min(v[0] for v in (ext[0],))          # the face's own left edge, world metres
        x50 = None
        for i in range(len(xs) - 1):
            if prof[i] >= 0.5 > prof[i + 1]:
                t = (prof[i] - 0.5) / max(prof[i] - prof[i + 1], 1e-9)
                x50 = xs[i] + t * (xs[i + 1] - xs[i])
                break
        _cleanup([ob], [me], [m])
        assert x50 is not None, name
        # the 50% crossing sits ~1.5 cm IN FROM the face's left edge, whatever the object's size
        assert 0.009 < x50 - left < 0.017, (name, x50 - left)


def test_the_streak_under_a_named_ledge():
    anchors = {"ledge": {k: C(v, "measured", "the ledge part's measured box")
                         for k, v in zip(matclaim._BOX, (-0.15, 0.15, -0.3, 0.0, 2.1, 2.15))}}
    claim = {"name": "i8_streaks", "anchors": anchors, "layers": [
        _base_layer(),
        _band_layer("streaks", ("#2c2a1f", "#4a4530"), "under", 0.15, 0.0,
                    "the streaks reach 0.15 m below the ledge", cause_part="ledge")]}
    wall_ob, wall_me = _box('i8t_w3', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
    ledge_ob, ledge_me = _box('i8t_l', (-0.15, 0.15), (-0.3, 0.0), (2.1, 2.15))
    bpy.context.scene.collection.objects.link(wall_ob)
    bpy.context.scene.collection.objects.link(ledge_ob)
    m = matclaim.compile_material(claim)
    wall_ob.data.materials.append(m)
    px, cz = _shot([wall_ob, ledge_ob], 3.3)
    lum = px @ LUMA
    zs = _rows_z(cz, 3.3)
    r_in = int(np.argmin(np.abs(zs - 2.06)))           # near the top of the streak: it is strong
    r_below = int(np.argmin(np.abs(zs - 1.90)))       # below the streak's end, still in the ledge's
    # own ambient shadow — the wall under a jutting part is darker whatever the material says
    x_in, x_out = RES // 2, int(np.argmin(np.abs(_cols_x(3.3) - 0.55)))
    _cleanup([wall_ob, ledge_ob], [wall_me, ledge_me], [m])
    # the STREAK is the extra darkness at mid-streak over the ambient-only row 10 cm lower
    assert lum[r_in, x_in] < 0.7 * lum[r_below, x_in], (lum[r_in, x_in], lum[r_below, x_in])
    # and it lives ONLY inside the ledge's footprint: at the same height, 55 cm aside is clean
    assert lum[r_in, x_out] > 1.15 * lum[r_in, x_in], (lum[r_in, x_out], lum[r_in, x_in])
    # the streak starts at the ledge's underside (2.10): 2 cm under it is already streaked
    r_top = int(np.argmin(np.abs(zs - 2.08)))
    assert lum[r_top, x_in] < 0.7 * lum[r_below, x_in]


def test_patches_keep_to_the_cause_with_bias():
    """coverage + cause + bias: the field makes the patches, bias gates them (28 Dec 2026).
    bias 1: patches only inside the cause's band (0..0.5 m) at the asked coverage, clean above;
    bias 0: the cause is ignored, the same coverage everywhere (v22's uniform damage)."""
    def claim(bias):
        l = _band_layer("loss", ("#050505", "#0a0a0a"), "low", 0.5, 0.9, "the band fills to 0.5 m, gone at 0.9",
                        coverage=C(0.3, "measured", "the patch share inside the band"),
                        bias=C(bias, "assumed", "gating strength"))
        l["field"] = {"kind": "noise", "size": C(0.12, "measured", "patch spacing"),
                      "detail": C(2, "adopted", "the probe's detail")}
        return {"name": "i8t_gate", "layers": [_base_layer(), l]}
    out = {}
    for bias in (0.0, 1.0):
        ob, me = _box('i8t_g', (-1.5, 1.5), (-0.1, 0.0), (0.0, 3.0))
        bpy.context.scene.collection.objects.link(ob)
        m = matclaim.compile_material(claim(bias))
        ob.data.materials.append(m)
        px, cz = _shot([ob], 3.3)
        lum = px @ LUMA
        zs = _rows_z(cz, 3.3)
        dark = lum < 0.13                   # below half the clean base: mask above its midpoint
        band = dark[(zs > 0.02) & (zs < 0.45)].mean()      # full-strength cause rows
        above = dark[(zs > 1.5) & (zs < 2.5)].mean()
        _cleanup([ob], [me], [m])
        out[bias] = (float(band), float(above))
    assert out[1.0][0] > 0.08 and out[1.0][1] < 0.02, out       # gated: patches in the band only
    assert out[0.0][0] > 0.08 and out[0.0][1] > 0.08, out        # ungated: uniform everywhere
