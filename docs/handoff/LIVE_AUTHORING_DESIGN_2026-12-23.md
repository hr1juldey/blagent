# Live authoring in Blender: build design

Dec 23, 2026 · @Hrijul Dey

## Answers first

Build it in Python inside Blender. No Rust, no CRDT. Four parts of the decided model need a small change.

| Question | Answer |
| --- | --- |
| One Blender instance, many versions? | Yes. Swap mesh data in place. |
| Is Blender’s viewport enough? | Yes so far. The GUI probe (task 0) must confirm it. |
| Rust for the prototype? | No |
| Rust for the local-model version? | No, unless a measurement demands it |
| CRDT? | No. Use one ordered log plus a stale check. |

| Decided model says | What Blender does | Smallest change |
| --- | --- | --- |
| `undo_post` marks a committed gesture | It fires only when an undo step is **loaded** (Ctrl+Z, redo) | Commit = no modal operator, then 100 ms quiet |
| Agent never touches the selection | “More pleats” targets the selection | A spoken command permits its named target once |
| Ctrl+Z is the stop button | It undoes only the newest step and leaves the queue running | Add a stop hotkey. Any undo also cancels the queue. |
| Import in timer-chunked pieces | One GLB import call blocked 1.9 s (501k vertices) | Convert to `.blend` in the background. Append took 8 ms. |

**How far to trust this.** “Measured” means run on `bpy` 5.3.1, headless, on a 2-core cloud Linux box. Nothing was run in a GUI Blender or on your machine. Items marked GUI are unproven.

## Architecture

*Diagram: Only the queued lane writes to the live file (five parts and who writes)*

+ Inside Blender (UI thread)
+ Outside Blender (own processes)
+ Your mouse and keys
+ Live .blend: the one truth
+ 1 Capture · reads only
+ 3 Lane + 4 Swap · one write slice
+ 5 Voice · hotkey, mic, local STT
+ 2 Intent + agent backend · rules, then local or cloud model
+ Builders and background Blender · sand3d, NeDO, GLB to .blend
+ Event log on disk · events.jsonl, append only
+ Your mouse and keys → Live .blend: the one truth
+ Live .blend: the one truth → 1 Capture
+ 3 Lane + 4 Swap → Live .blend: the one truth
+ 1 Capture → Event log on disk
+ 5 Voice → 2 Intent + agent backend: transcript
+ Event log on disk → 2 Intent + agent backend: tail
+ 2 Intent + agent backend → 3 Lane + 4 Swap: jobs (9877)
+ 2 Intent + agent backend → Builders and background Blender: long work

| File | Does | In the kit |
| --- | --- | --- |
| `src/blagent/scene/events.py` | diff, lock rule, gesture commit | yes, tested |
| `src/blagent/scene/intent.py` | rules for words and commits | yes, tested |
| `src/blagent/bridge/executor.py` | job queue, stale check, cancel | yes, tested |
| `src/blagent/bridge/swap.py` | in-place mesh swap | yes, tested on `bpy` |
| `src/blagent/bridge/capture.py` | scene digest | digest only |
| `scripts/gui_probe.py` | records real GUI behaviour | yes, not yet run in a GUI |
| `scripts/ptt_daemon.py`, `scripts/glb_to_blend.py` | hotkey and mic; background converter | to build |

The kit is `live_authoring_kit.zip`, sent in the chat. It is a starting point, not a finished add-on.

## A1 Event capture

Poll modal operators from a timer, and let the depsgraph handler only set a dirty flag.

