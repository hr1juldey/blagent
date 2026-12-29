# The weathering family: prove first, generalize second (owner's order, 29 Dec 2026, 19:15 IST)

The owner's words: do not copy the reference, add the details that get BUILT (how it is attached, what relates to what, how
people step on it); prove the hypothesis fully on the staircase first; then, on his word, generalize. Make it easy for a
smaller model to follow and reconfigure: a shallow, cascading hierarchy. Written down so he can read it later.

## The hypothesis

Real-world look is not a material property. It is the sum of a few physical PROCESSES acting on a material under a scene's
CONDITIONS. If each process is written once as a function that reads the conditions and writes its evidence (geometry,
attributes or shader nodes), then any new brief is: a conditions file, a recipe a material, one compile call. No case scripts.

## The cascade (four levels, each one readable alone)

```
CONDITIONS   conditions.yaml   the scene's facts: sun, weather side, ground, shelter, hand reach, traffic, fixing pattern, climate
     |
PROCESSES    blagent/scene/processes/*.py   one function a mechanism; reads conditions; writes evidence; knows no material
     |          sun.bleach  water.runoff  water.splash  damp.rising  wear.contact  fix.nails  fix.screws  fix.bolts
     |          grain.checks  grain.ridges  biota.algae  biota.lichen  biota.mould  salt.efflorescence  mortar.recess
     |
RECIPES      recipes/<material>.yaml   base shader + ordered list of (process, strength, where) + silhouette entries
     |          oak_weathered  oak_indoor  limestone_rubble  lime_mortar  limewash  thatch  shingle
     |
COMPILE      scene/compile_material.py   recipe + conditions -> framed node graph (+ geometry wear on the candidates)
```

A check is the inverse of a process: it measures what the process should have produced (`gate/checks/`): scene cost,
macro variation, relief energy, recess mould, edge wear, weather-side consistency. The gate runs them as rows.

## Where the knowledge lives (no skill bloat)

1. Code: the processes (testable, versioned).
2. `processes/CATALOGUE.md`: one entry a process: mechanism in words, where it acts, its numbers, evidence frames from the
   owner's references. The catalogue is the memory; a new reference video adds an entry, never a skill file.
3. One thin router skill, `weathering-family`: when a brief involves aging, wood, stone or daub: read the catalogue, write
   conditions.yaml, pick the recipes, compile, run the gate family. Nothing else in the skill.

## The proof (done tonight, before generalizing)

`src/blagent/scene/grounding.py` + `scripts/ground_wood.py` on the stair: fix.nails (two a tread end over each stringer,
with rust stains that ran down the grain), fix.screws (a pair 3 cm inside each plank edge at every joist), fix.bolts (a
carriage bolt and washer where the beam meets each porch post), and on the three wood materials: sun.bleach with dark
valleys, biota.algae on the up faces near the ground, grain.checks, damp.rising within 0.3 m of the ground, wear.contact
at hand height. All framed in the node graph under one label so the owner can read it in Blender.

Evidence: `docs/references/wood_weathering_rules_2026-12-29.md` (33 frames of the owner's video, the physics in words).

## After the proof: the generalization, in order

1. Move the kernels of `weathering.py` (exposure, shade_of, splash, macro_pass, lichen, mould, tide) and `grounding.py`
   into `processes/` with one signature: `run(n, L, ctx) -> socket | None`, where `ctx` carries the conditions and the
   exposure sockets (position, normal, AO, height above ground, sun dot).
2. `conditions.yaml` for the house (the sun vector, the weather side, ground z, the eave shelter, hand reach, the stair
   fixing pattern, the climate).
3. Recipes for the house's nine materials, each compiling to the same node graph the case scripts produce today (pixel
   parity on the room render as the acceptance test).
4. The gate family: the six checks as rows, with the floors set from the reference frames.
5. The catalogue and the router skill. Then the staircase needs no script: oak_weathered + the conditions.
