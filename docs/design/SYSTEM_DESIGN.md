# BLAGENT — System Design v1
## Making scene authoring in Blender as reliable as coding, for weak models

Design note, 2026-12-18. Supersedes the product sketch in BLAGENT_DESIGN.md
(same four verbs survive; this doc is the engineering).
Evidence base: 18 sources read this session (sculta, vork/VORK_VS_BPY_ANALYSIS,
baku, physika, loopcut, DSH x Blender, OpenSkydive, EL4CTEO skills,
patch.gg cloud skills, scenario-labs skills, VIGA, blender-anything,
cinematic-city, open-scenes, procedural-animation-skill, geometry-script,
camera_shakify, make-the-film) plus our own BOT_1 and cli-anything lessons.
All numbers cited are from those READMEs/docs or measured by us.

---

## 0. The problem, stated as an engineer states it

A coding agent is a test-driven loop: write, run, read stderr, fix.
The loop is cheap because code has three properties:

  C1. The artifact is text: small, diffable, in-context.
  C2. Errors are loud, typed, and point at the line.
  C3. Verification is deterministic and local (tests, exit codes).

Blender via bpy has none of the three:

  B1. The artifact is a live scene: megabytes of evaluated state;
      the only faithful summary is a screenshot (expensive, noisy).
  B2. Errors are silent: non-manifold booleans, stale matrices,
      keys written but action_slot unassigned, LIMIT clamps,
      renders exit 0 with valid PNGs of empty backgrounds.
  B3. Verification is a render: seconds-to-minutes, GPU, visual.

