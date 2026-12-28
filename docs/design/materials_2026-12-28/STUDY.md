# Materials from a photo: a study of Claude's blagent_matlab.py and blagent_see.py (28 Dec 2026)

Owner's order (28 Dec, 03:00): study in depth what Claude told us about PBR materials mapping, take it with a large
pinch of salt (it replicated one material from a random image, not the harness that makes materials), and add
INVESTIGATIVE steps to the cards, not absorbed steps. This document is the study; the card room M carries its
verdicts and the investigations with pass lines.

Sources, as received: `blagent_matlab.py` (587 lines, sha256 8cc67f89...) and `blagent_see.py` (276 lines, sha256
89a1cce1...), both copied byte for byte into this folder from ~/Downloads (Claude wrote "Both files are saved in
the blagent project": they were not in the repo). The lecture is Claude's transcript of 28 Dec: the four steps
(measure, judge, author, fit), the limits table, the "Not tested" line, the demo scene, the building blocks, the
39 of 40 cost remark. Line numbers below refer to these two files (S = see, M = matlab).

Everything under "Measured" was run here on this box (Blender 5.3.1 as the bpy module in the repo's venv, Cycles
CPU, 8 threads) with the two probes in this folder; their outputs are quoted verbatim. Nothing was absorbed.

## 0. Verdicts, one line each

1. The pipeline shape is right for the harness: pixels give numbers, a model answers only what pixels cannot, code
   compiles a graph, a render loop tunes numbers. The parts worth keeping as LIBRARY assets: BL_Layer (one blend
   group per file, five PBR channels, height in mm with a level), BL_Masks (edge and cavity attributes for any
   mesh), the quantile calibration that makes "coverage 0.3" cover 30 percent, the cost budget with shared fields.
2. The measurement fabricates three things, measured: elongation on any non-square quad (2 to 3.4x on a 2:1 quad),
   layers out of sensor noise (a one colour surface becomes 4 layers), and "light" out of real stains wider than a
   fifth of the patch (14 percent of a 60 px stain's darkness removed).
3. The fit cannot see placement by construction: a dark band moved from the top of the patch to the bottom scores
   loss 0.0000. Claude's "layers aren't placed where they were seen" is the metric, not a tuning matter.
4. Roughness, metalness and depth are the model's guesses with no feedback: converge() never touches rough, relief,
   thick or level (S 237 to 243). Claude says so; it is structural, not a next step.
5. The material model has four field kinds (noise, cells, rings, bricks) and no "attribute" kind, so the wood ring
   field (room B, W2) and the terrain attributes (C2, C3) cannot drive a material; a plank's material would re-noise
   instead of reading the grain the owner asked for on 27 Dec.
6. The spec carries no provenance: measured numbers (coverage, size, stretch, soft, colour) and guessed ones
   (substance, finish, relief, cause, base albedo, light, width in metres) sit in one flat dict. The harness rule is
   a tag on every number (measured, adopted, assumed, derived).
7. The model is asked for metres (width_m, S 135) which a model cannot know from pixels; the harness has the camera
   solve (gridcam.py, room/measure.py) for that.
8. "Low" (moss near the ground) is a fraction of each OBJECT's own bounding box (Generated coordinates, S 313 to
   314), so a sill is moss over its whole height; the waterline alone is in world metres (M 387 to 394).
9. Edge wear is one subdivision cell wide: 1.5 m at Subdivide 1 and 0.375 m at Subdivide 3 on a 3 m face (measured),
   so the band scales with the face, not with metres.
10. The sign convention of Edge Angle is right in 5.3 (measured: bl_edge 1.000 on convex edges, bl_cavity 0.982 on a
    concave one). The coverage calibration is right without a cause (33 percent for 30) and wrong with one (55 percent
    for 30 with cause low, bias 0.3).
11. Cost: one probe render of the fit loop is 0.07 to 0.08 s here (160 px, 8 samples, CPU); a whole converge (at
    most 186 renders) is about 15 s. Claude's 27 to 51 s on 2 cores is consistent. The fit is cheap; the model call
    and the author are the cost. The cost units (M 119) are not calibrated to seconds.
12. The VLM step, the local server and the connector were never run (Claude's own "Not tested"); the blockout work
    measured the small model naming kinds right on 1 of 18 noisy frames and 18 of 22 clean ones. Expect the same
    here until an agreement test says otherwise.

## 1. What the two files do, as read

### blagent_matlab.py (the first module, preset era)
- PRESETS (M 28 to 62): 18 named materials as units: colour pair, roughness, metal, a field (kind, size in m,
  detail, stretch), relief and thick in mm, level, coat, coverage, cause, bias, rvar, opacity, soft. LOCKED = the
  measured metals the fit leaves alone. schema() (M 67) is a JSON schema for grammar constrained output; validate()
  (M 82) a tiny checker returning fixable strings.
- compile_material() (M 289): one Principled BSDF, one Bump, Object coordinates warped by a noise (scale 6, amount
  0.12 x warp), one node group BL_Layer per layer stacking colour, roughness, metal, height, coat; then macro
  variation, micro bump, grain, per object vary (Object Info Random), an optional waterline in world z. The spec is
  stored on the material as JSON (mat["bl_spec"]) and nowhere else.
- quantiles() (M 242): renders each (kind, detail) field once on a 37.3 m plane at 128 px with one sample and no
  filter, so thresholds can be set by quantile: "coverage 0.3 really covers 30 percent" (true, see 3.D).
- _field() (M 168): noise, cells (Voronoi inverted), rings (distance to the local z axis plus noise), bricks
  ((x + y, z) on walls, (x, y) on floors, chosen per pixel by the normal).
- _render() (M 210): a throwaway scene, an orthographic plane under a WHITE world, Cycles 8 samples CPU, EXR, pixels
  back as linear RGB. The fit's eye.
- mask_group() (M 409): Subdivide Mesh, Edge Angle (signed) divided by the sharp angle and clamped, stored on POINT
  as bl_edge (convex) and bl_cavity (concave). add_masks() puts it on an object.
- analyze() (M 447): the older photo analyser (palette by k means on sqrt colour, period from a radial spectrum
  peak, stretch from the gradient tensor, grain direction); superseded by S.measure.
- fit() (M 489): scales unlocked albedos by one gain until the flat render's mean meets the target.
- water_material(), rock_set(), scatter_group() (M 508 to 580): hand written for the demo scene (ripples, icosphere
  stones, a GN scatter with many small few big sizes).

### blagent_see.py (the second module, "no presets")
- rectify() (S 35): a homography from the four corners to a 160 x 160 square, bilinear.
- delight() (S 59): sRGB to linear, divide by a Gaussian lowpass of luma with sigma = patch / 5 (32 px).
- measure() (S 85): k means on (luma, 2(R - G), 2(G - B)) lowpassed at 1 px, for k = 1..4; keep a layer only if
  the next k explains 28 percent more (S 93), never fewer than 2 (S 95); per layer: coverage, dark and light
  colours (35th and 65th luma quantiles), feature size and stretch from the autocorrelation's 0.4 crossing
  (S 74 to 83), softness from the border gradient (S 108), a height in the patch (S 109, unused by build).
- sheet() (S 115): the patch, then each mask highlighted in magenta, upscaled 2x: the one image the model sees.
- question() (S 125): per region, multiple choice only: substance (dielectric, metal, lighting_only), finish (5),
  relief (4), pattern (M.KINDS), cause (M.CAUSES); plus name, surface (wall or floor), width_m, base_albedo (5),
  light (4 tints). openai_llm() (S 146): an OpenAI compatible vision server with a json_schema response format.
- build() (S 161): deterministic: a gain from the base albedo and the light tint, colours from the measured dark
  and light, roughness from finish, relief and thickness from the relief class, coverage normalised over the kept
  layers, stretch put on the vertical axis for walls (z) or floors (y), size = size_frac x width_m / sqrt(stretch).
- stats() and loss() (S 195 to 208): five quantiles of each channel and of two channel differences, the log power
  in eight radial frequency bands, the log ratio of x to y gradient energy; loss = 4 x colour + 0.15 x spectrum +
  0.1 x anisotropy.
- converge() (S 219): coordinate search on brightness, contrast, size, stretch, R and B tint, coverage, softness and
  grain; factor 1.5 or 1 / 1.5, accepted if the loss falls by 0.002, three rounds, the step shrinking by ^0.55.
- run() (S 258): measure, sheet, ask (with the validator's errors fed back up to twice), build, converge, compile.

## 2. Claude's claims, and what the code and the probes say

| Claude's claim | Status | Evidence |
|---|---|---|
| "No preset library is involved" (see) | True for see.build; false for the system | build() uses the neutral presets dielectric and metal plus measured numbers; matlab's 18 named presets remain the first module's library and the only way it was tested |
| "Measure separates the moss streaks from the concrete" | Partly | k means on colour only: it separates what differs in colour; a stain and a shadow of the same colour are one layer; the anti aliased edges become layers of their own (2 colours gave 4 layers) |
| "It now generalizes for some surfaces" | Untested | three patches of one image, the author playing the model (Claude's own "Not tested") |
| "The mismatch score fell by about half or more" | Uninformative | the loss is blind to placement (6: 0.0000 for a moved band) and the anisotropy term is 0.1 of it; "direction carried over" comes from the measured initial stretch, not from the fit |
| "Each material took 27 to 51 seconds on 2 CPU cores" | Consistent | 0.07 to 0.08 s per render here on 8 threads; at most 186 renders per converge |
| "Both files are saved in the blagent project" | False | neither file was in the repo until this folder |
| "The wall material is at 39 of my 40 unit cost budget" | Units uncalibrated | cost() counts octaves (M 119), not seconds; see 7 |
| "Layers aren't placed where they were seen" | Structural | the metric has no placement term; no tuning of weights fixes it |
| "One photo can't determine roughness, metalness or depth" | True, and the fit never tries | converge moves no reflectance number |
| "A weak model will probably need saved recipes" | The honest crux | the demo scene was hand written; a recipe library is a preset library by another name |

## 3. Measured here (probe_see_math.py, probe_edge_angle.py; outputs verbatim)

### A. see.measure on synthetic ground truth (320 px images, known geometry)
```
== 1. square quad, ISOTROPIC blobs ==
  layer 0: coverage 0.391  stretch 1.00  size_frac 0.0938  soft 0.22  dark [0.405] light [0.431]
  layer 1: coverage 0.359  stretch 1.00  size_frac 0.0750  soft 0.23  dark [0.095] light [0.103]
  layer 2: coverage 0.129  stretch 1.00  size_frac 0.0187  soft 0.09  dark [0.096] light [0.21]
  layer 3: coverage 0.121  stretch 1.00  size_frac 0.0187  soft 0.08  dark [0.322] light [0.429]
== 2. the SAME world surface, quad 2:1 (image 320 x 160), rectified to a 160 square ==
  layer 0: coverage 0.364  stretch 0.29  size_frac 0.1403  soft 0.24
  layer 1: coverage 0.351  stretch 0.46  size_frac 0.1656  soft 0.29
  layer 2: coverage 0.184  stretch 0.50  size_frac 0.1326  soft 0.13
  layer 3: coverage 0.101  stretch 0.25  size_frac 0.0375  soft 0.11
== 3. square quad, vertical streaks (blobs stretched x4 along y) ==
  layer 0: coverage 0.889  stretch 0.33  size_frac 0.0974  soft 0.05
  layer 1: coverage 0.058  stretch 0.25  size_frac 0.0375  soft 0.05
  layer 2: coverage 0.054  stretch 0.44  size_frac 0.1125  soft 0.05
== 4. how many layers does the k rule pick? ==
  one colour + noise: inertia k=1..4 = 0.00007, 0.00002, 0.00001, 0.00001
     measure() kept 4 layers: 0.36, 0.35, 0.16, 0.14
  two colours: inertia k=1..4 = 0.02727, 0.00421, 0.00157, 0.00143
     measure() kept 3 layers: 0.50, 0.28, 0.23
  three colours: inertia k=1..4 = 0.03766, 0.00678, 0.00338, 0.00313
     measure() kept 4 layers: 0.52, 0.20, 0.16, 0.12
== 5. delight(): REAL dark stains of two widths, at the pipeline's 160 px scale ==
  lowpass sigma = 32 px of a 160 px patch; true albedo ratio stain/field = 0.50 for both
  60 px stain: before delight 0.469  after delight 0.534
  15 px stain: before delight 0.469  after delight 0.469
== 6. the fit's loss is blind to PLACEMENT ==
  loss(base, moved)    = 0.0000
  loss(base, shuffled) = 0.2822
  loss(base, base)     = 0.0000
```
Reading: (1) a two colour surface with soft 9 px blobs yields four layers, two of them the edge band (13 and 12
percent); build() would stack four noise fields for it. (2) The quad is forced to a square whatever its true
aspect; a 2:1 patch fabricates a 2 to 3.4x elongation and build() would stretch the material on a surface that has
none. Only width_m is asked (S 135), never height. (3) Direction is right (stretch below 1 means vertical), the
magnitude saturates at 3 for a true 4. (4) The 0.72 rule follows the noise, not the material: a one colour surface
with 5 percent sensor noise is four layers; the coverages of true layers are distorted (70 / 20 / 10 became
52 / 20 / 16 / 12). (5) Albedo marks wider than about a fifth of the patch are divided out as light. (6) The loss is
exactly blind to where anything is.

### B. matlab in Blender 5.3.1 (probe_edge_angle.py)
```
== A. the sign of Edge Angle through Claude's group ==
  cube, Subdivide 1: bl_edge on the edges  max 1.000  mean 1.000;  inside the faces max 0.000
                    bl_cavity on the edges max 0.000;  inside the faces max -0.000
  concave floor/wall edge, Subdivide 1: bl_edge max 0.000;  bl_cavity max 0.982
== B. the width of the wear band in METRES on the 3 m cube ==
  Subdivide 1: cell 1.500 m; bl_edge > 0.05 only at [0.0] m from the edge (band width = one cell); max bl_edge 1.000
  Subdivide 3: cell 0.375 m; bl_edge > 0.05 only at [0.0] m from the edge (band width = one cell); max bl_edge 1.000
== C. the cost of the fit loop's ONE render ==
  compile_material (two quantile probe renders included): 0.02 s; cost 18 of 40
  render 1: 0.08 s; render 2: 0.08 s; render 3: 0.08 s
== D. coverage is calibrated on the field alone; a cause with a bias moves it ==
  red pixels: cause none 33% (asked 30%);  cause low, bias 0 33%;  cause low, bias 0.3 55%;  cause up, bias 0.3 33%
```
Reading: A, the signs are right (keep). B, the attribute is 1 on the edge line and 0 one cell in, so the wear band
is the subdivision cell: on the harness's walls (3 m) it is 37 cm at level 3; on a 20 cm plank 2.5 cm. A band in
metres needs a distance to the edge in metres (the adaptive grid of C4 or a metres sized subdivision), not a level.
C, the fit is cheap here; the probe renders too. D, the quantile idea works (33 for 30), and a cause shift breaks
the meaning of coverage (55 for 30): the fit then tunes coverage against a wrong target.

## 4. What this means for the harness (the owner's doctrine, not Claude's)

1. Data, not engine: a material must be a CLAIM (a spec with a provenance tag per number: measured, adopted,
   assumed, derived) and its compiler a LIBRARY PART with a signature and tests, like gn_terrain in room C2. The
   spec is re-derived from the files at every build; today it lives only on the material datablock (M 404).
2. Attributes first: the house already carries the wood's ring and grain attributes (B, W2, W2b), the terrain's
   mask, curvature, height, slope and wild (C2, C3). The field kinds need an "attribute" source so a plank's colour
   and roughness READ its grain and a damage rule (D) reads the same numbers; a material that re-noises ignores
   the mathematics the owner asked for.
3. Placement in world terms: "low" must be a height in metres above the ground (the waterline already is), "edge"
   a distance in metres, "under a ledge" a relation to a part (streaks start at the ledge: a named anchor from
   the claims). The layer model needs a placement field that the photo measurement can fill (the unused
   height_in_patch, S 109, is a start) and the loss must be able to see it (6).
4. The judgement stays small and multiple choice, but every field gets a SOURCE: metres from the camera solve,
   wood from the attributes, substance and finish from the model with a measured agreement, cause from the
   model with the harness's relations as the vocabulary. Fields with no reliable source are labelled assumed.
5. Patterns as operators in code, not examples: planks, shingles, seams, tiles with metre sizes and a joint width
   (Claude's own first limit), each a field kind with a test, never a preset.

## 5. Open questions the study could not settle (each is an investigation on the card)

- How reliable is the local vision model on the sheet (substance, finish, cause) against the owner's labels?
- Can a two light fit (white world and a sun, or two views) recover roughness within 0.1 on known samples?
  — ANSWERED (I9, this folder's I8_I9.md, src/blagent/smith/matlight.py and
  tests/smith/fixtures/matlight_i9.json): YES, with room — the worst dielectric roughness error is
  0.004 (the bar 0.1), the worst metal metalness error 0.03, error bars from the seed spread and
  the loss plateau. The white world alone cannot separate metalness for a bright albedo (gold's
  albedo is as bright as its F); the sun does, and its highlight is a NEEDLE in roughness that
  only a golden-section scan at each metal extreme finds. Reflectance is now refused as a silent
  default in every claim.
- What loss sees placement and scale without a pixel aligned reference (the photo is not the
  render's camera)? — PARTLY ANSWERED (I8, I8_I9.md): placement is expressed in world metres and
  relations in the claim itself (cause metres, named anchors, from_patch with the camera solve),
  so the render honours the photo's bands directly; the loss question (scoring an unaligned photo
  against a render) remains open.
- Does the quantile calibration hold for bricks (the 37.3 m probe samples a course at 3.4 px)?
- Cost in seconds per unit at the harness's camera, CPU against GPU. — ANSWERED (I10, this folder's
  I10_I11.md and probe_cost_seconds.py): CPU R2 0.99, 0.15 s a unit, the whole 40-unit budget 8.3 s
  a 1080p frame; GPU the units do NOT predict (R2 0.56) — the layer count does (R2 0.89), 0.82 s a
  frame either way. The budget is a hundredth of the cycle's 90 s on GPU, a tenth on CPU.
- Can the layer model express the eight surfaces of the reference house (plaster, timber, shingles,
  stone, moss, deck, terrain, water) within 40 units, or which operators does it lack? — ANSWERED
  (I11): it lacked the lattice operator; the 'planks' field kind now exists (metre sizes and joint
  widths as claims, never presets), and all eight surfaces are claims within 40 units (10 to 19).

## 6. Files
- blagent_matlab.py, blagent_see.py: as received (sha256 in section 0).
- probe_see_math.py: the pure math half, no Blender (a stub bpy), six checks, images in probe_out/.
- probe_edge_angle.py: the Blender half through the bpy module: signs, band width, render cost, coverage with a cause.
