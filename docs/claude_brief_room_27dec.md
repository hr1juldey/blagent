# Blagent room harness: design brief for the planner (27 Dec 2026)

Code (public; read first; branch `harness` = `main`, commit af91f49):
- https://github.com/hr1juldey/blagent/tree/harness/src/blagent/smith/room
- room_driver.py (claims, hand-edit adoption, re-derivation, valley rule, rebuild, audit), templates_snippet.py (every geometry-node group built in code: Planks, FramedWall, Opening, TileSlope, Stair, Walls, gable, roof solid), housekeeping_snippet.py (rebuild, audit, filing), apply_snippet.py, organize_snippet.py; ../elements.py (the control mesh: boxes with named faces f0..f5, edges, vertices; resolve(claim)); ../gridcam.py (camera from the viewport floor grid); room/measure.py (frames to metres). The harness rules are in SKILL.md in the zip.

## The division of labour this design must make possible
- Executor: a SMALL local model (8B-class). It reads a short status in plain words, picks one of a few typed actions, and the harness applies it in seconds. It never handles metres, nodes or pixels.
- Planner: the cloud (you). You think long and design once; the executor runs your design many times. Every item below is a design item with a verifiable outcome.
- Detail and materials (rotting stone, grime, moss, breaking, geometric detail) are NOT the executor's job and not in this brief; a larger model does them later on top of the blockout.

## What exists and works
A medieval timber house is rebuilt in the owner's OPEN Blender 5.3 through the blender-mcp add-on (execute_code only). The scene derives from files: a control mesh of boxes (model_parts.json), append-only claims (claims.jsonl, last line wins per id), a tree of assemblies/masses/assets. Constructions are geometry-node groups built by code, one object per element, filed by rule, audited after each step. The reference is a 34-minute recording of the house built in Blender by its author; 12 key frames and 48 stage frames extracted; one frame (23:00) carries the viewport grid, its camera is solved (f 749 px, height 5.33 m, cells square to 0.1 percent) and its features measured in metres (data/measurements_k_1380.json). Hand edits in the live scene are adopted into the files; every construction is re-derived from its block's current box before each build.

## Design items (each with its verification)

1. Geometry solver loop (the core). Cross-reference the camera solution with Blender's internal geometry: after every build, project each mass's box through the solved camera onto its frame; compare with the reference (silhouette and edge distances per mass, in pixels and in metres with an error model); produce a table: mass, dimension, measured, built, difference, confidence. Then PROPOSE the fix as a typed change (move or resize one mass by the measured amount, with its consequences on neighbours). Verification: on the hero frame the table reproduces the measured table within 0.1 m; applying the proposals brings the overlay distance under 1 percent of the frame.

2. Collision detection, complete. Inside a construction (instances against instances, realized islands, shells such as the Stair and Walls modifiers that live on the block) and between objects (masses, parts, shells). The present test is axis-aligned boxes: tilted realized members with a true 1 mm gap read as overlapping, and shells are not tested at all. Design the test (oriented boxes per instance; exact mesh-mesh overlap on candidates) and the report: per element, in plain words, with the clearance in millimetres. Verification: the stair reads 0; a deliberately intersecting pair reads above 0; a slanted rail over balusters with 1 mm clearance reads 0.

3. Fix proposals without overload. From the table and the collisions, generate candidate fixes, filter them by the rules, present at most three, each with its consequence on neighbours. Breaking must be impossible by design: every action is a typed claim validated by the resolver and the rules before anything is built; a refused action leaves the scene untouched; the audit is the gate. Rules (general, never per case): members that meet never share a face or a volume (1 mm); every part has a chain of real contact to the ground; a post's top carries a part that extends over it; a slab has no overhang past its outer supports; a window sits in its cut (2 cm larger); the reference is the ground truth, nothing invented. Verification: a list of ten wrong actions (each breaks one rule) all refused with the rule named; the ten right ones applied.

4. Executor contract. The vocabulary of typed claims (JSON schema), the status text the small model reads (under 200 words), the three-option limit, error messages in plain words with the element id. Give the schema and three worked examples (a window on a face, a stair on a block, a valley between two roofs). Verification: the examples run through the resolver and the audit without a refusal.

5. Measurement to blockout, with the open depth problem. The wings' depths are not measurable from the frames (the back is never shown; the far gable's base runs along the view, the plane method returned 31 m). Propose the method (the oblique frames without a grid, the roof pitch relation, eave lines) with an error estimate. Verification: the parts match the table within 0.1 m and the hero overlay is under 1 percent.

6. Valley rule. Two shingled roofs that intersect cut each other; today a tile is dropped when its centre lies within a tile's reach of the other roof's solid (a proximity field; a boolean on lofted tiles left slivers, and this Blender's Mesh Boolean intersect mode does not behave as its sockets say). Propose the exact rule (the analytic valley line, tiles kept or removed whole, the open valley at most a tile wide). Verification: 0 pairs between the roofs, removed counts reported.

7. Group cache. Groups are rebuilt when the sha of the templates file changes. Review: a per-group hash of its own builder's source; a changed builder always rebuilds; a half-built group rebuilds. Verification: a test per case.

8. Node arrangement. A Blender 5.3 script that arranges every group after it is built, called through the add-on lane (no operator context by default; an opengl render wedges the queue). Verification: no two node frames overlap, links read left to right.

9. One state document with provenance on every number (measured, adopted, assumed, derived), replacing parts versions + last-line-wins claims + adoption + re-derivation. Verification: every number carries a tag; a hand edit survives a rebuild; a widened block re-sizes its planks.

10. Cycle time. One command: re-derive, valley, rebuild, audit, collisions, overlay table, four screenshots, a one-line verdict, under 90 s, never adding objects to the owner's scene.

## Constraints
Blender 5.3, the add-on lane only. Snippets carry their own imports. Answer as a design with the verifications above, not prose. Under 6000 tokens.

## Zip contents
brief.md, SKILL.md, reference/k_1380.jpg (hero 23:00), s_1810.jpg, s_1830.jpg, crops (ref_hero_beam.png, ref_hero_longwall.png, ref_1830_openings.png), current/cur_front.png, cur_porch.png, cur_stair.png, cur_back_left.png, cur_sheet.jpg, data/measurements_k_1380.json, cameras.json, model_parts.json, tree.json, claims.jsonl.
