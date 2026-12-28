"""The planks operator and the eight reference surfaces, I11 measured:

THE OPERATOR (STUDY 4.5: patterns as operators in code, never presets): a 'planks' field is a tab
lattice whose every size is a claim in metres — width (the tab pitch, centre to centre), exposure
(the course step), joint (the side gap), seam (the gap at each course boundary), stagger (the
per-course lateral offset), on two named object-space axes. Measured on the probe render: the bands
sit exactly where the metre numbers put them (a 0.2 m pitch on a 1 m plane, 400 px, is 80 px; a
0.142 m course is 56.8 px), the joint fraction of dark pixels is joint/width, the seam fraction is
seam/exposure, the stagger moves the joints by stagger mod width, and DOUBLING the width halves the
band count on the same code path — the numbers are the pattern, no per-surface branch exists (the
anti-preset test). The cost of one planks field is 2, the same as bricks.

THE EIGHT SURFACES (the study's open question 5): plaster, timber, shingles, stone base, moss, deck
planks, terrain, water — each a claim in tests/smith/fixtures/, every number provenance-tagged, all
within the 40-unit budget (measured 10 to 19). The deck and the shingles carry the operator with the
house's own numbers (gn_planks 0.16 + 0.012 pitch; TileSlope TileW 0.33, exposure 0.142 derived, the
owner's edge-to-edge no-gap ruling of 27 Dec), so what the layer model lacked for the house's
lattices is now an operator, not a preset.

All Blender work is in process (bpy in the project venv) on throwaway scenes; nothing touches the
owner's scene.
"""
import pathlib

import bpy
import numpy as np
import pytest

from blagent.smith import matclaim

FIX = pathlib.Path(__file__).parent / 'fixtures'
SURFACES = ('plaster', 'timber', 'shingle', 'stone_base', 'moss', 'deck_plank', 'terrain', 'water')


def C(v, tag, src):
    """one claim: value, provenance tag, source"""
    return {"v": v, "tag": tag, "src": src}


def planks_claim(width, joint, seam, stagger, exposure, name="_t_planks"):
    """one operator claim on a light-over-dark two-layer stack: the tabs mask the under layer"""
    return dict(
        name=name,
        layers=[
            dict(name="under", color=[C("#201812", "assumed", "test"), C("#2a2019", "assumed", "test")],
                 field=dict(kind="noise", size=C(0.5, "assumed", "test"), detail=C(1, "assumed", "test")),
                 rough=C(0.9, "assumed", "test"), metal=C(0.0, "adopted", "test")),
            dict(name="tabs", color=[C("#808080", "assumed", "test"), C("#e8e8e8", "assumed", "test")],
                 field=dict(kind="planks", width=C(width, "assumed", "test"), exposure=C(exposure, "assumed", "test"),
                            joint=C(joint, "assumed", "test"), seam=C(seam, "assumed", "test"),
                            stagger=C(stagger, "assumed", "test")),
                 rough=C(0.5, "assumed", "test"), metal=C(0.0, "adopted", "test")),
        ],
    )


def bands(px, axis, frac_thresh=0.5):
    """the dark band STARTS (px) along one axis of a probe render's channel: the threshold is the
    render's own midpoint (the surfaces' tab albedos differ, so a fixed 0.3 would be marginal)"""
    thr = (float(px.min()) + float(px.max())) / 2
    dark = (px < thr).mean(axis=axis) > frac_thresh
    starts = np.flatnonzero(np.diff(dark.astype(int)) == 1) + 1
    if dark[0]:                                        # a band beginning at row/column 0
        starts = np.concatenate(([0], starts))
    return starts


# ---------------------------------------------------------------- the operator, measured

def test_planks_pitch_and_joint():
    """a 0.2 m pitch with a 20 mm joint: five bands exactly 80 px apart, 10 percent dark"""
    m = matclaim.compile_material(planks_claim(0.2, 0.02, 0.0, 0.0, 1.0))
    px = matclaim.probe_render(m, 400, 1.0, point=True)[..., 0]
    starts = bands(px, 0)                              # columns (the width axis is x)
    assert list(starts) == [40, 120, 200, 280, 360]    # u in {-.4, -.2, 0, .2, .4}, 8 px bands
    frac = float((px < 0.3).mean())
    assert abs(frac - 0.1) < 0.03                      # joint 0.02 of the 0.2 pitch
    bpy.data.materials.remove(m)


def test_planks_seam():
    """a 50 mm seam on a 0.25 m course: four rows 100 px apart, 20 percent dark"""
    m = matclaim.compile_material(planks_claim(0.2, 0.0, 0.05, 0.0, 0.25))
    px = matclaim.probe_render(m, 400, 1.0, point=True)[..., 0]
    starts = bands(px, 1)                              # rows (the courses advance along y)
    assert list(starts) == [0, 100, 200, 300]
    frac = float((px < 0.3).mean())
    assert abs(frac - 0.2) < 0.04                      # seam 0.05 of the 0.25 exposure
    bpy.data.materials.remove(m)


def test_planks_stagger():
    """a 0.1 m stagger moves the joints of the next course by 0.1 mod 0.2 = 40 px"""
    m = matclaim.compile_material(planks_claim(0.2, 0.02, 0.0, 0.1, 0.25))
    px = matclaim.probe_render(m, 400, 1.0, point=True)[..., 0]
    course0 = bands(px[200:300], 0)                   # y in [-.25, 0) is one course
    course1 = bands(px[300:400], 0)                   # y in [-.5, -.25) the next
    off = (int(course1[0]) - int(course0[0])) % 80    # 80 px is the 0.2 m pitch
    assert abs(off - 40) <= 2                         # stagger 0.1 m mod width
    bpy.data.materials.remove(m)


