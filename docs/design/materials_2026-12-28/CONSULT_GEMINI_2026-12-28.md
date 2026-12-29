MEASURED SHEET DIAGNOSTICS (from base-leaf-love.png)

Pure daub wall patch (TR y=250..365 x=90..230): display luminance mean 0.709, std 0.025, p5..p95 = 0.668..0.745, pixel gradient gx = 0.0046, gy = 0.0038, 3x3 high-pass std = 0.0042.
In BR 2x zoom crop (BR y=250..480 x=40..270): display std 0.024, gx = 0.0025, gy = 0.0019, high-pass std = 0.0019.
Compare directly to your 4K PBR reference: colour std 0.05..0.09 (yours is 2.5x to 3.5x flatter) and per-pixel gradient 0.01..0.03 (yours is 0.002..0.004, i.e. 5x to 10x smoother). That measured 0.002 gradient and 0.024 std is the mathematical definition of "chocolate bar".


1. RANKED FAULTS (BIGGEST FIRST)

FAULT 1 [SHADING / BUMP]: Single-Bump Distance = 0.001 m + 32 spp OIDN denoiser destroys 90%+ of surface relief.
Your compiled Bump node has Distance d_bump = 0.001 m (1 mm) and Height = H_mm where H_mm is in [-5, +5] with micro = 0.6*(unit_noise_260). In Blender Cycles, the Bump node computes perturbed normal N' from scalar socket H via finite differences:
  tan(theta_slope) = Strength * d_bump * |grad_world(H)|
Notice the units mismatch: your H socket is a dimensionless number around 0.5..4.0 representing millimetres, AND you multiply it by d_bump = 0.001 m.
Case A (macro/meso layers L1..L7): L1 has noise size L = 0.55 m and relief = 2.0. Then |grad_world(H)| ~ 2.0 / 0.55 = 3.6 m^-1. Multiplied by d_bump = 0.001 m, the surface slope is 0.0036 rad = 0.21 degrees! Even L3 (deep loss, relief -3.5 over soft=0.05 of a 0.28 m cell, transition width ~0.03 m) has |grad(H)| ~ 3.5 / 0.03 = 117 m^-1 -> slope = 0.117 rad = 6.7 degrees, instead of a real 45..80 degree broken plaster cliff! Your "millimetre" relief values are being divided by 1000 a second time or spread over metre-wide smoothsteps, producing sub-degree normals that cast zero self-shading.
Case B (micro noise 260/m): wavelength = 3.8 mm. At close view (~3.5 m wide across 960 px), 1 pixel = 3.6 mm -> Nyquist limit is 138/m. Your 260/m micro noise is nearly 2x above Nyquist (aliased white noise per pixel), and at 32 spp the OpenImageDenoise pass treats sub-pixel bump variance without a clean albedo/normal feature correlation as Monte Carlo firefly noise and wipes it completely flat (hence BR zoom hp_std = 0.0019).
Case C (single accumulated height): blending scalar heights H_i by mask M_i (H = lerp(H_prev, H_i, M_i)) and feeding ONE Bump node cannot represent micro-grain riding ON TOP OF a tilted meso-fracture cliff, nor does it preserve normal energy across mask transitions (linear blend of heights creates a zero-gradient plateau or false ridge at M=0.5). Your PBR reference chains NormalMap (meso) -> Bump (micro).

