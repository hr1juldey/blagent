# DETACHED VIEWPORT: the web front end, state streaming, Rust CRDT orchestrator, 60-agent topology (task 23, 22 Dec 2026)

Owner's direction (task 23): a detached web viewport that looks and behaves like Blender but
executes on backend workers; Blender is the backend render engine; some orchestrator parts are
Rust (the merge path); Python/FastAPI streams state to a web front end; 50-60 agents work one
file; a CRDT-style merge layer (snapshot/ownership/diff/refuse-on-overlap) is required; voice +
hand + eye, because in 3D "hands and eyes and speaking and actually acting works better"
(owner, 22 Dec). What we do NOT build: full Blender-in-browser, VIGA's 47-76-call subprocess
loop (THESIS.md Round 5), a flat prompt blob. In-house ground: eido reader commit 517ada5
(dump a scene manifest from any .blend); clock.eido runs parse -> compile -> bridge -> execute
-> gates PASS (src/blagent/eido/{parse,compile,bridge}.py, src/blagent/engine/executor.py,
src/blagent/check/). Citations: in-house file paths, or DECISION.

## 1. THE THREE CANDIDATE FRONT ENDS

Constraints: 60 fps, transform gizmos, annotation, voice+hand+eye, low latency, runs on the
owner's 3060 box (measured: 12 GB, 1.2 GB in use), no new GPU. The front end renders the
orchestrator's state (section 2) and emits owner ops through the same path as agent ops (section 4).

(a) three.js/WebGPU in a browser tab. Gives: a real WebGL/WebGPU renderer on the 3060
(browser tab and the viewport share the card, no extra GPU), gizmos via
THREE.TransformControls, annotation = an HTML overlay layer over the canvas. Costs:
three.js is not a CAD kernel — no bmesh, no GN, no depsgraph; every mesh/material op
must carry geometry payload in the state stream; the front end never proves anything.
Latency budget: op -> ws -> orchestrator -> ack -> re-render, <50 ms end to end on
localhost (DECISION); 60 fps at 100k+ triangles on the 3060 is fine. One reason to
pick: it is the only option where annotation, hand tracking (MediaPipe WASM) and WebAudio
all live in one page with zero new processes.

(b) WASM-embedded lightweight 3D kernel (Sculta-style) in the browser. Gives: a closed
solid kernel (is_closed, CoW) in-page — the Bob kernel shape; Sculta's kernel is
standalone (THESIS.md: "no assembly, no rig, no live Blender"), so it proves only
closedness, not joint/contact. Costs: a WASM bmesh+GN subset is a six-month side
project; the kernel cannot render materials/lighting worth looking at; we would maintain
two kernels (Rust + WASM) with no gate between them. One reason to reject: it optimizes
the one part we do not need — a second proof kernel in the browser — while the real cost
is mesh payload over the wire, which (a) handles at 1/50 the maintenance.

(c) ComfyUI-style node-canvas front end + separate viewport pane. Gives: a second pane
where the owner drags the GN program (nodes), next to a render pane. ComfyUI's frontend
is exactly this (zread Comfy-Org/ComfyUI_frontend, one pass: Vue3 + Litegraph + Pinia
stores; executionStore subscribes to WebSocket execution events; node-graph edits are
JSON messages, never pixels). Costs: Litegraph is a 2D node editor with no 3D gizmos;
the 3D pane would still be three.js, so we build (a) AND a node canvas; ComfyUI's whole
UX is "press Queue, watch progress" — the opposite of Blender's live-drag. One reason to
reject: it steals the owner's hands from the 3D viewport to the 2D canvas; the owner's
interface is hands-on-the-object, not hands-on-the-graph.

PICK: (a) three.js/WebGPU in a browser tab, served by FastAPI StaticFiles. Three lines:
it renders the canonical state on the same 3060 the workers would burn, adding zero GPU
load; its op emitter (gizmo drag, annotation drop) is byte-identical to an agent's
transform verb — the one-op-two-sources law (P4); and every hand/eye/voice input the owner
named already exists as a browser API, so no new process, no new GPU, no new install
(DECISION).

