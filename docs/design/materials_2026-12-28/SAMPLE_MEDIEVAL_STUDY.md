# MedievalHouses_Sample.blend — what the sample does (studied 28 Dec 2026)

File: /home/riju279/Downloads/MedievalHouses_Sample.blend (360 MB, Blender 5.3.0). Read with
blend_study.py (study JSON: ~/.hermes/cache/scratch/mh_study.json) plus a deeper in-process read of
`Plastered wall` and `Wood planks`.

## Numbers

- 50 objects, 16 meshes, 23,080 polys (24,685 verts), 9 materials (8 in use), 0 armatures, 0 lights, 0 cameras.
  House bbox 12.0 x 18.8 x 9.4 m; collection House_01 (50 objects).
- Modifiers: 49 x NODES `Smooth by Angle` (shade smooth by angle), 4 x MIRROR; nothing else. No bevel, no
  subdivision, no displacement modifier, no GN scatter.
- 45 of 50 objects are under 200 polys each (doors 80 verts, windows 256 verts, shutters 296 verts with real
  slats); the one heavy mesh is the rope run (19,200 polys). Detail is MODELLED geometry, not texture.
- 49 of 50 objects have TWO UV layers: `Default` (tiling) and `Mask`. The single UV-less object is the rope.
- 31 images, packed in the file (4K; ambientCG PBR sets: Color, NormalGL, Roughness, Displacement, AO; some
  4096x2048, some 4096x4096) + 4 custom 4096x4096 mask PNGs: LowerWalls_Masks, RoofMedium_Masks,
  WoodenFormation01_Masks, WoodenFormation02_Masks. One roughness image (Old_Plaster) is missing (size 0,0).

## The material recipe (traced in `Plastered wall`; the other seven follow it)

1. Base PBR set on UV `Default` through Mapping (scale 1, 2, 2) -> Reroute -> every texture: Bricks096
   Color, NormalGL -> Normal Map (tangent, strength 1.0), Roughness, Displacement, AmbientOcclusion.
2. Overlay PBR set (Concrete035 Color/Roughness/Displacement = the plaster) on the same tiling.
3. MASK set on UV `Mask`: LowerWalls_Masks.png (Non-Color) -> Separate Color; each channel -> its own
   Color Ramp with TIGHT stops: Red 0.00 -> 0.29 (gate 1), Green 0.25 -> 1.00 (gate 2), Blue 0.00 -> 0.29
   (gate 3). A fourth Ramp (0.06..0.37..0.85) is a 3-colour palette (0.04,0.05,0.02) (0.23,0.23,0.13)
   (0.18,0.20,0.08) = dark moss/earth tones.
4. The same masks drive ALL THREE channels: colour (Mix MIX/MULTIPLY/OVERLAY + Hue/Saturation tint),
   roughness (Mix of the two roughness maps), height (Mix of the two displacement maps -> Bump).
5. Normal: Normal Map.Color -> Bump.Normal input (chained); Bump.Height = mixed displacement; Bump
   Strength 0.5, Distance 0.1 (10 cm), height maps are full-contrast textures.
6. Each surface is therefore TWO COMPLETE LAYERS (brick under, plaster over) + an authored 3-channel mask
   that decides where the second layer is gone, where damp/moss sits, where the third tone (soot/stain)
   shows. The mask is painted in its own UV space, per object, so it is not tiled with the surface.

Per material:
- Plastered wall = Bricks096 + Concrete035 + LowerWalls_Masks.
- Log wall_roof medium = Planks023B + Concrete035 + RoofMedium_Masks.
- Roof shingles_roof medium = RoofingTiles003 + mask ramps (RoofMedium_Masks), single set.
- Rope = Rope001 (2K) + RoofMedium_Masks.
- Wood planks (and Wood planks_roof medium) = PaintedWood008C + LowerWalls_Masks / RoofMedium_Masks.
- Wooden formations 01 / 02 = PaintedWood008C + WoodenFormation01/02_Masks (the timber frame, 18+9 objects).

## Judge: why it reads right

- Every surface is a complete material (albedo + its own roughness + its own height + its own normal) and
  the mask blends COMPLETE looks; the colour never loses its normal/roughness/height coherence.
- Palette values are physically plausible (their moss ramp is 0.04..0.23 linear, not a stylised green).
- Contrast comes from the Normal Map into the Bump chain, not from one flat bump.
- The masks are tight (0 -> 0.29, 0.25 -> 1.0), so boundaries are crisp where the paint is gone.
- Fine detail is geometry (slats, frames, rope coils); the textures carry surface, not the form.

## What we adopt, under our rule (NO image textures, procedure only)

