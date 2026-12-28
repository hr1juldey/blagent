# Execution plan: two-bump chain, dust and ripples through the harness (28 Dec 2026)

Scope: replace the single summed "Bump" with a physical two-tier chain (meso + micro) on every material,
add the dust layers (floating dust/scum on water, dust settles in crevices on daub/stone/wood, dust on
ground), ripple logic on water and sand; follow the harness vocabulary (claim -> layers -> fields -> compile ->
probe -> audit -> gate), never hand-wiring nodes ad hoc.

## 0. The rule from the consult (gemini-4-argon, once, 28 Dec)

- Bump Distance = metres for Height 0..1: the old 0.18-0.32 values were false physics (18-32 cm
  trenches). Physical values are mm: micro 1.5-6 mm, macro 8-22 mm.
- Three tiers by wavelength: geometry (>50 mm), material Displacement (10-50 mm), bump chain (<10 mm).
- Bump chain in series, never one Math-ADD sum: BumpA (grain 1.5 mm, str 0.4-0.55) -> Normal -> BumpB
  (trowel/grain 6 mm, str 0.65-0.85) -> Principled Normal AND Coat Normal. Wire a Bevel normal (4 samples,
  radius 4-8 mm) into the first Bump's Normal input.
- Height produces mid-grey (0.3-0.65), so raise contrast with a MapRange before the Bump, not Distance.
- Dust/scum: mask x film factor in a Mix Shader over the water surface; dust in crevices via AO
  (Distance 0.04 m) into roughness + a light dust colour mix; wet band: albedo x 0.38, roughness 0.18.
- Roughness ranges: limewash 0.78-0.92, daub 0.85-0.96, wood 0.68-0.88, stone 0.72-0.88; crevices 0.92,
  rubbed edges 0.58-0.65, wet 0.22-0.35.

## 1. Through the harness (what "the harness" means here)

blagent.smith.matclaim is the material data layer: a claim is JSON (every number tagged measured/adopted/
assumed/derived), field kinds = noise | cells | rings | bricks | planks | attribute, layers carry
'placement' (world metres) and causes ('low', 'edge', 'cavity', 'under'). The API (matclaim.py):

  validate(claim) -> [str]        structural errors
  cost(claim) -> int              against BUDGET 40
  audit(claim) -> dict            {'ok','line','faults'}: cost, attributes read, layers placed where measured
  resolve(claim) -> claim         defaults filled as claims
  compile_material(claim)         refuses invalid/over-budget/audit-failed; stores claim on mat as 'bl_claim'
  probe_render(mat, res, width)   orthographic plane, white world, EXR back; RENDER_SECONDS[0] = op time
  rebuild(path) -> material       re-compile from the file alone (digest for digest)
  save/load/read_claim/digest     round-trip + structural hash
  layer_group()/mask_group()      BL_Layer (5 PBR channels, height in mm), BL_Masks (edge/cavity metres)

Every change below is expressed as: material -> layers (field, mask/ramp, colour, roughness, height mm) ->
compile -> probe_render -> numeric gate. A pass ends with: claims saved, digest printed, preview.py Cycles
front/close/ground inside 11 s per view, picture checked against the gate numbers and one 2-up look.

The two-bump chain is carried in the claim as TWO layers with a 'bump' role: the first at the micro band
(1.5 mm, grain), the second at the meso band (6 mm, trowel/grain). Compile wires BumpA -> BumpB -> Normal.
Fields inside a layer: noise(scale, detail, roughness, distortion, axis stretch) or cells(...) or
planks(width, exposure, joint, seam, stagger, axis, run) or attribute(name, scale).

## 2. Water (W15, done first; file materials_v15.blend, script water15.py)

- Geometry: ONE closed box per basin level; top face at z = -0.02 (7% of the yard dips below it); the
  shoreline is the terrain intersection; 30 cm wider than the wet area and 2 m deep (closed manifold).
- Surface: Principled transmission 1.0, IOR 1.333, roughness 0.02, NO coat; Normal = chain output; Coat
  Normal = chain output.
- Layer R (ripples, BumpA 4 mm, str 0.5): Mapping stretch Y 2.4 -> Wave bands X scale 1.1, distortion 5.0,
  detail 2, detail scale 0.5, mixed (MULTIPLY_ADD 0.65) with Noise 9 detail 4 roughness 0.6 distortion 0.8
  -> ColorRamp 0.38..0.62.
- Layer M (micro, BumpB 0.9 mm, str 0.35, chained after A): Noise 90 detail 2 -> Bump.
- Dust film: Noise 2.2 detail 7 -> ColorRamp 0.52..0.62 -> x 0.6 -> Diffuse BSDF (0.30,0.24,0.16) r 0.95
  (Normal = chain output) -> Mix Shader over surface; pale specks: Noise 22 detail 4 -> ramp 0.63..0.66
  -> x 0.5 -> Diffuse (0.45,0.40,0.30) r 0.9.
- Volume: Absorption 34, colour (0.20,0.145,0.075) + Scatter 2.5, aniso 0.45, colour (0.34,0.27,0.17).
- Shadow: Mix Transparent (0.92,0.90,0.86) on Light Path Is Shadow Ray.
- Gate: murky at the shore in the ground view (no pure mirror sky reflection in the shallow band);
  ripple reflections broken (no straight seam line); no fog-box boundary; no black water.