FAULT 2 [GEOMETRY]: Zero geometric displacement from material damage, axis-aligned sharp/uniform-bevel boxes, and un-recessed decals for windows/doors.
Look at BR 2x zoom:
a) Every timber beam edge, eave shadow line, window outer frame, and wall corner is a razor-straight Euclidean line across hundreds of pixels. You have 7.30 million evaluated faces on long_wall (7.27M in own_timber!) at Subsurf level 3, yet silhouettes are ruler-straight. Subdividing a box to 7.27M faces without multi-scale edge/silhouette displacement just renders a heavy box.
b) Daub has 31,248 faces (~12 mm quad spacing), which IS fine enough to actually displace L3/L4 plaster spalls (-3.5 to -4.0 mm, or realistic -12 to -25 mm) in Geometry Nodes or True Displacement, yet L3/L4 only write to a 0.001 m Bump socket. Worse: on the elevated upper building and wherever daub base Z > 1.95 m (or masked out on lit wall), L3/L4/L6 (world Z 1.40..2.30) do not even fire! Look at the upper storey daub: zero base losses, only uniform vertical stripes.
c) Windows (96 faces = 16 boxes x 6 faces) and doors (48 faces = 8 boxes) sit flush/stuck-on like chocolate wafer bars. No timber peg pins, no chamfer variation, no mullion rebates, no shutter hardware, no deep window reveal recess casting an occlusion wedge, and flat blind wood planes where glass/leadlight/dark interior recess should be.

FAULT 3 [TEXTURE STATISTICS]: Procedural fields are 1-octave/low-detail smooth Perlin + isotropic Voronoi ("giraffe camo" plinth, "comb teeth" eave drips, "wire net" Voronoi cracks).
Measured directly on TR/BR:
a) Stone plinth (TR_plinth_pure): std = 0.073, reads as flat 2-tone olive/beige camouflage blobs, NOT masonry. There are no mortar joints, no stone course heights, no block-to-block normal tilt, and the 0.30 m Perlin + low mask creates soft 50% threshold puddles.
b) Daub eave streaks (L7, noise 0.10 m, detail 1, stretch Z = 10, placement Z 2.45..3.70): detail 1 Perlin stretched 10x in Z creates periodic sinusoidal vertical curtains (wavelength 10 cm horizontally, 1 m vertically) hanging uniformly along the entire wall, even directly underneath projecting window frames and regardless of eave drip points. Real rain staining is non-stationary (advection/drip from corners, sills, timber joints), multi-scale (detail 6..10, lacunarity 2.2, roughness 0.65), and exponential in Z, not a Z box-placement band with detail=1 Perlin.
c) Daub hairline cracks (L5, Voronoi cracks size 0.32 m, width 0.006 m): visible in BR zoom as a uniform hexagonal/polygonal chicken-wire mesh across the entire wall. Real lime render cracks follow tensile stress (45 deg from window/door corners, along timber-daub shrinkage boundaries where wood swells against lime), not stationary 0.32 m Voronoi cells over open wall.
d) Timber beam (timber_beam): lum_std = 0.022, gx = 0.0045. Wave texture + smooth noise at 3.5 m distance collapses to a uniform milk-chocolate brown slab with dark blurred smudges at joints.

FAULT 4 [CAUSE / MASK ARCHITECTURE]: World-Z bands and un-anchored fields violate physical causality around timber frames and openings.
Your `cause: low` uses absolute world Z (1.40..1.95 m, 1.40..2.30 m). Look at the tall right-hand building: its daub wall starts on stilts around Z ~ 2.4 m! Because world Z > 2.30 m everywhere on the upper storey, L3 (core loss), L4 (wattle), and L6 (algae/damp) evaluate to ZERO on the entire upper house, while L7 (placement Z 2.45..3.70) paints vertical drip curtains across the middle/bottom of the upper wall instead of under its eave!
Furthermore, daub panels sit inside timber frames (`FramedWall`), yet daub masks have zero awareness of distance-to-timber-frame (`d_frame`). Real wattle-and-daub fails at the panel perimeter (shrinkage gap 2..6 mm, water ingress on the top surface of every horizontal sill/rail, lime flaking along timber edges, salt/tannin bleed below oak pegs and horizontal beams). Your `corner` cause uses `dot(N, BevelN r=0.04m)` on the daub mesh itself, which only fires on the outer 90-degree building corners, ignoring panel-to-timber junctions and window sills.

