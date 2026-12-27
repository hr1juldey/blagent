# Blagent room harness: brief for an outside reviewer (27 Dec 2026)

Code (public, read these first; branch `harness`, commit dc49522, identical to `main`):
- https://github.com/hr1juldey/blagent/tree/harness/src/blagent/smith/room
- room_driver.py (the driver: claims, adoption, re-derivation, valley rule, rebuild, audit), templates_snippet.py (every geometry-node group built in code: Planks, FramedWall/panel, Opening, TileSlope, Stair, Walls, gable, roof solid), housekeeping_snippet.py (rebuild, audit, filing), apply_snippet.py, organize_snippet.py
- ../elements.py (the control mesh: masses with named faces f0..f5, edges, vertices; resolve(claim)), ../housekeeping.py (the folder check), ../gridcam.py (camera from the viewport floor grid), room/measure.py (frames to metres)
- SKILL.md of the harness is in the zip (the rules the owner set, the lane, Blender 5 quirks).

What it is: a medieval timber house is rebuilt in the owner's OPEN Blender 5.3 through the blender-mcp add-on (port 9876, execute_code only). The scene is derived from files: a control mesh of boxes (model_parts.json), append-only claims (claims.jsonl, last line wins per id), a tree (assemblies/masses/assets). Every construction is a geometry-node group built by code, one object per element, filed by rule, audited after every step. The reference is a 34-minute screen recording of the house being built in Blender by its author; 12 key frames and 48 stage frames were extracted; one frame (23:00) has the viewport floor grid, so its camera is solved (f 749 px, height 5.33 m, cells square to 0.1 percent) and features are measured in metres (measurements_k_1380.json in the zip).

Goal of this review: the work below should be doable by a SMALL local model (an 8B-class model) through the harness: it makes typed choices, the code does the metres, the audit is the gate. Today a large model does it by hand, slowly (the owner: ten to three on a stair, a deck and two roofs). Solve the weaknesses sharply; each item says how the result is verified.

## The weaknesses, as cases (reference and current pictures are in the zip)

1. Cycle time. A change is: edit, rebuild through the add-on (~60 s), audit, screenshots, read. Four round trips per change. Design ONE command (`--cycle`): re-derive, valley, rebuild, audit (parts, shells, internal), component pairs, four fixed screenshots, a one-line verdict, under 90 s, never adding objects to the owner's scene. Verified by: timing a template edit end to end, and `loose` staying empty.

2. The audit is blind inside shells. The stair and the walls carry their modifier on the BLOCK (not on a P_ object); their members are never tested against each other; the owner saw overlaps the audit called clean (a stale stair group, a handrail through a stringer). Also the test is axis-aligned boxes, so tilted realized members (a slanted rail over balusters with a true 1 mm gap) read as overlapping. Design a test that separates real interpenetration from box false positives (oriented boxes per instance; for realized islands an exact mesh-mesh overlap on candidates, e.g. BVH overlap), covering shells. Verified by: the stair reads 0; a deliberately intersecting pair reads above 0; the slanted rail case reads 0.

3. Stale groups. Groups built in code were reused unconditionally when finished; a changed template never reached a rebuild (five rebuilds ran a stale Stair). Now each group carries a sha of the templates file. Review it: per-group hash of its own builder's source, a test that a changed builder forces a rebuild, a half-built group rebuilt, nothing else.

4. The valley. Where two shingled roofs intersect, tiles whose centre lies within a tile's reach of the other roof's solid are not instanced (a Geometry Proximity field; a boolean on lofted tiles left slivers, and in this Blender the Mesh Boolean's intersect mode does not behave as its sockets say: unswapped it returns the prism, swapped it returns both meshes cut). Propose the exact rule (the analytic valley line from the two slope planes, tiles kept or removed whole, the open valley at most a tile wide) and a test. Verified by: 0 pairs between the roofs, the removed tile counts reported.

5. Node arrangement. The owner has Node Arrange and Node Wrangler; boards are unarranged. Give a Blender 5.3 script that arranges every group after it is built, called through the add-on lane (execute_code: no operator context by default; an opengl render wedges the queue), with the test that no two node frames overlap and links read left to right.

6. Measurement to blockout. Given the solved camera and pixel readings on zoomed crops (measure.py), produce the blockout at measured sizes in the grid's world. Open problem: the wings' depths, the back is never shown; the far gable's base runs along the view, so the plane method is ill-conditioned (it returned 31 m). Propose a method that gets the depth from what exists (the oblique frames without a grid, the roof pitch relation, the eave lines) with an error estimate. Verified by: the parts match the table within 0.1 m and a render from the hero camera overlays the reference within tolerance.

7. State model. Three files hold the truth (parts with versions, claims last-line-wins, tree), plus hand edits adopted from the live scene, plus re-derivation of every construction from its block's current box. Propose one document with a provenance tag on every number (measured, adopted, assumed, derived) and the rule engine around it. Verified by: every number in the parts file carries a tag; a hand edit survives a rebuild; a widened block re-sizes its planks.

8. Small-model interface. Define the exact contract for a small model: a vocabulary of typed claims (JSON schema), the metres computed by code, a checklist per asset (window, door, stair, railing, shingles, planks), the audit as the gate, error messages in plain words with the element id. Give the schema and three worked examples (a window on a wall face, a stair on a block, a valley between two roofs).

9. Content review (pictures in the zip: reference k_1380, s_1810, s_1830 and crops; current cur_front, cur_porch, cur_stair, cur_back_left):
   a. Porch: the posts end at a beam and the upper storey sits directly on it (covered porch) or the upper wall is set back? Give the reading with the pixels that decide it.
   b. Doors and windows: the long wing's door is on the long wall's front at its right end (the side deck runs along it); the porch's door on the tall wing's ground wall at its left end; the long wall has two windows; the upper front two narrow ones. Confirm or correct from the frames, with pixel corners.
   c. Roofs: the tall roof measures 44 degrees (rise 5.1 over a half width 5.0); the long roof's rise is 4.9 with its depth unknown (10 m at 44 degrees or 5 m at 63). Decide from the frames, with the method.
   d. Proportions: the blockout's porch is 6.0 m against the measured 6.9, its long wall 7.8 against 9.5, its deck 1.26 against 1.68, its tall ridge 10.2 against 11.7. List the blockout v4 numbers.

## Constraints
- Blender 5.3, the add-on lane only (execute_code; no render; a wedged add-on is restarted by the owner). Snippets carry their own imports.
- General rules, never per case: members that meet never share a face or a volume (1 mm); every part has a chain of real contact to the ground; a post's top carries a part that extends over it; a slab has no overhang past its outer supports; a window is fixed in its cut (2 cm larger); nothing invented: the reference is the ground truth.
- Answer as a design with verifiable outcomes per item, not prose. Under 6000 tokens.

## Zip contents
brief.md (this), SKILL.md, reference/k_1380.jpg (hero, 23:00), reference/s_1810.jpg, reference/s_1830.jpg, reference crops (ref_hero_beam.png, ref_hero_longwall.png, ref_1830_openings.png), current/cur_front.png, cur_porch.png, cur_stair.png, cur_back_left.png, cur_sheet.jpg, data/measurements_k_1380.json, data/cameras.json, data/model_parts.json, data/tree.json, data/claims.jsonl.
