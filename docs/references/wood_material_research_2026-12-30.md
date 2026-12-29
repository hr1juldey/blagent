# Wood material research (owner, 30 Dec 2026: "the masks are correct, what is behind them is not")

Online, read the same morning:
1. "The Grain" (openlearn-eg26, Blender 4.5 lesson): Texture Coordinate OBJECT into a Mapping scaled 0.12 along the board
   and 5 across, Noise Texture scale 12 detail 6 roughness 0.62, a two-stop ramp whose stops are FAR apart (0.085/0.042/0.019
   to 0.24/0.125/0.06): "moving the stops together flattens the board into one tone". Object coordinates, never Generated,
   because the grain must not slide with the bounding box. The Wave texture is the version to avoid: parallel lines look
   machined, pushed hard they blotch.
2. "Procedural wood with grain, rings and pores" (pixelpastry, Blender 4.5/5.x): mapping 1/1/0.25 along the plank, a
   ring-warp noise (scale 2) feeding the distortion, a fibre pass (mapping 35/35/1, noise 8, detail 10) multiplied at 0.25,
   roughness from the ring ramp (0.30 to 0.48), barn wood row of the cheat sheet: ramp stops 0.20/0.85, colours 8A8176 to
   3E3730 (both greys), roughness 0.7 to 0.9, bump 0.3 to 0.5. Two faults named: one frequency only, and masks that drive
   colour alone. "Route your mask into at least three inputs."
3. "Layered materials" (rays-blender lesson 42): a mask is a thresholded low-frequency noise with softness; one knob is the
   amount of wear; a second large noise (scale 2) gives the broad colour shift at 0.3.
4. Measured oak (simbiguity, photo-calibrated from polyhaven oak_veneer_01): earlywood linear (0.42, 0.26, 0.13), latewood
   (0.40, 0.25, 0.12): fresh oak's two poles are CLOSE; the contrast of oak comes from pores and rays, not ring colour.
   Weathering (Maderas 2017, twelve months outdoors): oak L* drops 16, gloss drops, Ra rises; earlywood erodes first.
5. Offline: the Sanctus library's SX_wood (74 nodes): a 512 px albedo read at three mappings (0.4, 10, 33.3) so the
   pattern appears at macro, mid and micro scale, four noises, seven ramps with HARD thresholds (0.70/0.78, 0.90/1.0)
   used as masks into seven mixes. Layered, three frequencies, masks driving mixes: the same doctrine.

What we did wrong (the configuration, not the masks): the grain was a Wave in WORLD space at one frequency; the silver
layer was one metre patches mixed at 0.22 grey; the colour-patch ramp was fed a raw noise Fac, which lives within
0.46 to 0.54, so its stops were never reached and the board stayed one pale tan; nothing read the torn surfaces.

The configuration now (grounding.wood_weathering):
- Object coordinates, a Mapping at 0.06 along the fibre and 22 across (rings about 3 mm, streaks 10 cm) into a stretched
  noise (14, detail 7, distortion 0.6), through a ramp 0.36 to 0.66 from latewood (0.085, 0.042, 0.019) to earlywood
  (0.30, 0.19, 0.11). A fibre pass at 70 across multiplies on top at 0.6.
- The weathering layer is a mask: a broad noise in object space (2.5 per metre: one or two patches a board) stretched to
  the full range, times the up-facing normal (0.55 to 1), times the knob `silver`; it mixes silver-grey (0.36, 0.345,
  0.32) over the grain and drives roughness (0.55 bare to 0.9 weathered).
- Torn: BL_WoodWear stores the attribute `torn` (1 on the SDF cap and the fibres, 0 on the body); the material mixes fresh
  wood (0.46, 0.30, 0.16) at 0.85 where it is set, and lowers roughness there.
- Algae, checks, damp and polish stay as they were; the coat exists only on bare, hand-polished wood.

Two findings from the probes, same morning (both cost an hour each):
6. The sky. Weathered wood is matte. A base roughness of 0.55 made every up-facing surface mirror the sky: the treads read
   as cream whatever the grain under them, while the posts, facing the dark ground, read as perfect. Roughness now 0.78
   bare, 0.92 under the silver, 0.7 on torn wood, 0.6 only on the hand-polished band. A material probe on a glossy plane
   is worthless: the same static sky reflected in every run and hid every change.
7. The network already carries the per-member grain space as attributes: `grain_dir`, `member_axis`, `ring_phase`,
   `earlywood`, `end_grain` on every vertex. The owner's word ("group parts of the geometry together; the internal scale of
   each component has to be fixed") is that space. The next step for the family: one wood material for the whole stair that
   reads `grain_dir` for the stretch axis instead of a fixed x/y/z per material, with the member's own size setting the
   ring frequency. Until then the treads (x) and the posts (z) carry two copies of the material.
Also: the Noise Texture's Distortion on a heavily stretched lookup smears 3 mm lines into 3 cm blobs; the wander of the
lines comes from 4 mm of low-frequency noise added to the coordinates before the stretch, never from Distortion.
