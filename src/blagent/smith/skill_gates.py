"""Material-realism SKILL GATES: the numbers of the materials skill tree (skills/materials/) as code that CAN FAIL
(owner, 28 Dec 2026: the gates are CODE-ENFORCED, tests that can fail, never text in a prompt; and they GENERALISE:
a gate is a law with its unit, never a measurement of one house).

Every threshold is a module constant with its unit, or an entry of FAMILIES (a new material family is a dict entry,
never a gate edit). Every gate is a PURE function on plain data and returns rows in the harness gates.py style (a fault
CODE, the measured VALUE against its BAR, the evidence, and a plain `why` that names the fix and never names a scene).
No bpy, no renders: the inputs are

  claim    a material claim dict as matclaim.save writes it (every number {'v', 'tag', 'src'}; a bare number is
           accepted too). The family is DECLARED: claim['family'] in FAMILIES ('lime', 'stone', 'timber', 'metal',
           'generic', or a name added to FAMILIES by data); without it the name's words decide (FAMILIES[*]['keys']),
           else 'generic'. Family-specific rules (lime brightness, masonry, sheen on porous minerals, the base coat's
           octaves) SKIP for other families with an ok row; the generic set always applies: albedo sanity, albedo
           contrast, roughness spread, the damage lip, the normal chain, the micro band, world-frame bands, cracks.
                                                              -> run_claim(claim, scene=None)
  shader   a description of a compiled material's normal chain (describe_material in Blender writes it; the shape is
           documented on normal_chain)                        -> normal_chain(shader), micro_band(shader)
  scene    the build in ROLE words (wall, window, door, panel, member; parts with their frames; the light rig). A
           scene without a role SKIPS that role's gates (not applicable), never fails them
                                                              -> run_scene(scene, claim=None)
  image    numpy arrays (display luma 0..1) or ROI stats. Texture bands (patch statistics, streak periodicity) are
           DEFINED at the reference pixel pitch REFERENCE_PITCH_M (3.6 mm/px: 960 px across 3.5 m) and the input must
           carry its pitch (pixel_pitch_m, or width_m and pixels): a crop at another pitch is REFUSED with a plain
           message (the bands are not rescaled: no scaling law was measured). Pitch-independent gates (shadow ratio,
           global range, the AOVs, the mesh probes) take no pitch
                                                              -> run_image(...)

Gates are registered with @gate(id, reads, lesson, title): GATES[id]['lesson'] is the lesson that teaches the rule
(skills/materials/<lesson>.md through skills/index.json), so a failing row names the lesson to load. House numbers
appear in COMMENTS and docstrings as the measured evidence behind a constant, never in a row a user reads.
"""
import math

import numpy as np

# ================================================================================ thresholds (the unit is in the comment)
# --- bump physics (lesson bump-physics): a law of any Bump node
LIP_FIELD_GRAD = 2.0              # dimensionless: |grad of the unit noise field| x its size L. Measured in-process 28 Dec 2026 on
                                  # the claim compiler's own mask on a 1 m plane at 2 mm/px (soft .02..0.10, detail 1..7): 1.5..2.3.
                                  # The mask is smoothstep(f, thr - span x soft / 2, thr + span x soft / 2), so lip w = soft x size / G
SPALL_MIN_RELIEF_MM = 3.0         # mm: a layer at least this deep is DAMAGE (a spall, a chip, a groove), never a tint
SPALL_LIP_MIN_DEG = 40.0          # deg: atan(relief / lip width) of a damage layer's lip; real fracture cliffs read 45..80
BUMP_MESO_DISTANCE_M = 0.001      # m: the meso Bump's Distance when layer heights are in mm (Strength 1 -> 1 unit = 1 mm)
BUMP_MESO_STRENGTH = 1.0          # strength 0..1: the relief numbers are physical millimetres
# 29 Dec 2026, reconciled to PHYSICS_DERIVATION_2026-12-28 and measured: the micro Bump's Distance is .0045 m at micro 1.0
# (22/m + 45/m + 110/m octaves; sigma_h ~0.34 mm = the 4.2..7.2 deg normal tilt the sunlit patch's contrast needs), measured on the
# Cycles Normal pass of the 2.5 m close view (scripts/qa_normal_v32.py). 1.5 mm at .45 read 0.004 rad (invisible) and .0045 read
# 2.50 deg; .45 was the 'modulation' idea, the derivation says the band itself is the relief.
BUMP_MICRO_DISTANCE_M = 0.010     # m: the micro Bump's Distance at micro 1.0 (octaves 22, 45, 110 /m at .70/.25/.05). 29 Dec, DECIDED BY THE JUDGE:
                                  # the derived 4.2..7.2 deg band (Distance .052) read as "sandpaper / roughcast" in v37 and v38; the same face at
                                  # ~1.0 deg (v39a, micro .2 x .052) PASSED as "smooth hand-troweled limewash". A thin wash is smooth; its contrast is the
                                  # wash patches. The tilt QA band for lime is therefore 0.8..2.0 deg, stone keeps its own.
BUMP_MICRO_DISTANCE_TOL_M = 0.0040   # m: the micro Distance's tolerance (+- 4 mm)
BUMP_MICRO_STRENGTH = 1.0         # strength 0..1: the sampled band IS the relief, not a modulation
BUMP_MICRO_STRENGTH_TOL = 0.10    # strength 0..1: the micro strength's tolerance
# --- pixel sampling (lesson pixel-sampling): a law of any sampled render
QA_VIEW_WIDTH_M = 3.5             # m: the reference close QA view spans this much surface
QA_VIEW_PIXELS = 960              # px across
REFERENCE_PITCH_M = QA_VIEW_WIDTH_M / QA_VIEW_PIXELS   # m per px: 3.6 mm; the pitch every texture band below is defined at
PITCH_TOLERANCE = 0.10            # ratio: a crop's pitch may deviate this far from the reference before its bands are refused
MICRO_NYQUIST_FACTOR = 0.85       # a micro octave stays under this share of the pixel Nyquist (110/137 = 0.80 passes, 260 fails)
MICRO_FREQ_MIN_PER_M = 20.0       # 1/m: under this (50 mm features) a noise is meso colour, not micro relief. 29 Dec: was 30; the
                                 # PHYSICS_DERIVATION puts the 4.2..7.2 deg tilt on 22..45 mm waves (22..45/m), resolvable at 137/m
MICRO_OCTAVES_MIN = 2             # band-limited octaves the micro Bump carries (45/m + 110/m)
MICRO_DETAIL_MIN = 3              # Blender noise Detail of a micro octave
PERSISTENCE_MIN, PERSISTENCE_MAX = 0.60, 0.70   # Blender noise 'Roughness' (persistence) on mineral surfaces (.65 is the number)
# --- normal chain (lesson normal-chain)
PRINCIPLED_PER_MATERIAL = 1       # bsdf count: one Principled BSDF per material
BUMP_NODES_MIN = 2                # bumps per material: meso -> micro, chained; never one summed height
# --- part-local frames (lesson wall-local-frames): a law of any elevated or repeated part
WALL_FRAME_ATTRS = ('wall_z', 'wall_h')   # POINT attributes in metres: height above the part's OWN base, the part's height
WORLD_AXES = ('x', 'y', 'z')              # placement axes (world metres) that are blind to a part above or below the band
UPPER_MIN_H_ABOVE_SILL_M = 0.02           # m: a weathered upper part has surface points this close to its sill beam
UPPER_WEATHERED_FRAC = (0.08, 0.22)       # share of a part's surface area under a perimeter/sill weathering mask > 0.5
# --- PBR sanity for every family (lesson pbr-ranges); the family bands live in FAMILIES below
ALBEDO_Y_MIN, ALBEDO_Y_MAX = 0.01, 0.90   # linear luminance of a DIELECTRIC layer colour: carbon black reads .01..0.02, under .01 is a hole; over .90 nothing reflects
DAMP_COAT_MIN, DAMP_ROUGH_MAX, COAT_ROUGH_MAX = 0.15, 0.55, 0.40   # a damp/biofilm layer is a wet film: coat .25-.35, rough .38-.50, coat rough .35
DAMP_WORDS = ('damp', 'algae', 'wet', 'moss', 'biofilm', 'rot', 'glaze')   # layer names that mean a WET FILM (a coat); 'rain' streaks are stains, not films
ROUGH_RANGE = (0.20, 1.10)        # a layer's rough +- rvar/2 stays inside: a wet glaze may sit at .20; the BSDF clamps at 1.0 and up
                                  # to 1.10 the waste is under a sixth of the variation (tolerated)
# --- non-stationary detail (lesson nonstationary-detail): laws of any noise field
STREAK_STRETCH_MIN = 2.0          # stretch ratio (x times): a noise stretched this far on one axis is a streak field
STREAK_SIZE_MIN_M = 0.05          # m: at this size or larger a stretched detail-1 noise reads as periodic curtains (.10 m x 10 did)
STREAK_DETAIL_MIN = 4             # octaves a streak field needs
CRACK_WIDTH_MAX_M = 0.010         # m: a crack's line width (hairlines 2..6 mm, drying checks 3..10 mm)
CRACK_COVERAGE_MAX = 0.25         # share of a surface that may carry cracks (78 percent of a real surface has no net)
CRACK_GATE_BIAS_MIN = 0.3         # bias 0..1: a crack layer's cause bias (or a placement) gates the net so cracks terminate
WARP_MIN = 0.25                   # warp 0..1 (a share of the coordinate): cracks follow jagged fractures, never Voronoi edges
MORTAR_RECESS_MIN_MM = -5.0       # mm: the joints of a masonry pattern layer sit at least this deep (measured example: -10)
JOINT_LATTICE_MIN_M = 0.010       # m: a cracks field this wide is a mortar-joint lattice (rubble joints 12..35 mm), not a crack
MORTAR_JOINT_M = (0.012, 0.035)   # m: joint width = the Brick node's Mortar Size (0.07) x the bricks field's size (course height)
BLOCK_VALUE_VAR_MIN = 0.15        # rvar on a masonry face: per-block value spread (measured example: std 0.08)
BLOCK_VARY_MIN = 0.05             # vary 0..1: or the claim's per-object value spread
STONE_FACE_DETAIL_MIN = 4         # octaves on a masonry face (detail 3 Perlin = flat camouflage blobs)
# --- geometry versus shader (lesson geometry-vs-shader): laws of any build
WALL_FACE_DENSITY_MAX = 50_000    # faces per m² of wall: the measured bar (900k faces on a 2.3 m x 8 m wall) per area. Measured
                                  # examples: 7,298,848 faces over about 18.4 m² = 397k/m² (Subsurf 3 on coplanar members, fail);
                                  # 450k over the same wall = 24k/m² (Subsurf 1, pass)
WINDOW_FACES_MIN, DOOR_FACES_MIN = 350, 250   # faces of a modelled opening: boards, ledges, hinge straps, pegs (16 cubes were 96)
REVEAL_RECESS_MIN_M = 0.08        # m: an opening's assembly sits this far INTO the wall (the reveal casts the shadow wedge)
PANEL_DISPLACEMENT_MIN_MM = 8.0   # mm: p5..p95 of a panel mesh's normal displacement where the material claims losses (0.0 was)
SUBSURF_MAX_COPLANAR = 1          # Subsurf level on a member that carries no displacement
# --- lighting (lesson lighting-ratio): laws of any lit render
SUN_GRAZING_DEG = (18.0, 28.0)    # the sun's angle off the hero surface's plane (= asin |N.L|; N.L .30..0.47)
SUN_INTENSITY = (0.65, 0.80)      # Sky texture sun_intensity (0.30 flooded the shadows)
WORLD_STRENGTH = (0.08, 0.10)     # Background strength (0.20 washed the shadows)
EXPOSURE = (-1.1, -0.8)           # EV: the view transform's exposure
QA_SPP_MIN = 128                  # Cycles samples for a material QA crop (32 spp + OIDN blurs micro bump)
SHADOW_RATIO_MIN = 3.2            # lit median / shadow median of the close view (1.54 was washed out)
GLOBAL_P5, GLOBAL_P50, GLOBAL_P95 = (0.04, 0.09), (0.42, 0.52), (0.80, 0.88)   # display luma percentiles of the close view
# --- image QA (lesson qa-gates), the pitch-dependent ones at REFERENCE_PITCH_M
HP_RETENTION_MIN = 0.65           # denoised / undenoised hp_std (OIDN wiped 90 percent of the relief)
AUTOCORR_DX = (8, 80)             # px at the reference pitch: where a streak field's secondary autocorrelation peak is read
STREAK_PEAK_MAX = 0.20            # that peak (detail-1 curtains read near 1.0)
STREAK_EXP_R2_MIN = 0.85          # R^2 of lum(dy) = c + a exp(-dy/L) below a dripping edge (a band that ends at a height fails)
NORMAL_TILT_DEG = 15.0            # arccos(N_shaded . N_geom) above which a pixel counts as tilted
NORMAL_TILTED_FRAC = (0.06, 0.18) # share of surface pixels that tilt (lips, joints, grooves; under 0.01 was)

