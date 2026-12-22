# EidoGraph: the harness, the failure harvest, and why we beat the Rust clones in their game (22 Dec 2026)

Owner, 22 Dec (verbatim sense): name it EidoGraph. The harness that drives EidoGraph has
not been designed properly yet; it must be multi-agent by native design; the Blender agent is
created on top of it; the skill system must be a tree, not flat files, so context does not
break; it must work without screenshots, with occasional screenshots; EidoGraph is not only
a geometry-nodes language: it will first support the whole GN, then the whole Blender.
The skill tree is capability-keyed. Take inspiration from the Geometry Nodes internal
namings to scale. Research the failure harvest from this thread's history: we have failed
royally many ways on photorealistic scenes, jet engines, random things, and burned a lot of
tokens; use the log of failures. Figure out why Bob, Sculta, VRK and the other Rust
blender-clones distill out of Blender and build so much with Fable-class models, and how we
beat them in their own game by using Blender as infrastructure, removing Blender's weakness
from the middle, and letting Blender win.

## 1. The name

- EidoGraph is the program: a .eido file. It is the program for the whole Blender scene
  (geometry, materials, animation, proofs), not only GN. GN is the first backend; the whole
  bpy is the target.
- Repo rename: blagent/gnl -> blagent/eido (module), GNL -> EidoGraph (language and docs).
  The parser, compiler, bridge, and executor keep their code; only the label changes.
  The rename lands after phase A (the GNL op impls + run CLI) commits, so the worker is not
  mid-file.

## 2. The failure harvest (from this thread, not impression)

Every failure in the photorealistic and mechanism work has the same five shapes. They are the
reason the strong model was in the loop, and they are what the harness removes:

1. The screenshot loop. Build, render, look, guess a number, edit, re-render. Measured in the
   market-proof plan: 47 to 76 model calls per build. Target: four.
2. Taste as the accuracy source. Numbers invented instead of read. The station had 13
   floating parts because no number was sourced. Law: every number carries provenance or the
   build is refused (no-creative-freedom law, 20 Dec).
3. Proxy validation. A scalar distance read success while the geometry was wrong (the BOT_1
   lesson, measured across ~30 passes). Law: the gate is task-truth and must be able to FAIL,
   on the real quantity.
4. Reading the implementation. The model read hundreds of lines of geo.py, make.py, rig.py on
   every run. Law: closed kernel; the model sees signatures and the verdict, never the body.
5. No proof record. Each run was a new build, not a regression test. Law: every build records
   a fingerprint (faces, bounds, exact per state, float list); the next run is a regression.

These five are the defects we removed from the middle of Blender. They are not Blender's
defects; they are our loop's defects. Blender's own defect is the surface (3,258 operators,
context, selection, modes). The harness replaces the loop and the surface, not the engine.

## 3. Why Bob, Sculta, VRK win their game, and where we beat them

From BOB_INTERNALS (20 Dec) and the Sand3D study:

- They share one machine: a tiny proved kernel (closed solid, range, file container), a
  one-screen language with did-you-mean errors, per-part checks that run in the binary, and a
  measured token cost per release. Bob's bench: 407x/192x vs Blender, 4.3x/1.9x vs Sculta.
- Their limit is our opening: they check a part, they cannot do an assembly. No attachment
  grammar, no contact-by-construction, no joint types, no scene tree with parentage, no rig,
  no Geometry Nodes instancing, no live Blender, no drivers, no modifiers, no physics, no
  add-ons. Their language is mesh editing plus measure. Ours will be the whole bpy.
- The difference of substance (the 18 Dec diagnosis, verbatim): "What sculta and VORK have and
  blagent lacks is not intelligence. It is a SOLID GEOMETRY KERNEL. Their primitives are closed
  solids and their operations PRESERVE closure. Watertight is a property of the data
  structure, so anything complex is just composition. In Blender, watertight is an emergent
  accident of careful placement. Correctness was riding on eyeballs."
- So we beat them in their game by: (a) putting a proof layer (exact clash, true floating,
  contact by joint type, topology class) under Blender that they do not have, so a build that
  breaks a seal refuses like a type error; (b) letting Blender win at what it alone does:
  shading, modifiers, simulation, drivers, the viewport; (c) removing the five loop defects
  above so no strong model is needed in the loop.

## 4. The harness, multi-agent by native design

