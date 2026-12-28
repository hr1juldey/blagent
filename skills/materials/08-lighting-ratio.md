# Lighting ratio: a raking sun, a weak world, exposure down, shadows that read 3.2:1

Shading from small normals scales with the sine of the light's incidence: a face-on sun multiplies the relief by
almost nothing, a sun 10..20 degrees off the wall plane by 4..6 times. The v26 sheet had a 13 degree sun at
intensity 0.30 under a 0.20 world background: the lit daub read 0.709 against under-deck shadows at 0.460 (1.54:1),
so the relief the materials did have was lit away. The lever is the sun and the world, never only the camera exposure.

## Rules

1. **The sun rakes the hero wall 18..28 degrees off the wall's plane: `asin |N . L|` = the angle, so `|N.L|` is 0.30..
   0.47.** Fault: a face-on sun (|N.L| about 0.85) flattens every lip. Gate `G_LIGHT_RIG` (`SUN_GRAZING_DEG` 18..28;
   codes FACE_ON_SUN, TOO_GRAZING). The scene carries `sun.direction` (a unit vector toward the sun in world space)
   and `hero_wall_normal`; `skill_gates.sun_grazing_deg(normal, direction)`.
2. **sun_intensity 0.65..0.80, world background strength 0.08..0.10, exposure -1.1..-0.8.** Fault: 0.30 under 0.20 at
   -0.2 flooded the shadows to 0.46. Target: lit limewash p90 at display 0.78..0.84, soffit shadows 0.06..0.14. Gate
   `G_LIGHT_RIG` (`SUN_INTENSITY`, `WORLD_STRENGTH`, `EXPOSURE`; SUN_WEAK, AMBIENT_FLOOD, EXPOSURE_HIGH). The exposure
   follows the sun: a -1.4 exposure on the weak sun was reverted because it only darkened the flood.
3. **Direct lit daub median against the under-deck (or soffit) shadow median >= 3.2:1** (clear low sun is 8..12:1).
   Fault: 1.54:1. Gate `G_SHADOW_RATIO` (`SHADOW_RATIO_MIN` 3.2; WASHED_SHADOWS; two display-luma ROIs or their medians).
4. **The close view spans the display range without clipping: p5 0.04..0.09, p50 0.42..0.52, p95 0.80..0.88, clipped
   share 0.** Fault: p50 0.654 with the shadows at 0.46 (no range), or a clip. Gate `G_GLOBAL_RANGE` (`GLOBAL_P5`,
   `GLOBAL_P50`, `GLOBAL_P95`, CLIPPED).
5. **A material QA crop renders at >= 128 spp with the denoiser's albedo + normal input passes on; 32 spp sheets are
   for composition, never for tuning bump amplitudes.** Fault: OIDN erased sub-pixel relief and the amplitudes rose.
   Gate `G_LIGHT_RIG` (`QA_SPP_MIN` 128; QA_SAMPLING), with lesson 02.
6. **Puddles are water on soil, not mirrors: a 15..35 cm wet fringe around each (albedo x 0.35, roughness 0.03 ->
   0.22 -> 0.88) and a 12 per metre ripple bump at 0.3 mm height.** Fault: binary roughness-0 mirrors beside dry
   plastic ground. No gate yet (a ground probe); listed so the light pass is not declared complete without it.

## How to apply

- Read the rig into the gate: `{'sun': {'direction': [..], 'intensity': 0.70}, 'hero_wall_normal': [0, 1, 0],
  'world_strength': 0.09, 'exposure': -0.9, 'denoise': {'input_passes': True, 'spp': 128}}`; `sg.lighting(scene)`
  names the number that is off. A Sun lamp's direction is its object's -Z axis in world space; the Sky texture's sun
  is resolved by the probe from its elevation and rotation and verified once against a shadow, never assumed.
- Then read the render: `sg.run_image(close_view=..., shadow={'lit': lit_roi, 'shadow': shadow_roi})`.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_LIGHT_RIG or G_SHADOW_RATIO or G_GLOBAL_RANGE"

## Sources

- The consult on the v26 renders, fault 6 and section 2G (the grazing angle, the ratio, the exposure, the denoiser).
- The room light history on the materials-lab line: sun 0.30 / world 0.20 / exposure -0.2 measured mean 0.503 median
  0.576; v27's raked sun at 0.70, world 0.09, exposure -0.9.
