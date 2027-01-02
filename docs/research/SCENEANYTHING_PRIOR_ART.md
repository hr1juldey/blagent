# SceneAnything and the code-vision prior art: what was done, measured, and what Hitch takes from it

Research note, 2 Jan 2027. Owner's word: these four are exactly the kind of work Hitch is about; the people did it,
published it, and we did not. This note reads all four end to end and ends with the gap map and the build order.
Sources: arXiv 2611.25340 (read whole, 10 pages of supplement included; line numbers below are the pdftotext
file in ~/.hermes/cache/scratch/papers/2611.25340.txt), github.com/rohanarun/OpenSceneAnything (README, prompts.py,
judge.py, lod.py, config.py read whole), no-blender-bench.com and its paper, code-vision-model.com and its paper.

## 1. SceneAnything (NVIDIA, Manchester, UCSD; arXiv 2611.25340, 19 Nov 2026)

Xue, Hadadan, Rousselle, Montazeri, Ramamoorthi, Hasan. One continuous video in, an editable Blender scene out:
separate named mesh objects, authored materials, fitted lights, fitted motion for supported moving objects,
unseen surfaces completed and marked inferred. 100 scenes reconstructed (39 static + 20 moving Wikimedia videos,
17 generated videos, 24 photo sets and own captures) (l. 376-379).

### The protocol, as the paper states it
- Three agent roles under a software harness (l. 119-146): a scene OWNER coordinates, keeps the current scene,
  plans components, briefs AUTHORS, who write parameterized Blender generators for one family or region; separate
  JUDGES compare candidate and parent. Default owner Claude Opus 5.5 (l. 144). "Agents decide what to build and
  which revisions to try; the harness keeps a revision only if it passes programmatic checks and separate judge
  agents prefer its renders" (l. 453-456).
- Algorithm 1 (l. 109-157): observations from Lyra 2 (cameras + depth + Gaussians) -> owner validates cameras,
  aligns gravity, sets scale -> segment and track (Mask2Former + SAM 3.1 + SAM 2.1), locate masks in 3D -> owner
  plans components, the level-of-detail rule proposes a level per element -> loop within budget: owner issues
  briefs; authors construct until delivery checks pass; ASSEMBLE; refit lighting, motion; scene checks; blind
  judges; ACCEPT -> owner lists defects; stop when the list is empty or the budget ends. If no first assembly
  passes, the run returns no scene.
- Cameras and scale (l. 157-166, 669-693): SfM (COLMAP/GLOMAP) on semantically masked frames with focal free
  (held at the prior below 30 px parallax); VIPE/Depth Anything 3 as prior or fallback; geometric diagnostics
  (OpenCV) report reprojection error, trajectory discontinuities, vertical alignment, near-object parallax;
  a pivoting camera gets rotation-only bundle adjustment and depth from a monocular model; gravity-aligned world
  frame; scale from TWO independent recognizable size references, checked for agreement.
- Segmentation with three models because each fails where another works (l. 158-170, 679-692): SAM 2.1 keeps
  identity (4 identity changes against 41 for SAM 3.1 in see-through chairs; judges prefer it 7 to 0), SAM 3.1
  wins thin posts (recall 0.93 against 0.75, 8 to 0), Mask2Former labels what prompted instances miss (a far city:
  25 buildings, 8.6 percent of pixels, against continuous far houses, 36 percent).
- Association in 3D (l. 203-215, 657-668): points vote for masks; plane fitting; clustering (x, y for trees,
  3D at centimetres for plants); rays onto measured planes; rectified planes measured in metres.
- Planning and briefs (l. 218-236, 985-996): the owner plans "the plausible whole this video belongs to", split by
  space and level; continuous surfaces stay in one component; unseen sides built by the same generators and
  marked inferred; authors get observations, dimensions, coordinates, neighbours, support constraints, level of
  detail, lighting, tools, relevant generators and lessons.