Three layers, each useful alone (the owner's 20 Dec ruling, verbatim in the market-proof plan):

1. LAYER 1, any goal harness (Claude Code, Hermes, anyone's cloud). Goals with acceptance
   numbers. It never sees nodes or geometry; it passes a goal down, reads a verdict up.
2. LAYER 2, the EidoGraph agent: the product core, harness-agnostic (a repo + a skill tree).
   It owns the skill tree, runs the deterministic loop, and holds the cactus compute stack
   in-process with zero tokens: the compile, the exact census, the floating probe, the golden
   fingerprints, the sheet renders. It hands Layer 1 only a verdict table.
3. LAYER 3, the Blender worker: headless (9843) and live (9841, the owner's). It executes the
   compiled EidoGraph program through the nodekit. No LLM.

Native multi-agent shape (the new design, filling the gap the owner named):

- One writer. The only role that mutates the scene is the writer; it is a single thread into
  the bridge (the single-writer law from the bridge doc: one writer into Blender, script.run
  with rollback).
- N readers, one per object. Each reader is a deterministic census of one part against its
  proof block: residual, floating, clash, bounds. Readers produce numbers, never images.
- A reviewer per item. On change only, the reviewer reads the reader's numbers and the verdict
  table, and either accepts or sends a specific named part back with the number that failed.
- The journal is shared memory. Roles do not pass screenshots to each other; they pass a
  program diff and a proof record. The journal (SD §7: the transaction spine) is what a new
  agent reads to resume, not a conversation.
- Agents escalate to a human on data, not on time: more than 40 numbers invented in one part
  (the Sand3D "fought the library" signature), a hand-written probe instead of the census,
  three fix rounds failed, or a child silent for three minutes.

## 5. The four-model-touch loop (the actual speed mechanism)

Per build, exactly four LLM calls, each named, and nothing else:

1. PLAN. The goal becomes an EidoGraph pack. One call.
2. FIX. The verdict table comes back; the agent applies a rule from the skill tree, not a
   screenshot. One call, bounded to three rounds per class; still failing is a real
   constraint conflict and goes to the owner with the two numbers (the market-proof rule).
3. LOOK. One vision call, only to answer "does this read as the reference." Allowed only
   after the numeric gates pass. This is the one screenshot; the count is a budget on the
   page, like model calls.
4. RECORD. The fingerprint and the resume paragraph. One call.

Stop signals fire on data: child silent three minutes; more than 40 numbers; a hand-written
probe; three fix rounds failed.

## 6. The capability-keyed skill tree, with the Geometry Nodes namings as the spine

The tree is keyed by capability. Each capability node names the Geometry Nodes node that is
its machine, so the tree cannot drift from what Blender actually does, and a new model can
scale because the key is the node, which is stable across Blender versions (the nodekit
adapter is the only thing that knows node identifiers, per the master plan §3).

A node in the tree is one capability:

- name: the capability key, taken from the GN node taxonomy (Transform/Parent, Instance on
  Points, Mesh Boolean Exact, UV by Projection, the two-bone or FABRIK rig kit, ...)
- verbs: the EidoGraph verbs it emits (frame-and-place emits at/on/parent; repeat-by-unit
  emits fin/array/scatter; solid-by-revolve emits revolve/loft; ...)
- node: the GN node it lowers to (the spine)
- requires: the preconditions, in the recipe-table form (inputs, fits)
- ensures: the proof fields, as numbers (residual, non-manifold 0, topology class, tokens)
- example: one worked program under the eight Sand3D rules
- proof: the golden fingerprint this capability must reproduce

An agent working on a wall loads the path from root to repeat-by-unit: a few thousand tokens,
not the whole tree. The tree is a manifest with a parent pointer and a per-node token budget,
both shown on the page.

Authoring standard (the owner asked for "if you want to create a skill, this is how"): to
add a capability, add one node: name, verbs, node, requires, ensures, one example, its proof.
Tie it to the verbs and the example in each case. That is the whole skill; it is not a flat
file, it is a node in the tree, and the tree is what the agent loads.

The four tracks from the full map become the tree's top-level branches:

- G geometry (phases 1 to 17), S scene (18 to 25), M materials (26 to 31), A animation and
  rigging (32 to 37), X platform (38 to 40).
- The spine under each branch is the GN node name, so the branch grows by adding nodes, never
  by rewriting a flat document.

## 7. What the harness removes from the middle, stated as the win

Blender's weakness is not the engine; it is the surface: 3,258 operators, context, selection,
modes, and our screenshot loop. The harness removes the surface and the loop, not the engine.
Blender still does geometry, modifiers, simulation, render. We stop handing the model the
whole surface and hand it the capability tree, the compiled program, and the verdict. That is
"remove the weakness from the middle and let Blender win": the weakness is the interface and
the loop; we replace both, keep the machine.

The Rust clones cannot play this game: they have no assembly proof layer, no live Blender, no
whole-bpy reach, no instancing. We take their proved-kernel discipline (the tiny kernel:
is_closed, gap, empty intersection, containment, fingerprint) and run it over Blender's
whole surface, which is why we beat them at their own mesh-editing game and then leave the
game entirely.

## 8. What is built versus what is design

- Built and green: parse, compile, bridge, executor; 157 tests; clock.eido to 25 ops.
- Building now (worker, do not disturb): the GNL op impls, the check.* gate predicate, the
  blagent run CLI (phase A).
- Design, not yet code: this harness (sections 4 to 6). It is a system contract, so it does
  not land as code while the op impls are mid-file.
- After phase A commits: rename blagent/gnl to blagent/eido (module) and GNL to EidoGraph in
  the docs; then arm the pair that builds Layer 2 (the skill-tree manifest and the
  four-touch loop over the existing census and floating probe).

## 9. The Blender-weakness dig (independent of the worker)

The owner allows digging the Blender source and the sample .blend files to extract the
weaknesses, independently of the worker. Targets: the operator surface and context (why the
model must read 140k tokens), the depsgraph read path (why measurement is cheap once
realized), the GN node taxonomy (the spine), and the sample files under
~/Documents/code/blagent/assets/ (the real .blend corpus to measure against). Result lands
as a second design doc, BLENDER_WEAKNESS_DIG_2026-12-22.md, and feeds the spine and the
proof block.