## 2. THE STREAMING PROTOCOL

Stream STATE, not pixels. A pixel stream (MP4/WebRTC of a Blender render) is VIGA's shape
with better plumbing: every op costs an encode+decode round, and 60 agents make 60
viewports or one contested one. State streaming wins for 60 agents because (i) the front
end's own GPU renders the scene — no server GPU time on the hot path, Blender renders only
on the owner's 'look' request (section 5); (ii) an op is idempotent and diffable: a 4 KB
packet replaces a 2 MB frame and is the same record journaled and merged (section 3);
(iii) backpressure is per-op, so one slow agent never stalls 59 others (DECISION).

Transport (DECISION): one WebSocket per viewport, served by FastAPI (the 9843 bridge is
the template — src/blagent/eido/bridge.py). No MP4, no WebRTC for the live view; WebRTC
enters in P4 only for the one proof frame. 12-byte binary header
(msg_type:u8, seq:u32, owner:u32, payload_len:u32) + JSON payload; geometry payloads
switch to msgpack, never base64. Per-op on change: 60 agents x 2 ops/s = ~500 KB/s
worst case, well below a localhost ws budget (DECISION estimate; measured in P0).

The state packet (one line):
  {op:"mesh.edit"|"xform.set"|"prop.set"|"gn.node.set"|"obj.add"|"obj.del", object_id:u32,
   payload:{...}, seq:u64(logical clock), owner:u32(agent|owner-ui), nonce:u64, base:seq}

Fields: object_id — the stable id the reader assigns (517ada5 manifest ids, not bpy's
renumbering names — THESIS.md spine law: stable key, soft labels). op — catalog op family
(50-verb ISA surface, THESIS.md claim 2). payload — op-specific (xform: 16-byte matrix +
3 scale; mesh.edit: vertex-range + diff; prop.set: key+value; gn.node.set: node_id +
bindings). seq — the orchestrator's logical clock, not wall clock; the front end applies
packets in seq order. owner + nonce — the two CRDT inputs (section 3): who, and which
attempt.

Ack/nack loop: every op carries base:seq — "I apply on top of what I saw." The
orchestrator replies ack{seq, canonical_seq} if base is current or reconcilable, else
nack{seq, conflict_type, canonical_state_ref} — the conflict is the section-3 verdict and
canonical_state_ref is the snapshot the client rebases onto. A nack is never a retry.
Timeout: 200 ms no-ack triggers one resend (idempotent by seq); two misses freeze that
object with an amber outline + the ConflictReport in the annotation layer (DECISION —
what 'soft refusal' looks like in the UI).

## 3. THE CRDT MERGE LAYER (the heart)

The four-case conflict model, exact (DECISION, extending the 4-case sketch in task 23):

1. Different objects: independent. Merge is per-object state take; no interaction.
2. Same object, different props (material vs transform vs scale): commutative — merge the
   prop vectors element-wise.
3. Same prop: last-writer-wins on the plan journal's logical clock (seq), not wall time.
   The journal is total-order: every accepted op advances seq by 1; the nonce is only
   the attempt id for resends.
4. Same mesh, different vertices: NOT commutative. Vertex-range ownership is declared at
   plan time (P2); overlapping ranges on one mesh = hard refusal at plan time, not at
   merge time. This is Bob's gap as our opening (THESIS.md claim 4: Bob's "almost touch"
   is a warning, not a refusal; ours is a refused build) — we refuse BEFORE the op runs.
