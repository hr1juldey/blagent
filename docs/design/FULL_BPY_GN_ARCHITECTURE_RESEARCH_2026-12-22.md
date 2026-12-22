# Full-bpy, Geometry-Nodes-only: the architecture research (22 Dec 2026)

Owner's brief (verbatim sense, 22 Dec 15:30 to 15:50): the asset-library approach does not scale because
arbitrarily complex objects are made out of simple things, so everything must go through Geometry Nodes
as the execution engine with a clean scene; no import or export because we are native in Blender; the
whole bpy must be covered (drivers, constraints, modifiers, physics, particles, add-ons that arrive like
Python packages); a video must decompose into what the scene is made of (boxes, plates, bowls, cylinders)
and into the recipe that made it; a whole city from OpenStreetMap, elevation and build dates must be the
same architecture. "Think and research. Research deeply. No need to act."

## 0. What already exists (read today, so this document does not repeat it)

- GNL v0 (`GN_LANGUAGE_SPEC_v0_2026-12-20.md`): a verb language over Geometry Nodes with a type algebra
  (nouns, verbs, fields, zones), an EBNF, the ~40 node types that cover 95 percent of mechanisms, a Proof
  block, the hierarchy as data (a tree of Frames compiled to `instance_on_points` with nested instances,
  ONE object and ONE modifier), and the measured token baseline (8,294 -> 4,844 -> 2,704 tokens for the
  same station; Sand3D ~338 tokens per part).
- BPY ISA v0 (`BPY_ISA_SPEC_v0_2026-12-20.md`): bpy as a RISC-style instruction set. Measured inventory:
  5,051 types, 3,258 operators in 92 categories, 56 data collections, 79 context attributes; a mechanism
  build touches about 35 data entry points, 15 measurement entry points and 0 to 5 operators. The pruned
  surface REMOVES all 3,258 operators and the context. Contract tables, a proof checker, the attachment
  grammar, Pydantic schemas.
- Sand3D lessons (`SAND3D_LESSONS_FOR_GN_2026-12-20.md`): the eight rules (head as table of contents, one
  function per part at its origin, each dimension once, placed once in a parent frame, a verb per shape).

This document adds what neither has: (1) covering the whole bpy without handing the model 140k tokens of
reference, add-ons included; (2) the generator grammar that makes arbitrary complexity out of simple
things in Geometry Nodes alone; (3) scene decomposition from video as program induction; (4) the city as
the same architecture; (5) the research map with what is measured and what is not.

## 1. The core decision: node groups are the program, Geometry Nodes is the machine

1. Nothing in a scene is a loose mesh except what a simulation baked. A scene is a small set of objects
   (one per unit or per layer) carrying GN modifiers. Repetition is `instance_on_points`; the millions
   live as instances; `realize_instances` is called only where a measurement or a bake needs real
   geometry, in a measurement copy (the pattern make.py already uses: evaluated copy, read, discard).
2. Prototypes are node groups and collections referenced by name. Data is named attributes on points
   (position, rotation, scale, plus semantic attributes: part_id, class, material_key, level_of_detail).
   The program is saved in the .blend as a text block, so the file describes itself and a person can edit
   the node groups by hand in the viewport; nothing is a compiled blob.
