# The road after the hold (owner's order, 30 Dec 2026, about 03:00 IST)

Written down so it survives the session. Order is his: splinters first, then lock, then generalize, then trees.

## A. Splinters (the one thing still not held)
- A. Study the frames again (`~/.hermes/cache/scratch/frames/sheet_0.png`, `sheet_1.png`, `sheet_2.png`): the general
  shape is held; the splinters are not. What the frames show: fibres tear out at board ENDS (a02, b01), are crushed and
  lifted around NAILS (a06, a07), split out of KNOTS (a10), and stand as latewood RIDGES on faces (a09, b00). Cut only
  where something broke (ends, knots); never on worn faces or arrises (there: displacement and ridges).
- A1. SDF torn ends on the dozen members (8 treads, 3 posts, rail ends, beam ends, deck rims): Mesh to SDF Grid (1 cm
  voxels) -> SDF Grid Boolean (difference) with cutters carrying grain-stretched noise at the fibre ends -> SDF Grid Fillet
  1 to 3 mm -> SDF Grid to Mesh. Static and frame-independent (no Scene Time, no simulation zone). Cost: about 8k faces a
  member, under 120k in total (the scene is at 1.44M; the wear itself added 56k). Verify: face count and a 0.5 m render
  of a torn tread end against the reference.
- A2. The Poisson-spaced wedge splinters (instances) stay only where the SDF ends do not take over.

## B. Wood material, top to bottom
Break the lighter-edge consistency (a second texture on the arris mask), silver-grey stronger at the top and damp dark
at the bottom; only what `grounding.wood_weathering` does not already carry (bleach, valleys, algae, checks, damp, polish).

## C. Lock
Commit every script, keep the hold at the chosen frame, keep the proofs (`out/room/gate/hold_proof2/`), and write the
one-page handoff of controls: Freeze Sim, Hold Frame (step one frame after changing it), Frozen State and Frozen
Droplets, the wear group inputs (Amp, Warp, End Zone, Splinters), the bake rule (the viewport bakes; background never
does), and the cost law numbers.

## D. Generalization (must survive a fresh brief)
The night's pieces become the family of `docs/design/WEATHERING_FAMILY_PLAN.md`: conditions -> processes -> recipes ->
compile, with the gate checks as each process's inverse. Proof cases: the staircase (wood) and the ground (erosion hold).
Acceptance: a new scene brief (the owner's next scene for the cinematography video) is met by writing conditions.yaml
and picking recipes, with no new case script.

## E. Trees (after the lock)
Research free geometry-nodes tree add-ons (the owner will point at some). One tree per kind, each in its own node group,
organized in the outliner and kept out of sight in every way, instanced onto the terrain with separate masks, replacing
the stand-in trees the terrain scatters now, with a spacing check so no two trees intersect.

## Facts the next session must not re-learn
- Background Blender advances a Simulation zone only frame by frame; the bake is opaque to Python; the hold freezes the
  erosion state (3,721 vertices) and the droplet points (20,000), the scatter stays instances (held, 0.13M faces).
- Every modifier input edit needs `obj.update_tag()` or the depsgraph never sees it.
- The lab file is `out/room/lab/materials_v44.blend`; the scratch copies of every step are in `~/.hermes/cache/scratch/lab_*.blend`.