# ================================================================================ families: a new family is a dict entry
# Every band a family carries is applied by the gate that owns it; None means "no band recorded: skip, with the measurement".
# porous: sheen on the Principled BSDF. masonry: blocks + recessed mortar + per-block value. base_detail: the base coat's
# noise Detail (with PERSISTENCE_MIN..MAX). lime_y: the base coat's linear luminance band. contrast_min, rough_spread: the
# generic set's bars for this family. patch_*: the lit-patch texture bands at the reference pitch. lum_std: a display luma
# std floor for the surface. silhouette_rms_mm: a member's edge residual band. keys: the words (claim name, then layer
# names) that infer the family when none is declared.
FAMILIES = {
    'lime': dict(porous=True, masonry=False, base_detail=(6, 8), lime_y=(0.42, 0.56), contrast_min=12.0, rough_spread=0.30,
                 sheen=(0.15, 0.70), patch_std=(0.050, 0.085), patch_gradient=(0.006, 0.025), patch_hp=(0.008, 0.018),   # gradient floor .010 -> .006 (29 Dec): the smooth wash that the judge PASSED (v39a, micro ~1 deg) reads .0084; the .010 floor was measured on a crop with cracks and edges in it
                 lum_std=None, silhouette_rms_mm=None,
                 keys=('limewash', 'lime', 'daub', 'plaster', 'render', 'whitewash', 'chalk', 'stucco'),
                 note='limewash, plaster, daub, render, stucco, chalk: the bands are measured (a consult on lime renders)'),
    'stone': dict(porous=True, masonry=True, base_detail=(6, 8), lime_y=None, contrast_min=6.0, rough_spread=0.30,
                  sheen=(0.15, 0.70), patch_std=None, patch_gradient=None, patch_hp=None, lum_std=None, silhouette_rms_mm=None,
                  keys=('stone', 'rubble', 'masonry', 'flint', 'mortar', 'plinth'), note='rubble, ashlar, flint: the contrast bar is adopted (10:1 was measured)'),
    'timber': dict(porous=False, masonry=False, base_detail=(6, 8), lime_y=None, contrast_min=4.0, rough_spread=0.28, sheen=None,
                   patch_std=None, patch_gradient=None, patch_hp=None, lum_std=0.055, silhouette_rms_mm=(2.0, 6.0),
                   keys=('timber', 'oak', 'wood', 'beam', 'plank', 'pine', 'shingle'),
                   note='structural wood: hewn members bow 2..6 mm; the bars are adopted from the measured pairs'),
    'metal': dict(porous=False, masonry=False, base_detail=None, lime_y=None, contrast_min=3.0, rough_spread=0.28, sheen=None,
                  patch_std=None, patch_gradient=None, patch_hp=None, lum_std=None, silhouette_rms_mm=None,
                  keys=('metal', 'steel', 'iron', 'copper', 'brass', 'aluminium', 'aluminum', 'zinc', 'chrome'),
                  note='polished against oxidised: bars adopted, not measured yet; a straight metal member has no silhouette band'),
    'generic': dict(porous=False, masonry=False, base_detail=None, lime_y=None, contrast_min=8.0, rough_spread=0.25, sheen=None,
                    patch_std=None, patch_gradient=None, patch_hp=None, lum_std=None, silhouette_rms_mm=None, keys=(),
                    note='any other surface (glass, tile, cloth, ground, plastic): only the sanity set; record a band when one is measured'),
}
FAMILY_KEYS = ('porous', 'masonry', 'base_detail', 'lime_y', 'contrast_min', 'rough_spread', 'sheen', 'patch_std', 'patch_gradient',
               'patch_hp', 'lum_std', 'silhouette_rms_mm', 'keys', 'note')


def add_family(name, **bands):
    """a new family by DATA: the generic entry's bands underneath, the given ones on top (name -> FAMILIES[name]); the gate
    code never changes for it"""
    entry = dict(FAMILIES['generic'])
    entry.update({k: v for k, v in bands.items() if k in FAMILY_KEYS})
    entry['note'] = entry.get('note') if 'note' in bands else f'{name}: added by data'
    FAMILIES[name] = entry
    return entry


# ================================================================================ registry and rows
GATES = {}


def gate(gid, reads, lesson, title):
    """register a gate: id, what it reads (claim | shader | scene | image), the lesson that teaches it, a title"""
    def deco(fn):
        GATES[gid] = dict(fn=fn, name=fn.__name__, reads=reads, lesson=lesson, title=title)
        fn.gate = gid
        return fn
    return deco


def _row(gid, code, item, value, bar, unit, ok, why, **ev):
    """one gate reading in the gates.py style: a fault code, the value against its bar, the evidence and the fix"""
    return dict(gate=gid, cls='material', code=code, item=str(item),
                value=round(float(value), 4), bar=bar, unit=unit, ok=bool(ok), why=why, evidence=ev)


def _skip(gid, what, why):
    """a rule that does not apply to this family or scene: said, counted as a check, never a finding"""
    return _row(gid, 'NOT_APPLICABLE', what, 0.0, 0.0, 'n/a', True, why)


def failed(rows):
    return [r for r in rows if not r['ok']]


def fmt(r):
    bar = r['bar']
    bar = f'{bar:g}' if isinstance(bar, (int, float)) else str(bar)
    return f"{r['gate']} {r['item']}: {r['code']} {r['value']:g} {r['unit']} (bar {bar}) -- {r['why']}"


def line(rows):
    """one line for the report: the findings by gate, then the checks (gates.line's shape)"""
    from collections import Counter
    c = Counter(r['gate'] for r in rows if not r['ok'])
    return (f'{sum(c.values())} gate findings: ' + (', '.join(f'{k} {c[k]}' for k in GATES if c[k]) or 'none')
            + f' ({len(rows)} checks)')


# ================================================================================ claim helpers
def _v(x, d=None):
    """a claim number: {'v': ..} or bare; d when absent"""
    if isinstance(x, dict):
        return x.get('v', d)
    return d if x is None else x


def _n(l, k, d):
    v = _v(l.get(k), d)
    return float(v) if v is not None else d


def _layers(claim):
    return claim.get('layers') or []


def _field(l):
    return l.get('field') or {}


def _kind(l):
    return _field(l).get('kind', 'noise')


def _size(l):
    return float(_v(_field(l).get('size'), 0.2))


def _detail(l):
    return int(round(float(_v(_field(l).get('detail'), 2))))


def _persistence(l):
    """Blender noise 'Roughness' (the persistence); the node's default is 0.5"""
    return float(_v(_field(l).get('rough'), 0.5))


def _stretch(l):
    s = _field(l).get('stretch') or [1.0, 1.0, 1.0]
    return [float(_v(x, 1.0)) for x in s]


def _name(l):
    return str(l.get('name', _kind(l)))


