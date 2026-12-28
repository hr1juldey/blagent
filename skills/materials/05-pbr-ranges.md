# PBR ranges: bright lime, roughness spread, chalky sheen, a wet coat, albedo contrast

The v26 materials were matte plastic: every colour multiplied by 0.84 or 0.86, roughness locked in 0.78..0.92, no
sheen, no coat. Sun-bleached limewash is one of the brightest common surfaces (linear Y 0.48..0.68); chalky minerals
retroreflect at grazing angles; damp is a water film with its own gloss. The numbers below are the claim's.

## Rules

1. **The limewash base coat's colour pair has a mean linear luminance inside 0.42..0.56** (sRGB about #b0a898..
   #cbc4b4; the reference reads 0.48..0.68). Fault: a blanket x0.84 darkening put it at 0.29 (measured 0.234..0.341),
   and the stains could only read 2..3:1 against it. Gate `G_LIME_LUMA` (`LIME_LINEAR_Y`; codes LIME_DARK, LIME_BRIGHT).
   Apply: never a blanket multiplier on a lime claim; darken the stains and losses instead (rule 2).
2. **The albedo range reaches a deep dark: brightest / darkest linear Y over the claim >= 12:1 for lime** (the
   reference 22:1: lime 0.55 against a wet wattle gap 0.025), >= 6:1 for stone, >= 4:1 for timber (silver 0.24 against
   tannin 0.055). Exposed daub core linear [0.11, 0.075, 0.042]; a wattle gap [0.008, 0.006, 0.004]; straw flecks
   [0.38, 0.29, 0.14] at coverage 0.08. Fault: one value band. Gate `G_ALBEDO_CONTRAST` (`ALBEDO_CONTRAST_MIN`).
3. **Roughness spans matte chalk to burnished or wet: max(layer roughness) - min(layer roughness) >= 0.30 for daub
   and stone, >= 0.28 for timber** (the reference AOV reads p5..p95 = 0.11..0.55). The layers that make the spread:
   trowel-burnished lime 0.52, weathered lime 0.78..0.84, a wet glaze 0.38..0.50, exposed daub core 0.95, mortar 0.92.
   Fault: 0.78..0.92 (spread 0.14) is fondant. Gate `G_ROUGH_SPREAD` (`ROUGH_SPREAD_MIN`, `ROUGH_SPREAD_MIN_TIMBER`).
   Each layer's rough +- rvar/2 stays inside 0.20..1.10 (the BSDF clamps at 1.0; ROUGH_OUT_OF_RANGE).
4. **Porous minerals carry sheen: weight 0.25 (at least 0.15), sheen roughness 0.85 (at least 0.70), tint #d8d2c5.**
   The microfiber lobe is the Oren-Nayar-like chalkiness that kills the smooth Lambertian roll-off. Fault: no sheen,
   plastic. Gate `G_SHEEN_COAT` (`SHEEN_MIN`, `SHEEN_ROUGH_MIN`; codes NO_SHEEN, SHEEN_TOO_SMOOTH).
5. **Damp is a wet film, not dark paint: every damp, algae, wet, moss or rot layer carries coat 0.25..0.35 (at least
   0.15) at roughness 0.38..0.50 (at most 0.55), and the claim's coat roughness is 0.35 (at most 0.40), IOR 1.35.**
   Fault: v26's "algae and damp" layer had coat 0. Gate `G_SHEEN_COAT` (`DAMP_COAT_MIN`, `DAMP_ROUGH_MAX`,
   `COAT_ROUGH_MAX`; codes DAMP_WITHOUT_COAT, DAMP_NOT_GLAZED, COAT_TOO_ROUGH).
6. **Stone: faces rough 0.55..0.82, lime mortar linear [0.28, 0.25, 0.20] at roughness 0.92; timber: weathered oak
   silver-grey #8c857b (linear Y 0.24) against sun-baked tannin #4a3522 (Y 0.055), worn arrises rough 0.38..0.48,
   per beam +-25 percent value and +-0.12 roughness.** Fault: timber lum_std 0.022 (milk chocolate) and a rough 0.58
   arris. Gates `G_ALBEDO_CONTRAST`, `G_ROUGH_SPREAD` (claim) and `G_ROUGH_AOV` (timber lum_std >= 0.055, lesson 09).
7. **The base coat itself is multi-octave: trowel and brush modulation at 1.8, 7.5 and 28 per metre so a bare lit
   patch reads std >= 0.055** (lesson 06 sets detail 6..8 at persistence 0.65; lesson 09 measures the patch). Gate
   `G_DAUB_PATCH`.

## How to apply

- Write a lime claim's L1 as the v27 pair (#b0a898..#cbc4b4, rough 0.80, rvar 0.30), set `sheen` 0.25 and
  `sheen_rough` 0.85 and `coat_rough` 0.35 at the claim, give the damp layer `coat` 0.35 at rough 0.50, and put one
  low-roughness layer (the wet glaze 0.50 or a burnished 0.52) and one 0.95 (the core) in the stack.
- `sg.run_claim(claim)` prints the four gates' rows with the number that is off and the band it must reach.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_LIME_LUMA or G_ALBEDO_CONTRAST or G_ROUGH_SPREAD or G_SHEEN_COAT"

## Sources

- The consult on the v26 renders, fault 5 and section 2C (limewash, sheen, the roughness spread, the damp glaze).
- The v27 weathering pass (weather_v27, materials-lab line): the v27 colour pairs, sheen 0.25 / 0.85, coat_rough 0.35.
