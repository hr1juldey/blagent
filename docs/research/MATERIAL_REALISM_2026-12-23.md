# Material realism for the stairwell: mechanisms, judge, plan

Date: 2026-12-23. Status: research only, nothing implemented.
Base paper: Yuan et al., "ShaderAgent: Self-Evolving Agentic Procedural Material
Generation", SIGGRAPH Asia 2026, 12 pp. Local copy: `~/Downloads/3829340.3842164.pdf`.
Target: Cycles CPU, Blender 5.3, AgX, geometry already built through sand3d.

## 0. How to read this

1. One idea per line. Numbers first, prose last.
2. Confidence tags. **High** = read in the source this pass.
   **Medium** = secondary source, or another domain. **Low** = inference, or not verified.
3. Values marked *proposed* are starting numbers. Calibrate on the photo crops.
4. Evidence budget: 6 web searches (all `web_search_prime`). 22 pages attempted, 11 read.

## 1. The question, and the short answer

**Question.** Which minimal set of node-level mechanisms on the Principled BSDF makes an
agent-authored procedural material read as a photograph of a real worn surface, and how
does an agent get there without a human shader artist?

**Short answer: 8 mechanisms. Each one is a node group in section 6.**

1. **Bounded colour.** Base colour stays inside the photo's measured range. No pure black, no pure white.
2. **Three scales.** Variation at metre, centimetre, millimetre, in metric coordinates.
3. **Roughness follows the wear.** Roughness is computed from the same masks as colour. Never its own noise.
4. **Edge wear.** Convex edges, broken by noise, reveal the layer beneath (primer, bare metal, lighter plastic).
5. **Directional dirt.** Crevice dirt from curvature. Dust on up-facing normals. Streaks run downward from fixings.
6. **Micro-bump only.** Bump for sub-millimetre relief. Anything that shows in the silhouette is geometry.
7. **The photo's light.** One window, one bulb, no HDRI. AgX, Look None. Exposure set from the photo histogram.
8. **Judge by numbers.** Pixel metrics against photo crops decide pass or fail. One VLM look, after the numbers.

## 2. What ShaderAgent does (paper, cited by section and page)

### 2.1 Material representation (section 3.3, p. 4-5)

1. A "material program" is a shader graph written in a small DSL.
2. DSL lines: `node <id> <NodeType>`, `prop key=value`, `in name=default`, `link src.out -> dst.in`.
3. Parsed into a typed graph G = (V, E, Theta): nodes, links, exposed parameters.
4. The DSL is an "operational interface", not a new material format. Blender's node graph stays the truth.
5. Programs are 19.0x shorter than the equivalent Blender Python.
6. Every prompt carries a curated node-signature list with exact socket names. This stops API hallucination.

### 2.2 Generation loop (section 3.1, Figure 2, p. 4)

1. **Enhancer.** Turns text or image into a description, a reference crop box, an optional raster texture.
2. **Designer** (VLM). Writes the DSL program.
3. **Validate.** Two stages (3.3.1). Graph checks first, then run inside Blender. "No exception" counts as pass.
4. **Repairman** (LLM). Gets the program plus one merged error report. Patches only the bad nodes (3.3.2).
5. **Inspector** (VLM). Picks at most K appearance-critical parameters to tune (3.4).
6. **Tune.** Stochastic hill climbing, K_in = 50 candidates per round, ranked by the Material Scorer.
7. **Critic** (VLM). Compares pre-tuned and tuned renders to the reference. Passes, or sends text feedback.
8. Feedback triggers a full DSL rewrite. Repeats up to K_out rounds.

### 2.3 Critic signals (sections 3.4 and 4, p. 5-6)

1. **Renders.** A tiled plane, a bright-lit sphere, a dark-lit sphere. Three images per candidate.
2. **Inner judge.** Material Scorer: a LoRA-tuned Qwen3-VL-Reranker-8B. One scalar score. About 4.4 candidates/s.
3. **Outer judge.** Critic VLM. Scores both render sets against the reference. Writes free-form feedback.
4. **Reported metrics** (Table 1): executable rate, held-out VLM score 0-10, human preference %, scorer value.
5. **Scorer check** (Table 3): pairwise accuracy, NDCG, forced-choice accuracy against human ratings.

### 2.4 Self-evolution: what evolves, from what feedback

