# Pixel sampling: the Nyquist limit of the QA view and band-limited grain

A render samples a surface at one spatial frequency: the pixel. Anything above the Nyquist limit `1 / (2 x pixel)` is
aliased noise the denoiser then erases as fireflies, and the surface goes flat. The v26 daub carried a 260 per metre
micro noise at 960 px across a 3.5 m wall (pixel 3.65 mm, Nyquist 137 per metre): nearly twice over the limit, so the
32 spp OIDN pass wiped it and the zoom crop read high-pass std 0.0019.

## Rules

1. **State the view before the frequency: pixel = width / pixels; Nyquist = 1 / (2 x pixel).** At 960 px over 3.5 m
   the pixel is 3.65 mm and the limit 137 per metre (the consult's 138); at 3840 px over 3.5 m it is 549 per metre;
   a 1 m crop at 960 px carries 480 per metre. Fault: a frequency chosen without a view. Gate `G_MICRO_BAND` reads
   `shader['view']` (`QA_VIEW_WIDTH_M` 3.5 m, `QA_VIEW_PIXELS` 960); `skill_gates.nyquist_per_m(pixel_m)`.
2. **Every micro octave stays under 0.85 x Nyquist.** Fault: 260 per metre at 137 was white noise per pixel. Gate
   `G_MICRO_BAND` (`MICRO_NYQUIST_FACTOR` 0.85; code ABOVE_NYQUIST). Apply: 110 per metre passes at 960 px (0.80 of the
   limit); keep 260 per metre only for a view with pixels under 1.9 mm.
3. **The micro Bump carries at least two band-limited octaves: 45 per metre (22 mm, detail 5) and 110 per metre
   (9 mm, detail 3), both at persistence 0.65, so grit resolves over 2..6 pixels and the denoiser preserves it.**
   Fault: one aliased octave. Gate `G_MICRO_BAND` (`MICRO_OCTAVES_MIN` 2, `MICRO_FREQ_MIN_PER_M` 30, `MICRO_DETAIL_MIN`
   3, persistence 0.60..0.70). Under 30 per metre (33 mm features) a noise is meso colour, not grain (MICRO_TOO_COARSE).
4. **A material QA crop renders at >= 128 spp with the denoiser's albedo + normal input passes on; the denoised over
   undenoised high-pass std must stay >= 0.65.** Fault: amplitudes tuned against OIDN's blur at 32 spp. Gates
   `G_LIGHT_RIG` (QA_SAMPLING, `QA_SPP_MIN` 128) and `G_PATCH_TEXTURE` (DENOISER_WIPE, `HP_RETENTION_MIN` 0.65).
5. **When a denoiser flattens relief, drop the frequency to the band, never switch the denoiser off and never raise
   the amplitude: an aliased octave raised is still white noise.** Gate `G_MICRO_BAND` (ABOVE_NYQUIST names the
   band), then lesson 01 for the amplitude.

## How to apply

- The compile sets the micro octaves (the claim's `micro` number scales their strength). To check a compiled material,
   hand the gate its description: `{'view': {'width_m': 3.5, 'pixels': 960}, 'bumps': [{'height_source': 'micro',
   'frequencies_per_m': [45.0, 110.0], 'detail': [5, 3], 'persistence': [0.65, 0.65]}]}`; a probe that reads this off
  the node tree is the follow-up named in the index.
- A crop that will be judged at 2x zoom is a view of half the width: its Nyquist halves, and the 110 per metre octave
  sits at 0.80 of the limit only at the full 960 px.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k G_MICRO_BAND

## Sources

- The consult on the v26 renders, fault 1 case B and section 2A (the 45 per metre + 110 per metre octaves), section 2G.3.
- The claim compiler (matclaim, materials-lab line): `noise(45.0, 5, 0.65)` and `noise(110.0, 3, 0.65)` under the micro Bump.
