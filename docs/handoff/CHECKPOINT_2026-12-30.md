# CHECKPOINT 30 Dec 2026 (for the next model: read this first, then HOUSE_CONTROLS.md)

Repo `/home/riju279/Documents/code/blagent`, branch main, commits 379588b .. 66f5d01 (all pushed? no: local only; push when online).
The owner is switching models. Everything below is verified by tool output in the session of 29 to 30 Dec; nothing is planned
that is not marked OPEN.

## The file

`out/room/lab/materials_v46.blend` (283 MB). v44 and the scratch `torn_try` are deleted on the owner's word (the work passed).
Backups kept (minimum): `~/.hermes/cache/scratch/keep/lab_cheap_hold.blend` (before the wear), `keep/lab_before_colours.blend`
(wear and hold, before the material rebuild). `out/room/lab/materials_base.blend` is the 28 Dec base.

Verified on v45: the erosion hold is on (object `P_terrain_ground`, Freeze Sim true, Hold Frame 60, proxy
`Erosion_Frozen_Cache`, 65,155 vertices); the frozen state hash is identical at frames 1, 30 and 150 (`4b34d3ad55`).
Whole scene about 1.4 M evaluated faces; the 20 wood members 992,006.

## What was built (all in the repo)

1. Geometry, `scripts/wood_wear.py`, group `BL_WoodWear` at the end of each wood member's stack: cup and twist 6 to 12 mm,
   ridges 1 to 2 mm, end checks, SDF torn ends on EXPOSED fibre ends only (5 mm voxel caps, grain-stretched-noise cutters sunk
   along the end-face normal before instancing, fillet, 2 cm overlap; posts keep their bearing ends whole: `End Zone m` 0),
   fibre wedges as instances carrying the member's material, attribute `torn` (1 on caps and fibres). Static: nothing of the
   timeline. PLAN tuples: (grain, subdiv, bevel, amp, end amp, warp[, end zone]).
2. The weathering family (the generalization, started): `src/blagent/scene/processes/` (`__init__.py`: registry, Ctx with
   helpers and `grain_space` in WORLD space reading `grain_dir` per member; `wood.py`: 13 processes; `CATALOGUE.md`),
   `assets/conditions/house.yaml`, `assets/recipes/oak_weathered.yaml`, `src/blagent/scene/compile_material.py`
   (`compile(material, recipe, cond, grain_axis, debug=mask)`), `src/blagent/scene/mini_yaml.py` (Blender's Python has no
   PyYAML). `grounding.wood_weathering()` now compiles the recipe; `scripts/ground_wood.py` applies fixings + compile;
   `scripts/wood_wear.py` applies geometry. Router skill `weathering-family` (profile skills, creative).
3. Cameras in `src/blagent/smith/visual_gate.py`: `stairs_detail` (walking up: eyes 1.55 m, 1.8 m before the first step,
   rot_x 61), `stairs_rail` (on the side deck at the foot of the flight), `stairs_close` (4 m). Gate flag `--no-cal`.

## Laws (each cost an hour; do not re-learn)

- A noise Fac lives in a narrow band about 0.5: stretch it to the full range or a ramp's stops are never reached.
- Grain: stretched noise in WORLD space along the fibre (per-member `grain_dir` where present); never a Wave texture; no
  Distortion on a stretched lookup; an object's scale must never set the ring width (the deck planks).
- Weathered wood is matte (0.78 bare, 0.92 silver): a glossy up face mirrors the sky and reads as cream.
- Weathering is a MASK with one knob (silver: a broad noise times the up normal), never a flat mix.
- See where a layer lands before tuning it: `compile(..., debug='grime')` renders that mask alone (the mask sheet).
- Torn ends only on exposed fibre ends; a torn cap on a bearing end reads as a floating post.
- Close-ups by walking closer, never from under or inside the structure (check the camera point against the object bounds).
- Every modifier input edit needs `obj.update_tag()`. Background Blender never bakes a simulation zone; the hold freezes the
  state and the droplet points, the scatter stays instances.
- `import numpy`/PIL fails inside Blender's Python here: compose images with Blender's own API or the gate.
- A `pkill -f` pattern that appears in your own command line kills your shell; kill by session with process_manage.

## The task list (owner's order)