1. **Parameters evolve.** Log-uniform multipliers 0.1x to 10x for scales. HSV steps for colours. Flips for booleans.
2. Worse candidates are kept with probability 0.05. Best-so-far is always kept.
3. **Graph structure evolves.** Critic text causes a full rewrite by the Designer.
4. **Tuning focus evolves.** The Inspector re-selects which parameters matter each round.
5. **The models do not evolve at run time.** The scorer is trained offline: 57,826 synthetic and 1,007 human-curated lists.

### 2.5 Results and limits (Tables 1-3, p. 7-8; section 5.4)

1. 45 reference images. Output: 100% executable graphs. Baselines: 77.8% to 100%.
2. Human preference 37.8% vs 21.1% for the best baseline. VLM score 5.33 vs 5.11.
3. About 19 VLM calls per material. BlenderAlchemy needs 60-130.
4. Ablation (Table 2). Remove the Critic: 3.79 drops to 3.29. Remove tuning: 3.40. Remove Inspector: 3.70.
5. It admits four failures (Figure 4): prior-biased structure, illumination-material ambiguity, look that depends on semantics, fibre geometry.
6. Not in the main text: GPU hours, the main-table model name, the K_out default. They sit in the supplement.
7. Scene use (5.3.1) is manual: an imagined image per object, then a person attaches the shaders.

### 2.6 For the blender agent

**Adopt directly**

1. A typed, declarative material program, validated before it touches Blender. Ours: profile JSON plus a node-group manifest.
2. One merged error report per attempt. Patch only what failed.
3. Canonical renders for judging, with a bounding box per crop.
4. Typed perturbation kernels with a kept best-so-far.
5. Cheap inner judge. Expensive semantic judge only at the end.

**Replace**

1. Frontier Designer VLM -> curated node-group library plus profile JSON. The local model only fills values inside allowed ranges.
2. Learned Material Scorer -> pixel metrics against the owner's photo crops. numpy only, no model.
3. Critic VLM rewrite -> a fixed failure-to-change table (section 8, T10). One local VLM look may veto.
4. Bright and dark spheres -> renders under the scene's own window and bulb.

**Skip**

1. Emission, subsurface, transmission, anisotropy. Not in this stairwell (see Q4).
2. Scorer training, reference synthesis, raster texture synthesis, part-level painting.

## 3. Findings

Source keys [P] [B1]-[B6] [W1]-[W6] [R] resolve to URLs in section 10.

| Sub | Claim | Source | Conf. |
|---|---|---|---|
| a | Non-metal albedo should sit about sRGB 40 to 235 (linear 0.021 to 0.831). Pure black and pure white are not real surfaces. | [W5]. Linear values computed here. | Medium: secondary source. Check on photo crops. |
| a | sRGB 128 mid grey is only 0.216 linear. A "grey cement" base colour is nearer 0.2 to 0.35 linear than 0.5. | sRGB formula, computed here. Cement range is *proposed*. | Medium |
| a | Untuned single-shot VLM shaders looked "coarse with mismatched roughness, scale, or color balance". | Paper 5.1.4, p. 7 | High |
| b | Natural images carry power-law scaling at many scales. They are multifractal, not one fractal. | [W3], Introduction | High for the statistic |
| b | One Noise Texture node has one characteristic scale. Its octaves step by lacunarity 2.0 (default). | [R], `noise_texture` signature, line 5995 | High |
| b | So one noise per material puts detail energy in one band. That is why it reads as a game. | Inference from the two rows above. Test with `band_std`. | Low: inference |
| c | Roughness is the top appearance parameter. Hard negatives were built from roughness, gloss, bump strength, noise scale. | Paper 4.1.2, p. 6 | High |
| c | Removing parameter tuning drops the VLM score 3.79 to 3.40 and the scorer 0.196 to 0.143. | Paper Table 2, 5.2.1, p. 7 | High |
| c | Abrasion raises surface roughness and lowers gloss (measured: Ra up, gloss down after brushing). | [W4] | Medium: other material. Trend only. |
| d | Geometry node Pointiness (Cycles only): convex lighter, concave darker. Manual names "dirt maps and wear-off effects". It is per vertex. | [B2] | High |
| d | Bevel node "may slow down renders by 20%". AO node is "expensive" in Cycles. Manual suggests Pointiness or baked AO. | [B3], [B4] | High |
| d | So on CPU Cycles: Pointiness or baked AO for masks. Bevel node only on small objects, or bake it. | Advice from the two rows above. | Medium |
| e | Dust mass depends on tilt: "clear relationship". 181 mg/m2 cut peak power by almost 4%. About 710 mg/m2 after more than a year. | [W1], abstract and results | High |
| e | Dust density is highest on horizontal surfaces and falls as tilt increases. | [W2] (snippet only) | Medium |
| e | The Principled sheen layer exists "to add fuzz or dust". | [B1], Layers | High |
| e | Gravity streaks run downward from fixings and rims. | No source read this pass. | Low: inference |
| f | Bump and Bevel shading "does not modify the actual geometry". Silhouette, shadow, parallax need real geometry. | [B3] | High |
| g | AgX: 16.5 stops, "desaturates highly exposed colors to mimic film's natural response". | [B5] | High |
| g | AgX sends bright colours to white, "similar to real cameras". It replaced Filmic as default in 4.0. | [B6] | High |
| g | Khronos PBR Neutral targets product photography, "well-exposed" scenes. A stairwell is not that. | [B5] | High for the quote. Medium for the advice. |
| g | Lighting and material confound each other. The paper's failure (b): "illumination-material ambiguity". | Paper 5.4, Figure 4, p. 8 | High |
| g | ShaderAgent judges on a plane and two spheres, never inside the target scene's lighting. | Paper 3.4, p. 5; section 4, p. 6 | High |
| g | A studio HDRI reads as "Unreal": a uniform bright surround removes the one-window gradient. | Inference. No source read. | Low |
| h | Dorsey et al. 1999 simulated weathered stone. Later work calls it slow and not directable. Curvature drives concave weathering. | [W6] (search 4). Full texts not read. | Low for details. High that they exist. |
| i | The snippet below runs under numpy and Pillow (smoke-tested this pass). | This pass. Thresholds are *proposed*. | High that it runs |