def _hexlin(hexc):
    """'#rrggbb' (sRGB) -> linear RGB, the sRGB EOTF"""
    h = str(hexc).lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _lum(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _ys(l):
    """the linear luminance of a layer's colour pair (lo, hi)"""
    return [_lum(_hexlin(_v(c))) for c in (l.get('color') or [])]


def family(claim):
    """the material family of a claim: DECLARED first (claim['family'], any string), else inferred from the words of its
    name and then its layers' names (FAMILIES[*]['keys']), else 'generic'"""
    declared = claim.get('family')
    if isinstance(declared, str) and declared.strip():
        return declared.strip().lower()
    for words in (str(claim.get('name', '')).lower(), ' '.join(_name(l) for l in _layers(claim)).lower()):
        for fam, entry in FAMILIES.items():
            if any(k in words for k in entry.get('keys') or ()):
                return fam
    return 'generic'


def fam(claim):
    """(the family's bands, whether they are recorded): a declared family without an entry uses the generic bands"""
    f = family(claim)
    return FAMILIES.get(f, FAMILIES['generic']), f in FAMILIES


def _base(claim):
    """the base coat: the first layer at coverage 1 (else the first layer)"""
    ls = _layers(claim)
    if not ls:
        return {}
    return next((l for l in ls if _n(l, 'coverage', 1.0) >= 0.99), ls[0])


def lip_width_m(l):
    """the spatial width of a layer's mask lip in metres: a cracks field -> its own line width; a noise/cells
    field -> soft x size x mean stretch / LIP_FIELD_GRAD (measured); a bricks pattern -> its mortar joint"""
    k = _kind(l)
    if k == 'cracks':
        return float(_v(_field(l).get('width'), 0.004))
    if k in ('noise', 'cells'):
        return _n(l, 'soft', 0.15) * _size(l) * (sum(_stretch(l)) / 3.0) / LIP_FIELD_GRAD
    if k == 'bricks':
        return 0.07 * _size(l)
    return None


def lip_angle_deg(l):
    """atan(relief / lip width): the cliff a Bump(Distance .001 m, heights in mm, Strength 1) produces"""
    w = lip_width_m(l)
    if not w:
        return None
    return math.degrees(math.atan(abs(_n(l, 'relief', 0.0)) / 1000.0 / w))


def soft_for_lip(relief_mm, size_m, angle_deg=SPALL_LIP_MIN_DEG, stretch=1.0):
    """the inverse rule: the largest `soft` that keeps a relief's lip at `angle_deg` (w = soft x size x stretch / G = relief / tan)"""
    return (relief_mm / 1000.0) * LIP_FIELD_GRAD / (math.tan(math.radians(angle_deg)) * size_m * stretch)


# ================================================================================ claim gates: the generic set (every family)
@gate('G_BUMP_SLOPE', 'claim', 'bump-physics', 'a damage layer has a lip steep enough to self-shade')
def bump_slope(claim):
    """every layer at least SPALL_MIN_RELIEF_MM deep: atan(relief / lip width) >= SPALL_LIP_MIN_DEG. The measured fault: a
    3.5 mm loss over a 7 mm lip reads 27 degrees: melted wax, zero self-shading"""
    rows = []
    for l in _layers(claim):
        if _kind(l) not in ('noise', 'cracks', 'cells'):
            continue
        relief = _n(l, 'relief', 0.0)
        if abs(relief) < SPALL_MIN_RELIEF_MM:
            continue
        if _joint_lattice(claim, l):
            continue                                     # 29 Dec: a tooled mortar joint edge (30..45 deg) is not a fracture cliff
        w, ang = lip_width_m(l), lip_angle_deg(l)
        ok = ang >= SPALL_LIP_MIN_DEG
        soft_max = soft_for_lip(relief, _size(l), stretch=sum(_stretch(l)) / 3.0)
        rows.append(_row('G_BUMP_SLOPE', 'OK' if ok else 'LIP_TOO_SOFT', _name(l), ang, SPALL_LIP_MIN_DEG, 'deg', ok,
                         f'relief {relief:g} mm over a {w * 1000:.1f} mm lip gives {ang:.0f} deg; a fracture cliff is 45..80 deg. '
                         f'Lower soft to <= {soft_max:.3f} at this size, or deepen the relief (lip = soft x size x stretch / {LIP_FIELD_GRAD:g})',
                         relief_mm=relief, soft=_v(l.get('soft')), size_m=_size(l), stretch=_stretch(l), lip_mm=round(w * 1000, 2)))
    if not rows:
        rows.append(_skip('G_BUMP_SLOPE', claim.get('name', 'claim'), f'no layer deeper than {SPALL_MIN_RELIEF_MM:g} mm: nothing has to shade'))
    return rows


@gate('G_ALBEDO_SANITY', 'claim', 'pbr-ranges', 'every dielectric colour is a physical albedo')
def albedo_sanity(claim):
    """every layer with metal 0: each colour's linear luminance inside ALBEDO_Y_MIN..ALBEDO_Y_MAX. The measured fault: a pure
    black loss (Y 0.000, a void that reflects nothing) and a pure white coat (Y 1.0, brighter than any pigment; a compiler
    clips both silently to .02..0.9)"""
    rows = []
    for l in _layers(claim):
        if _n(l, 'metal', 0.0) > 0.0:
            continue
        for c, y in zip(l.get('color') or [], _ys(l)):
            if y < ALBEDO_Y_MIN:
                rows.append(_row('G_ALBEDO_SANITY', 'ALBEDO_BLACK', _name(l), y, ALBEDO_Y_MIN, 'Y', False,
                                 f'colour {_v(c)} is linear Y {y:.4f}: below {ALBEDO_Y_MIN} nothing reflects (carbon black reads .01..0.02, a soot void .02..0.05). '
                                 f'Raise it to a real dark', colour=_v(c)))
            elif y > ALBEDO_Y_MAX:
                rows.append(_row('G_ALBEDO_SANITY', 'ALBEDO_WHITE', _name(l), y, ALBEDO_Y_MAX, 'Y', False,
                                 f'colour {_v(c)} is linear Y {y:.3f}: above {ALBEDO_Y_MAX} no pigment reflects (snow, titanium white: .80..0.90). '
                                 f'Lower it to a real bright', colour=_v(c)))
    if not rows:
        rows.append(_row('G_ALBEDO_SANITY', 'OK', claim.get('name', 'claim'), 1.0, 0, 'colours', True,
                         f'every dielectric colour sits inside linear Y {ALBEDO_Y_MIN}..{ALBEDO_Y_MAX}'))
    return rows


@gate('G_ALBEDO_CONTRAST', 'claim', 'pbr-ranges', 'the albedo range reaches a deep dark against the bright coat')
def albedo_contrast(claim):
    """brightest / darkest linear Y over every layer colour >= the family's contrast_min (lime: the measured reference is 22:1,
    a bright coat of 0.55 against a wet gap of 0.025; the fault read 2..3:1). Other families' bars are adopted"""
    bands, _ = fam(claim)
    ys = [(y, _name(l)) for l in _layers(claim) for y in _ys(l)]
    if len(ys) < 2:
        return [_row('G_ALBEDO_CONTRAST', 'NO_COLOR_PAIR', claim.get('name', 'claim'), len(ys), 2, 'colours', False, 'two colours are needed for a range')]
    hi = max(ys)
    lo = min(ys)
    ratio = hi[0] / max(lo[0], 1e-4)
    bar = bands['contrast_min']
    return [_row('G_ALBEDO_CONTRAST', 'OK' if ratio >= bar else 'FLAT_CONTRAST', claim.get('name', 'claim'), ratio,
                 bar, 'ratio', ratio >= bar,
                 f'brightest {hi[0]:.3f} ({hi[1]}) against darkest {lo[0]:.4f} ({lo[1]}) = {ratio:.1f}:1 (bar {bar:g}:1 for {family(claim)}). '
                 f'Darken the deepest loss toward its real value (an exposed core or a shadowed gap reads linear Y 0.01..0.08) and keep the coat bright',
                 brightest=round(hi[0], 4), darkest=round(lo[0], 4))]


@gate('G_ROUGH_SPREAD', 'claim', 'pbr-ranges', 'roughness spans matte to burnished or wet')
def roughness_spread(claim):
    """max(layer rough) - min(layer rough) over the placed layers >= the family's rough_spread (the measured reference AOV reads
    0.44, the fault 0.14 = fondant). Also every layer's rough +- rvar/2 stays inside ROUGH_RANGE"""
    bands, _ = fam(claim)
    bar = bands['rough_spread']
    ls = [l for l in _layers(claim) if _n(l, 'coverage', 1.0) >= 0.05]
    roughs = [_n(l, 'rough', 0.6) for l in ls]
    if not roughs:
        return [_row('G_ROUGH_SPREAD', 'NO_LAYERS', claim.get('name', 'claim'), 0, 1, 'layers', False, 'a claim has layers')]
    spread = max(roughs) - min(roughs)
    rows = [_row('G_ROUGH_SPREAD', 'OK' if spread >= bar else 'ROUGHNESS_NARROW', claim.get('name', 'claim'), spread, bar, 'rough',
                 spread >= bar,
                 f'layer roughness {min(roughs):.2f}..{max(roughs):.2f} (spread {spread:.2f}, bar {bar:.2f} for {family(claim)}). Add a low '
                 f'(a burnished or wet surface: rough .38..0.52) and a high (a chalky or porous one: .95); the node default .5 persistence does not spread it')]
    for l, r in zip(ls, roughs):
        half = _n(l, 'rvar', 0.1) / 2.0
        if r - half < ROUGH_RANGE[0]:
            rows.append(_row('G_ROUGH_SPREAD', 'ROUGH_OUT_OF_RANGE', _name(l), r - half, ROUGH_RANGE[0], 'rough', False,
                             f'rough {r:.2f} - rvar/2 {half:.2f} = {r - half:.2f} under {ROUGH_RANGE[0]}: a wet glaze is still .20 or more; lower rvar', rough=r, rvar=_v(l.get('rvar'))))
        elif r + half > ROUGH_RANGE[1]:
            rows.append(_row('G_ROUGH_SPREAD', 'ROUGH_OUT_OF_RANGE', _name(l), r + half, ROUGH_RANGE[1], 'rough', False,
                             f'rough {r:.2f} + rvar/2 {half:.2f} = {r + half:.2f} over 1.0: the BSDF clamps it and half the variation is wasted; lower rvar',
                             rough=r, rvar=_v(l.get('rvar'))))
    return rows


@gate('G_DETAIL_PERSISTENCE', 'claim', 'nonstationary-detail', 'mineral noise carries octaves at persistence .65; streaks are not curtains')
def detail_persistence(claim):
    """families with a base_detail band (lime, stone, timber): the base coat's Detail inside it and persistence inside .60..0.70
    (the node default .5 with detail 1..3 truncates the spectrum). EVERY family: a stretched streak field (stretch >= 2 at size
    >= 0.05 m) needs STREAK_DETAIL_MIN octaves: detail 1 stretched 10x is a periodic curtain"""
    rows = []
    bands, _ = fam(claim)
    b = _base(claim)
    band = bands.get('base_detail')
    if band and _kind(b) == 'noise':
        d, p = _detail(b), _persistence(b)
        # 29 Dec: a base coat's octaves stop at the view's pixel Nyquist (lesson pixel-sampling): octave k of a noise of
        # size s sits at 1/s x 2^k; a fine-pitched base (a 25 cm wash patch) cannot carry octave 6 (256/m > 137/m) without
        # aliasing, so its bar is min(band[0], floor(log2(NYQUIST x s))) and the row says so
        nyq_bar = min(band[0], int(math.floor(math.log2(max(1e-9, nyquist_per_m(REFERENCE_PITCH_M) * _size(b))))))
        ok = nyq_bar <= d <= band[1]
        code = 'OK' if ok else 'DETAIL_TOO_LOW' if d < nyq_bar else 'DETAIL_TOO_HIGH'
        bar = nyq_bar if d < nyq_bar else band[1]
        rows.append(_row('G_DETAIL_PERSISTENCE', code, _name(b), d, bar, 'octaves', ok,
                         f'base detail {d}; a {family(claim)} base coat wants {band[0]}..{band[1]}'
                         + ('' if nyq_bar >= band[0] else
                            f', but a {_size(b):.2f} m base field stops at octave {nyq_bar} (pixel Nyquist {nyquist_per_m(REFERENCE_PITCH_M):.0f}/m):'
                            ' octaves above it alias')
                         + ' (cost units rise with it: that is the price)', size_m=_size(b), nyquist_bar=nyq_bar))
        ok = PERSISTENCE_MIN <= p <= PERSISTENCE_MAX
        code = 'OK' if ok else 'PERSISTENCE_LOW' if p < PERSISTENCE_MIN else 'PERSISTENCE_HIGH'
        bar = PERSISTENCE_MIN if p < PERSISTENCE_MIN else PERSISTENCE_MAX
        rows.append(_row('G_DETAIL_PERSISTENCE', code, _name(b), p, bar, 'persistence', ok,
                         f'noise roughness (persistence) {p:.2f}; the node default is .5, a mineral base coat wants .62..{PERSISTENCE_MAX} (set the field\'s rough)'))
    for l in _layers(claim):
        if _kind(l) != 'noise':
            continue
        st, size = max(_stretch(l)), _size(l)
        if st >= STREAK_STRETCH_MIN and size >= STREAK_SIZE_MIN_M and _detail(l) < STREAK_DETAIL_MIN:
            rows.append(_row('G_DETAIL_PERSISTENCE', 'PERIODIC_CURTAINS', _name(l), _detail(l), STREAK_DETAIL_MIN, 'octaves', False,
                             f'a noise stretched {st:g}x at {size:.2f} m with detail {_detail(l)} is a periodic curtain; streak fields need detail '
                             f'>= {STREAK_DETAIL_MIN} at persistence .65 (runs and drips are 1D-nucleated and exponential, never a band on an axis)',
                             stretch=st, size_m=size))
    if not rows:
        rows.append(_skip('G_DETAIL_PERSISTENCE', claim.get('name', 'claim'),
                          f'family {family(claim)} records no base-coat band and the claim has no streak field: nothing to check'))
    return rows


def _joint_lattice(claim, l):
    """29 Dec: a cracks field is a mortar-joint lattice only when the face is masonry AND a blocks layer shares its pitch
    (the lattice IS the cells' border). A 20 mm net on a daub wall is still a wrong crack."""
    if _kind(l) != 'cracks' or float(_v(_field(l).get('width'), 0.004)) < JOINT_LATTICE_MIN_M:
        return False
    bands, _ = fam(claim)
    if not bands.get('masonry'):
        return False
    return any(abs(_size(b) - _size(l)) <= 0.2 * _size(l) for b in _layers(claim) if _kind(b) == 'blocks')


@gate('G_CRACKS_SHAPE', 'claim', 'nonstationary-detail', 'cracks are warped, gated and open-ended, never a net')
def cracks_shape(claim):
    """every cracks layer: line width <= CRACK_WIDTH_MAX_M; coverage <= CRACK_COVERAGE_MAX and gated (a cause with bias
    >= CRACK_GATE_BIAS_MIN, or a placement) so the lines terminate in open surface; the claim's warp >= WARP_MIN so the
    paths are jagged. The measured fault: an isotropic 0.32 m Voronoi net over a whole wall (chicken wire)"""
    rows = []
    warp = float(_v(claim.get('warp'), 0.0))
    for l in _layers(claim):
        if _kind(l) != 'cracks':
            continue
        width = float(_v(_field(l).get('width'), 0.004))
        if _joint_lattice(claim, l):                      # 29 Dec: a mortar-joint lattice, not a crack: judged by G_STONE_MASONRY
            rows.append(_row('G_CRACKS_SHAPE', 'OK', _name(l), width * 1000, JOINT_LATTICE_MIN_M * 1000, 'mm', True,
                             f'a joint lattice {width * 1000:.0f} mm wide (>= {JOINT_LATTICE_MIN_M * 1000:.0f} mm): the hairline rules do not apply, G_STONE_MASONRY judges it'))
            continue
        ok = width <= CRACK_WIDTH_MAX_M
        rows.append(_row('G_CRACKS_SHAPE', 'OK' if ok else 'CRACK_TOO_WIDE', _name(l), width * 1000, CRACK_WIDTH_MAX_M * 1000, 'mm', ok,
                         f'crack width {width * 1000:.1f} mm; hairlines are 2..{CRACK_WIDTH_MAX_M * 1000:g} mm (drying checks 3..10 mm)'))
        cov = _n(l, 'coverage', 1.0)
        gated = ((_v(l.get('bias'), 0.0) or 0.0) >= CRACK_GATE_BIAS_MIN and l.get('cause', 'none') != 'none') or 'placement' in l
        ok = cov <= CRACK_COVERAGE_MAX and gated
        rows.append(_row('G_CRACKS_SHAPE', 'OK' if ok else 'CRACK_NET', _name(l), cov, CRACK_COVERAGE_MAX, 'coverage', ok,
                         f'cracks cover {cov:.2f} of the surface{" and are gated" if gated else " with no gate"}; 78 percent of a real surface has no '
                         f'net: coverage <= {CRACK_COVERAGE_MAX} and a cause at bias >= {CRACK_GATE_BIAS_MIN} (or a placement) so lines end'))
        ok = warp >= WARP_MIN
        rows.append(_row('G_CRACKS_SHAPE', 'OK' if ok else 'CRACKS_UNWARPED', _name(l), warp, WARP_MIN, 'warp', ok,
                         f'claim warp {warp:.2f}; under {WARP_MIN} the Voronoi edges are straight polygons. Warp the coordinate (about 0.09 m of vector '
                         f'noise) before the cracks field'))
    if not rows:
        rows.append(_skip('G_CRACKS_SHAPE', claim.get('name', 'claim'), 'no cracks layer'))
    return rows


@gate('G_CAUSALITY_FRAME', 'claim', 'wall-local-frames', 'height-band weathering is written in the part\'s own frame')
def causality_frame(claim):
    """no layer uses cause 'low' (a WORLD z band) and no placement uses a world axis: any part above or below the band (an upper
    storey, a stilt, a footing on a slope) never weathers. Height bands are cause 'walllow' and placement axis 'wallz' (the
    attributes wall_z / wall_h). The measured fault: an upper storey whose surface starts a metre above every band, with stripes"""
    world_cause = [_name(l) for l in _layers(claim) if l.get('cause') == 'low']
    world_place = [_name(l) for l in _layers(claim) if (l.get('placement') or {}).get('axis') in WORLD_AXES]
    n = len(world_cause) + len(world_place)
    return [_row('G_CAUSALITY_FRAME', 'OK' if n == 0 else 'WORLD_Z_BAND', claim.get('name', 'claim'), n, 0, 'layers', n == 0,
                 f'{len(world_cause)} layer(s) on cause low (world z): {world_cause}; {len(world_place)} placement(s) on a world axis: {world_place}. '
                 f'Rewrite each band as cause walllow / placement wallz (metres above the part\'s own base, the attribute wall_z)',
                 world_cause=world_cause, world_placement=world_place)]


@gate('G_CAUSE_REACH', 'claim+scene', 'wall-local-frames', 'every height band actually lands on the parts that wear it')
def cause_reach(claim, scene=None):
    """with the scene's parts ({'walls': [{'name', 'base_z' (world m), 'height' (m)}]}), the share of each height band that lies on
    the part in the band's own frame: a world band (low / a world axis) is read against [base_z, base_z + height], a part-local
    band (walllow / wallz) against [0, height]. Share 0 = the layer never fires on that part. No scene: one row, not measured"""
    bands = []
    for l in _layers(claim):
        c = l.get('cause', 'none')
        if c in ('low', 'walllow') and l.get('cause_lo') is not None and l.get('cause_hi') is not None:
            bands.append((_name(l), c == 'walllow', float(_v(l['cause_lo'])), float(_v(l['cause_hi']))))
        p = l.get('placement')
        if p and p.get('lo') is not None and p.get('hi') is not None:
            bands.append((_name(l), p.get('axis') == 'wallz', float(_v(p['lo'])), float(_v(p['hi']))))
    if not bands:
        return [_skip('G_CAUSE_REACH', claim.get('name', 'claim'), 'no height band in this claim')]
    walls = (scene or {}).get('walls') or []
    if not walls:
        return [_row('G_CAUSE_REACH', 'NO_SCENE', claim.get('name', 'claim'), 0.0, 0.0, 'share', True,
                     'no parts given: the bands were not read against a part above or below them (pass scene={"walls": [...]})')]
    rows = []
    for name, local, lo, hi in bands:
        shares = []
        for w in walls:
            z0 = 0.0 if local else float(_v(w.get('base_z'), 0.0))
            z1 = z0 + float(_v(w.get('height'), 0.0))
            shares.append(max(0.0, min(hi, z1) - max(lo, z0)) / max(hi - lo, 1e-6))
        s = min(shares)
        rows.append(_row('G_CAUSE_REACH', 'OK' if s > 0 else 'CAUSE_BLIND', name, s, 0.0, 'share', s > 0,
                         f'band {lo:.2f}..{hi:.2f} m {"above the part base" if local else "world z"} lands on {s * 100:.0f} percent of its worst part '
                         f'({", ".join(str(w.get("name", "?")) + f" base {_v(w.get("base_z"), 0):.1f}" for w in walls)}); 0 means the layer never fires there. '
                         f'Use the part-local frame (walllow / wallz, the attribute wall_z)',
                         band=[lo, hi], local=local, shares=[round(x, 3) for x in shares]))
    return rows


# ================================================================================ claim gates: family rules (skipped, never failed, for other families)
@gate('G_LIME_LUMA', 'claim', 'pbr-ranges', 'a lime-family base coat is as bright as slaked lime')
def lime_luma(claim):
    """families with a lime_y band: the base coat's colour pair has a mean LINEAR luminance inside it. The measured fault: a blanket
    x0.84 darkening put a lime coat at 0.29 and the stains could only read 2..3:1 against it"""
    bands, _ = fam(claim)
    band = bands.get('lime_y')
    if not band:
        return [_skip('G_LIME_LUMA', claim.get('name', 'claim'), f'family {family(claim)} records no base-coat brightness band: not applicable')]
    b = _base(claim)
    ys = _ys(b)
    if len(ys) < 2:
        return [_row('G_LIME_LUMA', 'NO_COLOR_PAIR', _name(b), len(ys), 2, 'colours', False, 'a base coat carries a colour pair [lo, hi]')]
    y = sum(ys) / len(ys)
    code, bar = ('OK', band[0]) if band[0] <= y <= band[1] else ('LIME_DARK', band[0]) if y < band[0] else ('LIME_BRIGHT', band[1])
    return [_row('G_LIME_LUMA', code, _name(b), y, bar, 'Y', code == 'OK',
                 f'linear Y {ys[0]:.3f}..{ys[1]:.3f}, mean {y:.3f}; the {family(claim)} base coat band is {band[0]}..{band[1]} (sRGB about '
                 f'#b0a898..#cbc4b4). Remove any blanket darkening; stains must contrast against a bright coat, not the coat dim',
                 y_lo=round(ys[0], 4), y_hi=round(ys[1], 4), colors=[_v(c) for c in b.get('color', [])])]


@gate('G_SHEEN_COAT', 'claim', 'pbr-ranges', 'chalky sheen on porous minerals, a wet coat on damp (any family)')
def sheen_coat(claim):
    """porous families: sheen weight >= sheen band[0] at sheen roughness >= band[1] (retroreflection kills the plastic Lambertian
    roll-off; the measured pair .25 / .85). EVERY family: a damp/biofilm layer carries a coat >= DAMP_COAT_MIN at rough <= DAMP_ROUGH_MAX,
    and the claim's coat roughness <= COAT_ROUGH_MAX. The measured fault: no sheen, a damp layer with no coat, fondant at .84"""
    rows = []
    bands, _ = fam(claim)
    sb = bands.get('sheen')
    if bands.get('porous') and sb:
        sh, shr = float(_v(claim.get('sheen'), 0.0)), float(_v(claim.get('sheen_rough'), 0.85))
        rows.append(_row('G_SHEEN_COAT', 'OK' if sh >= sb[0] else 'NO_SHEEN', claim.get('name', 'claim'), sh, sb[0], 'weight',
                         sh >= sb[0], f'sheen weight {sh:.2f}; a porous {family(claim)} surface wants .25 (bar {sb[0]}) on the Principled BSDF'))
        rows.append(_row('G_SHEEN_COAT', 'OK' if shr >= sb[1] else 'SHEEN_TOO_SMOOTH', claim.get('name', 'claim'), shr,
                         sb[1], 'roughness', shr >= sb[1],
                         f'sheen roughness {shr:.2f}; under {sb[1]} it is a satin sheen, not dust (the measured pair: .85)'))
    cr = float(_v(claim.get('coat_rough'), 0.08))
    for l in _layers(claim):
        if not any(w in _name(l).lower() for w in DAMP_WORDS):
            continue
        coat, rough = _n(l, 'coat', 0.0), _n(l, 'rough', 0.6)
        rows.append(_row('G_SHEEN_COAT', 'OK' if coat >= DAMP_COAT_MIN else 'DAMP_WITHOUT_COAT', _name(l), coat, DAMP_COAT_MIN, 'weight',
                         coat >= DAMP_COAT_MIN, f'a damp layer with coat {coat:.2f} is only dark paint; a wet film needs coat .25..0.35 (bar {DAMP_COAT_MIN})'))
        if coat >= DAMP_COAT_MIN:
            rows.append(_row('G_SHEEN_COAT', 'OK' if rough <= DAMP_ROUGH_MAX else 'DAMP_NOT_GLAZED', _name(l), rough, DAMP_ROUGH_MAX,
                             'roughness', rough <= DAMP_ROUGH_MAX, f'a damp film at roughness {rough:.2f}; a glaze is .38..{DAMP_ROUGH_MAX}'))
    if any(_n(l, 'coat', 0.0) >= DAMP_COAT_MIN for l in _layers(claim)):
        rows.append(_row('G_SHEEN_COAT', 'OK' if cr <= COAT_ROUGH_MAX else 'COAT_TOO_ROUGH', claim.get('name', 'claim'), cr, COAT_ROUGH_MAX,
                         'roughness', cr <= COAT_ROUGH_MAX, f'coat roughness {cr:.2f}; a water film is .08..{COAT_ROUGH_MAX} (the measured value: .35)'))
    if not rows:
        rows.append(_skip('G_SHEEN_COAT', claim.get('name', 'claim'),
                          f'family {family(claim)} is not porous and no layer is damp: no sheen or coat rule applies'))
    return rows


@gate('G_STONE_MASONRY', 'claim', 'nonstationary-detail', 'a masonry family is blocks with recessed mortar and per-block value')
def stone_masonry(claim):
    """families with masonry=True: a pattern layer (bricks or cells) with relief <= MORTAR_RECESS_MIN_MM and a joint inside MORTAR_JOINT_M
    (0.07 x the bricks size); the face layer carries rvar >= BLOCK_VALUE_VAR_MIN (or the claim vary >= BLOCK_VARY_MIN) and detail >=
    STONE_FACE_DETAIL_MIN. The measured fault: 0.30 m Perlin at detail 3 = flat two-tone camouflage, no joints"""
    bands, _ = fam(claim)
    if not bands.get('masonry'):
        return [_skip('G_STONE_MASONRY', claim.get('name', 'claim'), f'family {family(claim)} is not masonry: not applicable')]
    rows = []
    pat = [l for l in _layers(claim) if _kind(l) in ('bricks', 'cells', 'blocks', 'cracks')]
    if not pat:
        rows.append(_row('G_STONE_MASONRY', 'NO_MORTAR_JOINTS', claim.get('name', 'claim'), 0.0, 1, 'layers', False,
                         'no blocks layer: a masonry face is coursed blocks (a bricks field, size = course height .19..0.22 m) with mortar joints, not Perlin blobs'))
    for l in pat:
        if _kind(l) == 'blocks':                 # the per-block value layer: faces sit +-2 mm out of plane, it carries no joints
            rows.append(_row('G_STONE_MASONRY', 'OK', _name(l), 1, 1, 'layers', True,
                             'a blocks layer: a random value per stone on the mortar lattice, faces +-2 mm out of plane', kind='blocks'))
            continue
        relief, joint = _n(l, 'relief', 0.0), (lip_width_m(l) or 0.0)
        ok = relief <= MORTAR_RECESS_MIN_MM
        rows.append(_row('G_STONE_MASONRY', 'OK' if ok else 'MORTAR_NOT_RECESSED', _name(l), relief, MORTAR_RECESS_MIN_MM, 'mm', ok,
                         f'mortar relief {relief:g} mm; joints sit {MORTAR_RECESS_MIN_MM:g}..-12 mm under the face (stones 0..+8 mm)', kind=_kind(l)))
        if _kind(l) == 'bricks':
            ok = MORTAR_JOINT_M[0] <= joint <= MORTAR_JOINT_M[1]
            bar = MORTAR_JOINT_M[0] if joint < MORTAR_JOINT_M[0] else MORTAR_JOINT_M[1]
            rows.append(_row('G_STONE_MASONRY', 'OK' if ok else 'JOINT_WIDTH', _name(l), joint * 1000, bar * 1000, 'mm', ok,
                             f'joint {joint * 1000:.0f} mm = 0.07 x size {_size(l):.2f} m; real joints are {MORTAR_JOINT_M[0] * 1000:.0f}..{MORTAR_JOINT_M[1] * 1000:.0f} mm'))
        if _kind(l) == 'cracks':                       # 29 Dec: an irregular rubble lattice: the joint IS the cracks width
            w = float(_v(l['field'].get('width'), 0.0))
            ok = MORTAR_JOINT_M[0] <= w <= MORTAR_JOINT_M[1]
            bar = MORTAR_JOINT_M[0] if w < MORTAR_JOINT_M[0] else MORTAR_JOINT_M[1]
            rows.append(_row('G_STONE_MASONRY', 'OK' if ok else 'JOINT_WIDTH', _name(l), w * 1000, bar * 1000, 'mm', ok,
                             f'rubble joint {w * 1000:.0f} mm wide on a {_size(l):.2f} m Voronoi lattice; real joints are {MORTAR_JOINT_M[0] * 1000:.0f}..{MORTAR_JOINT_M[1] * 1000:.0f} mm'))
    b = _base(claim)
    rvar, vary = _n(b, 'rvar', 0.1), float(_v(claim.get('vary'), 0.0))
    blocks = [l for l in _layers(claim) if _kind(l) == 'blocks']        # a blocks layer IS the per-block value (29 Dec)
    ok = bool(blocks) or rvar >= BLOCK_VALUE_VAR_MIN or vary >= BLOCK_VARY_MIN
    if blocks:
        rvar = max(rvar, _n(blocks[0], 'rvar', BLOCK_VALUE_VAR_MIN))
    rows.append(_row('G_STONE_MASONRY', 'OK' if ok else 'NO_BLOCK_VARIATION', _name(b), max(rvar, vary), BLOCK_VALUE_VAR_MIN, 'rvar', ok,
                     f'face rvar {rvar:.2f}, claim vary {vary:.2f}; every block shifts in value ((cell colour - .5) x 0.18, std ~0.08) and tilts '
                     f'((cell colour - .5) x 0.08 m across the block) so low sun catches each differently'))
    d = _detail(b)
    ok = d >= STONE_FACE_DETAIL_MIN
    rows.append(_row('G_STONE_MASONRY', 'OK' if ok else 'FACE_CAMO', _name(b), d, STONE_FACE_DETAIL_MIN, 'octaves', ok,
                     f'face detail {d}; under {STONE_FACE_DETAIL_MIN} the face is two-tone camouflage. Warp the coordinate (0.035 m) and scale it '
                     f'anisotropically (2.8, 2.8, 5.2) for bedded courses ~35 cm x 19 cm'))
    return rows


# ================================================================================ shader gates (a compiled material's normal chain)
@gate('G_NORMAL_CHAIN', 'shader', 'normal-chain', 'meso Bump -> micro Bump -> one Principled BSDF')
def normal_chain(shader):
    """shader = {'principled_count': 1, 'bsdf_normal_from': <index of the Bump feeding the BSDF>, 'bumps': [...], 'view': {...}} with
    each bump {'distance_m', 'strength', 'height_source': 'layers' | 'micro', 'normal_from': <index | None>, 'frequencies_per_m':
    [...], 'detail': [...], 'persistence': [...]}; describe_material(mat) writes it in Blender. Rules: at least BUMP_NODES_MIN bumps
    (one summed height cannot carry grain on a tilted cliff); the meso bump's Distance is 0.001 m at Strength 1 (heights in mm); the
    micro bump takes the meso's NORMAL (Distance .0015 m, Strength .45); the BSDF's normal is the LAST bump; one BSDF"""
    bumps = shader.get('bumps') or []
    rows = []
    ok = len(bumps) >= BUMP_NODES_MIN
    rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'SINGLE_BUMP', shader.get('name', 'material'), len(bumps), BUMP_NODES_MIN, 'bumps', ok,
                     f'{len(bumps)} Bump node(s): a single summed height blends a plateau at every mask edge and cannot put grain on a tilted cliff. '
                     f'Chain meso (the layer heights) -> micro (the band-limited octaves) through the Normal input'))
    if not bumps:
        return rows
    meso = [i for i, b in enumerate(bumps) if b.get('height_source', 'layers') == 'layers']
    micro = [i for i, b in enumerate(bumps) if b.get('height_source') == 'micro']
    if meso:
        m = bumps[meso[0]]
        dist, st = float(m.get('distance_m', 0.0)), float(m.get('strength', 1.0))
        ok = abs(dist - BUMP_MESO_DISTANCE_M) <= 1e-6 or abs(dist - 1.0) <= 1e-6
        rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'MESO_UNITS', 'meso', dist, BUMP_MESO_DISTANCE_M, 'm', ok,
                         f'meso Distance {dist:g} m at strength {st:g}: layer heights are in mm, so Distance is .001 m (or heights in m and Distance 1). '
                         f'Any other pairing divides the millimetres again (sub-degree normals)'))
        ok = abs(st - BUMP_MESO_STRENGTH) <= 1e-6
        rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'MESO_STRENGTH', 'meso', st, BUMP_MESO_STRENGTH, 'strength', ok,
                         f'meso strength {st:g}; the relief numbers are physical millimetres, so the meso strength is 1.0'))
    if micro:
        mi = bumps[micro[0]]
        linked = mi.get('normal_from') in meso
        rows.append(_row('G_NORMAL_CHAIN', 'OK' if linked else 'CHAIN_BROKEN', 'micro', 1 if linked else 0, 1, 'linked', linked,
                         'the micro Bump\'s Normal input is not linked to the meso Bump: two bumps side by side still sum heights. Link meso.Normal -> micro.Normal'))
        dist, st = float(mi.get('distance_m', 0.0)), float(mi.get('strength', 0.0))
        ok = abs(dist - BUMP_MICRO_DISTANCE_M) <= BUMP_MICRO_DISTANCE_TOL_M
        rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'MICRO_DISTANCE', 'micro', dist, BUMP_MICRO_DISTANCE_M, 'm', ok,
                         f'micro Distance {dist:g} m; the grain budget is .0015 m (1.5 mm peak to peak: grit)'))
        ok = abs(st - BUMP_MICRO_STRENGTH) <= BUMP_MICRO_STRENGTH_TOL
        rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'MICRO_STRENGTH', 'micro', st, BUMP_MICRO_STRENGTH, 'strength', ok,
                         f'micro strength {st:g}; .45 (bar +- {BUMP_MICRO_STRENGTH_TOL}) keeps grain a modulation of the meso normal, not noise'))
    else:
        rows.append(_row('G_NORMAL_CHAIN', 'NO_MICRO_BUMP', 'micro', 0, 1, 'bumps', False,
                         'no Bump carries the band-limited micro octaves: the meso heights alone read smooth'))
    last = len(bumps) - 1
    ok = shader.get('bsdf_normal_from') == last
    rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'BSDF_NOT_CHAINED', 'bsdf', 1 if ok else 0, 1, 'linked', ok,
                     f'the Principled normal comes from bump {shader.get("bsdf_normal_from")}, not the last of the chain ({last})'))
    n = int(shader.get('principled_count', 1))
    ok = n == PRINCIPLED_PER_MATERIAL
    rows.append(_row('G_NORMAL_CHAIN', 'OK' if ok else 'TWO_BSDF', 'material', n, PRINCIPLED_PER_MATERIAL, 'bsdf', ok,
                     f'{n} Principled BSDFs; a material is one BSDF with every layer blended ahead of it'))
    return rows


