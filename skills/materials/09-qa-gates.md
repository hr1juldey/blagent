# QA gates: the numeric bands a material render must land in before anyone judges by eye

A material pass is verified by numbers read from the render and the mesh, not by an impression. Every check is a gate
function in src/blagent/smith/skill_gates.py that can fail; each band is a module constant or a FAMILIES entry; this
lesson is the table and the procedure, and each row names the lesson that explains the number. The fault readings cited
are the measured evidence from one house's renders (a lime coat at std 0.024, a wall of 7.3 M faces); the bands are laws.

## Rules

1. **Texture bands are defined at ONE pixel pitch, the reference pitch 3.6 mm/px (960 px across 3.5 m), and the input
   carries its pitch (`pixel_pitch_m`, or `width_m` and `pixels`). A crop more than 10 percent off that pitch is REFUSED
   with a plain message (WRONG_PITCH: 'measured at 6.0 mm/px; the bands are defined at 3.6 mm/px: render the crop at
   the reference pitch, or record a band for this pitch'); without a pitch, PITCH_UNKNOWN.** The bands are NOT rescaled:
   the same surface at a coarser pitch has less std, and no scaling law has been measured. Shadow ratio, global range and
   the AOV gates are pitch-independent and take no pitch. Gate `G_PATCH_TEXTURE` and `G_STREAK_PERIODICITY`
   (`REFERENCE_PITCH_M`, `PITCH_TOLERANCE` 0.10).
2. **A bare lit patch of a recorded family reads that family's texture bands at the reference pitch: lime std 0.050..
   0.085, mean per-pixel gradient 0.010..0.025, 3x3 high-pass std 0.008..0.018, and denoised / undenoised hp_std >= 0.65.**
   Fault readings: 0.024, 0.0042, 0.0019, retention about 0.1. A family without a recorded patch band gets the measurement
   and no finding (NO_BAND). Gate `G_PATCH_TEXTURE` (the family's `patch_std`, `patch_gradient`, `patch_hp`; `HP_RETENTION_MIN`).
   Lessons 01, 02, 05.
3. **Under a dripping edge, the horizontal autocorrelation of the top 40 px has a secondary peak under 0.20 over dx
   8..80 px (at the reference pitch), and the depth profile fits an exponential with R^2 above 0.85.** Fault readings: a
   detail-1 curtain (peak near 1.0) and a flat band ending at a height. Gate `G_STREAK_PERIODICITY`. Lessons 04, 06.
4. **Roughness AOV, per surface with its family: p95 - p5 >= the family's `rough_spread` (lime .30, timber .28, generic
   .25); a family with a `lum_std` floor reads the display luma std against it (timber .055).** Fault readings: 0.12 and
   0.022. Gate `G_ROUGH_AOV`. Lesson 05.
5. **Normal AOV: 6..18 percent of a surface's pixels tilt past 15 degrees (`arccos(N_shaded . N_geom)`).** Fault
   reading: under 0.01, the normals never moved. Gate `G_NORMAL_AOV` (`NORMAL_TILT_DEG` 15, `NORMAL_TILTED_FRAC`). Lesson 01.
6. **Lighting: lit median / shadow median >= 3.2:1; the close view's p5 0.04..0.09, p50 0.42..0.52, p95 0.80..0.88,
   clipped share 0.** Fault readings: 1.54:1 and p50 0.654. Gates `G_SHADOW_RATIO`, `G_GLOBAL_RANGE`; the rig itself is
   `G_LIGHT_RIG`. Lesson 08.
7. **An elevated part weathers: min h_above_sill < 0.02 m and 8..22 percent of its area under a perimeter/sill
   weathering mask > 0.5.** Fault reading: 0.000. Gate `G_UPPER_STOREY`. Lesson 04.
8. **Geometry from the evaluated depsgraph, per ROLE: a wall under 50,000 faces per m², a damage-bearing panel's
   displacement p5..p95 >= 8 mm, windows >= 350 faces, doors >= 250, reveal recess >= 0.08 m, a hewn member's edge RMS
   2..6 mm (its family's band), members at Subsurf <= 1.** Fault readings: 397k faces/m², 0.0 mm, 96, 48, flush, 0.0 mm,
   level 3. Gates `G_FACE_BUDGET`, `G_PANEL_DISPLACEMENT`, `G_WINDOW_DETAIL`, `G_MEMBER_SILHOUETTE`, `G_SUBSURF`. Lesson 07.
9. **A scene without a role SKIPS that role's gates (NOT_APPLICABLE, an ok row), and a family without a recorded band
   skips its band with the measurement: a gate that cannot justify its number for this input does not fail it.**
10. **The order: mesh probes (milliseconds) and claim gates first, image gates on the render second, eyes last; every
    number is shown next to its band, never "looks fine".** `skill_gates.line(rows)` is the one-line report
    (`3 gate findings: G_BUMP_SLOPE 1, ...`); a failing row names its lesson through `skills.lesson_for_gate`.

## How to apply

- Image ROIs are display luma 0..1 arrays (h, w) or (h, w, 3); the streak ROI is rows = depth from the dripping edge down,
  columns = along it. `sg.run_image(patch=..., patch_family='lime', pixel_pitch_m=..., streak_roi=..., close_view=...,
  shadow={'lit': ..., 'shadow': ...}, aov={'rough': {'coat': {'family': 'lime', 'p5', 'p95'}, 'frame': {'family': 'timber',
  'lum_std'}}, 'normal': {'dot': array | 'frac': ...}}, upper={'min_h_above_sill_m', 'weathered_fraction'})` runs what it
  is given and returns failures first.
- AOVs: output the Roughness pass and a `dot(N_shaded, N_geom)` pass on the close view at >= 128 spp; the mesh probes:
  faces and area per object, displacement percentiles, reveal depth, edge residuals, the part attributes.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q

## Sources

- The consult on the lime renders, section 4 (what to measure next: the six checks with bands and fault readings).