### 3.1 The photo as evidence: measure a crop (no LLM needed)

1. The photo gives lit values, not albedo. Match the render to the photo. Albedo is whatever achieves that inside row 1's bounds.
2. Values are display-referred (sRGB, 0 to 1). Photo and render must both be in this space.
3. Crop inside the image. Pillow pads anything outside with black and skews p5.
4. `band_std` is the detail energy at 2, 16, 128 pixels. Convert pixels to millimetres with the crop's scale.

```python
# measure.py  (numpy + Pillow only). Usage: python measure.py photo.jpg x0 y0 x1 y1
import sys, numpy as np
from PIL import Image

def box(a, k):                                   # k x k block mean
    h, w = a.shape; h2, w2 = h // k * k, w // k * k
    return a[:h2, :w2].reshape(h2 // k, k, w2 // k, k).mean((1, 3))

def band_std(lum, k):                            # detail energy at scale k pixels
    h, w = lum.shape; h2, w2 = h // k * k, w // k * k
    up = np.repeat(np.repeat(box(lum, k), k, 0), k, 1)
    return float((lum[:h2, :w2] - up).std())

def stats(path, crop=None):
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    a = np.asarray(im).astype(np.float32) / 255  # sRGB display values
    lum = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)     # HSV saturation
    p5, p50, p95 = np.percentile(lum, [5, 50, 95])
    return dict(size=im.size, lum_p5=round(float(p5), 3), lum_p50=round(float(p50), 3),
                lum_p95=round(float(p95), 3), mean_sat=round(float(sat.mean()), 3),
                hi_frac=round(float((lum > 0.95).mean()), 4),      # near-white fraction
                lo_frac=round(float((lum < 0.05).mean()), 4),      # near-black fraction
                rgb_p5=np.percentile(a.reshape(-1, 3), 5, 0).astype(float).round(3).tolist(),
                rgb_p95=np.percentile(a.reshape(-1, 3), 95, 0).astype(float).round(3).tolist(),
                band_std={k: round(band_std(lum, k), 4) for k in (2, 16, 128)})

if __name__ == "__main__":
    print(stats(sys.argv[1], tuple(map(int, sys.argv[2:6])) or None))
```

## 4. The Unreal-tell checklist

Each line: the tell, then the test. "Pixel" = a number from section 3.1. "Graph" = node-graph inspection.

