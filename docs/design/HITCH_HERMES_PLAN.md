# Hitch-Hermes: the plan

2 Jan 2027. Owner's frame, his words of today: a month of hacky, unorganized digging is over; get organized before
the open-source market figures this out. The benchmark is OpenSceneAnything's videos and pictures, or Munshi Ghat
built fully; "Hitch-Hermes is ready" is said only after that test passes, on local models, running continuously
until the goal is reached. The engineering is done properly: context management and cache management included.
Execution is offloaded to the local model (Qwen4 35B-A3B EQ2 on Magnitude) under the delegation contract; the paid
model is a role, not the engine. This plan is written to be set as a goal and run.

## 0. What is already settled (do not relitigate)
- Readiness audit: docs/design/HITCH_HERMES_READINESS_2027-01-02.md (solid, partial, missing, the four tiers).
- Prior art, line-pinned: docs/research/SCENEANYTHING_PRIOR_ART.md (SceneAnything, OSA, No Blender Bench, Code
  Vision, MatDuet). The benchmark manifest OSA's assets: docs/research/benchmark/OSA_BENCHMARK_MANIFEST.md.
- Reasoning effort per step kind with escalation: `hitch.smith.effort` (5 tests). The measure script
  `scripts/measure_magnitude.py --kind`. The delegation contract: the `local-model-delegation` skill.
- The serve is a systemd user unit with a 15-minute keep-alive; the model is installed and measured: 81.6 tok/s
  short at 128K, 53.7 at 26K depth, 52 tok/s on an 81K-token session, first token 0.15 s warm, 92 s cold.

## 1. The goal, in one paragraph
A video or a set of photographs of a place goes in; an editable, weathered Blender scene comes out that a blind
judge accepts against the reference frames, built by a harness in which a local model writes the generators under
a strong owner's briefs, every revision passes programmatic checks before it is judged, nothing is written to the
SSD per token, and the run continues by itself until the judge accepts or the budget ends. First on OSA's synthetic
clip with ground truth, then on their three real clips, then on Munshi Ghat.

