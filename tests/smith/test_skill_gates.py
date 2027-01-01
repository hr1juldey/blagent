"""The material-realism skill tree (skills/materials) and its CODE-ENFORCED gates (skill_gates.py), proven the owner's way:
every gate CAN FAIL (a bad claim / shader / scene / array fails with the numeric reason) and passes the good case; every gate
id a lesson names exists, has a test here and a lesson of its own; the compiled daub_wall_v27 claim of the owner's tree passes
the claim-level gates while the v26 config the consult read fails them; the selector (skills.for_task) returns the small
ordered set for a stage with a hint, with no side channel. And the owner's correction: the gates GENERALISE: the family is
declared (then inferred, else generic), a family without a recorded band skips, never fails; a new family is a dict entry;
the texture bands live at one pixel pitch and a wrong pitch is refused; the face budget is per square metre; a scene
without a role skips its gates; no user-facing row, trigger or stage names a house.

Pure numpy on dicts: no bpy, no renders, seconds. The owner's tree is READ ONLY (its claims are parsed, nothing written).
Run from the repo root: PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q
"""
import ast
import json
import math
import pathlib
import re

import numpy as np
import pytest

from hitch.smith import skill_gates as sg
from hitch.smith import skills

ROOT = pathlib.Path(__file__).resolve().parents[2]
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
MAIN_TREE = pathlib.Path(_ROOT)          # the owner's live tree: read only
CLAIMS = MAIN_TREE / 'out' / 'room' / 'lab' / 'claims'
PROVED_FAIL = {}            # gate id -> the failing value its test produced (the meta-test at the end reads it)
HOUSE_WORDS = re.compile(r"\b(daub\w*|wattle|plinth|limewash|medieval|long_wall|stone_plinth|v2[67]|giraffe|chocolate|eaves?|stilt\w*|"
                         r"oak|adze|arris\w*|soffit|leaded|under-deck|laths?|own_\w+)\b")


# ---------------------------------------------------------------- proof helpers
def prove_fail(gid, rows):
    """the gate failed the bad case with a numeric reason; remember it for test_every_gate_has_a_test_that_lets_it_fail"""
    bad = [r for r in rows if not r['ok']]
    assert bad, f'{gid} did not fail the bad case:\n' + '\n'.join(sg.fmt(r) for r in rows)
    for r in bad:
        assert r['code'] != 'OK' and r['why'], sg.fmt(r)
        assert isinstance(r['value'], (int, float)) and not isinstance(r['value'], bool), sg.fmt(r)
        assert isinstance(r['bar'], (int, float)) and not isinstance(r['bar'], bool), sg.fmt(r)
    PROVED_FAIL[gid] = bad[0]['value']
    return bad


def all_ok(gid, rows):
    bad = [r for r in rows if not r['ok']]
    assert rows, f'{gid} said nothing about the good case'
    assert not bad, f'{gid} failed the good case:\n' + '\n'.join(sg.fmt(r) for r in bad)
    return rows


def codes(rows):
    return {r['code'] for r in rows}


# ---------------------------------------------------------------- claim fixtures (every number {'v','tag','src'} as matclaim.save writes it)
def C(v):
    return {'v': v, 'tag': 'assumed', 'src': 'test'}


def noise(size, detail, stretch=(1.0, 1.0, 1.0), rough=None):
    f = dict(kind='noise', size=C(size), detail=C(detail), stretch=[C(s) for s in stretch])
    if rough is not None:
        f['rough'] = C(rough)
    return f


def L(name, colors, field, rough, rvar, relief, soft, coverage=1.0, **kw):
    d = dict(name=name, color=[C(c) for c in colors], field=field, rough=C(rough), metal=C(0.0), rvar=C(rvar),
             relief=C(relief), soft=C(soft), coverage=C(coverage))
    d.update({k: v for k, v in kw.items()})
    return d


def weak_daub():
    """daub_wall_v26 as the consult read it: limewash x0.84 dark, detail 1..3 at the .5 default, wide lips, world-z bands, a
    detail-1 curtain at 0.10 m x 10, no sheen, no coat (the numbers of the consult prompt)"""
    return dict(name='daub_wall_v26', macro=C(0.12), micro=C(0.5), warp=C(0.35), vary=C(0.08), layers=[
        L('L1 limewash sun-bleached', ('#8b8478', '#a59d8d'), noise(0.55, 3), 0.84, 0.12, 2.0, 0.18),
        L('L2 lime render at chipped arrises', ('#9b9383', '#b2a896'), noise(0.07, 2), 0.78, 0.10, -1.5, 0.08, 0.60,
          cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0)),
        L('L3 daub core deep losses at the base', ('#443a2c', '#655642'), noise(0.28, 2), 0.92, 0.08, -3.5, 0.05, 0.12,
          cause='low', cause_lo=C(1.40), cause_hi=C(1.95), bias=C(1.0)),
        L('L4 wattle in the deepest losses', ('#2a2219', '#352b1f'), noise(0.025, 1, (1, 1, 4)), 0.88, 0.08, -4.0, 0.04, 0.05,
          cause='low', cause_lo=C(1.40), cause_hi=C(1.68), bias=C(1.0)),
        L('L5 hairline cracks', ('#534c42', '#706a5c'), dict(kind='cracks', size=C(0.32), width=C(0.006), detail=C(1),
                                                          stretch=[C(1), C(1), C(1.5)]), 0.88, 0.06, -1.0, 0.05, 0.05,
          cause='facing', face=[C(-0.4), C(-0.9), C(0.0)], cause_lo=C(0.35), cause_hi=C(0.85), bias=C(0.5)),
        L('L6 algae and damp rising from the plinth', ('#3d4431', '#585a43'), noise(0.5, 2), 0.90, 0.10, 0.4, 0.22, 0.45,
          cause='low', cause_lo=C(1.40), cause_hi=C(2.30), bias=C(1.0)),
        L('L7 rain streaks and soot under the eave', ('#544e43', '#77705f'), noise(0.10, 1, (1, 1, 10)), 0.82, 0.08, -0.4, 0.18, 0.35,
          placement={'axis': 'z', 'lo': C(2.45), 'hi': C(3.70)}),
    ])


def good_daub():
    """daub_wall_v27's numbers (scripts/weather_v27.py): bright lime, detail 5..7 at .65, 10 mm losses with 2 mm lips gated by
    walllow, streaks detail 5 stretch 3 placed by wallz, sheen .25, a damp coat .35"""
    return dict(name='daub_wall_v27', macro=C(0.12), micro=C(0.6), warp=C(0.45), vary=C(0.08), sheen=C(0.25),
                sheen_rough=C(0.85), coat_rough=C(0.35), layers=[
        L('L1 sun-bleached limewash (bright slaked lime)', ('#b0a898', '#cbc4b4'), noise(0.55, 7, rough=0.65), 0.80, 0.30, 1.2, 0.18),
        L('L2 lime render at chipped arrises', ('#bdb5a4', '#d2c9b8'), noise(0.07, 3, rough=0.62), 0.84, 0.14, -3.0, 0.03, 0.60,
          cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0)),
        L('L3 daub core deep losses at the base', ('#4c4030', '#77664e'), noise(0.28, 3, rough=0.6), 0.95, 0.15, -10.0, 0.02, 0.30,
          cause='walllow', cause_lo=C(0.0), cause_hi=C(0.70), bias=C(1.0)),
        L('L4 wattle sticks in the deepest losses', ('#2a2219', '#3a2e20'), noise(0.025, 1, (1, 1, 4)), 0.92, 0.10, -14.0, 0.012, 0.06,
          cause='walllow', cause_lo=C(0.0), cause_hi=C(0.30), bias=C(1.0)),
        L('L5 straw flecks in the daub', ('#c2ab6e', '#d8c488'), noise(0.012, 1, (1, 1, 6)), 0.90, 0.10, 1.0, 0.015, 0.05,
          cause='walllow', cause_lo=C(0.0), cause_hi=C(0.80), bias=C(1.0)),
        L('L6 hairline cracks (warped, gated)', ('#5a5348', '#7a7364'), dict(kind='cracks', size=C(0.45), width=C(0.004), detail=C(2),
                                                             stretch=[C(1), C(1), C(1.5)]), 0.90, 0.10, -2.5, 0.08, 0.05,
          cause='facing', face=[C(-0.4), C(-0.9), C(0.0)], cause_lo=C(0.35), cause_hi=C(0.85), bias=C(0.5)),
        L('L7 algae, damp and wet coat rising from the plinth', ('#3d4431', '#5a5d45'), noise(0.55, 5, rough=0.65), 0.50, 0.20, 0.5, 0.22, 0.50,
          coat=C(0.35), cause='walllow', cause_lo=C(0.0), cause_hi=C(1.20), bias=C(1.0)),
        L('L8 rain streaks and soot under the eave', ('#5a5449', '#7a7263'), noise(0.35, 5, (1, 1, 3), rough=0.6), 0.82, 0.15, -0.5, 0.20, 0.40,
          placement={'axis': 'wallz', 'lo': C(1.10), 'hi': C(2.35)}),
    ])