1. Pure black or pure white in base colour. Graph: any colour or value node feeding Base Color below 0.02 or above 0.9 linear. Pixel: `lo_frac` or `hi_frac` above 0.005 on a wall crop.
2. One noise scale. Graph: fewer than 3 distinct scales feeding colour or roughness, or a span under 100x. Pixel: `band_std` at any scale off the photo by more than 2x.
3. Roughness unlinked or on its own noise. Graph: Roughness socket unlinked, or its upstream branch shares no node with the wear mask.
4. Uniform dirt. Graph: no Pointiness or AO upstream of the dirt mix. Pixel: `band_std[16]` below half the photo's.
5. Dust everywhere. Graph: no world-normal Z term upstream of the dust mix.
6. Clean edges. Graph: no edge-wear layer driven by Pointiness or Bevel, broken by noise.
7. Same gloss on everything. Graph: Roughness default 0.5 left in place on more than one material. Pixel: `hi_frac` per crop differs from the photo by over 0.005.
8. Studio HDRI world. Graph: World has an Environment Texture, or strength above 0.3 on a flat colour. Pixel: wall crop `lum_p95 - lum_p5` under half the photo's.
9. Wrong view transform. Graph: `view_transform` not `AgX`, or Look not `None` (avoid Punchy). Pixel: `hi_frac` above 0.005 with saturated colours near the bulb.
10. Bump doing geometry's job. Graph: Bump Distance above 0.002 m (2 mm). Anything bigger must be mesh.
11. Over-saturated. Pixel: `mean_sat` above the photo crop's by more than 0.05.
12. Wrong exposure. Pixel: `lum_p50` of a wall crop off the photo's by more than 0.08.
13. Visible tiling. Graph: noise in Object or Generated coordinates with no Random per Island offset. Pixel: autocorrelation peak at the tile period.

## 5. The ageing-profile spec

### 5.1 Common fields (every family). All values 0.0 to 1.0 unless noted.

| Field | Range | Drives |
|---|---|---|
| `family` | one of the 8 keys in 5.2 | which extra fields and node recipe apply |
| `age_years` | 0 to 60 | floor on every wear value below |
| `sun` | 0.0 to 1.0 | fade, chalking, roughness rise on glossy surfaces |
| `rain` | 0.0 to 1.0 | streaks, lime spots, rust |
| `touch` | 0.0 to 1.0 | polish on handles, rims, edges: gloss up, dirt down |
| `moisture` | 0.0 to 1.0 | damp stains, mould, efflorescence |
| `dust` | 0.0 to 1.0 | up-facing dust layer, sheen weight |
| `soot` | 0.0 to 1.0 | darkening near the bulb and ceiling |
| `seed` | any integer | reproducible noise |

Rule: `age_years` 0 forces every extra field to 0. Rule: the schema forbids unknown keys.

### 5.2 Family extras (each 0.0 to 1.0)

| Family | Assets | Extra fields | Edge wear reveals |
|---|---|---|---|
| `plastic` | bucket, drum | `scratch`, `chalk`, `fade`, `grime`, `rib_wear` | lighter, smoother plastic |
| `fabric` | rags, sack | `stain`, `fray`, `fade`, `stiffness`, `mould` | nothing: fibres instead |
| `cement_wall` | walls, beam | `patchiness`, `efflorescence`, `crack`, `trowel`, `paint_flake` | darker, rougher cement under paint |
| `glazed_tile` | floor | `gloss_loss`, `grout_dark`, `chip`, `scratch`, `lime_scale` | dull, lighter tile body |
| `corrugated_metal` | roof sheets | `rust`, `paint_chalk`, `paint_flake`, `dent`, `screw_streak` | rust under paint |
| `painted_metal` | window frame, fittings | `chip`, `rust_under`, `scratch`, `fade` | primer, then rust |
| `rubber_hose` | hose | `chalk`, `ozone_crack`, `scuff`, `kink` | darker, smoother rubber |
| `glass` | window | `dirt`, `streak`, `scratch`, `lime_scale` | nothing |

### 5.3 One instance (plastic drum, 6 years old, outdoors, handled)

```json
{"family": "plastic", "age_years": 6, "sun": 0.7, "rain": 0.5, "touch": 0.6,
 "moisture": 0.4, "dust": 0.6, "soot": 0.0, "seed": 7,
 "scratch": 0.5, "chalk": 0.6, "fade": 0.5, "grime": 0.4, "rib_wear": 0.5}
```

### 5.4 Derived node values (*proposed*, per unit of the field)