FAULT 5 [SHADING MODEL / BRDF & ROUGHNESS]: Compressed roughness dynamic range, zero diffuse micro-roughness/sheen on porous minerals, and dark-muddy linear albedo compression.
a) Compare roughness spread: PBR reference has p5..p95 spread = 0.11..0.55 (delta = 0.44, sharp specular glints on worn timber arrises, damp film, dense lime vs chalky core). Your daub is locked in 0.78..0.92 (delta = 0.14). At roughness 0.84 with no Coat and no Oren-Nayar/Sheen retroreflection, Principled BSDF behaves like matte plastic/fondant.
b) All your hex colours are multiplied by x0.84 or x0.86, pushing daub L1 linear Y to 0.234..0.341 (sun-bleached limewash in reality is linear albedo Y = 0.48..0.68, chalky calcium carbonate!), while simultaneously your lighting/exposure pushes display mean to 0.71 on the lit wall by flooding shadows. So contrast ratio between limewash (Y=0.28) and dirt/cracks (Y=0.09..0.16) is only 2:1 to 3:1, whereas real whitewashed daub (Y=0.55) vs exposed wet oak/wattle gap (Y=0.025) has a 22:1 linear contrast ratio!

FAULT 6 [LIGHTING & EXPOSURE]: Sun intensity 0.30 vs World background 0.20 + puddles kills directional grazing relief and shadow depth.
With `sun_elevation = 13 deg` and `sun_intensity = 0.30` alongside an un-occluded isotropic `world background strength = 0.20` (plus Nishita sky diffuse dome), your direct-to-ambient irradiance ratio is weak (~2.5:1 instead of clear low-sun 8:1..12:1), and `sun_rotation = 210 deg` hits the front-left wall nearly face-on rather than raking at 12..25 deg grazing angle across the wall plane. Normal/bump relief intensity scales as `max(0, dot(N + dN, L)) - max(0, dot(N, L)) ~ sin(theta_inc) * dN_parallel`. Face-on sun (`theta_inc` small) produces almost zero shading delta from small dN; raking sun (`theta_inc = 70..80 deg` from surface normal, i.e. 10..20 deg off the wall plane) amplifies bump contrast 4x to 6x. Meanwhile the mirror-flat noise puddles on the ground (`roughness ~ 0`, sharp threshold) scream procedural CG immediately in TL and BL views.


2. EXACT MATHEMATICAL & PHYSICAL CHANGES (WITH UNITS & NUMBERS)

A. Fix Bump Physics & Two-Stage Normal Chain (Shader Compiler)
Stop feeding millimetre numbers into `Bump(Distance = 0.001)` with wide smoothsteps.
True physical height `h(x)` in METRES must feed `Bump(Strength = 1.0, Distance = 1.0)` (or keep `h` in millimetres and set `Distance = 0.001`, ONLY IF mask transition width `w` is also physical millimetres!).
Check the slope math: for a plaster spall of depth `D = 0.008 m` (8 mm, not 1.5 mm) over a fracture lip width `w = 0.005 m` (5 mm):
  slope = D / w = 0.008 / 0.005 = 1.6 -> angle = arctan(1.6) = 58 deg.
In your current quantile mask `smoothstep(field, thr - half, thr + half)` on a noise field of size `L = 0.28 m` with `soft = 0.05`:
  spatial transition width `w ~ 2 * half * L / |grad_unit_field| ~ 0.10 * 0.28 / 1.5 = 0.019 m` (19 mm).