def weak_stone():
    """stone_plinth_v24: 0.30 m Perlin detail 3 face, no blocks, wet line on world z"""
    return dict(name='stone_plinth_v24', macro=C(0.25), micro=C(0.5), warp=C(0.4), vary=C(0.0), layers=[
        L('stone face', ('#7d7768', '#a39a86'), noise(0.30, 3), 0.80, 0.10, 2.0, 0.18),
        L('wet line rising damp', ('#3d3e33', '#575442'), noise(0.5, 2), 0.55, 0.10, -0.8, 0.22, 0.50, cause='low', cause_lo=C(0.0), cause_hi=C(0.7), bias=C(1.0)),
        L('chipped edges and corners', ('#5a5548', '#7d6666'), noise(0.08, 3), 0.90, 0.10, 5.0, 0.05, 0.55, cause='corner', cause_lo=C(0.8), cause_hi=C(0.99), bias=C(1.0)),
    ])


def good_stone():
    """a coursed rubble plinth: blocks (bricks, course .22 m) with -10 mm mortar, a face at detail 6 / rvar .25, sheen"""
    return dict(name='stone_plinth_v28', macro=C(0.25), micro=C(0.5), warp=C(0.40), vary=C(0.10), sheen=C(0.20), sheen_rough=C(0.85),
                coat_rough=C(0.30), layers=[
        L('stone face (weathered rubble)', ('#7d7768', '#a39a86'), noise(0.30, 6, rough=0.65), 0.80, 0.25, 2.0, 0.18),
        L('lime mortar joints', ('#6a6457', '#807a69'), dict(kind='bricks', size=C(0.22), detail=C(2), stretch=[C(1), C(1), C(1)]), 0.92, 0.10, -10.0, 0.03),
        L('wet line rising from the ground', ('#34352c', '#4c4a3a'), noise(0.12, 5, rough=0.65), 0.40, 0.20, -0.8, 0.15, 0.55, coat=C(0.30),
          cause='walllow', cause_lo=C(0.0), cause_hi=C(0.70), bias=C(1.0)),
        L('chipped edges and corners', ('#5a5548', '#7d7666'), noise(0.08, 3, rough=0.6), 0.90, 0.10, -6.0, 0.008, 0.60, cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0)),
    ])


def surface_claim(family=None, name='surface_7', spread=(0.42, 0.90)):
    """a neutral, scene-free claim: a coat, a scuffed low-roughness layer, a chipped deep loss; no family word in any name"""
    c = dict(name=name, macro=C(0.12), micro=C(0.6), warp=C(0.45), vary=C(0.08), layers=[
        L('coat', ('#a89c8c', '#cfc5b2'), noise(0.55, 7, rough=0.65), spread[1], 0.30, 1.2, 0.18),
        L('scuff', ('#8a8275', '#a89f90'), noise(0.12, 5, rough=0.65), spread[0], 0.14, 0.3, 0.10, 0.40),
        L('deep loss', ('#4c4030', '#77664e'), noise(0.28, 3, rough=0.6), 0.95, 0.15, -10.0, 0.02, 0.30,
          cause='walllow', cause_lo=C(0.0), cause_hi=C(0.70), bias=C(1.0)),
    ])
    if family:
        c['family'] = family
    return c


def stilted_scene():
    """the house of the consult: a ground wall on a 1.40 m deck and a stilted upper storey whose surface starts at 2.40 m"""
    return dict(walls=[dict(name='long_wall', base_z=1.40, height=2.30, attrs=['wall_z', 'wall_h']),
                       dict(name='tall_wall_upper', base_z=2.40, height=2.30, attrs=['wall_z', 'wall_h'])])


# ---------------------------------------------------------------- shader fixtures (describe_material's shape)
def good_shader():
    return dict(name='mat_good', principled_count=1, bsdf_normal_from=1, view=dict(width_m=3.5, pixels=960), bumps=[
        dict(distance_m=0.001, strength=1.0, height_source='layers', normal_from=None),
        dict(distance_m=0.010, strength=1.0, height_source='micro', normal_from=0,         # 29 Dec: the judge's band: ~1 deg for lime (micro 1.0 = .010 m)
             frequencies_per_m=[22.0, 45.0, 110.0], detail=[3, 5, 3], persistence=[0.60, 0.65, 0.65])])


def weak_shader():
    """ONE bump fed by the summed layer heights plus a 260/m micro noise"""
    return dict(name='mat_weak', principled_count=1, bsdf_normal_from=0, view=dict(width_m=3.5, pixels=960), bumps=[
        dict(distance_m=0.001, strength=1.0, height_source='layers', normal_from=None,
             frequencies_per_m=[260.0], detail=[2], persistence=[0.5])])


# ---------------------------------------------------------------- scene fixtures (role words)
def _sun(grazing_deg):
    """a unit vector toward the sun sitting `grazing_deg` off a surface whose outward normal is +y (asin |N.L| = the angle)"""
    s, r = math.sin(math.radians(grazing_deg)), math.cos(math.radians(grazing_deg))
    return [r * math.cos(math.radians(20.0)), s, r * math.sin(math.radians(20.0))]


def weak_scene():
    return dict(walls=[dict(name='long_wall', base_z=1.40, height=2.30, attrs=[]), dict(name='tall_wall_upper', base_z=2.40, height=2.30, attrs=[])],
                objects=[dict(name='long_wall', role='wall', faces=7_298_848, area_m2=18.4, subsurf_level=3, has_displace=True),
                         dict(name='P_window', role='window', faces=96, reveal_recess_m=0.0),
                         dict(name='P_door', role='door', faces=48, reveal_recess_m=0.0),
                         dict(name='long_wall/panel', role='panel', disp_p5_p95_mm=0.0),
                         dict(name='frame', role='member', family='timber', silhouette_rms_mm=0.0, subsurf_level=3, has_displace=False)],
                sun=dict(direction=_sun(4.0), intensity=0.30), hero_normal=[0.0, 1.0, 0.0],
                world_strength=0.20, exposure=-0.2, denoise=dict(input_passes=False, spp=32))


def good_scene():
    return dict(walls=[dict(name='long_wall', base_z=1.40, height=2.30, attrs=['wall_z', 'wall_h']),
                       dict(name='tall_wall_upper', base_z=2.40, height=2.30, attrs=['wall_z', 'wall_h'])],
                objects=[dict(name='long_wall', role='wall', faces=450_000, area_m2=18.4, subsurf_level=1, has_displace=True),
                         dict(name='P_window', role='window', faces=420, reveal_recess_m=0.09),
                         dict(name='P_door', role='door', faces=310, reveal_recess_m=0.09),
                         dict(name='long_wall/panel', role='panel', disp_p5_p95_mm=11.0),
                         dict(name='frame', role='member', family='timber', silhouette_rms_mm=3.5, subsurf_level=1, has_displace=True)],
                sun=dict(direction=_sun(22.0), intensity=0.70), hero_normal=[0.0, 1.0, 0.0],
                world_strength=0.09, exposure=-0.9, denoise=dict(input_passes=True, spp=128))


