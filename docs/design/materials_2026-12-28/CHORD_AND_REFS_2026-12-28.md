# The chord and the references (28 Dec 2026)

The owner (28 Dec): geometry, material, lighting and texture are the chords of a good render, together with framing
and cinematography: these five work together. Learn it from Creative Shrimp.

The references supplied:
1. Creative Shrimp, Cinematic Lighting for 3D Environments: The Monastery Dungeon
   https://www.creativeshrimp.com/cinematic-lighting-3d-environments-monastery-dungeon.html
2. Creative Shrimp, Cinematic Lighting Remastered for Blender 5.x (course changelog)
   https://www.creativeshrimp.com/cinematic-lighting-remastered.html
3. Creative Shrimp, One Simple Technique: Reverse Key (upstage) Lighting
   https://www.creativeshrimp.com/reverse-key-lighting-tutorial.html
4. Creative Shrimp, Outdoor Lighting in 3D: is there a magic formula (video; directions, blocking, aerial perspective)
   https://www.creativeshrimp.com/outdoor-lighting-in-3d.html
5. Artvox, "I Use Blender To Create This Environment" (the bar: Water House, golden hour)
   https://www.youtube.com/watch?v=Rm8XzjwpkAg  (video streams are behind YouTube's bot wall here; read from the poster
   frame: weathered timber, peeling plaster, terracotta, rough stone with damp stains, water, low warm back light,
   cool sky fill, haze, clouds; the same qualities as our own reference frames k_1380, ref_hero_beam, ref_hero_longwall)
6. Our own reference crops (out/room/claude_pkg/reference): k_1380.jpg, ref_hero_beam.png, ref_hero_longwall.png,
   ref_1830_openings.png, s_1810.jpg, s_1830.jpg (the medieval house asset: pale sun-dried buff timber with dark
   recessed grain; ash-grey daub with soot halos around openings, buff patches where it fell, damp low; rubble stone
   footing with moss; pale overlapping shakes).

## What the Creative Shrimp material says (the rules we adopt)

Lighting (object):
- Reverse key (upstage): the key sits behind the subject, the camera looks into the shadow. Highlights outline forms,
  shadows wrap toward the camera, depth appears. Front key flattens (it shows albedo, not shape).
- Hard light + grazing direction: shape definition through the terminator and micro-shadowing of surface relief.
- Light ratios named and measurable (15:1, 2:1): measure pixel intensity, do not eyeball.

Lighting (environment, the inverted sphere):
- The space is lit, not the object: describe the SPACE: falloffs (spherical: point/area; directional: sun, shafts),
  compositional 2D light masses, front vs back light.
- Back light works like a depth pass (hierarchy by distance); front light like a diffuse colour pass. Neither alone.
- Motivation chain: every light is caused by something in the scene (sky, an opening, a bounce). Reduce the world
  light first, then choose the openings that tell the story. Layered: sky -> areas -> sun -> fake-GI bounces -> GI ->
  probes -> haze. When the lights disappear and the place just looks lit, it works.
- Atmosphere (haze/volume) enhances every light falloff and makes shafts legible.
- Four traits test: non-flat, a composition idea, moody, realistic (motivated).
- View transform matters: compare AgX / ACES / Khronos; then post (compositor, Tune Image), contrast, grade.
- Interiors (our house): a room is an inverted sphere; light each bay by its openings, bounce warm inside, keep the
  light direction motivated by the sun outside.

The chord (the owner): the material cannot carry the image alone.
- Geometry: real micro-geometry (bevels, worn edges, chips, uneven plank widths, rough-hewn silhouettes, debris with
  contact).
- Material: layered (base, dirt, damp, loss), attribute-driven masks from the geometry and the erosion.
- Lighting: reverse key, warm/cool, falloff, haze.
- Texture: multi-scale (micro porosity, meso grain/patches, macro stains/runoff) with orientation and scale from the
  reference (mm).
- Framing/cinematography: foreground/mid/back, grazing angle, look into the light.

## The derivation subsystem (materials derived, not authored by eye)

Per part and surface:
1. Reference: ref_measure (scripts/ref_measure.py) on the reference crop: k-means colour clusters in linear RGB with
   coverages, luminance percentiles, detail energy, spectrum peaks (feature size in m with the known px/m), gradient
   orientation (grain/streak direction).
2. Geometry: the part's own attributes (grain axis, plank width, wear, erosion masks, exposure, height) choose where
   each measured layer goes; a number measured on the reference gets a measured tag in the claim.
3. Compile: matclaim (claim -> nodes; the BL_Layer group; attribute fields; coverage; relief).
4. Fit: matlight (roughness and metal fitted from two renders, error bars).
5. Verdict: render in RENDER MODE (Cycles for the check, EEVEE for the fast loop), the same chord (geometry + light
   rig) as the reference, then compare numbers against the reference (cluster colours, luminance spread, detail
   energy). Viewport shading is not evidence.
6. Library: the derived claims per surface are the library: families (timber, daub, shake, stone, ground) with slots
   (colour pair, coverage, field sizes, relief, roughness, metal), filled by the measurements.

## First measurements (28 Dec; scripts/ref_measure.py, box on the house area)

ref_hero_beam.png (1020x690, box 100,70,630,655):
- clusters: #3e3531 linear (0.048, 0.036, 0.031) cov 0.733; #988574 (0.315, 0.233, 0.175) cov 0.131; #c9b198
  (0.586, 0.441, 0.312) cov 0.136
- luminance p05/p25/p50/p75/p95: 0.002 / 0.024 / 0.041 / 0.163 / 0.481
- detail energy 0.854; spectrum peaks 3..7 cycles (the crop's dominant feature sizes: 1/(3..7) of the crop box)
- read: 73 percent of the crop is dark recess/shadow (the reference is a dark, contrasty lighting); the timber's
  sunlit albedo sits at the pale sand line (#988574..#c9b198), not a saturated brown.

ref_hero_longwall.png (same box in this run; a proper box and px/m come with the camera solve):
- clusters: #3a3431 linear (0.043, 0.034, 0.031) cov 0.636; #6e635d (0.155, 0.124, 0.110) cov 0.284; #9f8e84
  (0.345, 0.272, 0.230) cov 0.079; detail energy 0.629.
- read: the daub's measured albedo is an ash grey-brown, and most of the crop is again shade/soot.

## What was wrong up to here (honest)

- The lab terrain material is a mask demo (5 broad colour layers from the erosion attributes), no micro detail, no
  normal/roughness variation, wrong debris (white specks), and the first render had a flat grey world and a front
  sun: IGI 2, not a chord render.
- Lighting-only change (materials_v2.blend: warm low sun as reverse key, sky, cool fill, AgX Medium High Contrast)
  still reads flat because the geometry has no micro form, the material no micro texture, and the haze/composition
  are absent. The chord is missing four of five strings.
- The Artvox video could not be downloaded (YouTube bot wall: yt-dlp gives audio or storyboards only); its poster
  frame and description were read.
