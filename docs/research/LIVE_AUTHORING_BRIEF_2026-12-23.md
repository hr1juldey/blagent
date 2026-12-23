# Live authoring inside Blender: questions for an outside agent

Written 23 Dec 2026 for Claude (or any agent) by the blender agent's builder, on the owner's words.
Answer each question with a recommended design, its price (latency, complexity, what breaks), and a minimal
prototype plan. Facts in section 1 are measured; everything else is a question.

## 0. What the owner wants (his words, compressed)

1. Blender is open. The agent knows what he clicked, dragged, moved and selected, live, the way the open-source
   screen-streaming agents do.
2. Voice, no terminal: a system-wide hotkey starts the agent inside Blender from a backend. A popup for text only
   when needed. Otherwise he works in 3D and the agent gets the semantic sense of what he does. How to engineer
   that semantic sense is the core question.
3. Local models will do this later; the design must not depend on a frontier model, but need not run locally yet.
4. Three or four Blender files open is unacceptable. Content must swap inside ONE instance, with versions, without
   bothering him, and inputs and outputs still happen in the 3D viewport. Possible or not?
5. If Blender's viewport cannot be that surface, what is the second system that can?
6. Real time, without blocks: no long freezes while the agent works.

## 1. What exists today (facts)

1. Blender 5.3.1 on CachyOS Linux (KDE). The Blender Lab bridge on 127.0.0.1:9877: JSON plus one NUL byte each
   way, runs Python inside the UI process, returns stdout and stderr, operators work. A 50 ms pump on 7701 runs
   `bpy_exec` with no error text and dies when a file is reloaded inside it. Both are bwrap-sandboxed.
2. A script on the 9877 lane runs on the UI thread: a long script freezes the viewport. Nothing today queues work.
3. The scene is ONE .blend iterated in place by a merge placement: nothing moves unless named (REMOVE, MOVED,
   REIMPORT lists); his hand edits are read back from the scene and become parameters; the file he calls done is
   never touched again, copies only.
4. Geometry is procedural: a verb library (sand3d) builds meshes in plain Python processes, exports GLB, and the
   9877 lane imports it. Cloth is baked in a background Blender (NeDO, 9 to 50 s) and imported as a frozen mesh.
5. The agent shows its edits by switching `window.scene`, redrawing, and taking screenshots under `temp_override`.
   The owner watches the viewport and wants live visibility and stop-anytime control.
6. A local STT runs on this machine; the owner keeps two cores for it and for browsers. A wake word was tried and
   is broken; a push-to-talk hotkey is the preferred trigger.
7. The owner is dyslexic: visual first, prose last. Replies in his terminal must be plain short lines.

## 2. The questions

Q1 INTENT CAPTURE. What does Blender expose live, and which combination gives an ordered edit-event stream with
   pre and post state: `bpy.app.handlers` (depsgraph_update_post, undo_pre and undo_post, load_post),
   `bpy.msgbus` subscriptions (selection, active object, transforms, scene), the operator log
   (`window_manager.operators`, the Redo panel's properties), the undo stack as history, `context.mode`, the
   cursor, the viewport's `region_3d` (where he looks)? What cannot be captured (a drag's path inside a modal
   transform before it confirms)? How do the Blender MCP addons, the Redo system, and the screen-streaming agents
   (screenpipe, OpenAdapt and the like) do it, and what does each cost?

Q2 SEMANTIC SENSE. From the event stream, the viewport image and the speech, how is intent formed? Examples:
   he selects the drum and drags it 20 cm toward the wall = a placement parameter update plus a rule check; he
   keeps orbiting the landing = attention; he points at the saree and says "more pleats" = a parametric change.
   Propose the representation (scene-state diff, attention object, transcript, a structured intent schema the
   blender agent can act on), the model class that can do it locally later, and the minimal version to build now
   with rules plus attention plus selection. What must wait for local models?

Q3 VOICE AND HOTKEY. A system-wide hotkey on Linux (KDE, likely Wayland: xdg-desktop-portal GlobalShortcuts, a
   daemon on evdev or uinput, a KWin script), push-to-talk into a local STT (whisper.cpp, faster-whisper, Kyutai),
   the transcript to the agent backend, the agent acting through the 9877 lane; a popup for text only when needed
   (a small always-on-top window, or a Blender popup through the lane). Architecture, the latency budget (under
   300 ms from release to the first visible action), the pitfalls.

Q4 ONE INSTANCE, MANY FILES. How does content swap inside one Blender instance without him noticing and without
   three or four files: scenes as tabs in one file (`window.scene`), libraries linked or appended per asset
   version, the one-live-file plus N-library-files pattern where the live file holds instances and a merge tool
   updates them without a reload, object replacement in place (what survives: modifiers, materials, parenting,
   animation, names; `bpy.data.libraries.load` then remap, or `outliner.id_operation`)? Name the user-visible
   seams: what flickers, what cannot swap without a reload.

Q5 THE SECOND SYSTEM. If Blender's viewport cannot be a real-time shared surface (the Python GIL, modal
   operators, redraw costs), which system can: Godot 4 (editor plus remote scene tree, live reload), Three.js or
   WebGPU in a browser (scriptable scene graph, WebSocket state sync, no native modelling tools), or a custom
   engine? Criteria: live co-editing, an agent API with sub-100 ms actions, scriptable in Python, imports Blender
   assets, friendly to local models. Rank them with the cost of switching.

Q6 BLOCKS. Catalogue what blocks Blender's UI during agent work (long operators, mesh rebuilds, imports, bakes,
   heavy geometry nodes on depsgraph updates) and the architecture that avoids it: builds in plain processes,
   bakes in background Blender, imports as frozen meshes, and a non-blocking lane (a timer-queued executor in
   `bpy.app.timers`, chunked work, redraw between steps). How is the viewport kept responsive while the agent
   edits, and how is an edit stopped mid-way?

Q7 PROOF. A scripted session of twenty edits (clicks, drags, voice commands) producing the intent stream and the
   agent's actions; measure intent accuracy, time to first action, the worst frame time, and the owner's rating.

## 3. Constraints

1. Linux, Blender 5.3.1, Python 3.12 and 3.13. The final design must be able to run on local models; it need not
   today.
2. His live file is sacred: copies only. An agent step must not freeze his viewport for more than about 100 ms.
3. Edits are visible live and stoppable. Mistakes happen on copies.
4. Code lands in the blender agent's repo: `src/blagent/scene/` for pure tested code, `src/blagent/bridge/` for
   the lanes, `scripts/` for verbs.

## 4. Deliverables expected

A design document: an architecture diagram, the event and intent schemas, the hotkey and voice pipeline, the
one-instance swap design with its seams, the ranked second system, the non-blocking lane, the proof session, and
a minimal prototype plan with file paths. Honest limits stated, no marketing.
