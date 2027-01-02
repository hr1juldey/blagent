# Hitch Hermes: engineering specification, from here to independent use

Owner's words (2 Jan 2027): the model switching has to be handled without intelligence, inside our systems; models
evict, switch, call others (ComfyUI, SAM 3, Blender) by rule, fall back by rule, and after a failure return to a
safe stance by rule. Hitch is three things: an MCP server for other harnesses, an independent Hermes for humans,
and a small bubble on the screen that takes commands (typed, or dictated by any speech-to-text app the human
already uses; no ASR inside Hitch) from a human who may be sitting in front of Blender or not. Humans collaborate
with the model; they never wait for it or fight it. The only intelligence provider is zai GLM 5.4 (Hermes); the
worker model inside runs is Qwen4 on Magnitude; every point below is specified so an implementer cannot guess.

Repository: /home/riju279/Documents/code/blagent (main). Tests: `env -u PYTHONPATH uv run python -m pytest -q`.
Everything below lives under src/hitch/ unless named. Sizes: S under an hour, M two to four hours, L a day.

## 0. What "independent use" means (the exit criteria, all six, verified by command)
E1 `uv run hitch run ~/Downloads/Room.mp4` completes a run folder without a Hermes session: steps, ledger, results
   row, scene.blend or a needs-decision row; no manual step by an agent.
E2 From another harness (Claude Code, Codex, a second Hermes profile) the MCP tools list Hitch; a reconstruction
   is started, polled and stopped from there; two harnesses never run two GPU jobs at once (the keeper refuses).
E3 A human in the Hermes TUI, profile `hitch`, says "rebuild my room from this video and show me" and gets the
   scene in his Blender through the bridge; "weather it more", "stop", "what is running" all work as commands.
E4 The bubble (a small always-on-top bar) takes a command typed or dictated by any STT app, shows the state light
   and the last line, and its Stop button stops the active run within 3 seconds.
E5 `kill -9` of the Magnitude process during a run: the keeper brings the system to the safe stance and the
   runner resumes the step, by rule, with the failure in the ledger; nothing hangs.
E6 `uv run hitch results` prints the table; `uv run hitch card status` prints the tenant, the lease and the
   card's memory; both without an agent.

## 1. Actors: the line (written into every row from Phase 1 on)
| actor | what it is | may decide |
|---|---|---|
| hermes-agent | GLM 5.4 via zai, the only intelligence provider; the session you talk to | everything above the machinery: specs, reviews, judgments, which run to start, needs-decision rows |
| hitch | our code in this repo: keeper, runner, capabilities, MCP server, CLI, bubble | nothing; it executes rules |
| osa | OpenSceneAnything's code: observation, prompts, assembly, export | nothing of ours; measured as a foreign pipeline |
| qwen4-local | the worker model inside runs (owner, author, judge, program writer) on Magnitude | only what its prompt allows; every reply is scored |
| human | you | everything; the Stop button outranks every rule |
Every ledger row and results row carries `actor`. A row without an actor is invalid (tested).

## 2. Architecture
```
surfaces   L3  CLI (uv run hitch ...)   MCP server (stdio)   Hermes profile `hitch`   the bubble
runner     L1  steps with kinds, ledger.jsonl, state.json, resume, failure table, needs-decision
keeper     L0  the card: tenants, leases, evict, ready probes, GPU-preferred, safe stance, watchdog
caps       L2  observe.colmap  observe.sam3  observe.program  model.*  assemble.osa  audit.gates
               weather.grounding  render.check  judge.blind  comfy.ideogram  blender.*
workers        Magnitude (Qwen4)  SAM 3  ComfyUI  COLMAP  bpy  the owner's Blender
```
Rules that hold everywhere: one active run per machine (a lock file; the keeper refuses a second); one GPU
tenant at a time; the owner's Blender is never evicted (acquire waits, then falls back to CPU or stops with a
needs-decision row); the GPU is preferred whenever a step can use it (measured 2 Jan: SAM 3 63 s on the GPU, not
finished in 66 min on the CPU); CPU jobs at most 8 threads each; the TUI's text is plain.