- Level of detail (l. 219-297, 716-735, 793-800): L0 procedural recipe, L1 fitted instance, L2 part by part.
  Tests from image measurements, not verdicts: S1 frames with a mask >= n1 and median frame share >= alpha1;
  S2 adds alpha0 in n2 frames, part width w0, part-mask count m0. Starting values n1 = 2, alpha1 = 0.1 percent,
  alpha0 = 1 percent in n2 = 3 frames, w0 = 15 px. Fit test F: median silhouette IoU >= 0.6 over the track.
  Level = L2 if S1 and S2 and F; L1 if S1; else L0. Recursively on retained parts. The owner sets thresholds per
  family with a reason. Ablation on three garden beds and a city (l. 420-438): plant-region LPIPS 0.55/0.57/0.58
  against 0.64/0.65/0.70 for one generator per element; city building pixels 0.49 against 0.53; revisions adding
  300+ observed leaves won their blind comparisons 8:0, 8:0, 10:0.
- Authoring and delivery (l. 236-297): parameters for dimensions, placement, orientation, counts; authors compare
  renders with footage; components separate and movable, include unseen sides, materials without copied pixels.
  Delivery = generator code, named closed meshes, a label manifest, declared supports, records of measurements and
  inferred parts. Harness checks deliveries and compares rendered silhouettes with masks.
- Lighting, camera model, motion (l. 308-332, 694-714): sun and sky outdoors, visible luminaires indoors with
  windows as sky portals; sun swept against lit/shaded regions; albedo estimated under fitted illumination and
  checked between lit and shaded pixels. A camera model (exposure, white balance, bounded tone curve
  T(v) = v^gamma / (1 + v^gamma / s), gamma in [0.9, 1.1], s >= 8) fitted to class medians with every fourth view
  held out, never to single pixels ("which would reward flat, foggy renders"), and FIXED while light or material
  revisions are compared. Motion: rigid, mechanism, water; poses fitted to tracked silhouettes; mask IoU recorded
  at every tracked frame.
- Revision and checks (l. 333-358, 1007-1020): the owner lists defects and declares the next revision and its
  primary view group. Audits: support (floats when the median gap exceeds 3 cm; glass and water never support),
  interpenetration, emission on non-lights, painted reflections (owner inspects), albedo outside 0.02 to 1.
  A candidate may not have more findings of a kind than its parent; tracked-mask IoU may fall by at most 0.005.
  Corrections for physical validity are retained unless the parent wins a view group.
- Blind acceptance (l. 331-350, 716-751): separate judges see one sheet (reference frame + two renders) in a
  random order; each pair judged in BOTH orders and counts only when the same side wins both; identical-image
  controls in every batch; accept when the candidate wins the primary group under a two-sided sign test at 0.05,
  controls tie, and no other evaluated group is lost. 30 to 40 pairs per view group; batches of four; early
  stopping once the probability that the full set would reach the current verdict exceeds 0.95 (on 183 stored
  comparisons this kept 99.1 to 99.6 percent of the decisions with 66 to 91 percent of the sheets); no stop
  before eight pairs. Measured judge biases: three judges chose a side in 61 of 66 verdicts on IDENTICAL renders
  (positional bias); 18 of 18 verdicts went to the richer background when two authors' work was compared in
  different scenes and reversed once both sat in the same scene.
- Libraries (l. 360-370, 1022-1036): Lg holds accepted generators by family (admitted only if its revision was
  accepted, its solo render inspected, its scene and measurements recorded; releases only add); a curation agent
  distills lessons (conditions, what was tried, outcome, where it does not apply) into Le; the owner classifies
  each lesson per scene as adopted, adapted, to be tested, deferred, rejected. Reuse does not touch model weights.
- Costs (l. 359-366): 0.9 to 5.6 million OUTPUT tokens per run, median 2.4 million, about $47 a scene at $20 per
  million, excluding local compute.
