# Mixar: the software architecture, and what we take from it

Owner, 25 Dec 2026: "I am not talking about models ... how they are creating those things and software
architecture is what we learn from them." Source read: github.com/Mixar-AI/mixar-app at HEAD (pushed 24 Dec
2026), GPL-3.0, 675 stars, about 2,200 Python module files beside the Blender 5.3 fork. Every claim below
names the file it comes from. Models are out of scope here; the owner can rent any model.

## 1. The shape

1. A fork of Blender 5.3, but the fork is an OVERLAY, not edited source. Upstream Blender is a pinned git
   submodule (`upstream/`); Mixar's own tree (`src/`) is copied over it by `make build` (rsync), CMake gets a
   few extra targets through `cmake/mixar_overrides.cmake`, and the generated tree is built. Their rule, in
   the README: never run cmake or make inside the generated `source/`. So upstream upgrades are a submodule
   bump and the overlay re-applies. Their own code never lives inside an upstream file.
2. Everything of theirs on the Python side is ONE package, `mixar`, with two layers:
   `bootstrap/*_module.py` (one file per feature: register, unregister, never break startup) and
   `modules/<feature>/{core,ui,...}` (core has no UI; ui has operators and properties). A feature is a
   folder with a contract: `core` does the work without touching windows, `ui` binds it.
3. The agent ("Mixie") is a backend LLM that drives Blender through a TOOL SURFACE and through generated
   bpy scripts run in a sandbox. The desktop is the hands; the brain is remote (BYOK lets the user point the
   brain at their own provider key).
4. Long work never runs in the UI process: a separate render worker process, a headless sandbox child
   process, daemon threads for HTTP, and one unified job queue that every feature shares.

## 2. The patterns, each with its mechanism and its lesson for us

### 2.1 One job queue for everything (modules/common/job_queue)
A `Job` dataclass with a fixed state machine: PENDING, RUNNING_SUBMIT, RUNNING_POLL, RUNNING_DOWNLOAD,
SUCCESS, FAILED, CANCELLED, PAUSED_AUTH. Every async feature (image generation, 3D generation, scene
reconstruction, upscaling, texturing) goes through the same queue (`enqueue_generation` in
node_execution.py). Results arrive as pushes over a WebSocket; while the socket is down a watchdog polls
the backend so a finished job is never stranded. Downloads run on a daemon thread and schedule the import
back on the main thread. The moodboard nodes merely MIRROR queue jobs (node_job_bridge.py maps JobState to
the node's displayed state); the canvas is a view of the queue, not a second scheduler.
Lesson: our fit has three schedulers that know nothing of each other: the leader's loop, the spool
directory for the workers, and the bash watcher. Replace them with one job model and one state machine:
the leader, each worker probe, the judge runs, the decomposition, the projection, all are jobs with a
state, an owner, a deadline and a result file. The live page then shows the queue, not three logs.

### 2.2 The render worker: a separate process with a line protocol (modules/common/render_worker)
One warm worker per job kind (preview, export, reference), started on first use and stopped after an idle
TTL. Parent to worker: one JSON object a line over stdin (job id, kind, snapshot path, scene, view layer,
params, out). Large payloads travel as FILES in the job folder; a line only names them. Failure model:
every outcome is a fixed code, never a path or exception text. A crash after `started` resends the job once
to a fresh worker, then fails it as `worker_crashed`; a boot failure retries once, then `worker_unavailable`,
and after repeated boot failures the session stops starting workers and every caller takes its in-process
path. A job past its deadline is killed with its worker. Cancel kills the worker (the only reliable way to
stop native code). State is touched on the main thread only; the stdout reader thread fills a queue.
Lesson: our mat_net workers are exactly this, built ad hoc: spool files, `.done` markers, a leader-pid
guard that failed on a zombie. Take their contract: fixed failure codes, one resend on crash, boot timeout,
idle TTL, deadline = kill, cancel = kill. Our "VRAM full, GPU idle" morning is their `worker_crashed` case,
handled in a paragraph.

### 2.3 The snapshot: how a worker gets the document (render_worker/snapshot.py)
`save_as_mainfile(copy=True)` is the one safe way to hand the document to another process: Blender's own
writer, no state change, edit-mode meshes flushed, thumbnail off (it was an EEVEE render that cost seconds),
relative paths remapped so textures resolve in the worker. Painted or generated images that were never saved
are written beside the snapshot as raw pixels with a manifest (dtype included) and restored in the worker.
A preview snapshot is reused while the scene fingerprint holds and each image's change key (size, channels,
CRC-32 of the buffer) still matches; the CRC costs a tenth of the write it saves.
Lesson: our workers each open the base blend and re-apply the whole theta; the scene is rebuilt per probe
because nothing else was safe. Their answer: write one snapshot, hand its path to every worker, restore the
dirty pixels from a manifest. This is what makes a worker cheap enough to be a unit of scheduling.