| Source | Register | Gives | Proof |
| --- | --- | --- | --- |
| `depsgraph_update_post` | `@persistent` | changed IDs, transform and geometry flags | measured: move sets transform; select, cursor, active report only `Scene` |
| `bpy.app.timers`, 20–50 ms | `persistent=True` | `window.modal_operators`, `wm.operators[-1]` | GUI; timers never fired headless |
| `undo_post` | `@persistent` | an undo or redo happened: full re-read, cancel queue | [docs](https://docs.blender.org/api/current/bpy.app.handlers.html) + measured |
| `load_post` | `@persistent` | rebuild digest, re-register | handler list confirmed |
| `msgbus` | do not use | viewport moves do not notify it | [docs](https://docs.blender.org/api/current/bpy.msgbus.html) |

**Digest.** Key by `session_uid`, never by name. It survived undo in the test, and Blender describes it as stable across renames. Python object references die on undo, so never store them.

```
{uid: {name, sel, data, m: 12 numbers (translation 1 mm, rotation/scale 4 decimals)}}
plus: active, mode, cursor, view_matrix
```

| Objects | Full digest | Diff | JSON size |
| --- | --- | --- | --- |
| 100 | 1 ms | under 0.1 ms | 10 KB |
| 1,000 | 6 ms | under 0.1 ms | 99 KB |
| 5,000 | 32 ms | 0.3 ms | 499 KB |

Log only diffs, never full digests. Above about 1,000 objects, re-read just the IDs the depsgraph names, and do a full read only after undo or load.

**Commit rule** (`Gesture.tick` in the kit):

1. The digest differs from the last committed one.
2. No modal operator except view navigation and the agent’s own.
3. 100 ms with no further change.
4. `by` = `agent` if the lane just applied, `undo` after `undo_post`, else `hand`.
5. `op` = `wm.operators[-1]` only if its pointer changed. Otherwise null.

**Lock** = mode is not `OBJECT`, or any other modal operator runs (transform, sculpt, paint, knife, loop cut).

**Attention**, every 500 ms: view matrix, selection, cursor, and a ray from the view centre (`scene.ray_cast`). The same object for 2 s or more = attention. It is never an edit by itself.

**Pointing.** A timer cannot read the mouse position. While push-to-talk is held, run a pass-through modal operator that records `MOUSEMOVE` and ray-casts it (GUI). Name it `BLAGENT_OT_point` so it does not lock the agent.

**Screenshots.** Take one only when a model needs pixels. Capture cost on screen is unmeasured.

**Cannot be captured:** the path of a drag before it confirms; a cancelled drag (no net change); edit-mode vertex changes until mode exit or a BMesh read; Python writes by other add-ons as distinct from your hand.

## A2 Intent

Code decides whether a model is needed at all. Objective edits never reach one.

| What happened | Who handles it |
| --- | --- |
| Hand move or rotate, no words | code: record placement |
| New object, no words | code: asset gate, asks once |
| Selection, orbit, cursor | code: attention only |
| Words match the lexicon, one target | code: `set_param` |
| Words match, zero or many targets | popup asks which |
| Words not in the lexicon (subjective) | local model; cloud model only if you turned it on |
| Model unsure or output invalid | popup asks; never guess |

Event, one line in `events.jsonl`:

```json
{"v":1,"seq":42,"t":1234.567,"type":"commit","by":"hand","op":"TRANSFORM_OT_translate",
 "changes":[{"k":"moved","uid":17,"name":"ITEM_drum","from":["12 numbers"],"to":["12 numbers"]}]}
```

Other types: `speech` {text, t\_down, t\_up, pointed}, `attention` {uid, dwell\_s}, `agent` {intent\_id, status}.

Intent, what the agent acts on:

```json
{"v":1,"id":"i-0007","from_seq":[42,43],"action":"set_param",
 "target":"ITEM_saree","param":"fullness","dir":1,"value":null,
 "expect":{"ITEM_saree":"rev-hash"},"permit":["ITEM_saree"],
 "decided_by":"rules","confidence":1.0}
```

`action` is one of `record_placement`, `set_param`, `asset_gate`, `ask`, `escalate`, `stop`.

```
on commit by hand:   moved -> record_placement; added -> asset_gate
on speech:
  if first word is stop/ruko: stop
  target = attention if words contain this/that/it/ye/isko else selection, else attention
  phrase = longest lexicon phrase found
  no phrase            -> escalate
  targets != 1         -> ask which
  param not on kind    -> ask
  else set_param; a spoken number becomes value
```

**Vocabulary** is data, not code: `assets/<kind>/lexicon.json`.

```json
{"more pleats": {"param":"fullness","dir":1,"kinds":["saree"]},
 "aur plates":  {"param":"fullness","dir":1,"kinds":["saree"]},
 "unchi":       {"param":"height",  "dir":1,"kinds":["bucket"]}}
```

Add the misspellings your STT really produces. After you answer a popup, offer to save the phrase.

**Model hand-off.** Replace only the `escalate` branch.

|  |  |
| --- | --- |
| Input | transcript, target candidates, their parameters with ranges, last 10 events |
| Output | one intent, forced by a JSON schema or grammar |
| Size class | 3–8B instruct text model (a starting guess, not benchmarked) |
| Needs a vision model | "point at this part" inside one mesh; taste judgements from the image |
| Gate to switch it on | beats the popup on your recorded sessions |

The kit does not yet fill `expect`, `seq` or `value` units, and "here" (a location) needs the pointed position. Both are task 5.

## A3 Queued lane

Prepare in as many slices as you like, but change the visible scene in exactly one slice. If an agent change spanned slices, your gesture in between would capture half of it in your undo step.

```
submit -> prepare() slices (load data, unlinked, invisible)
       -> wait: not locked, target not selected (unless permitted)
       -> stale check: rev(target) == expect
       -> apply() in one slice -> ed.undo_push("agent:<id>") -> done
```

**Protocol.** No new socket. The 9877 lane only calls these and returns at once:

| Call | Returns |
| --- | --- |
| `blagent.submit(intent)` | job id |
| `blagent.cancel(id or None)` | cancelled ids |
| `blagent.state()` | queue, lock, current revs |

Progress and results go into `events.jsonl` as `agent` events, which the backend tails. Status: `applied`, `stale`, `cancelled`, `error`.

**Rules.**

- One timer drives the queue. It needs `bpy.context.temp_override(window=...)` for operators (GUI).
- Never call `ed.undo_push` when nothing changed.
- Every write to the scene, old 9877 scripts included, must end in `undo_push`. Measured: an unpushed write followed by Ctrl+Z also reverted the user’s previous move.
- Jobs must not keep object references across slices. Look up by name or `session_uid` inside `apply()`.
- `apply()` should only swap data or set values. Python cannot pre-empt it, so 100 ms is a design rule, not a guarantee. Log every slice over 100 ms.

**Stop.** A second global hotkey calls `cancel(None)`. Any `undo_post` does the same. Work before `apply` leaves nothing visible; after `apply`, Ctrl+Z removes it.

**What blocks the UI.**

| Work | Where it goes |
| --- | --- |
| Mesh build (sand3d) | plain process |
| Cloth bake | background Blender (your notes say 9–50 s in one file, 2–4 min in the other) |
| GLB import | background converter, then append |
| Heavy geometry nodes on a changed input | bake in background, bring back frozen |
| Screenshot, viewport redraw, first GPU upload | stays in Blender; measure (GUI) |

The kit’s `Executor` covers queue, lock, permit, stale check and cancel. Wiring `rev()`, the timer and the three calls is task 3.

## A4 Swap and versions

Keep the object and replace only its mesh. This changes the decided “delete, import, keep transform”, which drops your modifiers and constraints.

| After `obj.data = new_mesh` (measured) | Result |
| --- | --- |
| Transform, parent, name, `session_uid` | kept |
| Modifiers, constraints | kept |
| Materials linked to the object | expected kept (not tested) |
| Materials linked to the mesh data | lost; kit re-assigns them |
| Vertex groups, shape keys | lost unless the new build creates them |
| One Ctrl+Z after the swap | old mesh and groups return |

Run `swap.check()` first. If it reports a loss, ask before swapping. A modifier that uses a missing group silently changes behaviour.

**Steps.**

1. The builder writes `model.glb`.
2. `scripts/glb_to_blend.py` (background) imports it and writes `model.blend`.
3. `prepare()` appends the mesh, unlinked.
4. `apply()` swaps it and pushes one undo step.

| Vertices | GLB import in session | Append from `.blend` | `undo_push` |
| --- | --- | --- | --- |
| 50k | 204 ms | 5 ms | 1 ms |
| 501k | 1,878 ms | 8 ms | 1 ms |

These exclude drawing the new mesh on screen. Scenes heavier than these test grids may give slower undo.

**Several parts.** An asset is one root (an empty) with children. Tag each child `blagent_part`. Swap matching parts, add new ones, hide removed ones. Your root transform and child tweaks stay.

**Layout.**

```
assets/<name>/v003/{model.glb, model.blend, params.json, report.json}
assets/<name>/current        -> text file: "v003"
scenes/live.blend            the only file you open
scenes/done/<date>.blend     read-only copies
```

The live object stores `blagent_asset` and `blagent_version`. Append, do not link, so you can still edit the mesh by hand. If you did edit it, the swap must ask first: compare a mesh hash stored at swap time.

**Seams.** The mesh changes in one redraw. An object in edit mode cannot swap. A new material may compile shaders on first draw (GUI). Opening another `.blend` clears subscriptions and unmarked handlers, so never open one in the live session. Alternatives are scene tabs.

## A5 Hotkey, voice, popup

Use the desktop portal for the key, and keep microphone and STT outside Blender.

| Choice | For | Against |
| --- | --- | --- |
| **Portal `GlobalShortcuts`** (pick) | has `Activated` and `Deactivated`, so hold-to-talk works ([spec](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html)) | user dialog on first bind; app identity quirks on KDE to test |
| evdev daemon (fallback) | works anywhere | needs access to every keystroke |
| KDE custom shortcut | trivial | press only, so toggle-to-talk |

`scripts/ptt_daemon.py`, outside the sandbox: two shortcuts (talk, stop) → record → STT kept loaded → send `speech` to the backend over a Unix socket.

**STT.** You already have one; keep it and measure it first. For Hindi-English, test [Whisper-Hindi2Hinglish-Swift](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Swift): Whisper-base size (72.6M), Apache-2.0, Roman-script output. Its own card reports 35–65% word error on three public sets, so expect mistakes. It does not document faster-whisper support; converting it is an extra step.

**Latency budget** (targets, none measured):

| Step, from key release | Target |
| --- | --- |
| Daemon notices release, closes audio | 30 ms |
| Screen shows “heard, target = saree” outline | 150 ms |
| Transcript ready | measure; on 2 CPU cores it may miss 300 ms |
| Rules | under 5 ms |
| Edit applied (ready asset) | 100 ms after transcript |

So “first action” must mean the acknowledgement, not the finished edit. The 300 ms quiet window applies to edits the agent starts itself, not to your spoken commands.

**Acknowledgement.** A viewport text overlay (`draw_handler_add` + `blf`): listening, heard text, target name. It changes no data (GUI).

**Popup.** Use a small window outside Blender (`kdialog` is enough for the prototype). A Blender dialog runs as a modal, takes focus and interrupts your hand.

## A8 Data model

Blender holds the scene; disk holds history; everything in memory can be thrown away and rebuilt.

| Data | Source of truth | Format and place | Read back by |
| --- | --- | --- | --- |
| Scene | live `.blend` | Blender data | digest (disposable cache) |
| Events | log | `sessions/<id>/events.jsonl`, append only | replay, audit |
| Attention | log | `attention.jsonl`, changes only | replay |
| Transcripts | log | `speech` events; audio optional | tuning the lexicon |
| Intents | log | `intents.jsonl` | audit |
| Agent actions | log + undo stack | `agent` events with intent id | audit |
| Parameters | file | `params.json` per asset version | builder |
| Asset versions | folder | `assets/<name>/vNNN/`, never rewritten | swap |
| Scene versions | copies + git | `scenes/done/`; git for text, copies or LFS for `.blend` | restore |

```
hand ──> live .blend <── executor <── intent <── events + speech
              │                                      ▲
              └────────> capture ──> events.jsonl ───┘
```

**Parameter with provenance:**

```json
{"fullness": {"value":1.8,"source":"voice","intent":"i-0007",
              "confidence":1.0,"range":[1.0,3.0],"pinned":false}}
```

**Keeping both sides consistent.**

- The agent never writes from memory. It reads at `apply` time.
- `rev(target)` = hash of its digest entry plus mesh hash. A mismatch means `stale`: re-read and decide again.
- After undo, the scene may be older than `params.json`. Store `blagent_version` and parameter values on the object as custom properties. Undo then restores them with the object, and the file is rewritten from the object. This needs a test.
- A placement you move is written to the parameter file only after the commit, never during the drag.
- `pinned: true` values are never changed by the agent.

**Size.** A commit line for one object is under 1 KB by field count, so a long session stays in megabytes (estimate). Replay means re-running intents on a copy of the scene saved at session start, not re-playing mouse input.

## A9 Rust and CRDT

The data moving here is small. The slow parts are inside Blender’s own calls, which Rust cannot speed up.

| Component | Budget | Now | Would Rust pay? |
| --- | --- | --- | --- |
| Capture (reading Blender data) | 10 ms | 6 ms at 1,000 objects (measured) | No: still goes through Blender’s Python API |
| Diff | 5 ms | 0.3 ms at 5,000 (measured) | No |
| Intent rules | 5 ms | not timed; string lookups | No |
| Executor scheduling | 2 ms | not timed; a queue | No |
| Scene write | 100 ms | append 8 ms, GLB 1,878 ms (measured) | No: change the file format |
| Hotkey and audio | 30 ms | unmeasured | Only if Python drops audio |
| STT | 300 ms wish | unmeasured | No: the model does the work, already native code |

**Inside a 100 ms step Python can** append or swap a prepared mesh, move objects, set parameters, read a few thousand objects. **It cannot** import a large GLB, bake, or interrupt a running operator. Threads do not help: `bpy` should be touched from the main thread only.

**If Rust is ever needed:** a separate daemon over a Unix socket (hotkey, audio). A crash then cannot take Blender down, and nothing is tied to Blender’s Python. An in-process extension would tie the build to Python 3.13 and the platform (or a stable-ABI `abi3` wheel) and can crash Blender.

**CRDT and OT.** Not needed. There is one copy of the scene, and Blender’s main thread already orders every write. What feels like CRDT is three smaller things:

1. An ordered event log with sequence numbers.
2. A stale check (`expect`) before each agent write.
3. A lock while you are mid-gesture.

**What would change this:**

| Later addition | Then use |
| --- | --- |
| Backend keeps a read-only replica | replay the log in order; still no CRDT |
| Read-only second viewport | stream the log |
| Second writer, always online | one server orders all writes |
| Writers that edit offline | per-property last-writer-wins, plus a tree-move CRDT for parenting ([Kleppmann](https://martin.kleppmann.com/2021/10/07/crdt-tree-move-operation.html), found by search, not read) |
| Edits that depend on each other (constraints, attachments) | dependency-aware OT: [Agustina, Sun, Xu, CSCW 2012](https://api.openalex.org/works/doi:10.1145%2F2145204.2145412) (abstract read) |

**Verdict.**

1. Rust for the prototype: no.
2. Rust for the local-model version: no, until a profile names a Python hot spot.
3. CRDT: no.

**What this needs from the rest of the agent:** send intents, not scripts; build outside Blender; put `session_uid`-safe lookups in verbs; tag every asset object.

## A7 Where the model breaks

The first four are in Answers first. These are the rest.

| Break | Smallest fix |
| --- | --- |
| GIL: any long Python call freezes the view | one write slice; heavy work in other processes |
| Python cannot stop a running operator | no long operators in the lane |
| Your edit mode has its own undo; object writes there are unsafe | agent waits until object mode |
| Undo kills Python object references (measured) | look up by name or `session_uid` |
| Unpushed agent writes ride on your undo step (measured) | every write ends with one `undo_push` |
| Handlers can recurse or crash if they write | handlers only set flags |
| File load drops handlers and msgbus | `@persistent`, re-register in `load_post`; never load in the live session |
| Add-ons with a permanent modal would lock the agent forever | allow-list them; show “locked by X” on screen |
| Target stays selected after your command | the one-time permit |
| Sandbox cannot reach mic or portal | voice daemon outside; only a shared log folder and 9877 cross the wall |
| 9877 runs any code sent to it | listen on localhost only; lexicon and model output are data, never executed |
| Hinglish errors | closed phrase list, show heard text, confirm on weak match |
| Two verbs write the scene around the queue | all writers go through the executor |
| Digest is a cache, though the model says nothing caches | rebuild it on undo and load; never write from it |

## Build tasks

Do them in order. Tasks 1, 2 and part of 3–4 already exist in the kit.

**Rules for the coding model.**

1. Write the failing test, run it, see it fail, then code.
2. One task per commit. Do not edit earlier tests to make them pass.
3. `scene/` never imports `bpy`.
4. No scene write outside `Executor.apply`.
5. Never store a `bpy` object across a timer tick.
6. A GUI fact is true only after the probe log shows it.

`T` below means `PYTHONPATH=src pytest -q`.

| # | File | Failing test first | Proof command |
| --- | --- | --- | --- |
| 0 | `scripts/gui_probe.py` | none; you drag, rotate, edit mode, undo for 2 min | log shows modal names, operator pointer changes, no `undo_post` on a drag |
| 1 | `scene/events.py` (done) | `test_drag_is_one_commit_after_release` | `T tests/test_events.py` |
| 2 | `scene/intent.py` (done) | `test_never_guesses` | `T tests/test_intent.py` |
| 3 | `bridge/executor.py` (core done) + `bridge/lane.py` | `test_undo_post_cancels_queue`; `test_rev_changes_when_object_moves` | `T tests/test_executor.py tests/test_lane.py` |
| 4 | `bridge/swap.py` (done) + `scripts/glb_to_blend.py` | `test_glb_becomes_appendable_mesh` | `T tests/test_blender.py` |
| 5 | `bridge/capture.py`: timer, handlers, log | `test_commit_line_written_with_seq`; `test_selection_and_cursor_in_digest` | `T tests/test_capture.py`, then GUI |
| 6 | `scene/lexicon.py` + `docs/scene/vocabulary.md` | `test_longest_phrase_wins` loading from JSON | `T tests/test_lexicon.py` |
| 7 | `scripts/ptt_daemon.py` | `test_press_release_gives_one_speech_event` with a fake portal and STT | `T tests/test_ptt.py`, then real key |
| 8 | `bridge/hud.py`, popup | `test_ask_intent_builds_dialog_args` | `T tests/test_popup.py`, then GUI |
| 9 | `scene/params.py` | `test_undo_restores_param_from_object` | `T tests/test_params.py` |
| 10 | `scripts/proof_session.py` | `test_scoring_counts_18_of_20` | run the proof session |

Done means: tests pass, and for GUI tasks a probe or screen recording shows it. Use a stronger model to audit tasks 3, 5 and 9; they can lose your work.

## A6 Proof session

Run on a copy of the live file, in the GUI, on your machine.

| # | You do | Expect |
| --- | --- | --- |
| 1 | click drum | selection event, no edit |
| 2 | drag drum 20 cm | `record_placement` |
| 3 | rotate drum | `record_placement` |
| 4 | drag, then right-click cancel | no commit |
| 5 | orbit landing 3 s | attention only |
| 6 | move 3D cursor | cursor change, no edit |
| 7 | box-select two objects | selection event |
| 8 | move both | two placements, one commit |
| 9 | enter edit mode on wall | agent locked |
| 10 | leave edit mode | unlocked |
| 11 | point at saree, say “more pleats” | `set_param` on saree |
| 12 | select bucket, say “unchi” | `set_param` height |
| 13 | say “make it feel older” | escalate or ask |
| 14 | say “ruko” during a job | cancelled |
| 15 | add a cube | asset gate, once |
| 16 | agent job fires mid-drag | waits |
| 17 | Ctrl+Z after an agent step | only agent step reverts |
| 18 | move drum while a job prepares for it | `stale` |
| 19 | rename an object | rename, same `session_uid` |
| 20 | agent swaps drum to v2 | transform and material kept |

| Gate | Pass |
| --- | --- |
| Events captured | 18 of 20 |
| Intents right | 90% |
| Acknowledgement on screen | 150 ms or less |
| Worst frame | under 120 ms |
| Your rating | your call |
| Lost or overwritten hand work | zero (added gate) |

**Measuring.** Log a 10 ms timer’s gaps as the frame-stall proxy, then check against a screen recording.

## Second system, limits, sources

Stay in Blender. Consider another system only if the proof session misses the frame gate after the lane and `.blend` changes.

| Rank | System | Cost of switching |
| --- | --- | --- |
| 1 | Blender + queued lane | what this document describes |
| 2 | Godot 4 as a shared live view ([bridge](https://forum.godotengine.org/t/godot-bridge-mcp-control-the-godot-editor-via-websocket-json-rpc-godot-4-x-mit-template-repo/131992), from your findings) | two scene graphs to sync; no modelling tools |
| 3 | Three.js viewer | export and sync; view only |
| 4 | Custom engine | rebuild of editing tools |

**Screen agents versus this.** A screen recorder or clicker (your findings list OpenAdapt and others) infers edits from pixels and input. Reading Blender’s data gives the edit itself. Use pixels only for judging looks.

**Not verified.**

- Everything marked GUI: modal detection, operator log after mouse edits, undo from a timer, overlay, pointing.
- KDE portal behaviour, STT speed and accuracy on your voice.
- `bpy` findings on your CachyOS build.
- Whether autosave or other add-ons are affected by the pointing modal.
- Web research stopped early at a usage limit: the Kleppmann page, the Blender wheels page and KDE bug reports were found but not read.

**Sources read** (23 Dec 2026):

- [Blender handlers](https://docs.blender.org/api/current/bpy.app.handlers.html)
- [Blender msgbus](https://docs.blender.org/api/current/bpy.msgbus.html)
- [Blender Lab MCP readme](https://projects.blender.org/lab/blender_mcp/raw/branch/main/readme.md): add-on polls at set intervals, supports deferred replies
- [GlobalShortcuts portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.GlobalShortcuts.html)
- [Hinglish Whisper card](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Swift)
- [3D design OT paper record](https://api.openalex.org/works/doi:10.1145%2F2145204.2145412)
- Experiments: `bpy` 5.3.1, headless