- Results (l. 368-418): direct agents (GPT-6 Astra, Claude Opus 5.5, max effort, video + Blender, no harness)
  LPIPS 0.66 and 0.69, DINOv3 0.55 and 0.52 against 0.51 and 0.76 for the harness, on 30 scenes and 101 original
  frames. Against video-to-3D on 10 aligned scenes: original views LPIPS 0.50 (Pi3-X 0.56, PGSR 0.61, COLMAP 0.67),
  DINOv3 0.74 (tie Pi3-X); novel views DINOv3 0.53 against at most 0.38. Motion: median tracked-mask IoU 0.89
  to 0.98, centroid error 2 to 13 px.
- Author substitution (l. 441-452, 1042-1058): with the Opus owner, DeepSeek V4.1 Flash and Nemotron 3.5 Super
  VL authors give LPIPS/DINOv3 0.55/0.66 and 0.58/0.60 against 0.47/0.79 for the Opus author, scenes coherent at
  novel views. The same open models in EVERY role: after 19 hours Nemotron had an accepted scene on 1 of 6 scenes,
  DeepSeek on 4 of 6; with an Opus owner both had 6 of 6. "An author's task is bounded: one family, one generator,
  and the measurements of its brief. The owner's task is not." Open authors differ at execution and self-checking
  (Nemotron) and in materials drifting to saturated defaults (DeepSeek).
- Limitations (l. 426-443): best results need commercial models; inferred regions are plainer; built on imperfect
  camera, segmentation, depth and material estimates; one continuous shot per run; no humans; no non-rigid motion.
- Release (l. 855-861): "We will release the pipeline (the harness and all its tools, the agents' briefs and
  instructions verbatim, and every scene configuration), both libraries and the 100 scenes." Not yet released
  on 2 Jan 2027.

## 2. OpenSceneAnything (rohanarun, GitHub, created 31 Dec 2026; Apache-2.0; 128 stars, 13 forks on 2 Jan)

An open, UNOFFICIAL implementation written from the paper's description (no NVIDIA code). One video in, an
editable Blender scene out with labelled meshes, procedural materials, a fitted sun. Real footage rebuilt with no
image textures: a church interior (5 s phone pan; 60 of 60 frames at 0.76 px with its pivoting-camera solver,
where COLMAP alone kept 43 of 120), the Great Wall (12 s drone, 0.41 px), the Pyramid of Menkaure (29 s orbit,
0.38 px; scaled to its real base the height comes out 63 m, really 62 to 65). Honest about itself: the real scenes
were written by Claude interactively (the owner/author loop by hand); the unattended pipeline has NOT been run on
those clips, no blind judging was done there, SAM 3 never ran with weights, the GPU path and other Blender versions
are unexercised; "It is not as good as SceneAnything."

What it contains (bytes from the git tree): pipeline.py 35 KB, blender/kit.py 33 KB, blender/worker.py 28 KB,
cameras.py 11 KB, prompts.py 10.6 KB, association.py 6.3 KB, llm.py 5.4 KB, judge.py 5.0 KB, pivot.py 4.6 KB,
segment.py 4.0 KB, photometric.py 3.1 KB, lod.py 2.4 KB, config.py 2.8 KB, library.py, proxy.py, terrain.py,
video.py; examples with recorded agent replies for a synthetic village clip against ground truth; tests
(test_units, test_kit, test_backends, test_end_to_end, test_real).
- Verified on the synthetic clip only: 40 of 40 cameras at 0.54 px; object distances 2 percent too large (range
  -5 to +8); sun 210/40 against 215/42; silhouette IoU 0.93-0.97 for ground and buildings, 0.90 fountain, 0.79
  cart, 0.67-0.85 trees, 0.61 lamp posts; 0 physical findings.
