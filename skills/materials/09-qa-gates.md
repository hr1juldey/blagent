# QA gates: the numeric bands a material render must land in before anyone judges by eye

A material pass is verified by numbers read from the render and the mesh, not by an impression: the consult gave six
checks with bands and the fault readings of the v26 sheet, and every one is a gate function in
src/blagent/smith/skill_gates.py that can fail. Each band is a module constant; this lesson is the table and the
procedure, and each row names the lesson that explains the number.

## Rules

1. **A bare lit daub patch (the TR patch of the 960 x 540 sheet, display luma) reads std 0.050..0.085, mean per-pixel
   gradient 0.010..0.025, 3x3 high-pass std 0.008..0.018, and denoised / undenoised hp_std >= 0.65.** Fault readings:
   0.024, 0.0042, 0.0019, retention about 0.1. Gate `G_DAUB_PATCH` (`PATCH_STD`, `PATCH_GRADIENT`, `PATCH_HP_STD`,
   `HP_RETENTION_MIN`). Lessons 01, 02, 05.
2. **Under the eave, the horizontal autocorrelation of the top 40 px has a secondary peak under 0.20 over dx 8..80 px,
   and the depth profile fits an exponential with R^2 above 0.85.** Fault: a detail-1 curtain (peak near 1.0) and a
   flat Z band. Gate `G_STREAK_PERIODICITY`. Lessons 04, 06.
3. **Roughness AOV: daub p95 - p5 >= 0.30, timber >= 0.28, timber display luma std >= 0.055.** Fault: 0.12 and 0.022.
   Gate `G_ROUGH_AOV` (`ROUGH_SPREAD_MIN`, `ROUGH_SPREAD_MIN_TIMBER`, `TIMBER_LUM_STD_MIN`). Lesson 05.
4. **Normal AOV: 6..18 percent of daub pixels tilt past 15 degrees (`arccos(N_shaded . N_geom)`).** Fault: under
   0.01, the normals never moved. Gate `G_NORMAL_AOV` (`NORMAL_TILT_DEG` 15, `NORMAL_TILTED_FRAC` 0.06..0.18). Lesson 01.
5. **Lighting: lit daub median / shadow median >= 3.2:1; the close view's p5 0.04..0.09, p50 0.42..0.52, p95 0.80..
   0.88, clipped share 0.** Fault: 1.54:1 and p50 0.654. Gates `G_SHADOW_RATIO`, `G_GLOBAL_RANGE`; the rig itself is
   `G_LIGHT_RIG`. Lesson 08.
6. **The upper storey weathers: on a stilted wall min h_above_sill < 0.02 m and 8..22 percent of its daub area under a
   perimeter/sill weathering mask > 0.5.** Fault: 0.000. Gate `G_UPPER_STOREY`. Lesson 04.
7. **Geometry from the evaluated depsgraph: a wall < 900,000 faces, daub displacement p5..p95 >= 8 mm, windows >= 350
   faces, doors >= 250, reveal recess >= 0.08 m, beam edge RMS 2..6 mm, timber Subsurf <= 1.** Fault: 7,298,848,
   0.0 mm, 96, 48, flush, 0.0 mm, level 3. Gates `G_FACE_BUDGET`, `G_DAUB_DISPLACEMENT`, `G_WINDOW_DETAIL`,
   `G_TIMBER_SILHOUETTE`, `G_SUBSURF`. Lesson 07.
8. **The order: mesh probes (milliseconds) and claim gates first, image gates on the render second, eyes last; every
   number is shown next to its band, never "looks fine".** `skill_gates.line(rows)` is the one-line report
   (`3 gate findings: G_BUMP_SLOPE 1, ...`); a failing row names its lesson through `skills.lesson_for_gate`.

## How to apply

- Image ROIs are display luma 0..1 arrays (h, w) or (h, w, 3); the streak ROI is rows = depth from the eave down,
  columns = along the wall. `sg.run_image(patch=..., streak_roi=..., close_view=..., shadow={'lit': ..., 'shadow': ...},
  aov={'rough': {'daub': array | {'p5','p95'}, 'timber': {..., 'lum_std'}}, 'normal': {'dot': array | 'frac': ...}},
  upper={'min_h_above_sill_m', 'weathered_fraction'})` runs what it is given and returns failures first.
- AOVs: output the Roughness pass and a `dot(N_shaded, N_geom)` pass on the close view at >= 128 spp; the mesh
  probes: faces per object, displacement percentiles, reveal depth, edge residuals, the wall attributes.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q

## Sources

- The consult on the v26 renders, section 4 (what to measure next: the six checks with bands and fault readings).