def test_planks_doubling_the_width_is_not_a_preset():
    """the same code path, the width doubled: the band count drops 5 -> 3. No named surface, no
    per-surface branch: the operator IS the numbers (a preset would render the same either way)"""
    m1 = matclaim.compile_material(planks_claim(0.2, 0.02, 0.0, 0.0, 1.0))
    p1 = matclaim.probe_render(m1, 400, 1.0, point=True)[..., 0]
    m2 = matclaim.compile_material(planks_claim(0.4, 0.02, 0.0, 0.0, 1.0))
    p2 = matclaim.probe_render(m2, 400, 1.0, point=True)[..., 0]
    assert len(bands(p1, 0)) == 5 and len(bands(p2, 0)) == 3
    assert float((p1 < 0.3).mean()) - float((p2 < 0.3).mean()) > 0.03   # 10 vs 5 percent joints
    assert np.abs(p1 - p2).mean() > 0.01               # the renders differ materially
    bpy.data.materials.remove(m1)
    bpy.data.materials.remove(m2)


def test_planks_cost():
    """one planks field costs 2 (a lattice, like bricks); a shared field is counted once"""
    c = planks_claim(0.2, 0.02, 0.0, 0.0, 1.0)
    assert matclaim.cost(c) == 2 + 2 + 2 + 6           # noise (detail 1) 2 + planks 2 + 2 layers + 6
    c['layers'][1]['name'] = 'tabs again'
    c['layers'].append(dict(c['layers'][1]))           # the same field twice: shared, once
    assert matclaim.cost(c) == 2 + 2 + 3 + 6


def test_planks_refusals():
    """the operator is code with a signature: wrong shapes are refused with fixable strings"""
    c = planks_claim(0.2, 0.02, 0.0, 0.0, 1.0)
    c['layers'][1]['field']['axis'] = c['layers'][1]['field']['run'] = 'x'
    assert any('axis and run' in e for e in matclaim.validate(c))
    c = planks_claim(0.2, 0.02, 0.0, 0.0, 1.0)
    c['layers'][1]['field']['width'] = 0.2             # a bare number
    assert any('bare number' in e for e in matclaim.validate(c))
    c = planks_claim(0.02, 0.2, 0.0, 0.0, 1.0)         # joint >= width
    assert any('no tab would be left' in e for e in matclaim.validate(c))
    c = planks_claim(0.2, 0.02, 0.0, 0.0, 1.0)
    c['layers'][1]['field']['size'] = C(0.3, "assumed", "test")   # a noise knob, not the operator's
    assert any('carries width/exposure/joint/seam/stagger' in e for e in matclaim.validate(c))


def test_planks_in_the_audit_and_files():
    """the claim round-trips through its file and rebuilds digest for digest (the operator is data)"""
    c = planks_claim(0.172, 0.012, 0.012, 0.0, 6.5, "deck_roundtrip")
    p = pathlib.Path(matclaim.tempfile.mkdtemp()) / 'deck.json'
    matclaim.save(c, p)
    m1 = matclaim.compile_material(matclaim.load(p))
    d1 = matclaim.digest(m1)
    m2 = matclaim.rebuild(str(p))                      # rebuild removes m1 (same name) itself
    assert matclaim.digest(m2) == d1
    assert 'cost 12 of %d' % matclaim.BUDGET in matclaim.audit(matclaim.load(p))['line']
    bpy.data.materials.remove(m2)


# ---------------------------------------------------------------- the eight surfaces

@pytest.mark.parametrize('surface', SURFACES)
def test_surface_claim(surface):
    """each reference surface: valid, audited, within the 40-unit budget, compiles, renders"""
    claim = matclaim.load(FIX / f'matclaim_{surface}.json')
    assert matclaim.validate(claim) == []
    a = matclaim.audit(claim)
    assert a['ok'], a['faults']
    assert matclaim.cost(claim) <= matclaim.BUDGET
    m = matclaim.compile_material(claim)
    assert matclaim.read_claim(m) == claim
    wall = surface == 'deck_plank'                     # the deck's plane is local xz (gn_planks)
    px = matclaim.probe_render(m, 64, 1.0, wall=wall)
    assert px.shape == (64, 64, 3) and np.isfinite(px).all()
    bpy.data.materials.remove(m)


def test_deck_plank_lattice_is_the_house():
    """the deck spec's bands are gn_planks' own numbers: a 172 mm pitch, a 12 mm joint"""
    m = matclaim.compile_material(matclaim.load(FIX / 'matclaim_deck_plank.json'))
    px = matclaim.probe_render(m, 400, 1.0, wall=True, point=True)[..., 0]
    starts = bands(px, 0)                              # columns: the width axis is x on the xz wall
    assert len(starts) == 5                            # 1 m / 0.172 m = 5.8 -> 5 full bands
    gaps = np.diff(starts)
    assert np.all(np.abs(gaps - 400 * 0.172) < 4)      # the pitch, in pixels
    frac = float((px < 0.3).mean())
    assert abs(frac - 0.012 / 0.172) < 0.02           # the joint is the dark fraction
    bpy.data.materials.remove(m)


def test_shingle_courses_are_the_house():
    """the shingle spec's courses are TileSlope's: a 0.142 m step, the owner's edge-to-edge no gap"""
    m = matclaim.compile_material(matclaim.load(FIX / 'matclaim_shingle.json'))
    px = matclaim.probe_render(m, 400, 1.0, point=True)[..., 0]
    starts = bands(px, 1)                              # rows: the courses advance up the slope
    assert len(starts) == 7                            # 1 m / 0.142 m = 7.0 courses
    assert np.all(np.abs(np.diff(starts) - 400 * 0.142) < 4)
    assert not bands(px, 0).size                       # joint 0: no dark columns (edge to edge)
    bpy.data.materials.remove(m)