1. `sun` + `chalk`: roughness +0.0 to +0.25 on glossy families. Base colour desaturates up to 30%.
2. `touch`: roughness -0.0 to -0.15 on rim and handle masks. Grime there is multiplied by (1 - touch).
3. `dust`: sheen weight 0.0 to 0.4 on up-facing normals. Roughness +0.0 to +0.1.
4. `rain` + `screw_streak`: streak mask length 0.05 to 0.4 m, always downward.
5. `moisture` + `efflorescence`: white-ish patches (albedo cap 0.75 linear) low on walls.
6. `rust`: roughness 0.6 to 0.9, metallic 0.0, colour inside the photo's rust crop range.

## 6. The node groups this implies

1. **`MR_Coords`**
   - Inputs: none. Uses Object coordinates of the asset (1 unit = 1 m).
   - Outputs: Vector (metric), Random per Island (float).
   - Does: gives every later group one metric space, so "scale 0.01" means 1 cm.
2. **`MR_MultiScaleBreakup`**
   - Inputs: Weight_m, Weight_cm, Weight_mm, Distortion, Seed.
   - Outputs: Fac (0-1), Fac_m, Fac_cm, Fac_mm.
   - Does: stacks three noises at metre, centimetre, millimetre. Each weight sets a band's energy.
3. **`MR_EdgeWear`**
   - Inputs: Width_m, Breakup_scale, Breakup_amount, Threshold.
   - Outputs: Fac, Fac_clean (no noise, for the judge).
   - Does: convex mask from Pointiness (or Bevel normal dot True Normal on dense meshes), multiplied by noise.
4. **`MR_CreviceDirt`**
   - Inputs: Distance_m, Breakup_scale, Amount.
   - Outputs: Fac.
   - Does: concave mask from Pointiness, plus baked AO where the mesh is thin. Darker, slightly rougher.
5. **`MR_Dust`**
   - Inputs: Amount, Breakup_scale, Height_falloff_m.
   - Outputs: Fac, Sheen (0-1).
   - Does: world normal Z, clamped to 0-1, times noise. Dust sits only on up-facing surfaces.
6. **`MR_Streaks`**
   - Inputs: Length_m, Width_m, Density, Source_mask (fixings, rims).
   - Outputs: Fac.
   - Does: noise stretched 20:1 along world Z, gated by the source mask, fading downward.
7. **`MR_RoughnessStory`**
   - Inputs: Base, Gloss_loss, Edge, Dirt, Dust, Range.
   - Outputs: Roughness.
   - Does: one place where roughness is computed from the masks. Nothing else may write Roughness.
8. **`MR_Compose`**
   - Inputs: Colour_top, Colour_beneath, Roughness_base, all masks, Sheen, Bump_strength.
   - Outputs: Base Color, Roughness, Normal, Sheen Weight.
   - Does: layers beneath, top, dirt, dust, streaks. Builds one Bump from the mm masks only.

## 7. The judge

### 7.1 Pixel metrics, render crop against photo crop. Thresholds are *proposed*.

| Metric | Pass condition | On failure, change |
|---|---|---|
| `lum_p50` (exposure) | within 0.08 of the photo | scene exposure, in 0.1 EV steps |
| `lum_p5` and `lum_p95` | both within 0.05 | `soot` / `dust` (p5), light size or `gloss_loss` (p95) |
| `mean_sat` | within 0.05, never above photo + 0.05 | `fade`, `chalk`, or lower base colour saturation |
| `hi_frac` (lum above 0.95) | within 0.005 of the photo | roughness range, bulb power, HDRI leak (tell 8) |
| `band_std` at 2, 16, 128 px | each within 2x of the photo | the matching weight in `MR_MultiScaleBreakup` |
| `lo_frac` (lum below 0.05) | within 0.01 of the photo | fill light, `soot`, albedo floor (row a) |

1. Crops: at least 4 per asset group. Wall, floor tile, bucket or drum, roof sheet. Each with its px per mm.
2. Render for the judge: Cycles CPU, 512 px crop at the photo's framing, 32 samples, denoised. One 20 cm flat close-up under the same lights.
3. Graph inspection (tells 1 to 10, 13) runs first. It needs no render.

### 7.2 When a VLM read is allowed

1. Exactly one look, after every pixel check passes. Never before, never to pass.
2. Local eye only (the cactus Mirage lane that `blagent doctor` already checks). No frontier model.
3. Input: render and photo crop side by side. Prompt: name one tell from section 4, or "none".
4. It can only veto, and only by naming a tell. A veto sends that tell back to the rewrite table.