# ---------------------------------------------------------------- image fixtures (display luma 0..1)
def _blur(img, sigma):
    """separable Gaussian blur with reflected edges (np.convolve 'same' zero-pads: a .70 mean would gain dark edge bands)"""
    x = np.arange(-int(4 * sigma), int(4 * sigma) + 1)
    k = np.exp(-x ** 2 / (2 * sigma ** 2))
    k /= k.sum()
    a = np.pad(img, len(k) // 2, mode='reflect')
    a = np.apply_along_axis(lambda r: np.convolve(r, k, mode='valid'), 0, a)
    return np.apply_along_axis(lambda r: np.convolve(r, k, mode='valid'), 1, a)


def _noise(rng, shape, sigma, std, mean=0.70):
    n = _blur(rng.standard_normal(shape), sigma) if sigma > 0 else rng.standard_normal(shape)
    return mean + (n - n.mean()) / n.std() * std


def good_patch(rng):
    """a bare lit patch at the reference pitch: 9 mm grit (sigma 1.6 px) over a broad modulation (sigma 4 px), std ~.066"""
    return _noise(rng, (115, 140), 1.6, 0.060) + _noise(rng, (115, 140), 4.0, 0.025) - 0.70


def weak_patch(rng):
    """a smooth patch: std .024"""
    return _noise(rng, (115, 140), 6.0, 0.024)


def streak_roi(rng, periodic):
    """120 rows under a dripping edge, 1000 px along. periodic=False: nucleated drips with exponential decay (the fix);
    True: a detail-1 curtain (period 30 px) inside a flat band that ends at row 40"""
    H, W = 120, 1000
    dy = np.arange(H)[:, None]
    if periodic:
        img = 0.5 + 0.12 * np.sin(2 * np.pi * np.arange(W)[None, :] / 30.0)
        img = img * np.where(np.arange(H) < 40, 1.0, 0.35)[:, None]
    else:
        cols = rng.random(W) < 0.30
        prof = np.where(cols, rng.exponential(0.4, W), 0.0)
        prof = np.convolve(prof, np.array([0.25, 0.5, 0.25]), mode='same')
        Lpx = np.where(cols, rng.uniform(24.0, 154.0, W), 60.0)[None, :]
        img = 0.6 - 0.35 * prof[None, :] * np.exp(-dy / Lpx)
    return img + rng.standard_normal((H, W)) * 0.01


def close_view(rng, washed):
    """the 960x540 close view's display luma: a lit coat with deep shadows (good) or a washed ambient flood with a clip (bad)"""
    if washed:
        a = np.concatenate([rng.normal(0.46, 0.06, 300_000), rng.normal(0.65, 0.08, 600_000)])
        a = np.clip(a, 0, 1.0)
        a[:400] = 1.0
    else:
        a = np.concatenate([rng.normal(0.08, 0.03, 300_000), rng.normal(0.50, 0.10, 600_000), rng.normal(0.84, 0.03, 100_000)])
        a = np.clip(a, 0, 0.995)
    rng.shuffle(a)
    return np.resize(a, 960 * 540).reshape(540, 960)


REF = dict(width_m=3.5, pixels=960)          # the reference pitch: 3.6 mm/px


# ================================================================================ claim gates
def test_G_BUMP_SLOPE_fails_a_melted_wax_lip_and_passes_a_cliff():
    bad = prove_fail('G_BUMP_SLOPE', sg.bump_slope(weak_daub()))
    assert bad[0]['code'] == 'LIP_TOO_SOFT' and 20.0 < bad[0]['value'] < 35.0 and bad[0]['bar'] == sg.SPALL_LIP_MIN_DEG
    assert 6.0 < bad[0]['evidence']['lip_mm'] < 8.0                 # 3.5 mm over a 7 mm lip: soft .05 x size .28 / 2.0
    rows = all_ok('G_BUMP_SLOPE', sg.bump_slope(good_daub()))
    deep = {r['item']: r for r in rows if r['code'] == 'OK'}
    assert deep['L3 daub core deep losses at the base']['value'] > 60.0     # 10 mm over 2.8 mm
    # the rule in its own units: the inverse gives the soft that keeps a lip at the bar (10 mm at .28 m -> soft .085; .02 is 74 deg)
    assert abs(sg.soft_for_lip(10.0, 0.28) - 0.0851) < 0.001
    assert abs(sg.soft_for_lip(3.5, 0.28) - 0.0298) < 0.001


def test_G_ALBEDO_SANITY_fails_a_black_void_and_a_blinding_white():
    black = surface_claim()
    black['layers'][2]['color'] = [C('#000000'), C('#100c08')]
    white = surface_claim()
    white['layers'][0]['color'] = [C('#ffffff'), C('#f4efe4')]
    b = prove_fail('G_ALBEDO_SANITY', sg.albedo_sanity(black))
    assert b[0]['code'] == 'ALBEDO_BLACK' and b[0]['value'] == 0.0 and b[0]['bar'] == sg.ALBEDO_Y_MIN
    w = prove_fail('G_ALBEDO_SANITY', sg.albedo_sanity(white))
    assert w[0]['code'] == 'ALBEDO_WHITE' and w[0]['value'] == 1.0 and w[0]['bar'] == sg.ALBEDO_Y_MAX
    all_ok('G_ALBEDO_SANITY', sg.albedo_sanity(good_daub()))
    metal = surface_claim()
    metal['layers'][2].update(metal=C(1.0), color=[C('#ffffff'), C('#f0e0c0')])    # a metal's colour is reflectance: not judged
    all_ok('G_ALBEDO_SANITY', sg.albedo_sanity(metal))


def test_G_LIME_LUMA_fails_a_darkened_limewash_and_passes_slaked_lime():
    bad = prove_fail('G_LIME_LUMA', sg.lime_luma(weak_daub()))
    assert bad[0]['code'] == 'LIME_DARK' and 0.25 < bad[0]['value'] < 0.32      # x0.84 crush: linear Y 0.29
    ok = all_ok('G_LIME_LUMA', sg.lime_luma(good_daub()))
    assert 0.42 < ok[0]['value'] < 0.56
    bright = good_daub()
    bright['layers'][0]['color'] = [C('#e8e2d4'), C('#f4efe4')]
    assert prove_fail('G_LIME_LUMA', sg.lime_luma(bright))[0]['code'] == 'LIME_BRIGHT'


def test_G_ALBEDO_CONTRAST_fails_a_one_band_palette():
    flat = good_daub()
    for l in flat['layers']:
        l['color'] = [C('#9a9284'), C('#b5ad9e')]
    bad = prove_fail('G_ALBEDO_CONTRAST', sg.albedo_contrast(flat))
    assert bad[0]['code'] == 'FLAT_CONTRAST' and bad[0]['value'] < 2.0
    assert all_ok('G_ALBEDO_CONTRAST', sg.albedo_contrast(good_daub()))[0]['value'] > 20.0   # the reference reads 22:1


def test_G_ROUGH_SPREAD_fails_fondant_roughness_and_passes_a_wide_spread():
    bad = prove_fail('G_ROUGH_SPREAD', sg.roughness_spread(weak_daub()))
    assert bad[0]['code'] == 'ROUGHNESS_NARROW' and abs(bad[0]['value'] - 0.14) < 0.01        # .78...92
    assert all_ok('G_ROUGH_SPREAD', sg.roughness_spread(good_daub()))[0]['value'] >= sg.FAMILIES['lime']['rough_spread']
    clamp = good_daub()
    clamp['layers'][2]['rvar'] = C(0.40)
    assert prove_fail('G_ROUGH_SPREAD', sg.roughness_spread(clamp))[0]['code'] == 'ROUGH_OUT_OF_RANGE'


def test_G_SHEEN_COAT_fails_plastic_mineral_and_a_damp_layer_without_a_wet_film():
    bad = prove_fail('G_SHEEN_COAT', sg.sheen_coat(weak_daub()))
    assert codes(bad) == {'NO_SHEEN', 'DAMP_WITHOUT_COAT'}
    all_ok('G_SHEEN_COAT', sg.sheen_coat(good_daub()))
    glaze = good_daub()
    glaze['layers'][6]['rough'] = C(0.90)
    assert prove_fail('G_SHEEN_COAT', sg.sheen_coat(glaze))[0]['code'] == 'DAMP_NOT_GLAZED'


def test_G_DETAIL_PERSISTENCE_fails_low_detail_the_default_persistence_and_curtains():
    bad = prove_fail('G_DETAIL_PERSISTENCE', sg.detail_persistence(weak_daub()))
    assert codes(bad) == {'DETAIL_TOO_LOW', 'PERSISTENCE_LOW', 'PERIODIC_CURTAINS'}
    all_ok('G_DETAIL_PERSISTENCE', sg.detail_persistence(good_daub()))        # the 0.025 m sticks at detail 1 are not curtains


def test_G_DETAIL_PERSISTENCE_stops_the_base_bar_at_the_pixel_nyquist():
    """29 Dec: a 25 cm wash-patch base (4/m) carries octave 5 (128/m) but not octave 6 (256/m > 137/m):
    detail 5 passes with bar 5, detail 4 fails with bar 5; a coarse 1 m base keeps the family bar 6."""
    fine = good_daub()
    fine['layers'][0]['field']['size'] = C(0.25)
    fine['layers'][0]['field']['detail'] = C(5)
    rows = sg.detail_persistence(fine)
    assert not [r for r in rows if r['code'] == 'DETAIL_TOO_LOW'], sg.fmt(rows[0])
    assert rows[0]['code'] == 'OK' and rows[0]['evidence'].get('nyquist_bar') == 5 and 'alias' in rows[0]['why']
    fine['layers'][0]['field']['detail'] = C(4)
    bad = prove_fail('G_DETAIL_PERSISTENCE', sg.detail_persistence(fine))
    assert bad[0]['code'] == 'DETAIL_TOO_LOW' and bad[0]['bar'] == 5
    coarse = good_daub()
    coarse['layers'][0]['field']['size'] = C(1.0)
    coarse['layers'][0]['field']['detail'] = C(5)
    bad = prove_fail('G_DETAIL_PERSISTENCE', sg.detail_persistence(coarse))
    assert bad[0]['code'] == 'DETAIL_TOO_LOW' and bad[0]['bar'] == 6 and 'alias' not in bad[0]['why']


def test_G_STONE_MASONRY_accepts_a_blocks_layer_as_the_per_block_value():
    """29 Dec: kind 'blocks' is a pattern layer (no joint check) and IS the per-block value: a face with no
    rvar and no claim vary still passes NO_BLOCK_VARIATION when a blocks layer carries the spread."""
    c = good_stone()
    c['layers'].insert(1, L('blocks: per-block value', ('#7a7466', '#b3ab94'),
                            dict(kind='blocks', size=C(0.20), detail=C(2), stretch=[C(1), C(1), C(1)]),
                            0.78, 0.15, 4.0, 0.004))
    rows = sg.stone_masonry(c)
    all_ok('G_STONE_MASONRY', rows)
    assert any(r['code'] == 'OK' and r['evidence'].get('kind') == 'blocks' for r in rows)
    bare = good_stone()
    bare['layers'][0]['rvar'] = C(0.0); bare['vary'] = C(0.0)
    assert 'NO_BLOCK_VARIATION' in codes(sg.stone_masonry(bare))         # without it the face is still refused
    bare['layers'].insert(1, L('blocks: per-block value', ('#7a7466', '#b3ab94'),
                               dict(kind='blocks', size=C(0.20), detail=C(2), stretch=[C(1), C(1), C(1)]),
                               0.78, 0.15, 4.0, 0.004))
    assert 'NO_BLOCK_VARIATION' not in codes(sg.stone_masonry(bare))


def test_a_rubble_joint_lattice_is_judged_as_masonry_not_as_a_crack():
    """29 Dec: a cracks field 12 mm wide on a masonry face with a blocks layer at the same pitch is the mortar lattice:
    G_CRACKS_SHAPE and G_BUMP_SLOPE leave it to G_STONE_MASONRY; on a daub wall the same width is still a wrong crack."""
    c = good_stone()
    c['layers'].insert(1, L('blocks: per-stone value', ('#7a7466', '#b3ab94'),
                            dict(kind='blocks', size=C(0.22), detail=C(2), stretch=[C(1), C(1), C(1)]),
                            0.78, 0.15, 4.0, 0.004))
    c['layers'][2]['field'] = dict(kind='cracks', size=C(0.22), width=C(0.012), detail=C(2), stretch=[C(1), C(1), C(1)])
    c['layers'][2]['soft'] = C(0.08)
    all_ok('G_CRACKS_SHAPE', sg.cracks_shape(c))
    all_ok('G_STONE_MASONRY', sg.stone_masonry(c))
    assert 'LIP_TOO_SOFT' not in codes(sg.bump_slope(c))                    # a tooled joint edge is not a fracture cliff
    daub = good_daub()
    daub['layers'][5]['field']['width'] = C(0.012)
    assert 'CRACK_TOO_WIDE' in codes(sg.cracks_shape(daub))                  # 12 mm on a daub wall: not a joint lattice


def test_G_CRACKS_SHAPE_fails_a_chicken_wire_net():
    net = good_daub()
    l6 = net['layers'][5]
    l6.update(coverage=C(0.9), bias=C(0.0))
    net['warp'] = C(0.0)
    l6['field']['width'] = C(0.02)
    bad = prove_fail('G_CRACKS_SHAPE', sg.cracks_shape(net))
    assert codes(bad) == {'CRACK_NET', 'CRACKS_UNWARPED', 'CRACK_TOO_WIDE'}
    all_ok('G_CRACKS_SHAPE', sg.cracks_shape(good_daub()))


def test_G_STONE_MASONRY_fails_perlin_camouflage_and_passes_coursed_rubble():
    bad = prove_fail('G_STONE_MASONRY', sg.stone_masonry(weak_stone()))
    assert codes(bad) == {'NO_MORTAR_JOINTS', 'NO_BLOCK_VARIATION', 'FACE_CAMO'}
    all_ok('G_STONE_MASONRY', sg.stone_masonry(good_stone()))
    assert all_ok('G_STONE_MASONRY', sg.stone_masonry(good_daub()))[0]['code'] == 'NOT_APPLICABLE'
    proud = good_stone()
    proud['layers'][1]['relief'] = C(-2.0)
    assert prove_fail('G_STONE_MASONRY', sg.stone_masonry(proud))[0]['code'] == 'MORTAR_NOT_RECESSED'


def test_G_CAUSALITY_FRAME_fails_world_z_bands():
    bad = prove_fail('G_CAUSALITY_FRAME', sg.causality_frame(weak_daub()))
    assert bad[0]['code'] == 'WORLD_Z_BAND' and bad[0]['value'] == 4          # L3 L4 L6 on 'low', L7 placed on z
    assert len(bad[0]['evidence']['world_cause']) == 3
    all_ok('G_CAUSALITY_FRAME', sg.causality_frame(good_daub()))


def test_G_CAUSE_REACH_fails_a_band_that_never_lands_on_the_elevated_part():
    bad = prove_fail('G_CAUSE_REACH', sg.cause_reach(weak_daub(), stilted_scene()))
    assert codes(bad) == {'CAUSE_BLIND'} and len(bad) == 3      # the 1.40..2.30 bands miss a part at 2.40..4.70
    assert bad[0]['value'] == 0.0
    all_ok('G_CAUSE_REACH', sg.cause_reach(good_daub(), stilted_scene()))
    # without a scene the gate says so instead of passing silently
    row = sg.cause_reach(good_daub())[0]
    assert row['ok'] and row['code'] == 'NO_SCENE'


# ================================================================================ the family is data: declared, inferred, else generic
def test_the_family_is_declared_then_inferred_from_names_else_generic():
    dark = good_daub()
    dark['name'] = 'stucco_b'
    dark['family'] = 'lime'
    dark['layers'][0]['color'] = [C('#8b8478'), C('#a59d8d')]
    assert sg.family(dark) == 'lime' and prove_fail('G_LIME_LUMA', sg.lime_luma(dark))[0]['code'] == 'LIME_DARK'
    neutral = surface_claim()
    assert sg.family(neutral) == 'generic'
    row = sg.lime_luma(neutral)[0]
    assert row['ok'] and row['code'] == 'NOT_APPLICABLE'                       # never lime's brightness band
    assert sg.roughness_spread(neutral)[0]['bar'] == sg.FAMILIES['generic']['rough_spread']   # generic's bar, not lime's
    assert sg.albedo_contrast(neutral)[0]['bar'] == sg.FAMILIES['generic']['contrast_min']
    assert sg.sheen_coat(neutral)[0]['code'] == 'NOT_APPLICABLE'              # not porous: no sheen rule
    assert sg.detail_persistence(neutral)[0]['code'] == 'NOT_APPLICABLE'      # no base-coat band recorded for generic
    inferred = surface_claim(name='oak_beam_3')
    assert sg.family(inferred) == 'timber' and sg.roughness_spread(inferred)[0]['bar'] == sg.FAMILIES['timber']['rough_spread']
    unknown = surface_claim(family='tile_x')                                   # declared but not recorded: generic's bands, said so
    bands, known = sg.fam(unknown)
    assert not known and bands is sg.FAMILIES['generic']


def test_a_new_family_is_a_dict_entry_and_gets_gated_without_a_code_change():
    try:
        sg.add_family('tile_x', rough_spread=0.90, contrast_min=5.0, masonry=True)
        c = surface_claim(family='tile_x', spread=(0.50, 0.90))              # spread .40: fine for generic, narrow for tile_x
        row = prove_fail('G_ROUGH_SPREAD', sg.roughness_spread(c))[0]
        assert row['code'] == 'ROUGHNESS_NARROW' and row['bar'] == 0.90
        assert all_ok('G_ROUGH_SPREAD', sg.roughness_spread(surface_claim(spread=(0.50, 0.90))))[0]['bar'] == 0.25
        assert prove_fail('G_STONE_MASONRY', sg.stone_masonry(c))[0]['code'] == 'NO_MORTAR_JOINTS'   # masonry=True by data
        assert sg.FAMILIES['tile_x']['note'].startswith('tile_x')
    finally:
        sg.FAMILIES.pop('tile_x', None)
    assert 'tile_x' not in sg.FAMILIES and sg.FAMILIES['generic']['rough_spread'] == 0.25


def test_a_generic_family_skips_the_family_rules_and_gets_the_generic_set():
    rows = sg.run_claim(surface_claim(), dict(walls=[dict(name='part', base_z=0.0, height=2.3, attrs=['wall_z', 'wall_h'])]))
    by = {r['gate']: r for r in rows}
    assert not sg.failed(rows)
    for g in ('G_LIME_LUMA', 'G_SHEEN_COAT', 'G_STONE_MASONRY'):
        assert by[g]['code'] == 'NOT_APPLICABLE', g
    for g in ('G_ALBEDO_SANITY', 'G_ALBEDO_CONTRAST', 'G_ROUGH_SPREAD', 'G_BUMP_SLOPE', 'G_CRACKS_SHAPE', 'G_CAUSALITY_FRAME', 'G_CAUSE_REACH'):
        assert g in by and by[g]['ok'], g
    assert by['G_ROUGH_SPREAD']['bar'] == sg.FAMILIES['generic']['rough_spread']
    assert by['G_ALBEDO_CONTRAST']['bar'] == sg.FAMILIES['generic']['contrast_min']


# ================================================================================ shader gates
def test_G_NORMAL_CHAIN_fails_one_summed_bump_and_passes_meso_micro_into_one_bsdf():
    bad = prove_fail('G_NORMAL_CHAIN', sg.normal_chain(weak_shader()))
    assert codes(bad) == {'SINGLE_BUMP', 'NO_MICRO_BUMP'}
    all_ok('G_NORMAL_CHAIN', sg.normal_chain(good_shader()))
    broken = good_shader()
    broken['bumps'][1]['normal_from'] = None
    assert codes(prove_fail('G_NORMAL_CHAIN', sg.normal_chain(broken))) == {'CHAIN_BROKEN'}
    unchained = dict(good_shader(), bsdf_normal_from=0)
    assert codes(prove_fail('G_NORMAL_CHAIN', sg.normal_chain(unchained))) == {'BSDF_NOT_CHAINED'}
    units = good_shader()
    units['bumps'][0]['distance_m'] = 0.001 * 0.001
    assert prove_fail('G_NORMAL_CHAIN', sg.normal_chain(units))[0]['code'] == 'MESO_UNITS'
    two = dict(good_shader(), principled_count=2)
    assert prove_fail('G_NORMAL_CHAIN', sg.normal_chain(two))[0]['code'] == 'TWO_BSDF'


def test_G_MICRO_BAND_fails_a_260_per_m_octave_against_the_pixel_nyquist():
    assert abs(sg.nyquist_per_m(3.5 / 960) - 137.14) < 0.05                   # the consult's 138/m
    aliased = good_shader()
    aliased['bumps'][1].update(frequencies_per_m=[260.0], detail=[2], persistence=[0.5])
    bad = prove_fail('G_MICRO_BAND', sg.micro_band(aliased))
    assert codes(bad) == {'ABOVE_NYQUIST', 'MICRO_TOO_FEW', 'MICRO_DETAIL', 'MICRO_PERSISTENCE_LOW'}
    assert bad[0]['value'] == 260.0 and 110.0 < bad[0]['bar'] < 120.0
    all_ok('G_MICRO_BAND', sg.micro_band(good_shader()))
    coarse = good_shader()
    coarse['bumps'][1]['frequencies_per_m'] = [45.0, 110.0, 1.3]
    assert prove_fail('G_MICRO_BAND', sg.micro_band(coarse))[0]['code'] == 'MICRO_TOO_COARSE'
    # a 4K view carries 260/m: the band follows the view's pixel
    wide = dict(aliased, view=dict(width_m=3.5, pixels=3840))
    assert all(r['code'] != 'ABOVE_NYQUIST' for r in sg.micro_band(wide))


# ================================================================================ scene gates
def test_G_FACE_BUDGET_is_per_square_metre():
    big = weak_scene()
    bad = prove_fail('G_FACE_BUDGET', sg.face_budget(big))
    assert bad[0]['code'] == 'FACES_OVER_BUDGET' and 390_000 < bad[0]['value'] < 405_000 and bad[0]['unit'] == 'faces/m²'
    # another house: a 2.0 x 2.5 m wall (5 m²) at 60k faces reads 12k faces/m² and passes by the same law
    small = dict(objects=[dict(name='room_wall', role='wall', faces=60_000, area_m2=5.0)])
    rows = all_ok('G_FACE_BUDGET', sg.face_budget(small))
    assert rows[0]['value'] == 12_000.0 and rows[0]['unit'] == 'faces/m²'
    all_ok('G_FACE_BUDGET', sg.face_budget(good_scene()))                      # 450k over 18.4 m² = 24k/m²
    no_area = prove_fail('G_FACE_BUDGET', sg.face_budget(dict(objects=[dict(name='w', role='wall', faces=60_000)])))
    assert no_area[0]['code'] == 'NO_AREA' and 'area_m2' in no_area[0]['why']
    skip = all_ok('G_FACE_BUDGET', sg.face_budget(dict(objects=[dict(name='d', role='door', faces=300)])))
    assert skip[0]['code'] == 'NOT_APPLICABLE'


def test_G_WINDOW_DETAIL_fails_sixteen_flush_cubes():
    bad = prove_fail('G_WINDOW_DETAIL', sg.window_detail(weak_scene()))
    assert codes(bad) == {'OPENING_TOO_SIMPLE', 'FLUSH_OPENING'} and len(bad) == 4
    all_ok('G_WINDOW_DETAIL', sg.window_detail(good_scene()))


def test_G_PANEL_DISPLACEMENT_fails_a_flat_panel():
    bad = prove_fail('G_PANEL_DISPLACEMENT', sg.panel_displacement(weak_scene()))
    assert bad[0]['code'] == 'NO_DISPLACEMENT' and bad[0]['value'] == 0.0 and bad[0]['bar'] == sg.PANEL_DISPLACEMENT_MIN_MM
    all_ok('G_PANEL_DISPLACEMENT', sg.panel_displacement(good_scene()))


def test_G_MEMBER_SILHOUETTE_fails_a_razor_edge_and_a_wobbly_member_and_measures_a_metal_one():
    bad = prove_fail('G_MEMBER_SILHOUETTE', sg.member_silhouette(weak_scene()))
    assert bad[0]['code'] == 'MEMBER_RAZOR' and bad[0]['value'] == 0.0
    all_ok('G_MEMBER_SILHOUETTE', sg.member_silhouette(good_scene()))
    wob = good_scene()
    wob['objects'][4]['silhouette_rms_mm'] = 9.0
    assert prove_fail('G_MEMBER_SILHOUETTE', sg.member_silhouette(wob))[0]['code'] == 'MEMBER_WOBBLY'
    steel = all_ok('G_MEMBER_SILHOUETTE', sg.member_silhouette(dict(objects=[dict(name='rail', role='member', family='metal', silhouette_rms_mm=0.0)])))
    assert steel[0]['code'] == 'NO_BAND' and steel[0]['value'] == 0.0       # a straight metal member is straight: measured, never failed


def test_G_SUBSURF_fails_level_three_on_a_flat_member():
    bad = prove_fail('G_SUBSURF', sg.subsurf(weak_scene()))
    assert bad[0]['code'] == 'COPLANAR_SUBSURF' and bad[0]['value'] == sg.SUBSURF_MAX_COPLANAR + 2
    all_ok('G_SUBSURF', sg.subsurf(good_scene()))                             # level 1, and level 3 with a displacement is fine
    disp = good_scene()
    disp['objects'][4]['subsurf_level'] = 3
    all_ok('G_SUBSURF', sg.subsurf(disp))


def test_G_WALL_FRAME_fails_a_part_without_its_own_frame():
    bad = prove_fail('G_WALL_FRAME', sg.wall_frame(weak_scene()))
    assert codes(bad) == {'NO_WALL_FRAME'} and len(bad) == 2
    assert bad[0]['evidence']['attrs'] == []
    all_ok('G_WALL_FRAME', sg.wall_frame(good_scene()))


def test_G_LIGHT_RIG_fails_a_face_on_weak_sun_under_a_flooded_world():
    bad = prove_fail('G_LIGHT_RIG', sg.lighting(weak_scene()))
    assert codes(bad) == {'FACE_ON_SUN', 'SUN_WEAK', 'AMBIENT_FLOOD', 'EXPOSURE_HIGH', 'QA_SAMPLING'}
    assert bad[0]['value'] < 18.0 and bad[0]['unit'] == 'deg'
    all_ok('G_LIGHT_RIG', sg.lighting(good_scene()))
    assert abs(sg.sun_grazing_deg([0, 1, 0], [0, 1, 0]) - 90.0) < 1e-6 and abs(sg.sun_grazing_deg([0, 1, 0], [1, 0, 0])) < 1e-6
    rake = good_scene()
    rake['sun']['direction'] = _sun(40.0)
    assert prove_fail('G_LIGHT_RIG', sg.lighting(rake))[0]['code'] == 'TOO_GRAZING'


def test_a_scene_without_a_role_skips_its_gates():
    """a room with walls and nothing else: the opening, panel, member and subsurf gates are not applicable, never findings"""
    room = dict(walls=[dict(name='north', base_z=0.0, height=2.5, attrs=['wall_z', 'wall_h'])],
                objects=[dict(name='north', role='wall', faces=60_000, area_m2=5.0)])
    rows = sg.run_scene(room, claim=surface_claim())
    assert not sg.failed(rows)
    skipped = {r['gate'] for r in rows if r['code'] == 'NOT_APPLICABLE'}
    assert skipped >= {'G_WINDOW_DETAIL', 'G_PANEL_DISPLACEMENT', 'G_MEMBER_SILHOUETTE', 'G_SUBSURF', 'G_LIGHT_RIG'}   # no rig given either


# ================================================================================ image gates
def test_G_PATCH_TEXTURE_refuses_a_crop_at_the_wrong_pitch_and_passes_the_reference_pitch():
    rng = np.random.default_rng(3)
    good = good_patch(rng)
    rows = all_ok('G_PATCH_TEXTURE', sg.patch_texture(good, family='lime', **REF))
    assert {r['code'] for r in rows} == {'OK'} and abs(rows[0]['value'] - 3.6) < 0.1
    all_ok('G_PATCH_TEXTURE', sg.patch_texture(good, family='lime', pixel_pitch_m=3.5 / 960 * 1.05))   # within 10 percent
    wrong = prove_fail('G_PATCH_TEXTURE', sg.patch_texture(good, family='lime', pixel_pitch_m=0.006))
    assert len(wrong) == 1 and wrong[0]['code'] == 'WRONG_PITCH' and '6.0 mm/px' in wrong[0]['why'] and '3.6 mm/px' in wrong[0]['why']
    unknown = prove_fail('G_PATCH_TEXTURE', sg.patch_texture(good, family='lime'))
    assert unknown[0]['code'] == 'PITCH_UNKNOWN' and 'pixel_pitch_m' in unknown[0]['why']
    # the bands themselves, at the reference pitch
    weak = weak_patch(rng)
    bad = prove_fail('G_PATCH_TEXTURE', sg.patch_texture(weak, family='lime', **REF))
    assert codes(bad) >= {'PATCH_FLAT', 'GRADIENT_FLAT', 'HP_WIPED'} and abs(bad[0]['value'] - 0.024) < 0.002
    all_ok('G_PATCH_TEXTURE', sg.patch_texture(_blur(good, 0.5), family='lime', hp_denoised=_blur(good, 0.5), hp_undenoised=good, **REF))
    wiped = prove_fail('G_PATCH_TEXTURE', sg.patch_texture(_blur(good, 2.5), family='lime', hp_denoised=_blur(good, 2.5), hp_undenoised=good, **REF))
    assert codes(wiped) >= {'HP_WIPED', 'DENOISER_WIPE'}
    assert next(r for r in wiped if r['code'] == 'DENOISER_WIPE')['value'] < sg.HP_RETENTION_MIN
    # a family without a recorded patch band: the measurement, no finding; the retention rule still applies
    generic = all_ok('G_PATCH_TEXTURE', sg.patch_texture(good, family='generic', **REF))
    assert {r['code'] for r in generic} == {'OK', 'NO_BAND'} and any(r['value'] > 0.05 for r in generic if r['code'] == 'NO_BAND')


def test_G_STREAK_PERIODICITY_fails_periodic_curtains_and_a_step_band():
    rng = np.random.default_rng(5)
    bad = prove_fail('G_STREAK_PERIODICITY', sg.streak_periodicity(streak_roi(rng, True), **REF))
    assert codes(bad) == {'PERIODIC_COMB', 'STEP_BAND'} and bad[0]['value'] > 0.8 and bad[1]['value'] < sg.STREAK_EXP_R2_MIN
    all_ok('G_STREAK_PERIODICITY', sg.streak_periodicity(streak_roi(rng, False), **REF))
    tiny = prove_fail('G_STREAK_PERIODICITY', sg.streak_periodicity(rng.standard_normal((5, 20)), **REF))
    assert tiny[0]['code'] == 'ROI_TOO_SMALL'
    wrong = prove_fail('G_STREAK_PERIODICITY', sg.streak_periodicity(streak_roi(rng, False), width_m=7.0, pixels=960))
    assert wrong[0]['code'] == 'WRONG_PITCH'


def test_G_SHADOW_RATIO_fails_washed_out_shadows():
    bad = prove_fail('G_SHADOW_RATIO', sg.shadow_ratio(dict(lit_median=0.709, shadow_median=0.460)))
    assert bad[0]['code'] == 'WASHED_SHADOWS' and abs(bad[0]['value'] - 1.54) < 0.01
    all_ok('G_SHADOW_RATIO', sg.shadow_ratio(dict(lit_median=0.62, shadow_median=0.12)))
    all_ok('G_SHADOW_RATIO', sg.shadow_ratio(lit=np.full((10, 10), 0.62), shadow=np.full((10, 10), 0.12)))   # no pitch asked


def test_G_GLOBAL_RANGE_fails_a_washed_close_view_and_clipping():
    rng = np.random.default_rng(11)
    bad = prove_fail('G_GLOBAL_RANGE', sg.global_range(close_view(rng, True)))
    assert codes(bad) == {'P5_HIGH', 'P50_HIGH', 'P95_LOW', 'CLIPPED'}
    all_ok('G_GLOBAL_RANGE', sg.global_range(close_view(rng, False)))          # no pitch asked


def test_G_ROUGH_AOV_fails_a_narrow_roughness_per_family_and_a_flat_member():
    bad = prove_fail('G_ROUGH_AOV', sg.rough_aov(dict(coat=dict(family='lime', p5=0.78, p95=0.92),
                                                    frame=dict(family='timber', p5=0.58, p95=0.72, lum_std=0.022))))
    assert codes(bad) == {'ROUGHNESS_NARROW', 'LOW_LUMA_STD'} and {r['item'] for r in bad} == {'coat', 'frame'}
    assert {r['bar'] for r in bad if r['unit'] == 'rough'} == {0.30, 0.28}
    rng = np.random.default_rng(2)
    all_ok('G_ROUGH_AOV', sg.rough_aov(dict(coat=dict(family='lime', p5=0.4, p95=0.95),
                                           frame=dict(family='timber', p5=0.38, p95=0.85, lum_std=0.07),
                                           rail=dict(family='metal', p5=0.2, p95=0.7, lum_std=0.03))))   # metal: no luma floor, NO_BAND
    missing = prove_fail('G_ROUGH_AOV', sg.rough_aov(dict(frame=None)))
    assert missing[0]['code'] == 'NOT_MEASURED'


def test_G_NORMAL_AOV_fails_normals_that_never_moved():
    bad = prove_fail('G_NORMAL_AOV', sg.normal_aov(dict(frac=0.004), surface='plate'))
    assert bad[0]['code'] == 'NORMALS_FLAT' and bad[0]['value'] == 0.004 and bad[0]['item'] == 'plate'
    rng = np.random.default_rng(4)
    dots = np.where(rng.random(5000) < 0.12, np.cos(np.radians(rng.uniform(20, 60, 5000))), 1.0)
    rows = all_ok('G_NORMAL_AOV', sg.normal_aov(dict(dot=dots)))
    assert 0.06 < rows[0]['value'] < 0.18
    chaos = prove_fail('G_NORMAL_AOV', sg.normal_aov(dict(frac=0.4)))
    assert chaos[0]['code'] == 'NORMALS_CHAOS'


def test_G_UPPER_STOREY_fails_a_blind_elevated_part():
    bad = prove_fail('G_UPPER_STOREY', sg.upper_storey(dict(part='tower_upper', min_h_above_sill_m=0.95, weathered_fraction=0.0)))
    assert codes(bad) == {'NO_SILL_FRAME', 'UPPER_STOREY_BLIND'} and bad[0]['item'] == 'tower_upper'
    all_ok('G_UPPER_STOREY', sg.upper_storey(dict(part='tower_upper', min_h_above_sill_m=0.0, weathered_fraction=0.14)))


# ================================================================================ runners and the owner's real claims
def test_run_claim_separates_the_weak_config_from_the_fix():
    weak_rows = sg.run_claim(weak_daub(), stilted_scene())
    good_rows = sg.run_claim(good_daub(), stilted_scene())
    weak, good = sg.failed(weak_rows), sg.failed(good_rows)
    assert len({r['gate'] for r in weak}) >= 7 and not good
    assert sg.line(weak_rows).startswith('12 gate findings: G_BUMP_SLOPE 1,') and sg.line(weak_rows).endswith('(21 checks)')
    assert {r['gate'] for r in weak} == {'G_BUMP_SLOPE', 'G_ROUGH_SPREAD', 'G_DETAIL_PERSISTENCE', 'G_CAUSALITY_FRAME', 'G_CAUSE_REACH',
                                        'G_LIME_LUMA', 'G_SHEEN_COAT'}
    assert sg.line(good_rows) == f'0 gate findings: none ({len(good_rows)} checks)' and len(good_rows) == 24
    assert set(sg.CLAIM_GATES) == {g for g, m in sg.GATES.items() if m['reads'] in ('claim', 'claim+scene')}


def test_run_shader_and_run_scene_cover_their_gates():
    assert {r['gate'] for r in sg.run_shader(weak_shader())} == {'G_NORMAL_CHAIN', 'G_MICRO_BAND'}
    assert not sg.failed(sg.run_shader(good_shader()))
    weak = sg.run_scene(weak_scene(), claim=weak_daub())
    assert {r['gate'] for r in sg.failed(weak)} == {'G_FACE_BUDGET', 'G_WINDOW_DETAIL', 'G_PANEL_DISPLACEMENT', 'G_MEMBER_SILHOUETTE',
                                                   'G_SUBSURF', 'G_WALL_FRAME', 'G_LIGHT_RIG', 'G_CAUSE_REACH'}
    assert not sg.failed(sg.run_scene(good_scene(), claim=good_daub()))


def test_run_image_reads_what_it_is_given():
    rng = np.random.default_rng(3)
    rows = sg.failed(sg.run_image(patch=weak_patch(rng), **REF, streak_roi=streak_roi(rng, True), close_view=close_view(rng, True),
                                   shadow=dict(lit_median=0.709, shadow_median=0.46),
                                   aov=dict(rough=dict(coat=dict(family='lime', p5=0.78, p95=0.92),
                                                       frame=dict(family='timber', p5=0.58, p95=0.72, lum_std=0.022)),
                                            normal=dict(frac=0.004)),
                                   upper=dict(part='upper', min_h_above_sill_m=0.95, weathered_fraction=0.0)))
    assert {r['gate'] for r in rows} == {'G_PATCH_TEXTURE', 'G_STREAK_PERIODICITY', 'G_GLOBAL_RANGE', 'G_SHADOW_RATIO', 'G_ROUGH_AOV',
                                         'G_NORMAL_AOV', 'G_UPPER_STOREY'}
    assert sg.run_image() == []


def _main_claim(name):
    p = CLAIMS / f'{name}.json'
    if not p.exists():
        pytest.skip(f'{p} is not on this machine (the owner\'s tree is read only; the fixture copy stands in)')
    return json.loads(p.read_text())


def test_the_compiled_daub_wall_v27_of_the_main_tree_passes_every_claim_gate():
    rows = sg.run_claim(_main_claim('daub_wall_v27'), stilted_scene())
    assert not sg.failed(rows), '\n'.join(sg.fmt(r) for r in sg.failed(rows))
    assert len(rows) >= 20


def test_the_old_daub_wall_v26_of_the_main_tree_fails_with_the_consults_numbers():
    rows = sg.run_claim(_main_claim('daub_wall_v26'), stilted_scene())
    bad = sg.failed(rows)
    assert {r['gate'] for r in bad} >= {'G_BUMP_SLOPE', 'G_LIME_LUMA', 'G_ROUGH_SPREAD', 'G_SHEEN_COAT', 'G_DETAIL_PERSISTENCE',
                                        'G_CAUSALITY_FRAME', 'G_CAUSE_REACH'}
    lip = next(r for r in bad if r['code'] == 'LIP_TOO_SOFT')
    assert 20.0 < lip['value'] < 35.0 and 6.0 < lip['evidence']['lip_mm'] < 8.0          # 3.5 mm over 7 mm: 27 deg (measured 24)
    lime = next(r for r in bad if r['code'] == 'LIME_DARK')
    assert 0.25 < lime['value'] < 0.32                                                   # the consult measured 0.234..0.341


def test_the_stone_claims_of_the_main_tree_are_read_and_reported(capsys):
    for name in ('stone_plinth_v24', 'stone_plinth_v27'):
        rows = sg.run_claim(_main_claim(name), dict(walls=[dict(name='footing', base_z=0.0, height=0.7, attrs=['wall_z', 'wall_h'])]))
        with capsys.disabled():
            print(f'\n{name}: {sg.line(rows)}')
            for r in sg.failed(rows):
                print('   ', sg.fmt(r))
    assert True


# ================================================================================ no scene leaks: rows, code strings, the index
def _rows_text(rows, with_item):
    return '\n'.join(f"{r['gate']} {r['code']} {r['item'] if with_item else ''} {r['unit']} {r['why']} {json.dumps(r['evidence'], default=str)}"
                     for r in rows)


def test_no_row_for_a_generic_claim_scene_shader_or_image_names_a_house():
    rng = np.random.default_rng(9)
    rows = sg.run_claim(surface_claim(family='generic'), dict(walls=[dict(name='north', base_z=0.0, height=2.5, attrs=['wall_z', 'wall_h'])]))
    rows += sg.run_scene(dict(walls=[dict(name='north', base_z=0.0, height=2.5, attrs=[])],
                              objects=[dict(name='north', role='wall', faces=400_000, area_m2=5.0),
                                       dict(name='service_door', role='door', faces=40, reveal_recess_m=0.0, family='metal'),
                                       dict(name='cladding', role='panel', disp_p5_p95_mm=0.0),
                                       dict(name='rail', role='member', family='metal', silhouette_rms_mm=0.0, subsurf_level=3, has_displace=False)],
                              sun=dict(direction=_sun(5.0), intensity=0.3), hero_normal=[0, 1, 0], world_strength=0.2, exposure=-0.2,
                              denoise=dict(input_passes=False, spp=32)))
    rows += sg.run_shader(weak_shader())
    rows += sg.run_image(patch=weak_patch(rng), patch_family='generic', **REF, streak_roi=streak_roi(rng, True),
                         close_view=close_view(rng, True), shadow=dict(lit_median=0.5, shadow_median=0.4),
                         aov=dict(rough=dict(plate=dict(family='metal', p5=0.6, p95=0.7)), normal=dict(frac=0.0)),
                         upper=dict(part='upper', min_h_above_sill_m=0.9, weathered_fraction=0.0))
    assert sg.failed(rows), 'the generic inputs must still fail where the laws are broken'
    text = _rows_text(rows, with_item=True)
    hits = sorted(set(m.group(0) for m in HOUSE_WORDS.finditer(text)))
    assert not hits, f'a user with a smooth metal door reads: {hits}'


def _message_strings():
    """every string literal passed to _row / _skip / _band_rows (codes, items, whys, evidence) in skill_gates.py; docstrings
    and comments are the evidence and may name the house"""
    tree = ast.parse(pathlib.Path(sg.__file__).read_text())
    out = []

    def const_strings(node):
        for n in ast.walk(node):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                out.append(n.value)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('_row', '_skip', '_band_rows'):
            for a in node.args[1:]:
                const_strings(a)
            for kw in node.keywords:
                const_strings(kw.value)
    return out


def test_no_message_string_in_the_gate_code_names_a_house():
    hits = sorted({m.group(0) for s in _message_strings() for m in HOUSE_WORDS.finditer(s)})
    assert not hits, f'gate messages carry house words: {hits}'


def test_the_index_triggers_stages_and_hints_name_no_house():
    idx = skills.index()
    text = ' '.join(' '.join(l['triggers']) + ' ' + l['when_to_load'] + ' ' + l['title'] for l in idx['lessons'])
    text += ' ' + ' '.join(list(idx['stages']) + list(idx['stages'].get('aliases', {})) + list(idx['hints'].values()))
    hits = sorted(set(m.group(0) for m in HOUSE_WORDS.finditer(text)))
    assert not hits, f'the index carries house words where a selector looks: {hits}'


# ================================================================================ the skill tree and its context management
MD_FILES = sorted((ROOT / 'skills').rglob('*.md'))


def _gate_ids_in_markdown():
    return set(re.findall(r'\bG_[A-Z0-9_]+\b', '\n'.join(p.read_text() for p in MD_FILES)))


def _test_functions():
    return {n for n, f in globals().items() if n.startswith('test_') and callable(f)}


def test_every_gate_id_a_lesson_names_exists_in_code_and_has_a_test():
    named = _gate_ids_in_markdown()
    assert named, 'the lessons name no gate ids'
    assert named <= set(sg.GATES), f'named in skills/*.md but not in skill_gates.GATES: {sorted(named - set(sg.GATES))}'
    for gid in sg.GATES:
        assert any(n.startswith(f'test_{gid}_') for n in _test_functions()), f'{gid} has no test_G_{gid}_* function'
    assert set(sg.GATES) <= named, f'in code but taught by no lesson: {sorted(set(sg.GATES) - named)}'


def test_every_gate_has_a_test_that_let_it_fail_with_a_number():
    """the meta-test (it runs last: pytest collects a module in source order): every registered gate produced a failing row
    with a numeric value against its bar in this very run"""
    assert set(PROVED_FAIL) == set(sg.GATES), f'proved to fail: {sorted(PROVED_FAIL)}; missing: {sorted(set(sg.GATES) - set(PROVED_FAIL))}'
    for gid, v in PROVED_FAIL.items():
        assert isinstance(v, (int, float)) and not isinstance(v, bool), (gid, v)


UNIT_TOKENS = ('m:', 'mm', 'deg', '1/m', '/m', 'px', 'spp', 'face', 'ratio', 'share', 'weight', 'rough', 'persistence', 'octave',
               'level', 'attr', 'strength', 'EV', 'display', 'std', 'colour', 'bump', 'linked', ' Y', 'R^2', 'dimensionless',
               '0..1', 'axes', 'unit', 'count', 'm²')


def test_every_threshold_is_a_module_constant_with_its_unit_in_a_comment():
    """the harness gates.py style: a number is a named constant and its unit is in the comment on its line"""
    src = pathlib.Path(sg.__file__).read_text().splitlines()
    seen = 0
    for i, line in enumerate(src):
        m = re.match(r'^([A-Z][A-Z0-9_]+)(, [A-Z][A-Z0-9_]+)* = ', line)
        if not m or m.group(1) in ('GATES', 'FAMILIES', 'FAMILY_KEYS'):
            continue
        rhs = line.split('=', 1)[1].split('#', 1)[0].strip()
        try:
            val = ast.literal_eval(rhs)
        except (ValueError, SyntaxError):
            continue                                   # a function or expression, not a literal threshold
        if not (isinstance(val, (int, float)) and not isinstance(val, bool)
                or isinstance(val, (tuple, list)) and val and all(isinstance(x, (int, float)) for x in val)):
            continue                                   # a vocabulary (DAMP_WORDS, WALL_FRAME_ATTRS, WORLD_AXES), not a number
        seen += 1
        comment = line.split('#', 1)[-1] if '#' in line else ''
        assert re.search(r'[A-Za-z]{3}', comment), f'{m.group(1)} (line {i + 1}) has no comment'
        assert any(t in comment for t in UNIT_TOKENS) or re.search(r'\d', comment), \
            f'{m.group(1)} (line {i + 1}) carries no unit: {comment!r}'
    assert seen >= 50, seen


def test_every_family_entry_carries_every_band_key():
    """a new family by data needs every key the gates read: add_family fills the rest from generic"""
    for name, entry in sg.FAMILIES.items():
        assert set(entry) == set(sg.FAMILY_KEYS), (name, set(sg.FAMILY_KEYS) ^ set(entry))
        assert isinstance(entry['contrast_min'], float) and isinstance(entry['rough_spread'], float), name
        assert isinstance(entry['porous'], bool) and isinstance(entry['masonry'], bool), name


def test_a_lesson_referenced_by_a_gate_exists_and_teaches_it():
    ids = skills.ids()
    for gid, meta in sg.GATES.items():
        assert meta['lesson'] in ids, f'{gid} names lesson {meta["lesson"]!r}'
        assert gid in skills.gates_of(meta['lesson']), f'the index does not list {gid} under {meta["lesson"]}'
        assert gid in skills.load(meta['lesson']), f'{meta["lesson"]}.md never states {gid}'
        assert skills.lesson_for_gate(gid) == meta['lesson'], f'{gid}: the index teaches it under {skills.lesson_for_gate(gid)}'


def test_the_index_is_machine_readable_and_names_real_files_under_their_cap():
    idx = skills.index()
    assert idx['version'] == 1 and idx['root'] == 'skills/materials'
    assert idx['families'] == sorted(sg.FAMILIES) or set(idx['families']) == set(sg.FAMILIES)
    files = {l['id']: l['file'] for l in idx['lessons']}
    assert len(files) == len(set(files.values())) == 9
    for l in idx['lessons']:
        for k in ('id', 'title', 'file', 'triggers', 'when_to_load', 'gates'):
            assert l.get(k), f'{l.get("id")} lacks {k}'
        p = skills.path(l['id'])
        assert p.exists() and ROOT in p.parents, p
        text = p.read_text()
        assert 20 <= len(text.splitlines()) <= idx['max_lesson_lines'], f'{p}: {len(text.splitlines())} lines'
        assert set(l['gates']) <= set(sg.GATES), f'{l["id"]} lists gates that do not exist: {set(l["gates"]) - set(sg.GATES)}'
    on_disk = {p.name for p in (ROOT / 'skills' / 'materials').glob('*.md')} - {'index.md'}
    assert on_disk == set(files.values()), f'files on disk but not in the index: {on_disk - set(files.values())}'
    for st, order in idx['stages'].items():
        if st != 'aliases':
            assert order and set(order) <= set(files), st
    assert len(idx['stages']) >= 7 and 'asset' in idx['stages']


def test_the_selector_returns_the_small_ordered_set_for_a_stage_with_a_hint_and_no_side_channel(monkeypatch):
    monkeypatch.delenv('BLAGENT_SKILLS_INDEX', raising=False)
    assert [l['id'] for l in skills.for_task('lighting')['lessons']] == ['lighting-ratio']
    card = skills.for_task('claim-author')
    assert [l['id'] for l in card['lessons']][:1] == ['pbr-ranges'] and len(card['lessons']) <= 5
    assert skills.for_task('qa-render')['lessons'][0]['id'] == 'qa-gates'
    assert skills.for_task('shader-compile')['lessons'][0]['id'] == 'normal-chain'
    assert skills.for_task('asset')['lessons'][0]['id'] == 'pbr-ranges'
    for st in [s for s in skills.stages() if s != 'aliases']:
        c = skills.for_task(st)
        assert c['stage'] == st and 1 <= len(c['lessons']) <= skills.DEFAULT_LIMIT
        assert 0 < len(c['hint']) <= skills.HINT_MAX_CHARS, (st, len(c['hint']))
        for l in c['lessons']:
            assert set(l) == {'id', 'title', 'file', 'gates', 'lines'}
            text = skills.load(l['id'])                                   # from the repo, nothing else
            assert text.strip() and l['lines'] == len(text.splitlines())
            for g in l['gates']:
                assert g in text, f'{l["id"]}: gate {g} does not travel with the lesson'
        assert c['chars'] == sum(len(skills.load(l['id'])) for l in c['lessons'])
    for alias, st in skills.stages().get('aliases', {}).items():
        assert skills.for_task(alias)['stage'] == st


def test_the_selector_handles_another_scenes_vocabulary():
    """generic stage/tag vocabulary only: an asset stage, a roof/tiles/metal scene, an unknown word: never a crash"""
    c = skills.for_task('asset')
    assert c['lessons'] and c['lessons'][0]['id'] == 'pbr-ranges' and len(c['hint']) <= skills.HINT_MAX_CHARS
    roof = skills.for_task(['roof', 'tiles', 'metal'])
    assert roof['stage'] == 'tags' and {'nonstationary-detail', 'pbr-ranges'} <= {l['id'] for l in roof['lessons']}
    assert skills.for_task('prop')['stage'] == 'asset' and skills.for_task('roof')['stage'] == 'geometry'
    unknown = skills.for_task(['zzzz-nothing-matches'])
    assert unknown == dict(stage='tags', lessons=[], hint=skills.hint('tags'), chars=0)   # the documented empty answer
    for q in ('', '🪑 chair', 'roof tiles metal', 'x' * 500, ['a', 3, None]):
        assert isinstance(skills.search(q), list)
        skills.for_task(q)


def test_free_tags_find_the_lesson_without_knowing_its_name():
    c = skills.for_task(['curtains', 'streaks'])
    assert c['lessons'] and c['lessons'][0]['id'] == 'nonstationary-detail'
    assert 'bump-physics' in [l['id'] for l in skills.for_task('melted wax lip denoiser wiped')['lessons']]
    assert 'wall-local-frames' in skills.search('elevated upper part blind world z')
    assert skills.search('') == []


def test_lessons_are_rules_with_numbers_faults_gates_and_how_to_apply():
    for lid in skills.ids():
        text = skills.load(lid)
        assert text.startswith('# '), lid
        assert re.search(r'^\d+\. ', text, re.M), f'{lid}: numbered rules'
        for g in skills.gates_of(lid):
            assert g in text
        assert 'pytest' in text and 'test_skill_gates.py' in text, f'{lid}: no Verify block with the exact command'
        rules = [ln for ln in text.splitlines() if re.match(r'^\d+\. ', ln)]
        assert not any(re.search(r'20\d\d-\d\d-\d\d|\bPR \d+|\bcommit [0-9a-f]{7}', ln) for ln in rules), \
            f'{lid}: a rule carries a date, a PR number or a version (the distill law: the rule, the fault, the mechanism)'
        assert any(re.search(r'\d', ln) for ln in rules), f'{lid}: a rule without a number'
        assert not any(re.search(r'\bin this (wall|house|scene)\b', ln) for ln in rules), f'{lid}: a rule scoped to one scene'
    assert not re.search(r'20\d\d-\d\d-\d\d', skills.load('qa-gates')), 'the lesson bodies name the consult by file, never by date'


def test_the_pack_names_only_paths_that_exist():
    """every repo path a lesson or the index names (skills/, src/, tests/) exists on this branch, so a copy cannot drift"""
    text = '\n'.join(p.read_text() for p in MD_FILES)
    for path in sorted(set(re.findall(r'\b(?:skills|src|tests)/[A-Za-z0-9_./-]+\.(?:md|py|json)', text))):
        assert (ROOT / path).exists(), path