A splinters (done), B wood material (done, tuned by the mask sheet), C lock (done: v45, commits), D generalization (in
progress: the wood family exists; REMAIN: the gate checks as rows (cost, macro variation, relief, recess grime, edge wear,
weather-side consistency), the stone and daub families from `weathering.py`'s kernels, a fresh-brief acceptance test),
E trees (not started: research free GN tree add-ons; one tree per kind in its own GN group, organized and hidden; instanced
onto the terrain with separate masks replacing the stand-ins; no intersections).

## OPEN (known, not fixed)

- A thin dark seam line along the back of a tread (the SDF cap's 2 cm overlap shows at some angles).
- The deck rim's torn end shows pale fibre shards under the deck (the instances point down); acceptable, judged.
- Slime and rot are barely visible in the walking view (they live at the ground line); the lowest tread darkens correctly.
- The owner's last word before switching: "after applying the correct masks you forgot grime, dust, the dark and rotten
  wood, slime and green algae": these are now processes (grime.crevices, dust.settle, damp.rot, biota.slime, biota.algae)
  and tuned by the mask sheet; confirm in a lower view (a camera at 0.5 m looking at the stringer's foot) when resuming.

## How to resume

Open v45 in Blender (cli-anything-blender only; never raw `blender -b`), or render:
`PYTHONPATH=src .venv/bin/python scripts/visual_gate.py --variants materials_v45 --views stairs_detail,stairs_close,stairs_rail --spp 64 --res 1280x720 --res2x --device CUDA --keep-model --no-llm`
Read `docs/plan/ROAD_AFTER_HOLD_2026-12-30.md`, `docs/handoff/HOUSE_CONTROLS.md`,
`docs/references/wood_weathering_rules_2026-12-29.md`, `docs/references/wood_material_research_2026-12-30.md`.
Owner's rules: English only, short numbered lines, no wide tables; compute law (GPU only through the gate); commits on main.

## Second pass, same night (owner: "continue... the multiple variations of rotten wood, variations of colour, moss and fungus that was already there in older versions has not come back")

`out/room/lab/materials_v46.blend` is now the current file; v45 stays as the locked fallback. The old material's features were
found in `scripts/weather_v26.py` (WeatherWood / WeatherShingle) and `scripts/own_materials2.py` (wood8) and came back as
family processes (all in wood.py and the CATALOGUE, in the recipe after grain.fibres): `tone.member` (per-member hue, sat,
value via Object Info Random + the network's ring_phase), `biota.moss` (green cushions low and in the joints, tufts 22/m
on 2.2/m patches, fuzz into `surface.bump`: 1.4 mm, grain relief 0.25 mm), `biota.lichen` (pale spots 22/m, 0.35),
`water.runoff` (vertical drip streaks 3.5/3.5/0.35 world, 0.4), `wear.edge` (Bevel-normal arris lightening 0.55, radius
0.035), `damp.rot` now three kinds by a ColorRamp (brown 0.25, white 0.50, black 0.80). Checks made sparse (0.72-0.80,
0.45) after the foot view showed a peppered tread; the end fuzz now only on faces whose normal lies along the fibre.
New view `stairs_foot` (cam 7.4, 8.9, 0.55; rot 73.9, 0, -97.1; 1.25 m) for the ground line. Judged equal to v45 on the
walk view; the foot view still shows the bottom tread's torn end as pale flakes (a real broken end, reads strong up close).
Commits b3e2115, a3bb570, e66a3b8, 358b5e8.

## 31 Dec, unresolved: the torn-end cut breaks open-shell members (owner's viewport: pillars gone, floorboard floating, non-manifold)

State: `materials_v46.blend` is still the working file. The experiment file was deleted; code changes are in git (5c44434 and after).
Diagnosis (measured with scripts/../scratch/gapcheck2.py on the experiment file):
1. With End Zone 0 the mask divided by zero and the body selection came out empty: floors lost their bodies, only 1 cm caps were
   left (the huge gap, the floating board). FIXED in code: the cut is guarded by an enable flag (`_ezen`), floors and door
   get end zone 0. Verified after the fix: floor_long/tall/upper boundary edges 0, torn verts 0, full extents.
2. Open-shell members cannot go through the SDF path: P_plank_porch_deck_f5 shows 37,824 boundary edges of 70,924 faces and
   6,048 torn verts, P_ridge_long_roof_A 613 boundary edges. Mesh to SDF Grid on an open shell makes garbage (the bad shape
   the owner saw). NEXT: end zone 0 for every P_plank_* and P_ridge_* (or any member whose raw mesh is not watertight:
   check with bmesh edge face counts before planning the cut).
3. The body's closing wall (Fill Curve) is not welded to the body: steps 442, porch_deck 402, side_deck 398 boundary edges
   remain. NEXT: add a Merge by Distance (1e-5) over body + wall before storing `torn`.
4. The balusters/rail (own_timber in the steps network, grain z) still get the cut; whether any of them lost their cap
   (the owner: "supporting pillars gone") must be checked per member: count raw vs evaluated faces and the torn verts in the
   rail/baluster z-range before trusting the SDF cut on network-built members.
Rule: a member only gets torn ends if its evaluated mesh is watertight first (0 boundary edges before the cut).

## 31 Dec, second pass: what was fixed, what is measured, what remains

SCRIPT scripts/wood_wear.py now: the cut is gated by an enable flag (End Zone 0 = no cut, no division by zero); the body's closing wall is welded by a
Merge by Distance (2e-5 m) that runs only when a cut happened (0.2 mm and an always-on merge collapsed bevel corners: P_door 2043 non-manifold).
Measured on the candidate out/room/lab/v47_try.blend (v46 + ground_wood + wood_wear + soil_grain):
  clean (boundary 0, non-manifold 0): floor_long, floor_tall, floor_upper, post1, post2, post3, P_plank_floor_long/tall/upper, P_door_long, P_door_tall
  steps: 19 pieces present, 8 balusters (>=1.0 m tall, 0.1 m wide) present, boundary 382, non-manifold 1
  porch_deck 397 / side_deck 397 boundary; P_plank_porch_deck_f5 boundary 9678 non-manifold 2147; P_plank_side_deck_f5 12399 / 3736
  P_ridge_* 492 to 530 boundary, non-manifold 0 to 1; total wood faces 1,176,374
So: every member WITHOUT a cut is watertight; every member WITH a cut still leaves boundary edges (the fill wall does not weld). NEXT: do not use the
GN Fill Curve wall; either close the body with a boolean/remesh (SDF union of the open body is not valid) or cut on baked per-piece geometry in Python.
The SDF cut must stay off (End Zone 0) on any member until its boundary count is 0 after the cut.

RENDER out/room/gate/_batch_*/v47_try (images ~/.hermes/images/v47t_*.png), read with the vision judge:
  - 4 m: balusters, newel, rail, stringers all there; no gap at the stair.
  - foot close: the moss tufts do NOT read as hair (only faint green stains); the soil speckle reads as flat circular dots (too regular); the pale
    jagged shards on the bottom riser are still there (the fibre wedges and the pale torn colour).
  v47_try was NOT promoted; materials_v46.blend is still the working file.

OPEN (owner's list 1 to 5): 1 moss tufts not visible (find why: check the tuft instances exist in the evaluated mesh and their material; then raise
thickness/length and the moss ramp brightness); 2 torn ends on cut members still non-manifold; 3 drops on the ground not started; 4 soil speckle too
regular (Voronoi cells read as circles: jitter, vary radius, break the grid); 5 no promotion yet.

## 31 Dec, third pass: the SDF torn-end cut is OFF everywhere (per-member redesign needed)

What the owner showed in Blender (proof_v47 viewport, stair at 4 m): jagged holes chewed through the balusters, rail and treads at the stair
ends, torn open edges. Cause: 'steps' is 19 pieces under one object bounding box, so the end-zone slab (x < 8 cm from the object ends) and its
cutters (5 cm cones every 2 cm on every face in that slab, at any height) punched through every piece lying in it; deck and ridge cuts left
unwelded boundary edges.
Change: End Zone 0 in PLAN for steps, porch_deck, side_deck, P_plank_porch_deck_f5, P_plank_side_deck_f5, P_ridge_*. Rebuilt out/room/lab/v47_try.blend
(v46 + ground_wood + wood_wear + soil_grain). Measured: ALL 20 wood members boundary 0, non-manifold 0 (steps 104,736 faces, 19 pieces, 8 balusters;
P_plank_porch_deck_f5 73,728; P_plank_side_deck_f5 104,448; floors/doors/posts clean); total wood 1,183,008 faces.
Proof in the owner's Blender: out/room/lab/proof_v47.blend (copy), objects PROOF_<name> built from the evaluated meshes, Select Non-Manifold run on
each in Edit Mode: selected verts/edges 0 everywhere (out/room/lab/proof_nonmanifold.json). Script: ~/.hermes/cache/scratch/proof_nm.py; launch
flatpak run org.blender.Blender <file.blend> --python <script> (file FIRST: with --python first the script runs before the file loads).
NEXT for torn ends: per-member cut (each piece its own end faces and its own bbox), only where the member end is exposed; revisit after the moss
and soil items. v47_try still NOT promoted (moss tufts do not read, soil too regular, pale fibre wedges still on the bottom riser).