@gate('G_MICRO_BAND', 'shader', 'pixel-sampling', 'micro octaves sit under the pixel Nyquist of the view')
def micro_band(shader):
    """the micro Bump's octaves against the view (shader['view'] = {'width_m', 'pixels'}, default the 960 px / 3.5 m close view:
    pixel 3.65 mm, Nyquist 137/m): every frequency <= MICRO_NYQUIST_FACTOR x Nyquist (260/m was aliased white noise that OIDN
    erased) and >= MICRO_FREQ_MIN_PER_M; at least MICRO_OCTAVES_MIN octaves (45/m + 110/m), each detail >= MICRO_DETAIL_MIN at
    persistence .60..0.70"""
    view = shader.get('view') or dict(width_m=QA_VIEW_WIDTH_M, pixels=QA_VIEW_PIXELS)
    px = pixel_pitch(width_m=view.get('width_m'), pixels=view.get('pixels'))
    nyq = nyquist_per_m(px)
    rows = [_row('G_MICRO_BAND', 'OK', 'view', nyq, MICRO_NYQUIST_FACTOR * nyq, '1/m', True,
                 f'pixel {px * 1000:.2f} mm -> Nyquist {nyq:.0f}/m; micro octaves stay under {MICRO_NYQUIST_FACTOR * nyq:.0f}/m', pixel_mm=round(px * 1000, 3))]
    micro = [b for b in shader.get('bumps') or [] if b.get('height_source') == 'micro']
    if not micro:
        rows.append(_row('G_MICRO_BAND', 'NO_MICRO_BUMP', 'micro', 0, 1, 'bumps', False, 'no micro Bump: no grain survives'))
        return rows
    freqs = [float(f) for f in micro[0].get('frequencies_per_m') or []]
    det = [int(d) for d in micro[0].get('detail') or []]
    per = [float(p) for p in micro[0].get('persistence') or []]
    if not freqs:
        rows.append(_row('G_MICRO_BAND', 'NO_FREQUENCIES', 'micro', 0, 1, 'octaves', False,
                         'the micro Bump declares no frequencies_per_m (describe_material reads the TexNoise Scale nodes under it)'))
    for i, f in enumerate(freqs):
        if f > MICRO_NYQUIST_FACTOR * nyq:
            rows.append(_row('G_MICRO_BAND', 'ABOVE_NYQUIST', f'micro octave {i}', f, MICRO_NYQUIST_FACTOR * nyq, '1/m', False,
                             f'{f:.0f}/m (wavelength {1000 / f:.1f} mm) is above the {nyq:.0f}/m Nyquist of a {px * 1000:.1f} mm pixel: aliased white noise '
                             f'per pixel, which the denoiser wipes. Drop to 45/m + 110/m (22 mm + 9 mm grit resolves over 2..6 pixels)'))
        if f < MICRO_FREQ_MIN_PER_M:
            rows.append(_row('G_MICRO_BAND', 'MICRO_TOO_COARSE', f'micro octave {i}', f, MICRO_FREQ_MIN_PER_M, '1/m', False,
                             f'{f:.0f}/m is a meso colour wave, not grain; micro octaves start at {MICRO_FREQ_MIN_PER_M:.0f}/m'))
    ok = len([f for f in freqs if MICRO_FREQ_MIN_PER_M <= f <= MICRO_NYQUIST_FACTOR * nyq]) >= MICRO_OCTAVES_MIN
    rows.append(_row('G_MICRO_BAND', 'OK' if ok else 'MICRO_TOO_FEW', 'micro', len(freqs), MICRO_OCTAVES_MIN, 'octaves', ok,
                     f'{len(freqs)} micro octave(s) {freqs}; two bands (45/m detail 5, 110/m detail 3) give the 9 mm and 22 mm grit the denoiser preserves'))
    for i, d in enumerate(det):
        ok = d >= MICRO_DETAIL_MIN
        rows.append(_row('G_MICRO_BAND', 'OK' if ok else 'MICRO_DETAIL', f'micro octave {i}', d, MICRO_DETAIL_MIN, 'octaves', ok,
                         f'micro detail {d}; under {MICRO_DETAIL_MIN} each band is a single sine'))
    for i, p in enumerate(per):
        ok = PERSISTENCE_MIN <= p <= PERSISTENCE_MAX
        code = 'OK' if ok else 'MICRO_PERSISTENCE_LOW' if p < PERSISTENCE_MIN else 'MICRO_PERSISTENCE_HIGH'
        rows.append(_row('G_MICRO_BAND', code, f'micro octave {i}', p, PERSISTENCE_MIN if p < PERSISTENCE_MIN else PERSISTENCE_MAX, 'persistence', ok,
                         f'micro persistence {p:.2f}; band-limited grain wants .60..{PERSISTENCE_MAX}'))
    return rows