1. TWO LAYERS PER MATERIAL, complete: Layer A + Layer B, each with procedural colour, roughness, height;
   one mask set blends all three channels together. (Our present own_* materials are single layer with
   colour mixes; this is the structural change, and it matches the consult's two-shader advice.)
2. A three-channel PROCEDURAL mask set per material (R, G, B), each channel through a tight ramp: the
   sample's painted PNGs become our world-space and attribute masks (placement/causes in the harness:
   low band, edge, under-eave; terrain attributes on the ground; per-board/plank fields on the wood):
   - Plastered wall: R = plaster lost, brick/daub core shows (coverage 0.22); G = damp + moss 0..0.5 m;
     B = soot/stain under the eaves and sills.
   - Timber/log wall: R = old limewash surviving between timbers; G = damp/silver at feet; B = soot
     under the roof line.
   - Roof shingles: R = moss in the joints (shade + damp), G = per-tile tone, B = worn/torn tabs.
   - Rope and frames: R = moss, G = damp, B = wear.
   Each mask gates colour (palette ramp of 3 values inside the physically plausible band 0.04..0.28),
   roughness (mix of two roughness values) and height (mix of two heights) together.
3. Micro-normal into Bump.Normal (the Normal Map -> Bump.Normal chain): our two-bump chain already does
   this; the Bevel node normal goes into the first Bump's Normal, as the consult says.
4. Add `Smooth by Angle` (30 deg) to our meshes (the sample's only modifier) instead of relying on raw
   smooth/flat; keep bevels for edges as the geometry pass does.
5. Detail parts are MODELLED: our shutters, windows, doors must be real meshes (slats 296 verts, frames
   256, door 80 are cheap numbers) - a geometry-detail pass before more shading (plan G1).
6. The mask needs its own, non-tiled coordinates: we add a second UV layer `Mask` computed from world
   position (box projection) so bands and streaks stay in metres while the surface tiles.
7. Where the sample uses ambientCG 4K sets we use the BlenderKit procedural studies (same layer
   architecture) - never an image file in the file we ship.

## Renders pulled from the sample (28 Dec; sun + sky added in memory, nothing saved)

5 views, 3.2 s each: /home/riju279/.hermes/cache/scratch/mh_render/{hero,plaster,shutter,roof,timber}.png.
The plaster close-up reads: troweled/pitted plaster, chipped edges, hairline cracks, a spalled pocket at
the top exposing aggregate in dark mortar, rust/earth/soot stains, damp streaks, algae/lichen tones; the
wood frame has grain, splits, knots, grime. The look is authored damage + fine surface, not big relief.

## Measured statistics (the input -> output correlation the sample carries)

Masks (the sparse part: most of the surface is the base layer):
- LowerWalls_Masks: R mean 0.14, >0.5 only 14%; G mean 0.53, >0.5 49%; B mean 0.10, >0.5 3%.
- RoofMedium_Masks: R 0.07 (>0.5 6%), G 0.40 (35%), B 0.12 (3%).
- WoodenFormation01_Masks: R 0.11 (10%), G 0.42 (38%), B 0.11 (2%).
So each mask channel is a tight, sparse mask (3-49% coverage), not a cloud.

PBR maps (linear values, 4K):
- Concrete035 (plaster): colour mean 0.517/0.511/0.475, std 0.082, colour gradient 0.033/px;
  roughness mean 0.476, std 0.076, p5-p95 0.353-0.608, grad 0.025/px;
  displacement mean 0.584, std 0.074, p5-p95 0.463-0.702, grad 0.031/px.
- Bricks096: colour 0.430/0.409/0.305 (std 0.085); roughness mean 0.584 (0.494-0.702); displacement
  mean 0.679, std 0.086 but grad only 0.002/px (low-frequency only).
- PaintedWood008C: colour 0.413/0.278/0.193 (std 0.049, grad 0.015); roughness mean 0.575, std 0.033
  (0.518-0.624), grad 0.009; displacement std 0.026, grad 0.003.
- RoofingTiles003: colour 0.221/0.228/0.220 (std 0.063, grad 0.011); roughness mean 0.683, std 0.176
  (0.447-0.996), grad 0.031.
Reading: the maps are LOW-AMPLITUDE (std 0.05-0.09) and DENSE (0.01-0.03 per px at 4K = mm-cm grain),
with physically plausible means (0.2-0.5 linear). The drama is in the sparse masks and the palette, not
in the base noise. The same mask moves colour, roughness and height together.

## What stops us doing this without images (answer to the owner's question)

Nothing about the input type. What is missing is the correlation:
1. Masks: ours are wide soft ramps over everything (coverage ~50-100%); the sample's are 3-14% sparse
   tight features. Ours need authored causes (low/edge/under-eave/joint/shade) and narrow ramps.
2. Complete layers: colour, roughness and height in ours come from different noises; the sample drives
   all three with the same mask from one complete layer (own albedo, own roughness, own height).
3. Density and amplitude: our bumps were carried by a few metre-scale noises; the sample is dense
   mm-cm grain at std 0.05-0.09 plus a low-frequency displacement layer (grad 0.002/px).
4. Palette: sample means sit at 0.2-0.5 linear for base materials and 0.04-0.23 in the mask zones; our
   whites were up to 0.85.
Matching these numbers (and re-rendering to compare) is the procedural route to the same output.
