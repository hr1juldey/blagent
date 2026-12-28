# PBR ranges: physical albedo, roughness spread, chalky sheen, a wet coat, albedo contrast, by family

Every material claim carries its PBR numbers as data, and every number has a physical range. Measured evidence: one
set of materials read as matte plastic because every colour was multiplied by 0.84 or 0.86, roughness was locked in
0.78..0.92, and there was no sheen and no coat. Sun-bleached limewash is one of the brightest common surfaces (linear Y
0.48..0.68); chalky minerals retroreflect at grazing angles; damp is a water film with its own gloss. The rules below
are laws; their bands are per FAMILY, recorded in `skill_gates.FAMILIES` (a new family is a dict entry, never a gate edit).

## Rules

1. **The family is declared on the claim: `claim['family']` in ('lime', 'stone', 'timber', 'metal', 'generic', or a name
   added to FAMILIES).** Without it the name's words decide (FAMILIES[*]['keys']), else 'generic'. A family rule (a
   base-coat brightness band, masonry, sheen on porous minerals, the base coat's octaves) SKIPS with an ok row for a
   family that records no such band; the sanity set (rules 2..6) applies to every family with that family's bar. Fault:
   a claim named 'wall_alpha' silently judged by lime's numbers, or by none.
2. **Every dielectric colour (metal 0) is a physical albedo: linear Y 0.01..0.90 per colour.** Under 0.01 nothing
   reflects (carbon black reads 0.01..0.02, a soot void 0.02..0.05); above 0.90 no pigment reflects (snow, titanium
   white 0.80..0.90); a compiler clips both silently. Gate `G_ALBEDO_SANITY` (`ALBEDO_Y_MIN`, `ALBEDO_Y_MAX`; ALBEDO_BLACK,
   ALBEDO_WHITE).
3. **The albedo range reaches a deep dark: brightest / darkest linear Y over the claim >= the family's `contrast_min`:
   12:1 lime (the measured reference 22:1: a bright coat 0.55 against a wet gap 0.025), 6:1 stone (10:1 was measured),
   4:1 timber (silver 0.24 against tannin 0.055), 3:1 metal, 8:1 generic.** Exposed lime core linear [0.11, 0.075,
   0.042]; a shadowed gap [0.008, 0.006, 0.004]; straw flecks [0.38, 0.29, 0.14] at coverage 0.08. Fault: one value band
   (2..3:1). Gate `G_ALBEDO_CONTRAST` (FLAT_CONTRAST).
4. **Roughness spans matte to burnished or wet: max(layer roughness) - min(layer roughness) >= the family's
   `rough_spread`: 0.30 lime and stone, 0.28 timber and metal, 0.25 generic** (the measured reference AOV reads p5..p95
   0.11..0.55). The layers that make the spread: burnished lime 0.52, weathered lime 0.78..0.84, a wet glaze 0.38..0.50,
   exposed core 0.95, mortar 0.92. Fault: 0.78..0.92 (spread 0.14) is fondant. Gate `G_ROUGH_SPREAD` (ROUGHNESS_NARROW).
   Each layer's rough +- rvar/2 stays inside 0.20..1.10 (the BSDF clamps at 1.0; ROUGH_OUT_OF_RANGE).
5. **Porous families (lime, stone) carry sheen: weight 0.25 (at least 0.15), sheen roughness 0.85 (at least 0.70), tint
   #d8d2c5.** The microfiber lobe is the Oren-Nayar-like chalkiness that kills the smooth Lambertian roll-off. Fault: no
   sheen, plastic. Gate `G_SHEEN_COAT` (the family's `sheen` band; NO_SHEEN, SHEEN_TOO_SMOOTH). Non-porous families skip.
6. **Damp is a wet film, not dark paint, in any family: every layer named damp, algae, wet, moss, rot or glaze
   carries coat 0.25..0.35 (at least 0.15) at roughness 0.38..0.50 (at most 0.55), and the claim's coat roughness is 0.35
   (at most 0.40), IOR 1.35; rain streaks and soot are stains, not films, and take no coat.** Fault (measured): a damp
   layer with coat 0. Gate `G_SHEEN_COAT` (`DAMP_COAT_MIN`, `DAMP_ROUGH_MAX`, `COAT_ROUGH_MAX`; DAMP_WITHOUT_COAT,
   DAMP_NOT_GLAZED, COAT_TOO_ROUGH).
7. **A lime-family base coat's colour pair has a mean linear luminance inside 0.42..0.56** (sRGB about #b0a898..
   #cbc4b4; the reference reads 0.48..0.68). Fault (measured): a blanket x0.84 darkening put it at 0.29 and the stains
   could only read 2..3:1 against it. Gate `G_LIME_LUMA` (the family's `lime_y` band; LIME_DARK, LIME_BRIGHT). Apply:
   never a blanket multiplier; darken the stains and losses instead (rule 3).
8. **Family pairs worth knowing (adopted where not measured): stone faces rough 0.55..0.82, lime mortar linear [0.28,
   0.25, 0.20] at roughness 0.92; timber silver-grey #8c857b (linear Y 0.24) against sun-baked tannin #4a3522 (Y 0.055),
   worn arrises rough 0.38..0.48, per member +-25 percent value and +-0.12 roughness.** Fault (measured): timber luma std
   0.022. Gates `G_ALBEDO_CONTRAST`, `G_ROUGH_SPREAD` (claim) and `G_ROUGH_AOV` (the family's `lum_std` floor, lesson 09).
9. **The base coat itself is multi-octave: modulation at 1.8, 7.5 and 28 per metre so a bare lit patch reads std >= 0.055**
   (lesson 06 sets the family's `base_detail` at persistence 0.65; lesson 09 measures the patch). Gate `G_PATCH_TEXTURE`.

## How to apply

- Declare the family on every claim. For a lime claim: L1 as the v27 pair (#b0a898..#cbc4b4, rough 0.80, rvar 0.30),
  `sheen` 0.25, `sheen_rough` 0.85, `coat_rough` 0.35, the damp layer `coat` 0.35 at rough 0.50, one low-roughness layer
  (the wet glaze 0.50 or a burnished 0.52) and one 0.95 (the core) in the stack.
- `sg.run_claim(claim)` prints every gate's rows with the number that is off and the band it must reach; a family
  without a recorded band gets the measurement and no finding.
- To record a new family: `sg.add_family('tile', contrast_min=6.0, rough_spread=0.30, base_detail=(6, 8))`; the gate
  code does not change.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_ALBEDO_SANITY or G_LIME_LUMA or G_ALBEDO_CONTRAST or G_ROUGH_SPREAD or G_SHEEN_COAT"

## Sources

- The consult on the lime renders, fault 5 and section 2C (limewash, sheen, the roughness spread, the damp glaze).
- The v27 weathering pass (weather_v27, materials-lab line): the v27 colour pairs, sheen 0.25 / 0.85, coat_rough 0.35.