def nyquist_per_m(pixel_m):
    """the highest spatial frequency a pixel of `pixel_m` metres can carry: 1 / (2 x pixel)"""
    return 1.0 / (2.0 * float(pixel_m))


def pixel_pitch(pixel_pitch_m=None, width_m=None, pixels=None):
    """m per px from pixel_pitch_m, or width_m / pixels; None when neither is given"""
    if pixel_pitch_m:
        return float(pixel_pitch_m)
    if width_m and pixels:
        return float(width_m) / float(pixels)
    return None


def pitch_rows(gid, item, pitch):
    """the pitch rule shared by the pitch-dependent image gates: the texture bands are defined at REFERENCE_PITCH_M and are not
    rescaled (no scaling law was measured), so a crop is read only within PITCH_TOLERANCE of it; without a pitch, refused"""
    if pitch is None:
        return [_row(gid, 'PITCH_UNKNOWN', item, 0.0, REFERENCE_PITCH_M * 1000, 'mm/px', False,
                     f'the texture bands are defined at {REFERENCE_PITCH_M * 1000:.1f} mm/px ({QA_VIEW_PIXELS} px across {QA_VIEW_WIDTH_M:g} m): '
                     f'give the crop\'s pixel_pitch_m, or width_m and pixels')]
    dev = pitch / REFERENCE_PITCH_M - 1.0
    ok = abs(dev) <= PITCH_TOLERANCE
    return [_row(gid, 'OK' if ok else 'WRONG_PITCH', item, pitch * 1000, REFERENCE_PITCH_M * 1000, 'mm/px', ok,
                 f'measured at {pitch * 1000:.1f} mm/px ({dev * 100:+.0f} percent); the texture bands are defined at {REFERENCE_PITCH_M * 1000:.1f} mm/px '
                 f'and are not rescaled: render the crop at the reference pitch, or record a band for this pitch')]


