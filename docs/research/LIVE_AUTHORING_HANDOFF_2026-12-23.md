# Live authoring inside Blender: handoff to Claude (context, the decided model, the architecture we need)

23 Dec 2026. Written by the blender agent's builder on the owner's words. The collaboration MODEL in section 2 is
DECIDED (the owner ruled it); do not propose a different one. Design the ARCHITECTURE for it: the exact Blender
mechanisms, the schemas, the file layout, the prototype order. Where the model cannot hold, say so plainly and
name the smallest change that would make it hold. Background reading in the same folder: the question brief
LIVE_AUTHORING_BRIEF_2026-12-23.md and the findings LIVE_COLLABORATION_FINDINGS_2026-12-23.md.

## 0. What the owner wants (his words, compressed)

1. Blender is open. The agent knows what he clicked, dragged, moved and selected, live.
2. Voice, no terminal: a system-wide hotkey starts the agent inside Blender from a backend; a popup for text only
   when needed; otherwise he works in 3D and the agent gets the semantic sense.
3. Local models will do this later; the design must be able to run on them, but need not today.
4. Three or four Blender files open is unacceptable: content swaps inside ONE instance, with versions, without
   bothering him, inputs and outputs still in the 3D viewport.
5. If Blender's viewport cannot be that surface, what is the second system?
6. Real time, without blocks.

## 1. What exists today (measured facts)

1. Blender 5.3.1 on CachyOS Linux (KDE). The Blender Lab bridge on 127.0.0.1:9877: JSON plus one NUL byte each
   way, runs Python inside the UI process, returns stdout and stderr, operators work. A 50 ms pump on 7701 runs
   `bpy_exec` with no error text and dies when a file is reloaded inside it. Both are bwrap-sandboxed.
2. A script on the 9877 lane runs on the UI thread under the GIL: a long script freezes the viewport. Nothing
   queues work today.
3. The scene is ONE .blend iterated in place by a merge placement: nothing moves unless named (REMOVE, MOVED,
   REIMPORT lists); his hand edits are read back from the scene and become parameters; a file he calls done is
   never touched again, copies only.
4. Geometry is procedural: a verb library (sand3d) builds meshes in plain Python processes, exports GLB, and the
   9877 lane imports it. Cloth is baked in a background Blender (NeDO, 2 to 4 minutes on the CPU) and imported as
   a frozen mesh.
5. The agent shows its edits by switching `window.scene`, redrawing, and taking screenshots under `temp_override`.
   The owner watches the viewport and wants live visibility and stop-anytime control.
6. A local STT runs on this machine; the owner keeps two cores for it and for browsers. A wake word was tried
   and is broken; push-to-talk is the preferred trigger.
7. Known from the findings: `depsgraph_update_post` fires on every change and mode switch; `undo_post` marks a
   committed gesture; `window_manager.operators[-1]` names the last operator; a handler that changes data the
   viewport reads can crash Blender, so changes defer to a timer; `bpy.app.timers` is the non-blocking lane but
   has no `context.object` and never fires headless; Godot 4 has a Remote scene tree and a WebSocket JSON-RPC
   editor bridge (MIT).

## 2. The decided collaboration model (ours; design for this)

2.1 One truth: the live file. He edits it with the mouse; the agent edits it through the lane. Both leave undo
    steps. Everything reads that one truth; nothing caches it.
2.2 The agent's eyes: an edit-event stream. A compact scene digest (per object: name, world matrix to 1 mm;
    plus selection, mode, cursor) recomputed on `depsgraph_update_post`, debounced 100 ms, diffed. On
    `undo_post` the gesture is committed and the last operator names it. Attention every 500 ms: the view
    matrix, the selection, the cursor. One low-resolution screenshot per committed event. Speech from a
    push-to-talk hotkey through local STT, stamped on the event timeline.
2.3 Intent from events, rules first, a local model later: a move with no words is a placement parameter
    update (the live transform read back into the parameter file); words plus a selection or an attention
    object resolve to that object's parameters; "this one", "here", "more" resolve to attention, then
    selection; unknown words become a question in the popup, never a guess; a new object he adds triggers the
    asset gate (is this a reference for an asset to model?).
2.4 Turn-taking: the agent never touches what he has selected or is transforming (a modal operator in
    progress is a lock); one agent step per 300 ms quiet window after an undo_post; a step is at most 100 ms
    of UI time and exactly one undo step, so his Ctrl+Z is the stop button; longer work goes to a plain
    process or a background Blender and returns as a frozen mesh imported in timer-chunked pieces; before
    each step the agent re-reads the live state (last-writer-wins forbidden).
2.5 Versions in one instance: the live file holds instances and his placements; libraries hold versions
    (assets/<name>/model.glb plus params.json and report.json); a swap is delete, import, keep his transform;
    iteration versions are copies; alternatives are scene tabs.
2.6 Voice and popup: the hotkey (KDE, likely Wayland) starts the local STT; the transcript goes to the agent
    backend; the agent acts through the lane; the popup is for numbers and unknown words only.
2.7 Second system, only if the viewport cannot take it: Godot 4 (Remote scene tree, WebSocket JSON-RPC
    bridge) for a real-time shared graph; Three.js as a viewer only.