## 3. The data
Run folder `runs/<run-id>/` where run-id = `<date>-<tier>-<input>-<engine>`: `cmd.txt`, `input/`, `frames/`,
`output/` (OSA's folder or ours), `ledger.jsonl`, `state.json`, `notes.md`, `contact.png`, `programs/`.
Ledger row (one JSON object a line):
`{"t": "2027-01-02T17:20:50Z", "run": "...", "step": "observe.sam3", "kind": "sam3", "actor": "hitch",
 "status": "ok|failed|stopped|needs-decision", "seconds": 63.0, "attempt": 1, "gpu": true, "threads": 8,
 "tokens": {"prompt": 0, "completion": 0}, "readings": {"instances": 14}, "error": null}`
state.json: `{"run": ..., "steps": [{"name": ..., "status": ..., "attempts": n}], "next": "...", "safe": true}`.
Results row: as src/hitch/smith/results.py writes it today, plus `actor` and `needs_decision`.

## 4. L0: the card keeper (`src/hitch/smith/card.py`, tests `tests/test_card.py`)
4.1 Tenants (`config/tenants.yaml`, committed):
```yaml
magnitude:   {mb: 11500, evict: ["systemctl", "--user", "restart", "magnitude"], ready: "http://127.0.0.1:10100/inference/v1/models",
              keep_alive_min: 15, never_evict: false}
sam3:        {mb: 9000, evict: [], ready: null, never_evict: false}          # in-process; exits with the step
comfyui:     {mb: 7000, evict: ["systemctl", "--user", "stop", "comfyui"], ready: "http://127.0.0.1:8188/system_stats",
              start: ["systemctl", "--user", "start", "comfyui"], never_evict: false}
colmap:      {mb: 0, evict: [], ready: null, never_evict: false}             # CPU
blender-owner: {mb: 0, evict: [], ready: null, never_evict: true}            # detected by process name "blender"
```
4.2 Lease: `runs/.card.json` = `{"tenant": "...", "pid": N, "since": t, "mb": N}`; written atomically; a lease
    whose pid is dead is stale and swept on read.
4.3 `acquire(tenant, mb, need="gpu|cpu|either", timeout=180) -> Lease`: if the holder is another tenant: evict it by
    its evict command, await its ready probe (HTTP 200), await `nvidia-smi` free >= mb; if the holder is
    blender-owner: wait up to timeout, then with need "either" take the CPU, else raise CardBusy. With need
    "either": GPU when free >= mb at once, else CPU. Returns the lease; the caller's pid owns it.
4.4 `release()`: drop the lease; nothing else (a tenant's keep-alive is its own).
4.5 `safe()`: kill nothing of the owner's; evict every tenant except blender-owner (magnitude restarted and
    awaited ready, comfyui stopped); verify free >= 9000 MB; verify magnitude answers a one-token ping within 60 s
    (cold load included); return `{"safe": true, "free_mb": ..., "magnitude_ready_s": ...}`; never raise; on any
    failure retry once, then return safe false with the reason.
4.6 `status()`: tenant, lease age, free MB, magnitude active model, comfyui up or not, blender running or not.
4.7 Classes (pure functions, tested): `classify(stderr, exit_code) -> "oom"|"503"|"timeout"|"crash"|"ok"` by
    patterns: `CUDA out of memory` -> oom; `503` or `service is starting` -> 503; `TimeoutExpired` -> timeout;
    other non-zero -> crash.
4.8 CLI (part of `hitch`): `hitch card status|acquire TENANT|release|safe`.
4.9 Tests (fake tenants, a fake probe server on a random port, a fake nvidia-smi via a path override): T1 acquire
    evicts the other tenant and awaits its probe; T2 blender-owner is never evicted and need either takes the CPU;
    T3 a stale lease (dead pid) is swept; T4 safe reaches the stance with a fake magnitude and reports seconds;
    T5 safe returns false after a failed retry, never raises; T6 classify on four fixtures; T7 two acquires from
    two processes: the second waits and gets the lease after release; T8 need either picks GPU when free; T9 the
    lease file is atomic under concurrent writers (no torn JSON); T10 status without a lease.
Acceptance: `uv run hitch card status` prints a line; `uv run hitch card safe` reaches safe true on this box.

## 5. L1: the runner (`src/hitch/smith/runner.py`, tests `tests/test_runner.py`)
5.1 A step: `Step(name, kind, fn, need="gpu|cpu|either", timeout=900, gpu_mb=0, threads=8, actor="hitch",
    retry={"oom": "halve", "503": "wait", "timeout": "x1.5", "crash": "once"})`. `fn(ctx)` gets the run folder,
    the lease and the frames; returns a dict of readings.
5.2 `run(steps, run_dir, resume=True)`: for each step: skip if state says ok; acquire; run fn in a subprocess
    group (so a kill reaches the children); classify; on failure: `safe()`, then the retry rule once (oom: halve
    the frames or the mb; 503: await ready then once; timeout: once at 1.5x; crash: once); the same class twice:
    the step is `needs-decision`, the run stops, state.safe is true, and the ledger row says why. Resume continues
    at the first step not ok. `stop(run_id)` kills the step's process group, marks stopped, runs safe().
5.3 The runner is the only writer of ledger and state; the MCP server and the CLI call it over a local socket
    (`runs/.runner.sock`, JSON lines) so that two harnesses share one runner and one card.
5.4 Tests: T1 a passing step writes ok and its readings; T2 an oom is retried at half and then needs-decision;
    T3 a 503 is awaited and passes on retry; T4 a timeout is retried once; T5 resume skips ok steps; T6 stop
    kills the group (a child that ignores SIGTERM dies by SIGKILL within 3 s) and marks stopped; T7 the safe
    stance is reached after a failure (fake keeper); T8 the actor field is in every row and a row without it is
    rejected; T9 two clients over the socket: the second run is refused while the first is active.
Acceptance: a two-step fake run (a program step on real frames, then a fake model call) passes end to end with
resume; `kill -9` of a fake worker mid-step is recovered by rule (E5 at the runner level).

## 6. L2: capabilities (step kinds; each a thin wrapper, no intelligence)
| kind | need | what it runs | reads | writes | actor |
|---|---|---|---|---|---|
| observe.colmap | cpu | osa.cameras.solve (pycolmap) | frames | cameras.json, points.npz | hitch (osa code) |
| observe.sam3 | gpu 9000 | osa.segment.sam3 through the lease | cameras, vocab | instances.json, masks/ | hitch (osa code) |
| observe.program | cpu | smith.programs + program_agent (Qwen4) | frames | trajectory/depth/masks + self-score | qwen4-local |
| model.owner / author / judge | gpu 11500 (magnitude) | OSA's prompts through Magnitude | the packaged context | replies, parsed JSON | qwen4-local |
| assemble.osa | cpu | OSA's assembly and export | generators, instances | scene.blend, comparison.png | hitch (osa code) |
| audit.gates | cpu | smith.gates (report-only, then compare) | scene | findings.json | hitch |
| weather.grounding | gpu via the bridge | scene/grounding.py processes | scene, families | weathered scene | hitch |
| render.check | cpu (bpy) | check frames at 640 px, 32 samples | scene | renders/ | hitch |
| judge.blind | cpu + magnitude | smith.blind_judge with the agent judge | pairs | verdict.json | qwen4-local |
| comfy.ideogram | gpu 7000 | a ComfyUI workflow by API | prompt, images | images | hitch |
| blender.open / render / inspect | gpu, owner's | the cli-anything-blender bridge | a .blend | the owner's viewport | hitch |
Each kind's wrapper is S: a function that builds the command, runs it under the lease, parses the readings.

## 7. L3a: the MCP server (`src/hitch/mcp/server.py`, tests `tests/test_mcp_tools.py`)
Transport: stdio, JSON-RPC 2.0 as the MCP specification; one process per machine held by the runner's lock;
installed into a harness with its own MCP config (Hermes: manage_connections, stdio, command
`uv run --project /home/riju279/Documents/code/blagent hitch mcp`).
Tools (name, inputs, outputs):
1. `hitch_status {}` -> {runs: [{run, step, status, actor, since}], card: status(), version}
2. `hitch_card {}` -> status; `hitch_card_safe {}` -> safe()
3. `hitch_run_start {input: path, tier?, budget_minutes?, max_revisions?}` -> {run}; refuses when a run is active
   (error CARD_BUSY) or the card is held by blender-owner with no CPU path (error NEEDS_DECISION)
4. `hitch_run_status {run}` -> state.json plus the last ledger row
5. `hitch_run_stop {run}` -> {stopped: true, seconds}
6. `hitch_run_resume {run}` -> {run}
7. `hitch_results {tier?}` -> rows
8. `hitch_judge {run, pairs_dir?}` -> the blind verdict
9. `hitch_program {kind, footage, truth?}` -> the program step's row (trajectory, depth, masks)
10. `hitch_blender_open {blend}`, `hitch_blender_render {blend, camera, samples}`, `hitch_blender_inspect {blend}`
    -> the bridge's results (the owner's Blender; never evicts it)
