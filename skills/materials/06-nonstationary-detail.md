# Non-stationary detail: octaves at persistence .65, streaks that are not curtains, cracks that are not a net, stone that is blocks

Real weathering is a sum of processes at many scales, none of them periodic and none of them uniform over a wall.
A Blender noise at detail 1..3 with the default Roughness 0.5 truncates its power spectrum early and reads as smooth
Perlin; a detail-1 noise stretched ten times in Z reads as a row of curtains; an isotropic Voronoi reads as chicken
wire; a 0.30 m Perlin over a plinth reads as camouflage. Each fault has a shape fix, not an amplitude fix.

## Rules

1. **A mineral base coat's noise runs at Detail 6..8 with persistence (the node's Roughness) 0.62..0.68.** Fault:
   detail 3 at 0.5 = smooth blobs, patch std 0.024. Gate `G_DETAIL_PERSISTENCE` (`BASE_DETAIL` 6..8, `PERSISTENCE_MIN`
   0.60, `PERSISTENCE_MAX` 0.70; codes DETAIL_TOO_LOW, PERSISTENCE_LOW). The cost units rise with detail (7..9 a field):
   that is the price, and the budget moved to 64 for it.
2. **A streak field (a noise stretched >= 2x on an axis at size >= 0.05 m) carries Detail >= 4.** Fault: 0.10 m noise,
   detail 1, stretch Z 10 = periodic vertical curtains of 10 cm wavelength hanging uniformly along the wall. Gate
   `G_DETAIL_PERSISTENCE` (`STREAK_STRETCH_MIN` 2, `STREAK_SIZE_MIN_M` 0.05, `STREAK_DETAIL_MIN` 4; PERIODIC_CURTAINS).
   Sticks and straw (size <= 0.03 m stretched 4..6x) are shapes, not streaks, and are exempt.
3. **Measured: the horizontal autocorrelation of the top 40 px under the eave has a secondary peak under 0.20 over
   dx 8..80 px, and the depth profile fits `lum(dy) = c + a exp(-dy / L)` with R^2 above 0.85.** Fault: comb teeth
   (peak near 1.0) and a flat Z band ending at 2.45 m (a step). Gate `G_STREAK_PERIODICITY` (`AUTOCORR_DX` 8..80 px,
   `STREAK_PEAK_MAX` 0.20, `STREAK_EXP_R2_MIN` 0.85). The fix is lesson 04's 1D-nucleated drip (detail 6..10).
4. **Cracks follow stress, terminate, and are jagged: width <= 6 mm (hairlines 2..6), coverage <= 0.25 with a cause
   at bias >= 0.3 (or a placement) so 78 percent of the wall has no net, the claim's warp >= 0.25 (a 0.09 m vector
   noise before the Voronoi), gated to `d_frame < 0.35 m` or `panel_v < 0.35`.** Fault: a 0.32 m Voronoi net over
   open plaster. Gate `G_CRACKS_SHAPE` (`CRACK_WIDTH_MAX_M` 0.010 sanity, `CRACK_COVERAGE_MAX` 0.25,
   `CRACK_GATE_BIAS_MIN` 0.3, `WARP_MIN` 0.25; codes CRACK_NET, CRACKS_UNWARPED, CRACK_TOO_WIDE).
5. **A masonry family (stone, tile, any family with masonry=True) is coursed blocks: a bricks field with size = course
   height 0.19..0.22 m (stones about 35 cm x 19 cm;
   warp the coordinate 0.035 m and scale (2.8, 2.8, 5.2) for bedded courses), mortar recessed -10 mm (at least -5),
   joints 12..35 mm (0.07 x size), per-block value (cell colour - 0.5) x 0.18 and tilt x 0.08 m, face Detail >= 4 (6
   as a base), face rvar >= 0.15 or vary >= 0.05; mortar linear [0.28, 0.25, 0.20] rough 0.92, faces 0.55..0.82.**
   Fault: two-tone olive camouflage with no joints. Gate `G_STONE_MASONRY` (`MORTAR_RECESS_MIN_MM` -5, `MORTAR_JOINT_M`
   0.012..0.035, `BLOCK_VALUE_VAR_MIN` 0.15, `STONE_FACE_DETAIL_MIN` 4; codes NO_MORTAR_JOINTS, MORTAR_NOT_RECESSED,
   JOINT_WIDTH, NO_BLOCK_VARIATION, STONE_CAMO).
6. **Timber checks run 30..80 cm along the grain and 3..10 mm across: Voronoi DISTANCE_TO_EDGE on (U x 18, V x 18,
   W x 0.45) (40:1, not 7:1.1), mask `1 - smoothstep(0, 0.06, d_edge) x smoothstep(0.42, 0.65, noise(p x 1.4, d 2))`,
   meso relief -12 mm, linear [0.008, 0.006, 0.004], roughness 0.98, per beam +-25 percent value and +-0.12 roughness.**
   Fault: Wave bands that blur out at 3.5 m (timber lum_std 0.022). Gates `G_DETAIL_PERSISTENCE` (any stretched
   field) and `G_ROUGH_AOV` (timber lum_std >= 0.055).
7. **Exposed daub core shows straw: Voronoi distance-to-edge or a noise stretched 3 x 35 mm at coverage 0.08, linear
   [0.38, 0.29, 0.14].** Gate `G_ALBEDO_CONTRAST` (the flecks are the bright end of the core, lesson 05).

## How to apply

- Set `rough` on every noise field (the claim's field `rough` is the node's Roughness); give the base detail 7 and
  stain layers 5; give a streak layer detail 5 at stretch 3 (v27) or replace it by lesson 04's drip mask.
- Stone: add the bricks layer before anything else (v27 has it at -10 mm; the face detail is the open finding there).
- `sg.run_claim(claim)` lists every field that is still a curtain, a net, a blob or a smooth base.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_DETAIL_PERSISTENCE or G_CRACKS_SHAPE or G_STONE_MASONRY or G_STREAK_PERIODICITY"

## Sources

- The consult on the v26 renders, fault 3 and sections 2D (stone), 2E (timber), 2F (cracks).
- The v27 weathering pass (weather_v27, materials-lab line): detail 5..7 at 0.65, cracks 4 mm warped, bricks mortar.