- Drives any OpenAI-compatible vision model: `--provider openai --base-url http://localhost:8000/v1 --model x`;
  owner, author and judge models can differ; `--provider files` plays the agents by hand; `--judge metric` needs
  no model; `--budget-minutes`, `--max-revisions`. Defaults (config.py): 128 frames at 960 px, 6 reference frames,
  4 parallel authors, 3 author rounds, 240 minutes, 12 revisions, renders 640 px at 32 samples, fits at 240 px,
  judge alpha 0.05, 30 pairs per view group, 8 novel views, batches of 4, min 8 pairs, stop probability 0.95,
  motion drop 0.005; LOD n1 2, alpha1 0.001, alpha0 0.01, n2 3, w0 15, tau 0.6, alpha2 0.01 (its guess), m0 8
  (its guess). One request per step instead of open agent sessions, so fewer tokens than the paper (unmeasured).
- The prompts (prompts.py) are the paper's instructions made concrete: OWNER (ground rules: separate labelled
  movable meshes, trust measurements over impressions but say when frames contradict them, unseen sides inferred,
  light only from sun/sky/lamps, never footage pixels, Z up metres); WORLD (two independent scale references with
  pixel end points); VOCAB (what to segment, with part_of); PLAN (components, supports, neighbours, briefs, LOD
  overrides with a reason, lessons classified); AUTHOR with a kit: ctx.material/box/gable/prism/cylinder/lathe/
  blob/mesh/copy, realistic blocks ctx.surface (weathered: stains, crevice dirt, damp foot, rain streaks),
  leaf_material, glass, rounded_box, hewn, wall with real openings, window, roof_tiles, paving, tree, shrub, ivy,
  grass, raw_mesh, key; requirements: closed labelled meshes, dimensions in params, everything touches its
  support (gaps over 3 cm are findings), PBR only, albedo muted (stone and plaster 0.2-0.6, foliage 0.03-0.15),
  "aim for a photograph, not a diagram"; BRIEF; REVISE (a table per element: level built, median silhouette IoU,
  albedo ratio observed/rendered; physical findings; defects largest first).
- judge.py: the paper's acceptance in 119 lines: a pair counts for a side only if it wins in both display orders;
  exact two-sided sign test; early stopping by posterior-predictive draws (Dirichlet prior on win/loss/tie) for the
  chance that the full set gives the current verdict; a metric fallback (blurred colour error plus gradient
  structure) that always ties on novel views.
- lod.py: Eqs. 1-4 in 59 lines (inscribed width by distance transform, median share, decide()).
- Safety: generators run in a subprocess without API keys, screened for file/process/network access, "not a
  sandbox"; run in a container without network if the model is not trusted.

## 3. No Blender Bench (Ji, Wang, Gao, ..., Hokin Deng; CMU, UCSD, Berkeley, JHU and 8 more; no-blender-bench.com)

