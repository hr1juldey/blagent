# The room in Blender: the next pull request (plan v2, 27 Dec 2026, after the owner's critique; v1 is the file before it)

## Goal
The interaction Nock3D proved today, inside the OPEN Blender file, with several agents in the same file at once; the parts
an indexed library of parametric geometry-node assets placed on the ELEMENTS of a control mesh; positions inside Blender
read from the mesh itself, never from a camera; the camera from the reference only.

## What made it easy today (measured)
1. Declaration, not inference: a part says where it is; 0.25 s against 3 min. 2. A loop of seconds: every fault the owner
named was one line in one template. 3. The picture judged, no gate in the loop. 4. Templates with parameters: a roof of
82 rows from four numbers; without a template the engine declined three times. 5. Materials sampled from the frame.

## The owner's model of the work (the plan is built on it)
Traditional modelling as the video does it: make the box; cut its faces into new faces; every face, edge and vertex has
an ID; on each ID place or instantiate an asset (a window on a face, posts and beams on edges, shingles instanced over a
face, a pier on a vertex). Geometry nodes were not prevalent then, but the representation is exactly GN's: a control
mesh with element IDs, and an instancing layer per element. So the blockout IS the control mesh, and the constructions
ARE the per-element assets. Positions come from the mesh elements (3D truth); a camera is needed only to make the
control mesh from a reference.

## Design
1. THE CONTROL MESH (the blockout). A coarse mesh per subject: boxes for the masses (walls, decks, roofs as prisms),
   every element carrying an ID (an integer attribute `eid` on faces, edges and vertices; names in a side table:
   `long_wall/f3` = the long wall's front face). Made from the reference by Hitch (gridcam, claims -> metres, massing)
   or by hand in Blender; after that it is the single source of truth.
2. POSITIONS FROM THE 3D. Claims attach to elements, not pixels: `on: long_wall/f3`, `along: long_wall/e7`, `at:
   porch/v2`, with relations (`flush`, `meet`, `like`, metres). Inside Blender the resolver answers them from the mesh
   (face normal, edge direction, vertex position) in milliseconds. The camera solver stays for two things only: making
   the control mesh from a video, and the held-out silhouette check. (Missing from v1; the owner's correction: "when I
   am working inside a 3D scene you have better chances of knowing the positions from the primitives than solving from
   a camera".)
3. THE ASSET LIBRARY, INDEXED BY ELEMENT KIND. Face assets (window, door, shingled slope, planked deck, daub panel),
   edge assets (post, beam, plate, sill, railing, stringer, brace), vertex assets (pier, newel, finial). Each a
   geometry-node group with metre parameters, an origin at the element (face centre / edge midpoint / vertex, axes from
   the element), an envelope test, a manifest entry (kind, parameters with ranges, the card text for the engine). Built
   as code (Claude's nodes.py pattern: mass, gable, roof slab, shingled roof, stair), adapting the owner's existing
   constructions from his .blend files where he names them; a wider library later, not now. In Blender 5.3 today: the
   MCP add-on and the live bridge are installed; no asset library is configured.
4. SEVERAL AGENTS IN ONE FILE. The bridge is the bus (not MCP: one entry at a time). Each agent owns a set of element
   IDs (claimed on a lock file); edits are per element (a patch: element -> asset + parameters); the executor applies
   patches as they come, one save one version, the viewport redraws each; two agents never touch one element, so no
   merge is needed by construction. Messages are addressed (`to: agent-3, about: long_wall/f3`); the owner's line is
   routed by the element he pressed to its owner, or to a free agent. A driver (the harness) conditions every card: the
   element's kind, the menu of assets, the crop from the reference if one exists, the ranges.
5. THE PROTOCOL ON THE BRIDGE. Selection: the bridge reports the object AND the element under the cursor (face, edge,
   vertex, its ID, its box, the view) -> selection.json. Message: the owner's line -> a message file, addressed. Each
   agent's `next` waits for a message addressed to it, changes only that element, answers with one line (`say`), and a
   save is drawn at once. `working --steps` ticks the owner's steps as their elements land.
6. THE ENGINE'S SEAT. The local model through the harness (models.OpenAI), per card: the element's kind, the asset menu
   with ranges, the crop. Measured today: names tight crops well (18 of 22); near corners of isolated parts 7 of 28;
   declines parameters from a picture 0 of 3. So: the engine names and chooses the asset; parameters inside ranges it
   can fill when the card gives numbers to choose among (a typed menu, Claude's mark 3); the driver or code sets the
   rest, until the engine is trained to the card language.

## Pass marks
- P1 Control mesh: the medieval house as a control mesh (16 masses, element IDs) in the open file from the parts file
  in under 1 s; an element query (`long_wall/f3` -> centre, normal, box) in under 10 ms.
- P2 Positions from 3D: 20 claims resolved against element IDs in under 50 ms total, zero refusals on the house (the
  same 20 from pixels today took a solver with 33 findings).
- P3 Library: 12 assets with envelope tests green (face: window, door, shingled slope, planked deck; edge: post, beam,
  plate, railing, stringer, brace; vertex: pier, newel), each placing correctly on a face, an edge, a vertex.
- P4 Several agents: three agents editing three elements concurrently in the open file; all three saves drawn; zero
  cross-talk; the owner's line routed to the right agent in 10 of 10 presses.
- P5 The house rebuilt on the control mesh from element claims in under 30 s, the owner judging by eye against the
  frame; then a second subject (a city aerial: masses by type, roofs, streets) with NO engine edit.

## Order
1. P2 the element resolver (pure code; tests on a synthetic box mesh, then the house). 2. P1 the control mesh from the
parts file through the bridge. 3. P3 the library: 12 assets, manifest, envelope tests. 4. P4 the room: selection with
element IDs, addressed messages, per-element locks, three agents. 5. P5 the house, then the city.

## For Claude at 3 p.m. (the next turn of its own conversation)
Its asset mode stands (gridcam, massing, nodes). Asks: (a) claims on element IDs resolved against the mesh, as an
extension of massing with the same refusal messages; (b) the 12 assets with metre parameters and envelope tests, each
with its element origin convention; (c) the card for an element: a typed asset menu and ranges, for a small engine.

## Not in it
No renders in the loop; no LoRA yet; no engine edits for a subject; no wider library until the house and the city pass.