5. GN node tree: node-level ownership. A sub-tree of one node group belongs to one agent;
   cross-group joins (a new link between two agents' nodes) is case 3 on the link record.

Sculta's CoW rollback is the merge primitive (THESIS.md): the merge is
diff-of-two-snapshots, not op replay — op replay breaks at case 4 (two agents'
interleaved vertex edits on one mesh have no valid interleaving; that is why overlap
is a refusal, not a merge). The orchestrator holds a CoW page tree; merge(a, b) diffs
the two trees at object/prop/vertex-range granularity, applies cases 1-5 case-by-case,
and refuses case 4 overlaps in the plan phase.

### The Rust orchestrator API (exact signatures, DECISION)

```rust
// src/orchestrator/src/merge.rs
pub struct OwnershipMap;  // BTreeMap<ObjectId, Vec<(VertexRange, AgentId)>> + GN node table
impl OwnershipMap {
    fn declare(&mut self, plan: &Plan, agent: AgentId) -> Result<(), ConflictReport>;
    fn resolve(&self, obj: ObjectId, prop: PropKey, verts: VertexRange) -> Option<AgentId>;
}
pub struct Snapshot { pages: Arc<CoWPages> }   // Sculta primitive; O(1) clone
impl Snapshot {
    fn diff(&self, other: &Snapshot) -> Diff;  // per object/prop/vertex-range
    fn apply(&self, diff: &Diff, clock: LogicalClock) -> Result<Snapshot, ConflictReport>;
}
pub type ConflictReport = Vec<Conflict>;
pub struct Conflict { pub kind: ConflictKind, pub object: ObjectId,
                      pub a: (AgentId, ValueRef), pub b: (AgentId, ValueRef) }
pub enum ConflictKind {
    VertexOverlap { range: VertexRange },  // case 4: hard, at plan time
    PropLaterClock { prop: PropKey },      // case 3: the later seq owns
    SharedGnNode { node: GnNodeId },       // case 5
}
pub fn merge(a: &Snapshot, b: &Snapshot, om: &OwnershipMap, clock: &mut LogicalClock)
    -> Result<Merged, ConflictReport>;
pub struct Merged { pub snapshot: Snapshot, pub seq: u64 }
```

OwnershipMap (object-id + vertex-range -> agent-id) is the P2 data structure; Snapshot
(CoW) is the diff primitive; merge(a, b) -> Result<Merged, ConflictReport> is the whole
merge path — every agent's every op goes through it, and it is the only place a build
can be refused at plan time. ConflictReport lists, for each conflict, the object, the two
owners, and both values, so a fix round is mechanical: two numbers, one rule
(MARKET_PROOF_PLAN §fix-rounds).

The three assembly invariants (the refuse-not-warn contract, BPY_ISA_SPEC attachment
grammar, MARKET_PROOF_PLAN §QA GATE):
  I1 no two parts share a solid volume — exact clash == 0 at every state.
  I2 no floating joint — every joint is pinned by construction (frame on both parts).
  I3 contact-by-construction — declared contact pairs have gap == 0 at rest, gap in the
     declared range under motion.
These three are the assembly proof layer (THESIS.md: Bob cannot express them; ours
refuses the build). merge() refuses any op producing a snapshot violating I1-I3 before
applying it; the predicates are the same ones the eido gates already run
(src/blagent/check/expect.py) — the merge layer re-uses the gate engine, not a second
verifier.

Rust, not Python, for the orchestrator (DECISION, task 23 ruling): the merge path is the
hot path — 60 agents x 2 ops/s x 500-vertex-range diff = ~60,000 vertex diffs/sec at
steady state, which Python's GIL serializes; the logical clock is a single atomic u64
(the whole clock implementation); and plan-time refusal requires the OwnershipMap to be
authoritative in one process — a distributed ownership registry is the one design that
makes case 4 undecidable, so the orchestrator is the single-writer for ownership
(SYSTEM_DESIGN §7 single-writer law, extended to the merge layer). The eido executor stays
Python (the 517ada5 path is green, 157 tests); Rust is the merge + clock + ownership
boundary, exactly "some orchestrator parts are Rust."

## 4. THE 50-60 AGENT TOPOLOGY

Processes and edges (the owner's hands/eyes/voice are in the web viewport, not in Blender):

  OWNER (web viewport, three.js + hand/eye/voice, section 1/2)
    |  ws: state packets (section 2), owner ops (gizmo drag = transform verb,
    |  voice = text instruction, annotation = gate spec)
    v
  FASTAPI (Python: the streaming endpoint, static front end, the .blend checkpoint writer)
    |  op RPC: {op, payload, base:seq, owner:AgentId}
    v
  RUST ORCHESTRATOR (single process: logical clock, OwnershipMap, merge(), plan-time
    |  refusal (I1-I3), the canonical SceneStore snapshot, the op journal)
    |  fanout: per-object work items {object_id, ownership_grant, snapshot_ref}
    v
  N WORKERS (each = one eido executor + one SceneStore snapshot copy; no LLM, no
    |  conversation, no file I/O to the canonical — they write ops back to the orchestrator)
    |  op results: {plan_jid, op, result_snapshot_delta, gate_report}
    v
  RUST ORCHESTRATOR (merge() -> canonical snapshot; gate report; conflict or ack)
    |  state packets back to the owner (section 2 ack/nack loop)
    |  checkpoint: .blend write (section 5, one per hour max, owner's power-cut law)
    |  on 'look' request: proof frame render (section 5)
    v
  BLENDER (headless, port 9843: the render engine, the .blend archive, the depsgraph
      verifier — runs ONLY on the owner's 'look' request or at checkpoint, never in the
      per-op path)

The message on each edge is the section-2 state packet or the section-3 conflict/ack
record. No edge carries a pixel or a conversation; the journal is the shared memory
(EIDOGRAPH_HARNESS §4: "Roles do not pass screenshots to each other; they pass a program
diff and a proof record").

Which of the 50-60 are LLM agents (DECISION, the count is the curfew law's direct
consequence — MARKET_PROOF_PLAN: the owner's 12:00-18:00 IST curfew on API-billed work
means ~6 h x ~10 LLM calls/h per window, not per build):

  LLM agents: 4. One GUIDE (intake + milestone adjudication, SYSTEM_DESIGN §8) + 3 at the
  4-touch points (PLAN/FIX/LOOK/RECORD, EIDOGRAPH_HARNESS §5: "exactly four LLM calls,
  each named, and nothing else"). These are the only ones that spend API tokens.

  Dumb workers: 52-56. Each is a deterministic eido executor + gate runner on its
  object's snapshot copy (src/blagent/engine/executor.py, already headless-tested). No
  LLM, no conversation; their "intelligence" is the catalog + gate predicates + the
  skill-tree path (EIDOGRAPH_HARNESS §6). A new agent that joins mid-build reads the
  journal, not the conversation. The count is a scaling knob: P0-P2 run at 1-2 workers;
  the 50-60 regime is the target scale and the orchestrator's job is to make 60 behave
  like 2 (case 1 is per-object, case 4 is refused at plan time — the orchestrator never
  sees a non-refusable cross-object conflict, DECISION).

## 5. BLENDER AS BACKEND, PRECISELY

The .blend file is the persistent ground truth. The web viewport is a fast copy: it
renders the orchestrator's canonical snapshot, not a Blender state. The escape hatch:
the owner opens the last checkpoint .blend in real Blender and it is valid — that is the
whole contract. The headless reader (517ada5) already dumps any .blend to a scene
manifest; the writer path is the same manifest serialized back to .blend via bpy (the
9843 worker), and the manifest schema is the reader's, not a new format (DECISION —
one manifest, two directions, measured at 517ada5).

Checkpoint cadence (the owner's power-cut law, MARKET_PROOF_PLAN: "the checkpoint is
written BEFORE the 30% wipe"; Chintak checkpoint law = one write max per hour): the
orchestrator serializes the canonical snapshot to .blend at most once per hour, or
immediately before a declared 'look' request, or on owner request — never on a per-op
basis, because a per-op .blend write is the VIGA loop with a file instead of a
subprocess. Between checkpoints the op journal is the recovery record: on power cut,
the last .blend + the journal since it is the resume point (EIDOGRAPH_HARNESS §4).
The journal is append-only JSONL, one line per accepted op, seq-ordered — a 5-minute
recovery is journal-replay, not a rebuild.

The 'look' step (the 4-touch loop's third touch, EIDOGRAPH_HARNESS §5: "One vision
call, only to answer 'does this read as the reference.' Allowed only after the numeric
gates pass. This is the one screenshot; the count is a budget on the page"): the owner
(or the LLM LOOK call) requests a proof frame; the orchestrator writes the canonical
snapshot to a temp .blend, the 9843 worker renders one low-sample frame from the
declared camera, streamed back over a one-shot channel (not the ws state channel,
DECISION — one frame, not a stream). This is explicitly NOT VIGA's per-action PNG loop:
the proof frame is at most once per 4-touch build, the numeric gates (the merge
layer's I1-I3) run on every op, and the owner's live view is the front end's own GPU.
The VIGA contrast, stated: VIGA = subprocess Blender + pixels-in/feedback-out per
action (47-76 calls, THESIS.md); here Blender = render engine + .blend archive,
touched only on 'look' and checkpoint.

## 6. THE BUILD ORDER (P0-P4, each: input, output, the gate, time estimate on this box)

Gate = a test that can FAIL. All times on the 3060 box; "box" = this machine, no new GPU.

P0 — 1-agent state-streaming viewport (input: clock.eido; output: a browser tab with
one object, one gizmo; the drag goes through FastAPI + orchestrator + back as a state
packet; no merge, no second agent. GATE: the drag moves the object in <50 ms
(stopwatch test, DECISION: 50 ms is the P0 number, measured not assumed); killing the
tab and re-opening shows the same state (the journal survived). Time: 2-3 days.

P1 — the merge layer with 2 agents on disjoint objects (input: P0 + a second worker
editing a different object of clock.eido; output: the Rust orchestrator with
OwnershipMap + Snapshot(CoW) + merge(a,b) running cases 1 and 2; both agents' ops land
in the canonical snapshot. GATE: kill one agent mid-op and the other's ops still merge
and the journal is total-ordered — a test asserting seq is strictly monotonic, which
fails if a merge drops an op. Time: 3-4 days (Rust is new to the repo; the CoW page
tree is the bulk).

P2 — vertex-range ownership + the refuse-on-overlap test (input: two agents that both
edit overlapping vertex ranges of one mesh — the scissor-lift twin-edit case,
MARKET_PROOF_PLAN §demo B; output: OwnershipMap.declare() live; the overlapping plan
is refused at plan time with the ConflictReport naming the range and both owners.
GATE: agent A owns [0,120), agent B declares [90,200) — the merge layer returns
ConflictReport(VertexOverlap[90,120), owners=A,B) BEFORE either op executes and B's
plan is marked REFUSED in the journal; fails if the refusal happens at merge time
instead of plan time (Bob warning vs. refusal, THESIS.md claim 4). Time: 2-3 days.

P3 — the 4-touch loop wired through the orchestrator (input: a full build goal (e.g.
the scissor-lift spec); output: PLAN (LLM, 1 call) -> FIX (LLM, <=3 rounds) -> LOOK
(proof frame + 1 vision call, section 5) -> RECORD (fingerprint + resume paragraph,
LLM 1 call), all four touching the orchestrator; 'look' = a rare Blender proof render,
not a per-action PNG. GATE: the 4-touch budget test — the build completes with <=4 LLM
calls and <=1 proof frame (a journal counter the test asserts; the 47-76 VIGA baseline
is the number it must beat, MARKET_PROOF_PLAN §token economy), and the proof frame is
requested AFTER all numeric gates pass (EIDOGRAPH_HARNESS §5 ordering). Time: 3-5 days
(the loop logic exists; the journal wiring is the work).

P4 — voice + hand, one op two sources (input: P3 + a hand camera + a microphone;
output: voice is transcribed and dispatched as a text instruction to the same agent
channel; the hand grabs a gizmo via MediaPipe landmarks and emits the same transform
op as the agent's transform verb — one op, two sources, the orchestrator does not
care which. GATE: the one-op-two-sources test — the same op, emitted by a worker
agent instead of the hand, lands in the journal byte-identical except the owner
field. Fails if the hand path bypasses the orchestrator (writing the scene store
directly would break I1-I3). Time: 5-7 days (hand-tracking latency budget 100-150
ms, DECISION — a slow input, not a 60 fps one).

Total: P0-P4, 15-22 days if the worker is focused and the curfew law holds (the LLM work
in P3-P4 runs 12:00-18:00 IST; P0-P2 burn no API tokens and have no curfew — the build
order is sequenced so the LLM-touching phases land in the window, DECISION).

## 7. THE ONE-PAGE RISK LIST (the 5 that would make this fail, and the early test that
catches each one in P0/P1, not P4)

R1. State packets too big for 60 agents at 60 fps on the 3060 (no LOD). Early test:
P0 gate measures round-trip latency at clock.eido; P1 extends to 2 disjoint objects
at 120 packets/s — if that blows the 50 ms budget, 60 agents will 30x it, and the
fix (LOD / per-agent vertex budget) has to be found before P2. The test is the
stopwatch, not a render.

R2. Vertex-range ownership declaration is wrong at plan time, or the OwnershipMap is a
distributed registry (making case 4 undecidable). Early test: P2's scissor-lift
twin-edit gate; if the refusal fires at merge time instead of plan time, the test
fails and the fix is to keep the OwnershipMap in the single-writer orchestrator
(the DECISION in section 3 — the whole reason it is Rust and not a Python socket).

R3. The .blend checkpoint writer path is not valid — the canonical snapshot serializes
to a .blend that real Blender rejects on open, and "Blender as backend" collapses into
"Blender is optional," the Rust-clone game we are not playing (THESIS.md claim 1).
Early test: P1's checkpoint step — write the snapshot, open in the 9843 worker, run
the 517ada5 reader, diff the manifest; fails if any object id, vertex count, or
material key differs. Must pass at P1: a P4 .blend that doesn't open means 4 days
of voice/hand work built on a broken archive.

R4. The 4-touch loop's LOOK step leaks into a per-action render habit — proof frames on
every op and the VIGA 47-76-call loop is back with better plumbing. Early test: P3's
gate asserts <=1 proof frame per build, requested AFTER all numeric gates pass
(EIDOGRAPH_HARNESS §5 ordering); if the owner requests frames before gates pass, the
P3 gate catches it on the first run; the fix is to grey out the 'look' button until
gates pass (a UI guard, DECISION).

R5. The Rust orchestrator's merge() is not actually O(1) in agent count — declare() is
O(vertex_ranges x agents): 60 agents x 1000 ranges = 60,000 comparisons per declare, a
hot path if every agent declares on every op. Early test: P1's 2-agent case measures
declare() cost; if >10 ms at the P1 range count (DECISION: the ownership check must
not dominate an op round-trip), the fix is a per-object sparse index, not a global
BTreeMap, and it lands in P1, not P4.

---
Every citation is an in-house path (517ada5 manifest, src/blagent/eido/{parse,compile,
bridge}.py, src/blagent/engine/executor.py, src/blagent/check/expect.py,
MARKET_PROOF_PLAN_2026-12-20.md, EIDOGRAPH_HARNESS_2026-12-22.md, THESIS.md in
~/.hermes/cache/scratch/eidograph-research/, SYSTEM_DESIGN.md) or marked DECISION.
ComfyUI's frontend was one zread pass (stores + executionStore + WebSocket execution
channel), no repo download.

## Section 8: The Team Protocol (borrowed from InVideoIO's collaborate.md, owner's order 22 Dec 19:55)

The machine merge (section 3) is half the story. InVideoIO's open-source skills show the
other half: a SOCIAL ownership layer on top of the data ownership layer, because 50-60
agents on one file is a team problem, not just a data problem. Their model (dug via gh CLI,
invideoio/skills:skills/invideo-pipeline/references/collaborate.md):

- ONE OWNER PER PART. An agent that wants to change a part it does not own asks the owner
  (or the human) first. The request is a normal op, not an error: `ownership.request{part,
  from, reason}`; the owner or the human answers, and the answer is journaled. This is the
  "talk to me" path of task 20 made into the protocol's normal operation, not its failure
  case.
- REGISTER A NAME. Every agent registers a short plain name (music, color, captions, scissor,
  camera) at project start; every op carries it in the owner field, so the journal reads
  as a team, not as noise. The owner field of the state packet (section 2) IS this register.
- READ BEFORE EVERY CHANGE. The base:seq rule (section 2) is the machine form; this is its
  team form: an agent checks the journal for anything touching its part since its last op,
  and rebases or re-asks if something did.
- NEVER OVERWRITE WHAT A HUMAN NOTED ON. Alternatives go on branches (the .blend checkpoint
  is the branch head); main is what the human approved. The branch concept maps to the
  checkpoint cadence: one branch = one hour's work = one checkpoint, the owner's power-cut
  law already in section 5.
- DISAGREEMENT IS SHOWN, NOT SETTLED. When two agents disagree, both versions go on a
  branch and the human watches both; the argument is for the viewer (the owner of the file),
  never for the agent's own cut. One push, then let go.

DECISION: the Rust orchestrator carries the machine layer only (section 3, the hot path).
The team layer runs in FastAPI (it is request/response, not the hot path): ownership.request,
ownership.grant, branch.new, branch.checkpoint. A single OwnershipRegistry table in
FastAPI's SQLite, one row per part, is the source of truth the orchestrator's
OwnershipMap is projected from at plan time.

## Section 9: The Pipeline Layer (the business, not the editor)

InVideoIO's money is not the editor: it is the CSV-to-N-assets pipeline
(invideoio/skills:skills/invideo-pipeline/SKILL.md). "At scale you stop editing videos and
start editing the system that makes them." The batch is as good as its worst row, so the
craft goes on the edges (longest name, empty cells, ALL CAPS, other scripts, zero/one);
pilot 5-10 rows from the extremes, get approval, then run the rest.

Our shape, the same law:
- A PARAMS CSV: one row per asset (a scissor-lift variant, a jet-exhaust variant, a
  car-suspension variant), columns = the .eido program's typed params.
- The PIPELINE: CSV row -> .eido instantiation (params bound to the narration's typed
  params) -> blagent run -> .blend -> Workbench proof frame. One row's failure is a named
  refusal with its journal, not a crash of the batch.
- WORST-ROW PILOT: before a batch, run the 5 hardest rows (max bone count, zero-curve,
  missing-material, longest-name, all-caps) by hand; what changed between them is the
  variable, the rest is locked.
- COST MODEL, STATED PLAINLY (DECISION, owner ruling pending): the generators MAY be API
  (ControlNet, SD, 3D gen, voice — InVideoIO owns zero models and rents all of them; that
  is why their per-unit cost at scale is near zero). What we MUST own: the executor, the
  merge layer, and the .blend archive — those two are where our opening against Bob and
  VIGA lives. The local-everything bet does not have to be total; the LOCAL bet is on the
  things that make the file real, not on the things that make the pixels.
- THE THING WE SELL (the open ruling, one of three): the .blend (the asset, one-time),
  the access (the pipeline as a service, recurring), or the editor (the detached viewport,
  the tool itself). InVideoIO sells the output at the top of the market while the tool is
  their cheapest cost center. Owner decides; the architecture is neutral to all three.

The pipeline is P5 in the build order: input = a 3-row CSV of the scissor-lift variant
params, output = 3 .blend files + 3 Workbench proof frames + the worst-row pilot report,
gate = a row that fails its .eido check gate is refused with its journal and the batch
continues (the batch never crashes on a bad row).