Errors: CARD_BUSY, NEEDS_DECISION, NOT_FOUND, STOPPED, UNSAFE (safe stance not reached). Every tool call is a
ledger row with actor "hitch" and the caller's name when the harness passes it.
Tests: the tool table validates against its JSON schema; a fake runner over the socket answers each tool; the
error codes come back as MCP errors with the code in the message; two concurrent starts, one refused.

## 8. L3b: the standalone Hermes for humans (profile `hitch`, `~/.hermes/profiles/hitch/`)
Skills copied or linked: `hitch-hermes` (new, S: the command phrases below, the showing law, the effort policy),
`cli-anything-blender`, `local-model-delegation`, `firefox-local-delivery`. MCP: the Hitch server (7).
Phrases it must answer (tests are the profile's own smoke list, run by hand once per phase):
"rebuild <place> from <video>" -> hitch_run_start, poll, then hitch_blender_open on the scene; "show me" -> open
in Blender at the check camera; "weather it" -> a weather step; "what is running" -> hitch_status in plain lines;
"stop" -> hitch_run_stop; "results" -> the table as short lines. Policy: the local model is the worker; GLM 5.4 is
consulted only on needs-decision rows (the skill says so; the profile's model stays glm-5.4 via zai).

## 9. L3c: the bubble (`tools/bubble/hitch_bubble.py`, GTK4, the system interpreter because PyGObject lives
there; no ASR inside: any speech-to-text app types into it, as the owner types into the TUI)
A 420x64 always-on-top bar: an entry (Enter sends), a light (green idle, amber working, red needs-decision,
grey unsafe), a Stop button, the last line of the reply. Commands: `hitch run <video>` / free text -> the same
route as the TUI (the runner's socket for run commands; free text goes to `hermes chat -p hitch --message`).
Stop -> hitch_run_stop (E4 within 3 s). The light reads state.json every second. It works with or without
Blender. Size M. Test: a fake state.json drives the light (a headless check of the mapping function, no window).

## 10. Evidence and gates
Unchanged from docs/results/RESULTS.md and runs/evidence/: a tier passes by its number only; a failed tier is
written as failed with its numbers; nothing is repeated under a new name. The actor field on every row (Phase 1).

## 11. The budget law (credits: GLM 5.4 via zai is the only provider; opencode-go has expired)
1. GLM 5.4 (me) does: specifications, reviews of diffs and numbers, judgments, the small code that has no test
   yet, and decisions on needs-decision rows. Nothing else.
2. Mechanical coding goes to the local worker when a loop exists for it (the program agent's loop generalizes to
   "write this function against this test file"): one task, one test file, one turn budget; I review the diff.
   Until that loop exists for code (Phase 2, task 2.6), I write the code myself, smallest first, tests first.
3. Children (subagents) one at a time, glm-5.4 via zai, never mass-dispatched; each child gets one task from
   this spec with its acceptance command and nothing else.
4. No ad hoc scripts: a new need is a parameter of an existing tool with a test (the owner's law of 6 Dec).
5. No exploratory coding on the GPU: every GPU step has a reading it must produce; a step without a reading is
   not run. Measured once, written down, never re-derived.
6. API-heavy hours 12 to 18 IST: reviews and specs only; runs (local) any time.

## 12. Order of operations to independence (phases with exits)
Phase 0 (done 2 Jan): T0 OSA replay passed; T3-program on Room.mp4 delivered and self-scored; the handoff
  measured (SAM 3 GPU 63 s; OOM on the church at 128 frames; 64 frames next); blind judge, compare gates,
  program step, program agent, results rows: 28 tests.
Phase 1: the line and the keeper (one day)
  1.1 actor on every ledger and results row (S) 1.2 card.py with T1 to T10 (M) 1.3 the keeper's CLI (S)
  1.4 the handoff wrapper deleted; the church and the room resumed through the keeper (S)
  Exit: E6, E5 at the keeper level; the church and room rows in the table.
Phase 2: the runner and OSA under it (one day and a half)
  2.1 runner.py T1 to T9 (M) 2.2 the socket and the lock (S) 2.3 step kinds for the OSA path (M)
  2.4 the church and the room as runner runs (S) 2.5 hitch run/results CLI (S)
  2.6 the code loop for the local worker: a test file and a stub in, a diff out, reviewed (M)
  Exit: E1 without the MCP server; E5 end to end.
Phase 3: the MCP server (one day)
  3.1 server.py with the tool table and the schema (M) 3.2 the fake-runner tests (S) 3.3 installed into Hermes
  and into one other harness; a run started, polled, stopped from each (S) Exit: E2.
Phase 4: the standalone profile (half a day)
  4.1 profile hitch with the skills and the MCP server (S) 4.2 the hitch-hermes skill with the phrases (S)
  4.3 the smoke list run by hand: the five phrases (S) Exit: E3.
Phase 5: the bubble (half a day)
  5.1 the GTK bar with the socket route and the light (M) 5.2 Stop within 3 s measured (S) Exit: E4.
Phase 6: the proof (half a day): the six exit criteria run in order, each by its command, each row in RESULTS.md
  as tier "independence"; the README section "Use it yourself" with the exact commands.

## 13. What not to do (wasteful, by measurement today)
1. No SAM 3 on the CPU when the GPU can be had (66 min unfinished against 63 s).
2. No second OSA run in parallel with another GPU tenant (the 503 race, 17:21).
3. No four full-size previews to the model (115K tokens a look); previews at 512 px.
4. No relative paths to the worker (ten turns lost on Room.mp4).
5. No wake word (broken by the owner's word); no ASR inside Hitch (any STT app types into the bubble).
6. No wrapper scripts in scratch once the keeper and runner exist (the handoff wrapper dies in Phase 1).
7. No provider other than zai for intelligence; opencode-go is expired.

## 14. Risks and open questions
1. SAM 3 on 12 GB: the church at 128 frames of 1280x720 outgrew the card; the halving rule covers it, at the
   cost of coverage. Frame width at extraction is the better lever (OSA's working width): test 960 px at 128.
2. Qwen4 as owner: one size reference twice on both footage; the owner role may need the strong model for
   scale, recorded as a separate row (the plan's rule).
3. Your room defeats COLMAP at 4 fps (2 of 872): the program path is its only camera path today; a denser
   sampling (30 fps, sequential) is hours on the CPU; a learned pose model is the open question (your word).
4. The MCP specification's exact framing for stdio: verify against a real harness (Claude Code's config) in
   Phase 3, not from memory.
5. ComfyUI's unit name and start command on this box: read from the comfy-ideogram skill before task 6.