# ================================================================================ scene gates (role words: wall, window, door, panel, member)
def _objects(scene, role):
    return [o for o in (scene or {}).get('objects') or [] if o.get('role') == role]


@gate('G_FACE_BUDGET', 'scene', 'geometry-vs-shader', 'a wall\'s evaluated faces per square metre buy silhouette, not coplanar members')
def face_budget(scene):
    """every wall object: evaluated faces / area_m2 < WALL_FACE_DENSITY_MAX. A wall without area_m2 is refused (NO_AREA): the budget is
    per area. The measured fault: 7.3 M faces over about 18 m² (Subsurf 3 after Bevel on coplanar members) with straight silhouettes"""
    rows = []
    for o in _objects(scene, 'wall'):
        f = int(o.get('faces', 0))
        area = o.get('area_m2')
        if not area:
            rows.append(_row('G_FACE_BUDGET', 'NO_AREA', o.get('name', 'wall'), f, WALL_FACE_DENSITY_MAX, 'faces/m²', False,
                             f'{f:,} faces but no area_m2: the face budget is read per square metre of wall (height x length); give area_m2'))
            continue
        d = f / float(area)
        ok = d < WALL_FACE_DENSITY_MAX
        rows.append(_row('G_FACE_BUDGET', 'OK' if ok else 'FACES_OVER_BUDGET', o.get('name', 'wall'), d, WALL_FACE_DENSITY_MAX, 'faces/m²', ok,
                         f'{f:,} faces over {float(area):.1f} m² = {d:,.0f} faces/m² (bar < {WALL_FACE_DENSITY_MAX:,}): Subsurf 3 after Bevel on coplanar '
                         f'members is a 64x multiplier that moves no silhouette. Members at Subsurf 1 (or 0 with a 3-segment bevel .012 m), '
                         f'spend the budget on displacement', faces=f, area_m2=float(area)))
    if not rows:
        rows.append(_skip('G_FACE_BUDGET', 'scene', 'no object of role wall in the scene: not applicable'))
    return rows


@gate('G_WINDOW_DETAIL', 'scene', 'geometry-vs-shader', 'openings are modelled and recessed into the wall')
def window_detail(scene):
    """windows: faces >= WINDOW_FACES_MIN (boards, ledges, hinge straps, pegs); doors >= DOOR_FACES_MIN; every opening's assembly
    recessed >= REVEAL_RECESS_MIN_M into the wall so the reveal casts a shadow wedge. The measured fault: 16 cubes (96 faces) flush on the plane"""
    rows = []
    for role, bar in (('window', WINDOW_FACES_MIN), ('door', DOOR_FACES_MIN)):
        for o in _objects(scene, role):
            f = int(o.get('faces', 0))
            ok = f >= bar
            rows.append(_row('G_WINDOW_DETAIL', 'OK' if ok else 'OPENING_TOO_SIMPLE', o.get('name', role), f, bar, 'faces', ok,
                             f'{f} faces (bar >= {bar}): a shutter is 5..7 boards with 3..5 mm V-gaps, two ledges, hinge straps and pegs; '
                             f'glazed: a recessed dark pane (rough .08) with an interior box behind, never a flat opaque plane'))
            r = float(o.get('reveal_recess_m', 0.0))
            ok = r >= REVEAL_RECESS_MIN_M
            rows.append(_row('G_WINDOW_DETAIL', 'OK' if ok else 'FLUSH_OPENING', o.get('name', role), r, REVEAL_RECESS_MIN_M, 'm', ok,
                             f'reveal recess {r * 100:.0f} cm (bar >= {REVEAL_RECESS_MIN_M * 100:.0f} cm): an opening set INTO the wall casts the '
                             f'occlusion wedge; flush on the outer plane it reads stuck-on'))
    if not rows:
        rows.append(_skip('G_WINDOW_DETAIL', 'scene', 'no window or door object in the scene: not applicable'))
    return rows


@gate('G_PANEL_DISPLACEMENT', 'scene', 'geometry-vs-shader', 'material damage displaces the panel mesh')
def panel_displacement(scene):
    """panels (a wall's skin: plaster, render, cladding) whose material claims losses: p5..p95 of the normal displacement >= PANEL_DISPLACEMENT_MIN_MM.
    The measured fault: a 31,248-face mesh at 12 mm quads that could carry the losses, reading 0.0 mm because they only wrote a Bump socket"""
    rows = []
    for o in _objects(scene, 'panel'):
        d = float(o.get('disp_p5_p95_mm', 0.0))
        ok = d >= PANEL_DISPLACEMENT_MIN_MM
        rows.append(_row('G_PANEL_DISPLACEMENT', 'OK' if ok else 'NO_DISPLACEMENT', o.get('name', 'panel'), d, PANEL_DISPLACEMENT_MIN_MM, 'mm', ok,
                         f'p5..p95 displacement {d:.1f} mm (bar >= {PANEL_DISPLACEMENT_MIN_MM:g}): a mesh at about 12 mm quads carries the losses '
                         f'(-8..-22 mm inside the loss masks, -5 mm within 15 mm of the frame) as Set Position along the normal or a Displace, never only a Bump'))
    if not rows:
        rows.append(_skip('G_PANEL_DISPLACEMENT', 'scene', 'no object of role panel in the scene: not applicable'))
    return rows


@gate('G_MEMBER_SILHOUETTE', 'scene', 'geometry-vs-shader', 'a hewn member\'s edges bow, twist and carry tool facets')
def member_silhouette(scene):
    """members (beams, posts, rails): when the member's family records a silhouette band (timber: 2..6 mm RMS of the outer edge
    vertices off their best-fit line) the reading must sit inside it; a family without a band (a straight metal member) gets the
    measurement and no finding. The measured fault: 0.0 mm, a Euclidean line over hundreds of pixels on hewn oak"""
    rows = []
    for o in _objects(scene, 'member'):
        r = float(o.get('silhouette_rms_mm', 0.0))
        f = str(o.get('family', 'generic')).lower()
        bands = FAMILIES.get(f, FAMILIES['generic'])
        band = bands.get('silhouette_rms_mm')
        if not band:
            rows.append(_row('G_MEMBER_SILHOUETTE', 'NO_BAND', o.get('name', 'member'), r, 0.0, 'mm', True,
                             f'edge straightness residual {r:.1f} mm; family {f} records no silhouette band (a straight member is straight), measured only'))
            continue
        lo, hi = band
        ok = lo <= r <= hi
        code = 'OK' if ok else 'MEMBER_RAZOR' if r < lo else 'MEMBER_WOBBLY'
        rows.append(_row('G_MEMBER_SILHOUETTE', code, o.get('name', 'member'), r, lo if r < lo else hi, 'mm', ok,
                         f'edge straightness residual {r:.1f} mm (band {lo:g}..{hi:g} mm for {f}): displace along the normal '
                         f'3..7 mm of bow and twist (noise 0.6/m) plus 4..6 mm tool facets along the member, and vary the bevel width 4..18 mm along it',
                         rms_mm=r))
    if not rows:
        rows.append(_skip('G_MEMBER_SILHOUETTE', 'scene', 'no object of role member in the scene: not applicable'))
    return rows


@gate('G_SUBSURF', 'scene', 'geometry-vs-shader', 'no Subsurf on a coplanar member')
def subsurf(scene):
    """members: Subsurf level <= SUBSURF_MAX_COPLANAR unless the member carries a displacement. The measured fault: level 3 on every beam"""
    rows = []
    for o in _objects(scene, 'member'):
        lvl = int(o.get('subsurf_level', 0))
        ok = lvl <= SUBSURF_MAX_COPLANAR or bool(o.get('has_displace'))
        rows.append(_row('G_SUBSURF', 'OK' if ok else 'COPLANAR_SUBSURF', o.get('name', 'member'), lvl, SUBSURF_MAX_COPLANAR, 'level', ok,
                         f'Subsurf level {lvl} on a member with{"out" if not o.get("has_displace") else ""} displacement: 4^level faces over a flat box. '
                         f'Level {SUBSURF_MAX_COPLANAR}, or level 0 with a 3-segment Bevel (.012 m) and a Displace', level=lvl))
    if not rows:
        rows.append(_skip('G_SUBSURF', 'scene', 'no object of role member in the scene: not applicable'))
    return rows


@gate('G_WALL_FRAME', 'scene', 'wall-local-frames', 'every weathered part carries its own frame attributes')
def wall_frame(scene):
    """parts (walls) that wear a height-banded material carry the POINT attributes wall_z and wall_h (the frame group), else cause walllow
    and placement wallz read zero everywhere and the claim silently does nothing"""
    rows = []
    for w in (scene or {}).get('walls') or []:
        have = set(w.get('attrs') or [])
        miss = [a for a in WALL_FRAME_ATTRS if a not in have]
        ok = not miss
        rows.append(_row('G_WALL_FRAME', 'OK' if ok else 'NO_WALL_FRAME', w.get('name', 'wall'), len(WALL_FRAME_ATTRS) - len(miss),
                         len(WALL_FRAME_ATTRS), 'attrs', ok,
                         f'{w.get("name", "wall")} lacks {miss}: store wall_z = Position.z - the part\'s bounding-box min z, and wall_h, on its points '
                         f'before its material reads wall_z', attrs=sorted(have)))
    if not rows:
        rows.append(_skip('G_WALL_FRAME', 'scene', 'no walls in the scene: not applicable'))
    return rows