- W16 (next): wet band on the ground material via terrain_wetness + world z near -0.02: albedo x 0.38,
  roughness 0.18 at the line -> 0.45 at +6 cm, micro-bump halved; moss/scum ring where wetness 0.06..0.12.

## 3. Two-bump chains on the other materials (order: daub -> stone -> timber -> ground -> shingles)

For each material in materials_v15.blend the single Bump is split into two chained Bumps; the old summed
height stays as the meso height (MapRange 0.30..0.70 contrast first), the micro bump uses a new noise at
grain scale:

| material | BumpA micro (dist, str) | BumpB meso (dist, str) | height contrast MapRange | bevel normal radius |
|---|---|---|---|---|
| own_daub | noise 140/m, 1.2 mm, 0.45 | existing sum, 4 mm, 0.75 | 0.35..0.65 -> 0..1 | 4 mm |
| own_stone | noise 60/m cells 180, 1.5 mm, 0.5 | existing sum, 6 mm, 0.8 | 0.30..0.70 | 6 mm |
| own_rock | cells 90, 1.5 mm, 0.5 | existing, 6 mm, 0.75 | 0.30..0.70 | 5 mm |
| own_timber/wood_* | noise stretched (1, 60, 60), 0.8 mm, 0.4 | existing grain, 3 mm, 0.7 | 0.30..0.70 | 3 mm |
| own_ground | noise 80/m, 1.2 mm, 0.45 | existing sum, 4 mm, 0.8 | 0.30..0.70 | 6 mm |
| own_shingle | noise 90/m, 0.8 mm, 0.4 | existing rows/grains, 4 mm, 0.75 | 0.30..0.70 | 4 mm |

Wiring rule for each: BumpA.Normal <- Bevel node (ShaderNodeBevel, samples 4, radius in table); BumpA.Height
<- contrast height; BumpA.Normal -> BumpB.Normal; BumpB.Height <- meso contrast height; BumpB.Normal ->
Principled Normal and Coat Normal (where Coat Weight > 0).

Gates per material (all measured on the same 3 views, Cycles 10.5 s each, no pixel > 0.99 on sunlit daub):
1. % pixels changed vs previous version (difference image) 0.5 to 5 (visible, not retextured);
2. sunlit daub p95 of luminance <= 0.93 and clip = 0;
3. close view at 1:1: no cowhide/terminator banding near the shadow line;
4. roughness mean within the table band; crevices >= 0.9, worn edges 0.58-0.65.

## 4. Dust (three places, one mechanism each)

- D1 water: dust film + specks (in W15, section 2).
- D2 ground: dust/silt mask from terrain_sediment in dry hollows (slope < 8 deg, wetness < 0.10): mix
  pale dust colour (0.52, 0.47, 0.38) at coverage 0.35, roughness +0.05, bump strength x 0.6 (dust fills
  grain). Gate: puddle rims show a pale dusty ring in the ground view.
- D3 daub/stone/wood: dust in crevices via AO node (Distance 0.04 m, map 0.5..1.0 -> mask): mix dust colour
  (0.46, 0.42, 0.34) at 0.25, roughness ramps toward 0.92 in the mask. Gate: close view: joints and
  under-ledges paler and matte; no dust on the exposed sunlit face above 0.5 m (cause 'edge').
- D4 air: dust in the light (later, clouds/sky phase; out of scope here).

## 5. Ripples

- Water: in W15.
- Sand/mud: only where terrain_wetness > 0.12 AND terrain_sediment > 0.4 AND slope < 12 deg (consult):
  asymmetric sawtooth wave (pow(fract(u), 0.35)) oriented across the downslope tangent, wavelength 6-10 cm,
  amplitude 4-8 mm into the micro Bump; masked by wetness ramp 0.10..0.16, zero elsewhere.
- Gate: ripple field only in the wet sand strip near the puddles; dry bed unchanged (difference image).

## 6. Order, snapshots, checks

1. W15 water (done, materials_v15.blend).  2. W16 wet band/ripples on ground.
3. Daub two-bump + dust in crevices -> v16; probe/gate; commit.
4. Stone, timber, ground, shingles two-bump (one script per material family, same pattern) -> v17, v18.
5. Lighting pass after materials: drop area fill; sky/sun ratio; AgX Medium High Contrast, exposure
   -1.2..-1.6 calibrated on an 18% card.
6. Each pass: scripts saved, blend snapshot kept, gate numbers in the commit message, preview renders kept.
   Never touch the owner's file; show the latest blend in his Blender only when he asks.

## 7. Open owner items this plan answers

- "water still glassy and clean" -> W15 (done) + W16 wet band.
- "do the two bump chain now" -> sections 2 and 3.
- "plus dust and ripples" -> sections 2, 4, 5.
- "the plaster wall and other stuff still work in progress" -> daub two-bump + two-shader (limewash/daub
  core, later I12), dust.
- "wax-like sinusoidal rocks / rock distribution" -> strata quantised beds + debris density formulas
  (consult D), separate terrain pass (not in this plan's material scope).
