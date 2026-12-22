# The full bpy map, the language, and the repo wipe (22 Dec 2026, second research)

Owner's brief (verbatim sense, 22 Dec 16:00): if we take the Geometry-Nodes-only architecture, how much of
the repo must be wiped and cleaned, because we made junk. Map every nook and cranny of the Blender Python
API in high detail, or capabilities are left on the table: detecting what is what, placing it, and
deciding how to build it (many cubes for a wall, or one shape cut; noise on a volume for a rock, or
sculpt). Material authoring must exist, or diffusion slop wraps our meshes. Topology must be clean where
it matters, and we must know when to leave it. A thirty to forty phase full-bpy documentation analog.
The language must be as easy as Scratch or class-six Python, token efficient for agents, and as scalable
as the whole API; parametric through Geometry Nodes, with assets compounded into other networks. Should
Lean be installed to formalise it? Figure it out.

## 1. The repo audit (measured today: 254 tracked files, 17,624 lines of Python under src, 3,919 under tests, 3,373 under scripts)

What exists and what it is for:

| Part | Lines | Verdict | Reason |
|---|---|---|---|
| bridge/blagent_bridge.py | 2,964 | KEEP, trim | the single writer into Blender: script.run with rollback, file ops, camera, render passes; this is the interpreter's executor |
| plugins/make.py | 1,095 | KEEP the core, cut the rest | _run_script, the census, the realize-in-measurement pattern are the proof path; the verb-specific builders go |
| isa/notation.py, isa/compile.py | 1,978 | KEEP as the seed | the ISA v0 notation and compiler; becomes Layer A of the new ISA |
| plugins/agent.py | 589 | REWRITE | the chat loop; replaced by the item loop (per-object workers, single writer, per-item review) |
| plugins/gearbox.py | 1,280 | DELETE | the old GN-cable loop; superseded by the generator grammar |
| plugins/cards.py | 788 | DELETE | the parts-card layer of the cable era (a004/a006/a008 cards); the generators replace it |
| plugins/cycle.py | 517 | DELETE | round cycling for the cable loop |
| plugins/design.py, director.py, relations.py, geo.py, s3d.py | ~2,000 | DELETE | cable-era planning; nothing of the new architecture needs them |
| plugins/film/ (boards, cues, voice), engine/ (audio, lanes, pcode), story/vault.py | ~2,850 | MOVE OUT | film tooling, not the Blender agent; belongs to the film repo, kept intact elsewhere |
| nodekit/ (graph, verbs, rig) | ~1,500 | KEEP, becomes the verb emitter | the graph API already emits GN trees; verbs.py is the proto-GNL |
| tests/ (38 files) | 3,919 | KEEP the harness, rewrite the cases | golden tests become proof records |
| scripts/ (24 files) | 3,373 | KEEP 6, delete the rest | the cloth and NeDO verbs (drape, stack, lines, kurta) stay as the baked-cloth path; the layout scratch goes |
| docs/ (35) | | KEEP design, rewrite the rest | the 20 Dec design docs and the two 22 Dec research docs are the plan |
| room_sheet.png, room_sheet.cells.json, vault/, data/ | | DELETE | leftovers of the room and film work |
| films/ | | already removed from the tree | kept locally, ignored |

The wipe in numbers: about 9,500 lines deleted (gearbox, cards, cycle, design, director, relations, geo,
s3d, the film and engine code moved out), about 1,100 rewritten (agent), about 6,500 kept (bridge, make
core, isa, nodekit, scripts). Tests and docs stay as the memory. The repository shrinks from 17.6k to
about 7k lines before the new ISA generator and the forty generators are added.

The rule for the wipe: delete by capability, never by file age. A file survives only if the new
architecture names it in section 7 of the 22 Dec research (the build order). Everything the cable era
built for itself goes in one commit, with the design docs kept as the record of why.

## 2. The forty phases: the full bpy map as a curriculum

Each phase is one capability of Blender, and has the same four parts: the instructions it contributes to
the ISA (generated from the RNA), the verbs the language exposes (hand-written, few), the proof that says
a program in this phase is right (numbers, a golden test), and the token cost of its reference slice.
Phases run in tracks; the numbers in brackets are the order of build within a track.

