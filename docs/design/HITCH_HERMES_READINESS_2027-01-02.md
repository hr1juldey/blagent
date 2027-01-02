# Hitch-Hermes readiness: what is solid, what half works, what is missing, and the test that says "ready"

2 Jan 2027, on main (2dc6166 and after). Owner's frame: a month of unorganized digging is over; the benchmark is
OpenSceneAnything's videos and pictures, or Munshi Ghat built fully; the claim "Hitch-Hermes is ready" is made only
after that test passes, on local models, running continuously until the goal; context and cache management are
engineering, not luck. Every line below names where it was read.

## 1. Solid on main (with its number)
1. Photo to room, replayed end to end with no model and no human: 41 things, 14 minutes, render.png, scene.blend,
   compare.png, report.json (README, Shipped 1). The recorded-answers path is the regression baseline.
2. Placement and geometry measures before any render: NO_FIT, NO_SUPPORT, BLOCKED_BY, OUTSIDE_ROOM; on the built
   meshes PENETRATES, FLOATING, OUTSIDE_ROOM; MISMATCH and HIDDEN against the photograph; a declared attachment may
   touch within 2 cm (README, What it measures; gates.py: report-only, read in under a second against a 116.7 s build).
3. Materials as a family: 13 wood processes compiled from one recipe file onto 20 members, each watertight
   (boundary edges 0, non-manifold 0 in Blender's check), 1,162,272 wood faces; moss as 35,429 instanced tufts kept
   where a ray to the sun is blocked; soil grain at 220 per metre (README, Shipped 2 to 4).
4. A part library of 17 families as code: the model points, the code does the maths (capabilities/, parts.py),
   with a contract test per part (`python -m scenesmith check`).
5. The live Blender bridge through cli-anything-blender: edits land in the open window (README, Shipped 5).
6. 62 test files, 310 test functions on main (counted today). The Munshi Ghat film blockout at build v3 (8be03c):
   ghat 81 objects, park 56 objects, GN swap verified; VGGT-1B run on four ghat reference frames for lenses.
7. The effort table (hitch.smith.effort, today): reasoning effort by step kind with escalation, 5 tests.

## 2. Present but not working on every scene
1. The accepted run is a replay. The live loop with a model in it is not what the 14-minute number proves; the
   recovery loop (recover.py, R5) turns gate rows into actions but is not the accepted path on a new photograph.
2. One photograph only. Hidden sides are assumptions; depth rests on where things meet the floor and on supports
   (README, limits 1). There is no video entry, no tracks, no motion.
3. Thin, overlapping and see-through things are the hard ones (README, limits 2): exactly the cases where
   SceneAnything switches segmentation models.
4. Materials are colour with the light divided out, not a physical fit; wear is not read from the photograph
   (README, limits 3). The house lab (v48) shows it: a uniform grunge that reads as a game asset (owner's verdict).
5. Heavy renders: 14 minutes a scene, three in Blender (README, limits 4). Moss placed but unproven in a render
   (limits 5); sky and weather still empty (Next 2); torn wood ends per member off (Next 3).
6. The film blockout's last two loops (v, w): the FR-035 layout rebuild was attempted, failed and reverted on
   owner order (64252ff, 46980fc). A place builder exists; its layouts are still authored, not reconstructed.
7. Judges compare in one display order with no identical-image controls. SceneAnything measured that judges pick
   a side on identical renders 61 times in 66 and prefer the richer background 18 of 18 across different scenes
   (paper l. 716-751). Our visual_gate is exposed to both biases.

## 3. Missing, and why it is their advantage
1. Video: cameras, depth and tracks from a continuous shot, masks located in 3D (paper l. 109-215). Without it
   the scale rests on one photo's floor contacts; with it the paper fits sun, sky and motion and marks what was
   never seen. OSA runs COLMAP plus a pivoting solver; the paper Lyra 2.
2. The blind acceptance rule: both orders, identical controls, sign test at 0.05, no lost view group, early stop.
   This is what turns a judge's taste into a measurement. OSA's judge.py is 119 lines, Apache-2.0.
3. Comparative checks: a candidate may not have more findings of a kind than its parent; motion drop 0.005
   (l. 1007-1020). Ours report; they must compare.
4. The level-of-detail rule from image measurements, per family with a reason (l. 716-800); OSA lod.py, 59 lines.
   Our builders pick detail by hand; the rule decides part-by-part only where pixels justify it.
5. Bounded authors under a strong owner: the shape that fits a local model. DeepSeek and Nemotron authors reach
   6 of 6 accepted scenes under an Opus owner, 1 and 4 of 6 as the owner (l. 441-452). Our smith asks one model
   for everything; the roles must split.
6. Lessons per revision, accepted or not, classified per scene (l. 1022-1036). Our 17 families are the generator
   library; the lesson library does not exist, so the same mistakes are made per scene.
7. Two independent scale references, a camera QA gate before building, three segmentation models, a fixed camera
   model during light and material comparisons, a time and token budget per run (l. 157-170, 308-323, 359-366).
8. Context and cache management for the Hermes itself: nothing on main. Today's ad hoc loader (memory files,
   the compaction summary, the active window with tool results trimmed; 81,607 tokens) loaded in 92 s cold and
   0.15 s warm through Magnitude's prompt cache, but it is a scratch script, not a module with a budget.

## 4. The engineering list for Hitch-Hermes (the order is the plan)
1. Context management (hitch.agent.context): one loader that builds the walker's window from (a) the standing
   block (memory, skills index, the owner's rules), (b) the compressed history, (c) the active tail with tool
   results trimmed by a rule, under a token budget read from the model's served context; append-only afterwards so
   the cache holds; a compaction that writes what was decided, with numbers, never a narrative. Checked by a test
   that the window fits and that a second call reuses the prefix (cached_tokens in usage).
2. Cache management: one resident context per working session; the 15-minute keep-alive is the floor; a session
   that will be revisited gets a keep-alive ping at minute 12; the context size is a mode (128K for speed, 192K
   or 256K only when needed, measured: 81.6 / 59.5 / 67.4 tok/s short, 53.7 / 52.1 at depth); the expert cache
   and the n-gram table must stay in RAM (zero SSD writes per token; a quant whose cache exceeds free RAM is
   refused by the loader, not discovered at runtime).
3. The continuous runner (hitch.agent.runner): a goal loop whose stop rule is the blind judge's verdict or the
   budget (minutes and tokens, written per step to the run's ledger); every step is one request with a kind
   (author, extract, judge, plan, revise, debug), its own checks (format, contract, build), escalation by the
   effort table, and a resume file so a power cut costs one step. It runs unattended on the local model; the
   strong model is a role (the owner), not the engine.
4. The blind judge ported (hitch.smith.blind_judge from OSA judge.py): both orders, identical controls, sign test,
   early stop; run first on the house cards and compared with the single-order judge.
5. Comparative gates: findings by kind, candidate against parent, motion drop; the recovery loop acts on a
   candidate only after the checks pass.
6. Roles: owner, author, judge with separate prompts and kinds; authors get a kit (our capabilities, plus OSA's
   kit.py ideas: wall with real openings, roof tiles, paving, weathered surface), one family per request.
7. Level of detail and lessons: the rule in the place builder; one conditional statement per revision into a
   lessons file that the owner classifies per scene.
8. Budget accounting and reports against the product: tokens, minutes, acceptance sheets per run; a reading that
   cannot move the product is a side reading (the owner's rule of 12 December).

## 5. The benchmark: what "ready" means
Source: OpenSceneAnything's assets (docs/research/benchmark/OSA_BENCHMARK_MANIFEST.md, delegated and checked).
- Tier 0, their tests on our box (hours): `pytest` (seconds) and `pytest -m slow` (the full replay, about 10
  minutes, API-free): 40 of 40 cameras at 0.54 px, sun within 15 and 10 degrees, silhouette IoU above 0.85 for
  houses, ground and fountain, zero physical findings, the first revision accepted, the judge's controls tied.
  This proves the pipeline runs here with bpy 5.3 on Python 3.13; it says nothing about our harness.
- Tier 1, their synthetic clip with ground truth through OUR pipeline (days): the village clip's frames as the
  input; our camera solve, scale, build, compare. Pass: cameras within their 0.54 px, scale within 2 to 8 percent,
  sun within 15 and 10 degrees, silhouette IoU 0.85 for ground and buildings, zero physical findings, the blind
  judge preferring our render to the proxy at the primary view group. Then make_test_clip.py renders harder clips
  with part masks, so the level-of-detail rule has something to decide.
- Tier 2, their three real clips (a week): church (5 s phone pan; pivoting camera), Great Wall (12 s drone),
  pyramid of Menkaure (29 s orbit). Their hand-written scenes and side-by-side images are the reference; videos
  from the SceneAnything project page and the vggt example set. Pass: blind-judged parity or better on at least
  two of three; the pyramid's height within 62 to 65 m when scaled to its base.
- Tier 3, Munshi Ghat fully (the claim): the owner's footage and reference frames through the whole harness on
  local models, continuously, within budget; the blind judge accepts the result against the reference frames at
  the primary view groups; ghat, park and the palace across the water built from the measurements, weathered by
  the processes, the scene cost under 1 M faces. Until Tier 3 passes, "Hitch-Hermes is ready" is not said.

## 6. What not to do
1. No bespoke script per scene; the generators go into the families and the lessons into the library.
2. No single-order judging, ever; no verdict from one render.
3. No open agent sessions: one request per step, a kind, a check, a ledger row.
4. No engine churn and no SSD streaming; Magnitude stays unless a measurement says otherwise; the Strata test
   only if Magnitude falls under the bar with the experts resident.
5. No fine-tuning, no website copy, no new benchmark of our own before Tier 1 passes.
6. Do not reimplement OSA blindly: run its replay first, port the judge and the rule, keep our single-photo entry,
   the families and the material claims, which they do not have.