@gate('G_LIGHT_RIG', 'scene', 'lighting-ratio', 'raking sun, weak ambient, exposure down, QA at 128 spp')
def lighting(scene):
    """scene = {'sun': {'direction': unit vector TOWARD the sun (world), 'intensity'}, 'world_strength', 'exposure', 'hero_normal': unit
    vector of the hero surface, 'denoise': {'input_passes': bool, 'spp'}}. The sun's angle off the hero surface's plane (asin |N.L|) inside
    SUN_GRAZING_DEG: a face-on sun gives almost no shading delta from small normals, a raking one 4..6x; sun intensity, world strength and
    exposure in their bands; a material QA crop at >= QA_SPP_MIN with albedo + normal denoise passes"""
    rows = []
    sun = scene.get('sun') or {}
    n = scene.get('hero_normal') or scene.get('hero_wall_normal')
    d = sun.get('direction')
    if not any(k in scene for k in ('sun', 'world_strength', 'exposure', 'denoise')):
        return [_skip('G_LIGHT_RIG', 'scene', 'no light rig in the scene (no sun, world strength, exposure or denoise): not applicable')]
    if n and d:
        g = sun_grazing_deg(n, d)
        lo, hi = SUN_GRAZING_DEG
        ok = lo <= g <= hi
        code = 'OK' if ok else 'FACE_ON_SUN' if g < lo else 'TOO_GRAZING'
        rows.append(_row('G_LIGHT_RIG', code, 'sun', g, lo if g < lo else hi, 'deg', ok,
                         f'the sun sits {g:.1f} deg off the hero surface\'s plane (bar {lo:g}..{hi:g}: |N.L| {math.sin(math.radians(g)):.2f}); relief contrast scales '
                         f'with sin(angle), face-on is flat. Rotate the sun to rake the hero surface'))
    else:
        rows.append(_row('G_LIGHT_RIG', 'NO_SUN_VECTOR', 'sun', 0.0, SUN_GRAZING_DEG[0], 'deg', False,
                         'the scene names no sun direction and hero normal: the grazing angle is the first number of the light rig'))
    for key, band, unit, code_lo, code_hi, fix in (
            ('sun intensity', SUN_INTENSITY, 'strength', 'SUN_WEAK', 'SUN_STRONG', 'sun_intensity'),
            ('world strength', WORLD_STRENGTH, 'strength', 'AMBIENT_DEAD', 'AMBIENT_FLOOD', 'Background strength'),
            ('exposure', EXPOSURE, 'EV', 'EXPOSURE_LOW', 'EXPOSURE_HIGH', 'view exposure')):
        v = float((sun.get('intensity') if key == 'sun intensity' else scene.get(key.replace(' ', '_'), 0.0)) or 0.0)
        lo, hi = band
        ok = lo <= v <= hi
        code = 'OK' if ok else code_lo if v < lo else code_hi
        rows.append(_row('G_LIGHT_RIG', code, key, v, lo if v < lo else hi, unit, ok,
                         f'{key} {v:.2f} (bar {lo:g}..{hi:g}): the lever is the {fix}, never only the camera exposure'))
    dn = scene.get('denoise') or {}
    spp = int(dn.get('spp', 0))
    ok = spp >= QA_SPP_MIN and bool(dn.get('input_passes'))
    rows.append(_row('G_LIGHT_RIG', 'OK' if ok else 'QA_SAMPLING', 'qa render', spp, QA_SPP_MIN, 'spp', ok,
                     f'{spp} spp with denoise input passes {bool(dn.get("input_passes"))}: tune bump amplitudes at >= {QA_SPP_MIN} spp with Albedo + Normal '
                     f'denoise passes, never against OIDN\'s blur kernel at 32'))
    return rows


def sun_grazing_deg(wall_normal, sun_direction):
    """the sun's angle off the surface's PLANE in degrees: asin(|N . L|) (90 = face-on, 0 = parallel to the surface)"""
    n = np.asarray(wall_normal, float)
    d = np.asarray(sun_direction, float)
    dot = abs(float(np.dot(n, d)) / (np.linalg.norm(n) * np.linalg.norm(d) or 1.0))
    return math.degrees(math.asin(min(1.0, dot)))


# ================================================================================ image gates (display luma 0..1)
def luma(img):
    """display luma: (h, w) passes through; (h, w, 3) is Rec. 709 luma"""
    a = np.asarray(img, float)
    return a if a.ndim == 2 else 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def grad_mean(img):
    """mean |gx| + |gy| over 2, per pixel"""
    a = luma(img)
    gx = np.abs(np.diff(a, axis=1)).mean()
    gy = np.abs(np.diff(a, axis=0)).mean()
    return float((gx + gy) / 2.0)


def hp_std(img):
    """std of the 3x3 high-pass residual (the pixel minus its 3x3 box mean)"""
    a = luma(img)
    p = np.pad(a, 1, mode='edge')
    box = (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:] + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]) / 9.0
    return float((a - box).std())


def _band_rows(gid, item, value, band, unit, code_lo, code_hi, why):
    lo, hi = band
    ok = lo <= value <= hi
    code = 'OK' if ok else code_lo if value < lo else code_hi
    return _row(gid, code, item, value, lo if value < lo else hi, unit, ok, why)


@gate('G_PATCH_TEXTURE', 'image', 'qa-gates', 'a bare lit patch of a recorded family carries its texture statistics (at the reference pitch)')
def patch_texture(img, family='lime', pixel_pitch_m=None, width_m=None, pixels=None, hp_denoised=None, hp_undenoised=None):
    """a bare lit patch (display luma) of a surface of `family`, with its pitch (pixel_pitch_m, or width_m and pixels). The bands (the
    family's patch_std, patch_gradient, patch_hp at the reference pitch 3.6 mm/px; lime: std .050...085, gradient .010...025, hp .008...018,
    the measured fault read 0.024 / 0.0042 / 0.0019) apply to families that record them; other families get the measurement and no
    finding until a band is recorded. With both renders, the denoised / undenoised hp_std >= HP_RETENTION_MIN. A crop at another pitch is
    REFUSED (WRONG_PITCH): the bands are not rescaled, no scaling law was measured"""
    pitch = pixel_pitch(pixel_pitch_m, width_m, pixels)
    rows = pitch_rows('G_PATCH_TEXTURE', 'pitch', pitch)
    if not rows[0]['ok']:
        return rows
    bands = FAMILIES.get(family, FAMILIES['generic'])
    s = float(luma(img).std())
    b = bands.get('patch_std')
    if b:
        rows.append(_band_rows('G_PATCH_TEXTURE', 'patch', s, b, 'std', 'PATCH_FLAT', 'PATCH_NOISY',
                               f'luma std {s:.3f} (band {b[0]:.3f}..{b[1]:.3f} for {family}); multi-octave modulation and the lips raise it, the denoiser wiped it'))
    else:
        rows.append(_row('G_PATCH_TEXTURE', 'NO_BAND', 'patch', s, 0.0, 'std', True,
                         f'luma std {s:.3f}; family {family} records no patch band yet: measured only (record one when a reference is measured)'))
    g = grad_mean(img)
    b = bands.get('patch_gradient')
    if b:
        rows.append(_band_rows('G_PATCH_TEXTURE', 'patch', g, b, 'per px', 'GRADIENT_FLAT', 'GRADIENT_ALIAS',
                               f'mean per-pixel gradient {g:.4f} (band {b[0]:.3f}..{b[1]:.3f}); a 5..10x smoother field than a textured reference (.01...03)'))
    h = hp_std(img)
    b = bands.get('patch_hp')
    if b:
        rows.append(_band_rows('G_PATCH_TEXTURE', 'patch', h, b, 'std', 'HP_WIPED', 'HP_NOISY',
                               f'3x3 high-pass std {h:.4f} (band {b[0]:.3f}..{b[1]:.3f})'))
    if hp_denoised is not None and hp_undenoised is not None:
        hd, hu = hp_std(hp_denoised), hp_std(hp_undenoised)
        ratio = hd / max(hu, 1e-9)
        ok = ratio >= HP_RETENTION_MIN and (not b or hd >= b[0])
        rows.append(_row('G_PATCH_TEXTURE', 'OK' if ok else 'DENOISER_WIPE', 'patch', ratio, HP_RETENTION_MIN, 'ratio', ok,
                         f'denoised/undenoised hp_std {hd:.4f}/{hu:.4f} = {ratio:.2f} (bar >= {HP_RETENTION_MIN}): a denoiser erases sub-pixel bump as '
                         f'fireflies; band-limit the micro noise under the pixel Nyquist and denoise with albedo + normal passes'))
    return rows


@gate('G_STREAK_PERIODICITY', 'image', 'nonstationary-detail', 'drip streaks are non-periodic and decay exponentially (at the reference pitch)')
def streak_periodicity(img, pixel_pitch_m=None, width_m=None, pixels=None):
    """the ROI under a dripping edge (rows = depth from the edge down, cols = along it; display luma) at the reference pitch. The horizontal
    autocorrelation of the column profile averaged over the top 40 rows: its secondary peak over AUTOCORR_DX px < STREAK_PEAK_MAX (detail-1
    curtains read ~1.0). The row profile fits c + a exp(-dy/L) with R^2 > STREAK_EXP_R2_MIN (a band that ends at a height fails)"""
    pitch = pixel_pitch(pixel_pitch_m, width_m, pixels)
    rows = pitch_rows('G_STREAK_PERIODICITY', 'pitch', pitch)
    if not rows[0]['ok']:
        return rows
    a = luma(img)
    if a.ndim != 2 or a.shape[0] < 8 or a.shape[1] < AUTOCORR_DX[1] + 2:
        rows[0] = _row('G_STREAK_PERIODICITY', 'ROI_TOO_SMALL', 'streak ROI', min(a.shape) if a.ndim == 2 else 0, AUTOCORR_DX[1] + 2, 'px', False,
                       f'the streak ROI needs >= {AUTOCORR_DX[1] + 2} columns and >= 8 rows (depth from the dripping edge down)')
        return rows
    top = a[:min(40, a.shape[0])].mean(axis=0)
    peak = autocorr_peak(top, AUTOCORR_DX)
    rows.append(_row('G_STREAK_PERIODICITY', 'OK' if peak < STREAK_PEAK_MAX else 'PERIODIC_COMB', 'edge profile', peak, STREAK_PEAK_MAX, 'R', peak < STREAK_PEAK_MAX,
                     f'autocorrelation secondary peak {peak:.2f} over dx {AUTOCORR_DX[0]}..{AUTOCORR_DX[1]} px (bar < {STREAK_PEAK_MAX}): periodic curtains. '
                     f'Nucleate drips in 1D (pow(noise(u x 4.5), 2.2), ~20 percent duty), decay length .12 + .65 x weight m'))
    prof = a.mean(axis=1)
    r2, L = exp_fit_r2(prof)
    rows.append(_row('G_STREAK_PERIODICITY', 'OK' if r2 > STREAK_EXP_R2_MIN else 'STEP_BAND', 'depth profile', r2, STREAK_EXP_R2_MIN, 'R^2', r2 > STREAK_EXP_R2_MIN,
                     f'lum(dy) = c + a exp(-dy/{L:.1f} px) fits with R^2 {r2:.2f} (bar > {STREAK_EXP_R2_MIN}): a flat band ending at a height is a step, '
                     f'flow staining decays exponentially from the drip line'))
    return rows