3. Each verb is a function that EMITS a node group with typed sockets (GNL's nouns). Sand3D compiles verbs
   to bpy mesh operations; this compiles them to GN. The eight rules stay: one function per part at its
   origin, each dimension once, placed once in a parent frame, a verb per shape, a frame per joint.

## 2. Covering the whole bpy, add-ons included, without a 140k-token reference

The ISA v0 pruned all operators because the mechanism path needs none. That is right for building, but
"cover the whole bpy" means nothing may be unreachable. The resolution is layered reachability:

4. Layer A, the core (what a model holds in context): GNL verbs plus the ~35 data and ~15 measurement
   entry points, about 12k tokens. Unchanged from ISA v0.
5. Layer B, the long tail (present in the interpreter, absent from the prompt): every one of the 3,258
   operators and every RNA property becomes a typed instruction generated at startup, with its context
   requirements made explicit as arguments (area, region, selection, mode) instead of hidden in
   `bpy.context`. The model never reads this list; it asks for it by name when a verb falls short
   ("open the operator catalogue for 'fluid'"), and gets back the few signatures that match. Reachability
   is total; the token cost is paid per question, not per session.
6. Layer C, extensions: an add-on registers its operators, panels and properties into the same RNA when
   Blender loads it. Because Layer B is generated after add-ons load, a newly installed extension (a
   Python package under `blender_ext` or the user scripts dir) appears as instructions the next time the
   ISA is generated. Nothing is written by hand for an add-on; its own documentation is attached to its
   instructions as the one-line meaning.
7. Drivers, constraints, modifiers, physics, particles: each is a data instruction with typed properties
   (the modifier's RNA) plus a relation instruction (driver expression -> property; constraint target ->
   owner; physics -> scene and modifier settings). The GN-native route is preferred wherever one exists
   (a constraint expressed as a field in a node group is editable and instanced), and the data instruction
   is the fallback so nothing is impossible.
8. Nodes as instructions: every shader and GN node is an instruction with typed sockets, generated from
   the node RNA (`bl_rna`, socket types, categories). GNL's ~40 node types remain the vocabulary a model
   memorises; the rest are reachable by name (Layer B). Coverage of Geometry Nodes is total and
   version-proof because it is read from the running Blender, not from a document.
9. The interpreter is thin: instructions are Pydantic-validated (the schemas measured at 0.019 ms), run
   through the bridge with rollback, and leave a proof record. The proof checker of ISA v0 stays.

## 3. Arbitrary complexity out of simple things: the generator grammar

The asset library cannot scale because a library enumerates results; a grammar composes them. The
execution engine is GN; the grammar is the program structure that GNL's Frame tree already carries.

10. A generator is a verb that takes parameters and a frame and emits node groups: a box, a plate (a box
    with a rim verb), a bowl (a revolve of a profile verb), a rope (a sweep along a catenary curve), a
    garment (a drape of a pattern on a form), a room, a building, a street. Generators compose: a
    building generator instances floor generators along a vertical frame stack; a floor generator
    instances window and wall generators along a rectangle; a window generator is a frame, a glass plate,
    a shutter revolve. Complexity is depth of composition, never count of objects.
11. Parameters flow as attributes. A city block is a point set with attributes (footprint, height,
    year, style); the building generator reads them per point. Change the attribute table and the
    city changes; the program does not.
12. Constraints are checked before geometry exists, on the Frame tree (GNL section 4): clearance,
    reach, bounds, support (resting on, hanging from, inside, leaning on) are matrix algebra on the
    declared tree, milliseconds. Only a tree that passes is instantiated. This is where the two days of
    the back room would have been saved: the floating bulb, the pipe through the wall and the moved drum
    are tree violations, caught before any mesh.
13. The scheduler (Infinigen's lesson, Lin et al. 2023): a scene is produced by recursive expansion of
    generators under constraints; each generator declares what it needs (a floor needs walls; a window
    needs a wall span) and what it forbids (no two windows within 600 mm); a constraint solver assigns
    parameters so that every need is met and no forbid is broken. The result is a tree, not a pile.
14. Memory and speed: instances are cheap, realized geometry is not. Level of detail is an attribute
    (distance from camera, or a static tag) that switches a generator to its low-poly group. Deep trees
    get slow to evaluate; the mitigation is to bake stable subtrees into cached attributes (point clouds
    with attributes), which is the one sanctioned "realize" path, and to profile per level.
15. The one exception: cloth and other simulations run in NeDO or Blender's solvers and enter the tree as
    cached attributes (a point cloud per frame or a rest shape plus a shape key), never as live objects.

## 4. Decomposition from video: from pixels to a program (inverse procedural modeling)

16. Stage A, camera and geometry: a multi-view reconstructor (DUSt3R or VGGT class) gives per-frame
    camera poses, depth maps and a point cloud with tracks. For one photograph (the back room) the
    camera comes from the architecture pixels (the FSpy step), which the harness already fits by least
    squares; the fit that landed outside the room on 21 and 22 Dec is a depth inconsistency of the
    shell, exactly what the solver would expose against the full nosing list.
17. Stage B, parts: open-vocabulary segmentation (SAM class) gives masks; each mask is classified into
    the generator vocabulary (box, plate, bowl, cylinder, cloth, rope, garment) and fitted with a
    primitive plus pose, size and residual. The class is decided by the residual when the label is
    unsure (a bowl fits a revolve of a profile better than a box). Prior art: CSG regression
    (CSG-Net, UCSG-Net, CSG-Stump), program induction (Shape2Prog), and RANSAC fits as the floor.
18. Stage C, relations: contact and overlap in the point cloud give the support graph (resting on,
    hanging from, inside, leaning on, attached to). This is the layout program and the input to the
    constraint check of section 3.
19. Stage D, the program: every part becomes the generator call that reproduces it in its parent's
    frame; the scene becomes one program in the ISA; the proof block carries the residuals per part so a
    person sees which parts are certain and which are guesses.
20. The hard part is induction, not the ISA. Two routes: Metropolis-style search over grammar
    parameters against the image (Talton et al. 2011), which is slow but exact and needs no training;
    and a regression head plus a language-model prior over the grammar, which is trainable on
    self-labelled data because the ISA produces unlimited pairs (program in, render out) with the
    proof block as the label. The 9B vision model is the reader of crops and the writer of programs,
    not the fitter; the fitter is arithmetic.

## 5. The city is the same architecture

21. OpenStreetMap gives footprints, heights and dates as attributes on points (a reader add-on is one
    Layer B instruction; Blosm-class importers already do the data part). The building generator
    instances per footprint with height, year and style driving its sub-generators; streets, blocks,
    facades and windows are generators one level down; the hierarchy is city, district, block,
    building, facade, window, each a group composed of the level below under constraints.
22. The scene stays a handful of objects; the file describes itself; a person edits a district in the
    viewport by editing its group. The record store of the collaboration layer (object id, owner,
    status) attaches to groups, not to meshes.

## 6. What is measured, what is estimated, what is open

23. Measured (ISA v0, GNL v0): the bpy inventory; the subset a mechanism build touches; the token
    baseline of the three programs; the proof-check cost; the Pydantic validation time; the station at
    exact 0 in one round.
24. Estimated: the Layer B catalogue size per question (tens of signatures); the generator grammar's
    token cost per level (unmeasured); the decomposition pipeline's accuracy (no measurement exists
    on our data); the depth at which GN evaluation becomes the bottleneck (unmeasured on this machine).
25. Open: (a) the camera fit of a single photograph against the full architectural pixel list, with the
    shell depths as free parameters (the joint solver exists in run_brief.py but was not converged);
    (b) a thread, rope and cloth verb with real geometry (ISA v0 open question 4); (c) whether the
    decomposition regressor should be trained on our renders or on a public primitive dataset first;
    (d) the proof record's lifetime across Blender versions (ISA v0 open question 5).

## 7. Order of build (when the owner says go)

26. Layer B generator: RNA walk to typed instructions, with add-ons loaded; measure the catalogue size
    and the per-question token cost. Days, mechanical.
27. Node instruction set from the node RNA; map GNL's 40 node types onto it and prove the station still
    builds at exact 0.
28. Forty generators compiling to GN: box, plate, bowl, cylinder, tube, sweep, revolve, rope, drape,
    array, place_on, hang_from, lean_on, room, wall, stair, window, door; each with a Frame tree and a
    proof block.
29. The fitter: planes, cylinders, spheres, revolve profiles on a point cloud, with residuals; the
    support graph from contact.
30. The program writer and the reviewer per item (the asynchronous loop of 22 Dec 15:20), on the ISA.
31. Then the 9B model, then the city, then the film.

## 8. Sources (from memory today; named for verification)

Infinigen (Lin et al., 2023): procedural generation by recursive generators under constraints.
Talton, Lou, Lesser, Tan, Kautz, Metaxas (2011): Metropolis procedural modeling, inverse procedural
modeling by sampling. CSG-Net (Sharma et al., 2018), UCSG-Net (Kania et al., 2020), CSG-Stump (Yu et
al., 2023): CSG regression from images and point clouds. Shape2Prog (Tian et al., 2019): program
induction for shapes. DUSt3R (Wang et al., 2024) and VGGT (Wang et al., 2025): feed-forward multi-view
reconstruction. SAM (Kirillov et al., 2023): segment anything. Blender: Geometry Nodes framework,
instance attributes, named attributes, the RNA and `bl_rna` introspection, extensions as Python
packages (`blender_ext`). Blosm (BlenderGIS / blosm): OpenStreetMap import. Sand3D (local repo, v1.8.0):
the eight rules and the verb layer over bpy.
