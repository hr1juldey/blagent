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
