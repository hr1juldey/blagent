# The two-stage normal chain: meso Bump, then micro Bump, into one Principled BSDF

One summed height fed to one Bump cannot carry grain on a tilted cliff: blending scalar heights by a mask makes a
plateau or a false ridge wherever the mask crosses 0.5, and the micro noise rides the same gradient as the spalls.
The reference material chains a Normal Map into a Bump. The claim compiler now chains two Bump nodes: the layer
heights (meso) into a second Bump that carries the band-limited grain (micro), whose Normal feeds the one Principled BSDF.

## Rules

1. **One Principled BSDF per material; every layer blends ahead of it (the BL_Layer group per layer).** Fault: two
   BSDFs mixed by a mask double the specular and split the roughness. Gate `G_NORMAL_CHAIN`
   (`PRINCIPLED_PER_MATERIAL` 1; code TWO_BSDF).
2. **Meso Bump: Distance 0.001 m, Strength 1.0, Height = the accumulated layer heights in mm** (spalls, mortar joints,
   adze marks, shingle splits, crack grooves). Fault: a second division of the millimetres. Gate `G_NORMAL_CHAIN`
   (`BUMP_MESO_DISTANCE_M` 0.001 m; codes MESO_UNITS, MESO_STRENGTH). Heights in metres with Distance 1.0 m is the
   one accepted alternative.
3. **Micro Bump: Normal linked from the meso Bump, Distance 0.0015 m (a 1.5 mm peak-to-peak budget), Strength 0.45,
   Height = the band-limited micro octaves of lesson 02.** Fault: two Bump nodes side by side still sum heights
   (CHAIN_BROKEN); a micro at Distance 0.001 m is sub-pixel and wiped (MICRO_DISTANCE). Gate `G_NORMAL_CHAIN`
   (`BUMP_MICRO_DISTANCE_M` 0.0015 m +- 0.0005, `BUMP_MICRO_STRENGTH` 0.45 +- 0.15).
4. **The BSDF's Normal is the LAST Bump of the chain.** Fault: the BSDF reading the meso Bump leaves the micro
   unconnected (it compiled, it rendered, nothing changed). Gate `G_NORMAL_CHAIN` (BSDF_NOT_CHAINED).
5. **At least two Bump nodes: a single summed height is the fault `SINGLE_BUMP`.** The v26 compiler had one Bump
   (Distance 0.001 m) over layer heights plus a 260 per metre micro term. Gate `G_NORMAL_CHAIN` (`BUMP_NODES_MIN` 2).
6. **Sheen and coat live on the same BSDF: Sheen Weight 0.25, Sheen Roughness 0.85, Sheen Tint #d8d2c5; Coat Weight
   per layer (a damp layer 0.25..0.35), Coat Roughness 0.35.** They are claim numbers (`sheen`, `sheen_rough`,
   `coat_rough` at the claim; `coat` per layer). Gate `G_SHEEN_COAT` (lesson 05).

## How to apply

- The gate reads a description of the compiled node tree (a probe, `describe_material`, writes it in Blender; until
  that probe lands, write it by hand from the compile you know):
  `{'principled_count': 1, 'bsdf_normal_from': 1, 'view': {'width_m': 3.5, 'pixels': 960}, 'bumps': [
  {'distance_m': 0.001, 'strength': 1.0, 'height_source': 'layers', 'normal_from': None},
  {'distance_m': 0.0015, 'strength': 0.45, 'height_source': 'micro', 'normal_from': 0,
  'frequencies_per_m': [45.0, 110.0], 'detail': [5, 3], 'persistence': [0.65, 0.65]}]}`
  then `sg.run_shader(desc)` (both `G_NORMAL_CHAIN` and `G_MICRO_BAND`).
- `height_source` is `'micro'` when the Bump's Height comes from the noise octaves, `'layers'` when it comes from the
  BL_Layer stack; `normal_from` is the index of the Bump whose Normal output feeds this one, `None` when unlinked.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_NORMAL_CHAIN or G_MICRO_BAND"

## Sources

- The consult on the v26 renders, fault 1 case C and section 2A.3 (the NormalMap -> Bump chain of the reference).
- The claim compiler (matclaim, materials-lab line): the two `ShaderNodeBump` nodes and the Sheen/Coat sockets.
