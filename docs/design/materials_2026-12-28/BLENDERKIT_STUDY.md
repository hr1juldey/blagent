# BlenderKit procedural material study (28 Dec 2026)

Pulled 36 free procedural materials through the Blendkit client (search API + the client's
/wrappers/get_download_url; the raw API refuses without the client token): wood, ground, stone, plaster,
roof tiles, water, moss. Folder: ~/.hermes/cache/scratch/sl_bk (summary.json has every file's stats).

## Size of the family (first read of all 36)

- wood: Old Cabin Wood Floor Planks 256 nodes (7 noise, 3 voronoi, 13 ramps, 16 mixes), Rustic Wood Planks 302,
  Ultimate Procedural Wood Shader 809 (23 noise, 51 ramps, 77 mixes), Old Trunk Vintage Wood 603, Procedural
  Worn Wood 77 (+2 image textures), Burning Smouldering Wood 234, Peeling Painted Antique Pine 204,
  parquet x3 68, Procedural wood 46, Wood procedural 11.
- plaster: Painted Plaster Wall (Procedural) 20 nodes, Black painted plaster wall 20.
- ground: Procedural Dirt 21, Procedural Mud 62, Procedural Mud with water 54, Dry Cracked Clay Soil 14 (image
  textures), Grass lawn 13, Procedural Grass 9, Procedural Moss 66 and 18.
- rock/stone: Procedural rock wall 23, Wall Rock Procedural 109 (10 noise, 4 voronoi, 24 mixes).
- roof: Procedural roof tiles 37, Procedural Terracotta Roof Tiles 21.
- water: Realistic procedural water 8, Procedural water 6 (one noise + bump).

## The architecture they share (traced in the node trees)

1. A surface is a STACK OF NAMED LAYERS, each = mask -> colour mix and -> height. Old Cabin Wood Floor
   Planks names them in the nodes: Mix_SeamDark / Ramp_SeamCrevice, Mix_MouldCore (x0.88), Mix_MouldOuter,
   Mix_RotChecksDark; the base colour is a chain of mixes, each gated by a colour ramp with NARROW thresholds
   (0.12..0.62 for the seam crevice; 0.77..1.0, 0.29..1.0, 0.25..1.0 in the concrete): masks are near-binary.
2. ONE BUMP PER SURFACE from a summed height: Normal <- Bump_SingleUnified (strength 1.0) <- Math ADD
   BumpTotalHeight (the sum of all the layer masks; negative contributions for crevices/cracks). Bump
   distances: 0.005-0.02 for grain-scale wood, 1.0 with strength 0.1-0.3 for macro (concrete, rock, glass).
   Painted Plaster stacks three bumps: (0.25, 0.15) + (0.12, 0.02) + (0.08, 0.5).
3. Roughness is mapped from the SAME masks (MapRange / mixes), not left constant.
4. Painted Plaster Wall (20 nodes): colour = HueSaturation <- ColorRamp(0.20, 0.65, 0.90) <- Mix(Noise 8/8,
   Wave) ; roughness = MapRange of the noise; normal = Bump (0.08, 0.5) whose Height is a tight ramp
   (0.00..0.05) of Voronoi DISTANCE_TO_EDGE (scale 8): the cracks are the bump, thin and sharp.
5. Noise detail is high (6 to 10; 15 in the concrete), scales 2 to 150; Voronoi DISTANCE_TO_EDGE is the
   crack/dent maker everywhere; Voronoi F1 colour is the per-piece random tone (boards, stones, cells).
6. Colour variety comes from mixing 3-5 palette entries picked by the masks (plaster 3 stops; concrete 4
   colours + 4 roughnesses), never a single two-colour gradient.

## What this means for ours (the changes queued)

- Daub: follow the 20-node plaster: 3-stop colour ramp over noise+wave, roughness via MapRange, cracks as
  a tight Voronoi edge ramp feeding a bump (done in v13 as daub9; keep the mask-stack pattern for stains,
  leaks and the exposed daub patch).
- Wood: rebuild after Old Cabin: board index via white noise (per-board tone), wave+noise grain stretched
  along the member, then layers: seam crevice (gap darkening, ramp), mould in the seams (outer + core, the
  core at 0.88), rot checks (dark splits), edge wear; one Bump from the summed height, roughness driven by
  the same masks. Per part the grain axis and the palette (posts, deck grey, floor pine, door, window).
- Stone: rock wall file (23 nodes: 2 noise, 1 voronoi, 4 ramps) + the Wall Rock (109 nodes) for the layered
  version; mortar/crack via Voronoi edge; per-stone tone via Voronoi colour.
- Ground: Procedural Mud with water (54 nodes) and Procedural Moss (66) for the damp and moss logic.
- Roof: Procedural roof tiles 37 nodes (rows + per-tile tone).
