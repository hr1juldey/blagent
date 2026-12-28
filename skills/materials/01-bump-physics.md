# Bump physics: heights in metres, lips in millimetres

A Bump node turns a scalar height into a slope with `tan(angle) = Strength x Distance x |grad H|` over the surface.
Every "chocolate bar" fault here is a units or a width error in that product: millimetres divided by a thousand twice,
or a few millimetres of relief spread over a lip tens of millimetres wide, so the normals never move enough to shade
themselves. Measured on the v26 sheet: a pure daub patch read high-pass std 0.0019 and zero self-shading.

## Rules

1. **Layer heights are physical millimetres: Bump Distance 0.001 m at Strength 1.0, so 1 unit = 1 mm.** The fault it
   prevents: heights already in metres fed at Distance 0.001 m (a second division by 1000: a 2 mm relief over 0.55 m
   reads 0.2 degrees). Gate `G_NORMAL_CHAIN` (constants `BUMP_MESO_DISTANCE_M` 0.001 m, `BUMP_MESO_STRENGTH` 1.0).
   Apply: relief in mm (the claim's range is +-25 mm), the compiler sets the Distance; never a Strength below 1 to
   "calm down" a relief (lower the relief number instead, so the claim stays the truth).
2. **A layer at least 3 mm deep is damage, and its lip must be steep enough to shade: atan(relief / lip width) >= 40
   degrees.** Fault: a 3.5 mm loss over a 19 mm lip is slope 0.18 = 10 degrees ("melted wax"); real broken plaster
   cliffs read 45..80 degrees. Gate `G_BUMP_SLOPE` (`SPALL_MIN_RELIEF_MM` 3 mm, `SPALL_LIP_MIN_DEG` 40 deg).
3. **The lip width of a thresholded noise mask is `soft x size x mean(stretch) / G` metres, with G = 2.0** (measured
   in-process on a 1 m plane at 2 mm per pixel: 1.5..2.3 over soft .02..0.10 and detail 1..7). The compiler's mask is
   `smoothstep(f, thr - span x soft / 2, thr + span x soft / 2)`, so the transition is `soft` of the unit range, not
   `2 x soft`. Fault: estimating the lip with `2 x soft x size / 1.5` doubles it and hides a soft lip. Gate
   `G_BUMP_SLOPE` reads `LIP_FIELD_GRAD`. A cracks field's lip is its own `width` in metres; a bricks pattern's is
   its mortar joint (0.07 x size).
4. **Size `soft` from the relief: `soft <= relief_mm / 1000 x 2.0 / (tan 40 deg x size x stretch)`.** Worked
   numbers (daub): a 10 mm core loss at size 0.28 m allows soft 0.085 (v27 uses 0.02 = a 2.8 mm lip, 74 deg); a 3.5 mm
   loss at 0.28 m allows 0.030 (v26 used 0.05 = a 7 mm lip, 27 deg, measured 24); arris chips 3 mm at 0.07 m allow
   0.34 (v27 uses 0.03, 71 deg); wattle 14 mm at 0.025 m allows 0.17 (v27 uses 0.012, 89 deg). Gate `G_BUMP_SLOPE`;
   `skill_gates.soft_for_lip(relief_mm, size_m)` gives the number.
5. **A spall lip is a fracture, so perturb the mask field before thresholding: 0.75 x noise(p / 0.35 m, detail 2) +
   0.20 x Voronoi F1(p / 0.045 m) + 0.05 x noise(p / 0.012 m, detail 3), then soft 0.006..0.012 for a 2..4 mm lip.**
   Fault: a smooth 0.28 m blob with a wax lip. Gate `G_BUMP_SLOPE` (the resulting angle).
6. **Deep losses are millimetres deep, not tenths: core losses -8..-25 mm (v27's daub core -10 mm, wattle -14 mm),
   arris chips -3 mm, crack grooves -2.5 mm, mortar joints -10 mm.** Fault: v26's deepest layer was -4 mm at a 1 mm
   Distance over wide lips. Gate `G_BUMP_SLOPE` (a deeper relief over the same lip steepens the angle).
7. **Never tune bump amplitudes against a denoiser's blur kernel: read relief at >= 128 spp with albedo + normal
   denoise passes (retention >= 0.65).** Fault: 32 spp + OIDN wiped 90 percent of sub-pixel relief and the amplitudes
   were raised to compensate. Gates `G_LIGHT_RIG` (QA_SAMPLING) and `G_PATCH_TEXTURE` (DENOISER_WIPE); the frequencies
   that survive are lesson 02's.
8. **A Bump moves normals, never a silhouette. A lip deeper than about 10 mm on a 12 mm panel mesh wants real
   displacement (lesson 07, gate `G_PANEL_DISPLACEMENT`); a 7.3 M-face wall with ruler-straight beams is the measured
   proof that faces are not relief.**

## How to apply

- Write the damage layers of a daub claim with the v27 numbers above (relief mm, soft sized by rule 4, cause
  `walllow`), then run the gate: `from blagent.smith import skill_gates as sg; rows = sg.bump_slope(claim);
  print(sg.line(rows))`. Each row names the layer, the lip in mm, the angle and the `soft` to use.
- When the owner says "chocolate bar": read the lip angle first (`G_BUMP_SLOPE`), then the units (`G_NORMAL_CHAIN`),
  then the sampling (lesson 02); the three faults look alike in a render and have different fixes.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_BUMP_SLOPE or G_NORMAL_CHAIN"

## Sources

- The consult on the v26 renders, fault 1 and section 2A (docs/design/materials_2026-12-28 on the materials-lab line).
- The lip probe: the claim compiler's own mask (`_field`, `_smooth`, `quantiles`, `probe_render`) on a 1 m plane at
  2 mm/px and on a 0.25 m plane at 0.24 mm/px; the band-median gradient gave G 1.5..2.3 at render sampling.
- The claim compiler (matclaim, materials-lab line): relief range +-25 mm, soft down to 0.002, the two Bump nodes.
