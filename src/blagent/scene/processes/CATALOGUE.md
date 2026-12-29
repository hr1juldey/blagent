# The catalogue: one entry a process (the family's memory, versioned)

Each entry: the mechanism in words, where it acts, its numbers, the evidence. A new reference video or photo adds an entry
here, never a skill file. Processes live in `src/blagent/scene/processes/`; recipes in `assets/recipes/`; the scene's facts in
`assets/conditions/`. Compile: `compile_material.compile(material, recipe, conditions, grain_axis)`.

## The wood family (processes/wood.py)

| process | mechanism | where it acts | numbers | evidence |
|---|---|---|---|---|
| grain.rings | stretched noise in object space through a two-stop ramp: latewood dark, earlywood pale | the whole surface; per member where `grain_dir` exists | along 0.06 (1.2 m streaks), across 22 (3 mm), scale 14, detail 7, no Distortion; spacing varies 0.75 to 1.25; poles (0.08, 0.05, 0.025) to (0.24, 0.17, 0.10) | the Grain lesson; photo-calibrated oak; render 30 Dec |
| grain.fibres | a finer pass multiplied on top | the whole surface | across 70 (1 mm), strength 0.6 | pixelpastry rings-fibres-pores |
| sun.bleach | a MASK with one knob: silver-grey over the grain where a broad noise plus the up-facing normal say so; the grain's contrast falls under it | up faces first; one or two patches a board | 2.5 patches a metre, edge 0.45 to 0.55, up 0.4 to 1.0, knob `silver` 0.75, colour (0.27, 0.26, 0.245) | the layered-materials lesson; Maderas 2017 (oak L* drops 16 in a year); owner: "perfect mask" |
| wear.torn | fresh pale wood where a tear-out exposed the inner surfaces | the SDF caps and fibres of BL_WoodWear (`torn` attribute) | strength 0.85, colour (0.46, 0.30, 0.16) | frames a02, a06, a07, a10 |
| biota.algae | a thin green film in sparse patches on up faces near the ground | within 0.6 m of the ground | knob `algae` 0.5 times 0.45; a 50 percent film everywhere buried the grain | frame a00 (green on the up faces) |
| biota.slime | the wet green where shade and damp meet: AO high, up-facing, near the ground; wet, so smoother | under the stair, at the stringer's foot | reach 0.45, knob `algae` times 1.2, colour (0.12, 0.16, 0.08), roughness minus 0.35 | owner 30 Dec: "slime and green algae should be there in some places" |
| grime.crevices | AO inverted times a grain-stretched noise: dirt in the recesses, never a clean outline | joints, under the rail, the stringer's face | AO distance 0.08, strength 0.5, colour (0.10, 0.085, 0.07) | edge-wear-and-grime article (research 30 Dec) |
| dust.settle | pale dust on up faces, broken at the border; rain washes the open, so it holds under the shelter | under the eave, the porch ceiling | strength 0.35, colour (0.42, 0.40, 0.36), roughness plus 0.14 | "dust on top faces" (research 30 Dec) |
| damp.rot | very dark, soft, fibrous at the ground line, strongest on the weather side | within 0.15 m of the ground | knob `damp` times 0.9, colour (0.07, 0.055, 0.04), reach 0.15 | frame a00: the bottom rotting at the ground |
| grain.checks | dark lines along the grain in world space, sparse | lowest treads, the ends | threshold 0.62 to 0.70, strength 0.8 | frames a02, b01 |
| damp.rising | dark within 0.3 m of the ground | the lowest members | reach 0.32, colour (0.16, 0.13, 0.10) | the slum house |
| wear.contact | hand polish at hand height: darker, the wax of hands | 0.9 to 1.25 m | strength 0.35 | frame a04 |
| surface.roughness | one mask drives three inputs: roughness and coat from every mask above | the whole surface | bare 0.78; silver +0.14, torn -0.08, damp -0.3, polish -0.18, grime +0.1, dust +0.14, rot -0.1, slime -0.35; coat polish 0.12 | the sky lesson: a glossy up face mirrors the sky and washes the grain |

Geometry (BL_WoodWear, scripts/wood_wear.py): warp 6 to 12 mm cup and twist, ridges 1 to 2 mm, end checks, SDF torn ends
at exposed fibre ends (never a bearing end), fibre wedges as instances.

## Recipes

- `oak_weathered`: the staircase, the posts, the decks, the beams, the door: all of the above in the order of the file.

## Conditions (`assets/conditions/house.yaml`)

sun, weather side, ground z, hand reach, shelter (the eave), climate knobs (damp, algae, silver), the fixing patterns.

## Brought back from the older versions (owner, 30 Dec second pass: "the multiple variations of rotten wood, variations of colour, moss and fungus that was already there in older versions has not come back")

| process | mechanism | where it acts | numbers | evidence |
|---|---|---|---|---|
| tone.member | per-member hue, saturation and value: Object Info Random, turned per member by the network's ring_phase (one object holds many members) | the whole member or instance | hue ±0.025, sat 0.85 to 1.15, value 0.825 to 1.175 | the older wood8 gave every board its own dark/mid/light tone (scripts/own_materials2.py) |
| biota.moss | green fuzzy cushions: a patch noise, the lowest 0.8 m, more in joints (AO), a fine noise breaking the edge, a dark-to-yellow-green ramp | low on the members and in the joints | `algae` knob times 1.3, reach 0.8, colours (0.18, 0.24, 0.13) to (0.27, 0.31, 0.17), roughness +0.17 | scripts/weather_v26.py WeatherWood: moss = low × n2 × 1.4, #2f3d22; layer notes: moss in the gaps and lower courses |
| biota.lichen | pale crusty spots 3 to 6 cm, clustered, dry (above 0.4 m), on up faces | up faces and the weather side, above the ground line | spots 18 per m, `strength` 0.35, colour (0.63, 0.60, 0.51), roughness +0.12 | weather_v26.py WeatherShingle lichen #a19a82; stone_lichen spots of 3 cm |
| water.runoff | drip stains running down the vertical faces: noise stretched vertically in world space | posts, stringers, risers; stronger on the weather side | scale (3.5, 3.5, 0.35), threshold 0.56 to 0.70, strength 0.35, colour (0.20, 0.16, 0.11) | weather_v26.py streak #32291d; layer notes: drip stains run down |
| damp.rot kinds | inside the rot region a slow noise picks brown rot (dark, warm), white rot (pale, fibrous) or soft black rot: one ColorRamp, three stops | the ground line, weather side | stops at 0.25 / 0.52 / 0.80: (0.07, 0.055, 0.04), (0.50, 0.44, 0.31), (0.055, 0.045, 0.035) | owner: "multiple variations of rotten wood" |
| wear.edge | the light bare wood on the worn arrises: a Bevel node's normal against the true normal marks the edge, broken by the grain noise | every arris | radius 0.03, strength 0.4, colour (0.55, 0.47, 0.36) | weather_v26.py edge #b39c79; the owner: "your edges are lighter than the other parts" |
| surface.bump | relief into the Principled Normal: the grain's fine noise (0.25 mm) plus the moss cushions' fuzz (1.4 mm, 0.5 to 1.5×), one Bump node | the whole surface; the cushions stand proud | grain 0.25 mm, moss 1.4 mm, Bump strength 0.8, distance 2 mm, fuzz noise 160 per m | owner 30 Dec: "the moss material is not expressing itself with bump and normals, so it is just green colour, which is not real" |