## 8. Implementation plan: `blagent mat apply <asset> --profile <family>`

Facts found this pass. No `src/blagent/scene/` package exists today. Flat colour is set at
`src/blagent/bridge/blagent_bridge.py` line 1703 and `src/blagent/eido/cleanroom.py` line 358.
Commands are plugins: `extensions.register_command` (see `src/blagent/run.py` lines 277-289).
Blender is the flatpak `org.blender.Blender` 5.3, bridge on 127.0.0.1:9841. Assets live in `assets/<name>.blend`.

Tasks in order. Each pure module gets its own test file. No commit until the gate passes.

1. **T0 package.** Create `src/blagent/scene/__init__.py` and `src/blagent/scene/materials/__init__.py` (empty).
2. **T1 profile.** `src/blagent/scene/materials/profile.py`: pydantic `AgeingProfile` (extra forbidden), `FAMILIES` dict, section 5 ranges, `age_years` floor rule.
   - Test: `tests/test_materials_profile.py`. Out-of-range raises. All 8 families load. Unknown key raises.
3. **T2 measure.** `src/blagent/scene/materials/measure.py`: `stats()` and `band_std()` exactly as in 3.1.
   - Test: `tests/test_materials_measure.py`. Synthetic ramp gives known p5/p95. Flat image gives band_std 0. Crop clipped to image.
4. **T3 judge.** `src/blagent/scene/materials/judge.py`: `THRESHOLDS` dict from 7.1, `compare(render, photo)` returns checks with pass/fail and the change name.
   - Test: `tests/test_materials_judge.py`. Equal stats pass. p50 shifted 0.1 fails with change `exposure`.
5. **T4 node-group library.** `assets/material_lib.blend` with the 8 groups of section 6, built by `scripts/build_material_lib.py` (runs inside Blender, so it is reproducible). Manifest `assets/material_lib.json` lists group names and sockets.
   - Test: `tests/test_materials_library.py`. Manifest matches section 6 names. The `.blend` file exists and is newer than the script.
6. **T5 program.** `src/blagent/scene/materials/program.py`: `MaterialProgram` (groups, constants, links), `validate()` against the manifest, `emit_bpy()` returning Python source that appends groups and wires the Principled BSDF.
   - Test: `tests/test_materials_program.py`. Every family emits. Bad socket name raises. Output passes `compile()`.
7. **T6 tune.** `src/blagent/scene/materials/tune.py`: seeded `propose(profile, seed, n)` with log-uniform 0.1x to 10x on scale-like fields, HSV steps on colour constants, clamp to ranges, keep best-so-far, accept-worse 0.05.
   - Test: `tests/test_materials_tune.py`. Same seed, same candidates. All values stay in range.
8. **T7 apply (in Blender).** `src/blagent/scene/materials/apply.py`.
   - Opens `assets/<asset>.blend`. Runs `emit_bpy()`.
   - Stores the profile JSON as custom property `blagent.ageing` (same pattern as `MaterialSpec.bind_key`).
   - Sets AgX and Look None. Saves `assets/<asset>__matted.blend`. Never overwrites the input.
   - Test: `tests/test_materials_apply_smoke.py`. Skipped unless the bridge is up. Asserts the custom property and 8 node groups.
9. **T8 render probe (in Blender).** `src/blagent/scene/materials/render_probe.py`: Cycles CPU, crop camera from the crop file, 512 px, 32 samples. Writes PNG and EXR to the scratch dir.
   - Test: `tests/test_materials_render_smoke.py`. Skipped unless the bridge is up. PNG exists and has the right size.
10. **T10 rewrite table.** `src/blagent/scene/materials/rewrite.py`: one row per metric failure and per tell, each row a profile or weight change inside allowed ranges. Max 6 rounds per asset.
    - Test: `tests/test_materials_rewrite.py`. Every failure maps to one change. Changes stay in range.
11. **T11 crops file.** `ref/stairwell/crops.json`: list of `{name, file, box: [x0, y0, x1, y1], px_per_mm, asset}`. Needs the owner's photo path (Q1).
12. **T12 CLI.** `src/blagent/scene/materials/cli.py` registers `mat` with `extensions.register_command`. Add `import blagent.scene.materials.cli` in `src/blagent/cli.py` next to `import blagent.run`.
    - `blagent mat apply <asset> --profile <family> [--seed N] [--set field=value ...] [--json]`
    - `blagent mat measure <image> [--crop x0 y0 x1 y1]`
    - `blagent mat gate <asset> --crops ref/stairwell/crops.json [--tune 8] [--vlm]`
    - Test: `tests/test_materials_cli.py`. `mat measure` on a fixture PNG prints the keys of 3.1.