def autocorr_peak(profile, dx_range=AUTOCORR_DX):
    """the largest normalised autocorrelation of a 1D profile at lags inside dx_range (px)"""
    x = np.asarray(profile, float) - np.mean(profile)
    den = float(np.dot(x, x)) or 1.0
    return max(float(np.dot(x[:-k], x[k:]) / den) for k in range(dx_range[0], min(dx_range[1], len(x) - 1) + 1))


def exp_fit_r2(profile):
    """best (R^2, L) of p(dy) = c + a exp(-dy/L) by a log-spaced search over L with linear least squares for (a, c)"""
    p = np.asarray(profile, float)
    dy = np.arange(len(p), dtype=float)
    best = (-1.0, 1.0)
    ss = float(((p - p.mean()) ** 2).sum()) or 1.0
    for L in np.geomspace(1.0, max(2.0, 2.0 * len(p)), 60):
        e = np.exp(-dy / L)
        A = np.column_stack([e, np.ones_like(e)])
        (a, c), *_ = np.linalg.lstsq(A, p, rcond=None)
        r2 = 1.0 - float(((p - (a * e + c)) ** 2).sum()) / ss
        if r2 > best[0]:
            best = (r2, float(L))
    return best


@gate('G_SHADOW_RATIO', 'image', 'lighting-ratio', 'the lit surface against its shadow (pitch-independent)')
def shadow_ratio(stats=None, lit=None, shadow=None):
    """direct lit median / shadow median >= SHADOW_RATIO_MIN. Pass the two display-luma ROIs (lit=, shadow=) or their medians
    ({'lit_median', 'shadow_median'}). The measured fault: 0.709 / 0.460 = 1.54:1, washed out by a 0.20 world"""
    if lit is not None and shadow is not None:
        stats = dict(lit_median=float(np.median(luma(lit))), shadow_median=float(np.median(luma(shadow))))
    stats = stats or {}
    li, sh = float(stats.get('lit_median', 0.0)), float(stats.get('shadow_median', 0.0))
    ratio = li / max(sh, 1e-6)
    return [_row('G_SHADOW_RATIO', 'OK' if ratio >= SHADOW_RATIO_MIN else 'WASHED_SHADOWS', 'close view', ratio, SHADOW_RATIO_MIN, 'ratio',
                 ratio >= SHADOW_RATIO_MIN,
                 f'lit median {li:.3f} / shadow median {sh:.3f} = {ratio:.2f}:1 (bar >= {SHADOW_RATIO_MIN}:1; clear low sun is 8..12:1). '
                 f'Raise the sun (.65..0.80), drop the world (.08..0.10), lower the exposure to -.8..-1.1')]


@gate('G_GLOBAL_RANGE', 'image', 'lighting-ratio', 'the close view spans display range without clipping (pitch-independent)')
def global_range(img):
    """display luma of the close view: p5, p50, p95 in their bands and no clipped pixel (>= 0.999). The measured fault: p50 0.654 with the shadows at 0.46"""
    a = luma(img)
    rows = []
    for name, band, q, code_lo, code_hi in (('p5', GLOBAL_P5, 5, 'P5_LOW', 'P5_HIGH'), ('p50', GLOBAL_P50, 50, 'P50_LOW', 'P50_HIGH'),
                                            ('p95', GLOBAL_P95, 95, 'P95_LOW', 'P95_HIGH')):
        v = float(np.percentile(a, q)) / 100.0 if a.max() > 1.5 else float(np.percentile(a, q))
        rows.append(_band_rows('G_GLOBAL_RANGE', name, v, band, 'display', code_lo, code_hi,
                               f'{name} {v:.3f} (band {band[0]:.2f}..{band[1]:.2f}): lit coats land .78..0.84, deep shadows .06...14'))
    clip = float((a >= 0.999).mean())
    rows.append(_row('G_GLOBAL_RANGE', 'OK' if clip == 0 else 'CLIPPED', 'clip', clip, 0.0, 'share', clip == 0,
                     f'{clip * 100:.2f} percent of pixels at or over 0.999 (bar 0)'))
    return rows


def _spread(x):
    """p95 - p5 of an array, or of a stats dict that already carries p5/p95"""
    if isinstance(x, dict):
        return float(x['p95']) - float(x['p5'])
    a = np.asarray(x, float)
    return float(np.percentile(a, 95) - np.percentile(a, 5))


@gate('G_ROUGH_AOV', 'image', 'qa-gates', 'the Roughness AOV spans per surface family; a recorded luma-std floor holds (pitch-independent)')
def rough_aov(stats):
    """stats = {surface name: {'family': 'lime' | ..., 'p5','p95' | array, 'lum_std'?}} from the Roughness AOV: p95 - p5 >= the family's
    rough_spread (lime .30, timber .28, generic .25); a family with a lum_std floor (timber .055) reads the display luma std against it.
    A surface without 'family' reads as generic. The measured fault: a lime coat 0.78..0.92 (0.12), a timber beam luma std 0.022"""
    rows = []
    for name, x in (stats or {}).items():
        if x is None:
            rows.append(_row('G_ROUGH_AOV', 'NOT_MEASURED', name, 0.0, 0.0, 'rough', False, f'no Roughness AOV for {name}: output the AOV on the close view and read p5/p95'))
            continue
        f = str(x.get('family', 'generic')).lower() if isinstance(x, dict) else 'generic'
        bands = FAMILIES.get(f, FAMILIES['generic'])
        s = _spread(x)
        bar = bands['rough_spread']
        rows.append(_row('G_ROUGH_AOV', 'OK' if s >= bar else 'ROUGHNESS_NARROW', name, s, bar, 'rough', s >= bar,
                         f'{name} roughness p95-p5 {s:.2f} (bar >= {bar:.2f} for {f}); a textured reference reads .11..0.55 (0.44)'))
        ls = x.get('lum_std') if isinstance(x, dict) else None
        if ls is not None:
            ls = float(ls)
            floor = bands.get('lum_std')
            if floor:
                rows.append(_row('G_ROUGH_AOV', 'OK' if ls >= floor else 'LOW_LUMA_STD', name, ls, floor, 'std', ls >= floor,
                                 f'{name} display luma std {ls:.3f} (bar >= {floor}): grain bands that blur out at the view distance and a blanket '
                                 f'value crush flatten it; vary the value per member and keep the roughness spread'))
            else:
                rows.append(_row('G_ROUGH_AOV', 'NO_BAND', name, ls, 0.0, 'std', True, f'{name} display luma std {ls:.3f}; family {f} records no floor: measured only'))
    if not rows:
        rows.append(_skip('G_ROUGH_AOV', 'aov', 'no Roughness AOV given: not applicable'))
    return rows


@gate('G_NORMAL_AOV', 'image', 'qa-gates', 'a share of the surface\'s pixels is tilted by the relief (pitch-independent)')
def normal_aov(stats, surface='surface'):
    """stats = {'dot': array of N_shaded . N_geom over a surface} or {'frac': the share with arccos(dot) > NORMAL_TILT_DEG}: the share inside
    NORMAL_TILTED_FRAC (lips, joints, grooves). The measured fault: under 0.01, the normals never moved"""
    if isinstance(stats, dict) and 'dot' in stats:
        dot = np.asarray(stats['dot'], float)
        frac = float((np.degrees(np.arccos(np.clip(dot, -1.0, 1.0))) > NORMAL_TILT_DEG).mean())
    else:
        frac = float((stats or {}).get('frac', 0.0))
    lo, hi = NORMAL_TILTED_FRAC
    ok = lo <= frac <= hi
    code = 'OK' if ok else 'NORMALS_FLAT' if frac < lo else 'NORMALS_CHAOS'
    return [_row('G_NORMAL_AOV', code, surface, frac, lo if frac < lo else hi, 'share', ok,
                 f'{frac * 100:.1f} percent of the surface\'s pixels tilt past {NORMAL_TILT_DEG:g} deg (band {lo * 100:.0f}..{hi * 100:.0f}): lips at 45..80 deg, '
                 f'joints, crack grooves. Under the band the heights are sub-degree (bump units or lips too wide)')]


@gate('G_UPPER_STOREY', 'image', 'wall-local-frames', 'an upper or elevated part weathers like the part below it')
def upper_storey(stats):
    """a mesh probe of an elevated surface: the smallest h_above_sill over its points < UPPER_MIN_H_ABOVE_SILL_M (the frame exists and the
    sill band is on it) and the share of its area under a perimeter/sill weathering mask > 0.5 inside UPPER_WEATHERED_FRAC. The measured fault: 0.000"""
    rows = []
    h = float((stats or {}).get('min_h_above_sill_m', 1e9))
    ok = h < UPPER_MIN_H_ABOVE_SILL_M
    rows.append(_row('G_UPPER_STOREY', 'OK' if ok else 'NO_SILL_FRAME', (stats or {}).get('part', 'upper part'), h, UPPER_MIN_H_ABOVE_SILL_M, 'm', ok,
                     f'min h_above_sill {h:.3f} m (bar < {UPPER_MIN_H_ABOVE_SILL_M}): the attribute does not reach the sill beam top (0 at z_sill_top)'))
    f = float((stats or {}).get('weathered_fraction', 0.0))
    lo, hi = UPPER_WEATHERED_FRAC
    rows.append(_band_rows('G_UPPER_STOREY', (stats or {}).get('part', 'upper part'), f, UPPER_WEATHERED_FRAC, 'share', 'UPPER_STOREY_BLIND', 'UPPER_STOREY_ROTTEN',
                           f'{f * 100:.1f} percent of the part\'s surface carries perimeter/sill weathering (band {lo * 100:.0f}..{hi * 100:.0f} percent); '
                           f'0.000 means world-z bands never fired above a height'))
    return rows


# ================================================================================ runners
CLAIM_GATES = None
SCENE_GATES = None


def run_claim(claim, scene=None):
    """every claim-level gate on one claim (the scene's parts sharpen G_CAUSE_REACH) -> rows, failures first"""
    rows = []
    for gid in GATES:
        g = GATES[gid]
        if g['reads'] in ('claim', 'claim+scene'):
            rows += g['fn'](claim) if g['reads'] == 'claim' else g['fn'](claim, scene)
    return sorted(rows, key=lambda r: r['ok'])


def run_shader(shader):
    return sorted(normal_chain(shader) + micro_band(shader), key=lambda r: r['ok'])


def run_scene(scene, claim=None):
    """every scene-level gate; with `claim` (the material the parts wear) the cause-reach gate reads it too"""
    rows = []
    for gid in GATES:
        if GATES[gid]['reads'] == 'scene':
            rows += GATES[gid]['fn'](scene)
    if claim is not None:
        rows += cause_reach(claim, scene)
    return sorted(rows, key=lambda r: r['ok'])


def run_image(patch=None, patch_family='lime', pixel_pitch_m=None, width_m=None, pixels=None, hp_denoised=None, hp_undenoised=None,
              streak_roi=None, close_view=None, shadow=None, aov=None, upper=None):
    """the image-level gates on what is given (display luma arrays 0..1): the lit patch (with its pitch and family), the streak ROI (with
    its pitch), the close view (range and lit/shadow), the AOV stats, the elevated-part probe -> rows, failures first"""
    rows = []
    if patch is not None:
        rows += patch_texture(patch, patch_family, pixel_pitch_m, width_m, pixels, hp_denoised, hp_undenoised)
    if streak_roi is not None:
        rows += streak_periodicity(streak_roi, pixel_pitch_m, width_m, pixels)
    if close_view is not None:
        rows += global_range(close_view)
    if shadow is not None:
        rows += shadow_ratio(lit=shadow.get('lit'), shadow=shadow.get('shadow')) if 'lit' in shadow else shadow_ratio(shadow)
    if aov is not None:
        rows += rough_aov(aov.get('rough', {})) + normal_aov(aov.get('normal', {}), aov.get('surface', 'surface'))
    if upper is not None:
        rows += upper_storey(upper)
    return sorted(rows, key=lambda r: r['ok'])


GATE_IDS = tuple(GATES)
CLAIM_GATES = tuple(g for g in GATES if GATES[g]['reads'] in ('claim', 'claim+scene'))
SCENE_GATES = tuple(g for g in GATES if GATES[g]['reads'] == 'scene')