## 3. What we ask you to design (each with the exact mechanism, the schema, and its price)

A1 EVENT CAPTURE. The handler and msgbus subscriptions to register, what each fires on, the debounce, the
   digest format and its size, the diff-to-event rules, how the undo step and its operator properties are
   read, and how a modal operator in progress is detected as a lock. State what cannot be captured and why.
A2 INTENT. The event schema (JSON), the intent schema the blender agent acts on, the rules for 2.3 as
   pseudocode, the parameter-name mapping from his vocabulary, and the hand-off point where a local model
   replaces the rules (inputs, outputs, expected size class).
A3 THE QUEUED LANE. Make the 9877 lane non-blocking: a timer-queued executor inside Blender (bpy.app.timers
   or a modal operator) that runs agent steps in slices under 100 ms, cancels mid-way, reports progress, and
   keeps the viewport live. The protocol between the agent backend and this executor.
A4 SWAP. The in-place object replacement that keeps his transform, modifiers, materials, parenting and
   names; what flickers; what cannot swap without a reload; the library layout for versions.
A5 HOTKEY AND VOICE. The Linux KDE Wayland mechanism for a system-wide push-to-talk, the local STT process
   and its model class, the socket to the agent backend, the latency budget, and the popup (a Blender popup
   via the lane or a small always-on-top window outside the sandbox).
A6 THE PROOF SESSION. Twenty scripted edits (clicks, drags, a rotation, an edit-mode enter, four spoken
   commands, one new object, one mid-gesture agent attempt) with the gates: 18 of 20 events captured, 90
   percent intents right, first action within 150 ms, worst frame time under 120 ms.
A7 CRITIQUE. Where the decided model breaks under Blender's real behaviour (the GIL, modal operators, the
   sandbox, handler reentrancy, code-switched Hindi-English speech), and the smallest change that fixes each.
A8 DATA MODEL. The canonical data model of the whole system and where each part lives: the scene state (Blender's
   own data, read, never mirrored blindly), the edit-event log (append-only, on disk, what format and size), the
   attention trace, the transcripts, the parameters with provenance (today a params.json per asset: value, source,
   confidence, range, pinned), the asset versions, the scene versions (copies plus git), and the intents and the
   agent's actions (each one undo step). Say what is the source of truth for each, how the two sides (his hand and
   the agent) stay consistent with it, and how a later replay or audit reads it back.
A9 RUST OR NOT, CRDT OR NOT. (a) Does this collaboration system need Rust: give the latency budget per component
   (capture, digest and diff, intent rules, the queued executor, the hotkey and audio capture, the STT hand-off)
   and say what Python on Blender's UI thread can and cannot do inside 100 ms steps; name the components where a
   Rust helper pays (the diff at scale, the audio capture, the hotkey daemon, the scheduler) and where it does not.
   (b) If Rust: how it is built and how it talks to the system: a separate process over a socket (like the 9877
   lane), a Python extension loaded into Blender's bundled interpreter (name the ABI and version constraints), or
   a daemon; recommend one with its price. (c) Whether the shared state needs CRDT or operational transformation
   at all: with one truth (the live file), two writers and the turn-taking of 2.4, is there any concurrent
   replication to merge? If the agent backend keeps a replica or a second viewport ever joins, say what changes and
   which CRDT or OT approach fits a 3D scene graph (cite the 3D design OT paper). (d) A verdict in three lines:
   Rust yes or no for the prototype, Rust yes or no for the local-model version, CRDT yes or no. Whether the
   whole agent should be rewritten in Rust is a later question; do not answer it, only state what this system
   would need from the rest of the agent.

## 4. Constraints

1. Linux, Blender 5.3.1, Python 3.12 and 3.13. The final design must be able to run on local models.
2. His live file is sacred: copies only. An agent step must not freeze his viewport for more than 100 ms.
3. Edits are visible live and stoppable. Mistakes happen on copies.
4. Code lands in the blender agent's repo: `src/blagent/scene/` for pure tested code, `src/blagent/bridge/`
   for the lanes, `scripts/` for verbs, `docs/scene/` for the rules.

## 5. Deliverables expected

WRITE YOUR ANSWER INTO A FILE AS YOU GO, section by section (docs/research/LIVE_AUTHORING_CLAUDE_ANSWER.md),
not only into chat: the session may be cut off by a credit limit, and a partial file must still be usable.
Answer in THIS order, most needed first; each section self-contained:
1. The three-line verdicts (A9 d): Rust for the prototype yes or no, Rust for the local-model version yes or no,
   CRDT yes or no; and the second-system verdict (A4 and 2.7): the viewport, Godot, or other.
2. The critique (A7): where the decided model breaks, with the smallest fix for each.
3. The event and intent JSON schemas (A1, A2) and the executor protocol (A3).
4. The data model (A8) as a diagram plus its on-disk formats.
5. The swap mechanism (A4) and the hotkey and voice pipeline (A5), each with its price.
6. An architecture diagram (text or SVG) of the five parts: capture, intent, lane, swap, voice.
7. The minimal prototype plan in bite-sized tasks with exact file paths, each with a failing test first and
   the command that proves it (A6 is its last task).
8. The latency budget behind the Rust verdict, and honest limits. No marketing.