Track G, geometry (the spine):
1. Frames and transforms (SE(3): position, rotation, scale; parents; the Frame tree).
2. Primitives (box, cylinder, cone, sphere, torus, plane, grid, circle) as generators.
3. Profiles and curves (poly, spline, arc, bezier, text as curve).
4. Sweep, revolve, extrude, loft, hull (the four solid verbs and their laws: poles, tips, closedness).
5. Boolean edits (cut, join, intersect, difference) in GN, with the exactness rule.
6. Deformers (bend, twist, taper, lattice, warp, displace by field) as fields.
7. Fields and volumes (noise, waves, gradients, SDF-ish fields; volume to mesh; noise on a volume for rocks).
8. Instances and collections as prototypes (instance on points, nested instances, collection info).
9. Attributes (named attributes, domains: point, edge, face, spline; attribute statistics).
10. Distributions (grid, ring, along a curve, scatter, phyllotaxis, random with seed) as the repeat verbs.
11. Mesh analysis (boundary, convex hull, dual, triangulate, split edges, merge by distance).
12. Topology control (quads, ngons, poles, degenerate detection, non-manifold detection, normals) as proofs.
13. Level of detail and realization policy (when instances become geometry; measurement copies).
14. Curves and hair (curve primitives, trim, resample, curve to mesh; the hair system).
15. Points and point clouds (the cloth cache path: point clouds with attributes per frame).
16. Simulation zones (repeat, simulation input and output; the GN-native time loop).
17. Baking and caching (attributes to point clouds, meshes to caches; the sanctioned realize path).

Track S, the scene:
18. Collections, linking and the view layer (what exists, where, for whom).
19. Objects and modifiers (the modifier stack as a program; GN in the stack; order laws).
20. Scene, world, units, frame rate, colour management.
21. Camera (lens, sensor, shift, orthographic, the projection math used for the photo fit).
22. Lights (point, sun, spot, area; the three-light proof rig for materials).
23. Render engines and settings (Workbench, EEVEE, Cycles; samples, denoise; the fast proof render).
24. Compositing and the compositor node tree (as node instructions).
25. Output, formats, the image pipeline (file formats, colour spaces, the byte proof).

Track M, materials and textures:
26. Shader nodes as instructions (every node with typed sockets; the BSDF algebra).
27. Material verbs (paint, rust, dust, wetness, wood grain, fabric weave, plastic, metal, glass, emission).
28. Procedural textures in GN and shaders (noise, voronoi, musgrave-class, wave, brick, checker; coordinate systems).
29. UVs and unwrap (smart project, cube, follow active quads; seams as instructions).
30. Baking (normal, AO, curvature, colour; the proof of a material: render under three lights against the reference crop).
31. Image textures as measured data only (photo crops projected or baked; no generated images; the rule against slop).

Track A, animation and rigging:
32. Keyframes, f-curves, interpolation, actions, NLA (time as an instruction).
33. Drivers and expressions (the driver grammar, the safe namespace).
34. Constraints (every constraint with its targets; the GN-field alternative for each).
35. Armatures, bones, skinning, weight painting (the rig verbs; the BOT_1 lessons: IK use_rotation false).
36. Shape keys and morphs.
37. Particles and physics (the legacy system and the GN hair/particle systems; cloth, soft body, rigid body as instruction groups with cached results).

Track X, the platform:
38. Add-ons and extensions as instruction packages (RNA registration after load; the per-question catalogue).
39. File and data management (libraries, appending, linking, the .blend as a self-describing file with its program as a text block).
40. Context and operators (the 3,258 operators with explicit context; the last layer, never in the prompt).

Each phase's reference slice is about 1 to 3k tokens; a model loads the track it works in. The whole map
is a document of about 60 to 80k tokens, read by the system, never by the model in one go.

## 3. How the system decides how to build something

The choice between "many cubes for a wall" and "one shape, then cut", between "noise on a volume" and
"sculpt", is not taste; it is a decision over measured properties, made before geometry exists and
re-checked after:

| Question | Read from | Decides |
|---|---|---|
| Is the target made of repeated units (bricks, planks, tiles)? | the decomposition (masks and fits: count of similar parts, period) | repeat verbs on a unit generator |
| Is the silhouette a revolve, a sweep or an extrusion? | fit residual of revolve/sweep/extrude against the point cloud | the solid verb with the lowest residual |
| Is it planar-faced with openings? | plane count and opening count | one shape, boolean cuts |
| Is it freeform (rock, cloth fold, organic)? | residual of every primitive high; local curvature noisy | field on a volume (rock) or a baked simulation (cloth) or sculpt-by-field |
| Does it need to stay editable per unit? | the owner's record (accepted, frozen, open) | units as instances, never realized |
| Is it measured or rendered close? | distance and screen size | topology class (section 5) |
| What does it cost in tokens and time? | the proof block's estimate | fewer verbs win when residuals tie |