So the model burns context reconstructing scene state (B1),
burns turns discovering failures late (B2), and burns money judging
pixels (B3). Frontier models survive this by interface working
memory, not 3D intelligence (VORK_VS_BPY analysis, measured:
2,498 operators, 6,226 parameters, 4,023 classes vs vork's 9 verbs).

The design goal: restore C1-C3 over bpy without giving up Blender's
capability. Then a weak model drives it, because the loop no longer
requires working memory — only the ability to read a gate report
and fix a plan, which is what coding agents already do.

Success metric (the acceptance benchmark, §8): same task, raw bpy
vs blagent, measured in model turns, context tokens, wall time,
and pass rate — with a mid/weak model, not Opus.

---

## 1. The inversion that makes it cheap (OpenSkydive lesson)

Every Blender agent today puts the MODEL in the loop:
screenshot -> think -> edit -> screenshot -> think ...

OpenSkydive's measured result on the equivalent UI problem:
whole-plan-per-call with LOCAL per-step verification cut Claude
from 7 turns to 3 and $0.43 to $0.17. The checks it runs locally
(accessibility text, frame hash, small local VLM) never touch the
big model.

Apply the same inversion to Blender:

  MODEL (once per intent)          LOCAL DAEMON (per step, 0 model calls)
  -------------------------        ------------------------------------
  compile intent -> PLAN     --->  validate plan (schema, catalog)
                                 run op 1..n inside Blender
                                 after each op: observation (~100 tok)
                                 run declared gates (deterministic)
                                 on gate fail: rollback to snapshot
  read JOURNAL (gates, deltas,  <---
  maybe 1 keyframe crop)
  fix plan or accept

One model turn per intent. All waiting, checking, and retry-within-
tolerance happens on the machine. This is the single biggest cost
lever, and it is proven, not speculative.

## 2. The context law (why screenshots must not enter the loop)

The project lead's diagnosis is the design constraint: scene understanding
bloats context and attention dilutes over screenshots.

Rule 1: the scene is never serialized into the model context.
Rule 2: screenshots never enter the model context by default.
Rule 3: the model sees TEXT: a digest, deltas, and gate numbers.

What replaces the screenshot (the Scene Digest, §4):
  - bounds, transforms, topology counts, manifold status
  - contact/penetration distances in mm
  - exposure: subject bounds in camera frustum, per frame
  - silhouette IoU vs a reference render (numeric, not visual)
  - delta-first: only what changed since the last observation

Sculta's proof this works: a ~100-token observation channel
(vertex/face counts, watertightness, genus, volume, bbox, semantic
tags, delta) replaced render-decoding per step, and their 12-model
benchmark moved pass@3 from 79.1% to 95.5% while completion tokens
fell 3.49x (294,661 -> 84,551; median code 644 -> 115 tokens).

Vision is allowed exactly two places, both at milestone ends:
  a. keyframe crops (not whole frames) after gates pass
  b. a small LOCAL VLM used as a gate primitive ("does the hand
     touch the mug in this crop?") whose yes/no + box output is
     what enters the big model's context, never the image itself.
This is the VIGA generator/verifier split with the verifier moved
off the frontier model.

## 2a. Mirage: the local eye, specified (cactuscompute.com/blog/mirage)

The b-primitive now has a concrete engine. Mirage (51.3M params,
21.6 MB 2-bit, local CPU/NPU, 74-107 ms) does in ONE pass:
describe + object detection (open-vocab names, entity ids) +
segmentation (polygon masks) + OCR + spatial relations + a
decision form `extract()`. All output is JSON: boxes on a 0-1000
scale, scores, masks, enum choices WITH probabilities.

Three roles in blagent:

  R1. GATE PRIMITIVE (replaces "small local VLM" in §6):
        extract(crop, {"verdict": {"enum": ["touching", "gap",
        "penetrating"]}})  -> JSON with probability per choice.
      Tight vocabulary = the easy regime for a small model. Its
      own honest VQA test (free-form answers via a 0.6B reader)
      scored 31.3/100 — weak at open composition, fine at enum
      verdicts. Gates use ONLY enum/box/mask outputs.

  R2. MASK-IoU vs REFERENCE (numeric lookdev gate):
        polygon masks of subject vs reference silhouette -> IoU
      number, deterministic after perception. Kills the "visual
      quality has no predicate" objection for shape/likeness
      checks (see falsifier 3, §14).

  R3. REFERENCE-IMAGE INGEST (the multi-image intake):
      the project lead hands several reference images; Mirage turns
      each into a structured scene graph (objects, attributes,
      relations, entity ids) that enters the WORKER context as
      ~200-400 tokens of text. Reference images are understood
      locally; the GUIDE tier spends its rare calls judging
      intent and taste, not extracting content.

Mirage never enters the loop as an open describer: no prose
channels into the context, only boxes/masks/enums/relations.

## 3. The contract surface (sculta/vork/DSH lesson)

Model-facing surface: 6 tools, ~900-token schema total (sculta
budgets 723 o200k; DSH ships 6 tools with 239 ops behind one
catalog tool — both patterns work, use both):

  plan      compile/validate a typed intent (dry run, refuses)
  act       submit a PLAN (list of ops); returns journal + gates
  ask       pure query against digest/evaluated state (never stale)
  observe   request observation of named scope (delta-first)
  verify    run named gates on current state on demand
  render    milestone render ONLY (keyframe, crop, low samples)

Behind `act` sits the op catalog (DSH pattern): families
(modeling, transform, material, constraint, animate, camera,
light, export, rig, gn) each with ops, typed args, ranges.
Ops are allowlisted wrappers over bpy — compiled code paths,
not free Python. Free `blender_py` exists (DSH keeps one) but is
the escape hatch, flagged in the journal, never the default path.

Refusal semantics everywhere (vork measured: one line, exact path,
did-you-mean, 5 of 42 valid names, exit code):
  {"ok": false, "op": "material.set", "path": "nodes[0].roughnes",
   "message": "unknown input 'roughnes'",
   "fix": "did you mean 'roughness'? valid: base_color, metallic,
           roughness, ... (5 of 12 shown)",
   "code": 3}
This turns API archaeology into autocomplete. Weak models can
spell; they cannot remember. The contract must remember FOR them.

Semantic selectors, not indices (sculta):
  select: top_rim | vertical | named:Cube | selection | children(x)
Indices renumber after every upstream op; sculta's selector
lineage is why their bevel-after-boolean works. In bpy terms:
resolve selectors through evaluated state at op time.

## 4. The Scene Digest (the piece nobody ships)

This is the "understanding the scene" core. A typed, persistent,
queryable world state maintained by the daemon:

  SceneDigest {
    schema: 1
    state_hash: <blender scene state hash>
    objects: [
      { id, name, kind, parent, collections[],
        bounds_world, transform, topology {
          verts, faces, manifold, non_manifold_edges, normals_ok },
        modifiers: [{type, params_digest, on_stack_position}],
        materials: [{name, inputs_digest}],
        constraints: [{type, target, influence}],
        animation: {action, slots, keyed_channels_digest} }
    ]
    rigs: RigSheet[]            // §5
    cameras: [{name, fov, clip, frustum_corners}]
    gates_declared: [...]       // §6
  }

Properties (the anti-bloat design):
  - hierarchical: levels (scene -> object -> modifier -> channel),
    each level summable to one line; `ask` returns only the level
    requested.
  - delta-first: every observation is (what changed, by how much)
    against the previous state_hash, not a fresh dump.
  - digest-of-subtrees: a material's 30 nodes summarize to one
    hash + input vector; expand only on explicit `ask`.
  - bounded: hard cap, e.g. 300 tokens for a full-scene summary,
    100 per observation (sculta's budget, proven).

Staleness law (BLAGENT ask verb, from the bridge lessons): reads
are always evaluated-state, post-depsgraph, verified by
read-back (write known, read back, compare) — the class of
"matrix_world lies before evaluation" failures is killed
structurally, not by model vigilance.

## 5. The RigSheet (our unclaimed piece)

From BLAGENT_DESIGN + BOT_1 (the 8-days-to-minutes census):

  RigSheet {
    rig_id, generated_at, source_hash
    controllers: [
      { path: pose.bones["IK-hand.L"], channels: [loc, rot_euler],
        gains: {measured response per channel, probed},
        range: {from LIMIT constraints + sweep, anatomic clamps},
        parents_effect: [probed parent->child response truth],
        status: live | dead | rigid-fail } ]
    dead_channels: [...]   // refused forever, with the measurement
  }

Probing: set small delta, read evaluated gain. Channels that do
not respond rigidly are marked dead and REFUSED (the tcp_t
lesson: 0.0 deg response cost us passes). BOT_1's core lesson
becomes an invariant: no quantity is used as an objective before
its gain to the controlling parameter is verified.

Census cost is paid ONCE per rig and cached (hash-stamped) —
work is work, done once it feeds every later decision.

Nobody in the 18 sources ships this. Loopcut's get_object_info
and DSH's catalog are static API truth; the RigSheet is DYNAMIC
scene truth. It is what makes "any rig" drivable by a model that
has never seen the rig.

## 6. The gate library — TDD for 3D (the "as good as coding" piece)

A gate is a named, deterministic, CPU-cheap predicate over
evaluated state that CAN FAIL. Gates are declared with the plan,
before mutation (test-first). Every plan carries:

  plan.gates: [
    {name: "penetration", args: {pairs: [hand:mug], tol_mm: 0}},
    {name: "contact", args: {pairs: [foot:floor], range_mm: [0,5]}},
    {name: "continuity", args: {bones: all, max_deg_per_frame: 5}},
    {name: "exposure", args: {subject: Cube, camera: CAM, frames: "1-48"}},
    {name: "silhouette_iou", args: {vs: reference.png, min: 0.85}},
    {name: "topology", args: {manifold: true, normals: outward}},
    {name: "render_sanity", args: {nonempty: true, std_min: 0.02}} ]

GateReport = per-gate: pass/fail, worst frame, worst value,
 offending objects, suggested op. This is the stderr of 3D.

Gate sources (mostly already written, scattered):
  - penetration/contact/continuity: our BOT_1 collide/flick gates
  - exposure: bot1_proj world->pixel projection
  - topology: sculta's MeshInvariants checklist, ported to bmesh
  - render sanity + IoU: compare.py / open-scenes judges
  - local VLM crop check: OpenSkydive's small-model gate primitive
Gates run inside the daemon per step and at milestones — never
as model judgment.

BOT_1 law, structural: any op that ADDS scene objects must add
them to declared gate pairs in the same plan, else the plan
refuses. ("Any new scene object must be added to the gate in the
same change that adds it to the scene.")

## 7. Transactions and the journal

- Snapshot (state_hash-stamped) before every plan; auto-rollback
  on gate fail or op error. The scene can only move forward
  through passing gates. (baku: exact rollback + snapshots;
  sculta: O(1) copy-on-write; DSH: action=txn marks.)
- Journal per plan: ops, observations (deltas), gate reports,
  timings, image references (paths only). The journal IS the
  context the model reads — a fixed small frame (see §9).
- The bridge already journals with state_hash and allow_save
  (cli-anything law: user's .blend never written without gate).

## 8. Model tiers and the split (project lead's directive)

  GUIDE (external, frontier, RARE):
    - intake: human need + multiple reference images
    - compiles: quality contract (measurable criteria) + first
      plan skeletons + rig-agnostic intent
    - milestone adjudication on keyframe crops only
    - budget: ~1 call per phase, not per step

  WORKER (local, cheap, ALWAYS-ON):
    - executes plans through the catalog
    - reads gate reports, fixes plans, re-runs (the TDD loop —
      this is ordinary coding-agent competence, transferable 1:1
      because the interface looks like software: plan=source,
      act=build, gates=tests, journal=stderr, catalog=stdlib)
    - local VLM for crop-gates
    - everything stays on-disk, images never leave the machine

Correctness lives in the rails (allowlist, transactions, gates),
so the worker cannot wreck the scene and the guide cannot be
lied to (journal + gate numbers, not prose). Model quality
changes iteration count, never correctness. The worker tier is
where "even a weak coding model can do this" is won.

This is the "Hermes of Blender": a purpose-built local daemon
that owns loop, digest, gates, journal; models attach at the ends
(MCP for any client; in-Blender text panel for the worker tier
with live viewport and stop-anytime — the standing user law).

## 9. Context frame (the anti-dilution budget)

Per model turn, the context window contains ONLY:

  [ system: contract (fixed, ~900 tok) ]
  [ quality contract for this task (fixed, ~200) ]
  [ scene summary: digest level-1 (<=300) ]
  [ last plan + its journal: ops + deltas + gate reports (<=600) ]
  [ milestone keyframe crop references: paths + measurements,
    not pixels ]
  [ user turns ]

Older plans compress to one line each (id, gates pass/fail,
state_hash). Loopcut folds; VIGA keeps plan/diff/render history
in structured memory outside the prompt — same law here:
history lives in the daemon, not the window.

## 10. What lands where (PR path)

Blender core (infrastructure, model-agnostic, PR-able):
  1. Scene-diff API: evaluated-state change events + structured
     diff (the observation channel — everyone re-implements it:
     loopcut's scene-changes card, baku's session watch, sculta's
     observe(); core owning it ends the re-implementation).
  2. Operator-level typed errors with did-you-mean candidates
     (bpy already knows its enums; it just doesn't say).
  3. Journaled, hash-stamped snapshots exposed to Python scripts
     (undo exists internally; expose it as a transaction API).
  4. Warm headless daemon mode (baku/DSH prove the demand;
     bpy as a long-lived service, not per-invocation process).
Ship order: 2 and 3 are smallest and most mergeable; 1 is the
strategic one; 4 may stay add-on side.

Extension/add-on (the product, GPL):
  the bridge + catalog + digest + RigSheet + gates + journal +
  MCP surface + text-editor panel. This is shippable on Blender
  Extensions platform without core changes.

## 11. Build order (P0..P4 from BLAGENT, sharpened)

  P0  op catalog v0 (20 ops: object/transform/material/light/
      camera/keyframe/render) + refusal semantics + snapshot/
      rollback. Proof: one plan runs, fails a gate, rolls back,
      journal reads like a compiler output.
  P1  digest + ask (delta-first, read-back verified) + gate
      library v0 (penetration, contact, continuity, exposure).
      Proof: BOT_1-style handover rebuilt through the loop.
  P2  RigSheet census (probe, cache, refuse dead channels).
      Proof: a rig the model has never seen, driven from the
      sheet alone.
  P3  MCP surface + worker-tier panel; milestone crops; local
      VLM crop-gate.
  P4  the acceptance benchmark (below) + the Blender core PRs
      for typed errors and snapshot API.

## 12. Acceptance benchmark (the argument-closer)

Suite: 9-12 tasks across levels (Sculta's 6 CAD-style tasks for
geometry; 3 animation tasks incl. the BOT_1 handover; 3 lookdev
tasks from EL4CTEO's comparison set).
Runners: a mid model (Sonnet/GLM class) AND a weak model
(haiku/flash/local qwen class), each: raw bpy vs blagent.
Metrics: pass@1/pass@3, model turns, context tokens, wall time,
gate-caught vs late-caught failures, cost.
Sculta's table is the template; our delta is the animation and
rig dimensions they do not cover, and the weak-model row is the
headline: if pass rate at the weak tier moves from ~17% (their
bpy number for flash-class models) to usable, the thesis holds.

## 13. Explicitly rejected alternatives

  - Replace Blender (sculta/vork route): rejects the capability
    and the ecosystem; project lead's goal is Blender stays relevant.
  - Skills-only (EL4CTEO route): craft routing helps but bloats
    (project lead's finding; make-the-film's 36k-word skill LOST to 57
    lines). Skills ride ON the catalog, they are not the spine.
  - Fork-with-panel (loopcut route): 40 changed files, slow to
    track main; keep core changes minimal and upstream-able.
  - Free-Python-over-a-socket (blender-mcp route): no contract,
    no transactions, no gates — the failure modes B1-B3 remain.
  - Frontier-model-in-the-loop (VIGA/cinematic-city route):
    works, but is exactly the cost problem we are removing.

## 14. Falsifiers (what would kill the design)

  1. bpy ops cannot be wrapped losslessly: some workflows need
     context tricks (mode, selection, active object) that an
     allowlisted catalog cannot express. Test: P0 catalog
     against EL4CTEO's 73-test suite.
  2. Digest at <=300 tokens is too coarse to plan against;
     models keep asking for more. Test: P1 ask-rate measurement.
  3. Gate library cannot express the task-truth for lookdev;
     visual quality has no numeric predicate. PARTIALLY RESOLVED
     by Mirage (§2a): enum-verdict crop gates + polygon mask IoU
     vs reference give numeric predicates for contact, likeness
     and silhouette; aesthetic judgment stays with the guide
     tier at milestones (acceptable, it is rare by design).
  4. Rig probing is too slow or too noisy on production rigs
     (dense drivers, GN-driven deformations). Test: P2 census
     on BOT_1 and one Rigify metarig; timing + false-dead rate.