With `D = 0.0035 m` (3.5 mm), `slope = 3.5 / 19 = 0.18` (10 deg — way too soft, looks like melted wax).
Fix equation for spall/chip mask & height:
  1. Perturb the smooth macro mask field `F_macro` (scale 0.35 m) with high-frequency fracture noise BEFORE thresholding:
     `F(p) = 0.75 * Noise(p / 0.35, detail=2) + 0.20 * Voronoi_F1(p / 0.045) + 0.05 * Noise(p / 0.012, detail=3)`
  2. Set `soft` (half-width) to `0.006..0.012` so spatial lip width `w = 2..4 mm`.
  3. Chain TWO separate Bump nodes in series (matching the PBR reference's NormalMap -> Bump chain), NEVER one summed scalar height:
     - `Bump_Meso`: `Strength = 1.0`, `Distance = 0.012` (12 mm peak-to-peak budget), `Height = H_meso` normalized `[0,1]` (spalls, mortar joints, adze tool marks on timber, shingle splits, crack V-grooves). Output -> `N_meso`.
     - `Bump_Micro`: `Normal = N_meso`, `Strength = 0.45`, `Distance = 0.0015` (1.5 mm), `Height = H_micro` where `H_micro` uses two band-limited frequencies that survive 960x540 sampling:
       `H_micro(p) = 0.65 * Noise(p * 45.0, detail=3, rough=0.65) + 0.35 * Voronoi_F1(p * 110.0)`
       (Drop `260/m` to `45/m` + `110/m`: 9 mm and 22 mm sand/straw/trowel grit actually resolves across 2..6 pixels in TR/BR so OIDN preserves it instead of wiping it!).

B. Fix Panel-Local Coordinates & Timber-Proximity Field in Geometry Nodes
World Z (`1.40..2.30`) is broken for multi-storey/stilted walls. In `WallPanel` GN, store two vertex/corner float attributes on the daub mesh BEFORE output:
  1. `panel_v` in `[0, 1]`: normalized height within each storey/wall (`0` at sill beam top, `1` at wall-plate/eave bottom), plus `h_above_sill` in metres (`z - z_sill_top`).
  2. `d_frame` in metres: `Geometry Proximity` from daub vertices (subdivided to ~15..20 mm before proximity!) to the `FramedWall` + window/door outer frame faces.
  3. `d_under_beam` in metres: vertical distance below the nearest horizontal timber rail or window sill directly above `(x, y)` (via Raycast `+Z` from daub point `(x, y, z) + 0.015 * N_wall` against timber mesh, max distance `1.2 m`).
Now replace your broken `cause: low` and `placement: z` equations with physical panel mechanics:
  - Shrinkage perimeter crack & gap mask (around EVERY daub panel):
    `M_perim = smoothstep(0.018, 0.002, d_frame + 0.008 * (Noise(p*18, d=3) - 0.5))`
    Drive height `-0.006 m`, colour `#1e1914` (linear Y = 0.012), roughness `0.95`. This instantly breaks the CG seam where plaster meets wood.
  - Sill splash & standing-water rot (at base of EVERY panel above horizontal beams, including upper storey!):
    `M_sill_rot = exp(-h_above_sill / 0.14) * smoothstep(0.42, 0.58, F_fracture(p))`
  - Eave & under-beam drip streaks (replaces L7 uniform Z-band):
    Let `u` be horizontal coordinate along wall. Create discrete drip nucleation weight along the beam above:
    `W_drip(u) = pow(Noise_1D(u * 4.5, detail=4, rough=0.7), 2.2)` (concentrates flow at knots/joints, ~20% duty cycle, NOT uniform sine waves).
    Let decay length `L_drip(u) = 0.12 + 0.65 * W_drip(u)` metres.
    `M_streak(p) = smoothstep(0.35, 0.75, exp(-d_under_beam / L_drip(u)) * (0.6 + 0.4 * Noise((u*22, d_under_beam*2.5), d=4, rough=0.65)))`
    Zero periodic comb-teeth, automatically forms under eaves, cross-rails, AND window sills!

C. Fix Limewash / Daub BRDF, Linear Albedo, and Roughness Spread
In Blender 5.3 Principled BSDF:
  - Limewash (L1): real aged slaked lime (`CaCO3`) has higher diffuse reflectance and chalky retroreflection. Remove `x0.84` darkening on L1! Set L1 linear RGB range to `[0.42, 0.38, 0.31] .. [0.56, 0.52, 0.43]` (sRGB `#b0a898 .. #cbc4b4`), NOT `Y=0.23`.
  - Enable `Sheen Weight = 0.25`, `Sheen Roughness = 0.85`, `Sheen Tint = #d8d2c5` on daub/stone: in Blender 4.0+/5.3 Principled BSDF, microfiber Sheen at high roughness adds grazing-angle dusty retroreflection (Oren-Nayar-like chalkiness) that kills the smooth plastic Lambertian roll-off.
  - Widen roughness p5..p95 from `0.78..0.92` (spread 0.14) to `0.48..0.96` (spread 0.48):
    * Trowel-burnished limewash highs: `rough = 0.52`
    * Weathered limewash mean: `rough = 0.78`
    * Damp/biofilm streak glaze (wet capillary zone): `rough = 0.38`, `Coat Weight = 0.25`, `Coat Roughness = 0.35`, `IOR = 1.35`
    * Exposed clay-straw daub core (L3): `rough = 0.95`, linear RGB `[0.11, 0.075, 0.042]` + bright chopped straw flecks (`Voronoi_Distance_To_Edge` or stretched noise `0.003 x 0.035 m`, coverage `0.08`, linear RGB `[0.38, 0.29, 0.14]`).
  - Within L1 itself, add multi-octave trowel/brush modulation so bare lit daub has `std >= 0.055` instead of `0.024`:
    `C_L1(p) = mix(C_lo, C_hi, 0.45*Noise(p*1.8, d=4, r=0.6) + 0.35*Noise(p*7.5, d=5, r=0.65) + 0.20*Noise(p*28.0, d=3, r=0.7))`
    Notice roughness/persistence `r = 0.65` on Noise nodes (Blender default is `0.5`, and your `detail 1..3` truncates power spectrum `1/f^beta` far too early). Use `detail = 6..8, roughness = 0.62..0.68` for mineral/plaster surfaces.

D. Fix Stone Plinth (Replace Perlin Camo with Courser Rubble Masonry Field)
`stone_plinth_v24` currently has NO stones — only `noise 0.30 m`. Replace base field with a warped mortar-and-rubble cell field:
  1. Warp coordinate `p' = p + 0.035 * VectorNoise(p * 3.2, detail=3)`.
  2. Scale anisotropically for bedded rubble courses: `q = (p'.x * 2.8, p'.y * 2.8, p'.z * 5.2)` (stones ~35 cm wide x 19 cm tall).
  3. Evaluate `Voronoi(q, feature=DISTANCE_TO_EDGE, randomness=0.85)` -> edge distance `d_edge` (in `q`-space; divide by `4.0` for approximate metres `d_m`). Also evaluate `Voronoi(q, feature=F1)` -> per-stone `Cell_Color` (3D random vector).
  4. Mortar recessed bed mask:
     `M_mortar = 1.0 - smoothstep(0.012, 0.028, d_m + 0.006*(Noise(p*35, d=3)-0.5))` (joint width ~24..35 mm).
  5. Per-stone albedo & normal tilt:
     Shift each stone's linear value by `(Cell_Color.x - 0.5) * 0.18` (gives real block-to-block variation `std ~ 0.08`), and add a planar tilt height `(Cell_Color.y - 0.5)*0.08*(q.x - floor(q.x)) + (Cell_Color.z - 0.5)*0.08*(q.z - floor(q.z))` so individual stones catch low sun at different angles!
  6. Mortar height = `-0.010 m` (-10 mm) vs stone face `0..+0.008 m`, lime mortar linear RGB `[0.28, 0.25, 0.20]`, rough `0.92`; stone faces rough `0.55..0.82`.

E. Fix Timber Shading & Face Budget (`own_timber` 7.27M faces!)
1. Geometry waste & bevel profile: `own_timber` has 7,267,600 faces on `long_wall` alone because Subsurf level 3 (64x face multiplier!) runs AFTER Bevel on every timber member. Drop timber Subsurf to level 1 (or 0 with a 3-segment Bevel modifier `width = 0.012 m`, modulated by vertex weight or noise displace!), cutting wall polycount from 7.3M to ~450k while freeing budget for actual silhouette deformation.
2. Timber adze/hand-hewn normal undulation: medieval structural oak is hewn with a broadaxe/adze, not CNC-planed! Add a Displace (or GN Set Position along Normal) on timber beams:
   `disp_hewn(p) = 0.0045 * sin(W * 14.0 + 2.5 * Noise(p * 1.8, d=2)) + 0.006 * (Noise(p * 0.9, d=3) - 0.5)` (in metres, where `W = dot(p, grain_dir)`).
   Those 4..6 mm long-wavelength adze facets along the beam break specular highlights and silhouette lines immediately.
3. Timber roughness & checks: your `timber_beam` rendered `lum_std = 0.022` because Wave bands blur out and `x0.86` crushes everything into one mid-brown.
   - Increase checks width/depth: `Voronoi DISTANCE_TO_EDGE((U*18, V*18, W*0.45))` (aspect ratio 40:1 along grain, NOT 7:1.1 which is only 6.3:1 — real drying splits in oak beams are 30..80 cm long and 3..10 mm wide!). Set split mask `1 - smoothstep(0.0, 0.06, d_edge) * smoothstep(0.42, 0.65, Noise(p*1.4, d=2))`, drive `Bump_Meso` `-0.012 m`, linear RGB `[0.008, 0.006, 0.004]`, rough `0.98`.
   - Weathered oak bleached silver-grey (`#8c857b`, linear Y = 0.24) vs sun-baked tannin brown (`#4a3522`, linear Y = 0.055) vs worn arris (`rough = 0.38..0.48`, NOT `0.58`) must vary per-beam (`Object/Island Random` `+-25%` value, `+-0.12` roughness).

F. Fix Stress-Aligned Daub Cracks (Replace L5 Isotropic Voronoi)
Shrinkage cracks in lime plaster radiate from opening corners and follow lath/wattle lines:
  - Replace isotropic `cracks size 0.32 m` with a 2-family field gated by stress zones (`d_frame < 0.35 m` OR `panel_v < 0.35` OR a macro blotch mask `coverage = 0.22` so 78% of the wall has NO giant Voronoi net!):
    Warp `p_crack = p + 0.09 * VectorNoise(p * 2.2, detail=4, rough=0.65)` BEFORE `Voronoi(DISTANCE_TO_EDGE, scale=1.8)` so crack paths are jagged mineral fractures, not straight Voronoi polygon edges! Gate by `smoothstep(0.48, 0.62, Noise(p * 0.85, d=2))` so cracks terminate naturally in open plaster instead of forming closed honeycomb loops.

G. Fix Lighting, Ground Puddles, and Render Denoiser Settings
1. Lighting ratio & grazing angle:
   Change `sun_rotation` so sunlight rakes the primary hero wall at `18..28 deg` grazing angle to the wall plane (i.e. `dot(N_wall, L_sun) = 0.30..0.47`, instead of face-on `~0.85`).
   Raise `sun_intensity` from `0.30` to `0.65..0.80` and drop `world background strength` from `0.20` to `0.08..0.10` (adjust camera `exposure` from `-0.2` to `-0.8..-1.1` so lit limewash p90 lands at display `0.78..0.84` while under-deck/eave soffit shadows drop to `0.06..0.14` instead of `0.46`!).
2. Ground puddles: your ground plane has binary mirror puddles (`rough = 0.00`) next to dry brown plastic (`grad = 0.002`). Add a wet transition fringe `15..35 cm` wide around puddles where albedo darkens by `0.35x` (wet soil porosity darkening) and roughness transitions `0.03 -> 0.22 -> 0.88`, plus micro wind-ripple bump (`Noise 12/m`, height `0.3 mm`) on water so reflections aren't razor-CG mirrors.
3. Cycles sampling: `32 spp + OIDN` at `960x540` blurs micro-bump unless `Denoising` passes `Albedo + Normal` (ensure `use_denoising_input_passes = True`, prefilter = `ACCURATE` or `FAST`), and bump evaluation tests MUST be verified at `128..256 spp` (or un-denoised crop) so you don't tune bump amplitudes against OIDN's blur kernel!


3. SHADER/CLAIM ALONE vs REAL GEOMETRY vs LIGHTING SPLIT

FIXABLE IN SHADER / MATCLAIM COMPILER ALONE:
1. Two-Bump chain (`Bump_Meso` d=0.012 m -> `Bump_Micro` d=0.0015 m) replacing the single `d=0.001 m` Bump node.
2. Dropping `260/m` aliased micro-noise to `45/m + 110/m` multi-octave (`detail 5..7, rough 0.65`) so micro-texture survives 960x540 + denoiser.
3. Daub linear albedo range (`Y = 0.42..0.56` on L1, remove `x0.84` blanket crush), `Sheen Weight = 0.25 / Roughness = 0.85`, and roughness expansion (`0.38..0.96`).
4. Stone plinth coursed rubble Voronoi + mortar joint recession + per-stone random value/normal tilt.
5. Warped, gated, open-ended plaster cracks (killing the closed Voronoi chicken-wire net) and 40:1 aspect ratio oak drying checks.
6. Non-periodic 1D-nucleated exponential drip streaks (once `d_under_beam` or local `panel_v` is available).

REQUIRES REAL GEOMETRY (GEOMETRY NODES / MODIFIERS):
1. Windows & Doors (currently 16 boxes = 96 faces, biggest geometric giveaway):
   - Recess window assembly `0.08..0.14 m` INTO the wall thickness (not stuck flush on the outer plane) so the reveal casts a hard shadow wedge.
   - Model actual planks with `3..5 mm` V-chamfer gaps (`5..7` vertical boards per door/shutter, ~250..400 faces, plus 2 horizontal ledges + iron hinge strap boxes + wooden pegs protruding `15..25 mm` at mortise joints). If shuttered, recess shutter slats; if glazed, recess dark leaded-glass pane (`rough = 0.08`, dark interior room box behind, NOT opaque brown wood!).
2. Timber silhouette warpage & Subsurf rebalance:
   - Drop `own_timber` Subsurf from `3` to `1` (saves ~6.8M useless coplanar faces per wall).
   - In `FramedWall` / `Wood` GN, displace beam edges by `3..7 mm` low-frequency bow/twist (`Noise 0.6/m`) + `4..6 mm` adze tool facets along `W`, and vary edge bevel width `4..18 mm` along the beam via `bevel_weight_edge` driven by noise + corner chips.
3. Daub true geometric spalls & panel attributes:
   - Store `panel_v`, `h_above_sill`, `d_frame`, `d_under_beam` attributes in `WallPanel` GN (fixes upper-storey blindness permanently).
   - Displace the existing 31k-face daub mesh along normal in GN (or Material Displacement `Displacement and Bump`) by `-8 to -22 mm` inside L3/L4 spall masks and `-5 mm` at `d_frame < 0.015 m`, and instance actual 3D cylindrical weave sticks (`radius 6..9 mm`, horizontal weavers + vertical stakes) inside deep L4 losses (`coverage 0.03..0.05` near sill rot) instead of trying to fake wattle with `noise 0.025 m stretch z 4` flat shading!
4. Roof shingles (`own_shingle`):
   - Add per-shingle pitch jitter (`+-1.5..3.5 deg` rotation around X), Z-lift curl at bottom edge (`2..6 mm`), and `+-15 mm` tail-line stagger in GN so the eave line and roof plane aren't a single razor-flat textured ramp.

REQUIRES LIGHTING / CAMERA / RENDER CHANGES:
1. Sun azimuth rotated to `18..28 deg` grazing angle on hero wall; `sun_intensity = 0.70`, `world strength = 0.09`, `exposure = -0.9` (restores shadow depth and grazing normal relief).
2. `128 spp` (with Denoise Albedo+Normal passes) for material QA crops instead of `32 spp`.
3. Ground puddle wet-absorption ring (`15..35 cm`) + water micro-ripple bump.


4. WHAT TO MEASURE NEXT TO VERIFY EACH FIX (CONCRETE GATES)

Run these 6 automated numeric checks on the next `960x540` sheet + mesh probe before judging by eye:

1. Bare Lit Daub Patch Texture Gate (same ROI: TR `y=250..365, x=90..230` and BR zoom):
   - Target display luminance `std`: `0.050 .. 0.085` (currently `0.024` — FAIL).
   - Target mean per-pixel gradient `(gx + gy)/2`: `0.010 .. 0.025` (currently `0.0042` in TR, `0.0022` in BR — FAIL).
   - Target 3x3 high-pass residual `hp_std`: `0.008 .. 0.018` at 128 spp denoised, and denoised-vs-undenoised `hp_std` retention ratio `>= 0.65` (proves OIDN is no longer wiping micro-bump).

2. Streak Periodicity / Autocorrelation Gate (L7 drip zone ROI):
   - Compute horizontal 1D autocorrelation `R(dx)` of luminance averaged vertically over the top `40 px` below the eave.
   - Secondary peak `max_{dx in 8..80 px} R(dx)` must be `< 0.20` (currently detail-1 0.10 m noise creates periodic comb peaks), and vertical profile `mean_lum(dy)` from eave downward must fit monotonic exponential recovery (`R^2 > 0.85`), NOT a flat step band ending at `Z = 2.45 m`.

3. Upper-Storey Causality Gate (Mesh Attribute Probe):
   - Verify on `tall_wall_upper` evaluated daub mesh: `min(h_above_sill) < 0.02 m`, fraction of daub area with perimeter/sill weathering mask `> 0.5` is `0.08 .. 0.22` (currently `0.000` for L3/L4/L6 because world `Z > 2.30 m`).

4. Roughness & Normal Slope Distribution Gate (AOV / Shader Probe):
   - Output `Roughness` AOV and `dot(N_shaded, N_geom)` AOV on the close view:
   - Daub `Roughness` p95 - p5 must be `>= 0.30` (currently `~0.12`).
   - Timber `Roughness` p95 - p5 must be `>= 0.28`, with `timber_beam` display `lum_std >= 0.055` (currently `0.022`).
   - Fraction of daub pixels where `arccos(dot(N_shaded, N_geom)) > 15 deg` must be `0.06 .. 0.18` (spall lips, mortar joints, crack grooves; currently `< 0.01`).

5. Geometry Efficiency & Silhouette Deviation Gate (Evaluated Depsgraph):
   - `long_wall` total evaluated faces `< 900,000` (down from `7,298,848`), with daub vertex displacement `p5..p95` spanning `>= 8 mm` (currently `0.0 mm` from material damage).
   - Window face count `>= 350` per window (up from `96`), maximum reveal recess depth `>= 0.08 m` (up from flush `0.0 m`).
   - Timber beam silhouette edge straightness residual (RMS distance of outer beam edge vertices from best-fit line) `= 2.0 .. 6.0 mm` (currently `0.0 mm`).

6. Global Lighting & Dynamic Range Gate (Close View):
   - Direct lit daub median luminance vs under-deck shadow median luminance ratio `>= 3.2 : 1` (currently `0.709 / 0.460 = 1.54 : 1` — washed-out ambient fill).
   - Global p5 `0.04 .. 0.09`, p50 `0.42 .. 0.52`, p95 `0.80 .. 0.88`, clip `= 0`.
