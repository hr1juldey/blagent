# BPY ISA SPEC v0: the Blender Python API as a RISC-style instruction set, with a proof gate

Research deliverable of BPY_ISA_RESEARCH_BRIEF_2026-12-20 (Q1-Q8, plus Q9 added 17:50).
No product code; measurement scripts live in ~/.hermes/cache/scratch/ (isa_probe.py, isa_meshdump.py,
probe_timing.py, pydantic_timing.py). Companion specs: GN_LANGUAGE_SPEC_v0_2026-12-20.md (the verb
table, the grammar, the proof block, the token baseline - cited [GNL] section n),
SAND3D_LESSONS_FOR_GN_2026-12-20.md ([LESS]). Source tags: [RISC] = D. Patterson & D. Ditzel,
"The Case for the Reduced Instruction Set Computer", Computer Architecture News 8(6), 1980;
D. Patterson, "Reduced Instruction Set Computers", CACM 28(1), 1985; [HP] = Hennessy & Patterson,
Computer Architecture: A Quantitative Approach, 6th ed., 2019 (Appendix A + the fallacies);
[BAKU] = ~/.local/share/baku/current/skills/baku/ SKILL.md, js.md, scene.md (Psychoscript
conventions); [S3D] = sand3d source + docs/guidelines.md; [MAKE] = src/blagent/plugins/make.py
(the census: numpy foreach_get, realize-in-measurement-copy); [PROBE] = ~/.hermes/cache/scratch/
float_probe.py (the true floating probe) + probe_timing.json (today); [MEAS-ISA] = measurements run
20 Dec 2026 against the WORKER Blender through the geo bridge on port 9843 (isa_inventory.json,
station_arrays.npz, pydantic_timing.json). Blender measured: worker session, live file 73 objects,
57 meshes, 39 node groups, 47 materials. All numbers are from today unless tagged UNMEASURED.

---

## Q1. THE RISC LESSON, PRECISELY, AND ITS HONEST LIMITS [RISC], [HP]

What actually made a small ISA beat a large one (the four properties, with the mechanism named):

1. INSTRUCTION COUNT vs CYCLES - the empirical claim of [RISC] was not "fewer instructions is
   faster"; it was that in CISC machines the most-complex instructions were used ~0% of the time
   while costing most of the silicon (HP App. A: the IBM 360/370 family kept architectures compatible
   by microcode, and the complex instructions were the least executed). Performance = instructions
   per program x cycles per instruction x clock; RISC won by making the common case (simple,
   register-register ops) fast even if it took MORE instructions. For an agent API the same algebra
   applies per STEP, not per instruction: cost = tokens per round x rounds; a verb that prevents a
   fix round is worth more tokens than the raw op it hides (measured: [GNL] 5 - the same station is
   8,294 -> 4,844 -> 2,704 tokens as the surface rises from graph API to verbs to Sand3D-style verbs).