The decision is a table of recipes with preconditions, and the proof checker runs it: each recipe names
its requires (inputs, fits) and ensures (residual, topology class, editability). Two lawful recipes with
equal residual: the cheaper one. This is the Metropolis search and the CSG regression of the 22 Dec
research, with the search space limited to the recipe table so a 9B model can hold it.

## 4. Material authoring, without slop

1. A material is a program too: shader nodes are instructions (phase 26), and the material verbs (phase
   27) compose node groups with parameters (base colour, roughness, metallic, scale of the pattern, wear
   amount, dust amount, wetness). A wall is `paint(teal, wear 0.3, dust 0.2)`; the drum is `plastic(blue,
   scratches 0.1)`; the corrugated roof is `metal(galvanised, rust 0.4, streaks along Z)`.
2. The proof of a material is a number: render the part under the three-light rig from the reference
   angle, compare with the photo crop (mean colour difference, luminance histogram distance, and the
   edge-preserving structural similarity of the pattern scale). No model judges a material; the crop does.
3. Textures are measured data only: photo crops projected by the solved camera and baked, or procedural.
   Generated images are forbidden in the pipeline (the owner's law on diffusion imagery).
4. The existing node groups (the asset packs' materials) are read as instructions: their sockets become
   parameters, so an old pack material is a verb with a version.

## 5. Topology: when clean, when left alone

Clean means: manifold, consistent normals, no zero-length edges or faces (the kurta NaN lesson), no
ngons with concave outlines, quads where a surface deforms. It costs tokens and time, so it is required
by class, and the proof block carries the numbers:

| Class | Topology required | Checks (proof fields) |
|---|---|---|
| Hard-surface part that will be cut, bevelled or printed | manifold, quads or clean ngons, no degenerates | non_manifold_edges 0, degenerate 0, normals consistent |
| Deformable (cloth pattern, garment, skinned part) | quads, poles only where flat, uniform density | ngon_count 0, pole map, density variance |
| Instanced unit seen under 200 px | none beyond manifold | face count under budget |
| Field-made rock, terrain, foliage | none; decimate to budget | face count, no degenerate faces after decimate |
| Baked cloth or sim output | as simulated; merge by distance only | degenerate 0 |
| Boolean result | manifold by construction; exact solver | non_manifold_edges 0 |

The rule: the decomposition assigns the class from the use, the recipe ensures it, the proof reports the
numbers, and a part outside its class is a FAIL before anyone renders.

## 6. The language: a mental model a child and an agent share

1. A scene is a tree of frames. A frame is "where": position, rotation, scale, and a parent.
2. A verb makes a thing at a frame: `box`, `cylinder`, `revolve`, `sweep`, `wall`, `stair`, `room`, `building`. One line, plain word, numbers with units.
3. A field describes a number over space or time: `noise`, `wave`, `gradient`, `rust`, `wear`. Fields feed verbs.
4. A proof tells the truth: every program ends with the numbers the interpreter measured (residual, intersections, floating, topology class, tokens).
5. Assets compound: anything built is a named group with a version and its proof, usable as a verb inside another network (`use window_v3 along facade`). A city is `use building_v2 per footprint of osm`. No single giant node tree: a tree of groups, each editable in the viewport.

Text and blocks are the same language: a block is a verb with slots; the text is one verb a line. No
imports, no context, no modes, no selection. The core is about forty verbs and about 12k tokens of
reference (ISA v0's number), and every capability of Blender is reachable by asking for the catalogue by
name (Layer B of the 22 Dec research). The grammar is GNL's EBNF; Sand3D's eight rules are its style
rules; the proof checker is its teacher.

Why a 9B model can hold it: the vocabulary is small and regular, the names are words, the numbers carry
units, errors name the fix (GNL section 1), and the reference slice per task is a few thousand tokens.

## 7. Do we need Lean?

8. For the build: no. The proofs that matter are numeric and checked by the interpreter on the real
   Blender: residual against the point cloud, intersections, floating, topology counts, render
   differences. A proof assistant cannot check those; the measured proof block can, and ISA v0 already
   has the checker (partition by subtree) and the Pydantic contracts (0.019 ms).
9. For the language's own laws: yes, small and late. The type algebra (frames as SE(3), fields as
   functions over domains, what a verb requires and ensures, how groups compound, the topology lattice
   of section 5) is the part a theorem prover is for: a few hundred lines of Lean 4 stating the
   invariants and proving the compiler preserves them (a program that type-checks never produces a
   floating frame or a non-manifold boolean). That is worth doing once the forty verbs exist and have
   stopped moving, around phase 12; install it then (elan, its own toolchain, nothing in the agent's
   venv), not now. Before that, the invariants live as property-based tests over the golden builds,
   which is the cheaper formalisation and already the repo's discipline.

## 8. What this adds to the plan

The build order of the 22 Dec research stands; the forty phases are its tracks. The repo wipe is one
commit by capability (section 1). The first three phases to prove are 1 (frames), 8 (instances) and 12
(topology proofs), because every later phase rests on them and the station build already exists as the
golden test.

## 9. The feature roadmap (owner, 22 Dec 16:20: one thing very well, then the next)

Inputs differ: a photograph, a video, Grease Pencil strokes, concept art. The forty phases are the API
map; the roadmap is by USER FEATURE, each one end to end, each one done well before the next starts.
A feature is done when it has golden tests, proof records, a measured token budget per task and a
measured wall-clock against a human baseline.

| Feature | Inputs | Phases it draws | Done means |
|---|---|---|---|
| F1 photo to room | one photograph | 1, 2, 3, 8, 9, 10, 12, 18, 19, 21, 22, 23, 26, 27 | the back room rebuilt from its photo with every proof green; under 30 minutes of agent time and under 40 model calls |
| F2 video to scene | a video | F1 plus 16, 32, 36 | camera track, masks over time, placements that hold over the shot; a 10 second clip to a scene in under an hour |
| F3 concept art to prop | a painting or sheet | 4, 5, 6, 11, 28, 29, 30 | a hard-surface prop at production quality with clean topology and a proven material |
| F4 Grease Pencil to 3D | GP strokes | 3, 14 plus the GP API (124 operators, phase 38) | strokes become curves, sweeps and extrusions with the stroke order kept as the program order |
| F5 mechanism | a reference and a motion | 1, 4, 34, 35, 37 | the station at exact 0, joints with ranges, the BOT_1 lessons as laws |
| F6 character and cloth | a reference | 15, 35, 36, 37 | rigged figure, baked cloth through NeDO, no floating, no intersections |
| F7 animation and film | a screenplay | 23, 24, 25, 32, 33 | a shot rendered with its proof; the film repo's flow owns the stages |
| F8 city | OSM, elevation, dates | 8, 9, 10, 13, 17 | a district built and editable, one object per layer |
| F9 organic | a reference | 7, 11, 12 | rocks, terrain, foliage by field and remesh within their topology class |
| F10 extensions | any add-on | 38, 39, 40 | an installed add-on becomes instructions without a line written by us |

Speed law: one human with agents does the work of five. The loop is the item loop (parallel workers on
single objects, one writer into Blender, millisecond local checks, review per item on change only);
its cycle is seconds, so the human's wait is a render, not a round. The budget per feature is a
product setting, shown on the page with calls used and cost.

Programs live inside the .blend: the scene's program is a text block (`program.gnl`) with its proof
record beside it (`proof.json`), and nothing else is needed to rebuild: `run program.gnl` recreates
every node group, placement and material from the text alone. Extract, diff, version and rerun are
then file operations, and the collaboration layer (records with owners) attaches to the groups the
program names.

## 10. Deployment law (owner, 22 Dec 16:30)

The language is an abstraction over Blender Python and nothing else: it runs on any Blender that ships
bpy, so installation is trivial for the user and the harness is the easy part once the infrastructure
is easy to orchestrate. Consequences, kept as laws: (1) the ISA generator, the verbs, the compiler to
node groups and the proof checker are pure Python over bpy and GN, with no compiled extension and no
required add-on in the critical path; (2) the whole infrastructure fits as text blocks in a .blend and
as one package the user drops into Blender's scripts folder or installs from an extension zip;
(3) the orchestration (the item loop, the workers, the page) is a separate, replaceable layer that
talks to the infrastructure through one interface, `run(program) -> proof`; (4) a Blender version
change moves the generated instructions, never the verbs.
