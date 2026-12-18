# Blagent — Workflows, Gates, and the Resolution of the Remaining Unknowns

Companion to SYSTEM_DESIGN.md (v1 architecture). This document breaks the
five declared unknowns down until each has a mechanism, a data structure,
a workflow, a waste control, a failure mode, and a test. Written 2026-12-18.

The unknowns, as stated by the project lead:
  U1. Style — how the agent approaches a look.
  U2. Camera — how the agent approaches a camera.
  U3. User interaction — how the user steers while the agent iterates.
  U4. Waste — how to stop burning turns, renders and context on all of
      the above.
  U5. Gate design — how to design gates so the GATES THEMSELVES do not
      become the problem (hard gates fossilize when user needs change).

One principle governs all five (the project lead's ruling, made structural):
every soft concept (style, taste, framing, "good") is converted into a
CONTRACT: measured numbers + a frozen reference + an escalation path to a
human. The agent never guesses a soft concept; it executes a contract and
escalates when the contract cannot decide.

---

## 0. The agent core (Blagent is a full Hermes, not a skill pack)

Blagent is an agent harness purpose-built for Blender. Hermes (the
runtime) sits BELOW it as substrate: process, tools, memory, model calls.
Blagent owns what generic harnesses cannot:

  AgentCore {
    loop          plan -> act -> gates -> journal -> fix/accept (SD §1)
    governor      context frame budget (SD §9): fixed-size window,
                  history compressed into the journal, never re-sent
    router        model tiers (SD §8): guide (rare) / worker (always-on)
                  / local-none (fully offline mode); provider-agnostic
    world         Scene Digest + RigSheet + StyleContract + CameraSheet
                  (the typed state OUTSIDE the model context)
    gates         the gate engine (§5 below) + gate packs + override ledger
    memory        project preference ledger (§3.4): overrides, corrections,
                  approved milestones — hash-keyed, reusable, feeds defaults
    skills        LATER: craft packs ride the catalog as routing + recipes
  }

The loop is the product. Skills, models and surfaces are swappable parts.

---

## 1. U1 — Style as a StyleContract (measured, frozen, versioned)

### 1.1 The mechanism

Style is not prompted; it is MEASURED from references and frozen as data.

  StyleContract {
    schema: 1
    refs: [ {image, sha256, mirage_scene_graph, palette_linear[],
             luminance_hist, dominant_materials[], lighting_est} ]
    palette: {key, fill, accent, background: RGB in LINEAR space,
              max_drift: per-channel tolerance}
    lighting: {key_direction (azimuth, elevation, from shadows),
               contrast_ratio, color_temp_estimate, rim: bool}
    materials: [ {family: openpbr-params-digest, roughness_range,
                  metallic_fraction} ]
    micro: {detail_density (texture frequency estimate), grain, wear}
    camera_character: {fov_range, dof_presence}     // shared with U2
    frozen_at: milestone_id                          // hashed, immutable
    provenance: which user words + which images produced it
  }

Extraction pipeline (all local, no frontier turns):
  - Mirage passes per reference: scene graph, objects, attributes (§2a R3).
  - Palette: k-means in linear space, mapped to key/fill/accent by
    luminance ranking (photometric, not semantic).
  - Light direction: shadows as sundials — feet-and-shadow-tip gives sun
    azimuth/elevation to ~1 degree (cinematic-city chapter 3, measured);
    fallback: Mirage relations + luminance gradient across object masks.
  - Material families: roughness/metallic estimated from spec highlights
    vs diffuse in the masks (heuristic, marked confidence).

### 1.2 The workflow (lookdev loop)

  L1  intake: user words + N reference images -> draft StyleContract
  L2  user approves or corrects the CONTRACT ITSELF (numbers + swatches,
      shown beside references) — approving a contract is cheaper than
      approving a render
  L3  worker builds: materials from families, lights from recipe
  L4  gate checks (numeric): palette drift, contrast ratio, key direction
      error, luminance histogram distance on crops
  L5  milestone: ONE crop to the user (and guide tier if enabled) beside
      the reference; approval freezes the StyleContract (hash-stamped)
  L6  iteration law: ONE material/light change at a time, judged beside
      the frozen reference (remi-kailli law, proven on two films);
      deltas never rebuild

### 1.3 What stays soft
Aesthetic judgment ("is it beautiful") is never a gate. Gates check
MATCH TO CONTRACT only. Taste escalates: worker -> guide -> user, at
milestones, on crops. remi-kailli's measured finding is the rule:
agents overrate their own look work — so the agent never signs off on
taste, ever.

### 1.4 Failure mode + test
Failure: contract extraction misreads a reference (glossy bathroom reads
flat). Test at P3: 10 references, extraction vs hand-measured palette/
light direction; drift gates fire on deliberately wrong builds (defect
injection, DSH's evaluation method).

---

## 2. U2 — Camera as a CameraSheet (blockout-first, camera before detail)

### 2.1 The mechanism

cinematic-city's measured law is the spine: "detail on top of a wrong
camera is wasted; detail on top of a right one looks real almost by
itself." Therefore camera is authored and LOCKED at grey-box stage.

  CameraSheet {
    schema: 1
    purpose: {subject, shot_type: enum(product/dialogue/action/
              establishing), reference_image?}
    solve: {focal_mm, position, target, from: enum(blocked-out |
            reference-solved | user-set), confidence}
    motion: {type: enum(static|orbit|dolly|crane|follow), path_keys,
             continuity: max_deg_per_frame, max_m_per_frame}
    framing: {safe_bounds per frame, headroom_px, subject_coverage_frac}
    locked_at: milestone_id       // detail work refuses after lock
                                        unless user unlocks
  }

Authoring is declarative: height, distance, focal, target, move type,
duration — the compiler emits the path with continuity in the objective
(BOT_1 law: continuity must be IN the objective or the path flickers).
User words ("lower", "more from the left", "longer lens") are deltas on
the sheet, never rebuilds.

Reference matching (when the user hands a photo/video): the measured
route — solve focal+position from marks (blender-anything: 0.8-1.6 cm
position error on clean footage; cinematic-city: lens 26.7 vs true
26.5 mm); never "guess the camera with a VLM".

### 2.2 The camera gates (all numeric, all cheap)
  - exposure: subject bounds inside frustum, per frame (bot1_proj
    world->pixel projection; catches walk-out-of-frame)
  - framing: subject coverage fraction within [min, max] band
  - motion continuity: max angular/positional delta per frame
  - no-clip: camera raycast against scene, minimum clearance
  - match (when reference exists): projected silhouette IoU >= min

### 2.3 Workflow position
  W1  grey boxes + camera first (blockout milestone, user approves a
      CLAY STILL — seconds to render, cheapest possible approval)
  W2  camera LOCKED; detail proceeds; any camera gate failure during
      detail = escalate, not silently re-solve
  W3  user can unlock (recorded in the ledger with a reason)

Failure mode: locking too early on the wrong subject framing. Test at
P1: exposure gate + blockout still on the BOT_1 scene rebuild.

---

## 3. U3 — User interaction while iterating (steering, not supervising)

### 3.1 The interaction model: milestone gates + live viewport + steering deltas

The user appears at DECISION points, not inside the loop:

  M0  intake            words + references (contract approval, L2)
  M1  blockout          grey-box + camera still (clay render, seconds)
  M2  look              1-3 lookdev stills beside reference
  M3  motion            animatic / short preview loop
  M4  excerpt           one finished sequence excerpt
  M5  delivery          final

This is remi-kailli's proven client-gate ladder, now the product's
spine. Between milestones the user is NOT needed; the loop runs on
gates + worker.

### 3.2 Surfaces (three, ranked)
  S1  in-Blender panel (text box + approve/reject/stop + the current
      milestone crop): the user stays inside Blender; every agent change
      is visible in the live viewport at all times (standing law).
  S2  CLI/MCP (headless and remote; the guide tier and any external
      agent attach here).
  S3  chat (Hermes substrate): for plan-heavy intake and debrief.

### 3.3 Steering vocabulary (the critical design)
User corrections are compiled as DELTAS against the contracts, never
as re-prompts:
  "warmer"      -> palette.key +delta toward reference warm axis
  "closer"      -> camera.distance -20% (delta on CameraSheet)
  "too fast"    -> motion.time_scale 0.8
  "hand misses" -> contact gate pair flagged + re-solve window
Each delta is typed, journaled, reversible, and displayed as the exact
contract change it will make BEFORE it is applied (the user approves a
number, not a vibe). Wording the user uses is kept verbatim in the
ledger with the compiled delta (training data for the local tier later
— work is work, captured once).

### 3.4 The preference ledger (memory)
  LedgerEntry { date, project?, user_words, compiled_delta, gate_overrides,
                 approved/rejected milestone hashes }
Cross-project patterns become project-agnostic defaults proposed (never
auto-applied) at intake: "you usually lock cameras at 35mm for product
work". This is how Blagent gets personal without asking.

### 3.5 Failure mode + test
Failure: user feels locked out mid-loop. Mitigation: stop-anytime is a
hardware-level right (S1 panel always live), and every plan is one
snapshot from rollback. Test at P3: interrupt a running plan mid-act,
steer with one delta, verify journal continuity.

---

## 4. U4 — Waste control (the budget is turns, not renders)

Renders are seconds (project lead's ruling); the real costs are model turns,
context growth, and repeated work. Each gets an explicit cap:

  W-1 TURN BUDGET  one model call per intent (SD §1). Retry ladder per
                   gate failure: 2 worker fixes -> escalate to guide
                   with evidence -> user at next milestone. The alarm-
                   ladder shape (tell, fix one by one, tell, stop) —
                   never an infinite agent loop.
  W-2 CONTEXT CAP  fixed frame (SD §9); history lives in the journal;
                   digest is delta-first; hard token ceiling enforced
                   by the governor, which COMPRESSES (not truncates).
  W-3 RENDER LADDER  check (CPU, 0 GPU) -> clay/workbench still ->
                   EEVEE keyframes -> final Cycles only at delivery.
                   Render only what gates flag: crops of failing
                   regions, frames that changed (remi-kailli fast
                   method: 1.5h -> from 3h per sequence, measured).
  W-4 PROBE SCOPE  numeric gates run on DELTAS: objects/moves that
                   changed since last pass (BOT_1 audits re-run whole
                   scenes — that is the waste this kills).
  W-5 CACHE LAW    RigSheet, StyleContract, CameraSheet, camera solves:
                   hash-keyed, cached, reused; invalidated only by
                   state_hash change of their inputs. Census once.
  W-6 PLAN SIZE    max ops per plan (e.g. 30); over-large intents are
                   split by the router; a plan that needs more is a
                   smell the guide tier decomposes.
  W-7 NO REBUILD   everything is a delta on journaled state; nothing is
                   regenerated from scratch after a milestone freeze.

Each cap is measured in the journal (turns, tokens, ms per stage) so
waste is VISIBLE per project — the report exists before optimization.

---

## 5. U5 — Designing gates that do not become the problem

The project lead's warning: hard gates fossilize; when user needs change, the
gate blocks the need instead of the defect. The design answer has seven
parts:

  G1. GATES ARE DATA, NOT CODE.
      The ENGINE is code (predicates over evaluated state); every gate
      instance is a declarative record in the plan:
        Gate { name, predicate, args, threshold, scope, severity,
                provenance, enabled }
      Changing what a project enforces is editing a record, never
      editing Blagent.

  G2. SEVERITY TIERS, NOT BOOLEANS.
      BLOCK (stop the plan, rollback) / WARN (journal, continue) /
      NOTE (visible in report only). A gate's severity is per-project
      config. Default severity for a NEW gate is WARN; a gate earns
      BLOCK only through measured history (G6).

  G3. OVERRIDES ARE FIRST-CLASS LEDGER ENTRIES.
      The user (or guide, with user authority) can pass a failing gate
      for a plan, a project, or permanently. Every override records:
      {gate, old threshold, new value, scope, reason, timestamp}.
      Overrides are how gates LEARN the user's actual need — the need
      changed, the gate record follows it.

  G4. GATE PACKS ARE VERSIONED.
      Packs (core-geometry, animation, lookdev, export) carry schema
      versions; plans declare pack versions; migration is explicit and
      journaled. A stale project opens with its OLD gates intact
      (reproducibility) plus a migration note — never a silent change
      of what "passing" meant.

  G5. ESCALATION INSTEAD OF DEADLOCK.
      A gate that fails its retry budget never loops; it escalates
      WITH EVIDENCE (worst frame, worst value, crop) to the next tier.
      Gates that cannot be satisfied are information, not obstacles.

  G6. GATE HEALTH METRICS (the self-audit).
      The journal tracks per gate: fire count, pass rate, override
      rate, and CAUGHT-DEFECT rate (measured by defect injection at
      test time: introduce known bad scenes, count what fires).
      A gate with a high override rate and low caught-defect rate is
      flagged REDUNDANT and proposed for demotion; the proposal goes
      to the user, never auto-applies. This is sculta's 0%-FPR/100%-
      recall discipline, made continuous.

  G7. PROVENANCE REQUIRED (the no-repeat law applied to gates).
      Every gate ships with the failure story that justifies it
      (penetration exists because BOT_1's claw lay on the floor while
      position metrics passed; read-back exists because matrices were
      stale through the bridge). A gate without a failure story is a
      hypothesis: WARN severity forever until it catches a real defect.
      Gates with stories cannot be silently deleted either — deleting
      one requires acknowledging its story.

  The result: gates are a tunable, self-auditing, versioned RULESET
  owned by the user, executed by an engine owned by Blagent. When user
  needs change, the ruleset changes with them (G1+G3); when the ruleset
  rots, the health metrics say so (G6); nothing hardens into dogma.

### 5.1 Gate taxonomy (the packs, v0)

  core-geometry   manifold, normals, degenerate faces, scale sanity
  contact         penetration (BLOCK), contact bands (WARN), clearances
  motion          continuity deg/frame, speed caps, foot-slide, pop
  exposure        frustum coverage, walk-out-of-frame, no-clip
  style-match     palette drift, contrast ratio, light-direction error,
                  silhouette IoU (Mirage masks)
  render-sanity   non-empty, exposure bounds, noise floor
  export          import round-trip, vertex count delta, UV presence

### 5.2 Failure mode + test
Failure: gate engine itself becomes the context hog (huge reports).
Cap: gate reports are bounded (worst-N offenders, one line each).
Test at P1: BOT_1 handover rebuild with the full pack on; report size
measured in tokens.

---

## 6. What this adds to SYSTEM_DESIGN.md

  - §0 AgentCore (the full-Hermes shape; skills are a late part)
  - §1 StyleContract replaces "guide judges taste" with a measured,
    frozen, user-owned contract (guide still judges at milestones)
  - §2 CameraSheet + camera-locked-before-detail workflow
  - §3 Milestone ladder M0-M5, three surfaces, steering deltas,
    preference ledger
  - §4 Seven named waste caps, each journal-measured
  - §5 The seven-part gate design (data/severity/override/version/
    escalation/health/provenance) + gate packs v0
  - Falsifiers added: style extraction accuracy (P3), gate-report
    budget (P1), interrupt-and-steer (P3), defect-injection recall
    per pack (P4)

Remaining known unknowns: NONE declared. The next unknowns will be
found by BUILDING (P0), which is the only honest generator of them.