### 2.4 The sandbox: agent scripts run generated bpy (space_mixie_chat/core)
The agent writes bpy scripts; they run through an AST validator (`sandbox_validator`, `SandboxViolationError`)
over a controlled surface: `sandbox_bpy`, `sandbox_builtins`, `sandbox_modules`, `sandbox_import`, a
denylist, and narrow helpers for the things scripts actually do (`sandbox_arrays`, `sandbox_mesh`,
sandbox_editmesh`, `sandbox_transform`, `sandbox_topology`, `sandbox_evaluated`). A headless second Mixar
process exists for heavy work (`sandbox_supervisor.py`: the GUI owns it, launches it on demand, kills it at
shutdown). Scripts run in lanes with a slot processor; everything that must touch the document is routed to
the main thread (`main_thread_routing`, `main_thread_executor`).
Lesson: when an agent drives Blender, give it a typed surface, not raw bpy. Our agents call `bpy` through
whole scripts today; the discipline we already want (mistakes on copies only, stop anytime) is what their
sandbox enforces mechanically.

### 2.5 Undo that survives timers (common/utils/undo.py, bootstrap/undo_state_guard.py)
Async results are applied from a `bpy.app.timers` tick, which has no window, so `ed.undo_push` fails its
poll and the result never enters the undo stack. The consequence they name: the next Ctrl+Z jumps to the
checkpoint before the import, and the redo predates it too, so a paid asset is gone past redo. Their fix:
`push_undo_step` retries inside a borrowed window. Per turn the agent gets a budget of checkpoints
(`AGENT_UNDO_MAX_CHECKPOINTS_PER_TURN`), render tools and neutral tools are classified, and a turn can be
resumed (`turn_checkpoints`, `turn_resume`, `checkpoint_budget`). Transient status flags that live on the
Scene because C++ reads them are snapshotted before an undo and restored after, so a status pill cannot
flip back to "running".
Lesson: our fit's writes into the scene have no undo story at all: best_theta is our only checkpoint. For
anything an agent does to the owner's file, a per-turn checkpoint budget is the minimum.

### 2.6 A scene graph the agent reads instead of bpy (scripts/dev/scene_graph)
One scene walk builds a NodeRegistry (identity, world AABB of the evaluated box, reused by every layer).
Relation layers read the registry and emit triplets (subject, object, relation); layer-local ids never
collide. A depsgraph watcher keeps a STORE dirty; `get_view()` refreshes incrementally and rebuilds only
when the revision advances. The agent never ingests the graph: it calls `scene_graph_summary`, then
`describe_object`, `neighbors`, `find_objects_in_relation`.
Lesson: our fit's "regions" list is a flat table; the owner's questions are relational ("the bucket under
the drum", "the wall behind the stairs"). A small registry with relations gives the agent orientation
without dumping bpy.

### 2.7 The moodboard: a dataflow canvas over the queue
Nodes are persistent projections of a backend catalog (node_schema.py "projects backend catalog schemas into
persistent, reusable canvas blocks"); executing a node enqueues a queue job; the node's displayed state
mirrors the job; results land as new nodes (`connect_image_results`, `create_asset_result`); a frame grows
around its owner's results (`grow_owner_frame`). Schemas are sanitized before they reach saved RNA
(strings clamped, choice rows synced), and assemble parameters reset and sync from the schema.
Lesson: our fit is a script with flags; their pipeline is a graph a user can read and re-run. For us the
translate is: a fit "run" should be a graph of jobs (decompose, project, judge, fit light, finalize) whose
nodes are visible on the live page. The page then explains itself.

### 2.8 Robustness as modules, each with a narrow job
`stall_watchdog`: a native monitor names the breadcrumb that held the main loop; a Python thread polls the
main-loop iteration counter and dumps the main thread's frames into the same `stalls.jsonl` so a record and
its stack join on the iteration. `session_recovery`: a journal, save points, a restore prompt at the splash
(operators registered before UI discovery, because the splash draws first). `operation_history`: a
persistent per-scene history id and manual-op capture handlers. `shutdown_hooks`, `crash_reports`,
`retired_addons`, `render_device`, `render_defaults`. Every bootstrap module wraps register and unregister
in try/except: a feature that fails to register logs and never breaks startup.
Lesson: our watcher is a bash loop reading logs. Their layer is: write facts to jsonl with join keys,
watch the loop's heartbeat, recover sessions from a journal, never let one feature's failure stop the app.

### 2.9 The transport: JSON-RPC over a local socket, MCP as a stdio shim (mcp_bridge, mcp.py)
The desktop serves a local HTTP/JSON-RPC endpoint with a bearer token; `mcp.py` is a standard-library stdio
launcher so Claude Desktop or Codex can talk to the open app (the desktop owns auth; the shim sees only a
local token). Discovery writes a record (port, token) under `~/.mixar`; "Never retries a submitted
mutation": a call whose answer was lost raises `Unconfirmed` with the call UUID so the model recovers it by
status instead of running it twice. Tools the desktop serves itself (`mixar_ui_*`, `mixar_scene*`,
`mixar_project*`) never go to the backend. Tests isolate the discovery dir so a test never leaves a marker
that blocks the real app for fifteen minutes.
Lesson: exactly-once for mutations is a status query with a UUID, never a retry. Our relaunch loops (the
watcher relaunching on a crash, twice, because two watchers ran) are the failure this design removes.

### 2.10 Tests outside Blender (tests/conftest.py)
"Standalone tests run outside Blender; conftest.py supplies bpy stubs." Core code is written so it can be
tested with stubs: the module docstrings repeat "No bpy at module level" (protocol.py, supervisor.py,
stall_watchdog.py). Autouse fixtures isolate every test from the developer's real config directory.
Lesson: our core logic lives inside the bpy harness (mat_net is one 1,200-line file with bpy at import).
Their rule makes the core testable in a second. Split: pure core (no bpy at import) and a thin bpy
harness; test the core with stubs.

### 2.11 Build and release
`.env` with `MIXAR_ENV=Dev|Prod` selects backend URLs baked into the build; the CMake reader strips
comments from env values (a trailing comment once read as ON and cost an hour of cubins); packaging per
platform with pinned toolchains; a QA smoke test that runs the built binary in background, imports the
runtime, packs an image material, saves and reopens a scene, renders a small CPU frame and writes a JSON
verdict. A GUI automation harness exists in Dev builds only.
Lesson: one smoke test of the built artifact that writes a verdict file. Our dry runs are close; make the
verdict a file the page reads.

### 2.12 The paint module and the layered material
Layer-based painting with a material checkpoint (lookdev360_utils.save_material_checkpoint writes a JSON
of the material state, restore brings it back), UV unwrap ensured before texturing, OBJ export for the
texturing service, textures downloaded to temp files and loaded as images, a lookdev material created and
applied to the selected objects. "Imported PBR layers" turn generated maps into paint layers.
Lesson: the material checkpoint is our best_theta for materials: write it before a generated change,
restore on refusal.

## 3. What we take, in order

1. One job model and state machine for the fit (leader steps, worker probes, judge runs, decomposition,
   projection), with fixed failure codes, deadlines, cancel by kill, one resend on crash. The spool, the
   bash watcher and the leader loop become three producers of the same queue.
2. The snapshot contract for workers (copy-save, pixel manifest with change keys, reuse by fingerprint).
3. Core without bpy at import, tested with stubs; the bpy harness thin. mat_net split along that line.
4. Undo checkpoints with a per-turn budget for anything an agent does to the owner's file.
5. A scene registry with relations for the agent's orientation.
6. The live page as a view of the queue and the graph of jobs (it already shows state; make the state
   the queue's).
7. Exactly-once for mutations: a UUID and a status query, never a blind retry.
8. The artifact smoke test with a verdict file.

## 4. What we do not take

1. Forking Blender. The owner's ruling (20 Dec 2026) is to build on the software, not modify it. Mixar's
   overlay keeps their code out of upstream files, which is the same discipline we keep with packages and
   the bpy module.
2. The dependence on a hosted brain. Their agent, generation and texturing all call a paid backend; the
   owner's constraint is local first. Their patterns above are backend-agnostic.
3. Node canvas as the user's main surface before the pipeline beneath it is trustworthy. Their canvas
   projects a catalog; ours would project a queue that is still learning to be honest. Queue first.

## 5. Where the files are

The source read for this brief is cached under
`~/.hermes/cache/scratch/mixar_src/` (the files named above) and the file list under
`~/.hermes/cache/scratch/mixar_files.txt`.
