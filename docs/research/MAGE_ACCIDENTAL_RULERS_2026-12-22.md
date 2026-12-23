# MAGA (MAGE): accidental-rulers metric scale, reverse-engineered for integration
arXiv:2612.17342, 10 Dec 2026, Google DeepMind + Cornell. Code not yet public.
Read 3x (main text + full appendix) by Hermes 22 Dec, before integrating.

## The one-sentence mechanism
An agentic pipeline turns in-the-wild images/video into METRIC depth labels
without LiDAR, by using objects already in frame whose real-world sizes are
standardized or documented ("accidental rulers": a manhole cover, a switch
plate, a car model, a person's height), then MAP-estimates one global
log-scale theta = log(s) that reconciles every ruler's observed relative
size y_i (from a frozen relative-depth model) with its Internet-retrieved
size distribution q_i(x_i).

## The math (this is the part we can build TODAY, no code needed)
- Relative depth model (VGGT-Omega + MoGe-3 refinement + Depth Anything 3
  intrinsics, all frozen) gives 3D points up to one unknown scale s.
- Each ruler: log x_i = theta + log y_i.
- q_i is one of three families, picked by a VLM per object:
  1. known size: narrow Student-t in log-space, location-scale
     lst(log L_i, lambda0^2, nu0); multiple model variants -> equal-weight mixture.
  2. known distribution (e.g. adult height): log-normal N(log L_i, sigma_i^2).
  3. sample-based: reverse image search (up to 20 URLs, VLM-verified sizes),
     Student-t posterior predictive from M_i samples:
     mu_i = mean(log L), nu_i = M_i - 1,
     lambda_i^2 = (M_i+1)/(M_i(M_i-1)) * sum((log L_j - mu_i)^2).
- Posterior p(theta | Y) = p0(theta) * prod_i q_i(theta + log y_i) / Z,
  uniform prior p0.
- Measurement noise folded in in quadrature:
  - 0.08 log-noise (known-size case: lambda0 = 0.08, nu0 = 4).
  - endpoint localization: error sqrt(2)*sigma_px / length_px, sigma_px = 1px.
- Solve: RANSAC over per-ruler scale proposals c_i = log L_i - log y_i
  (inlier = within scale ratio 1.1, tolerance widened in quadrature by
  2x the endpoint term; ties broken by smaller residual; refine on inliers;
  fewer than 4 measurements -> keep all; video: same-dimension repeats are
  geometric-meaned into one y-bar per track, so repeats don't multiply
  evidence). No closed form: grid of 6001 points, theta in [-3, 3] log,
  golden-section refine + gradient search from other promising grid points,
  keep highest likelihood. s* = exp(theta*).
- Quality gate: posterior VARIANCE of log s. Dataset = 100K lowest-variance
  frames out of 461K labeled out of 2.3M candidate clips.
  Median posterior std 1.62%, max 2.02% in the kept set.

## The pipeline stages (agent side; each is a discrete VLM/tool call)
1. VLM proposes object categories that could be rulers (needs a fully
   visible, unoccluded dimension + a retrievable size distribution).
   Deformables (pillows, bags, clothing, plants) excluded.
2. SAM3 per category -> masks/bboxes/confidence.
   Per-instance VLM verify (tight-box overlay, name + description +
   "does a measurable dimension exist"). Dedup: keep in SAM3 confidence
   order, drop a mask with IoU >= 0.8 vs an already-kept one.
3. Video: RoMaV2 dense correspondences per frame pair; warp masks
   both ways, keep pixels where both directions agree within 1px; IoU
   with target-frame instances; Hungarian 1:1 matching, discard IoU < 0.3;
   group into tracks.
4. Endpoint labeling: Harris corners on mask boundary -> snap to
   contour -> dedup close corners (keep higher score) -> fill gaps
   uniform, max 64 candidates per object, moved to nearest valid-depth
   pixel within 5px inside mask. VLM picks TWO of the numbered indices
   per dimension (height/width/length) or declines. (They explicitly
   do NOT ask for raw coordinates: VLM tokenization makes fine spatial
   precision unreliable; a selection task from ~64 numbered points
   works.)
5. Verification loop (up to 5 reselections per dimension, failures
   return the reason to the VLM):
   - segment fully visible, measures the intended dimension;
   - endpoints > 5px from image border;
   - 3D full-extent check: unproject mask eroded 3px; for each point P,
     -0.15y <= (P - Ystart).(u) <= 1.15y where y = |Yend - Ystart|,
     u = (Yend - Ystart)/y;
   - multi-view: front/side/oblique renders of the point cloud with the
     segment; endpoints must sit on object boundary;
   - dimensions of one object must be mutually orthogonal in 3D,
     within 25 deg of 90; conflicts resolved by VLM when ambiguous.
6. Retrieval: for video, one retrieval per track at the clearest/largest
   observation (log(1+mask pixels) and log(1+Laplacian variance),
   rescaled to [0,1], averaged, must not touch border).
   VLM classifies family (1/2/3) and gets parameters, with Google
   Search + prior knowledge. Sample-based: reverse image search, up to 20
   URLs, each VLM-verified (comparable object + a STATED physical size +
   source URL; otherwise no sample); need >= 2 samples per dimension
   before fitting a Student-t.
7. MAP + RANSAC + grid/golden-section as above.
8. Cost/perf (median on H100, excluding Gemini calls): 11s per image
   (mean 32s). Stages: identify 2s (incl SAM3), measure 6s, retrieve
   0.6s, fit scale 0.3s. 74 VLM calls/image average (104 on accepted),
   0.30M in / 0.11M out tokens, 2.2 web searches -> ~$1.44/image at
   Gemini 3.5 Flash list price (1.5/9.0 per M in/out, no cache hits).
   One-time labeling cost; the distilled model MAGE then runs without
   agents.
9. Model they train (MAGE): MoGe-3 ViT-L; copy the DINOv2 backbone into
   a separate SCALE branch; freeze the original geometry branch +
   refinement + scale head (frozen head still backprops into the
   trained backbone). Weighted L2 in log-scale, stop-gradient weights
   w_i = w_min + (1-w_min) exp(- (log s_i - log s_i*)^2 / (2 tau^2)),
   w_min=0.32, tau=0.22 (dampens outlier influence). 1 node 8x B40,
   batch 192, 1700 steps, LR 1.12e-6 with warmup 95 / flat to 550 /
   cosine to 2% over 1075, plateau 75. LoRA rank 96 is on par with
   full fine-tune (38M params = 6% of total) - important: we can
   afford to train this.
   Results: 10.88% AbsRel avg across 7 datasets vs MoGe-3 14.70
   (24.2% better than SOTA, 26.0% better than MoGe-3).

## Numbers that matter for a decision
- 2.3M clips -> 460,930 labeled -> 100K kept (variance-filtered).
- 393,344 rulers across 3,487 categories; median length 0.36m; 98%
  in [5.7cm, 4.43m].
- Agent pipeline itself: 6.60% AbsRel on 7.1% accepted monocular
  (291/4108), 6.03% on 18% accepted video (20/111). Unconditional
  (fallback MoGe-2/DA3): 13.93% / 8.67%.
- Ablations (139-image common accepted set, all five variants):
  direct endpoint coords 6.78, no verification 7.16, average instead
  of MAP 6.96, no RANSAC 7.01, full 6.73 AbsRel. Verification is the
  big one for acceptance: 291 vs 854 (20.8%) without it - it's what
  keeps the filter strict.
- Base-model sensitivity: pipeline is portable; GPT-6 Astra (stronger)
  gives 5.12% on 40-image common set but accepts only 1.6% (67 images)
  vs Gemini 3.5 Flash's 7.1% (291). Stronger VLM = more selective AND
  more accurate; the advantage of a dedicated pipeline over a general
  harness (Codex + Gemini) shrinks as the base VLM gets better
  (16.05 -> 6.14 for Gemini, 5.89 -> 5.12 for GPT-6 Astra).
- Failure mode (their own example): all rulers systematically wrong in
  the same direction (retrieved the SMALLEST standard size of a sign
  class that was actually the largest in the image) -> RANSAC keeps
  all inliers because they agree -> scale 14% too small -> 15% AbsRel.
  A consistent-but-wrong size source is the hard case; a diverse,
  checked size source (multiple independent URLs per object, not just
  one canonical listing) is the mitigation.
- Acceptance rate is low BY DESIGN (filter, not regressor). 7.1%
  monocular / 18% video. Most scenes simply lack enough rulers.
- MAGE predictions are per-frame, no cross-frame consistency;
  applications section shows object insertion at estimated size,
  composing objects from different images/scenes, consistency of the
  same object across viewpoints (car ~1.37-1.42m stable), and the
  ambiguous-size case (few size cues) where MoGe-3 is off by 70-110%
  and MAGE recovers.

## What we already have that the pipeline plugs into
src/blagent/eye/ is OUR side of "relative geometry -> a digest the LLM
can read without a screenshot":
- digest.py: one line per object in camera-frame order, all numbers
  UNITS-ANCHED (lens_mm, sensor_mm, res), camera-frame math, bbox
  corners projected - this is structurally the same class of artifact
  their VLM consumes as "relative sizes y_i", but for OUR scene
  instead of an in-the-wild video.
- archetype.py: signature(nv/ne/nf/aspect/modifiers/material) -> family
  (bolt/fin/plate/frame/post/cylinder/body/block). This is our
  analog of "which of the three distribution families does this object
  fall into" - the classification step. It already encodes the
  owner-vocabulary mapping (their "known distribution" / "sample-based"
  split maps cleanly onto our archetype families + a size-distribution
  table).
So we don't need to build their geometry branch (VGGT-Omega, MoGe-3,
CropFormer, RoMaV2, SAM3) - we have exact object dimensions in model
space. What we DO need, and it's small and buildable today:
  1. A size-distribution table for our archetype families (the "prior
     knowledge" they feed the VLM), e.g. bolt M6 head dia 10mm
     +-0.5, DIN 49075 switch insert 50mm, ISO A4 sheet 210x297,
     adult height 161.3+-7.6cm (their own number), license plate 500mm,
     wooden pallet 1200mm, etc.
  2. A MAP-scale solver: take N (y_i, q_i) pairs, fold in 0.08 +
     endpoint noise, RANSAC over proposals c_i = logL_i - logy_i
     (inlier ratio 1.1, ties by residual, refine; <4 measurements =
     keep all), grid 6001 points over [-3,3] + golden-section,
     posterior variance as the quality gate. ~100 lines of pure math,
     zero GPU, zero VLM - the "accidental ruler" step itself.
  3. A way to turn a real captured video into relative 3D we can feed
     (this is the only piece that needs a relative-depth model -
     Depth Anything 3 or MoGe-2/3, both open-weights, run once at
     ingest time, result cached; NOT our hot path).
  4. Distillation, if we ever need MAGE-speed (one forward pass,
     no agent) - but we do NOT need this yet: our scale is used for
     verification and narration, not 60fps inference. LoRA rank 96
     (~6% of params, 8x B40 for 1700 steps = ~hours) is very
     affordable when the time comes, and the paper explicitly says
     open-weight VLMs can run the labeling agent without API cost.

## What we should NOT take (and why)
- The video-association / RoMaV2 / SAM3 / CropFormer / Hungarian
  matching machinery: built for label-at-scale of 2.3M internet
  clips. We are not doing dataset curation of in-the-wild video; we
  are ingesting user-shoved video to BUILD a scene. We need relative
  geometry (off-the-shelf, cached) + our own exact model dimensions +
  the scale-fit math.
- The VLM-identification stage itself, verbatim: our objects are
  KNOWN (we built them or imported a library asset with a manifest).
  We don't need a VLM to guess "is this a dishwasher" - we already
  know it's a dishwasher part from the .eido narration. The VLM is
  only needed for the user-shove-in case: "here's a video of my
  workshop, build the scene" - that's the later tier, not the
  integration-blocking one today.
- Their dataset curation (RulerDepth-100K) as a TRAINING dependency:
  we don't train a depth model; we verify and narrate. If we ever
  distill, LoRA on our own labeled cases beats fine-tuning on their
  100K (different domain: our scenes, their internet videos).

## The "user shoves video/image" path, in our terms
Owner: "people will shove all types of video and all or image so this
part is needed."
The pipeline, specialized to us:
  ingest (video or image)
   -> off-the-shelf relative depth + intrinsics (DA3/MoGe, cached;
      not our hot path)
   -> OUR object catalog (from the .eido narration or an imported
      library asset's manifest) says which objects SHOULD be in frame
      and their exact metric dimensions (L_i, known-size family,
      tight Student-t: this is strictly BETTER than the paper's VLM
      retrieval for any object we already narrate - no retrieval
      error, no RANSAC-vs-wrong-size failure mode)
   -> per-object: pick 1-3 fully-visible dimensions, unproject
      endpoints from the relative depth (their numbered-candidate
      selection trick, minus the VLM-guessing: our catalog tells us
      which dimension, so endpoint selection is a constrained argmax
      over the contour, not an open-ended VLM call)
   -> fold in 0.08 + endpoint noise, RANSAC, grid+golden-section,
      posterior variance
   -> s* : the whole relative scene is now metric
   -> every narration line, every gate, every digest number is
      now in METERS, not "relative units" - and a new gate becomes
      possible: "does this captured video, scaled by s*, match the
      .blend I just built?" - which is exactly the verification the
      refine loop wants, but against a real camera instead of a
      render.
  Fallback if a frame has < 4 ruler measurements (their own rule):
  don't fake a scale; report "insightful rulers: N < 4, scale
  untrusted" and keep the relative scene flagged, not silently
  rescaled. This matches our gate philosophy (a FAIL with a number,
  not a green pass over a guess).

## Open items / what to check when the code drops
- Exact SAM3 / MoGe-3 / VGGT-Omega checkpoint licenses (some are
  research-only; MoGe-2/3 are Apache-2.0 from the MoGe lineage -
  verify per checkpoint).
- Whether their 6001-point grid [-3,3] (s in [0.001,1000]) is right
  for our scene scale range (it is - our scenes are cm-to-meter).
- Their failure case (retrieved smallest standard size, all rulers
  agree, scale 14% low) - our mitigation is the catalog, but for the
  pure user-shove case we'd want multi-source size retrieval + a
  per-ruler "retrieved size agrees with the scene's other rulers
  within 1.1x scale ratio OR flag it" check, i.e. the RANSAC inlier
  tolerance already IS that check, it just needs enough rulers to
  disagree with a wrong one.
- Distillation trigger: only if we need >1 scale-estimation per
  second on a user's own GPU; not a blocker for the narration/verify
  loop.

## Bottom line
The whole load-bearing piece we can build WITHOUT their code, in a
couple of hours, is the size-distribution table + the MAP/RANSAC/
grid scale solver + the "insightful rulers >= 4 else flag" gate.
Everything else (relative depth, SAM3, association) is either
off-the-shelf open models run once at ingest, or unnecessary because
we already know our own objects' true sizes - which is the
structurally different, stronger position we're in versus them:
their rulers are RETRIEVED, ours are NARRATED.