### 8.1 The gate (`blagent mat gate`), in order. Stop at the first fail.

1. Graph inspection passes: tells 1 to 6, 8, 9, 10, 13. No render needed.
2. Render the crops (T8). If `--tune N`: run N seeded proposals, keep the one with fewest pixel fails.
3. Every metric in 7.1 passes on every crop.
4. With `--vlm`: one local look (7.2). A named tell fails the gate.
5. Output: JSON report with each check, value, threshold, pass. Exit code 0 only if all pass.

## 9. Open questions for the owner

1. **Q1.** Where is the stairwell photo file, and may I crop it? Which crops count: wall, floor, bucket, drum, roof?
2. **Q2.** The bulb: incandescent (warm, about 2700 K) or CFL or LED (cooler)? Is it on in the photo?
3. **Q3.** Ages: how old are the buckets, drums, roof sheets, and the wall paint? Rough years are enough.
4. **Q4.** Is any bucket or drum translucent plastic? If yes, transmission needs its own node group (section 6 has none).
5. **Q5.** CPU render budget per gate run: minutes or hours? It sets `--tune` and the sample count.

## 10. Sources and evidence log

### 10.1 Source keys used in section 3

1. **[P]** The paper. DOI: https://doi.org/10.1145/3829340.3842164
2. **[B1]** Principled BSDF, Blender 5.3 manual: https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html
3. **[B2]** Geometry node: https://docs.blender.org/manual/en/latest/render/shader_nodes/input/geometry.html
4. **[B3]** Bevel node: https://docs.blender.org/manual/en/latest/render/shader_nodes/input/bevel.html
5. **[B4]** Ambient Occlusion node: https://docs.blender.org/manual/en/latest/render/shader_nodes/input/ao.html
6. **[B5]** Displays and Views (AgX): https://docs.blender.org/manual/en/latest/render/color_management/displays_views.html
7. **[B6]** Blender 4.0 release notes, Color Management: https://developer.blender.org/docs/release_notes/4.0/color_management/
8. **[W1]** Teneta et al. 2023, Energies 16(23):7749: https://www.mdpi.com/1996-1073/16/23/7749
9. **[W2]** Chanchangi et al., soiling vs angle (Exeter): https://ore.exeter.ac.uk/ndownloader/files/56816999
10. **[W3]** Turiel, Parga, Ruderman, Cronin, PRE 62, 1138 (2000): https://arxiv.org/abs/cond-mat/0107333
11. **[W4]** Polishing, roughness and gloss of a resin composite: https://www.researchgate.net/publication/51602879
12. **[W5]** PBR fast conversions (Trainz doc): https://docs.studio-397.com/display/DG/PBR+-+Fast+Material+Conversions
13. **[W6]** Directable weathering of concave rock: https://scispace.com/pdf/directable-weathering-of-concave-rock-using-curvature-39y4eigzje.pdf
14. **[R]** This repo: `src/blagent/vendor/geometry_script/nodes.py`, line 5995.

### 10.2 Evidence log

1. Paper read in full: 12 pages, `pdftotext -layout`. Page numbers are the printed ones.
2. Searches: 6 of 6 used, all `mcp__web_search_prime__web_search_prime`. Fallback `web_search`: 0.
   1. albedo range sRGB. 2. procedural weathering (weak yield). 3. natural image 1/f scaling.
   4. Dorsey weathering papers. 5. dust deposition vs tilt. 6. abrasion raises roughness.
3. Pages read (11): [B1] to [B6], the Color Management index page, [W1], [W3] (abstract and PDF),
   and Hoffman 2013 course notes (no albedo table found in them).
4. Pages that failed (11): wrong manual URLs, Marmoset, Filament, Adobe PBR Guide, [W6] full text.
5. Not verified this pass: GPU hours for ShaderAgent (supplement only), Dorsey 1999 details,
   gravity-streak sources, the HDRI "Unreal" claim, the 40 to 235 albedo range beyond one secondary doc.
6. Nothing was downloaded. Nothing committed. Only this file was written.
