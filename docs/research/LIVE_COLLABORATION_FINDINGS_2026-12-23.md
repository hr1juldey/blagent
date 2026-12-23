# Live collaboration between the owner and the blender agent: first findings and a model

23 Dec 2026. Seven counted searches (Z.ai lane) and two page reads. Sources at the end. The deep design goes to
an outside agent through LIVE_AUTHORING_BRIEF_2026-12-23.md; this is what we know now and what to build first.

## 1. What "Skydive" is, and what it means for us

1. OpenAI Skydive (23 Dec 2026) is a voice plus screen desktop agent: it watches the screen live, listens, and
   clicks and types. GitHub already lists a dozen open-source alternatives under the topic screen-agent, several
   for Linux with local Whisper (STT) and any model, including local ones: the Rust ones, the Electron one with
   Gemini Live, OpenAI Realtime, OpenRouter or local Whisper, and "formerly OpenSkydive".
2. The pattern the owner described exists, for the desktop. For 3D authoring it is not enough: a screen stream
   tells the agent what he LOOKS at; the scene tells it what he CHANGED. Blender exposes the second natively.

## 2. Findings (claim, source, confidence)

| # | Claim | Source | Conf |
|---|-------|--------|------|
| 1 | `depsgraph_update_post` fires on every data change and mode switch; it is the standard hook for "he edited something" | Blender docs, handlers page; Blender StackExchange | high |
| 2 | `undo_pre` / `undo_post` bracket a committed gesture; the operator log (`window_manager.operators`) names the last operator (Move, Rotate, Grab, Add) | Blender API | high |
| 3 | A handler that changes data the viewport reads can crash Blender; frame_change handlers run off the viewport thread | Blender docs, handlers page | high |
| 4 | `bpy.app.timers` is the non-blocking lane: poll a background process, return the interval, the UI stays live; timers have no `context.object`; timers never fire in headless `-b` | harlepengren.com; Blender API; ahujasid/mcp-for-blender issue 251 | high |
| 5 | The blender-mcp family: a socket server inside Blender (addon) plus an MCP server outside; tools read the scene, run code, generate textures; a read-only variant lets an agent inspect the live project | claudemarketplace.net, lobehub.com, verified-skill.com | high |
| 6 | OpenAdapt records desktop workflows (screen plus input events) and compiles them into deterministic programs; MIT; its flow package records and replays | openadapt-ops, openadapt-flow on PyPI, the OpenAdapt paper | medium |
| 7 | Godot 4: `EditorDebuggerPlugin` lets the editor talk to a running scene; the Remote tab shows the live tree with transforms and properties; a WebSocket JSON-RPC bridge to the editor exists (MIT, template repo); live reload applies to tool scripts only | r/godot, Godot forums, GodotAgentTools | medium |
| 8 | Conflict handling for concurrent 3D design has prior art: operational transformation for dependency conflicts in collaborative 3D design (ACM 2145204.2145412); CRDTs are the newer default for text and graphs | ACM DL; OT-vs-CRDT overviews | medium |
| 9 | Our 9877 lane runs on the UI thread under the GIL: a long script freezes the viewport; nothing queues work today | measured 23 Dec (the pump trap, the lane's behaviour) | high |

## 3. The collaboration model (what to build, in order)

The truth is the live file. He edits it with the mouse; the agent edits it through the 9877 lane. Both leave
undo steps. Everything below reads that one truth; nothing caches it.

3.1 THE AGENT'S EYES (an edit-event stream, built from handlers and timers)
1. A compact scene digest: per object name, its world matrix rounded to 1 mm, plus selection, mode, cursor.
   Recompute on `depsgraph_update_post`, debounced 100 ms, diffed against the last digest: the diff is the event.
2. On `undo_post`: the gesture is committed; read `window_manager.operators[-1]` for its name and properties.
   That is the record: "he moved ITEM_drum by (0.12, -0.03, 0)", "he rotated the view", "he entered edit mode on the wall".
3. Attention, every 500 ms from a timer: where the view looks (`region_3d.view_matrix`), what is selected, the
   cursor. Orbiting one object for seconds without editing is attention, not intent.
4. One low-resolution screenshot per committed event (not per frame).
5. Speech: a push-to-talk hotkey, local STT, the transcript stamped onto the event timeline.

3.2 INTENT FROM EVENTS (rules first, a local model later)
1. A move or rotate of an ITEM object with no speech: a placement parameter update; read the live transform
   back and write it into the parameter file (the pier rule, automatic).
2. Speech with a selection or an attention object: a parametric change of that object; the words map to the
   object's parameter names (the hang job's fullness, the bucket's height); unknown words become a question in
   the popup, never a guess.
3. "This one", "here", "more" resolve to the attention object, then the selection, in that order.
4. A new object he adds: the asset gate asks once, in the popup, whether it is a reference for an asset to model.
5. Nothing is placed while he is mid-gesture: a modal operator in progress (mode or operator state) is a lock.

3.3 TURN-TAKING (the agent edits in his gaps)
1. The agent never touches what he has selected or is transforming.
2. A quiet window of 300 ms after an undo_post is a slot; one agent step per slot.
3. One agent step is at most 100 ms on the UI thread and exactly one undo step (so his Ctrl+Z undoes the agent:
   stop-anytime for free). Longer work goes to a plain process or a background Blender and returns as a frozen
   mesh imported in timer-chunked pieces.
4. Before each step the agent re-reads the live state; last-writer-wins is forbidden, the live read wins.

3.4 VERSIONS IN ONE INSTANCE (no three or four files)
1. The live file holds instances and his placements; libraries hold versions: assets/<name>/model.glb plus its
   params.json and report.json. A swap is delete, import, keep his transform: the merge placement already does
   this (REMOVE, MOVED, REIMPORT lists).
2. Iteration versions are copies (v1 done, v2 a copy), never in-place over a file he called done.
3. Alternatives live as scenes in the same file (scene tabs), not as more windows.

3.5 VOICE AND THE POPUP
1. Push-to-talk hotkey (KDE: the portal's GlobalShortcuts, or a small evdev daemon) starts the local STT; the
   transcript goes to the agent backend; the agent acts through the lane.
2. The popup is for numbers and unknown words only; everything else is visible in the viewport as an undo step.

3.6 THE SECOND SYSTEM (if the viewport cannot be the surface)
1. Godot 4: the editor exposes a Remote scene tree and accepts WebSocket JSON-RPC today; a game engine, not a
   modeller; assets come from Blender as GLB. Candidate for a real-time shared graph, not for authoring.
2. Three.js or WebGPU in a browser: scriptable, trivially synced, no modelling tools. A viewer, not an author.
3. Verdict so far: Blender's viewport can be the surface for everything except the ~100 ms budget; the gap is
   the lane (make it timer-queued), not the viewport.

## 4. Proof session (to build)

Twenty scripted edits: clicks, drags, a rotation, an edit-mode enter, four spoken commands, one new object,
one mid-gesture agent attempt. Measure: events captured (of 20), intents right, time to first action, worst
frame time, and the owner's rating. Gate: 18 of 20 events, 90 percent intents, 150 ms, 120 ms.

## 5. Known limits

1. The drag's path inside a modal transform is invisible until he confirms; only the result is captured.
2. Handlers must defer any data change to a timer, or Blender can crash.
3. The lane is one thread: until it is timer-queued, every long script is a freeze.
4. Speech in Hindi-English mix: the local STT must handle code-switching (unmeasured).

## Sources

1. https://docs.blender.org/api/current/bpy.app.handlers.html
2. https://docs.blender.org/api/current/bpy.app.timers.html
3. https://harlepengren.com/blender-python-addon-modal-operators
4. https://github.com/ahujasid/mcp-for-blender/issues/251
5. https://www.claudemarketplace.net/mcp/mcp-for-blender and https://lobehub.com/de/mcp/makersully-blender-mcp
6. https://github.com/OpenAdaptAI/openadapt-ops and https://pypi.org/project/openadapt-flow/
7. https://github.com/topics/screen-agent
8. https://forum.godotengine.org/t/godot-bridge-mcp-control-the-godot-editor-via-websocket-json-rpc-godot-4-x-mit-template-repo/131992
9. https://www.reddit.com/r/godot/comments/17vbhxo/get_editor_selection_from_running_remote_scene
10. https://dl.acm.org/doi/10.1145/2145204.2145412