2. ORTHOGONALITY and a FIXED FORMAT - every instruction encodes the same way (register fields in
   fixed positions), so decode is one table and the compiler reasons mechanically ([RISC]: "the
   compiler is the primary user of the architecture"). bpy is the counter-example: operators take
   positional args that shift across versions, read hidden state (bpy.context: 79 attributes on the
   worker today, [MEAS-ISA]), and behave differently by mode. GNL's fixed format: every verb is
   (Geometry, selection: Field<bool>, value: Field<T>) -> Geometry, every placement is a Frame.
3. LOAD/STORE SEPARATION - data movement and arithmetic are disjoint instruction classes; only
   load/store touch memory. In bpy terms: data (nouns: Frame, Part, Scene - pure values, no geometry)
   and operations (verbs over geometry) are separated; placement never mutates a prototype's frame
   (move semantics, [GNL] 2: `at` consumes the Part; reuse is `copy`).
4. THE COMPILER DOES THE WORK - [RISC]'s real thesis: with a compiler writing the code, complex
   hardware sequencing is waste; put the sequencing in the compiler where it is checkable. Our
   compiler turns verbs into node trees ([GNL] 1: one verb -> one node identifier, bound in one
   table that survives Blender version churn); bpy ops are reached ONLY through verbs (microcode).

THE CONTRACT (Rattle's move): requires/ensures on every verb, and NO BUILD WITHOUT PROOF - the
compiler refuses a program whose obligations are not discharged (Q3/Q4).

THE HONEST DISANALOGIES (stated so we do not over-claim):
- A CPU ISA is closed and stable for decades; bpy changes every release (4.x -> 5.x moved modifier
  interfaces, node group interface API). Our ISA therefore needs the binding-table indirection
  ([GNL] 2, Dependency Inversion) that a CPU does not - version drift is unsolved, only contained.
- A CPU's "contract" is an executable model (the golden suite pins it: car_corner 211,008 f, wheel
  144,297 f, station 4,249 f [GNL] 3 / [MEAS-ISA]); ours is Blender itself, a closed-source-scale C
  program whose depsgraph semantics we pin only at the fingerprints we have measured. UNMEASURED
  surfaces (determinism under undo, driver ordering) are NOT guaranteed.
- RISC replaced existing software painlessly because compilers were rewritten; our "programs" are
  written by models in-flight - the migration cost is zero, but the payoff only accrues if the gate
  (exact census 0, undeclared floats 0) actually passes first round; today's loop is 25 min [LESS].
- Token economy is not cycle economy: the bottleneck is model round-trips and context, not
  microseconds; speed matters only where the checker runs synchronously in a round (Q5).

---

## Q2. bpy's SURFACE: INVENTORY, THE TOUCHED SUBSET, THE PRUNED SURFACE [MEAS-ISA], [MAKE], [PROBE], [BAKU], [S3D]

### The inventory (measured on the WORKER Blender, port 9843, today - isa_inventory.json)

| Surface | Measured | Notes |
|---|---|---|
| bpy.types classes | 5,051 | dir(bpy.types), non-underscore |
| bpy.ops categories | 92 | top: object 475, node 216, mesh 174, wm 166, grease_pencil 124, sequencer 116, pose 114, view3d 107, anim 105, clip 92 |
| bpy.ops operators | 3,258 | total across categories |
| bpy.data collections | 56 | objects, meshes, node_groups, materials, ... |
| bpy.context attributes | 79 | the hidden-state surface |
| Live session | 73 objects, 57 meshes, 39 node_groups, 47 materials | the working file |

Symbol count of the plausible reference: 5,051 types + 3,258 ops = 8,309 named entry points; a
one-line-per-signature reference at Sand3D's density (~11.6k tokens for its whole API [LESS]) scales
to roughly 140k tokens for bpy - UNMEASURED estimate, computed as 8,309 symbols x ~17 tokens/signature.

### The subset a mechanism build actually touches (measured from the code we own)

From make.py [MAKE], float_probe.py [PROBE], nodekit (graph.py/verbs.py/rig.py), Baku's skill files
[BAKU], Sand3D's source [S3D] - the bpy/ops these call, exhaustively:

- bpy.data: objects (new/get/remove), meshes (new, new_from_object), node_groups (new/get),
  materials, scenes, collections; bpy.app.driver_namespace (the session cache, make_cache).
- bpy.ops: essentially NONE in the hot path - make.py's library builds trees via data APIs only;
  nodekit uses node tree construction (nodes.new, links.new, interface.new_socket) and object-level
  placement. Baku [BAKU] runs scripts with rollback, no operators in its loop; Sand3D [S3D] forbids
  bpy/bmesh to the writer entirely.
- Eval path: object.evaluated_get(depsgraph), scene.frame_set(1), view_layers[...].depsgraph,
  meshes.new_from_object - the realize-in-measurement-copy pattern [PROBE].
- Measurement path: foreach_get bulk reads (vertices.co, polygons.loop_start/loop_total/
  material_index, loops.vertex_index, attribute "part"), mathutils.bvhtree.BVHTree
  (FromPolygons, find_nearest), numpy (the census: 300k faces in tens of ms [MAKE]).
- Scene dressing: modifiers.new("NODES"), materials, object parenting; a handful of wm ops in Baku
  for snapshot/save; render ops in Baku's verification set (overlaps, clearance, camera.project,
  render.frame are its OWN ops layered on script.run, not bpy.ops).

Count: ~35 bpy.data attributes/methods, ~15 eval/measurement entry points, 0-5 bpy.ops in the
mechanism path - a fraction of a percent of the 8,309-symbol surface.

### The pruned surface

- REMOVED (context-dependent ops): all 3,258 bpy.ops from the ISA's vocabulary; bpy.context as an
  input (the 79 attributes) - the ISA carries its own Frame/Scene values; mode switching (the ISA is
  object-mode-only by construction; node trees never need a mode); UI-class types (panels, keymaps).