## 2. Roles (three models, three prompts, three step kinds)
1. OWNER: plans the plausible whole, briefs authors, lists defects per revision, classifies lessons. The unbounded
   task. Kind plan/revise at effort high. Today the strong model (GLM through zai); the local model takes the role
   only when a Tier-1 run shows it can (the paper's open models failed as owners: 1 and 4 of 6 scenes).
2. AUTHOR: one family or region, one parameterized generator from a brief, with the kit. Bounded. The local model
   (kind author, low, escalating to medium). Contract-checked before anything renders.
3. JUDGE: blind pairs, both orders, identical controls, sign test, early stop. Kind judge at medium. Needs vision:
   the local model has it (verified on the house render); the strong model as a second judge when the budget allows.
4. CURATOR: distills lessons per revision (when, lesson, evidence). Kind extract, thinking off. Local.
5. The HARNESS (code, not a model): observe, associate, plan packaging, coarse proxies, assemble, evaluate,
   audit, compare, judge sheets, accept, save, ledger, resume. The OSA loop (pipeline.py 522-612) is the shape.

## 3. Architecture (what gets built, in order)
### 3.1 Context management: `hitch.agent.context`
- A loader that builds the walker's window from three parts under a token budget read from the served context:
  the standing block (memory files, the skills index, the owner's rules, the role prompt), the compressed history
  (what was decided, with numbers), the active tail (tool results trimmed by rule: 300 characters, files by path
  and size, renders by their numbers). Append-only afterwards so the prompt cache holds.
- Compaction writes decisions with numbers and open items, never a narrative; it is a step of kind extract with
  thinking off, verified by reading the ledger back (every number in the summary greps in the ledger).
- Test: the window fits the budget; a second call reports cached_tokens equal to the standing block plus history.
- Measured facts to design against: 81,607 tokens loaded in 92 s cold and 0.15 s warm; 53 tok/s at that depth.

### 3.2 Cache management: `hitch.agent.cache`
- One resident context per working session. Keep-alive 15 minutes; a session that will continue gets a ping at
  minute 12 (a one-token call on the same prefix). Context size is a mode: 128K (81.6 tok/s) for work under 100K
  tokens; 192K or 256K only when the ledger says the window will exceed 100K (59.5 / 67.4 tok/s short, 52 at depth).
- Experts and the n-gram table stay in RAM: the loader refuses a quant whose RAM cache exceeds free RAM rather
  than letting it stream from disk. Zero SSD writes per token; the disk is read at load only.
- The Blender co-working mode is a second mode: `magnitude memory set --vram-reserve 3G`, fewer experts on the
  card, unmeasured; measured before first use, never assumed.

### 3.3 The runner: `hitch.agent.runner`
- A goal loop: observe -> plan -> author -> assemble -> evaluate -> audit -> judge -> accept or revise, until the
  owner is satisfied (no defects), the judge accepts the final scene at the primary view groups, or the budget
  (minutes and tokens) ends. Every step is ONE request with a kind, its material in the prompt, and a check.
- Every step writes a ledger row: step, kind, effort, prompt tokens, cached tokens, completion tokens, seconds,
  check result, verdict. The ledger is the run's memory and the report's source.
- Resume: state.json after every accepted revision (scene plus history); a power cut costs one revision.
- Stop rules: the judge's verdict; the budget; three consecutive revisions with no accepted change (then the
  owner lists what blocks and the run ends with the best accepted scene); any check that fails at the kind's
  effort cap three times (then the step is reported, not retried).
- It runs unattended. The owner of the machine reads the ledger and the verdicts; nothing waits on a human.

### 3.4 Checks and judges
- Contract checks per author step (OSA kit rules; MatDuet's contract for shaders: a node whitelist, only bpy and
  math imports, forbidden calls and attributes, parameter nodes labelled and wired, main_params as plain literals
  called last, a degenerate-render test: grayscale stddev above 0.5 and above a quarter of the reference's).
- Comparative scene checks: a candidate may not have more findings of a kind than its parent; tracked-mask IoU
  may fall by at most 0.005; physical corrections are retained unless the parent wins a view group.
- The blind judge, ported from OSA judge.py: a pair counts only when the same side wins in both display orders;
  identical-image controls in every batch; two-sided sign test at 0.05; no evaluated view group lost; early stop
  at 0.95; never before eight pairs. Judges never see the same scene rendered in two different backgrounds.

### 3.5 Observation and grounding (what Hitch adds beyond its single photo)
- Video entry: frames, cameras (COLMAP through OSA's path, or our geosolve for a still), depth prior, masks and
  tracks, masks located in 3D, scale from two independent size references, a camera QA gate (horizon, reprojection
  of known straight structures, parallax, per-shot consistency) before anything is built.
- Level of detail from image measurements (OSA lod.py thresholds as the starting values), decided per family with
  a reason written in the ledger.
- Materials, with NO video model (owner, 2 Jan 2027: "I cannot have a video model in our system"; revised): the
  real footage is the gonioreflectometer. Light changes across frames because the camera moves and shadows move;
  the sun and sky are fitted first (SceneAnything's own material path, l. 308-323), then albedo is estimated under
  that illumination and checked between lit and shaded pixels of the same surface; wear is read from the frames by
  the grounding processes. The fit engine is diff-bpy (gradients through the Blender node graph, parameters only,
  MatDuet's refine.py rule: adopt only if strictly better, atomically). The shader contract and the round
  discipline come from MatDuet unchanged (renderable first, known-good copy, bounded passes, the degenerate-render
  test). The six-light rig stays as a PLAUSIBILITY check with no reference image: the material is rendered under
  six lights and six oblique views and a judge (kind judge) says whether it still reads as the same material; no
  LPIPS target, because we have no relighted reference and will not generate one with a video model.
- Why not the video model: it buys exactly one thing, relighted observations of a surface from one photo, so that
  albedo can be told from reflection. Our footage already contains that information wherever the camera moved
  through changing light; where it does not (one photo, flat light), the material stays underdetermined and is
  marked so in the ledger rather than invented by a generative model.
- Where Ideogram is allowed to cheat (image generation through ComfyUI, the `comfy-ideogram` skill):
  (1) inferred surfaces: for every surface never filmed (SceneAnything marks them inferred), one plausible
  reference still per surface, marked inferred, run through the same material path as if it were a photograph;
  (2) material-class samples when the footage has no close-up of a material (a tileable sample of the class and
  period: lime-washed plaster, Kolkata, weathered), used as the PATTERN reference for the author, never as the
  light reference; (3) concept frames for the owner's plan of unseen sides (helps the brief; marked inferred).
  Not allowed as a relighting set: a locked seed does not make an image model simulate a light; the pattern drifts
  between generations. If the owner wants it measured: a one-hour test on a stone sample (six generations, pattern
  consistency after low-frequency removal against a real clip) before any use; expectation: usable for flat,
  albedo-dominated materials only.
- The camera model (exposure, white balance, bounded tone curve) fitted to class medians with a held-out view and
  FIXED while lighting and material revisions are compared.

### 3.6 Libraries
- Generators (Lg): Hitch's 17 families plus accepted generators per run (OSA library.py: family, run, brief,
  params, accepted_in; releases only add).
- Lessons (Le): one conditional statement per revision (when, lesson, evidence), accepted or not; the owner
  classifies each per scene as adopted, adapted, to test, deferred, rejected.

### 3.7 Budget and accounting
- Per run: minutes (OSA default 240), revisions (12), tokens; per step: kind, effort, max tokens from the table.
- The run's report: tokens and minutes per role, revisions accepted and kept, proxies left, findings by kind,
  the judge's sheets. Reports against the product: a reading that cannot move the product is a side reading.

### 3.8 One GPU, two users: scheduling, and the CPU option
- The law stands: one GPU user at a time. Magnitude holds 11.5 GB while the model is resident; ComfyUI (Ideogram)
  needs the card for two to five minutes a batch; COLMAP and SAM 3 need it for observation steps.
- First rule, no engineering: the runner schedules GPU steps serially. Ideogram and observation batches run while
  the local model is idle (the 15-minute keep-alive is the budget); a switch costs a reload of 48 s plus the
  prefill again (92 s cold at 80K tokens), so a round trip is about 2.5 minutes and the ledger records it.
- Second rule, only if the waits hurt: the author role on CPU while the card is busy. Qwen4 35B-A3B is MoE with 3B
  active, so a CPU run is plausible: llama.cpp or Ollama with every layer on CPU (an unsloth GGUF at 3-bit, about
  14 GB), 3B active at 3 bits is about 1.2 GB read a token over 27 GB/s, an ESTIMATE of 8 to 12 tok/s; Magnitude
  has no CPU-only mode that its docs state (to verify with one command before relying on it). The context reload
  between engines is the same 2.5 minutes, so this pays only for long Ideogram batches.
- Not an option: a second model resident beside the first on the card (12 GB holds one).

## 4. The delegation contract (how the local model gets work)
1. One request per step; the step names its kind; the material is in the prompt; a check reads the output.
2. Effort from the table, never fixed: extract and measure with thinking off; author low; judge medium; plan,
   revise, debug high; one level up per failed check to the kind's cap; a failure at the cap is reported.
3. Verified against the material before use: every path, number and command grepped; corrections recorded; the
   saved file carries a provenance header.
4. Zero API cost by default: 127.0.0.1:10100/inference/v1, streaming, usage read before the answer.
5. The session's context stays resident while a chain of steps runs on it (ping at minute 12, append-only).

## 5. The benchmark (what "ready" means), as executable tiers
- Tier 0 (hours, API-free): OSA's `pytest` and `pytest -m slow` (the village replay, about 10 minutes) on this box
  with bpy 5.3 on Python 3.13. Pass: their own numbers (40 of 40 cameras at 0.54 px, sun within 15 and 10 degrees,
  IoU above 0.85 on houses, ground, fountain, zero findings, first revision accepted, controls tied).
- Tier 1 (days): the village clip with ground truth through OUR pipeline: camera solve, scale, build, compare,
  blind judge. Pass: cameras within 0.54 px, scale within 2 to 8 percent, sun within 15 and 10 degrees, IoU 0.85
  on ground and buildings, zero physical findings, the judge preferring ours at the primary group. Then harder
  clips from make_test_clip.py with part masks, so the level-of-detail rule decides.
- Tier 2 (a week): the three real clips (church pan 5 s, Great Wall 12 s, pyramid 29 s; videos from the
  SceneAnything page and the vggt examples). Pass: blind-judged parity or better on two of three; the pyramid 62
  to 65 m. Their hand-written scenes and side-by-side images are the reference.
- Tier 3 (the claim): Munshi Ghat fully, from the owner's footage and reference frames, on local models in the
  author, judge and curator roles, continuously, within budget; the blind judge accepts against the reference
  frames at the primary view groups; ghat, park and the palace across the water built from measurements, weathered
  by the processes, the scene under 1 M faces (the owner's cost law).

## 6. The steps, each with its WHY and its check (one day each unless said)
1. Port OSA judge.py as `hitch.smith.blind_judge`; run on the house cards; compare with the single-order judge.
   WHY first: without it every later number is one judge's one-order opinion; the paper measured that bias.
   Check: tests on synthetic pairs (a true difference found, identical images tied, order swapped).
2. Comparative gates in the smith: findings by kind, candidate against parent; motion drop. WHY: a revision that
   fixes one thing and breaks another must be refused by code, not by taste. Check: a test where a worse candidate
   is refused and a physical correction is retained.
3. The context loader and the cache rules (3.1, 3.2). WHY: the continuous run on local models is the product; a
   cold 80K prefill every call would make it 92 s a step. Check: fit, cached_tokens on the second call, a refusal
   when the RAM cache would not fit.
4. The runner skeleton with the ledger and resume (3.3), driving the existing smith on one photograph with the
   local model as author. WHY: prove the loop on what we already have before adding video. Check: a complete run
   on the stairwell card with no human, the ledger complete, a kill and resume losing one revision.
5. Tier 0 on this box: OSA installed in its own venv (Python 3.13, bpy 5.3), pytest and the replay. WHY: it proves
   the video path (frames, COLMAP, masks, association, the Blender worker) runs here and gives us working plumbing
   to reuse. Check: their pass criteria, written into our benchmark folder with the provenance header.
6. The church clip (real, 5 s, a pivoting phone camera, indoor light) through OSA's observation path into our
   builder. WHY: the shortest real footage; OSA has a pivoting-camera solver for exactly this case; indoors it
   tests the material path with no sun fit and no video model. Check: 60 of 60 frames registered at or under
   0.76 px; a first assembly accepted by the blind judge against the original frames at the primary view group.
7. Tier 1: the village clip with ground truth through our pipeline end to end with the local model as author.
   WHY: numbers with a truth (cameras 0.54 px, scale 2 to 8 percent, sun within 15 and 10 degrees, IoU 0.85, zero
   findings). Check: those numbers, in the ledger.
8. Level of detail and lessons in the place builder; the curator step. WHY: the Great Wall's shrubs and the
   pyramid's blocks are where detail by hand fails; the rule decides from pixels. Check: the rule's unit tests on
   the village masks; a lessons file with evidence after the run.
9. Tier 2: the two drone clips (Great Wall 12 s, pyramid 29 s) and the church. WHY: outdoor sun fit, scale from two
   references, the pyramid's height as the only metric truth in the set. Check: blind parity on two of three; the
   pyramid 62 to 65 m.
10. Materials with diff-bpy against the real frames of the church and the ghat footage; the six-light rig as the
    plausibility check; Ideogram only for inferred surfaces and material-class samples (3.5). WHY: closes the
    material gap (colour with the light divided out) without a video model. Check: a lit-versus-shaded albedo
    agreement per material in the ledger; the judge's plausibility verdict; no LPIPS target.
11. Tier 3: Munshi Ghat fully from the owner's footage. WHY: the claim. Check: the judge accepts against the
    reference frames at the primary view groups; the scene under 1 M faces.
12. The website copy, last, with the measured numbers and the citations. WHY: the owner's post law; a claim needs
    its finding first.

## 7. What not to do
1. No bespoke script per scene; generators into the families, lessons into the library.
2. No single-order judging; no verdict from one render; no judge seeing different backgrounds.
3. No open agent sessions: one request per step, a kind, a check, a ledger row.
4. No engine churn; no SSD streaming; Magnitude stays unless a measurement says otherwise.
5. No fine-tuning, no website copy, no new benchmark of our own before Tier 1 passes.
6. Do not reimplement OSA blindly: run its replay first, port the judge and the rule, keep our single-photo entry,
   the families, the material claims and the weathering processes, which they do not have.
7. No work outside the plan: a new idea is a line in the ledger under "parked", not a detour.

## 8. The goal statement (to set in Hermes when the owner says go)
Reconstruct Munshi Ghat fully from the owner's footage with the Hitch harness on local models: build the blind
judge, the comparative checks, the context and cache management and the continuous runner (steps 1 to 4); pass
OSA's replay on this box (step 5); reconstruct the church clip from real footage (step 6); pass the village clip
with ground truth through our pipeline (step 7); add level of detail and lessons (step 8); pass two of the three
real clips by blind judgement and the pyramid's height (step 9); fit the materials against the real frames with
diff-bpy, Ideogram only for inferred surfaces (step 10); then Munshi Ghat (step 11) accepted by the blind judge
against the reference frames under the cost law. Every step is one day with a check; the ledger records tokens,
minutes and verdicts; a power cut costs one revision; the run stops only on the judge's verdict, the budget, or
three revisions without an accepted change. No video model anywhere. The paid model is used only as the owner while
the local model has not passed Tier 1 in that role. Nothing outside the plan.

## 9. Risks, named
1. The local model as author may be too weak for the kit (the paper's open authors needed an Opus owner): the
   owner stays the strong model until Tier 1 says otherwise; the author's task is kept bounded.
2. Video on this box: COLMAP on 128 frames of 960 px is CPU work; SAM 3 weights are gated and the model is 3 GB
   class; the 3060 is taken by Magnitude while the model is resident. The runner unloads the model (or lowers the
   context) before a GPU observation step; one GPU user at a time stays the law.
3. bpy 5.3 on Python 3.13 is a second Blender runtime beside the owner's 5.2 via the bridge; the runner uses the
   owner's Blender for anything shown to him, bpy for the unattended checks.
4. The 14-minute renders make a 12-revision loop hours long: renders for checks at 640 px and 32 samples, for
   the judge at the sheet size only; the final at full quality once.
5. Judges, even blind, are models: the controls and both orders are the defense; a human look at the final sheet
   is the owner's, once per tier.