"Does code-driven video generation need Blender?" Three workflows x three tasks x 1,000 inputs each. The agent is
GPT-6.3 Astra (one attempt per prompt and workflow, fresh session, medium reasoning effort, a target of 2,650 source
tokens). Original Blender: the agent scripts Cycles. Astra's "Blender": the agent scripts a graphics engine a coding
agent wrote once and reuses (v16: a C++ ray tracer with Python effects, visibility, shading, reflections, exposing
colour, depth, object IDs and projection; v22: rasterization for fixed scenes; no Blender code or API). Pure Code:
a program that computes every pixel with no engine. Measures kept apart: delivery, time, projected cost, and
preference judged by GPT-6.3 Astra and Gemini 3.5 Flash in both display orders with ties as half a win.
- Generation (1,000 prompts; 828 with all three playable): delivery 957 / 941 / 915 (Original / Astra's / Pure);
  mean time 278.6 / 94.8 / 142.2 s; cost per playable clip $0.341 / $0.204 / $0.249; mean 23,146 tokens a session;
  Astra's preference 0.633 / 0.502 / 0.365. Astra's engine delivers within 1.6 percent of Blender at a third of
  the time; Pure Code delivers 4.2 points fewer (McNemar p = 0.029 on the paired 98).
- Rendering (same fixed scene): Original 58.81 s, Astra's 24.61 s, Pure Code 1.04 s; the judges almost never
  choose Pure Code's frames here.
- Editing (modify a real clip): Pure Code and Original within a second; no clear preference.
- Five prompt families (mechanics, light and materials, matter, flexible objects, agents and life): failure rates
  0 to 20 percent per family, engines close, Pure Code behind.
- The authors' own caveat: model judges, not human viewers; "awaits confirmation on more demanding scenes".
What it says for us: a reusable engine the agent wrote beat the real engine three to one on time at near parity
of delivery and preference. That is the owner's vork direction with someone else's numbers; and it means the
"Blender is the slow path for iteration" line on the website has a citation.

## 4. Code Vision (Luo, Luo, Zhao, ..., Hokin Deng; CMU-led, 16 authors; code-vision-model.com)

"Coding agents are state-of-the-art computer vision models." Code Vision: a general coding agent (GPT-6.3 Astra)
solves a vision task on one video by writing a program with NumPy/SciPy/Pillow/OpenCV, running it, inspecting the
result and revising; it may train nothing and call no learned predictor; no network. Code Vision Bench: 303 samples,
nine tasks. Per-sample win rate above 50 percent on 6 of 9; better aggregate score on 5 of 9 (both figures from
the paper's Figure 1; the site says "leads on five of nine").
- Referring segmentation, Ref-DAVIS17, 30 videos: agent better on 25 of 30 by J&F, 0.765 against ReferFormer 0.731.
- Point tracking, TAP-Vid, 75 videos: 0.749 against CoTracker3 0.707; the lead comes mainly from videos of a robot
  moving blocks; the agent places more visible targets within one pixel.
- Metric depth, Bonn, 9 videos: AbsRel 0.127 (0.1412 on first attempts) against Metric Video Depth Anything Large
  0.207 (0.2416): the agent has the lower error on all but two videos.
- Camera trajectory, TUM RGB-D, 11 videos: ATE 0.116 m against DROID-SLAM 0.126 m; the programs use pyramidal
  Lucas-Kanade and spline fitting.
- Moment retrieval, QVHighlights, 98 videos: mAP 0.579 against CG-DETR 0.434 (8.33 points).
- Losses: single-object tracking 0.714 against MixFormerV2-B 0.733 (31 videos); multi-object tracking 0.369
  against DiffMOT 0.516 (13); optical flow 5.303 px against VideoFlow 1.690 (12); repetition counting 2.642
  against IVAC-P2L 0.826 (24; one clip with a reference count of zero makes 94.6 percent of the agent's error,
  though it is closer on 14 of 24 videos).
- Iteration: within the request budget, revising beats a single response at twice the time (six of nine tasks);
  255 of 256 offline first attempts pass their format check early and spend the session revising; retrieval takes
  a median of 12 requests, flow 60. One case: correcting the opening sequence by four seconds moved a clip from
  fourth to second and accounts for the whole mAP gain.
What it says for us: the camera and depth stage of a SceneAnything-style run is within reach of an agent writing
code (it beat DROID-SLAM and a depth foundation model on small sets), and the loop the owner described (measure,
look, revise) is the published method.

## 5. MatDuet (Stanford, UCSD, NVIDIA; ICLR 2027; arXiv 2612.49288; github.com/iamNCJ/MatDuet, AGPL-3.0)

Zeng, Yang, Zhang, Hašan, Agrawala. An image or a text description becomes an EDITABLE procedural Blender material:
a Python program that builds a shader node graph with labelled parameter nodes. Same group as SceneAnything
(Hašan; VideoNeuMat is Bowen Xue's). Read: README, run_material.py, runtime/refine.py, templates/first.md,
contract_check.py, score.py, videoneu_rig.py (grep level for the last three).
- The idea (README l. 31-36): a highlight in a photo may be albedo or a reflection; watching what moves when the
  light changes tells them apart. A video model (VideoNeuMat, a Wan I2V fine-tune) is used as a virtual
  gonioreflectometer: an 81-frame clip, frames 0-39 a frontal camera with an orbiting light, 40-80 an orbiting
  camera under a fixed overhead light. MatDuet samples six frontal relightings (0, 7, 13, 20, 26, 33) to fit
  appearance and six oblique views (40, 47, 53, 60, 67, 73) to check relief; the oblique score is reported and
  never gates (first.md l. 26: "relief painted on instead of displaced matches the six frontal lights and fails
  the views").
- The loop (run_material.py l. 67-100): up to 6 rounds; each round the writer (a coding-agent CLI: Codex or Claude
  Code, one fresh session, a 45-minute hard cut) writes or revises /task/output/shader.py; the verifier (verify.sh
  -> refine.py -> score.py) refits, scores and writes verdict.md for the next round; the best valid shader is kept
  (best_shader.py, the lowest mean six-light LPIPS); stop when passed.
- The writer's round discipline (first.md l. 7-23): FIRST write a complete renderable shader, THEN iterate; copy
  the last rendering version to shader_prev.py after every clean render; at most 3 render+measure passes a round;
  renders one at a time; never end a round on a shader that fails to render (restore shader_prev.py). "Round 1
  sets the pattern family and every later round is downstream of it."
- The contract (contract_check.py): a node whitelist (l. 23), imports only bpy and math (l. 45), forbidden calls
  exec/eval/open/__import__/compile/getattr/setattr/globals/locals (l. 46), forbidden bpy attributes ops/context/
  data/app (l. 47), a node budget warning at 60; parameter nodes p_<name> of type Value/RGB/CombineXYZ created by a
  direct nodes.new, labelled "PARAM <name>", wired into their sockets; ONE main_params() closure inside
  shader_material, plain literals only, called as the last statement; at least 3 parameters, warn above 16
  (l. 59-66). A degenerate render fails: grayscale stddev above 0.5 and above a quarter of the reference's
  stddev (l. 53-55), checked at 192 px and 16 samples. "No LLM involved" (l. 4).
- The fit (refine.py): the writer's shader is graded; diff-bpy (github.com/iamNCJ/diff-bpy, AGPL-3.0: "Differentiable
  Blender shader graphs in PyTorch with parameter fitting and write-back") traces the graph and fits ONLY the
  main_params literals by gradients (1000 steps at 128 px by default, l. 129-130); both candidates are rendered in
  Cycles under the same six lights; the refined one is adopted only if eligible and strictly lower in LPIPS, by an
  atomic replace with rollback (l. 186-206). Unsupported nodes end the fit and the writer's shader is scored as is.
- The score (score.py): mean LPIPS (AlexNet, compare size 256) over the six lights; objective for the fit is
  multi-scale VGG19 Gram features plus a 16 x 16 colour target; passed = contract clean and LPIPS <= 0.05
  (MA_TARGET_PRIMARY); a graded reward falls from the threshold to zero at 2.5x the threshold; the visual critic
  (one turn, all reference/render pairs, the photo when supplied) runs only when the round did not pass; the
  verdict carries the history (score.py l. 66-95, 163-215).
- The rig (videoneu_rig.py): phase 1 the light orbits at radius 4, height 6, theta = 2 pi i / 39; phase 2 the
  camera orbits at radius 4, height 6, FOV 30, light overhead; the plane is subdivided (max 12) with displacement
  method BOTH so a Displacement node moves the surface; light energy is a measured table per engine.
- Results (README l. 261-266): MatSynth 0.3195 against 0.4323 (VIGA, BlenderAlchemy), Blender 0.3399 against
  0.3900 (VLMaterial), Substance 0.3234 against 0.4086, real images 0.4110 against 0.4533: LPIPS 9.3 to 26.1
  percent below the strongest baseline on each dataset. Paper runs: Claude Code with Opus 5 at xhigh effort.
- What it means for Hitch: our material line fits parameters by a black-box search (mat_net's SPSA loop) against
  one photograph whose light is divided out; MatDuet gets many lighting observations from one photo through a
  video model and fits by gradients through Blender itself, and its acceptance is a number with a contract.
  Adoptable: the shader contract and the degenerate-render test, the six-light scoring rig as a check for any
  material we author, the round discipline (renderable first, known-good copy, bounded passes), diff-bpy as the
  fitting engine. Heavy: VideoNeuMat (a Wan I2V model) to make clips from photos; real footage with light change
  can serve instead where it exists. Licence: AGPL, run as a separate tool.

## 5bis. The OSA owner loop in code (pipeline.py l. 522-612; llm.py)
- `reconstruct()`: plan; if state.json exists, resume scene and history; else coarse proxies, author the
  environment components first, then the rest, fit lighting, save "001-initial". Loop while time is left and
  revisions remain: evaluate (renders, audits) -> report table and sheet -> the owner names defects (component,
  instruction, physical_correction) or asks for a lighting refit, or is satisfied -> author_many per component
  -> check(parent, cand) (comparative findings) -> judge(parent, cand): lost if any view group's verdict is
  below zero; accepted = not lost and (all physical corrections or the original group won) -> save the scene
  tagged accepted or kept. finish(): manifest, scene.blend and .glb, comparison.png, the generators, report.json
  with usage per role, minutes, proxies left, the history; accepted generators go to the library; a curator
  step distills lessons (when, lesson, evidence) if time remains.
- `ask_until(llm, role, system, prompt, images, parse, tries=3)` (llm.py l. 120-130): one request, a parse
  function that raises on a bad shape (an unknown component id is refused inside the prompt's own parser),
  up to three tries; the backend counts calls and tokens per role. This is the whole of their "agent session":
  one bounded request per step with a check and a retry; the effort is not varied (our table adds that).
- `Library` (library.py): generators/<family>/<run>__<id>.py plus a json record (family, run, accepted_in,
  brief, params), added only for accepted components of a run with at least one accepted revision; lessons.json
  with id, run, when, lesson, evidence.
- The kit (kit.py 549 lines; the API is listed in the prompts): ctx.material, box, gable, prism, cylinder, lathe,
  blob, mesh, copy, surface (weathered: stains, crevice dirt, damp foot, rain streaks), leaf_material, glass,
  rounded_box, hewn, wall with real openings, window, roof_tiles, paving, tree, shrub, ivy, grass, raw_mesh, key;
  requirements in the prompt: closed labelled meshes, dimensions in parameters, everything touches its support,
  PBR only, muted albedo (stone and plaster 0.2-0.6, foliage 0.03-0.15), "aim for a photograph, not a diagram".

## 6. What this means for Hitch (gap map)

They solve cameras, and the paper is explicit about it: SceneAnything takes cameras, depth and Gaussians from Lyra 2
(VIPE and Depth Anything 3 as prior or fallback) and from SfM on masked frames (COLMAP/GLOMAP), then validates them
with geometric diagnostics before anything is built (l. 157-166, 669-693). OpenSceneAnything runs COLMAP plus its own
pivoting-camera solver (a church pan: 60 of 60 frames at 0.76 px where COLMAP alone kept 43 of 120). What the point
clouds are used for: masks are located in 3D (points vote for masks, planes are fitted, rays hit measured planes,
l. 203-215); the geometry itself is then AUTHORED by the generators, not meshed from the cloud. Hitch's geosolve is
the same stage for one still photo.

Hitch already has (src/hitch/smith, src/hitch/scene, read 2 Jan): geosolve (a photo's camera), silhouette IoU,
placement gates that are REPORT-ONLY (gates.py), a part library of 17 families (capabilities/), materials with
de-lighting (matlight, matclaim), weathering as processes (scene/grounding.py), a render-and-judge loop
(visual_gate), a six-case behaviour benchmark, the Munshi Ghat place builder (place.py), stairs and wood.

What SceneAnything has that Hitch lacks, each with its evidence:
1. The acceptance rule (both display orders, identical-image controls, sign test at 0.05, no lost view group,
   early stopping). A single-order judge is exactly what the paper measured as biased (61 of 66 verdicts on
   identical renders). OSA's judge.py is 119 lines and Apache-2.0: port it.
2. Comparative scene checks: a candidate may not have more findings of a kind than its parent. Hitch's gates
   report; they must compare.
3. The level-of-detail rule by visibility and fit, with thresholds per family and a reason (OSA lod.py).
4. Bounded author tasks under a strong owner: the paper's open-weight authors reached 6 of 6 scenes under an
   Opus owner and 1 to 4 of 6 as owner. This is the shape that fits a local Qwen4: it can be the author; the
   owner wants the strongest model available (today GLM; later a bigger local one).
5. Lessons distilled per revision, accepted or not, classified per scene (adopted, adapted, to test, deferred,
   rejected). Hitch's part library is Lg; Le does not exist.
6. Two independent scale references; a camera QA gate before anything is built (horizon, reprojection of known
   straight structures, parallax, per-shot consistency).
7. Video: tracks across frames, 3D association of masks, motion fitting. Hitch's first scene is one photo.
8. The fixed camera model (exposure, white balance, bounded tone curve) held while lighting and materials are
   compared, fitted to class medians with a held-out view.
9. Costs written down per run (tokens, minutes) and a time budget per run.

What Hitch has that the paper does not claim: a single-photo entry, the part library as code that does the 3D
maths for the model (the model points, the code solves), weathering as grounding processes, the material claim
gates, and a local-first design. Code Vision Model says a coding agent can beat DROID-SLAM on camera trajectory
and MViDA on metric depth on small sets: the camera and depth stage of a SceneAnything-style run is within reach
of a local agent writing code, which is Hitch's own thesis.

## 7. Build order (each step killable in a day; superseded by docs/design/HITCH_HERMES_PLAN.md section 6)
1. Port OSA's judge.py into hitch.smith as the blind judge (both orders, controls, sign test, early stop) and run
   it on the house cards; compare its verdicts with the current single-order judge. One day, no model cost beyond
   the judge calls.
2. Make the gates comparative (findings by kind, candidate against parent; motion drop 0.005) on the existing
   build path. One day.
3. Run OSA's replay (`python examples/replay.py run-village`, recorded replies, 9 minutes on two cores) as the
   smoke of its pipeline on this box; then `osa <clip> --provider openai --base-url
   http://127.0.0.1:10100/inference/v1 --model <Qwen4 EQ2 id> --judge agent --max-revisions 2` on the Munshi Ghat
   clip: the first fully local reconstruction attempt, zero API cost. Measure minutes and tokens per step.
4. Add the LOD rule to the place builder (OSA lod.py) and the lessons file (one conditional statement per
   revision) to the smith run.
5. Only then the website copy: the "Why can't your agent already do this?" section now has measured numbers
   (direct agents LPIPS 0.66/0.69 against 0.51 with a harness, 30 scenes), and "coding agents are state-of-the-art
   CV models" is the published form of the seeing claim. Cite SceneAnything, Code Vision Model, No Blender Bench.

## 8. Open items
- SceneAnything's own release (harness, instructions verbatim, libraries, 100 scenes): watch for it; when it
  lands, prefer it to OSA for reproducing the paper, as OSA itself says.
- Both benchmark papers judge with models (GPT-6.3 Astra, Gemini 3.5 Flash), not humans; their test sets are
  small (9 to 98 videos a task). Cite them as such.
- Papers' text files: ~/.hermes/cache/scratch/papers/{2611.25340,no-blender-bench,code-vision}.txt (pruned in
  24 h; the PDFs are 16.7, 10.8 and 3.6 MB).