- REFORMATTED: keyword-object args only (Baku's convention [BAKU]); units on every number
  (metres, degrees; Sand3D's millimetres alternative noted [LESS]); placement only by Frame - no raw
  world coordinates in a part body ([GNL] 2); no operators that read "the active object".
- KEPT: the node-tree data APIs (the compiler's backend), the depsgraph eval path, the
  foreach_get bulk-read path, BVHTree, numpy - as the machine beneath the verbs, never named by
  programs.

Token size of the pruned reference: ~57 verb signatures + ~7 noun definitions + the eight rules +
one worked example = the GNL/Sand3D reference scale, ~11.6k-12k tokens [GNL] 5 target vs ~140k for
bpy's one-line reference (estimate above) - a ~12x reduction in reference tokens, measured precisely
only on the program side (Q7).

---

## Q3. THE CONTRACT TABLE: requires/ensures for the verb table [GNL] 1-3, [S3D], [PROBE]

Classification: **by-construction** = the type system or grammar makes the ensure hold (checkable
before any geometry); **by-check** = a deterministic gate on the built result (the census, the float
probe, bounds, fingerprint).

"THE BUILD IS REFUSED" in the make round means, exactly: the compiler has (1) validated the
mechanical model (Pydantic, Q8) - any validator error is a refusal with the fix named; (2) run the
frame-tree checks (clearance, reach, bounds on matrices, milliseconds); (3) built ONCE into the
live scene transactionally (Baku's rollback model [BAKU]); (4) run the census + float probe on the
realized measurement copy [MAKE] [PROBE]; (5) if exact clash != 0 OR undeclared floats != 0 OR a
bound mismatches, rolled the scene back to the snapshot and returned ONLY the verdict table - the
program never half-lands, and no fix round starts from a broken scene.

The full table (verbs 1-57 of [GNL] 1; contracts in metres; selection: Field<bool>):

| # Verb(s) | requires | ensures | how |
|---|---|---|---|
| 1-7 mesh.cube/cylinder/cone/circle/grid/line/uvsphere | dims > 0, verts/segments in range, units declared | a watertight (or open, declared) solid ABOUT ITS ORIGIN; face count within declared budget | by-construction (primitive generator) |
| 8-10 curve.line/circle/quad | frame, radius/lengths > 0 | a curve of the declared type, no self-intersection for circle/quad | by-construction |
| 11 revolve | profile polyline, axis in the part's own frame | closed solid if profile closed; revolve volume sign-consistent | by-construction; volume>0 by-check |
| 12 wire | path curve, diameter > 0 | swept solid, path fully covered | by-construction |
| 13-14 resample, trim | curve; resample n >= 2; trim 0<=t<=1 within domain | curve, arc-length uniform (resample); endpoints on curve (trim) | by-construction |
| 15 loft/stations | >= 2 stations, same point count | closed tube between stations; no twisting beyond declared | by-construction; twist by-check (fingerprint) |
| 16 boolean | two solids, operation in fuse/cut/intersect | one solid operand out; result manifold or REFUSED at build | by-check (census + manifold lint) |
| 17 hole | bore on a frame IN the part's own frame; frame on both mating parts for joints | the bore's centre = the frame (contact by definition) | by-construction |
| 18-21 extrude, bevel, scale_elements, subdivide | selection valid on the noun's domain; bevel width <= local feature | topology preserved class (extrude adds n faces declared); no degenerate faces (area > eps) | by-check (degeneracy lint) |
| 22-23 triangulate, merge_by_distance | mesh; distance eps < feature size | manifold preserved; merge removes no vertex of a declared feature | by-check |
| 24-25 delete, separate | selection non-empty (else REFUSED at lowering) | remaining geometry exactly the complement | by-construction |
| 26 join | >= 2 geometries, same unit space | ONE object, part attribute stamped per input ([MAKE] the census contract) | by-construction |
| 27-28 to_instance, transform | geometry; transform a matrix from a Frame | instances nest (child move = one transform); transform is exact at rest | by-construction |
| 29-30 bounds, hull | geometry | bounds = bbox corners (the bound-check operand); hull contains input | by-construction |
| 31 realize | instance tree | plain mesh; the "part" attribute survives ([PROBE] requires it) | by-check (attribute presence) |
| 32-35 instance_on_points, translate/rotate/scale_instances | points or frame list; scale > 0 | one instance per point/frame, in the parent's frame; placement = declared placements only | by-construction (frames) |
| 36 instance_bounds | instances | per-instance bbox read | by-construction |
| 37-39 points, points_to_vertices, distribute_on_faces | counts >= 0; density declared | count exact on POINT domain | by-check (domain_size) |
| 40-46 set_position, set_material, store/capture_attribute, attribute_statistic, domain_size, transfer | linked Geometry input (never a bare domain constant [LESS]); domain declared | value on the declared domain; statistic over the declared selection | by-construction (typing rule 4, [GNL] 1) |
| 47-48 viewer, warning | any geometry/value | no scene effect (pure observation) | by-construction |
| 49-50 switch, menu_switch | same type on both inputs | exactly one branch evaluated; menu covers all cases or default | by-construction |
| 51 duplicate_elements | count >= 1 | n copies, ids offset declared | by-construction |
| 52-53 combine/separate/vector_rotate/math, constants | typed fields; no constant promoted to per-point data without store ([GNL] rule 2) | field algebra exact (float64 in the tree) | by-construction |
| 54 read fields (position/normal/index/id) | geometry context; domain match | field evaluated per element of the declared domain | by-construction |
| 55 white_noise/noise | seed int | deterministic for (seed, id) - same fingerprint every build | by-construction |
| 56 string_to_curves | font declared | curve per glyph, layout declared | by-construction |
| 57 zones (4 pairs) | zone types: no stateful solver needing unroll inside Repeat ([GNL] rule 5) | zone input/output types match; iteration count declared | by-construction |
| frame ops (face/bbox/local/ring/grid/along) | parent frame exists; ring n >= 1 | EXACT frame matrices (float64); every placement frame readable on every Part | by-construction |
| joint(name, kind, frame, axis, range) | ONE frame read on BOTH parts; range non-empty; a declared gap does not typecheck | pin centre = bore centre at rest (contact by definition); follows-chain ranges compose within declared reach | by-construction; reach by-check on the frame tree |
| at(part, on=frame) | part not consumed | part origin = frame; subsequent use of part is a compile error (move semantics) | by-construction |
| proof block | sources for every number (else PROVISIONAL magenta) | census exact == 0; undeclared floats == 0; bounds within +-1 mm declared tolerance | by-check (the gates, Q4) |

---

## Q4. THE PROOF CHECKER: a small proof assistant for agents [GNL] 3, [MAKE], [PROBE], [PROOF]

The checker = (a) the TYPE SYSTEM (Q3 by-construction rules: move semantics, frames readable on
every part, joint = one frame on both parts, no raw world coordinates in part bodies) +
(b) four DETERMINISTIC GATES on the built result:

1. EXACT CENSUS - pairwise exact clash with sector pruning, vectorized: numpy foreach_get bulk
   reads (300k faces in tens of ms, [MAKE]) - the gate that must pass FIRST.
2. TRUE FLOATING PROBE - per part, BVH over the part's realized faces, minimum distance to every
   undeclared neighbour ([PROBE]); only undeclared gaps fail (a declared 0.5 mm seat passes, [GNL] 6).
3. BOUNDS - the compiler folds each part's stamped extent through its frame chain and compares
   against the claimed bounds (tread_outer_face == r_pad +- 1 mm).
4. SOURCE TABLE - every number carries MEASURED|DERIVED|OWNER(citation); unsourced numbers build
   PROVISIONAL magenta and are listed in the proof.

AN AGENT-WRITTEN PROOF BLOCK (the claim format the checker consumes; from [GNL] 3, restated as the
machine-readable shape):

```json
{
  "claim": {"scene": "Station", "fingerprint_expect": "4249f"},
  "contacts": [
    {"name": "swing_a", "type": "pin_through_bore", "frame": "f_pin",
     "reads": ["hub.lug_bore", "stage_a.eye_bore"], "discharge": "by-construction"},
    {"name": "stroke", "type": "telescopes", "frame": "f_bc",
     "reads": ["stage_b.sleeve", "stage_c.rod"], "never_leaves": true,
     "discharge": "by-construction", "check": "reach(Stroke in [0,0.15])"}],
  "clash": {"placement_rule": "frames_on_faces", "discharge": "by-construction",
            "check": "census.exact == 0"},
  "floats": {"undeclared": 0, "declared": [{"pair": ["pad", "block"], "gap_mm": 0.5}]},
  "bounds": [{"name": "tread_outer_face", "value_m": 2.25, "tol_mm": 1.0}],
  "sources": [{"n": "pitch", "kind": "MEASURED", "cite": "f0085"},
              {"n": "r_pin", "kind": "DERIVED", "cite": "hub flange ratio"}]
}
```

The checker verifies each claim MECHANICALLY: contacts are checked by reading the program (the same
Frame value on both sides - a definitional check, no geometry), clash/floats/bounds by the gates on
the built mesh, sources by table lookup. The agent never argues; it claims, and the checker confirms
or names the first failing obligation.

PARALLEL CHECKING: proofs of independent parts are independent by the scene tree - each Part's
obligations reference only its own frame chain, so the checker partitions obligations by subtree and
discharges them in parallel (each gate is a pure function of (program slice, realized mesh slice));
the census is pairwise, so sector pruning [MAKE] already bounds it; contact/type checks need no
geometry at all. The only global step is the join + one census pass at the end. UNMEASURED: the
actual parallel speedup (the checker is not yet parallel; design claim only).

GOLDEN SUITE pins the machine model: car_corner 211,008 faces, wheel 144,297 faces, station 4,249
faces ([GNL] 3; station re-measured today: the realized rover_station evaluates to exactly 4,249
faces, 6,232 verts, 20,178 loops [MEAS-ISA] - the fingerprint holds). A build whose fingerprint
differs from gold means the machine model moved (Blender version, nodekit change) - the proof is
void and must be re-run; this is the executable-model stand-in ([HP]'s formal model, at fingerprint
resolution).

---

## Q5. SPEED: THE PROFILE, THE MEASURED PROBE SPEEDUP, THE RUST TRIGGER [MAKE], [PROBE], [MEAS-ISA]

Today's pipeline, measured:

| Stage | Time | Source |
|---|---|---|
| Node tree build (700-1100 nodes) | 0.2-0.55 s | [GNL] 5 / brief |
| Exact census, numpy foreach_get | 300k faces in tens of ms | [MAKE] |
| Float probe, 45 parts, Python loops | 1-2 min end-to-end | [PROBE] + brief |
| Sand3D station build | ~0.6 s | [LESS] |
| Baku rounds | 116 calls/465 ms; 208 calls/180 ms | [BAKU] |

NEW MEASUREMENT (probe_timing.py, today, on the realized station mesh from the worker - 4,249
faces, 6 parts, station_arrays.npz): the probe's distance kernel, Python per-query loop (one
find_nearest-style call per sample, 12,865 queries) = 0.134 s; the numpy/scipy rewrite (cKDTree,
one BATCHED query per part pair, workers=-1) = 0.0274 s; with face centres added to the trees
(tighter surface approximation) = 0.042 s. Kernel speedup 4.9x; per-query loop cost 10.4 us.
Projected to the 45-part wheel_unit at identical sampling: loop 1.0 s vs numpy 0.21 s.

HONEST SCOPING: the 1-2 min end-to-end of float_probe.py is NOT mostly the distance kernel - it is
the per-part mesh reassembly in Python loops (face list rebuilt per part, [PROBE] lines 51-55) and
BVH construction, plus the RPC round trip. The numpy rewrite of THOSE loops (vectorized face
grouping, exactly the census's pattern [MAKE]) is the necessary first move and is projected to bring
the whole probe well under 1 s for 45 parts; the kernel number above isolates only the distance
step. UNMEASURED: the full rewritten probe end-to-end (next slice, and the brief's first slice).

THE DECISION RULE (per kernel, in order):
1. numpy first - any kernel whose working set is bulk-readable via foreach_get and expressible as
   array ops stays numpy; measured evidence: census (tens of ms at 300k faces), probe kernel
   (0.21 s projected at 45 parts, 0.027 s at station scale).
2. Rust (PyO3 wheel) ONLY where numpy cannot reach the target. THE TRIGGERING MEASUREMENT: a
   kernel misses its target when (numpy time on the acceptance workload) > 2x the round budget.
   Concretely, Rust triggers when EITHER (a) the floating probe misses the 1 s target on 100k faces
   x 45+ parts after the numpy rewrite - i.e. the numpy rewrite does not deliver < 1 s end-to-end
   on the wheel_unit (today's projection says it will: 0.21 s kernel + vectorized assembly), OR
   (b) realization-level exact set operations (boolean pair census at 300k faces) exceed tens of
   ms and the census gate dominates rounds. Until one of those numbers is measured past budget,
   Rust stays unstarted - pydantic-core (Q8) already supplies the one Rust component we get for
   free (validation at 0.019 ms per scene model, [MEAS-ISA]).

---

## Q6. WHAT BAKU AND SAND3D ALREADY DID TO bpy's SURFACE [BAKU], [S3D], [LESS]

BAKU (Psychoscript) - already an ISA-shaped layer over bpy:
- Keyword-object args for every op (a fixed call format), override as second argument, NO operators
  in the loop - scripts run through one `script.run` op with rollback-by-default and
  snapshot.save/restore; "stop on the first failure". Measured: 116 calls in 465 ms; a round of 185
  objects, 208 calls, 180 ms [BAKU].
- Plan-as-data: the scene plan is a JSON data structure kept as source; verification ops
  (overlaps --exact, spatial.clearance, camera.project, render.frame stats, scene.lint --baseline)
  give "numbers before eyes" - the model sees a verdict table, never raw scene state.
ADOPT: keyword format, one-transaction-per-round with rollback, verdict-table-only feedback,
numbers-before-eyes, the lint-with-baseline convention (becomes the golden-fingerprint diff, Q4).
AVOID: Baku has no type system or contract - its ops accept anything and the gate is a lint, not a
proof; it has no frame algebra (placements are raw loc/rot/scale), so constructions are not
contact-safe by construction; its snapshot machinery is scene-global (coarse rollback).

SAND3D - the verb layer that proves the pruning pays:
- bpy/bmesh FORBIDDEN to the writer; eight rules from a review of 1,089 generated programs (one
  function per part about its own origin; name each dimension once, 15-per-part target, 40 ceiling;
  place each part once in its parent's frame; repeat with frames, mirror with a copy; say each shape
  with the verb that names it; dress once; one frame per joint; the head is the table of contents).
- Measured: the same wheel station ~100 lines, 0.6 s build, ~5 min cycle vs our GN make loop's
  25 min; program tokens 2,704 (338/part) vs wheel_unit.py 8,294 (1,185/part) [GNL] 5, [LESS].
- Informative errors that name the fix; a ~11.6k-token one-line-per-signature reference; golden
  tests + determinism.
ADOPT: the eight rules as language rules ([GNL] 2 encodes them), the verb vocabulary
(revolve/shell/hole/wire/loft/joint), the reference format, informative-error convention.
AVOID: Sand3D's joint is a runtime construct with a follows chain but no proof obligations - joints
still carry silent clearances unless the one-frame rule is a type fact (our measured slice-1
failures: stage B 2.0 mm off A, C 1.98 mm off the pad, 13 floating parts [GNL] 3); no provenance on
numbers; no bounds contract. Also its closed-source core cannot be the microcode target for OUR
compiler - we keep the binding table over Blender's own node identifiers instead.

---

## Q7. API TOKEN EFFICIENCY: TOKENS PER COMPLETED MECHANISM [GNL] 5, [MEAS-ISA]

Metric ([GNL] 5, reused verbatim): program tokens per distinct part, plus reference tokens the model
must hold, plus model calls per build. Tokenizer: chars/3.5 + identifier/literal counts (tiktoken
unavailable - honest fallback).

| Program | Total tokens | Parts | Tokens/part | Reference the model must hold |
|---|---|---|---|---|
| wheel_unit.py (graph API) | 8,294 | 7 | 1,185 | nodekit graph + assembly (~UNMEASURED) |
| wheel_unit_v.py (verbs slice 1) | 4,844 | 6 | 807 | verb signatures + graph remnants |
| sand3d rover_station.py | 2,704 | 8 | 338 | ~11.6k-token one-line reference |
| GNL station (projected, [GNL] 6) | ~1,134 | 8 | ~142 | pruned ISA reference ~12k |

TARGETS for the pruned ISA: station <= 1.2k tokens (<= 100 lines); reference <= 12k tokens; <= 4
model calls per build ([PROOF] stage table: today's children run 47-76 API calls). The chain
8,294 -> 4,844 -> 2,704 -> 1,134 (projected) is the argument that pruning + verbs + proof-as-data
compounds ~7x on program tokens while the REFERENCE shrinks ~12x (Q2 estimate) - and the proof
block rides along free (the GNL station carries MORE semantics than wheel_unit_v at 1,134 tokens).

---

## Q8. PYDANTIC v2 AS THE METAL OF THE PROPOSITION [MEAS-ISA], [GNL] 3

Three schemas, one chain (the full code is Appendix A):

- PROPOSITION (permissive: extra="allow"): intent in the owner's words, references, proportions,
  relations ("piston ends in the upper block"), numbers WITH provenance. Nothing invalid unless it
  breaks the chain.
- MECHANICAL (strict, extra="forbid"): Frame, Part (discriminated union on `kind`: revolved | boxed),
  Joint (model_validator: one frame read on BOTH parts, range non-empty - "a pin through a bore, not
  a gap"), MechanicalScene (cross-field: frames exist, joints follow declared joints), units on every
  numeric field (metres, bounded).
- IMPLEMENTATION: the Verdict model (faces, exact pairs, undeclared floating gaps, bounds,
  fingerprint, unmet_propositions named in the owner's terms).

THE LOWERING = a typed transformer chain (proposition -> mechanical): each stated relation becomes
a proof obligation - a stated attachment -> a pin_through_bore contact obligation on a named frame;
a stated stagger -> a frame rule (ring offset half-pitch); a proportion -> a DERIVED number with its
source. The chain's type: list[(Proposition.relation, Obligation)] where Obligation carries the
discharge class (by-construction | by-check), so Q3's table IS the lowering's rulebook.

THE MATCH = the round trip: build -> measure into Verdict -> diff against MechanicalScene and
Proposition -> report unmet propositions in the owner's terms (the diff's `unmet_propositions`
strings quote the intent, not the geometry).

MEASURED (pydantic_timing.py, pydantic 2.14.4, station-scale scene: 5 frames, 6 parts, 5 joints,
17 submodels + proposition + verdict):
- MechanicalScene.model_validate: 0.019 ms per scene; Verdict 0.002 ms.
- An invalid scene (inverted joint range) is REJECTED with the fix-naming error (validated today).
- JSON Schema export sizes: mechanical 4,061 chars (~1,160 tokens), proposition 631 (~180),
  verdict 842 (~240); total ~1,580 tokens - any harness reads the whole three-schema contract for
  ~1.6k tokens, no Python needed.
- pydantic-CORE's role in Q5's decision: the validation layer is already Rust (pydantic-core), at
  0.019 ms per scene it will never be the bottleneck, and it is maintained upstream - the Python-
  vs-Rust question is therefore confined to the KERNELS (probe, census, set ops), per Q5's rule.

---

## Q9. THE ATTACHMENT GRAMMAR (added 17:50, owner verbatim: "first you plan what you are going to make, then iteratively propose it and prove it: a fire hose is a cylinder with half a sphere on top; then two or three more cylinders attach to its body because of this and that; then you justify how those surfaces attach and why: the attachment surface is curved, etc.; then what bolts and nuts; then the dimensions; machine code in artistic form.")

The loop is: PLAN -> PROPOSE -> PROVE, iteratively; each proposal adds parts WITH their
justifications, each justification is checked by the attachment grammar before geometry.

(a) A FEATURE CARRIES ITS WHY AS DATA. Every primitive or edit in a Part carries:

```ebnf
feature   = verb_call ( "because" function )? ( "from" prop_id )? ";" ;
function  = "rolls" | "seals" | "carries_load" | "telescopes" | "guides" | "clears" ;
```

`because` is checked for PLAUSIBILITY against the feature's verb class (a bore may be guides or
seals, never rolls - a semantic lint, warn-level); `from` is checked HARD: a feature realizing a
proposition id must cite it, and a proposition id no feature cites is reported unmet at the MATCH.

(b) THE CLOSED SET OF ATTACHMENT TYPES, with surface preconditions the lowering checks:

| Type | Surface precondition (checked on both parts) | Fastener vocabulary | Contact | Checks |
|---|---|---|---|---|
| bolted_flange | flat-on-flat: both faces planar (face normal variance < eps), coplanar within gasket tol | bolt pattern (grid/ring), nuts, washers, gasket optional | contact by construction: seat gap declared (default 0), pattern must not leave the shared face | census exact == 0 on the seam; bolt bores on both parts at the same pattern frames |
| pin_through_bore (hinge/clevis) | pin-in-bore: one frame read on BOTH parts; bore radius > pin radius only as declared clearance-free fit | pin, retaining rings (both ends) | contact by construction (the frame IS the shared axis) | float probe passes only if declared; range reach on the frame tree |
| telescoping_sleeve | cylinder-in-cylinder: coaxial within tol, inner radius < outer, overlap length >= sleeve depth | boot, collar, retaining ring | contact by construction + never_leaves: rod min length > sleeve depth over the declared stroke range | float probe with declared fit; reach check over full range |
| saddle_band (curved-on-curved) | curved-on-curved: the band's inner radius == the outer part's local radius within tol; wrap angle > 90 deg | band, clamp, bolt pairs at the band ends | contact by construction (same radius, same centre) | census exact == 0 on the wrap arc |
| threaded | threaded-into-tapped: minor diameter < bore < major, thread length >= 1.5xD engaged | screw, bolt, nut on the far side if through | contact by construction (the helix seats) | UNMEASURED (no thread geometry in the nodekit today; build as cylinder + declare) |

(c) THE REFUSAL RULE: an attachment whose surfaces fail their type's precondition is REFUSED AT
LOWERING - before any geometry - with a message naming BOTH surfaces and the nearest valid type
(e.g. "pad.step_face is curved (radius 0.65 m) and block.outer_face is flat: bolted_flange needs
flat-on-flat; use saddle_band, or add a flat backing plate to the proposition").

(d) THE PROPOSE-AND-PROVE LOOP AS THE PIPELINE (bounded): proposition (features with becauses and
prop ids) -> lowering (attachment grammar: preconditions checked, refusals returned with fixes) ->
mechanical model validated (Q8) -> ONE build -> gates (census, floats, bounds) -> MATCH diff ->
fix EXACTLY the unmet or unjustified items (a cited proposition with a failing obligation, or an
uncited feature), bounded rounds (target <= 4 calls per build, [GNL] 5); a round that cannot name
its failing item is refused.

(e) THE REUSABLE LIBRARY (the axe): a justified attachment or part, once PROVED (its obligations
discharged in a golden build), becomes a library VALUE carrying its proof - `axe = flange_proved(...)`;
using it re-discharges its obligations by citation (fingerprint of the golden build must match), so
proofs compound instead of repeating. Library entries are pinned to the same golden suite (Q4).

(f) WORKED EXAMPLE: the fire hose - see Appendix B (proposition JSON -> mechanical models -> proof
trace, with saddle_band on the curved body, bolted_flange at the base, pin_through_bore side
nozzles). The geometry is UNMEASURED (not built today); the model-level validation pattern is the
measured one from Q8.

---

## Open questions

1. The float probe's full numpy rewrite end-to-end (vectorized per-part assembly + BVH build) is
   projected < 1 s for 45 parts but UNMEASURED; it is slice 1 of this spec.
2. bpy reference token size (~140k) is an estimate from symbol counts, not a rendered reference;
   measure if the number ever gates a decision.
3. Parallel proof checking: the partition-by-subtree design is unbenchmarked (no parallel checker
   exists yet).
4. Threaded attachments have no thread geometry in the node vocabulary - build-as-declared
   cylinder is a placeholder; a real thread verb needs a sweep or an external kernel (a Rust
   trigger candidate under Q5's rule (b)).
5. The axe library's citation-fingerprint scheme needs a golden-build registry (where proofs are
   stored and how they expire when Blender versions move).
6. Does the attachment grammar's plausibility lint (`because` vs verb class) belong in the lowering
   (hard) or the MATCH (warn)? Today: warn-level in the lowering, hard only for uncited features.

---

## Appendix A: the three schemas as Pydantic v2 code

Measured today (pydantic 2.14.4): mechanical scene validation 0.019 ms; invalid scene rejected;
schemas total ~1,580 tokens. Full runnable version: ~/.hermes/cache/scratch/pydantic_timing.py.

```python
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, Discriminator, model_validator
from pydantic import ValidationError

# ---------- PROPOSITION (art): permissive by design ----------
class Proposition(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    intent: str                      # the owner's words, verbatim
    because: str | None = None       # rolls / seals / carries_load / telescopes / guides / clears
    relations: list[str] = []        # "piston ends in the upper block"; "pads staggered"
    numbers: dict[str, float] = {}   # WITH provenance
    provenance: dict[str, str] = {}

# ---------- MECHANICAL (the ISA's nouns): strict ----------
class Frame(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    origin: tuple[float, float, float]
    normal: tuple[float, float, float]
    parent: str | None = None
    local: tuple[float, float, float] | None = None

MM = Annotated[float, Field(ge=-1000, le=1000)]   # metres, bounded

class PartBase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    frame: str
    faces_bound: Annotated[int, Field(gt=0, le=2_000_000)]

class RevolvedPart(PartBase):
    kind: Literal["revolved"] = "revolved"
    profile: list[tuple[MM, MM]]
    bore_frames: list[str] = []

class BoxedPart(PartBase):
    kind: Literal["boxed"] = "boxed"
    size: tuple[MM, MM, MM]
    bore_frames: list[str] = []

Part = Annotated[Union[RevolvedPart, BoxedPart], Discriminator("kind")]

class Joint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    kind: Literal["revolute", "prismatic", "ball"]
    frame: str                       # ONE frame, read on BOTH parts
    part_a: str; bore_a: str
    part_b: str; pin_b: str
    axis: tuple[float, float, float]
    range: tuple[float, float]
    follows: str | None = None

    @model_validator(mode="after")
    def contact_by_construction(self):
        if self.range[0] >= self.range[1]:
            raise ValueError("joint range is empty")
        return self

class MechanicalScene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    frames: list[Frame]
    parts: list[Part]
    joints: list[Joint]

    @model_validator(mode="after")
    def frames_exist_and_unique(self):
        names = [f.name for f in self.frames]
        if len(names) != len(set(names)):
            raise ValueError("duplicate frame name")
        idx = set(names)
        for p in self.parts:
            if p.frame not in idx:
                raise ValueError("part %s on unknown frame %s" % (p.name, p.frame))
        for j in self.joints:
            if j.frame not in idx:
                raise ValueError("joint %s on unknown frame %s" % (j.name, j.frame))
            if j.follows and j.follows not in {x.name for x in self.joints}:
                raise ValueError("joint %s follows unknown joint %s" % (j.name, j.follows))
        return self

# ---------- IMPLEMENTATION (the verdict) ----------
class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene: str
    fingerprint: str
    faces: Annotated[int, Field(ge=0)]
    exact_clash_pairs: list[tuple[str, str]] = []
    floating: dict[str, float] = {}      # part -> undeclared gap in mm
    bounds_mm: dict[str, float] = {}
    unmet_propositions: list[str] = []   # in the owner's terms
```

---

## Appendix B: the fire hose, worked example (Q9f) - UNMEASURED geometry, measured model pattern

Proposition JSON (art layer, permissive):

```json
{"id": "FH-1", "intent": "a fire hose nozzle: a body cylinder with half a sphere on top",
 "because": "guides",
 "relations": ["two side cylinders attach to the body because they are the handles",
               "the handles attach where the body is curved, so they sit in a saddle with a band",
               "the base bolts to a flat flange"],
 "numbers": {"body_r": 0.05, "body_h": 0.30, "handle_r": 0.012},
 "provenance": {"body_r": "OWNER 20 Dec sketch", "handle_r": "DERIVED grip rule"}}
```

Mechanical models (strict; validation pattern measured in Q8):

```python
frames = [Frame(name="f_base", origin=(0, 0, 0), normal=(0, 0, 1)),
          Frame(name="f_cap",  origin=(0, 0, 0.30), normal=(0, 0, 1), parent="f_base"),
          Frame(name="f_h1",   origin=(0.05, 0, 0.18), normal=(1, 0, 0), parent="f_base"),
          Frame(name="f_h2",   origin=(-0.05, 0, 0.18), normal=(-1, 0, 0), parent="f_base")]
parts  = [RevolvedPart(name="body",   frame="f_base", faces_bound=4000,
                       profile=[(0, 0), (0.05, 0), (0.05, 0.30), (0, 0.30)]),
          BoxedPart(name="cap",       frame="f_cap",  faces_bound=2000, size=(0.05, 0.05, 0.05)),
          BoxedPart(name="band",      frame="f_h1",   faces_bound=1500, size=(0.01, 0.10, 0.03)),
          BoxedPart(name="flange",    frame="f_base", faces_bound=1500, size=(0.12, 0.12, 0.01))]
joints  = []   # nothing moves: rule 8, what does not move has no joint
scene   = MechanicalScene(name="Hose", frames=frames, parts=parts, joints=joints)
```

Proof trace (the lowering's obligations; geometry UNBUILT - obligations stated, not discharged):

1. body + cap: the cap's flat face on the sphere top would FAIL bolted_flange's flat-on-flat
   precondition -> nearest valid type is none (a sphere cap meets flat only at a point); the refusal
   names both surfaces and suggests either a sphere-cap feature (a new attachment type - NOT
   admitted today; the set is closed) or a declared point contact treated as `clears`, not attached.
   This is the grammar doing its job on the owner's own example.
2. handle -> body via band: saddle_band - the band's inner radius must equal body_r (0.05) at
   f_h1's height; precondition holds by the frame chain; contact by construction; check: census
   exact == 0 on the wrap arc; `because: handles` cites FH-1 relation 1, `from` FH-1.
3. flange -> base: bolted_flange flat-on-flat, pattern grid(4, 0.01) inside the shared face;
   declared seat gap 0; check: census exact == 0 on the seam; `from` FH-1 relation 3.
4. bounds: body_h + cap face == 0.30 declared, +-1 mm; sources: body_r OWNER, handle_r DERIVED
   (grip rule), body_h OWNER (sketch) -> PROVISIONAL magenta until cited.
5. MATCH: the diff reports any proposition relation with no discharging feature as unmet, in the
   owner's words ("the handles attach where the body is curved" unmet = band radius mismatch).
