# FILM BLOCKOUT MASTER PROMPT - Hitch (Munshi Ghat + Millennium Park)
Version 1.0, 30 Dec 2026. Owner-mandated. This document is the goal. Every
working session on the film blockout starts by reading this file from top to
bottom, states in its first line which loop number it is, and works only
inside the procedure written here. Nothing in this file may be skipped, and
nothing may be deleted. Append-only except for the LOOP LOG at the end.

HOW TO LOOP THROUGH THIS DOCUMENT
1. Read sections 0 to 11. Do not skim.
2. Run the PRE-FLIGHT (section 8.0). If a pre-flight item fails, fix it first;
   nothing else runs on an unchecked base.
3. Work exactly one loop per session unless told otherwise. One loop =
   one shot (or one build asset) taken through the full procedure to a gate
   verdict. Write the loop record (section 10) before doing anything else.
4. Every loop ENDS with a recorded verdict: PASS, FAIL, or BLOCKED, each with
   the numbers that produced it. A loop without a verdict is not finished.
5. When the owner interrupts: answer the owner first, then write the loop
   record, then stop or continue on his word.
6. Never re-open a PASSED loop unless a later gate invalidates it; record
   the invalidation as a new loop.

====================================================================
SECTION 0. THE VERDICT THIS WORK IS RECOVERING FROM
====================================================================
Owner, 30 Dec 2026, verbatim fragments (the ruling on our first blockout):
  "Claude itself tried to pass. Look at the scenes that they've made. These
   are blockout level things but they are not even good enough. Yours is
   below good enough. Yours is below, negative, below average. So whatever
   you have made doesn't even count as proper work at this point of time.
   Nothing matches, nothing works. At least the blockout level should be
   like the blender film, the scenes that I have given you. Even that is low
   quality."
  "I think you should be using SAM3D or any mo- kind of model for image and
   reference segmentation first. I don't think you even can watch or see the
   things that you are modeling. You have zero regards towards what you are
   doing. I think you should use segment anything model in some way or the
   other to see and properly figure out what is happening."
  "It can be recovered. ... Record all your failures because whatever you
   made, everything is a failure. Not because they are bad, but because you
   cannot even, you fail to, visually, check what the things would have been
   versus what you have made. Even at low poly based modeling, your quality
   of execution is very poor. ... But yours is worst till now. But we have
   some amount of hope: make a 30,000 token checklist anthropic based
   master prompt, composed as a goal with proper camera solution and prompt
   and mathematics, so that this can be aligned. If you cannot align the
   camera, if you cannot understand what you are seeing versus what you are
   drawing, then there is no hope. ... You can get access to the segment
   anything module 2D and 3D version ... it will give you camera solution
   properly. You use that. ... First you try again once with mathematics.
   But before trying you write the whole 30,000 token prompt. Every time you
   will loop through that prompt to go forward. Currently you couldn't even
   do proper mock-up creation or stand-in creation or gray boxing."

THE TWO THINGS THIS WORK MUST FIX, STATED POSITIVELY
A. SEEING: every claim about "what is in the frame" must come from a
   measurement of the reference image (SAM2 masks, colour statistics, pixel
   coordinates) and a measurement of the Blender scene (projection of known
   vertices, raycasts), never from a prose description produced by a vision
   language model and never from memory of what the shot is "probably" like.
B. HAVING A SCENE: the Blender file must contain a real blockout (parametric
   parts, geometry node kits, materials, lights, one scene per shot) at the
   level measured in the owner's reference blend, not boxes.

====================================================================
SECTION 1. FAILURE RECORD (append-only; every failure is evidence)
====================================================================
Each entry: what was done, what was claimed, what was measured later, root
cause class, the law that prevents a repeat. Class codes:
  F-SEE   claim about the picture made without looking or from a VLM prose
  F-MATH  wrong formula or wrong sign or coordinate convention
  F-GEO   geometry or transform mistake in the scene
  F-TOOL  code, API, environment or stale-state mistake
  F-STD   quality far below the stated standard (box massing, no materials)
  F-PROC  process mistake: claim made before verification, wrong file, etc.

FR-001 F-STD. First blockout file (out/film/hitch_film.blend): 254 objects,
  218 meshes made of boxes and slabs only, 0 materials, 2 lights, 10 node
  modifiers, about 3.9k evaluated vertices, 3 scenes (MASTER, Munshi_Ghat,
  Millennium_Park). Claimed as "blockout complete, cameras placed".
  Owner: "nothing matches, nothing works ... below, negative".
  Law: a blockout is judged against section 2, never against its own
  description.

FR-002 F-SEE. "Camera fit" verdicts were issued from reading 480x270
  flat-colour side-by-side images with a vision language model. The same
  shot was called ok and wrong on different reads (KF-07 first ok, then
  "opening distorted"; KF-27 VLM "wrong: distorted opening" while the
  measured lip fraction was 0.34-0.36 against the reference 0.32-0.38).
  Law: a VLM prose read of a render is not evidence of alignment. Use the
  mask and projection numbers of section 5 and 6.

FR-003 F-MATH. A hand-derived forward vector model was used for yaw when
  planning placements; it was only right at yaw = -90. Actual Blender
  convention: forward = (-sin yaw, cos yaw), screen right = (cos yaw,
  sin yaw), yaw = heading - 90 (heading CCW from +X). KF-26 was placed
  facing the wrong way and the "palace" read off the render was the
  pavilion wall 0.5 m from the lens.
  Law: every placement is first evaluated with world_to_camera_view or a
  raycast BEFORE any render is made.

FR-004 F-MATH. horizon row relation. pitch_deg(lens, row) = atan((0.5 - row)
  * 756 / (lens / 36 * 1344)) has sign opposite to "row above centre"; and
  its range at 85 mm is only about 11 degrees, which made a step macro and
  a top-down shot impossible through it. A pitch override was added later.
  Law: pitch is set directly in degrees for any shot steeper than 15 deg.

FR-005 F-GEO. The GN_Pavilion math helper dropped a constant whenever the
  first input was a socket (the elif was skipped, Blender's 0.5 stayed in).
  The cutter line started at +2.9 instead of -2.9 and one of seven arches
  was cut. Diagnosed by replicating the graph and re-hanging the output on
  interim sockets (realized cutters 826 verts = 7 cutters, walls 32 verts,
  boolean output 134 = contradiction pointing at positions).
  Law: any helper that takes (socket, constant) puts the constant on the
  second input; any GN output is checked by a vertex/face count against a
  hand-computed expectation.

FR-006 F-GEO. Side arch cutters at pitch 2.2 overlapped by 0.22 m (cutter is
  2.42 wide); the EXACT boolean silently dropped them (only 4 faces facing
  +/-Y). Fixing the pitch to 2.9 gave 874 verts, 445 faces, 82 faces facing
  +/-Y and 67 facing +/-X.
  Law: boolean cutters never overlap, never touch coplanar walls at zero
  clearance; after every change read the face-normal census.

FR-007 F-GEO. single_at() put the height into a Set Position node's Position
  default, which did nothing: pavilion plinth, roof, drum, spire and finial
  all sat at the pavilion origin at z 0 and blocked the interior. Diagnosed
  by raycast from the KF-07 lens and an instance dump. Fix: the Points
  node's own Position input. After the fix the instances read z 0.5, 4.45,
  5.2, 7.95, 10.6 and the four pillars at the corners z 2.6.
  Law: after every GN change dump the instances (depsgraph object_instances,
  matrix_world.translation) and compare with the design table.

FR-008 F-TOOL. object.matrix_world is stale in background Blender until the
  depsgraph is evaluated; a probe read the camera as being at (0,0,0) and
  nearly triggered a false diagnosis. Read .location/.rotation_euler or
  evaluated_get(dg).matrix_world.

FR-009 F-GEO. Five shot cameras (KF-04, 13, 17, 19, 29) were placed inside
  the pavilion footprint (x -6.5..2.5, y -3.5..5.5, walls z 1.0..4.2, roof
  and spire above up to z 10.6). They rendered a blank wall and a VLM read
  called it "missing framing". Raycast from the lens found the cause. A
  sixth (KF-13) was a straight-down camera aimed at the pavilion's own
  finial from above.
  Law: every camera is raycast-tested (centre plus four or more half-frame
  rays) before any fit is attempted; the nearest hit table is the first
  evidence of a shot.

FR-010 F-PROC. The FRAME map missed KF-01, KF-03, KF-05, KF-25 (the four
  solved cameras) and they fell back to r-000, so KF-05's overlay showed a
  ghat wide. Found by a vision read saying KF-05 looked like a ghat.
  Law: every reference lookup is asserted to exist (KeyError, not .get with
  a default) and the caption of the frame is checked against the KF number.

FR-011 F-PROC. Prop placement by arithmetic instead of raycast: the marigold
  was put at z -1.95 while the water surface near the landing edge measured
  z -2.4; the diya sat below the frame at 85 mm; the bowl was on the wrong
  side; the oar was not on the ray at all. All four fixed only after ray
  casts gave the true surface coordinates.
  Law: props are placed on the raycast hit point of the surface they rest
  on, then verified by a ray from the camera centre to the prop.

FR-012 F-STD. The GN_Pavilion arch holes were cut with a raw cutter whose
  clear opening was 1.21 m high at 2.42 m wide (a letterbox), against a
  reference arch taller than wide. Fixed with an Arch Stretch input (1.65)
  giving about 2.0 m clear at 2.42 m wide.
  Law: every architectural proportion is measured from the reference frame
  (pixel ratios converted through the pinhole model of section 5) before a
  cutter asset is accepted.

FR-013 F-SEE. Skyline metric (film_skyline.py) numbers: KF-07 IoU 0.22;
  KF-15 reference has no sky at all; KF-26 first 0.00 then 0.25 after a
  sweep. The metric is a tool, not a verdict: it measures the sky mask only
  and night frames need the night classifier. It never proved a whole shot.

FR-014 F-MATH. The water plane bounding box said z -2..-2 but the actual
  raycast hit was z -2.4 near the landing. Bounding box of a GN-modified or
  rotated object is not the surface height.
  Law: never read a surface height from bbox when a raycast gives it.

FR-015 F-STD. Materials existed only in the overlay render script (flat
  emission colours assigned at render time), not in the shipped blend. The
  owner opened the file and saw uniform grey. 
  Law: what is in the file is what exists. A look that only exists in a
  helper script is not deliverable.

FR-016 F-PROC. Requests to the render fit loop kept being made without the
  scene being rebuilt first (film_gn deletes and recreates pavilion_*
  objects; a build wipes props). Needing to re-run build -> gn -> props in
  that order every time was discovered by loses, not design.
  Law: the rebuild order is build, gn, props, then render checks. Any loop
  that changes a camera only reruns build (which includes cameras) and gn.

FR-017 F-SEE. The VLM read of the whole 34-shot sheet: 7 ok / 24 wrong
  before the fixes, 11 of 17 judged rows ok after. Useful as triage, not as
  a gate. Many "wrong" rows were missing props (flower, diya, bowl, oar,
  hand, person), not camera errors.
  Law: before a shot is judged wrong, separate "camera error" from "prop
  missing" from "asset too coarse" with the raycast and the projection
  numbers.

FR-018 F-STD. The first parametric helper module was written only at the end
  (scripts/film_parts.py: lathe, tube, slab, leaf clump, stone material;
  smoke test baluster 168 verts, rail 36, slab 24, leaf clump 24). Until
  then every object was a cube.
  Law: no new blockout object is a raw default primitive. Build through the
  part families of section 7.

====================================================================
FR-019 F-PROC. A table generator (film_prompt_tables.py) rewrote the master
  prompt from the GENERATED-TABLES marker to end of file; regenerating it
  to update Appendix C wiped appendices E..U (about 40 KB of the prompt).
  Recovered from commit 8fc3313 and the generator limited to a block
  between a start and an end marker comment.
  Law: any generator that rewrites a shared document replaces only a
  marked block with an end marker; verify the file size before and after.
  (This entry names the markers in words on purpose: a literal marker
  string in prose was itself matched by the generator and corrupted the
  file once.)

====================================================================
FR-020 F-GEO (+ F-MATH). LOOP L01 Step F: the KF-01 camera fit against the SAM2 mask targets
  failed to converge (cost 2298.6, max residual 58.5 px from the construction guess; a
  1848-start grid search landed in the same minimum; singular values [7.1, 5.3, 2.4, 0.8, 0.4]).
  Per-anchor residuals bend by class (tower_left -190 px, landing front -439 px, pavilion +119 px
  in row): the blockout place layout (palace/tower/pavilion positions and landing depth) is not
  consistent with the mask-measured reference geometry at any single camera. The layout was
  placed by earlier guesses (FR-011 family), never measured with the pinhole model.
  Law: a camera fit is only as good as the place layout; the layout must be measured from the
  reference masks (column edges at known rows, horizon-row ground depth, known building sizes)
  before anchors are chosen. Do not tune the camera against contradictory geometry.

FR-033 F-SEE (owner correction, 30 Dec 2026): "You are only visually analyzing the reference. You are not recreating it in blockouts and showing it to me... You have to superimpose those things with geometry that will back it." The L02 loops reported mask IoU numbers and VLM reads but never put the blockout geometry over the reference photograph, so the owner could not see where the built mass does not back the photo. Law: every loop report carries the superposition sheet (scripts/film_super.py -> out/film/overlays/<KF>_super.jpg: reference + render class contours, match map red = geometry where the mask has no class, blue = mask where geometry is absent, flat render) delivered in his Firefox.
==================================================================== FR-034 F-SEE (owner correction, 30 Dec 2026): "the colors dont have edges or normals showing up. As the normals and edges and geometry is not showing up in your own scenes, you cannot figure out what to place where. So, actually, you should be coloring your models using normals and edges ... like ambient occlusion, edge mask ... And then you try to compare your work versus the reference work". All reports before this used the flat class-colour render, in which a slab, a ribbed flight and a textured wall look alike. Law: the diagnostic view (normal RGB + bevel edge lines + AO) is in the file (material diag_normal_edge, view layer DIAG with material override in Munshi_Ghat, Millennium_Park, MASTER; scripts/film_diag.py) and the rebuild order is film_build_v2 -> film_gn -> film_props -> film_diag build; the superposition sheet panel 3 is the DIAG render. Owner also named the missing content: steps, slabs, meso-level detail, the alignment of the buildings beside the ghat; high-frequency detail.
==================================================================== FR-035 F-GEO (owner, 30 Dec 2026, verbatim): "The buildings are looking as if they are across the river. They should be attached to the stair cases... The viewpoint from where you are actually looking is actually an intermediate staircase... You failed in both. The staircase that you are showing is okay. The boats that you are showing is okay-ish. The placement of the buildings is wrong." MEASURED CAUSE: in the KF-01 build the flight descends from the camera terrace (z 0) to the waterline P0 (4.66,-28.11) at z -4 and the palace blocks stand at y 14..28, i.e. 42 m of water plane between the flight waterline and the palace front, with the palace base at z 0 = 4 m above the water: the buildings rise out of the river. The reference (r-000 read again this loop): the topmost terrace/flight ends at the palace plinth on the same continuous land at the upper left; water only on the right/lower side; the camera is at the low, water-side terrace, the flights rise away to the upper left. LAW: buildings stand on the land at the head of the flights (same ground, plinth at the top of the steps); the camera of KF-01 is on the low water-side landing, the flight rises away from it; water lies only on the right. A shot may not pass while a building base sits beyond a water plane.
==================================================================== FR-036 F-GEO/F-PROC (owner, 30 Dec 2026, after the L02w rebuild): "you have created an L shaped or V shaped platform and did not match the whole thing. And what is that pink building on one side? Where are you getting these imaginations? ... reference does not allow these things. So you do one thing, you leave it, you cannot do it." The L02w rebuild moved the whole building group by a guessed rigid transform (rotation 152.6 deg about (-15,14) to the terrace front at s -10, t -14) and set the water datum to z 0 without deriving the plan from the street-view panorama / map measurements; the result did not correspond to the reference and was built from invention. Law: a place layout is derived from measured sources (street-view pano, map, frames) with numbers before any placement; no rigid transform or datum is invented to make a frame fit. Owner ruling: stop this line.
==================================================================== SECTION 2. THE STANDARD (measured, not impressionistic)
====================================================================
2.1 The owner's reference blend: /home/riju279/Downloads/blagent_film.blend
  measured with blend_study (read-only, cli-anything backend):
  objects 23459; meshes 5979; materials 103 (procedural node trees:
  ShaderNodeTexNoise x2-3, Math x17-33, Vector Math, Map Range, Bump,
  Voronoi on some); lights 211 (177 POINT + 34 SUN, one sun per shot);
  GN modifiers 3918 (two groups only: KIT_array and KIT_scatter);
  instanced (shared mesh) objects 17704; cameras 34, named KF01..KF33
  (KF33 twice); scenes: ONE SCENE PER KEYFRAME (KF01..KF33 each a scene);
  verts 15,915,016; tris 8,423,570; UV layers 0; smooth shaded 91884 of
  4,197,235 polys; images 2 (env/data).
  Part families by prefix with parameters baked in the object name:
  tube 1042, lathe 704, box 152, arch 98, leaves 53, boat 12, plus 3918
  'kit' instance carriers. Example names: "('arch', 1.0833, 2.139, 0.64)
  ...", "('lathe', ((0, 0), ...". Material names k, k.001 ..; light names
  l, l.001 ...
  KIT_array inputs: Object, Count, A, B (vectors), Scale (vector), plus
  random rotation/scale inputs; KIT_scatter: points + object.
2.2 What this means as requirements for our rebuild
  R1. Every object in a film scene is a parametric part from a family
      (lathe, tube, slab/box, arch, leaves, boat, ladder, flag etc.) built
      at true dimensions with the parameters in the name.
  R2. Repetition is done by geometry node kits (array along A->B, scatter
      on a surface) feeding thousands of instances; never by hand-placed
      duplicates and never by one merged mesh when instances are right.
  R3. Every part family has a procedural material (noise colour variation,
      bump, roughness with wetness), assigned in the file.
  R4. Every shot scene has its sun (direction and elevation from the
      reference shadow/light reading) plus point lamps where the reference
      shows lamps (night shots), and these are in the file.
  R5. One scene per keyframe, each with its camera named as the keyframe,
      so the owner can step through the film in the scene selector.
  R6. Vertex density is not the goal by itself; the goal is that at the
      shot camera the silhouettes, openings, proportions, and the light
      pattern belong to a built scene of the right kind, not to boxes.
  R7. Budget discipline still holds: the whole ghat scene stays under about
      1 M evaluated faces unless the owner approves more; instancing is the
      tool that lets detail exist under that ceiling.
2.3 The bar for "shot aligned" (a shot passes only when all are true)
  G1. Segmentation gate: for every mask class of the shot (sky, water,
      steps, stone faces, boats, foliage, lamp, figures), the rendered
      silhouette class mask at the same resolution has IoU >= 0.75 against
      the SAM2 mask of the reference frame (except classes declared out of
      scope for a blockout, recorded one by one with the reason).
  G2. Anchor gate: at least 6 named 3D anchors per shot (building corners,
      arch springs, step edges, lamp heads, boat ends) project within 2.5
      degrees of arc of their SAM2-measured 2D position, or the residual
      vector is recorded with its size.
  G3. Horizon gate: the horizon row of the render, measured from the water
      mask top edge, is within 2 percent of frame height of the reference's
      water mask top edge.
  G4. Scale gate: for two objects of known real size (step rise, baluster
      height, lamp height), the projected angular size is within 10 percent
      of the reference mask size at the same row.
  G5. Occlusion gate: the raycast table from the camera lists the expected
      first-hit object for at least 9 of 12 sampled rays (grid 4x3), and no
      ray hits an object that the reference does not show there.
  G6. Render gate: the flat-colour render exists, is not empty, and its
      mask census agrees with G1.
  A shot that fails any gate is recorded FAIL with numbers; never PASS on
  prose.

====================================================================
SECTION 3. OBJECTS AND REFERENCES (paths and what is where)
====================================================================
3.1 Reference photographs (concept frames): /home/riju279/.hermes/cache/
  scratch/concept/img/r-000.png .. r-045.png (1344x756 each).
3.2 Caption contact sheets read on 30 Dec: out/film/refcrop/captions_0.jpg
  (frames r-000..r-022) and captions_1.jpg (r-023..r-045). The KF map:
  r-000 KF-01 24 ghat | r-001 KF-05 28 park | r-002 KF-20 85 ghat |
  r-003 KF-25 50 park | r-004 KF-02 85 | r-005 KF-03 50 | r-006 KF-04 35 |
  r-007 KF-06 50 park | r-008 KF-07 50 | r-009 KF-01 dup | r-010 KF-05 dup |
  r-011 KF-08 24 Prinsep colonnade tilt | r-012 KF-09 85 | r-013 KF-10 35 |
  r-014 KF-11 24 | r-015 KF-12 135 | r-016 KF-13 50 | r-017 KF-14 85 |
  r-018 KF-15 35 | r-019 KF-16 135 | r-020 KF-17 50 | r-021 KF-18 28 |
  r-022 KF-19 50 | r-023 KF-20 85 | r-024 KF-21 35 | r-025 KF-22 35 |
  r-026 KF-23 50 | r-027 KF-24 85 | r-028 KF-25 50 | r-029 KF-26 24 |
  r-030 KF-27 135 | r-031 KF-28 28 | r-032 KF-29 35 | r-033 KF-30 28 |
  r-034 KF-31 35 | r-035 KF-32 85 | r-036 KF-33 24 | r-037 KF-34 24 |
  r-038..r-045 character close-ups, no caption.
  There are 34 KF shots (KF-32, KF-33, KF-34 were missing from the first
  list and were found by reading the captions).
3.3 Our blend (the file under rebuild): out/film/hitch_film.blend, branch
  materials-lab, rebuilt by scripts/film_build_v2.py (objects, cameras,
  placements), scripts/film_gn.py (GN_Facade, GN_Flight, GN_Pavilion,
  GN_Run), scripts/film_props.py (prop boxes).
3.4 Tools: scripts/film_seen.py (per-camera objects in frame per group
  rule), scripts/film_check.py (probes), scripts/film_skyline.py (sky mask
  and 8-band profile, night branch), scripts/film_overlay.py (flat emission
  colours + render + side-by-side sheet, OVERLAY_SPP), scripts/film_parts.py
  (lathe, tube, slab, leaf clump, stone_material), scripts/film_overlay.py
  FRAME map (KF-01 r-000, KF-03 r-005, KF-05 r-001, KF-25 r-003 ...).
3.5 SAM2 (2D) installed: venv /home/riju279/Documents/code/sketch-assets/
  .venv (has torch, sam2, sam2._C, cv2, PIL); checkpoint
  /home/riju279/Documents/code/sketch-assets/ckpt/sam2.1_hiera_small.pt;
  config name 'configs/sam2.1/sam2.1_hiera_s.yaml'; usage pattern in
  /home/riju279/Documents/code/sketch-assets/sam_masks.py:
  build_sam2(cfg, ckpt, device) -> SAM2ImagePredictor -> set_image(img) ->
  predict(point_coords=..., box=..., multimask_output=False).
  GPU rule: one GPU user at a time; the GPU was at 1.3 GB used, 0 percent
  util at the time of writing. Run SAM2 on CPU (a 1344x756 frame is fine) or
  only when the GPU is confirmed free; never during a Magnitude serve.
3.6 VGGT-1B (facebook) is cached in ~/.cache/huggingface/hub (camera and
  depth from images). It is a camera-solution prior, not a blockout tool;
  any pose it proposes must be compared with the pinhole fit of section 5.
3.7 The owner's reference blend (the quality bar, read-only):
  /home/riju279/Downloads/blagent_film.blend.

====================================================================
SECTION 4. FOUNDATION LAWS (all apply to every loop)
====================================================================
L1. Numbers decide, pictures cross-check, prose never decides. A claim about
    the picture needs a mask measurement or a projection number attached.
L2. Every camera is test-probed before any render: a raycast table (centre,
    four half-frame rays, a 4x3 grid) listing object names and hit distances.
L3. Screen conventions (Blender, camera rotation (90+pitch, 0, yaw)):
      forward  = (-sin yaw, cos yaw, 0) at pitch 0  (pitch is rot_x - 90 deg,
                 positive pitch = looking up)
      right    = ( cos yaw, sin yaw, 0)
      yaw = heading_deg - 90, heading CCW from +X.
    A camera looking -Y (yaw 180) has screen right = -X.
    A camera looking -X (yaw 90) has screen right = +Y.
L4. pitch_deg(lens,horizon_row) = atan((0.5-row)*756/(lens/36*1344)). For
    steeper shots use the pitch override, in degrees, negative = down.
L5. Stale transforms: never use matrix_world without evaluated_get(dg) in
    background Blender; read .location/.rotation_euler for transforms.
L6. Geometry-node helper calls that take (socket, constant) put the
    constant on inputs[1]; after every change, dump the instance list
    (depsgraph object_instances: object name and matrix_world.translation)
    and the mesh face-normal census.
L7. Booleans with EXACT solver: cutters never overlap, never sit coplanar;
    a cutter that overlaps another is silently dropped.
L8. Any surface height used to place a prop comes from a raycast along the
    camera axis, never from a bounding box and never from a guess.
L9. Rebuild order: film_build_v2 -> film_gn -> film_props. Changing a camera
    reruns build (and gn, because gn deletes and recreates objects).
L10. What is in the .blend is what exists. Materials or colours that only
    exist in an overlay script do not count; the deliverable file carries
    its materials, lights and scenes.
L11. A shipped artifact is shown by opening the file in the owner's Blender
    GUI (flatpak org.blender.Blender <abs path>, display vars from
    /proc/<firefox pid>/environ, window geometry 60 60 1500 940), never by
    describing it.
L12. No new blockout object is a raw default cube. Use the part families
    (section 7).
L13. GPU rule: one GPU user at a time (Magnitude serve, an owner Blender
    render, or an agent job). SAM2/other models run on CPU unless the GPU
    is confirmed idle, and a GPU job that is not the owner's own render
    goes through visual_gate.
L14. Commit every loop to branch materials-lab on the blagent repo with the
    loop record inside the commit message body; push. The design docs are
    append-only.
L15. No claim of "done" without the gate numbers of section 2.3 in the loop
    record.

====================================================================
SECTION 5. THE MATHEMATICS OF THE CAMERA (this is the base)
====================================================================
5.1 Pinhole model, Blender defaults.
  Sensor fit HORIZONTAL, sensor width 36 mm. Image 1344x756 (aspect a =
  756/1344 = 0.5625).
  Focal in pixels:  f_px = lens_mm / 36 * 1344  =  lens_mm * 37.3333.
  Principal point (cx, cy) = (672, 378).
  For a point P (world, metres), compute in camera space:
      Pc = R^T (P - C),  where R = Rz(yaw) Rx(90deg + pitch)
  If Pc.z >= 0 the point is behind the camera.
  Screen fractions:  x = 0.5 + (Pc.x / (-Pc.z)) * (f_px / 1344)
                     y = 0.5 - (Pc.y / (-Pc.z)) * (f_px / 756)
  (Blender: world_to_camera_view gives the same x, and 1 - y for the row.)
  Inverse: a pixel (px, py in pixels from top-left) is the ray
      d_cam = ((px - 672)/f_px, -(py - 378)/f_px * 1.0, -1)  normalized
      d_world = R @ d_cam.
5.2 Angles that the lens fixes (half field):
  horizontal half-angle = atan(18/lens).  Values: 24mm 36.87 deg, 28mm 32.74,
  35mm 27.22, 50mm 19.80, 85mm 12.06, 135mm 7.63, 70mm 14.42, 30mm 30.96,
  40mm 24.23, 45mm 21.80, 65mm 15.49.
  vertical half-angle = atan(18*0.5625/lens) = atan(10.125/lens):
  24mm 22.90, 28mm 19.88, 35mm 16.13, 50mm 11.45, 85mm 6.79, 135mm 4.29.
5.3 The horizon row equation (the single most used relation).
  With the camera level (pitch 0) the horizon sits at row 0.5 of the frame,
  always, whatever the lens. With pitch p (rad, up positive) the horizon
  sits at row:  row_h = 0.5 - tan(p) * f_px / 756   (exact; f_px = lens * 37.3333).
  A superseded draft line read row_h = 0.5 - (756/f_px) * tan(p) (inverted);
  it is removed. Inverted: tan(p) = (0.5 - row_h) * 756 / f_px.
  So, measuring the horizon row of the reference frame (top of the water
  mask at the far edge) gives pitch directly:
      pitch_deg = degrees(atan((0.5 - row_h) * 756 / (lens * 37.3333))).
  Worked examples: lens 50 (f_px 1866.7), horizon at row 0.44 gives pitch
  +6.4 deg (up); row 0.56 gives pitch -6.4 deg (down); lens 24 (f_px 896)
  row 0.5 gives 0; row 0.0 gives +22.9 deg; lens 135 (f_px 5040) row 0.42
  gives +5.4 deg.
5.4 Height from the horizon and a known floor line.
  For a vertical object standing on a ground plane at distance D, with
  camera height h above that plane, the ground contact row (where the
  object meets the plane) and the horizon row give:
      h / D = tan(elevation of the contact ray) = (0.5 - row_contact)*756/f_px
  so with the horizon at row_h and the contact at row_c:
      h = D * [ tan(p + atan((0.5-row_c)*756/f_px)) ... ]  -- simpler exact
  form: the vertical angle below the horizon to the contact point is
      atan((row_c - row_h)*756/f_px)   (valid for small pitch, exact when
      pitch enters through the direction cosine; use the inverse ray of 5.1
      for the exact number).
  In practice: compute the inverse ray, intersect with z = floor, read D.
5.5 Scale from apparent size.
  An object of height H standing perpendicular to the axis at distance D
  subtends (in pixels)  s_px = H * f_px / D  (when D >> H), i.e.
      H = s_px * D / f_px.
  Worked: a 2.0 m arch at 6.4 m with lens 50: s_px = 2.0*1866.7/6.4 = 583
  px = 0.77 of the frame height - matches the measured reference opening
  0.08..0.85 (0.77). A 4.0 m lamp post at 20 m with lens 28 (f_px 1045):
  209 px = 0.28 of frame.
5.6 Horizontal placement from the yaw.
  A landmark at world (X,Y) seen from camera (Cx,Cy) has heading
  phi = atan2(Y-Cy, X-Cx) and appears at screen x = 0.5 + tan(phi - yaw_head)
  * f_px / 1344, where yaw_head = yaw + 90. (Exact form: use 5.1 with the
  world point.) A point at the centre of the frame means the camera points
  at it: yaw = atan2(Y-Cy, X-Cx) - 90.
5.7 The fitting problem, stated once and for every shot the same way.
  Unknowns: camera position C (3), yaw psi (1), pitch p (1). Lens is FIXED
  by the caption of the frame (never fitted; the caption is the director's
  number). Roll is 0 except where a reference shows a tilt (KF-08 colonnade
  tilt; fit roll as a 6th unknown only there).
  Data (per shot):
   (a) SAM2 masks M_k of classes k in the reference frame, each reduced to
       descriptors: bbox in px, centroid, area in px, top row per column
       (a 1344-vector, the profile), bottom row per column, polygon.
   (b) 3D anchors A_j: world points measured in the blend on named parts
       (for each anchor: object, local vertex or constructed point such as
       "arch cut centre at wall plane, z = spring line", "lamp_2 head
       centre", "boat_0 gunwale near corner"). Each anchor is created
       deliberately from measured geometry, not assumed.
   (c) The class of each anchor (which mask it must land inside).
  Residuals:
     r_j = projected(A_j; C,psi,p) - target_j,  in pixels, where target_j is
          the mask-measured 2D feature of the same kind (mask centroid for
          a blob anchor, mask edge for a boundary anchor, profile at the
          anchor's column for a skyline anchor).
     r_h = predicted horizon row - measured horizon row (px).
     r_s = predicted height of a known-size object - measured mask height.
  Cost:  E = sum_j w_j |r_j|^2 + w_h r_h^2 + w_s r_s^2 + lambda * prior
          (prior = distance from the previous fit scaled by 1 m and 5 deg,
          small, to keep solutions on the right side of the scene).
  Solver: numeric Gauss-Newton (finite differences, step 1e-4 m and 1e-4
          rad), damped (Levenberg, lambda 1e-2 growing on failure), 40
          iterations max, with bounds C inside the permitted region of the
          scene (not inside any solid, not behind walls), pitch in
          [-45, +45] deg unless the shot is a look-up (pitch up to +60),
          yaw free.
  Uniqueness: if the Jacobian has a near-zero singular value (degenerate
          shot, e.g. only skyline data), add the anchors that fix the
          missing degree (a vertical edge fixes yaw, a known height fixes
          distance) or declare the shot under-determined with the
          singular values recorded.
  Convergence test: |dE|/E < 1e-6 and max |dr| < 0.5 px, or the iteration
          count hits the cap and the shot is recorded as not converged.
5.8 Why SAM2 masks are the right measurement (and what to measure).
  A mask is a silhouette of a class in the reference frame. It gives, in
  pixels: where the class is, how tall and wide it is, and its outline
  profile. Convert each to a number by the model of 5.1 to get:
    - the class's angular width/height (mask width * 360/(2*1344) * ... use
      the exact inverse ray for corners);
    - its row range (top, bottom, centroid row) - these compare directly
      with projected 3D parts;
    - its 1344-column top profile - compares directly with the projected
      skyline of the built geometry (film_skyline's render side is the
      cheaper cousin; the SAM2 mask side replaces the colour heuristic).
  Classes to segment for EVERY ghat frame (present or absent, both are
  data): sky, far bank, river water, wet steps / landing, retaining walls,
  building facade (left, right), towers, pavilion, temple spire, boats
  (each hull separately when separable), foliage, lamps, figures, and the
  near occluder class where a shot is framed through an arch or window.
  Classes for EVERY park frame: sky, river water, promenade paving,
  balustrade / railing, lamps, bench, trees, palms, colonnade columns,
  bridge deck, pylons, far bank, launches, jetty.
5.9 What never substitutes for this: prose from a vision language model;
  the flat-colour render judged by eye at 480x270; the skyline metric alone
  for a shot without sky (KF-15 had none); the bounding box of a modified
  object read as a surface height (FR-014).

====================================================================
SECTION 6. SEEING FIRST: THE SEGMENTATION PIPELINE (SAM2, 3D PRIORS)
====================================================================
6.1 The rule. No shot work starts before the reference frame of that shot
    has been segmented and its mask table written to
    out/film/masks/<KF>_masks.json + out/film/masks/<KF>_masks.png.
    A shot without a mask table is at step "not started", whatever else is
    known about it.
6.2 Running SAM2 (CPU is fine; 1344x756 frames).
    Interpreter: /home/riju279/Documents/code/sketch-assets/.venv/bin/python
    (torch, sam2, cv2, PIL installed). Checkpoint:
    /home/riju279/Documents/code/sketch-assets/ckpt/sam2.1_hiera_small.pt
    Config: 'configs/sam2.1/sam2.1_hiera_s.yaml'
    Skeleton (mirrors /home/riju279/Documents/code/sketch-assets/sam_masks.py):
      import numpy as np, torch
      from PIL import Image
      from sam2.build_sam import build_sam2
      from sam2.sam2_image_predictor import SAM2ImagePredictor
      model = build_sam2('configs/sam2.1/sam2.1_hiera_s.yaml',
                         '.../sam2.1_hiera_small.pt', device='cpu')
      pred = SAM2ImagePredictor(model)
      img = np.array(Image.open(frame).convert('RGB'))
      pred.set_image(img)
      masks, scores, logits = pred.predict(
            point_coords=np.array(points), point_labels=np.array(labels),
            box=box or None, multimask_output=False)
    Points are prompts the agent chooses by LOOKING at the frame (and at a
    numbered grid overlay): at least one interior point per class object,
    negative points on neighbours when a mask bleeds. A class with several
    separable parts (several boats, several lamps) gets one mask per part
    or one merged mask with the part count recorded.
6.3 Mask acceptance. A mask is accepted when (a) its area is plausible
    against the class (no single mask covering half the frame for a small
    prop), (b) it does not include a visibly different class (checked on an
    overlay png: mask outline in red on the frame, written next to the json),
    (c) its score from the predictor is recorded. Re-prompt once if it fails;
    two failures = record the class as unsplittable by points and use a
    box prompt.
6.4 Mask descriptors written per class (JSON):
    {"class": "water", "area_px": N, "bbox": [x0,y0,x1,y1], "centroid":
     [cx,cy], "top_profile": [row_or_null x 1344], "bottom_profile": [...],
     "row_top": y, "row_bottom": y, "col_min": x, "col_max": x,
     "score": s, "prompt": [[x,y,label], ...]}
    and a contact sheet out/film/masks/<KF>_overlay.jpg (frame + coloured
    mask edges + class names at centroids).
6.5 From masks to fit targets. For each shot write out/film/targets/<KF>.json:
    {"horizon_row": y, "sky": {...}, "water": {...}, ...,
     "targets": [{"class":"pavilion", "kind":"bbox_centre|bbox_edge|profile|
                  "height", "value": [..], "weight": w}, ...],
     "known_sizes": [{"name":"arch opening clear height","metres":2.0,
                      "mask":"arch","weight":1}, ...]}
    Known real sizes come from the scene build table (section 7) or from
    measured reference objects (step rise 0.30 m, balustrade 0.9 m, lamp
    post 3.5 m, pavilion walls 3.2 m, arch clear opening 2.0 m).
6.6 SAM3D / 3D priors.
    6.6.1 VGGT-1B is cached (~/.cache/huggingface/hub/models--facebook--
    VGGT-1B). It takes several images of one place and proposes camera poses
    and depth. Use it as a PRIOR for a place, not per shot: pick 6 to 12
    reference frames of the same place (e.g. the ghat wide, landing, steps,
    boat shots), run it on CPU if it fits memory, read the relative poses.
    Then compare: (i) the relative yaw/pitch between two frames predicted
    by VGGT must be reproduced (within 10 deg) by our pinhole fit of both
    frames; (ii) the ordering of depths of landmarks (pavilion nearer than
    palace) must agree. Disagreement = the pinhole fit has an error; record
    which anchors conflict.
    6.6.2 A pure 2D alternative when VGGT cannot run: solve each shot from
    its own masks with the equations of section 5 (the "one-frame pinhole
    fit"). This is the primary path; VGGT only contradicts or confirms.
    6.6.3 SAM3D (segmentation in 3D) is not installed here. If it becomes
    available, it is used the same way: it proposes object boxes in a
    point cloud; the numbers go through the same target file, and the
    blockout must still be built by the part families.
6.7 The render-side mask. To compare like with like, the render of the
    blockout must be made with the SAME colours the reference masks carry
    meaning for: the flat-colour overlay render (film_overlay.py emission
    materials) gives class colours by object name; the class mask of the
    render is built by colour threshold of those classes (wall taupe,
    water blue, foliage green, boats brown, sky light blue from the world).
    IoU is computed per class on class masks of the same shape 480x270 vs
    the 480x270 reference mask (masks downsampled by majority).
6.8 What "seeing" means in words (the owner's charge). Looking means:
    (1) the mask table exists; (2) the agent states, from the mask numbers,
    the frame layout in fractions (class, row range, column range, area of
    frame); (3) those statements are the only prose allowed in reports; an
    adjective without a number attached is forbidden.

====================================================================
SECTION 7. BUILDING THE STANDARD: THE PART FAMILIES AND SCENES
====================================================================
7.1 Families (scripts/film_parts.py grown into the library). Each builder
    makes real geometry at true size, in metres, origin at its natural base
    or centre as named, mesh named by its parameters.
   7.1.1 lathe (profile list [(r,z)], segments): baluster, pillar shaft,
         capital, lamp post, lamp head, pot, bowl, finial, dome, spire
         rings, boat pot. Profiles are real measured profiles: a baluster
         is not a cylinder; a capital has an echinus and abacus.
   7.1.2 tube (polyline pts, radius, segments): handrails, fence bars, oars
         (with a flattened blade made by a second tube), mooring ropes,
         electric wires (draped catenaries), pipe runs, flagpole.
   7.1.3 slab (w, h, d, bevel): steps (rise 0.30, tread 0.45 measured from
         the references), landing slabs, coping stones, walls, parapets,
         bench seats, planter walls, plinths. Beveled edges so the wet
         highlight can exist.
   7.1.4 arch: a wall panel with a cusped (multifoil) opening cut, cusps
         as separate curves (the reference arches are multifoil, not plain
        round). Parameters: panel width/height/thickness, opening width,
         spring height, cusp count, cusp depth. Cutter is a separate mesh
         as today; the opening ratio (clear height / width) is a parameter
         measured from the reference (KF-07 opening: height 0.77 of the
         frame at 50 mm gives clear height about 2.0 m at 2.42 m width).
   7.1.5 leaves: clumps of alpha-free card quads (no textures) arranged on
         a dome; clumps scatter by KIT_scatter over canopy ellipsoids. A
         palm crown is a separate builder (frond arcs by tube).
   7.1.6 boat: hull from a lofted profile (the reference boats are 6-8 m
         long, 2 m wide, tapering at both ends), gunwale, ribs/thwarts, a
         curved canopy on two hoops, a long oar, mooring rope. Boats are
         the most recognisable silhouettes in the ghat frames; a box boat
         fails the silhouette gate by construction.
   7.1.7 figure: a stand-in human (lathe body, capsule limbs) 1.65 m, for
         the standing figure silhouettes the references show (KF-09, 21,
         31, 18 walker). No face, no clothes: a silhouette that has human
         proportion, which is what the reference mask measures.
   7.1.8 ladder/stairs rail, stone ledge with lip (lantern niche), flag.
   7.2 Materials (procedural node materials, in the file).
   7.2.1 stone_wet (base colour 0.38/0.33/0.27 x noise 0.6..1.15, bump
         0.35 from the same noise, roughness 0.75 falling to 0.50 in wet
         patches by a second large-scale noise, coat 0.25).
   7.2.2 stone_dry for interiors and upper walls; step_top darker with
         water streaks (a third noise stretched along the fall line).
   7.2.3 plaster/pale sandstone for the park colonnade (near white, warm),
         wood (boats, shutters; grain noise stretched), metal dark for
         railings and lamp iron, brass for the diya/bowl, leaf green with
         per-leaf hue noise, cloth for tarps, brick for the park paving
         (red brick band is in the park model).
   7.2.4 lamp_glow: emission material for lamp globes and diya flame; its
         strength is set per shot (the night shots are lit by these).
   7.3 Lights per shot scene (one scene per keyframe, camera named KFxx).
   7.3.1 a sun: direction from the reference's shadow and highlight
         reading (day overcast ghat: sun with soft angle high, low strength
         + sky; night: sun off, ambient world dark blue).
   7.3.2 point lamps at every lantern/lamp position that the reference
         shows lit; colour 2700-3000 K, power set by the reference read.
   7.3.3 a world: light grey-blue day for overcast shots, dark navy night.
   7.4 Kits (two GN groups, following the reference's economy).
   7.4.1 KIT_array(Object, Count, A, B, Scale, random rot/scale): the
         instance carrier along the line A->B. Used for: steps (count by
         run), balusters (pitch 0.15), fence bars, lamp rows, merlons,
         window bays, boat rows.
   7.4.2 KIT_scatter(Points/Surface, Object): points on a surface, used
         for leaf clumps, rubble, railing posts offsets.
   7.4.3 A merge kit that joins several instance families into one object
         (so a ghat flight is one object, not 40).
   7.5 Scene organisation.
   7.5.1 One scene per keyframe KFxx, each containing: the camera KFxx
         (lens from the caption), its sun and lamps, the ghat body (the
         shared architecture) plus the shot-specific props. Shared
         geometry lives in a linkable collection so 34 scenes do not mean
         34 copies of the memory; each scene sees a shared collection.
   7.5.2 The MASTER scene holds the assembled place with all cameras for
         inspection (both places).
   7.5.3 Camera naming: KF01..KF34 as in the reference file. Our old
         names KF-xx_cam are renamed at the port (script).
   7.6 Acceptance of the build itself: the file inventory must reach at
         least: part meshes per family in the hundreds (ghat), materials
         for every family, a sun per shot scene, lamps at every reference
         lamp; total ghat faces under the 1 M ceiling measured after
         evaluation; every scene camera name and lens matching the caption
         table of 3.2.

====================================================================
SECTION 8. THE LOOP PROCEDURE (run this exactly, in this order)
====================================================================
8.0 PRE-FLIGHT (every session, before any loop)
  P1. git status clean on branch materials-lab; read the tail of this doc
      (LOOP LOG).
  P2. Blender GUI state: `ss -ltn | grep -E ':(9876|9877)'`; if absent
      relaunch flatpak Blender with the file and the display env exported
      from /proc/<first firefox pid>/environ.
  P3. python env: blagent/.venv has bpy (build scripts); sketch-assets/.venv
      has sam2+torch for masks. Confirm both import (quick).
  P4. Rebuild the scene from scripts (build -> gn -> props) so the loop
      starts from a known state; confirm counts (37 cameras, GN objects
      present, props present).
  P5. Check the GPU (nvidia-smi): record memory used and util. If Magnitude
      or another user is on the GPU, the mask work runs on CPU.
  P6. Open the mask directory: list which KF frames already have
      out/film/masks/<KF>_masks.json; a missing one is a loop target.
8.1 STEP A - SEGMENT THE REFERENCE (SAM2). For the loop's shot:
  A1. View the reference frame with a pixel grid overlay (write a 1344x756
      copy with a 10 percent grid + numbers, then look). Choose prompt
      points for each class on the list of 5.8 (mark the grid cell of each
      point). Write the prompt table to out/film/masks/<KF>_prompt.json:
      {"classes": {"sky": [[x,y,1], ...], ...}}
  A2. Run SAM2 (section 6.2) for every class; write masks.png, json (6.4).
  A3. Write the frame layout statement: for each class present: row range
      (fractions), column range, area percent, centroid; classes absent
      recorded "absent". This is the only prose allowed about the frame.
8.2 STEP B - TARGETS. From the masks compute the fit targets (6.5), the
  horizon row, the known-size targets, and weights. Save targets json.
8.3 STEP C - 3D ANCHORS IN THE SCENE. For the same classes, choose 3D
  anchor points on named built geometry (e.g. for the pavilion: the four
  outer corners at wall base z 1.0, the arch spring points at z 2.2, the
  finial tip at z 10.6; for a bench: the seat front corners; for a lamp:
  the head centre). Each anchor is written with its world coordinates read
  from the blend (vertex coordinates or constructed points), not typed by
  hand from memory. At least 6 anchors, spanning at least 3 classes and two
  depths.
8.4 STEP D - FIRST PLACEMENT BY CONSTRUCTION. Using 5.3-5.6 solve by hand
  for a starting guess: pitch from the horizon row; yaw to centre the main
  mask; distance from a known size (5.5); height from the contact row
  (5.4). Write the computed guess into the loop record before applying it.
8.5 STEP E - THE PROBE (no render yet). Apply the guess to the camera in
  the blend (through the SHOTS table in film_cameras_v2.py, running build
  + gn). Then:
  E1. Raycast table: centre + 4 half-frame + 4x3 grid; print object names,
      distances, and whether an object matches the class expected at that
      pixel's column/row (from the mask table). Count agreement. Occlusion
      gate G5 = at least 9 of 12 expected-first-hit matches.
  E2. Projection table: project the anchors; compare each with its target
      (pixels and degrees). Write the residuals.
8.6 STEP F - OPTIMISE (section 5.7). Gauss-Newton on (C, yaw, pitch) with
  the targets of Step B and the anchors of Step C. Bounds: C not inside
  any solid (test with a raycast or an inside-polygon check), pitch limits
  per shot type. Save the optimisation trace (iteration, cost, max
  residual, step) to out/film/fits/<KF>_trace.json. Convergence criterion
  5.7. If the Jacobian is ill-conditioned (< threshold), add anchors or
  declare under-determined.
8.7 STEP G - RENDER + CLASS MASKS. Render the flat-colour overlay at the
  fitted camera (film_overlay.py), build the render class masks by colour
  (6.7), compute per-class IoU against the reference masks, and write
  out/film/fits/<KF>_gates.json with G1..G6 numbers.
8.8 STEP H - VERDICT. PASS only if all applicable gates hold; FAIL
  otherwise with the failing gate numbers; BLOCKED with the reason
  (missing asset, missing prop, under-determined, environment). Record.
8.9 STEP I - RECORD + COMMIT. Append the loop record (section 10). Commit
  the camera/prop/asset changes and the record to materials-lab and push.
  Open the file for the owner when asked (L11).
8.10 LOOP ORDER (fixed, do not reorder):
  L1..L10: build the part families and the kits enough that the ghat wide
    (KF-01 / Munshi_Ghat_cam) passes G1 on sky/water/steps/walls: this loop
    is the foundation; no shot fit is run before the foundation loop passes
    its own gate (at least 200 evaluated part instances, materials in file,
    a sun in the scene, the wide camera G1 IoU >= 0.75 on the four big
    classes).
  Then, one loop per shot, in this order (from the caption map, the places
  the frames read first):
  L11 KF-02 step macro | L12 KF-03 ghat landing | L13 KF-04 boat prow |
  L14 KF-06 park puddle | L15 KF-07 archway framing | L16 KF-08 colonnade |
  L17 KF-09 silhouette (person prop) | L18 KF-10 stair transition |
  L19 KF-11 teal promenade | L20 KF-12 lamp halo | L21 KF-13 descending
  steps | L22 KF-14 hand on rail (hand prop) | L23 KF-15 balcony look |
  L24 KF-16 distant bridge | L25 KF-17 oar dip | L26 KF-18 lone bench |
  L27 KF-19 pre-diya amber | L28 KF-20 amber diya | L29 KF-21 warm steps
  (figures) | L30 KF-22 amber reflection | L31 KF-23 floating diya |
  L32 KF-24 backlit rain (park arch asset) | L33 KF-25 park wide |
  L34 KF-26 palace look up | L35 KF-27 archway dripping | L36 KF-28 indigo
  dusk | L37 KF-29 ghat wide | L38 KF-30 bridge shimmer | L39 KF-31
  emptying ghat (figure) | L40 KF-32 water reflection | L41 KF-33 horizon
  hold | L42 KF-34 fade to black (hold only, no framing target).
  L43 closed loop: re-render all 34, rebuild the 4 review sheets, re-triage,
  write the final table, commit.

====================================================================
SECTION 9. GATES, TEMPLATES, ERROR TABLES
====================================================================
9.1 Gate decision table (the only permitted verdicts):
  Gate                       PASS                 FAIL        BLOCKED
  G1 mask IoU (per class)    >= 0.75              < 0.75      class unsegmentable
  G2 anchor residual         <= 2.5 deg arc        > 2.5       anchor missing
  G3 horizon row             <= 0.02 frame height  > 0.02      no water/sky edge
  G4 known-size ratio        within 10%            > 10%       size table missing
  G5 raycast first hits      9 of 12               <= 8        camera inside solid
  G6 render class masks      IoU >= 0.75 vs refs   < 0.75      render failed
9.2 Typical failure patterns and the first correction to try (from the
  failure record; check the pattern before re-solving):
  - "lens sees a flat wall" -> raycast: camera inside a solid. Move out
    (FR-009).
  - "everything brown" -> the near hull or lens inside a boat; move to the
    water side of the hull and check the right vector (FR-003).
  - "mirror image" -> the screen-right sign; recompute right = (cos yaw,
    sin yaw); the water side is -Y for the ghat, so water on the left means
    looking -X (yaw 90) or the along-shore yaw -57.
  - "sky absent where the reference has it" -> pitch or distance; use the
    horizon row formula, not guessing a tilt.
  - "sun in the wrong place" -> not a camera problem: check the light.
  - "box boat" -> build the hull family (7.1.6); no camera fix possible.
  - "black frame" -> camera inside a solid or no light; check with a
    one-ray probe and a 4-sample test render before the full pass.
9.3 Loop record template (append to the LOOP LOG at the end of this file):
  ---------------------------------------------------------------
  LOOP Lnn | KFxx | date time | verdict PASS/FAIL/BLOCKED
  Frame: r-xxx | lens (caption): nn mm | scene: X
  Masks: out/film/masks/KFxx_masks.json (classes: ...)
  Targets: out/film/targets/KFxx.json (horizon row y = ...)
  Anchors: N (classes ...)
  Guess by construction: C=(x,y,z) yaw p pitch p
  Fit result: C=... yaw=... pitch=... cost=... max residual=... deg
  Gates: G1 iou per class {...} | G2 max anchor deg ... | G3 ... |
         G4 ... | G5 m/12 | G6 ...
  What changed (files): ...
  Failure class if FAIL/BLOCKED: F-xxx
  Next action: ...
  ---------------------------------------------------------------
9.4 The permanent failure list belongs at the top (Section 1). Every new
  loop that fails adds an FR entry there in the same commit. A failure that
  repeats a recorded one is a process failure and is recorded as such
  (F-PROC) with the FR id it repeats.
9.5 Cost of getting it wrong (kept here so the loop never forgets why it is
  strict): the first blockout cost days and produced a file the owner
  called below negative. A VLM prose verdict cost the same days as a mask
  measurement costs minutes.

====================================================================
SECTION 10. APPENDICES (generated tables; regenerate after any change)
====================================================================
10.1 Camera table per KF (name, lens, position, yaw, horizon row, frame,
     scene) is appended below by scripts (film_prompt_tables.py) so it is
     never typed by hand.
10.2 Mask class check-list per place (the class list of 5.8) is appended
     as a table with a checkbox state read from out/film/masks (done or
     not).
10.3 Scene inventory (object name, bbox, verts) of the delivered blend is
     appended (first 120 objects by name) to have the state in the doc.

====================================================================
LOOP LOG (append only; newest at the bottom)
====================================================================


<!-- GENERATED-TABLES -->

### A. CAMERA TABLE (state at generation time)

KF | camera object | scene | lens caption | lens in blend | pos (x,y,z) | yaw deg | pitch deg | horizon row | frame
---|---|---|---|---|---|---|---|---|---
KF05 | KF-05_cam | Millennium_Park | 28 | 28 | (-9.50, -1.68, 1.60) | 291.0 | 1.7 | 0.460 | r-001
KF06 | KF-06_cam | Millennium_Park | 50 | 50 | (0.00, -1.50, 0.25) | 180.0 | 0.0 | 0.500 | r-007
KF08 | KF-08_cam | Millennium_Park | 24 | 24 | (6.00, -1.50, 1.20) | 180.0 | -16.5 | 0.850 | r-011
KF11 | KF-11_cam | Millennium_Park | 24 | 24 | (3.00, -2.00, 5.00) | 270.0 | 0.0 | 0.500 | r-014
KF12 | KF-12_cam | Millennium_Park | 135 | 135 | (6.00, 1.20, 3.60) | 117.0 | -0.1 | 0.510 | r-015
KF14 | KF-14_cam | Millennium_Park | 85 | 85 | (0.40, 2.20, 1.25) | 180.0 | 0.0 | 0.500 | r-017
KF16 | KF-16_cam | Millennium_Park | 135 | 135 | (-2.00, -2.00, 1.50) | 67.0 | -0.7 | 0.580 | r-019
KF18 | KF-18_cam | Millennium_Park | 28 | 28 | (2.00, 1.60, 1.50) | 90.0 | 0.8 | 0.480 | r-021
KF22 | KF-22_cam | Millennium_Park | 35 | 35 | (2.00, 1.00, 0.30) | 270.0 | 0.0 | 0.500 | r-025
KF24 | KF-24_cam | Millennium_Park | 85 | 85 | (6.50, 2.50, 1.80) | 180.0 | 0.0 | 0.500 | r-027
KF28 | KF-28_cam | Millennium_Park | 28 | 28 | (6.00, 0.00, 1.60) | 80.0 | 0.0 | 0.500 | r-031
KF30 | KF-30_cam | Millennium_Park | 28 | 28 | (-4.00, -5.20, 1.50) | 90.0 | 0.0 | 0.500 | r-033
KF33 | KF-33_cam | Millennium_Park | 24 | 24 | (8.00, -2.50, 1.60) | 90.0 | 0.0 | 0.500 | r-036
KF34 | KF-34_cam | Millennium_Park | 24 | 24 | (0.00, 1.00, 1.50) | 90.0 | 0.0 | 0.500 | r-037
KF03 | KF-03_cam | Munshi_Ghat | 50 | 50 | (-40.00, 0.00, 1.60) | 270.0 | 1.6 | 0.430 | r-005
KF02 | KF-02_cam | Munshi_Ghat | 85 | 85 | (0.00, 1.60, -0.55) | 180.0 | -35.0 | 3.439 | r-004
KF04 | KF-04_cam | Munshi_Ghat | 35 | 35 | (-1.00, -14.00, 0.00) | 0.0 | 0.0 | 0.500 | r-006
KF07 | KF-07_cam | Munshi_Ghat | 50 | 50 | (-1.17, 3.30, 2.00) | 180.0 | 0.0 | 0.500 | r-008
KF09 | KF-09_cam | Munshi_Ghat | 85 | 85 | (-8.00, -9.00, 0.20) | 303.0 | 0.0 | 0.500 | r-012
KF10 | KF-10_cam | Munshi_Ghat | 35 | 35 | (-12.00, -6.00, 6.00) | 303.0 | 5.0 | 0.350 | r-013
KF15 | KF-15_cam | Munshi_Ghat | 35 | 35 | (-0.40, 16.20, 6.20) | 180.0 | 0.0 | 0.500 | r-018
KF17 | KF-17_cam | Munshi_Ghat | 50 | 50 | (14.00, -13.50, -1.40) | 90.0 | 0.0 | 0.500 | r-020
KF19 | KF-19_cam | Munshi_Ghat | 50 | 50 | (8.00, 3.20, -0.70) | 180.0 | 8.1 | 0.150 | r-022
KF20 | KF-20_cam | Munshi_Ghat | 85 | 85 | (6.00, 1.60, -0.85) | 90.0 | 0.0 | 0.500 | r-002
KF21 | KF-21_cam | Munshi_Ghat | 35 | 35 | (-12.00, 2.00, 0.20) | 303.0 | 1.0 | 0.470 | r-024
KF23 | KF-23_cam | Munshi_Ghat | 50 | 50 | (-3.00, -7.50, -1.60) | 180.0 | 1.2 | 0.450 | r-026
KF26 | KF-26_cam | Munshi_Ghat | 24 | 24 | (-9.00, -7.00, -0.50) | 4.0 | -18.6 | 0.900 | r-029
KF27 | KF-27_cam | Munshi_Ghat | 135 | 135 | (-2.00, 4.90, 2.82) | 180.0 | 0.0 | 0.500 | r-030
KF29 | KF-29_cam | Munshi_Ghat | 35 | 35 | (-14.00, 1.50, 0.30) | 270.0 | 0.7 | 0.480 | r-032
KF31 | KF-31_cam | Munshi_Ghat | 35 | 35 | (-16.00, 6.00, 2.50) | 303.0 | 5.9 | 0.320 | r-034
KF32 | KF-32_cam | Munshi_Ghat | 85 | 85 | (-3.00, -9.00, 0.60) | 190.0 | -20.0 | 2.028 | r-035
KF13 | KF-13_cam | Munshi_Ghat | 50 | 50 | (8.00, 1.20, -0.30) | 135.0 | 2.8 | 0.380 | r-016

### B. SCENE INVENTORY (name, vertices, world bbox x/y/z ranges)

object | verts | x | y | z
---|---|---|---|---
**scene Millennium_Park** (69 objects)
bench_0 | 8 | -8.3..-6.7 | 0.1..0.6 | 0.0..0.4
bench_1 | 8 | -5.8..-4.2 | 0.1..0.6 | 0.0..0.4
bench_2 | 8 | -3.3..-1.7 | 0.1..0.6 | 0.0..0.4
bench_3 | 8 | 1.7..3.3 | 0.1..0.6 | 0.0..0.4
bench_white_0 | 8 | -6.8..-5.2 | 0.6..1.2 | 0.0..0.4
bench_white_1 | 8 | -4.3..-2.7 | 0.6..1.2 | 0.0..0.4
brick_ring_0 | 8 | 12.5..15.5 | -10.2..-8.8 | 0.0..0.4
brick_ring_1 | 8 | 12.5..15.5 | -10.2..-8.8 | 0.5..0.9
brick_ring_2 | 8 | 12.5..15.5 | -10.2..-8.8 | 0.9..1.4
colonnade_backwall | 8 | 3.0..9.0 | -10.4..-10.0 | 0.0..6.2
colonnade_ceiling | 8 | 3.0..9.0 | -10.0..-5.0 | 5.5..5.8
column_0 | 32 | 3.6..4.4 | -5.9..-5.1 | 0.0..5.5
column_1 | 32 | 7.6..8.4 | -5.9..-5.1 | 0.0..5.5
column_2 | 32 | 3.6..4.4 | -9.9..-9.1 | 0.0..5.5
column_3 | 32 | 7.6..8.4 | -9.9..-9.1 | 0.0..5.5
highrise | 8 | 37.0..47.0 | -45.0..-35.0 | 0.0..40.0
jetty_pontoon | 8 | 20.0..28.0 | 7.5..10.5 | -1.2..-0.6
lantern_0 | 8 | -9.2..-8.8 | -0.5..-0.1 | 3.5..4.0
lantern_1 | 8 | -3.2..-2.8 | -0.5..-0.1 | 3.5..4.0
lantern_2 | 8 | 2.8..3.2 | -0.5..-0.1 | 3.5..4.0
lantern_3 | 8 | 8.8..9.2 | -0.5..-0.1 | 3.5..4.0
lantern_post_0 | 16 | -9.1..-8.9 | -0.4..-0.2 | 0.0..3.5
lantern_post_1 | 16 | -3.1..-2.9 | -0.4..-0.2 | 0.0..3.5
lantern_post_2 | 16 | 2.9..3.1 | -0.4..-0.2 | 0.0..3.5
lantern_post_3 | 16 | 8.9..9.1 | -0.4..-0.2 | 0.0..3.5
launch_0 | 8 | 16.0..24.0 | 10.3..12.7 | -0.9..0.3
launch_1 | 8 | 24.9..33.1 | 9.4..12.6 | -0.9..0.3
launch_roof_0 | 8 | 17.0..23.0 | 10.5..12.5 | 0.4..0.5
launch_roof_1 | 8 | 26.0..32.0 | 10.0..12.0 | 0.4..0.5
palm_crown_0 | 16 | -9.8..-6.2 | -8.3..-4.7 | 4.8..5.6
palm_crown_1 | 16 | 16.2..19.8 | -8.3..-4.7 | 4.8..5.6
palm_crown_2 | 16 | 20.2..23.8 | -10.3..-6.7 | 4.8..5.6
palm_crown_3 | 16 | 24.2..27.8 | -8.3..-4.7 | 4.8..5.6
palm_trunk_0 | 16 | -8.1..-7.9 | -6.6..-6.4 | 0.0..5.0
palm_trunk_1 | 16 | 17.9..18.1 | -6.6..-6.4 | 0.0..5.0
palm_trunk_2 | 16 | 21.9..22.1 | -8.6..-8.4 | 0.0..5.0
palm_trunk_3 | 16 | 25.9..26.1 | -6.6..-6.4 | 0.0..5.0
park_bridge_deck | 8 | -157.0..-143.0 | -10.0..330.0 | 9.0..11.0
park_water | 4 | -1000.0..1000.0 | -1000.0..1000.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 1232 | -12.9..-6.5 | -8.8..-2.4 | 2.9..8.1
tree_canopy_1 | 1232 | -4.9..1.5 | -8.8..-2.4 | 2.9..8.1
tree_canopy_2 | 1232 | 7.1..13.5 | -8.8..-2.4 | 2.9..8.1
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene Munshi_Ghat** (195 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -5.0..2.0
boat_0 | 91 | 8.6..15.0 | -4.8..-1.2 | -4.1..-2.6
boat_0_thwart_0 | 8 | 9.6..10.4 | -4.6..-3.3 | -3.9..-3.8
boat_0_thwart_1 | 8 | 11.4..12.2 | -3.6..-2.4 | -3.9..-3.8
boat_0_thwart_2 | 8 | 13.2..14.0 | -2.7..-1.4 | -3.9..-3.8
boat_1 | 91 | 10.5..17.1 | -2.6..0.6 | -4.1..-2.6
boat_1_thwart_0 | 8 | 11.6..12.4 | -2.5..-1.2 | -3.9..-3.8
boat_1_thwart_1 | 8 | 13.4..14.2 | -1.6..-0.4 | -3.9..-3.8
boat_1_thwart_2 | 8 | 15.2..16.0 | -0.8..0.5 | -3.9..-3.8
boat_2 | 91 | 11.8..18.6 | -0.9..1.9 | -4.1..-2.6
boat_canopy_0 | 99 | 10.3..13.3 | -3.8..-2.2 | -2.3..-1.2
boat_canopy_1 | 99 | 12.3..15.3 | -1.8..-0.2 | -2.3..-1.2
boat_canopy_2 | 99 | 13.5..16.9 | -0.7..1.7 | -2.3..-1.2
chhatri_left | 8 | -3.0..-0.5 | 14.2..16.8 | 14.1..14.5
dome_left | 24 | -3.0..-0.5 | 14.3..16.7 | 14.5..15.4
figure_0 | 287 | 5.3..6.1 | -30.6..-30.1 | -3.2..-1.6
flag | 8 | 9.6..9.7 | 8.4..9.3 | 6.1..6.7
flag_post | 16 | 9.6..9.7 | 8.3..8.4 | 0.0..7.0
ghat_fstep_0.001 | 8 | -32.5..10.4 | -142.3..10.0 | -4.2..-3.8
ghat_fstep_1.001 | 8 | -33.0..10.0 | -142.2..10.1 | -4.2..-3.7
ghat_fstep_10.001 | 8 | -36.9..6.1 | -141.1..11.2 | -4.2..-2.2
ghat_fstep_11.001 | 8 | -37.3..5.7 | -141.0..11.3 | -4.2..-2.0
ghat_fstep_12.001 | 8 | -37.7..5.2 | -140.9..11.4 | -4.2..-1.8
ghat_fstep_13.001 | 8 | -38.2..4.8 | -140.7..11.5 | -4.2..-1.7
ghat_fstep_14.001 | 8 | -38.6..4.4 | -140.6..11.7 | -4.2..-1.5
ghat_fstep_15.001 | 8 | -39.0..3.9 | -140.5..11.8 | -4.2..-1.3
ghat_fstep_16.001 | 8 | -39.5..3.5 | -140.4..11.9 | -4.2..-1.2
ghat_fstep_17.001 | 8 | -39.9..3.1 | -140.3..12.0 | -4.2..-1.0
ghat_fstep_18.001 | 8 | -40.3..2.6 | -140.1..12.1 | -4.2..-0.8
ghat_fstep_19.001 | 8 | -40.8..2.2 | -140.0..12.3 | -4.2..-0.7
ghat_fstep_2.001 | 8 | -33.4..9.6 | -142.1..10.2 | -4.2..-3.5
ghat_fstep_20.001 | 8 | -41.2..1.8 | -139.9..12.4 | -4.2..-0.5
ghat_fstep_21.001 | 8 | -41.6..1.3 | -139.8..12.5 | -4.2..-0.3
ghat_fstep_22.001 | 8 | -42.1..0.9 | -139.7..12.6 | -4.2..-0.2
ghat_fstep_23.001 | 8 | -42.5..0.5 | -139.5..12.8 | -4.2..0.0
ghat_fstep_24.001 | 8 | -42.9..0.0 | -139.4..12.9 | -4.2..0.2
ghat_fstep_25.001 | 8 | -43.4..-0.4 | -139.3..13.0 | -4.2..0.3
ghat_fstep_26.001 | 8 | -43.8..-0.8 | -139.2..13.1 | -4.2..0.5
ghat_fstep_27.001 | 8 | -44.2..-1.3 | -139.0..13.2 | -4.2..0.7
ghat_fstep_28.001 | 8 | -44.7..-1.7 | -138.9..13.4 | -4.2..0.8
ghat_fstep_29.001 | 8 | -45.1..-2.1 | -138.8..13.5 | -4.2..1.0
ghat_fstep_3.001 | 8 | -33.8..9.1 | -142.0..10.3 | -4.2..-3.3
ghat_fstep_4.001 | 8 | -34.3..8.7 | -141.8..10.5 | -4.2..-3.2
ghat_fstep_5.001 | 8 | -34.7..8.3 | -141.7..10.6 | -4.2..-3.0
ghat_fstep_6.001 | 8 | -35.1..7.8 | -141.6..10.7 | -4.2..-2.8
ghat_fstep_7.001 | 8 | -35.6..7.4 | -141.5..10.8 | -4.2..-2.7
ghat_fstep_8.001 | 8 | -36.0..7.0 | -141.3..10.9 | -4.2..-2.5
ghat_fstep_9.001 | 8 | -36.4..6.5 | -141.2..11.1 | -4.2..-2.3
ghat_step_0.001 | 8 | -104.9..11.4 | -32.0..28.6 | -4.2..-3.8
ghat_step_1.001 | 8 | -105.1..11.2 | -32.4..28.2 | -4.2..-3.7
ghat_step_10.001 | 8 | -106.9..9.3 | -36.0..24.7 | -4.2..-2.2
ghat_step_11.001 | 8 | -107.2..9.1 | -36.4..24.3 | -4.2..-2.0
ghat_step_12.001 | 8 | -107.4..8.9 | -36.8..23.9 | -4.2..-1.8
ghat_step_13.001 | 8 | -107.6..8.7 | -37.2..23.5 | -4.2..-1.7
ghat_step_14.001 | 8 | -107.8..8.5 | -37.6..23.1 | -4.2..-1.5
ghat_step_15.001 | 8 | -108.0..8.3 | -38.0..22.7 | -4.2..-1.3
ghat_step_16.001 | 8 | -108.2..8.1 | -38.4..22.3 | -4.2..-1.2
ghat_step_17.001 | 8 | -108.4..7.9 | -38.8..21.9 | -4.2..-1.0
ghat_step_18.001 | 8 | -108.6..7.7 | -39.2..21.5 | -4.2..-0.8
ghat_step_19.001 | 8 | -108.8..7.5 | -39.6..21.1 | -4.2..-0.7
ghat_step_2.001 | 8 | -105.3..11.0 | -32.8..27.8 | -4.2..-3.5
ghat_step_20.001 | 8 | -109.0..7.3 | -40.0..20.7 | -4.2..-0.5
ghat_step_21.001 | 8 | -109.2..7.1 | -40.4..20.3 | -4.2..-0.3
ghat_step_22.001 | 8 | -109.4..6.9 | -40.8..19.9 | -4.2..-0.2
ghat_step_23.001 | 8 | -109.6..6.7 | -41.2..19.5 | -4.2..0.0
ghat_step_3.001 | 8 | -105.5..10.8 | -33.2..27.4 | -4.2..-3.3
ghat_step_4.001 | 8 | -105.7..10.6 | -33.6..27.0 | -4.2..-3.2
ghat_step_5.001 | 8 | -105.9..10.4 | -34.0..26.6 | -4.2..-3.0
ghat_step_6.001 | 8 | -106.1..10.2 | -34.4..26.2 | -4.2..-2.8
ghat_step_7.001 | 8 | -106.3..10.0 | -34.8..25.8 | -4.2..-2.7
ghat_step_8.001 | 8 | -106.5..9.8 | -35.2..25.4 | -4.2..-2.5
ghat_step_9.001 | 8 | -106.7..9.6 | -35.6..25.0 | -4.2..-2.3
ghat_tree_0 | 1232 | -31.8..-27.8 | 10.0..13.9 | 18.1..20.8
ghat_tree_1 | 1232 | -27.5..-23.6 | 10.0..13.9 | 18.4..21.1
ghat_tree_2 | 1232 | -23.2..-19.3 | 10.0..13.9 | 18.1..20.8
ghat_tree_3 | 1232 | -19.6..-15.6 | 10.0..13.9 | 16.9..19.6
ghat_tree_4 | 1232 | 7.1..11.0 | 10.0..13.9 | 3.2..5.9
ghat_tree_5 | 1232 | 10.1..14.0 | 10.0..13.9 | 3.8..6.5
ghat_tree_6 | 1232 | 13.0..17.0 | 10.0..13.9 | 2.3..5.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing_terrace.001 | 8 | -141.9..6.4 | -103.4..19.0 | -3.0..0.0
lightning_rod | 12 | 9.6..9.7 | 8.4..8.4 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -37.2..-17.5 | 14.0..28.0 | 0.0..21.2
palace_left_r | 8 | -17.5..-11.2 | 14.0..28.0 | 0.0..18.0
palace_left_r_bays_0 | 24 | -17.2..-11.8 | 13.6..14.0 | 2.0..4.0
palace_left_r_bays_1 | 24 | -17.2..-11.8 | 13.6..14.0 | 5.0..7.0
palace_left_r_bays_2 | 24 | -17.2..-11.8 | 13.6..14.0 | 8.0..10.0
palace_left_r_bays_3 | 24 | -17.2..-11.8 | 13.6..14.0 | 11.0..13.0
palace_left_r_bays_4 | 24 | -17.2..-11.8 | 13.6..14.0 | 14.0..16.0
palace_left_r_cornice_0 | 48 | -17.5..-11.5 | 13.5..14.0 | 1.6..1.9
palace_left_r_cornice_1 | 48 | -17.5..-11.5 | 13.5..14.0 | 4.5..4.8
palace_left_r_cornice_2 | 48 | -17.5..-11.5 | 13.5..14.0 | 7.5..7.8
palace_left_r_cornice_3 | 48 | -17.5..-11.5 | 13.5..14.0 | 10.6..10.8
palace_left_r_cornice_4 | 48 | -17.5..-11.5 | 13.5..14.0 | 13.6..13.8
palace_left_r_merlons | 48 | -17.5..-12.0 | 13.7..13.9 | 16.6..17.1
palace_right | 8 | -12.5..-5.0 | 16.0..28.0 | 0.0..17.5
palace_right_b | 8 | -5.0..0.7 | 16.0..28.0 | 0.0..14.8
palace_right_b_bar_0 | 176 | -4.5..0.8 | 14.6..14.7 | 2.1..3.0
palace_right_b_bar_1 | 176 | -4.5..0.8 | 14.6..14.7 | 5.2..6.0
palace_right_b_bar_2 | 176 | -4.5..0.8 | 14.6..14.7 | 8.2..9.1
palace_right_b_bar_3 | 176 | -4.5..0.8 | 14.6..14.7 | 11.2..12.1
palace_right_b_bays_0 | 16 | -4.7..-1.3 | 15.6..16.0 | 2.0..4.0
palace_right_b_bays_1 | 16 | -4.7..-1.3 | 15.6..16.0 | 5.0..7.0
palace_right_b_bays_2 | 16 | -4.7..-1.3 | 15.6..16.0 | 8.0..10.0
palace_right_b_bays_3 | 16 | -4.7..-1.3 | 15.6..16.0 | 11.0..13.0
palace_right_b_cornice_0 | 40 | -5.0..0.0 | 15.5..16.0 | 1.6..1.9
palace_right_b_cornice_1 | 40 | -5.0..0.0 | 15.5..16.0 | 4.5..4.8
palace_right_b_cornice_2 | 40 | -5.0..0.0 | 15.5..16.0 | 7.5..7.8
palace_right_b_cornice_3 | 40 | -5.0..0.0 | 15.5..16.0 | 10.6..10.8
palace_right_b_merlons | 40 | -5.0..-0.5 | 15.7..15.9 | 13.6..14.1
palace_right_b_slab_0 | 40 | -5.0..0.0 | 14.6..16.0 | 1.9..2.1
palace_right_b_slab_1 | 40 | -5.0..0.0 | 14.6..16.0 | 4.9..5.1
palace_right_b_slab_2 | 40 | -5.0..0.0 | 14.6..16.0 | 7.9..8.1
palace_right_b_slab_3 | 40 | -5.0..0.0 | 14.6..16.0 | 10.9..11.1
posters | 48 | -36.3..-14.7 | 13.8..13.8 | 1.8..4.2
prop_bowl | 8 | 7.9..8.1 | 0.9..1.1 | -1.0..-0.9
prop_diya_bowl | 8 | 3.4..3.6 | 1.5..1.7 | -0.9..-0.9
prop_diya_flame | 8 | 3.5..3.5 | 1.6..1.6 | -0.9..-0.7
prop_diya_foot | 8 | 3.4..3.6 | 1.5..1.7 | -1.0..-0.9
prop_marigold | 8 | -0.1..0.1 | -1.1..-0.9 | -2.4..-2.3
prop_oar | 8 | 1.6..8.4 | -12.3..-11.5 | -2.3..-0.6
prop_window_b | 8 | -1.5..1.5 | 12.4..12.8 | 2.0..4.5
prop_window_l | 8 | -4.0..-1.5 | 12.4..12.8 | 2.0..10.0
prop_window_r | 8 | 1.5..4.0 | 12.4..12.8 | 2.0..10.0
prop_window_t | 8 | -1.5..1.5 | 12.4..12.8 | 8.0..10.0
red_cloth | 8 | -10.1..-7.9 | 3.3..4.7 | 0.0..0.0
retaining_pier.001 | 8 | 5.5..9.7 | 17.4..19.0 | -4.0..-0.4
retaining_wall | 8 | -36.0..10.0 | 13.4..14.0 | -0.2..5.1
roof_chhatri_0 | 8 | -35.3..-32.7 | 18.7..21.3 | 16.2..16.6
roof_chhatri_1 | 8 | -21.3..-18.7 | 18.7..21.3 | 16.2..16.6
roof_chhatri_2 | 8 | 10.7..13.3 | 20.7..23.3 | 14.2..14.6
roof_chhatri_dome_0 | 24 | -35.2..-32.8 | 18.8..21.2 | 16.6..17.5
roof_chhatri_dome_1 | 24 | -21.2..-18.8 | 18.8..21.2 | 16.6..17.5
roof_chhatri_dome_2 | 24 | 10.8..13.2 | 20.8..23.2 | 14.6..15.5
shed_post_0 | 8 | -15.3..-15.3 | 5.0..5.0 | 0.0..2.4
shed_post_1 | 8 | -12.7..-12.7 | 5.0..5.0 | 0.0..2.4
shed_post_2 | 8 | -15.3..-15.3 | 7.0..7.0 | 0.0..2.4
shed_post_3 | 8 | -12.7..-12.7 | 7.0..7.0 | 0.0..2.4
shed_roof | 8 | -15.5..-12.5 | 4.7..7.3 | 2.3..2.8
skiff_0 | 63 | 9.2..13.2 | -5.2..-3.8 | -3.8..-2.9
skiff_1 | 63 | 11.4..15.4 | -6.3..-4.7 | -3.8..-2.9
skiff_2 | 63 | 13.8..17.4 | -4.1..-1.9 | -3.8..-2.9
skiff_3 | 63 | 15.9..18.9 | -0.0..3.0 | -3.8..-2.9
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 5.1..7.2 | 9.8..12.0 | 9.0..9.4
temple_finial | 16 | 6.0..6.3 | 10.7..11.1 | 9.4..10.2
temple_pillar_0 | 8 | 4.2..4.5 | 6.5..6.8 | 0.0..2.6
temple_pillar_1 | 8 | 7.8..8.1 | 6.5..6.8 | 0.0..2.6
temple_pillar_2 | 8 | 4.2..4.5 | 8.2..8.4 | 0.0..2.6
temple_pillar_3 | 8 | 7.8..8.1 | 8.2..8.4 | 0.0..2.6
temple_porch_roof | 8 | 3.7..8.6 | 5.8..9.8 | 2.6..2.9
temple_shikhara | 16 | 3.8..8.6 | 8.5..13.3 | 0.0..9.0
tower_left | 16 | -4.2..0.7 | 13.1..18.0 | 0.0..14.1
tspire_left | 24 | -2.2..-1.2 | 15.0..16.0 | 14.8..17.8
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -1000.0..1000.0 | -1000.0..1000.0 | -4.0..-4.0
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0

### C. MASK CLASS CHECK-LIST PER SHOT ([x] = class mask in out/film/masks/<KF>_masks.json)

KF01 (24, r-000): sky[x], far_bank[x], water[x], steps_landing[x], retaining_wall[x], facade_left[x], facade_right[x], towers[x], pavilion[x], temple_spire[x], boats[x], foliage[x], lamps[x], figures[x], near_occluder[ ]
KF02 (85, r-004): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF03 (50, r-005): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF04 (35, r-006): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF05 (28, r-001): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF06 (50, r-007): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF07 (50, r-008): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF08 (24, r-011): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF09 (85, r-012): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF10 (35, r-013): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF11 (24, r-014): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF12 (135, r-015): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF13 (50, r-016): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF14 (85, r-017): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF15 (35, r-018): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF16 (135, r-019): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF17 (50, r-020): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF18 (28, r-021): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF19 (50, r-022): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF20 (85, r-002): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF21 (35, r-024): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF22 (35, r-025): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF23 (50, r-026): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF24 (85, r-027): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF25 (50, r-003): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF26 (24, r-029): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF27 (135, r-030): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF28 (28, r-031): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF29 (35, r-032): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF30 (28, r-033): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF31 (35, r-034): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF32 (85, r-035): sky[ ], far_bank[ ], water[ ], steps_landing[ ], retaining_wall[ ], facade_left[ ], facade_right[ ], towers[ ], pavilion[ ], temple_spire[ ], boats[ ], foliage[ ], lamps[ ], figures[ ], near_occluder[ ]
KF33 (24, r-036): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]
KF34 (24, r-037): sky[ ], water[ ], promenade_paving[ ], balustrade_railing[ ], lamps[ ], bench[ ], trees[ ], palms[ ], colonnade_columns[ ], bridge_deck[ ], pylons[ ], far_bank[ ], launches[ ], jetty[ ], figures[ ]

### D. REFERENCE MEASUREMENTS ON FILE (numbers from the work logs; APPEND ONLY)

- Frame size 1344x756; sensor 36 mm horizontal; f_px = lens * 37.3333.
- Half field horizontal by lens: 24 deg 36.87 | 28 32.74 | 35 27.22 | 50 19.80 | 85 12.06 | 135 7.63.
- Half field vertical: 24 22.90 | 28 19.88 | 35 16.13 | 50 11.45 | 85 6.79 | 135 4.29.
- Ghat scene bboxes (Munshi_Ghat): landing x -30..30 y 1..15 top z -1; retaining wall x -36..36 y 13..14 z 2..5; palace_left x -39..-13 y 14..26 z 0..16; tower_left x -17..-12 z 20; palace_right x 4..28 y 16..28 z 0..14; tower_right x 25..30 z 21; pavilion x -6.5..2.5 y -3.5..5.5 walls z 1.0..4.2, arch cutter clear ~2.0 m high at 2.42 wide, wall arch centres local x -2.9, 0, 2.9; water surface near the landing edge z -2.4; boats: boat_0 x -5.5..1.5 y -11.5..-9.5 z -2..-1.1, boat_1 12.5..19.5 y -10.3..-8.7, boat_2 26.6..33.4 y -9.3..-6.7, skiff_0 4..8 y -13.2..-12.8, skiff_2 -9.8..-6.2 y -16.2..-13.8; stall_tarp_0 -19.3..-16.7 y 1..3, stall 1 6.7..9.3 y 4.5..6.5, stall 2 20.7..23.3 y 0.5..2.5; shed posts -15.3 and -12.7 y 5..7.
- Park scene bboxes (Millennium_Park): pavers x -9.8..8.2 y -5..1 z -0.2..0; picket fence y -4.4 x -9.7..9.7 z 0..0.9; benches y 0.1..0.6 x -8.3..-6.7, -5.8..-4.2, -3.3..-1.7, 1.7..3.3; white benches y 0.6..1.2; lanterns x -9, -3, 3, 9 y -0.3 z 3.5..4.0 on posts z 0..3.5; colonnade x 3..9 y -10..-5, columns (4, -5.5), (8, -5.5), (4, -9.5), (8, -9.5) z 0..5.5, ceiling z 5.5..5.8, back wall y -10.4..-10 z 0..6.2; trees x -10, -2, 10 canopy z 3.5..7.5; palms x -8, 18, 22, 26 z 0..5.6; bridge deck x -157..-143 y -10..330 z 9..11; pylons y 57..63 and 297..303 z 0..60; park_water z -1.4; highrise x 37..47 y -45..-35 z 40; launches x 16..33 y 9..13.
- Reference frame reads (mask-free VLM triage only; not gate evidence): KF-07 arch opening x 0.40..0.95, lip y 0.32..0.38; KF-27 lip 0.32..0.38 opening 0.14..0.82; KF-26 sky bands 0 0 .13 .15 .15 .23 .31 .50; KF-20 diya centre x 0.44..0.56 y 0.42..0.63; KF-13 steps descending to water lower-right; KF-17 hull right third, water left; KF-18 bench x 0.23, water/railing left, trees right; KF-30 bridge centred, railing bottom-right; KF-33 river left, railing diagonal bottom-left to right-centre, lamp row vanishing x 0.68.
- Reference blend measurements (bar): 23459 objects, 5979 meshes, 103 materials, 211 lights (177 point + 34 sun), 3918 GN modifiers
  (KIT_array, KIT_scatter), 17704 instances, 15915016 verts, 8423570 tris, 34 cameras KF01..KF33, one scene per keyframe.
- Our rejected file: 254 objects, 218 meshes, 0 materials, 2 lights, 10 GN modifiers, 285 instances, ~3.9k evaluated verts.
<!-- END-GENERATED-TABLES -->
### E. PER-SHOT FACT SHEETS (caption title, place, lens, frame, what the frame reads, what must exist, anchor candidates, known defects)

Marks: [ok]=read ok by triage before this prompt; [w]=flagged; [new]=never read. None of these is a gate. Each sheet is the input of its loop.

#### KF01 Munshi Ghat Wide Crane [ok]  place ghat | lens 24 mm | frame r-000
- Reads: The solved wide camera (object Munshi_Ghat_cam). Whole ghat: palace left, temple spire, steps, boats, river right. Foundation loop L1.
- Must exist in the shot: pavilion, facade_left/right, palace_left/right, towers, temple_shikhara, landing, flight, boats, water, bank_far
- Anchor candidates: corners of the palace blocks, tower tops, pavilion finial, water line; reference used as the first SAM2 target

#### KF02 Step Macro [w]  place ghat | lens 85 mm | frame r-004
- Reads: Marigold on wet step with rain rings, x ~0.38, low, tilted down. Our lens looked at water; the step tread must be the surface under the camera.
- Must exist in the shot: prop_marigold on a step tread at the raycast hit point; glisten material on the step
- Anchor candidates: flower mask centroid vs projected prop centre; tread edge line vs step edge

#### KF03 Ghat Landing [ok]  place ghat | lens 50 mm | frame r-005
- Reads: Wide landing: architecture left and centre, steps lower left, river and boats right, one standing figure.
- Must exist in the shot: all ghat architecture, figure stand-in, boats
- Anchor candidates: pavilion corner, palace corner, boat ends, figure height 1.65 m

#### KF04 Boat Prow [ok]  place ghat | lens 35 mm | frame r-006
- Reads: Low wide over a dark wooden boat hull with the arched ghat facade behind.
- Must exist in the shot: boat hull family (not a box), arcade facade behind
- Anchor candidates: hull gunwale ends, arch spring points, facade cornice

#### KF05 Park Promenade Rail [ok]  place park | lens 28 mm | frame r-001
- Reads: Promenade rail: railing receding left, river and distant bridge beyond, trees and lamps right.
- Must exist in the shot: balustrade run with KIT_array, lamps, trees, bridge
- Anchor candidates: rail post positions, lamp head, bridge deck centre

#### KF06 Puddle Mirror [w]  place park | lens 50 mm | frame r-007
- Reads: Close low view over wet paving, rain rings, reflected railing bars. Needs a wet paving material with roughness variation and a low diagonal view along the fence.
- Must exist in the shot: wet material; railing reflection is a material effect not geometry
- Anchor candidates: fence bar verticals in frame; paving horizon

#### KF07 Archway Framing [ok]  place ghat | lens 50 mm | frame r-008
- Reads: Framed through a stone arch: partial arch at left edge, pier x 0.15..0.38, main opening x 0.40..0.95, lip y 0.32..0.38, river, steps, boats, buildings beyond.
- Must exist in the shot: pavilion arch wall (multifoil cusps), outside view
- Anchor candidates: arch spring points at z 2.2, opening edges x, pier edges, boats, far bank line

#### KF08 Colonnade Tilt [ok]  place park | lens 24 mm | frame r-011
- Reads: Tilted low angle up through tall pale columns, roof beam, green trees; roll is visible in the reference (this shot fits roll as a sixth unknown).
- Must exist in the shot: colonnade columns real profile (base, shaft, capital), ceiling beam, trees
- Anchor candidates: column bases and capitals, ceiling edge

#### KF09 Silhouette Check [w]  place ghat | lens 85 mm | frame r-012
- Reads: Woman from behind at centre-left against steps/architecture left and misty river right; medium close at 85 mm.
- Must exist in the shot: figure stand-in (1.65 m) with shawl outline; steps behind
- Anchor candidates: figure head/feet rows, steps edge, water edge

#### KF10 Stair Transition [ok]  place ghat | lens 35 mm | frame r-013
- Reads: Wide stormy view: steps and temple buildings left, open teal river right; high vantage, tilted down.
- Must exist in the shot: ghat wide from height; water, sky
- Anchor candidates: pavilion, palace edge, water line

#### KF11 Teal Promenade [ok]  place park | lens 28 mm | frame r-014
- Reads: Promenade: rail and river left, lamp centre-left, trees right, distant bridge at left horizon.
- Must exist in the shot: balustrade, lamp, trees, bridge
- Anchor candidates: rail, lamp head, bridge

#### KF12 Lamp Halo [ok]  place park | lens 135 mm | frame r-015
- Reads: Glowing ornate lamp head centre, dark wet foliage around; low, tilted up.
- Must exist in the shot: lantern family with ornate head and emission globe, foliage clumps near
- Anchor candidates: lamp head centre and size at 3 m, foliage bbox

#### KF13 Descending Steps [ok]  place ghat | lens 50 mm | frame r-016
- Reads: Broad wet ghat steps descending diagonally to water lower right, upper terrace top right, two small figures mid-steps.
- Must exist in the shot: step family with rise 0.30 tread 0.45, figures
- Anchor candidates: step edge lines at two rows, water wedge, figures heights

#### KF14 Hand on Rail [w]  place park | lens 85 mm | frame r-017
- Reads: Hand and forearm on a wet dark rail, sleeve at right; blurred river and trees beyond.
- Must exist in the shot: hand/forearm stand-in on the rail; railing model
- Anchor candidates: rail top line, hand bbox

#### KF15 Balcony Look [w]  place ghat | lens 35 mm | frame r-018
- Reads: From inside a dark stone balcony through a shuttered window: river and pavilion beyond, frame and jamb at edges.
- Must exist in the shot: window wall with opening and shutters, interior dark; pavilion beyond
- Anchor candidates: opening edges, pavilion arch centre

#### KF16 Distant Bridge [ok]  place park | lens 135 mm | frame r-019
- Reads: Telephoto of the bridge across the river, pylons and deck, reflections.
- Must exist in the shot: bridge deck and pylons proper truss/beam detail, cables
- Anchor candidates: pylon centres, deck line

#### KF17 Oar Dip [ok]  place ghat | lens 50 mm | frame r-020
- Reads: Hull on right third, oar dipping diagonally into rippling water, splash.
- Must exist in the shot: boat hull, oar tube, water material
- Anchor candidates: hull gunwale, oar blade tip position

#### KF18 Lone Bench [w]  place park | lens 28 mm | frame r-021
- Reads: Lone bench x 0.23 left, balustrade and water left, path receding right, trees right, walker x 0.84.
- Must exist in the shot: bench family with slats, walker figure, balustrade
- Anchor candidates: bench seat corners, rail line, tree canopy top

#### KF19 Pre-Diya Amber [w]  place ghat | lens 50 mm | frame r-022
- Reads: Brass bowl on wet stone ledge centre-left, blurred river and boats upper left, steps rising right.
- Must exist in the shot: brass bowl lathe, ledge slab with lip
- Anchor candidates: bowl centre, ledge edge line, boat bbox

#### KF20 Amber Diya [ok]  place ghat | lens 85 mm | frame r-002
- Reads: Two-flame brass diya on wet carved ledge centre, river and boats left, steps right.
- Must exist in the shot: diya lathe (foot, bowl, rim), flame emission, carved frieze on the riser
- Anchor candidates: flame tip row, bowl centre, riser edge

#### KF21 Warm Steps [w]  place ghat | lens 35 mm | frame r-024
- Reads: Warm-lit wet steps with umbrella figures; shopfronts left, river and boats right; slightly down.
- Must exist in the shot: shopfront lit windows, figures with umbrellas, lamps
- Anchor candidates: lit window bbox, figure heights, boat

#### KF22 Amber Reflection [ok]  place park | lens 35 mm | frame r-025
- Reads: Reflected warm light on water beside the promenade edge.
- Must exist in the shot: water material; lamp reflection is a material effect
- Anchor candidates: reflection band on water

#### KF23 Floating Diya [w]  place ghat | lens 50 mm | frame r-026
- Reads: Floating lit diya foreground x 0.62 over dark water, dark moored boat behind; low water level, slightly down.
- Must exist in the shot: floating diya with flame emission, boat hull
- Anchor candidates: diya centre, waterline, hull gunwale

#### KF24 Backlit Rain [w]  place park | lens 85 mm | frame r-027
- Reads: Classical stone arch left two thirds, warm backlight flare right, rain streaks; low, tilted up. Park has no such arch asset.
- Must exist in the shot: park arch asset (new family; the Prinsep colonnade in the caption)
- Anchor candidates: arch curve, pier edge

#### KF25 Park Seated View [ok]  place park | lens 50 mm | frame r-003
- Reads: The solved park camera (Millennium_Park_cam). Park overview: benches, lamps, railing, water, bridge.
- Must exist in the shot: whole park
- Anchor candidates: bench, lamps, rail, bridge

#### KF26 Palace Look Up [w]  place ghat | lens 24 mm | frame r-029
- Reads: Night palace above broad steps: palace mass left with towers, open sky upper right, wet steps lower half, lamps glowing.
- Must exist in the shot: palace facade detail (bays, balconies, chhatris), wet steps, lamps emission
- Anchor candidates: tower tops, facade corners, skyline profile against sky

#### KF27 Archway Dripping [ok]  place ghat | lens 135 mm | frame r-030
- Reads: Close on a cusped arch lip at y 0.32..0.38, opening x 0.14..0.82 continuing to the bottom; amber stone lit behind, blue night void inside.
- Must exist in the shot: pavilion arch cusps (135 mm crops cusps large), amber lamp light inside
- Anchor candidates: cusp points, opening edges, lip row

#### KF28 Indigo Dusk [w]  place park | lens 28 mm | frame r-031
- Reads: Glowing lamp at x 0.50, indigo river and bridge left, promenade receding right with warm lights.
- Must exist in the shot: lamp emission, bridge, promenade
- Anchor candidates: lamp centre, bridge, vanishing point x

#### KF29 Ghat Approach [ok]  place ghat | lens 35 mm | frame r-032
- Reads: Twilight ghat steps, buildings, river, boat.
- Must exist in the shot: ghat wide
- Anchor candidates: corner anchors

#### KF30 Bridge Shimmer [ok]  place park | lens 28 mm | frame r-033
- Reads: Lit bridge centred, warm shimmers on water, railing bottom right foreground, trees right edge.
- Must exist in the shot: bridge with deck lights (emissive points), railing at the right
- Anchor candidates: pylon centres, deck row, railing line

#### KF31 Emptying Ghat [w]  place ghat | lens 35 mm | frame r-034
- Reads: High vantage down: broad empty steps left, river and boat right x 0.72 figure with umbrella, lit stone niche.
- Must exist in the shot: steps, niche lamp, figure
- Anchor candidates: step edges, figure, niche lamp

#### KF32 Water Reflection [ok]  place ghat | lens 85 mm | frame r-035
- Reads: Dark rippling water with a vertical gold reflection, narrow ghat edge at top.
- Must exist in the shot: water material; reflection is a material effect
- Anchor candidates: water top edge row, reflection band x

#### KF33 Horizon Hold [ok]  place park | lens 24 mm | frame r-036
- Reads: Night: river left, railing diagonal bottom-left to right-centre, promenade with lamp row vanishing right-centre, dark sky.
- Must exist in the shot: promenade night lights, railing, bridge lights far
- Anchor candidates: railing line, nearest lamp, vanishing point

#### KF34 Fade to Black [ok]  place park | lens 24 mm | frame r-037
- Reads: Near black frame, faint distant lights. Hold only; no framing target (gate G1..G5 declared not applicable, recorded).
- Must exist in the shot: nothing new
- Anchor candidates: none


### F. THE SOLVER AND ITS VERIFICATION (30 Dec 2026)
F.1 scripts/film_fit_cam.py implements section 5.7 (Gauss-Newton / Levenberg on
    C (3), yaw, pitch; residuals = anchor pixel errors / sigma, horizon row
    error, known-size pixel error). Output json has C, yaw, pitch, cost,
    singular values of the Jacobian, and the last trace rows. A singular
    value near zero = the shot is under-determined; add anchors (see 5.7).
F.2 Verification 1 (synthetic, exact recovery): true camera C=(-6,-8,1.5)
    yaw 140 pitch 3 lens 35, 6 anchors + horizon; starting guess
    (-4,-6,1.0) yaw 132 pitch 0. Solver returned (-6,-8,1.5) yaw 140.00
    pitch 3.00, cost 0.0, singular values [329.7, 303.8, 146.8, 28.1, 26.3].
F.3 Verification 2 (projector vs Blender): for KF-03_cam (yaw -90, pitch
    -1.62, lens 50, loc (-40,0,1.6)), three world points: blender
    world_to_camera_view (622.84, 305.41) (16.83, 165.90) (-260.91, 381.08)
    vs film_fit_cam.project (622.84, 305.41) (16.83, 165.90) (-260.91,
    381.08). Exact. NOTE: world_to_camera_view in background Blender needs
    co.matrix_world = Matrix.LocRotScale(co.location, co.rotation_euler,
    co.scale) first, or it returns garbage (the stale matrix trap, FR-008).
F.4 Usage per loop:
      1) write out/film/targets/KFxx_fit.json (anchors with target_px from
         the SAM2 mask table, horizon row from the water mask top, one or
         two known-size targets);
      2) .venv/bin/python scripts/film_fit_cam.py out/film/targets/KFxx_fit.json
      3) if the result converges, write the numbers into the SHOTS line of
         scripts/film_cameras_v2.py (position, yaw, horizon row from pitch:
         row = 0.5 - tan(pitch)*f_px/756), rebuild (build, gn), then run the
         probe (8.5) and the gates (8.7).
F.5 Solver listing follows (kept with the doc so a fresh session can read
    the whole method from this file alone).

```python
"""Camera fit by Gauss-Newton on SAM2-mask targets and 3D anchors (master prompt section 5.7).
Input: a JSON shot file (out/film/targets/KFxx_fit.json):
  {"lens": 50.0, "image": [1344, 756],
   "guess": {"C": [x, y, z], "yaw": 180.0, "pitch": 0.0},
   "anchors": [{"name": "...", "world": [x, y, z], "target_px": [px, py], "sigma": 2.0}, ...],
   "horizon": {"row_px": 300.0, "sigma": 2.0},
   "known": [{"name": "...", "metres": 2.0, "px": 580.0, "distance_anchor": 0, "sigma": 3.0}],
   "bounds": {"pitch": [-45, 45], "z_min": 0.0}}
Writes the fitted camera (C, yaw, pitch) and the trace; prints one FIT line.
Usage: .venv/bin/python scripts/film_fit_cam.py out/film/targets/KF07_fit.json [--apply]
--apply (with six.venv bpy): not here; application to the .blend is done by the camera table in film_cameras_v2.py.
"""
import sys, json, math
import numpy as np

W, H = 1344, 756

def basis(yaw_deg, pitch_deg):
    y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    # Blender camera: R = Rz(yaw) Rx(90 + pitch); forward = R @ (0,0,-1), right = R @ (1,0,0), up = R @ (0,1,0)
    fwd = np.array([-math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])
    right = np.array([math.cos(y), math.sin(y), 0.0])
    up = np.cross(right, fwd) * -1.0
    return fwd, right, up

def project(P, C, yaw, pitch, lens):
    fwd, right, up = basis(yaw, pitch)
    d = np.asarray(P, float) - np.asarray(C, float)
    zc = d @ fwd
    if abs(zc) < 1e-6: zc = 1e-6
    fpx = lens / 36.0 * W
    u = 0.5 + (d @ right) / zc * fpx / W
    v = 0.5 + (d @ up) / zc * fpx / H
    return np.array([u * W, v * H]), zc

def horizon_row(yaw, pitch, lens):
    fpx = lens / 36.0 * W
    return 0.5 * H - math.tan(math.radians(pitch)) * fpx

def residuals(x, shot):
    C = x[:3]; yaw = x[3]; pitch = x[4]; lens = shot['lens']
    r = []
    for a in shot.get('anchors', []):
        px, zc = project(a['world'], C, yaw, pitch, lens)
        sig = a.get('sigma', 2.0)
        r.extend([(px[0] - a['target_px'][0]) / sig, (px[1] - a['target_px'][1]) / sig])
    if 'horizon' in shot:
        h = shot['horizon']; r.append((horizon_row(yaw, pitch, lens) - h['row_px']) / h.get('sigma', 2.0))
    for kn in shot.get('known', []):
        a = shot['anchors'][kn.get('distance_anchor', 0)]
        px, zc = project(a['world'], C, yaw, pitch, lens)
        pp, _ = project(np.asarray(a['world']) + np.array([0, 0, kn['metres']]), C, yaw, pitch, lens)
        size_px = abs(pp[1] - px[1])
        r.append((size_px - kn['px']) / kn.get('sigma', 3.0))
    return np.array(r)

def solve(shot, iters=40):
    x = np.array(shot['guess']['C'] + [shot['guess']['yaw'], shot['guess']['pitch']], float)
    lam = 1e-2
    r = residuals(x, shot); E = float(r @ r)
    trace = [{'it': 0, 'cost': E, 'x': x.tolist()}]
    for it in range(1, iters + 1):
        J = np.zeros((len(r), 5))
        for j in range(5):
            h = 1e-4 * (10.0 if j < 3 and False else 1.0)
            dx = np.zeros(5); dx[j] = h if j < 3 else 1e-4
            J[:, j] = (residuals(x + dx, shot) - r) / dx[j]
        A = J.T @ J + lam * np.eye(5); g = J.T @ r
        step = -np.linalg.solve(A, g)
        xn = x + step
        b = shot.get('bounds', {})
        if 'pitch' in b: xn[4] = min(max(xn[4], b['pitch'][0]), b['pitch'][1])
        rn = residuals(xn, shot); En = float(rn @ rn)
        if En < E:
            x, r, E = xn, rn, En; lam = max(lam * 0.3, 1e-9)
        else:
            lam *= 10.0
            if lam > 1e6: break
        trace.append({'it': it, 'cost': E, 'x': x.tolist(), 'max_res_px': float(np.max(np.abs(r)) * 2.0) if len(r) else 0.0})
        if abs(step).max() < 1e-6: break
    # Jacobian conditioning at the solution
    J = np.zeros((len(r), 5))
    for j in range(5):
        dx = np.zeros(5); dx[j] = 1e-4 if j < 3 else 1e-4
        J[:, j] = (residuals(x + dx, shot) - r) / dx[j]
    sv = np.linalg.svd(J, compute_uv=False)
    return x, E, trace, sv

def main():
    shot = json.load(open(sys.argv[1]))
    x, E, trace, sv = solve(shot)
    out = {'C': x[:3].tolist(), 'yaw': float(x[3]), 'pitch': float(x[4]), 'cost': E, 'singular_values': sv.tolist(), 'trace': trace[-3:]}
    json.dump(out, open(sys.argv[1].replace('_fit.json', '_fit_result.json'), 'w'), indent=1)
    print('FIT C=(%.3f, %.3f, %.3f) yaw=%.2f pitch=%.2f cost=%.3f sv=%s' % (x[0], x[1], x[2], x[3], x[4], E, np.round(sv, 1)))
    print('TRACE', json.dumps(trace[-3:]))

if __name__ == '__main__':
    main()
```

### G. BUILD CATALOGUE (what the blockout must contain per place; counts from the reference frames)
G.1 Munshi Ghat
  - Steps and landing: long flights of stone steps (rise 0.30, tread 0.45),
    roughly 30 m wide, several flights with landings; slabs beveled 2 cm.
    Built by KIT_array of a step unit; a flight is one object.
    Landing slabs: widths 1.5 to 2.5 m with irregular joints (array with
    per-instance random scale).
  - Retaining wall with buttresses, 3 to 5 m high along the landing back,
    top coping. Behind it the palace facade.
  - Pavilion (chhatri): 8.6 m square, walls 3.2 m, 7 cusped arches (3 front,
    2 each side), plinth 1.0 m, four pillars (real lathe profile), roof slab,
    drum, ribbed spire, finial; total height ~10.6 m. Built: GN_Pavilion.
    Needs: crown mouldings (tube/lathe bands), cusped arch profile (the
    cutter is currently a rough cusped outline; cusps should be true
    multifoil), pillar base/capital profiles.
  - Palace blocks left and right: facades 14 to 16 m high with window bays
    (arched windows with shutters), balconies (slab + balusters), cornices,
    chhatris on the roof line (small domed kiosks), towers (taller, with a
    shaft and a chhatri), gates. Built: GN_Facade arrays (window bays).
    Needs: bay family (window opening, shutter, frame), cornice profiles,
    roof chhatri lathe, tower shaft/capital.
  - Temple spire (shikhara) far right: ribbed curvilinear tower with amalaka
    and kalasha. Currently one block. Needs a lathe+rib builder.
  - Boats: 3 large passenger boats (7 m, canopy on hoops) and 4 rowing
    skiffs (4 to 5 m), currently boxes. Needs the hull family (7.1.6).
  - Stalls: 3 tarped stalls (poles + sagging cloth roof) left of the ghat.
  - Lamps and wires: lamp posts along the landing, electric wires overhead
    (tube catenaries), small niche lamps in walls.
  - Figures: 2 to 4 stand-in figures for the shots that show them.
  - Water: one plane z -2.4 near the landing edge (measured), infinite
    plane is wrong for a blockout because it reads on the land side too:
    clip it to the river side.
G.2 Millennium Park
  - Promenade: brick pavers with a red brick band, planter wall, picket
    fence (balusters by KIT_array), benches (slatted: seat + back slats),
    white benches, lanterns (post + ornate head + globe, real profile),
    trees (trunk + branches + canopy clumps by KIT_scatter), palms (trunk +
    fronds by tube), planter boxes.
  - Colonnade: 4 tall pale columns (base, fluted shaft, capital), ceiling
    slab with beams, back wall, 5.5 m high; steps into it.
  - Bridge: long deck at z 9..11 with railing, cable stays (tube lines),
    two pylons 60 m high with cross beams; lamp points along the deck
    (the night shots read several warm points on it).
  - Launches and jetty at the near bank, highrise far behind, water plane
    clipped to the river side, brick ring planter.
G.3 Every scene: one sun (or off at night) and the lamps of that shot.
G.4 Counts target for a pass of the foundation loop L1: at least 200
    instance placements evaluated in the ghat scene, all part families
    present, at least 8 materials in the file, a sun in each of the two
    place scenes, and the wide camera G1 IoU >= 0.75 on sky, water, steps
    and wall classes together with G5 9/12.

### H. FIRST WORKED SEGMENTATION (KF-01 sky), PROOF THE PIPELINE RUNS
Command run 30 Dec 2026 (CPU, 7.4 s):
  out/film/masks/KF-01_prompt.json = {"classes": {"sky": [[672,60,1],
    [900,40,1], [400,50,1], [672,400,0]]}}
  ~/Documents/code/sketch-assets/.venv/bin/python scripts/film_sam2.py KF-01
Result: SAM2 KF-01 sky area 0.2218 of frame, bbox [270, 0, 1343, 320],
centroid (955.0, 134.0), row_top 0, col_min 270, col_max 1343, score
0.990. Read: the sky occupies the right 80 percent of the top rows down to
row 320 (y fraction 0..0.42) and is absent at the left (col < 270): the
left of the wide frame is architecture. This single mask already fixes for
KF-01: the horizon/skyline start row (320) and that the palace mass is on
the left. The same prompt json is the template: one point inside per class
part, one or more negative points on a neighbouring class.
Files: out/film/masks/KF-01_masks.json, out/film/masks/KF-01_masks.png.

### I. MEASUREMENT PROTOCOL PER CLASS (what number each class gives)
I.1 sky: area fraction; top row (always 0 for open sky at the top of the
    frame); the mask bottom edge per column is the SKYLINE. Fit the built
    scene's projected top edge against this bottom edge (residual per
    column, section 5.7 (b)).
I.2 water: area fraction; top row = the far water line = the horizon if
    the far bank is not in between; bottom edge where land covers water;
    left/right edges = the river's span. The top row of the water mask is
    the measured horizon row for G3 when the far bank is absent (KF-27,
    KF-32, KF-33) and the far bank mask top row serves when present.
I.3 far bank: top edge = bank skyline; its band height in pixels against
    the far bank geometry depth; and the water line beneath it.
I.4 steps / landing: bottom edge (where the camera's near ground starts),
    plus an edge-count along a vertical line through the steps: each step
    edge shows as a luminance line; count them between two rows to get
    the number of visible steps, then with rise 0.30 m the depth extent.
I.5 walls / facade: bbox; centroid; the column positions of facade corners
    (projected building corners in the reference must coincide with the
    mask's vertical edges); area fraction against the built facade area.
I.6 boats: one mask per separable hull; bottom row at the water line (the
    waterline), length in pixels (hull length 5 to 7 m) and the top of the
    canopy; a box boat fails the length-to-height ratio (7 m x 1 m hull
    gives about 7:1 at the waterline).
I.7 foliage: bbox and top edge; canopies are clumps, so the match is the
    envelope, not individual leaves; area fraction as a sanity number.
I.8 lamps: one mask per lit lamp globe (bright blob); centroid = the lamp
    head anchor target; glow radius in pixels gives the head real size at
    the fitted distance (lamp head ~0.4 m).
I.9 figures: height in pixels (1.65 m) and feet row (contact with ground
    plane: the row gives the distance by 5.4); head row gives the camera
    height relation.
I.10 near occluder (arch / window / railing): the mask's inner opening
    edges: left/right column of the opening at the spring row; the lip
    top row; the opening bottom row; these are the targets of the arch
    wall builder (KF-07, KF-15, KF-27).
I.11 reflection bands (water reflections, puddles): existence and column
    extent only; brightness/shimmer is a material property, never a fit
    target.

### J. GATE NEGATIVE TESTS (run each once, prove the gate can fail)
J.1 Shift the fitted camera 1 deg in yaw: G2 anchor residuals must rise
    and G1 must fall below 0.75 for a shot with a large mask (KF-07).
    If it does not, the gate is not sensitive enough: raise sigma and
    re-check.
J.2 Feed a wrong mask (KF-07 sky mask to KF-03): the IoU must collapse.
J.3 Feed the previous wrong camera (KF-26 at (-15,-3,-1.4)) to the gate:
    G5 must be below 9/12 (expected hits = pavilion wall instead of the
    sky gap).
J.4 A shot with no water in the reference (KF-14, KF-12): G3 is recorded
    not applicable; G1 over its classes must still pass. A gate that
    passes with zero classes compared is a failure of process.
J.5 Record the negative-test numbers in the loop record of L1 (the
    foundation loop owns gate proving).

### K. REPORTING RULES (to the owner and in the doc)
K.1 Every report line carries either a number or a file path. No
    adjectives ("looks good", "aligned") without a measurement.
K.2 A PASS is announced only with the gate numbers; a FAIL with the failing
    gate and its number; BLOCKED with the reason and the missing thing.
K.3 The owner's verdict history (FR-001, FR-002, FR-017) is part of every
    report header: the loop number and the count of PASS/FAIL so far.
K.4 Showing the file: open in his Blender GUI when asked; say which scene
    and camera are current.
K.5 No claim "done" for the blockout until the loop log has PASS for the
    foundation and for every KF shot (or a recorded N/A with reason, as
    KF-34).

### L. THE FOUNDATION LOOP L1 (do this first, nothing else)
L.0 Order of work inside L1:
  a) parts: lathe profiles (baluster, pillar shaft 0.35 r, capital, lamp
     post, lamp head, finial, dome, pot), tube (rail r 0.03, post r 0.04,
     oar, wire), slab (step 2.0 x 0.5 x 0.3 bevel 0.02, landing slab,
     wall panel), arch (cusped cutter with 5 cusps), leaves clump, hull
     loft, figure stand-in. Smoke-test each at build time and print
     verts/faces.
  b) materials: stone_wet, stone_dry, plaster_pale, wood, metal_dark,
     brass, leaf, cloth, brick, lamp_glow (section 7.2).
  c) kits: KIT_array and KIT_scatter as GN groups (7.4) plus the merge.
  d) scenes: per-KF scenes (empty at L1 except KF-01), each with camera
     named KFxx; MASTER holds place assemblies.
  e) place ghat master: steps flights (array), landing slabs, retaining
     wall, pavilion (GN_Pavilion on top of the part library), palace
     facades (GN_Facade with bay family), towers, temple spire, boats,
     stalls, lamps, trees.
  f) sun in Munshi_Ghat and Millennium_Park scenes; lamps at lantern
     points; world colour.
  g) run the KF-01 masks for: sky, far_bank, water, steps_landing,
     facade_left, facade_right, pavilion, boats, foliage.
  h) anchors from the built geometry; targets; fit (film_fit_cam.py);
     apply; probe; gates G1..G6.
L.1 Pass criteria of L1: G1..G6 for KF-01; part counts >= 200 instances;
    materials >= 8 in file; sun present; face count under 1 M; file
    opens in the owner's GUI with the ghat visible.
L.2 Failure classes expected and the first responses: F-STD if the wide
    still shows boxes (build parts, do not tweak camera); F-MATH if the
    skyline is off (recompute horizon row from the water mask); F-GEO if
    rays hit the pavilion from the wide camera (move the camera out, it
    is a real camera in the ghat: at least 8 m from the pavilion front
    wall per KF-07 numbers).

### M. CHANGE LOG OF THIS PROMPT
M.1 30 Dec 2026 v1.0: written after the owner's verdict (FR-001, FR-002).
    Sections 0-11 and appendices A to I generated. First real use of SAM2
    on KF-01 sky (section H). Solver and projector verified (F.2, F.3).
    Next edit (v1.1) must be a LOOP LOG entry, an FR entry, or a corrected
    number with the measurement that corrects it. Nothing is deleted.
M.2 30 Dec 2026 v1.1: doc fixes only, no loop run. (a) 5.3 horizon-row
    formula: removed the inverted draft expression; the exact form
    row_h = 0.5 - tan(p) * f_px / 756 stands alone. (b) L5 typo
    "wavelength" -> "Stale transforms". (c) 6.7 typo "vit" -> "vs".
    (d) Appendix C now reads out/film/masks/*.json: KF01 sky[x] (the one
    class masked so far), the rest blank. (e) film_prompt_tables.py now
    replaces only the block between its start and end marker comments; a
    regeneration before this fix wiped appendices E..U (recovered from
    commit 8fc3313). Recorded as FR-019. Doc about 114.4 thousand chars after this entry (about
    28.6k tokens at chars per 4); regeneration run twice, byte-identical.

=== LOOP L02 | KF-01 | 30 Dec 2026 | IN PROGRESS (layout audit done, no verdict yet) ===
Purpose: the next action named by L01/FR-020: measure the place layout from the KF-01 masks before
any camera fit. Tool: out/film/targets/KF-01_layout_audit.json (script numbers, lens 24, f 896 px,
horizon row 340 -> pitch +2.43 deg).
Step 0 (done) - distance from mask width and a known real size (D = W * f / px):
  facade_left 419 px, 26 m  -> 55.5 m;  towers 76 px, 5 m -> 58.2 m;  temple_spire 81 px, 4.8 m
  -> 52.4 m;  boats 213 px, 7 m -> 29.3 m;  figure 126 px, 1.65 m -> 11.6 m.
  The buildings cluster at 52-58 m: one line of buildings about 55 m from the camera.
Camera derived from those numbers (two independent checks agree):
  Cx from facade_left centroid column 181 (building centre x -26): Cx = +4.37
  Cy = 14 - 55.5 = -41.47
  Cz: figure feet row 649 -> elevation -14.4 deg -> Cz = 11.6 * tan(14.4) = 2.99 above the step the
  figure stands on. Check: same camera puts the figure head (row 523) at z 1.61 m vs 1.65 m actual
  (2.4 percent).
  Candidate camera: C = (4.37, -41.47, 2.99), yaw 0, pitch +2.43.
Implied world layout of KF-01 from that camera (x range, top z, at the class distance):
  facade_left  x -37.2..-11.3  top z 29.2   (our palace_left: x -39..-13, z 0..16 -> x right, height 13 m too low)
  facade_right x -12.5..+0.7   top z 25.4   (central block, MISSING in our model; our palace_right sits at x 4..28)
  towers       x  -4.2..+0.7   top z 26.1   (central gate tower; our towers are at x -17..-12 and 25..30)
  pavilion     x  -4.1..-1.7   z 22.1..26.1 (mask bbox lies inside the towers bbox: the chhatri sits on
                                             the tower top; our pavilion stands free at y -3.5..5.5)
  temple_spire x   3.8..+8.5   top z 17.4   (our temple_shikhara is at x 92.6..97.4: 90 m off, projects at 4047 px)
  retaining_wall x 4.9..10.0   z 1.1..5.5
  boats        x   7.5..14.4   (our boat_1 12.5..19.5: near)
  figure       (5.8, -29.9) z 0..1.6: the ghat surface extends to y about -30 at x 5.8, i.e. the
               steps run far into what our model calls water; our landing ends at y 1.
  water mask covers the right of the frame (cols 412..1343) and the steps the left (cols 0..949):
  the camera looks NORTH along the ghat, river on the east (+X) side, steps descending eastward.
  Our v3 layout has the steps descending toward -Y with the pavilion standing in the water.
Residual test (projector, C=(5.2,-43,4.1) yaw 0 pitch 2.43, 24 mm) vs mask targets: palace_left
  centre 182.5 px vs 181 (ok); tower_left top 373 px vs towers 578; temple top 4047 px vs 693;
  pavilion top 526 vs 560; all building tops 175-370 vs 66-191 rows (the model is 10-13 m too low).
Verdict: none yet at step 0. Loop L02 continues from this audit (see the L02 continued record below).

=== LOOP L02 (continued) | KF-01 | 30 Dec 2026 | verdict FAIL ===
Step a (layout rebuild to the audit numbers) DONE, files:
  scripts/film_build_v2.py: palace_left box 26 x 14 x 29.2 at (-24.25, 21, 14.6); palace_right (the
    central block) 13.2 x 12 x 25.4 at (-5.9, 22, 12.7); tower_oct 4.9 x 4.9 x 22.1; tower_left at
    (-1.75, 15.5, 11.05) with chhatri_left (2.6 wide) at 22.3, dome_left at 22.95, tspire_left at
    24.5 (crown top 26.0); the old right tower (x 27.5) removed (KF-01 sky reaches row 0 at col
    1001, no tall mass there); temple_shikhara 4.8 x 4.8 x 15.8 at (6.15, 10.9), amalaka 16.25,
    finial 17.0 (top 17.4); boat_1 moved to (10.9, -12.2); facade() call lists updated.
  scripts/film_gn.py: GN facade_left at (-37.2, 13.82, 3.0) Count 13 Storeys 8 Floor Height 3.3
    (top 29.4); GN facade_right at (-12.5, 15.82, 3.0) Count 7 Storeys 7 Floor Height 3.2 (top 25.4).
  scripts/film_cameras_v2.py: Munshi_Ghat_cam (KF-01) moved to (4.37, -41.47, 2.99), lens 24,
    horizon row 0.450 (pitch +2.43), yaw 0.
  scripts/film_gates.py NEW: G1 class IoU from the flat render vs SAM2 masks (classes rebuilt from
    the mask descriptor profiles), G3 horizon row, G5 4x3 raycast agreement; writes
    out/film/fits/<KF>_gates.json.
  scripts/film_overlay.py: scene view transform set to Standard (AgX shifted the flat palette; see FR-021).
  rebuilt: film_build_v2 -> film_gn -> film_props (96 ghat objects, 69 park objects, 10 props).
Step b (fit): anchors 9 (palace_left top corners, central block top corners, chhatri base corners,
  tower crown top, temple finial top, boat_1 centre) + horizon 340. Guess cost 111.9.
  film_fit_cam from the guess: cost 37.14, C=(-3.53, -48.58, 0.40), yaw -8.29, pitch 2.49,
  sv [8.17, 6.56, 2.97, 1.38, 0.34] (5th mode weak), residuals at the solution (px): palace_top_left
  (20.1,-26.3), palace_top_right (12.2,0.5), central_top_left (15.9,4.7), central_top_right
  (-10.1,14.9), chhatri_base_left (-8.2,-11.2), chhatri_base_right (-10.1,-9.5), tower_crown (-8.1,-5.0),
  temple_finial (-15.8,-5.2), boat1 (2.3,46.6), horizon -0.9. Max 46.6 px; NOT converged to 0.5 px.
  The 46.6 px row residual on the boat anchor is a target defect (the boat mask centroid row is not
  the hull centre z -1.95); the architecture anchors are 8-26 px = 0.5-1.7 deg. Because the fit is
  not confident (sv 0.34, boat outlier) the camera was NOT moved from the construction guess for the
  gates.
Step c (gates at the guess camera, out/film/fits/KF-01_gates.json):
  G1 IoU sky 0.534 | water 0.000 | steps 0.260 | stone 0.000 | boat 0.000 | foliage 0.000
  G3 not computable: the render has 0 water pixels (landing slab hides the water: see FR-023)
  G5 2/9 (grid table in the json; the foreground rays hit 'bridge_deck' - a Park asset is visible in
     the Munshi_Ghat scene's collections, see FR-023)
VERDICT L02: FAIL. G1 fails on every class except sky (0.534 < 0.75), G5 2/9 < 9/12, G3 NA.
Failure classes: F-TOOL (FR-021, FR-022: the two measurement tools were wrong and were fixed),
  F-GEO (FR-023: the foreground layout is still the old one).
FR-021 F-TOOL (found and fixed in L02). A flat-colour overlay rendered with the default AgX view
  transform does not output the palette colours: the first class-mask pass read 0 water pixels and
  79928 step pixels on a frame that shows blue water. Fix: view_transform Standard in film_overlay.
  Law: a colour-threshold measurement needs the render's colour pipeline pinned (Standard) and a
  palette residual check (min distance to the palette < 1.5 percent) before IoU is trusted.
FR-022 F-TOOL (found and fixed in L02). film_gates.py first raycast from an evaluated camera matrix
  that was still the identity: every ray hit 'A_landing' at the origin (G5 1/9). Fix: build the
  matrix from location and rotation_euler. Law: the FR-008 stale matrix applies to cameras in new
  probe scripts too; build the matrix explicitly.
FR-023 F-GEO. After the L02 layout rebuild the KF-01 camera (4.37, -41.47, 2.99) yaw 0 looks at a
  60 m landing slab (x -30..30, y -3..11, z 0) with the water plane z -2.4 behind it: the render
  has 0 water pixels, the raycast reads bridge_deck (a Park asset reachable from the ghat scene)
  where steps are expected, and the steps still descend toward -Y. The reference instead has the
  steps running along Y, descending east toward the river at x about +7, the ghat surface reaching
  y about -30 at x 5.8, and the free-standing GN pavilion still at (-2, 1) where the reference has
  the chhatri on the tower. Law: the foreground (steps, landing, water clip) and the asset
  visibility per scene are part of the layout and are rebuilt from the masks, not left from the
  previous model.
Next action (L02 loop c): rebuild the foreground to the measurement (flights along Y descending +X
  from the landing strip y 11..14; steps out to y -30; water clipped to x > ghat edge about 7; keep
  only the ghat asset collection in Munshi_Ghat scenes), decide the pavilion placement against the
  chhatri-on-tower measurement, then rerun the fit with a ground-contact anchor (figure feet
  (5.8, -29.9, 0)) and the gates.


=== L02 loop c inputs (foreground measured from the KF-01 masks, 30 Dec 2026) ===
Read from the SAM2 descriptor profiles (script print, not a render):
  steps_landing area 0.220 of frame; water area 0.244 of frame.
  water/steps boundary per row (cols): row 480: 657 | 510: 616 | 540: 558 | 570: 521 | 600: 469 |
    630: 414 | 660: 684 | 690: 758 | 720: 942 | 750: 996.
  Inverted through the camera (C 4.37, -41.47, 2.99; pitch 2.43; f 896) onto z = -2.4:
    row 630 boundary col 414 -> depth 22.8 m -> world (-2.2, -18.7)
    row 750 boundary col 996 -> depth 14.7 m -> world ( 9.7, -26.8)
  Waterline world slope dx/dy = -1.47 (the edge goes from (-2.2, -18.7) to (9.7, -26.8)); water on the
  larger-x side; the steps are on the smaller-x side. The line is NOT parallel to either world axis,
  so the ghat flights are oblique to the Y axis, not the axis-aligned flight of the v3 model.
  The steps mask also has a water band between rows 588..652 at col 500 and 463..660 at col 700
  (steps foreground below it rows 690..753): the flight descends away from the camera and then the
  near foreground steps are below the camera, i.e. two levels of the same flight, to be built as two
  flights with a landing between them.
Next action for the foreground rebuild (L02 loop c): replace the 60 x 14 landing slab with
  a) a landing strip along the building line (x -37..+2, y 11..14, z 0) and
  b) step flights running along the measured waterline direction (-0.83, 0.56) (edge line heading
     146 deg), descending perpendicular to it toward the water side, out to the measured water edge,
  then rerun film_overlay + film_gates KF-01.

M.7 30 Dec 2026 v1.6: L02 continued: layout rebuilt to the audit (palaces, central block, tower +
    chhatri, temple, boat_1, camera); film_gates.py added; fit cost 37.1 (not converged, sv 0.34);
    gates at the guess camera G1 sky 0.534 water 0.0 steps 0.26 stone 0.0 boat 0.0 foliage 0.0,
    G3 NA (0 render water pixels), G5 2/9; verdict FAIL; FR-021, FR-022 (tool faults fixed),
    FR-023 (foreground layout) added.
FR-025 F-MATH (major). The horizon-row relation has the wrong sign in the whole pipeline.
  Measured in Blender: camera rotation_euler.x = radians(90 + p) with p = +2.42 puts the horizon at
  row 416 (0.550), and a horizon at row 340 (0.450, above centre) is a camera pitched DOWN 2.42 deg.
  The law in section 5.3 (row_h = 0.5 - tan(p) f/H) and both scripts (place_cam pitch_deg, and
  film_fit_cam.horizon_row) encoded row_h = 0.5 - tan(p) f/H, so every camera placed from a
  horizon row was mirrored in pitch: the L02 camera set for horizon 0.45 rendered its horizon at
  0.550 (G3 measured 0.121 diff before the fix). Fixed in both scripts: pitch_deg = atan((row-0.5)H/f),
  horizon row = 0.5 H + tan(p) f_px. Consequence on the layout: elevations from the masks change by
  4.86 deg (elev = ang(row) - 2.43 instead of +2.43); the L02 heights (palace top 29.2, tower 26.1,
  temple 17.4) were 4-5 m too tall and the camera height (2.99 above the figure's step) wrong; with
  Cz 0.58 above the terrace (2.98 m above the water: the boat-row and figure-row drops agree) the
  corrected heights are palace top 21.3, central block 18.3, tower body 14.1 + crown to 17.8,
  temple finial 10.2, retaining wall top about -1.6 (base below water). All 34 cameras placed via
  place_cam horizon rows are invalidated and must be re-derived with the corrected sign (recorded as
  an invalidation of the earlier "fitted" cameras of 30 Dec; no PASS existed for any of them).
FR-026 F-GEO. After the FR-025 correction the foreground was rebuilt as an oblique terrace (240 x 70
  rotated -28.7 deg) + 8 oblique steps along the waterline (1.75,-32.4)-(6.68,-35.1) and the water
  plane enlarged to 2000 m. Gates KF-01: G1 sky 0.794 (PASS) water 0.206 steps 0.484 stone 0.576
  boat 0.137 foliage 0.000; G3 0.0021 (PASS); G5 4/9. The water mask is cut by the terrace: the
  grid rays at row 630 cols 504/840/1176 expect water (reference) but hit the terrace / steps; the
  terrace rectangle still covers the water side in the bottom-right; the oblique steps also do not
  line up with the waterline (rays hit landing_terrace where ghat_step_k is expected). Law: a
  rectangular terrace cannot be trimmed by rotation alone; the land polygon must be built to the
  measured waterline (and the step run 8 x 0.45 m = 3.6 m does not reach the measured 8-9 m waterline
  distance: re-measure the waterline from the corrected camera, then the step count).


=== LOOP L02 (loop c, after the FR-025 pitch fix) | KF-01 | verdict FAIL ===
What changed: pitch sign fixed in film_cameras_v2.pitch_deg and film_fit_cam.horizon_row (FR-025);
  film_gates.py: raycast now uses the SCENE's depsgraph (not MASTER's) and the palette is matched
  in sRGB (emission colours are linear); film_overlay view transform Standard; water plane 600 -> 2000 m
  (it ended at row 431); foreground rebuilt oblique (terrace 240 x 70 rotated -28.7 deg, 8 oblique
  steps, waterline P0 (1.75,-32.4) direction (0.877,-0.480)); heights corrected for the pitch sign
  (palace_left 21.3, central block 18.3, tower body 14.1 crown to 17.8, temple finial 10.2);
  free-standing GN pavilion removed (the chhatri is on the tower); GN flights removed.
Camera: guess (4.37,-41.47,0.58) yaw 0 pitch -2.43 horizon 0.4497; fit 9 anchors + horizon:
  guess cost 3.66; converged to cost 2.39 at C=(4.40,-41.33,0.66) yaw 0.26 pitch -2.44
  sv [8.44, 7.12, 3.36, 1.68, 0.44]; residuals px: palace_top_left -7.3, palace_top_right -0.2,
  central_top_left +8.7, central_top_right +5.6, chhatri_base_left -2.8, chhatri_base_right 0.0,
  tower_crown -0.9, temple_finial +4.0, boat1 (-7.2,-6.0), horizon -0.1. Max 8.7 px = 0.56 deg.
  Applied to the camera (4.40,-41.33,0.66) yaw 0.26 horizon 0.4495.
Gates (out/film/fits/KF-01_gates.json): G1 sky 0.794 | water 0.206 | steps 0.484 | stone 0.576 |
  boat 0.137 | foliage 0.000; G3 abs diff 0.0021 (PASS); G5 4/9 (table in the json).
VERDICT: FAIL (water, steps, stone, boat, foliage below 0.75; G5 4/9 < 9/12).
Failure class: F-GEO (FR-026): the terrace rectangle still covers water in the bottom right and the
  oblique steps do not line up with the waterline; water/steps boundary wrong.
Next: trim the land polygon to the measured waterline (no rectangle), re-measure the waterline from
  the corrected camera (step run 3.6 m vs measured 8-9 m distance), then rerun gates.

M.8 30 Dec 2026 v1.7: L02 loop c after FR-025 (pitch sign fixed in both scripts; all place_cam
    cameras invalidated and to be re-derived); oblique terrace + steps; water plane 2000 m; fit
    cost 2.39 (max residual 8.7 px); gates sky 0.794 PASS, G3 0.0021 PASS, water 0.206, steps 0.484,
    stone 0.576, boat 0.137, foliage 0.0, G5 4/9; verdict FAIL; FR-025, FR-026 added.
FR-027 F-TOOL. film_build_v2.box() calls bpy.ops.object.transform_apply(scale=True) but
  transform_apply defaults location, rotation, scale all True: the rotation placed in the mesh data
  and link(scene, name, src, loc, rot) added rotation a second time (double rotation). Found in the
  L02 oblique terrace: mesh bbox 233 x 200 for a 240 x 70 box (rotated 37 deg in the data) with the
  object also rotated -37.2 deg. Removed the link rotation for the terrace and the ghat steps.
  Law: an asset built with box(..., rot=R) already carries R in its mesh data; link it with rot 0.
  Symptom fixed: the terrace projected the wrong quadrilateral (water 0.119-0.206, the rays hit
  landing_terrace where water was expected).


=== L02 loop c, continued (foreground waterline scan) | KF-01 | verdict FAIL ===
Foreground variants tried at the fitted camera (4.40,-41.33,0.66) yaw 0.26 pitch -2.44, gates in
out/film/fits/KF-01_gates.json; the terrace and 8 oblique steps were re-placed each time:
  v1 waterline P0 (1.75,-32.4) dir (0.877,-0.480) [before FR-027]: G1 sky 0.794 water 0.206
     steps 0.484 stone 0.576 boat 0.137 foliage 0.0, G3 0.0021, G5 4/9
  v2 P0 (4.0,-39.0) dir (0.797,-0.605): water 0.119 steps 0.450 (1.5 m from camera: steps hidden)
  v3 P0 (2.9,-35.7): water 0.481 steps 0.000
  v4 P0 (0.68,-28.4) dir (0.702,-0.712) with the double rotation fixed (FR-027):
     G1 sky 0.794 water 0.267 steps 0.549 stone 0.542 boat 0.118 foliage 0.000, G3 0.0021, G5 4/9
     grid: rows 126: stone/stone/sky/sky ok except the two right skys hit none (sky computed from
     the world, ray_cast returns no object - expected); row 378 col 1176 water ok; row 630 all four
     cols hit landing_terrace (expected steps/water) - the flat terrace in front of the camera
     covers the bottom of the frame.
VERDICT: FAIL (water 0.267, steps 0.549, stone 0.542, boat 0.118, foliage 0.000 all < 0.75; G5 4/9).
Kept state: v4 (best water+steps sum of the four; sky and G3 PASS).
Failure class F-GEO: with the camera 0.58 m above a flat terrace, the bottom frame rows see the
  terrace floor at 1.4 m and the 3.6 m (8 x 0.45) flight falls below the frame; the reference shows
  the staircase from the bottom up, so the flight depth / the camera height above the flight is
  still wrong (the audit's Cz 0.58 and the figure at water level, or a longer flight, must be
  reconciled).
Next: measure the flight from the step-edge lines in the reference (I.4: count the visible step
  edges along a vertical through the steps mask) to get the run and the camera height above the top
  step; then re-place the flight and the camera z.

M.9 30 Dec 2026 v1.8: L02 loop c foreground waterline scan v1-v4; FR-027 double rotation in
    box()/link(); kept v4: G1 sky 0.794 PASS, water 0.267, steps 0.549, stone 0.542, boat 0.118,
    foliage 0.0, G3 0.0021 PASS, G5 4/9; verdict FAIL.
FR-028 F-MATH/F-GEO. Step-edge count on the KF-01 reference frame r-000 (protocol I.4): luminance
  profiles averaged over three column bands inside the steps mask, peaks of |dL/drow| > 2.0 with a
  6 px non-maximum rule, rows 400..755: cols 80-160 -> 22 edges; cols 250-330 -> 24 edges; cols
  560-640 -> 26 edges, with spacing 10-15 px in the far rows and 15-30 px near the bottom. The
  v4 foreground model has 8 steps (8 x 0.45 m run, 8 x 0.30 m rise = 3.6 m run, 2.4 m drop to the
  water). Twenty-odd visible step edges mean the visible flight drops about 20-24 x 0.30 = 6.0-7.2 m
  from the top step to the water, not 2.4 m: the camera is a high crane and the ghat steps stand
  about 6-7 m above the water, so the water surface datum used for the foreground (z -2.4 relative
  to the terrace top) is wrong by 4-5 m. Load-bearing consequence: Cz (0.58 above the terrace) and
  the building heights (palace top 21.3 etc.) were solved from the building anchors only; the
  absolute height of the camera above the water comes from this step count and was never used.
  Law: the vertical datum of a place must be set by a measured ground truth that is not traded off
  in the camera fit (a step count or a known-height object touching the ground), before the
  building heights are accepted from a fit.


=== L02 loop c: step-edge measurement (I.4) | KF-01 | verdict unchanged FAIL ===
Measured on r-000 (luminance step edges, rows 400..755): 22 edges (cols 80-160), 24 (cols 250-330),
26 (cols 560-640); spacing 10-15 px far, 15-30 px near the bottom. Interpretation: the visible
flight has about 20-24 steps; at rise 0.30 m the top step is 6.0-7.2 m above the water, not 2.4 m.
The v4 foreground (8 oblique steps, 2.4 m drop) is therefore the wrong size, and the water datum
relative to the terrace top is wrong by 4-5 m (FR-028). The camera height above the water and the
building heights must be re-solved with this constraint: Cz_above_water ~ 7.2 + 0.6 = 7.8 m,
terrace top ~ 7.2 m above water, palace top = terrace + 21.3 (if the palace base sits at the
terrace level).
Next: rebuild the foreground as a ~24-step flight (rise 0.30, tread 0.45 -> 7.2 m drop, 10.8 m run)
from the terrace edge to the water, set the water z = -7.2 relative to the terrace, re-derive Cz
from the construction (camera ~0.6 m above the top step) and re-run the fit (the fit will move
the heights consistently), then gates.

M.10 30 Dec 2026 v1.9: FR-028 added: I.4 step-edge count on r-000 gives 22/24/26 edges -> the
    visible flight has ~20-24 steps (6.0-7.2 m drop to the water), not 8 (2.4 m); the vertical
    datum of the foreground and Cz must be re-derived from the count.
FR-029 F-TOOL. film_gates.obj_group and film_overlay.color_for tested the stone list ('ghat' among its
  substrings) before the steps list ('step'), so ghat_step_* objects were classified stone: the KF-01
  gate reported steps IoU 0.000 while the rendered staircase covered the lower-left quadrant. The
  classifier, not the geometry, was wrong. Fixed by moving the steps test above the stone test in
  both files. Law: class rules are ordered most-specific first; a zero IoU on a class whose geometry
  exists in the render means read the classifier before touching the build.

=== L02 loop d: foreground from the measured mask boundary (I.2/I.4 + grid search) | KF-01 | FAIL ===
Camera in the blend (read, not assumed): Munshi_Ghat_cam loc (4.4,-41.33,0.66), rot_euler (87.56,0,0.26)
deg, lens 24 -> pitch -2.44, yaw 0.26 in the Blender rotation sense (the fit file's yaw 180 is the same
camera in the film_fit_cam basis; the two conventions differ by 180 - FR-003 again).
Waterline measured from the SAM2 water/steps boundary (165 boundary pixels, cols 694..949, rows 660..726):
least-squares line on the plane z = -H for H 3..7 gives direction (0.888,-0.461) heading 152.6 deg and
rms perpendicular 0.30-0.63 m; the waterline position depends on H (P0 = (4.66,-28.11) at H 4.0).
Grid search over H 2..6, N 16..36, tread 0.30..0.50 of an analytic staircase model against the reference
steps+water masks (film_gates ref_class_mask, every 3rd px): best plateau H 4.0 (all N/tread within
0.002 of each other) -> steps 0.514, water 0.574. Chosen: H 4.0, N 24, tread 0.45, rise 0.1667.
Build: WATER_Z -4.0; ghat_step_0..23 landward of the waterline; terrace landward of s 10.8; boat cluster
relocated to the boats mask bbox at z -4 (11.5,1.0) (15.5,3.8) (19.5,6.0); skiffs at (9,-2)..(22,4).
Gates: G1 sky 0.788 | water 0.528 | steps 0.509 | stone 0.597 | boat 0.306 | foliage 0.000
      G3 0.0058 | G5 6/9 (grid: steps at (168,630) hits ghat_step_23; water at (504,630) hits
      ghat_step_20; water (840,630) ok; water (1176,630) ok)
Verdict FAIL (G1: water, steps, stone, boat, foliage below 0.75). Best real-gate read of the foundation
shot so far; previous step was steps 0.000 water 0.330.
Failure class: F-STD (missing foliage on the ghat; boat cluster too small vs the boats mask; stone class
short) and F-TOOL FR-029 (the classifier bug that had hidden the steps class).
Next: trees/foliage behind the retaining wall (left of frame), the boat cluster sized to the boats mask
bbox (767..980 x 370..456), the retaining wall body at (7.58,18.24) from pixel (724,410); re-run gates.

M.11 30 Dec 2026 v1.10: FR-029 added (classifier order: ghat matched before step); L02 loop d
    recorded (waterline from the mask boundary, H 4.0 N 24 tread 0.45, gates water 0.528 steps 0.509
    stone 0.597 sky 0.788 boat 0.306 foliage 0.000, G3 0.0058, G5 6/9; FAIL).

=== L02 loop e: foliage + pier from the mask | KF-01 | FAIL ===
Foliage mask (bbox cols 80..861 rows 0..307, area 0.0115): two clusters - A cols 60..320 rows 0..64 (roofline trees),
B cols 720..860 rows 246..307 (bank trees in front of the buildings). Tree canopies placed by backward ray
intersection at y = 12.0 (in front of the palace facade at y 14): A at (-29.99,19.46) (-25.73,19.77) (-21.46,19.45)
(-17.79,18.21); B at (8.83,4.53) (11.82,5.13) (14.80,3.63) (z = canopy centre, radius 2.5, height 4.0).
First attempt at y 18.0 was inside the palace box (y 14..26): foliage rendered 0 px (FR-030 below).
Gates: G1 sky 0.789 | water 0.533 | steps 0.510 | stone 0.617 | boat 0.306 | foliage 0.374
      G3 0.0058 | G5 6/9 (unchanged grid)
Verdict FAIL (water 0.533, steps 0.510, stone 0.617, boat 0.306, foliage 0.374 all below 0.75).
Failure class: F-STD (foliage cluster shapes too small vs the reference; boats cluster still 0.306; stone 0.617).
Next: boat cluster sized to the boats mask bbox (767..980 x 370..456); widen the canopy scatter to cover the
foliage mask's cluster A rows 0..64; check the temple_spire / tower masks for the stone class diff.

FR-030 F-GEO. Tree canopies for the KF-01 foliage class were first placed at y = 18.0, inside the palace box
  (y 14..26): they rendered no pixels (foliage IoU 0.000 with 7 tree objects confirmed in the scene and
  projecting to the right pixels 120..272 / 20..36). Moved to y = 12.0 (in front of the facade) by backward
  ray intersection from the mask pixels: foliage 0.374. Law: a placed object is projected before its class
  IoU is judged - an object inside another body adds nothing to the render mask.

=== L02 loop f: the far flight across the inlet | KF-01 | FAIL ===
Per-class diff at 480x270 showed the water false-positive 20,132 px (render water 47,713 vs ref 31,652) in a band
at 480-rows 154..185, cols 40..200, where the reference has steps. Measured the water mask's LEFT boundary per row
(water is to the right of it): col 769 row 430, 680/470, 616/510, 546/550, 492/590, 414/630 -> on the water plane z -4.0
these are (9.2,5.1) -> (0.19,-26.8): a second waterline (the inlet's far edge) heading 74.4 deg (u2 0.269,0.962),
meeting the near waterline (heading 152.6 deg) near (0.2,-27): the ghat forms a corner/bay, the camera at the apex.
Built the far flight: 8 steps (rise 0.1667, tread 0.45) ascending from that waterline toward -x (w2 -0.962,0.269);
N = 8 from the top-edge row equation 0.66+0.1667N = 0.1235*(14.54+0.121N) -> N 7.5. Objects ghat_fstep_0..7.
Gates: G1 sky 0.789 | water 0.598 | steps 0.655 | stone 0.614 | boat 0.305 | foliage 0.377
      G3 0.0058 | G5 6/9 (unchanged)
Verdict FAIL (steps 0.655, stone 0.614, water 0.598, foliage 0.377, boat 0.305 below 0.75).
Delta from loop e: water 0.533 -> 0.598, steps 0.510 -> 0.655; stone 0.617 -> 0.614 (far flight covers a few stone px).
Failure class: F-STD (the far flight has 8 steps against the reference's upper flights: steps mask top still at
row 394 above our top edge 430; boats 0.305; foliage 0.377).
Next: add the upper flight(s) above the far flight's top edge (steps mask rows 394..430 cols 328..671);
boat cluster from boats mask (ref 1,394 px vs ren 1,072, FP 494 / FN 816: the cluster is offset, not just small).


=== L02 loop g: boat cluster + foliage scale from mask bboxes | KF-01 | FAIL ===
Boat class diff: ref bbox (767,369)-(977,453) centroid (885,421) 1,394 px; render bbox (736,392)-(1041,434) centroid (886,414)
1,082 px -> the cluster was too wide (305 px vs 210) and half the height (42 px vs 84). Back-projected the mask bbox at z -4:
bottom row 453 -> y -4.3 x 8.2..16.8; so the hulls moved nearer/tighter: boat_0 (10.5,-3.0), boat_1 (13.5,-1.0),
boat_2 (16.5,0.5); canopies raised to WATER_Z+2.9 (top -0.4 = 3.6 m above water; 84 px at 37 m = 3.5 m);
skiffs (9,-4.5) (12.5,-5.5) (18.5,-3.0) (21,1.5).
Foliage diff: render 3,741 px vs ref 1,543; bands rows 0-84 ren 2343 vs ref 1175, rows 251-336 ren 1122 vs ref 349
(canopy r 2.6 at 53 m = 44 px radius). All seven canopies scaled (0.62, 0.62, 0.52).
Gates: G1 sky 0.790 | water 0.598 | steps 0.657 | stone 0.611 | boat 0.319 | foliage 0.394
      G3 0.0058 | G5 6/9
Verdict FAIL. Deltas from loop f: boat 0.305 -> 0.319, foliage 0.377 -> 0.394, steps 0.655 -> 0.657,
stone 0.614 -> 0.611, water 0.598 =.
Failure class: F-STD (the boat mask's upper rows 369..400 are far moored boats at x 14..37 (z -2.5 plane at y 55),
not built; foliage cluster A still 2x the reference area; the stone FP 8,308 px is the largest single class error).
Next: the far boats for the boat mask top band at (14..37, 55) z -2.5; the stone class diff (grid cell row 0 col 3
= 1,164 px at 480: the facade_left/tower top area: render stone where the reference has sky/foliage).

FR-031 F-STD. Boat cluster and foliage canopies placed from centroid only (loop f) gave boat IoU 0.305 and
  foliage 0.374: the boat cluster was 305 px wide against the mask 210 and 42 px tall against 84; the canopies
  were 3,741 px against the mask 1,543. Fix in loop g: bbox corners back-projected to the z -4 plane gave the
  cluster box (8.2..16.8, y -4.3); canopy scale 0.62. Law: place a clustered prop from the mask bbox corners
  back-projected at the plane it stands on, not from the centroid; check the rendered area against the mask area.

=== L02 loop h: stone class diff -> retaining wall length | KF-01 | FAIL ===
Stone diff (render 27,786 px vs ref 20,643, FP 8,308): the 6x10 cell table showed the FP concentrated in
rows 252..378 across all columns 0..1209 (cells 469/652/576/967/459/783/628/844/743) and in rows 0..126
cols 134..672. Raycast probes: (1000,300) and (1100,300) both hit retaining_wall at 58.2 / 60.5 m - the wall
box was 72 m wide (x -36..36) so its right half projected across cols 672..1180 where the reference is
water/sky. Reference stone masks all end at col <= 763 (temple_spire 743, retaining_wall pier 763).
Fix: retaining_wall box 72 -> 46 m, centre x 0 -> -13 (spans -36..10; col 763 at y 13.7 = x 10.0).
Gates: G1 sky 0.816 | water 0.598 | steps 0.656 | stone 0.664 | boat 0.319 | foliage 0.394
      G3 0.0058 | G5 6/9
Verdict FAIL (all classes below 0.75). Deltas from loop g: stone 0.611 -> 0.664, sky 0.790 -> 0.816,
steps 0.657 -> 0.656, water, boat, foliage unchanged.
Failure class: F-STD (wall length unchecked against the mask extent; remaining FPs rows 0-126 cols 134-672).
Next: the rows 0..126 cols 268..403 stone FP 1,251 px: raycast (330,60) hits facade_left at 61.2 m where the
reference has foliage/sky: the palace_left top / chhatri is too tall on its right part; check with probes
along row 60.

FR-032 F-STD. The retaining wall box (72 m, x -36..36) projected over cols 672..1180 rows 252..378 where
  the reference masks end at col 763: stone false-positive 8,308 px (IoU 0.611). Shortened to 46 m (x -36..10),
  centre -13: stone 0.664, sky 0.816. Law: a long wall or facade box is checked for its projected column
  range against the union of the reference masks before the class IoU is read.

=== L02 loop i: water false-positive -> far flight 20 steps, wall down to ground | KF-01 | FAIL ===
Water diff (ren 41,467 px vs ref 31,652, FP 9,815): 7x10 cell table -> rows 324..432 cols 0..672 = 6,719 px water
where the reference has the far ghat's upper steps and wall; probe (100,380) (300,380) (500,380) (200,420)
(400,420) all hit water at 100-123 m (points x -62..-16, y +62) = the water plane seen beyond the buildings.
Also rows 432..540 cols 0..537 = 4,692 px (probes (100,480) (300,480) (100,520) hit water 27-35 m at
(-14.8,-11.8)..(-10.5,-18.4)): the far flight stopped at its 8th step (top row 430) and the retaining wall box
floated (z 1.95..5.15) so water showed beneath it.
Fix: far flight 8 -> 20 steps (top z -0.67, projected row ~410); retaining wall height 3.2 -> 5.35 m, z centre
3.55 -> 2.475 (bottom at z -0.2 = ground).
Gates: G1 sky 0.820 | water 0.764 | steps 0.665 | stone 0.649 | boat 0.319 | foliage 0.395
      G3 0.0058 | G5 6/9
Verdict FAIL. Deltas from loop h: water 0.598 -> 0.764 (first class above 0.75 besides sky),
steps 0.656 -> 0.665, sky 0.816 -> 0.820, stone 0.664 -> 0.649 (wall extension adds stone rows 330..378),
boat, foliage unchanged.
Failure class: F-STD (far ghat above row 410 still missing; boats 0.319; foliage 0.395).
Next: the far ghat upper wall/buildings above the far flight's top (reference rows 330..410); boat mask top band.


=== L02 loop j: boat cluster measured with depsgraph projection (FR-008) and moved | KF-01 | FAIL ===
Boat mask diff after loop i: ref 1,394 px, ren 1,336 px, inter 660, FP 676, FN 734, IoU 0.319.
Row bands (full-res rows): ref rows 372..461, cols 767..977; ren rows 361..450, cols 739..1041.
First bounding-box probe gave identical rows 334..354 cols 503..656 for every boat (bound_box with a stale
matrix_world, FR-008); repeated with ob.evaluated_get(dg).matrix_world it gave: hulls rows 408..443 cols 745..1000,
canopies rows 378..400 cols 799..961, skiffs rows 414..447 cols 774..1014.
Changes: canopy boxes (3.0 x 1.5 x 0.7 m) z centre WATER_Z+2.45 -> +2.20 (bottom was 8 rows above the hull top,
rows 397..408 had no boat silhouette); hulls z centre WATER_Z+0.45 -> +0.10 (bottom row 443 vs waterline at 452);
thwarts follow the hull; boats x 10.5/13.5/16.5 -> 11.8/13.8/15.2 (right edge cols 1041 -> 1000 vs ref 977);
skiffs x (9.0, 12.5, 18.5, 21.0) -> (11.2, 13.4, 15.6, 17.4) (left edge 739 -> 750 vs ref 767).
Two steps: boat IoU 0.319 -> 0.494 (canopy -0.25 m, x 11.3/13.8/16.0) -> 0.536 (hull -0.35 m, x 11.8/13.8/15.2).
Gates: G1 sky 0.820 | water 0.773 | steps 0.661 | stone 0.650 | boat 0.536 | foliage 0.398
      G3 0.0058 | G5 6/9
Verdict FAIL. Failure class: F-STD (boats are still boxes with one canopy slab: the hull profile of 7.1.6 is not built;
the ref silhouette has a continuous canopy-on-hoops mass rows 380..456 and our mass is three separate boxes).
Next: hull family (7.1.6) as the part replacing the box; boat mask top band rows 380..397 is the canopy roof line.


=== L02 loop k: foliage by tree placement (sweep of 6 placements) | KF-01 | FAIL (state restored to loop j) ===
Foliage diff at loop j: ref 1,543 px, ren 1,560 px, inter 883, FP 677, FN 660, IoU 0.398.
Ref foliage has three separate clusters: top-left wedge rows 0..62 full-res cols 56..324, deepest rows 60..62 at
cols 190..290; bank band rows 226..302 cols 772..859 (303 px); far-right clump rows 302..378 cols 942..1083 (65 px).
Placed trees measured with the evaluated depsgraph (probe7, after the FR-008 trap in loop j): tree k at location z:
bbox rows -9..46 cols 44..133 (tree 0), 119..203 (-14..41), 194..274 (-9..46), 259..335 (12..67), 723..779 (254..293),
772..832 (243..283), 821..883 (269..308). The bbox sits 4.0 m BELOW the object location (rows 46 = z 15.5, location
z 19.46); canopy z scale 0.52 gives 2.46 m tall (55 rows at 40 m), 17.5 px per metre in x, 18.7 rows per metre in z.
Trials (all: full rebuild build -> gn -> props, overlay 16 spp, gates KF-01):
 1. bank trees z scale 0.85, z 5.75, x 11.5/13.6/15.8 (+ far-right tree x 25, z 2.6): foliage 0.316, sky 0.803
    (measured trees rows 221..284 cols 767..901 = 425 px band against ref 303; sky lost rows 221..226 above the band).
 2. same, 2 bank trees only in loop j position scale 0.52 (state of loop j): 0.398.
 3. bank trees z 1.00 z 5.35, 2 trees: 0.350, sky 0.809.
 4. far-right tree alone added: 0.348.
 5. roofline trees z +1.4 (location 20.9..21.1, sx 0.55): 0.282 (the wedge only reaches row 62; the band rows 0..4
    matches 256 vs 257 but rows 8..24 have 0 against 217+211+177+65: a uniform row of trees cannot make a wedge).
 6. roofline all -0.7: 0.333.
 7. roofline trees 2 and 3 only lowered (z 18.80, 17.45): 0.373.
Final: loop j tree block restored byte-for-byte (git show df55a29): G1 sky 0.820 | water 0.773 | steps 0.661 |
stone 0.650 | boat 0.536 | foliage 0.398; G3 0.0058 | G5 6/9.
Verdict FAIL. Failure class: F-STD. Seven placement sweeps cannot pass the foliage class: the reference cluster is a
shape (wedge + clump), not a box envelope; the class needs the leaf-clump family (7.1.5) scattered over a canopy
ellipsoid, not scaled cylinders. Same conclusion reaches the boat class (loop j): the part family, not the placement.


=== L02 loop l: part family - clump canopy (7.1.5) replaces the cone | KF-01 | FAIL (foliage 0.398 -> 0.439) ===
Why: loop k proved seven tree placements cannot pass foliage (best 0.398, the rest 0.282..0.373): the reference
foliage is a cluster shape, not a box envelope. So the part family, not the placement.
Added: scripts/film_parts.py canopy(name, R=2.6, H=4.0, top_r=1.2, clumps=44, cards=7, csize=1.25, seed=3): leaf
cards (quads, no textures) scattered on a truncated-cone envelope, base z -H/2, top z +H/2; same envelope numbers
as the old cone so every placement keeps its measured position. Smoke: 1,232 verts, 308 faces per canopy.
M['tree'] in scripts/film_build_v2.py is now that mesh (object name tree_canopy, 15 ghat trees + park trees share it);
the 20-vertex cone is gone.
Measured: foliage inter 1066 FP 888 FN 477 (was inter 883 FP 677 FN 660): the clump silhouette fills the ref
cluster interiors much better (inter +183) at the cost of more ragged FP (677 -> 888).
Band check after the change: rows 0..75 ref 1175 ren 1223 cols 56..330 vs 81..319; rows 226..302 ref 303 ren 594
cols 730..876 vs 772..859 (the three bank trees are now too big); rows 302..378 ref 65 ren 57; rows 378..453 ren 80
FP (cards hang below the bank band).
Trial: bank trees z scale 0.52 -> 0.36, x 0.62 -> 0.46, z raised 0.3 -> foliage 0.409, sky 0.816 (both worse) -> reverted.
Final gates: G1 sky 0.824 | water 0.773 | steps 0.661 | stone 0.651 | boat 0.536 | foliage 0.439 | G3 0.0058 | G5 6/9.
Verdict FAIL. Failure class: F-STD (foliage still needs: 2 of the bank trees instead of 3 at loop j size, and the
canopy cards on the roofline trees trimmed cols 56..330 against ref 81..319). Next asset: the lofted hull (7.1.6,
film_parts.hull exists: stations along X, U sections) in place of hull_mesh sheared boxes for the boat class (0.536).


=== L02 loop m: part family - lofted hull (7.1.6) replaces the sheared box | KF-01 | FAIL (boat 0.536 -> 0.517) ===
film_parts.hull (stations along X, U sections, ends narrow and rise) replaced hull_mesh (a sheared cube) in
film_build_v2: M['hull'] = part('boat_hull', FP.hull(L 7.0, W 2.0, H 1.6, n 12, rise 0.45)), M['skiff'] =
part('skiff_hull', FP.hull(L 4.0, W 1.3, H 1.0, n 8, rise 0.28)); a film_parts import and a part() helper added.
The loft's z origin is the gunwale (z 0 at the top, bottom at -0.55 H), not the box centre, so every boat z went
WATER_Z+0.10 -> +0.55 (loft top at the old box top) and the skiffs +0.25 -> +0.80.
Measured, in order:
 1. same dims as the box (W 1.8, H 0.95) at z +0.10: boat 0.446, water 0.778. Diff: FP 70 FN 741, rows 406..422
    empty (the loft top sat 0.45 m lower than the box top), hull occupied only rows 431..456.
 2. W 2.0, H 1.6, z +0.55: boat 0.517, water 0.774. Diff: inter 763 FP 83 FN 631; rows 414..422 30 px (ref 128),
    cols 812..940 against ref 840..954 (left by 20 px), rows 448..456 26 px against ref 161 (U section thin at the waterline).
 3. bilge exponent 1.3 -> 0.7 (fuller section), boats x +0.6, z +0.80, skiffs z +1.05: boat 0.509; rows 439..448
    fell 167 -> 121 at the same z (the fuller section took the upper silhouette), rows 448..456 stayed 13.
 4. bilge 0.7 back at z +0.55, x +0.2: boat 0.515.
 5. exponent 1.3, x 11.8/13.8/15.2, z +0.55 (kept): boat 0.517; foliage reads 0.435 here against 0.439 in loop l
    (16 spp flat-colour threshold, the canopy cards are the same geometry: sampling noise, recorded not averaged).
Final gates: G1 sky 0.824 | water 0.774 | steps 0.661 | stone 0.651 | boat 0.517 | foliage 0.435 | G3 0.0058 | G5 6/9.
Verdict FAIL. Bookkeeping: the box boat scored 0.536, the loft 0.517; the loft is kept because 7.1.6 and L12 forbid the
box boat (a sheared cube has no hull section); the 0.019 is the missing curved canopy on two hoops and the gap band
rows 406..422. Failure class: F-STD. Next: canopy on two hoops (7.1.6) for rows 380..422, and the rows 448..456
waterline band (hull sides fuller at the bottom without raising the top).


=== L02 loop n: part family - curved boat canopy (7.1.6) + hull section | KF-01 | FAIL (boat 0.517 -> 0.643) ===
Added film_parts.boat_canopy(name, L 3.0, W 1.5, H, nx 8, na 10): a vault shell, super-elliptic arc section
(sin^0.8) extruded along X, eave line at z 0, crown at z H. M['canopy'] is now that shell (object name boat_canopy)
in place of the 3.0 x 1.5 x 0.7 box; the box bottom (WATER_Z+1.85) became the eave base.
Measured, in order (each: build -> gn -> props, overlay 16 spp, gates KF-01):
 1. vault H 0.7, base 1.85, hull as loop m (H 1.6, z +0.55): boat 0.506 (was 0.517). Top profile arched: crown row
    386 against the box's flat 380, eave row 403, band rows 380..386 only 47 px (ref 69), rows 408..420 empty (2..36 px).
 2. vault H 0.9 (crown 2.75 above water), hull H 1.4, hull z +0.75: boat 0.571 (inter 856, FP 106, FN 538).
    Rows 403..420 still short (25, 2, 36 px) and rows 448..453 zero (ref 117): hull too shallow below.
 3. vault H 1.1 base 1.65 (crown unchanged 2.75, eave 408), hull H 1.9, hull z +0.90 (gunwale row 413, bottom
    z -4.15 under the water plane -4.0): boat 0.641 (inter 986, FP 145, FN 408). Rows 448..453 19 px (ref 117),
    453..459 0 (ref 44): the U section is a deep V at the waterline.
 4. hull bilge exponent 1.3 -> 0.75 (fuller section, film_parts.hull): boat 0.643, water 0.768. Kept.
Final gates: G1 sky 0.824 | water 0.768 | steps 0.661 | stone 0.651 | boat 0.643 | foliage 0.437 | G3 0.0058 | G5 6/9.
Verdict FAIL. Failure class: F-STD. Boat is now above the box boat (0.536) and above the loop m loft (0.517) on the
same 7.1.6 family. Remaining: rows 448..459 (hull flare at the waterline: 19 px against 117; need a fuller bilge or
the waterline row is set by the water plane), rows 408..414 (37 px against 84: canopy eave to gunwale gap), cols
812..937 against ref 840..954 (boats 0.3 m left). Hoops (two ribs per canopy) not yet built: the shell only.


=== L02 loop o: foliage band table, three changes at once | KF-01 | FAIL (0.437 -> 0.374, reverted) ===
Band table of the loop l clump canopy state (foliage inter 1066 FP 899 FN 477, IoU 0.4365):
  rows 0..75    ref 1175 cols 81..319   ren 1223 cols 56..330   inter 774
  rows 226..302 ref  303 cols 772..859  ren  594 cols 730..876  inter 280
  rows 302..378 ref   65 cols 842..1083 ren   57 cols 823..879  inter 12
  rows 378..453 ref    0                ren   91 cols 778..968  inter 0   (cards of the bank trees hang below)
One trial with three changes at once: roofline sx 0.62 -> 0.56 and x +0.7; bank trees 3 -> 2 (drop x 8.83), sx 0.5,
sz 0.42, z +0.3; add one tree at x 22.5, z 2.6 for the far-right clump. Result foliage 0.374, sky 0.821:
  rows 0..75    1115 cols 70..338 inter 688  (worse: -86 inter)
  rows 226..302  357 cols 781..996 inter 201 (worse: -79 inter, but the row count went 594 -> 357, closer to ref 303)
  rows 302..378  163 cols 949..1010 inter 0  (the added tree projects at 949..1010, the ref clump is at 842..1083 with
                                              65 px total: no overlap at that column range)
Reverted to the loop l tree block; gates restored: G1 sky 0.824 | water 0.768 | steps 0.661 | stone 0.651 | boat 0.643 |
foliage 0.437 | G3 0.0058 | G5 6/9.
Verdict FAIL. Failure class: F-PROC (three variables moved in one trial: the row-count gain of the bank change cannot be
separated from the inter loss of the roofline change). Repeat with ONE variable per trial, and only from the band that
is largest: the roofline band (inter 774 of 1066) and the bank band (inter 280). The far-right clump (65 px cols
842..1083, rows 302..378) is the same 65 px as the band at 842..940 already covered by the bank trees: check the ref
mask columns before adding a tree for it (cols 949..1010 gave 0 overlap).


=== L02 loop p: foliage one-variable trials around the loop l optimum | KF-01 | FAIL (all worse, reverted) ===
Reference area vs render area of the foliage class (480x270 mask px): ref 1543, ren 1965 (inter 1066 FP 899 FN 477).
Per cluster: top-left rows 0..75 ref 1175 ren 1223 (area matches); bank rows 226..302 ref 303 ren 594 (2x too much);
far clump rows 302..378 ref 65 ren 57.
Single-variable trials from the loop l state (0.437):
 1. roofline trees x-scale 0.62 -> 0.56 (4 trees only): foliage 0.421.
 2. canopy cards per clump 7 -> 11 (film_build_v2 canopy call): foliage 0.421. Mask area ren 2085 (FP 1010), band
    rows 0..75 1303 vs 1223 -> the class is already 27 percent over area, so density up adds FP.
 3. canopy cards per clump 7 -> 4: foliage 0.419 (density down adds FN).
Each reverted; state restored (cards 7, clumps 44, csize 1.25, loop l tree transforms).
Final gates: G1 sky 0.824 | water 0.768 | steps 0.661 | stone 0.651 | boat 0.643 | foliage 0.437 | G3 0.0058 | G5 6/9.
Verdict FAIL. Failure class: F-STD. Recorded conclusion: the clump canopy is at a local optimum for density (cards 4,
7, 11: 0.419, 0.437, 0.421) and for uniform scaling (sx 0.56: 0.421); the remaining error is SHAPE, not density: the
ref top-left cluster is a wedge (bottom edge row 17 at col 90, row 62 at col 250) while a row of four identical cones
gives a flat bottom edge; the bank cluster is 2x the ref area. Next: a dome canopy (radius max at mid height, not the
cone's base) or KIT_scatter clumps over ellipsoid envelopes per cluster (the reference blend's own method: 53 leaves
objects + KIT_scatter), with the cluster areas pinned to ref 1175 / 303 / 65 px.

=== L02 loop q: steps mask re-prompted (SAM2) + flights cut to the measured mask | KF-01 | FAIL (steps 0.661 -> 0.780, water 0.768 -> 0.811) ===
1. Mask fix (F-SEE class): the KF-01 steps_landing mask was incomplete. Photo read of r-000 region rows 330-470 cols 150-650
   = stone steps; the old mask (area 0.1774, bbox rows 394..753 cols 0..949, score 0.861) had no pixels above row 394 there.
   Prompt added [300,400,1] [500,380,1] [250,430,1] to out/film/masks/KF-01_prompt.json steps_landing (negatives kept).
   New mask: area 0.2322, bbox rows 305..752 cols 0..868, score 0.921. All other classes unchanged (same areas/scores).
   The new mask is the target from here on. Re-measured with it, the loop-i far-flight placement (20 steps) was wrong:
   steps 0.661 -> 0.581 at once.
2. Geometry against the new mask (all in scripts/film_build_v2.py):
   - ghat_step_* and landing_terrace: the 240 m boxes ran to the bottom-right corner; ref steps end at col 868 (new mask col_max).
     Right end cut at s = 5.6 along U (ray(937,750) hit step 23 top at s 5.58), then at s = 4.5 (col 868 / 75 px per s).
   - ghat_fstep_*: 20 steps (top rows 350..392) -> 13 steps and a right cut at l = 10 -> 30 steps with the right end cut at l = 38
     along U2 (top-edge projection: N=30, l=40 -> col 575 row 335; the ref top edge is flat rows 329..333 at cols 300..540 and
     descends to row 393 at col 720 = the stepped right end of the flight).
3. Measurements in order (G1 IoU):
   start (old mask, 20-step far flight, full-length flights): sky .824 water .768 steps .661 stone .651 boat .643 foliage .437 G5 6/9
   after re-prompt, same geometry:                               steps .581 G5 6/11
   13-step far flight + s 5.6 cuts:                              water .686 steps .761 stone .651 G5 6/11
   30-step far flight, l 10 cut, terrace cut:                    water .728 steps .696 stone .677 G5 7/11
   30-step far flight, l 38 cut, s 4.5 cut:                      sky .824 water .811 steps .780 stone .696 boat .644 foliage .434 G3 .0058 G5 8/11  <- kept
   boat stack trial (boat_0/1/2 + canopies + skiffs moved onto the ref boats mask columns 767..980): boat .601 water .801 -> reverted.
4. Verdict FAIL: steps .780 and water .811 pass; sky .824 passes; stone .696, boat .644, foliage .434 below 0.75; G5 8/11.
   Failure class F-STD (geometry below the measured mask), with the F-SEE mask-error recorded here (the r-000 masks were
   under-segmented for steps; FR entry: masks are re-prompted when the photo shows a class the mask misses, and the prompt file
   is part of the evidence).
5. Next (measured): stone FP cells rows 0..112 cols 313..403 and rows 308..340 cols 448..716 (stone 5,652 FP / 2,338 FN);
   boat: ref mask is a receding stack of about 6 hulls rows 370..456 cols 767..980: near hull band rows 425..456 (210 px wide,
   31 rows tall); at WATER_Z -4 the bottom row 456 lies at 54 m, not 33 m (ray math), so the near hull distance/height must be
   fixed by a raycast on the hull top before any move; foliage 0.434 (unchanged, loop p).
Files: scripts/film_build_v2.py, out/film/masks/KF-01_prompt.json, KF-01_masks.json, KF-01_masks.png, out/film/overlays/Munshi_Ghat_*,
out/film/fits/KF-01_gates.json, out/film/hitch_film.blend.

=== L02 loop r: palace masses split to the measured skyline + superposition sheet | KF-01 | FAIL (sky 0.824 -> 0.853, stone 0.696 -> 0.721) ===
1. Ref sky bottom edge = skyline (rows per 50-col band, cols 250..1100): 2, 53, 53, 64, 64, 98, 117, 125, 193, 215, 232, 240, 263, 285, 285, 296, 305.
   Mapped through the camera to z at the palace front plane y 14: x -20 -> 21.2; -17 -> 18.2; -14 -> 18.2; -11 -> 17.5; -8 -> 17.5; -5 -> 15.5;
   -2 -> 14.3; +1 -> 13.8; +4 -> 9.7; +7 -> 8.3; +10 -> 7.3; +13 -> 6.8; +17 -> 5.4; +20 -> 4.1; +23 -> 4.1; +26 -> 3.4; +29 -> 2.8.
   Stone pixels drawn where the ref has sky were sampled and raycast (607 pts): palace_left 260, palace_right 194, facade_left 47,
   facade_right 42, tower_left 22, roof_chhatri_2 16, temple_shikhara 15, temple_amalaka 6, roof_chhatri_dome_2 4.
2. Change (scripts/film_build_v2.py): palace_left (was one 26 x 14 x 21.3 box) -> palace_left x -37.25..-17.5 top 21.2 + palace_left_r x -17.5..-11.25
   top 18.0; palace_right (was 13.2 x 12 x 18.3) -> palace_right x -12.5..-5.0 top 17.5 + palace_right_b x -5.0..0.7 top 14.8; facades split to match
   (left storeys to 18; palace_left_r to 15 -> merlons 16.9; palace_right to 15 -> 16.9; palace_right_b to 12 -> 13.9).
   G1: sky 0.824 -> 0.853 (FP 3,492, FN 1,252), stone 0.696 -> 0.721 (FP 4,502, FN 2,507), water 0.811, steps 0.780, boat 0.644, foliage 0.434, G3 0.0058, G5 8/11.
3. Mask re-prompt trial (reverted): added positive points to facade_left [300,320] [200,330], facade_right [480,310] [560,300], retaining_wall [600,335] [680,330].
   Result: facade_left area 0.102 -> 0.0855 (bbox bottom 329 -> 367), facade_right 0.0367 -> 0.0426, retaining_wall 0.0052 -> 0.0150 (cols 488..833 rows 311..447, score 0.907 -> 0.768).
   Gates: stone 0.694 (all three) and 0.675 (facade_left points only) -> worse than 0.721; masks restored to loop q (verified identical: area and bbox for every class).
4. Superposition (FR-033): scripts/film_super.py writes out/film/overlays/KF-01_super.jpg + .html (reference + render class contours;
   match map red = geometry where the mask has no class, blue = mask where geometry is absent; flat render), delivered in his Firefox.
   Read of the sheet: the class contours sit on the photo at coarse mass scale for buildings/sky/water; contour gaps: no person (ref figures mask 0.0052),
   the flight reduced to slabs, the right band rows 280..336 cols 761..1300 where the render is sky and the ref sky ends at rows 215..305 (gap, not a class;
   sky FP 3,492 concentrated there).
5. Verdict FAIL: sky .853, water .811, steps .780 pass; stone .721, boat .644, foliage .434 below 0.75; G5 8/11.
   Next: right-band gap rows 280..340 cols 761..1300 (far bank / distant riverfront: far_bank mask is a 0.0004 sliver; decide by re-prompting far_bank or building it as background);
   person stand-in for the figures mask; boat stack (ref rows 370..456 cols 767..980); foliage 0.434.
Files: scripts/film_build_v2.py, scripts/film_super.py, out/film/overlays/KF-01_super.jpg, KF-01_super.html, out/film/masks/KF-01_prompt.json (restored),
out/film/masks/KF-01_masks.json/png (restored), out/film/fits/KF-01_gates.json, out/film/hitch_film.blend, out/film/overlays/Munshi_Ghat_*.

=== L02 loop s: DIAG normal+edge+AO view in the file; floating tower crown found and fixed | KF-01 | FAIL (sky 0.851, stone 0.719) ===
1. New in the file (FR-034): scripts/film_diag.py build adds material diag_normal_edge (ShaderNodeNewGeometry + Bevel radius 0.06
   -> normal RGB (N*0.5+0.5); dot(face normal, bevel normal) -> MapRange 0.80..0.995 -> black line where the bevel normal differs;
   ShaderNodeAmbientOcclusion distance 2.5 m mapped 0.30..1.0 multiplied in; Emission) and a view layer DIAG with that material override
   in Munshi_Ghat, Millennium_Park, MASTER. Render: film_diag.py render <cam> <out.png> [spp] [WxH] (Cycles CPU, 8 threads, 960x540, 8 spp, 3.4 s, emission only).
   Rebuild order is now build -> gn -> props -> diag build. out/film/diag/Munshi_Ghat_diag.png.
2. Defect the DIAG render exposed (not visible in flat class colours): a crown of boxes and a small pyramid floating in mid-air right of
   tower_left. Cause (build code line 212): tower_left at x -1.75, chhatri_left / dome_left / tspire_left at x -2.9 = 1.15 m off the tower axis.
   Fixed: crown links moved to x -1.75. Gates after: sky 0.853 -> 0.851, stone 0.721 -> 0.719, water 0.811, steps 0.780, boat 0.644, foliage 0.434,
   G3 0.0058, G5 8/11.
3. Read of the DIAG view against the photo (KF-01): the palace is one flat slab with a regular grid of shallow rectangular recesses (the bay family)
   and no arched arcades, no cornices projecting as mass, no balconies; the temple spire is a plain cone with no tiers; the near flight is one uniform
   ribbed wedge without landings, side walls or tread joints; one tree proxy cluster and a roof patch; the boats merge into one blocky stack;
   no person; the distant bank absent; sky region shows isolated boxes. Whole-scene evaluation: the blockout has massing only, no meso-level detail (owner: "your blockout has nothing").
4. Owner ruling at the end of this loop: stop the hand-built massing loops and get placement data from models: "go use segment anything model 3D ... SAM3D ... at least ... some amount of placement data and VGGT type data to understand what is happening."
   Facts measured after the ruling: SAM 3D Objects (facebook/sam-3d-objects) is gated=manual on HF (hf download -> "Access denied. Model requires approval"),
   official setup requires a GPU with at least 32 GB VRAM (this box: RTX 3060 12 GB), checkpoints are 6 files (ss_encoder, ss_decoder, ss_generator, slat_encoder, slat_generator, slat_decoder_gs/mesh);
   VGGT-1B (facebook/VGGT-1B) is open (gated=False), model.safetensors 5.0 GB, not on disk (cache held only refs); clone + download started in ~/Documents/code/vggt-run.
5. Verdict FAIL (gates unchanged, DIAG view added). Files: scripts/film_diag.py, scripts/film_build_v2.py, scripts/film_super.py, out/film/diag/Munshi_Ghat_diag.png,
   out/film/overlays/KF-01_super.jpg/.html (panel 3 = DIAG render, delivered in Firefox), out/film/hitch_film.blend, out/film/fits/KF-01_gates.json, doc FR-034.

=== L02 loop t (owner ruling: stop hand massing, get placement data from models) | VGGT-1B run on 4 ghat frames ===
Owner: "go use segment anything model 3D ... at least ... some amount of placement data and VGGT type data to understand what is happening."
1. SAM 3D Objects: gate form submitted by owner from account riju279; HF answers "awaiting a review from the repo authors" (manual Meta approval pending).
   Checkpoint sizes when approved: ss_generator 6.7 GB, slat_generator 4.9 GB, slat_decoder_mesh 0.36, slat_decoder_gs 0.17, slat_encoder 0.17, ss_encoder 0.12, ss_decoder 0.15 (~12.6 GB);
   official setup requires >= 32 GB VRAM (this box 12 GB).
2. VGGT-1B (open, facebook/VGGT-1B, model.safetensors 5.03 GB) installed in ~/Documents/code/vggt-run (.venv: torch 2.3.1+cu121, cuda ok, RTX 3060);
   script run_vggt.py (bf16, 518-px preprocessing): frames r-000 (KF-01), r-005 (KF-03), r-013 (KF-10), r-032 (KF-29) -> out/ghat4.npz + out/ghat4_f0.ply.
   VGGT result (frame 0 = world): estimated focal -> lens: KF-01 24.9 mm (caption 24), KF-03 28.0 (caption 50), KF-10 21.2 (caption 35), KF-29 22.5 (caption 35);
   relative rotation vs frame 0: 12.3, 10.2, 4.7 deg; camera centres within 0.1 (depth median 0.36..0.59); yaw +-11 deg, pitch 2.7..4.6 deg.
   Contradiction with our camera table, where the same four cameras are 57..90 deg apart and at different points of the ghat.
3. Reading: the reference frames are AI-generated stills (nanobanana; ~/.hermes/cache/scratch/concept/concept.txt: "AI generated nano banana generated references"),
   so cross-frame 3D consistency cannot be assumed; VGGT sees the four as near-identical viewpoints of one layout. Per-shot reconstruction (each frame its own world) is the measured path;
   SAM 3D Objects per masked object is the next tool once access is approved.
Files: ~/Documents/code/vggt-run/{run_vggt.py, out/ghat4.npz, out/ghat4.json, out/ghat4_f0.ply}.
**Loop t, owner order: "then kill sam3d".** SAM 3D Objects line dropped: nothing had been downloaded (only a 12 KB refs stub in the HF cache, removed); no process to kill;
the access request stays in Meta's queue (the HF page exposes no cancel for a pending gated request from this session). VGGT-1B data (out/ghat4.npz, ghat4_f0.ply) stays as placement data.

=== L02 loop u (owner: "start the blockout then") | KF-01 | FAIL (figures class added: 0.553 -> 0.579; water 0.811 -> 0.820) ===
1. Gate correction: film_gates.GROUPS had no 'figures' class although 2.3 G1 lists it (KF-01 figures mask area 0.0052, bbox [750,523,813,649]). Added
   'figures' to GROUPS, PAL (linear 0.45,0.08,0.45), obj_group ('figure' -> figures) and the same colour in film_overlay.color_for.
2. Geometry: the figure stand-in (film_parts.figure, 1.65 m) existed since L02 but had never been placed in any scene. Placed at KF-01's measured figure:
   ray(781,649) at z -3.1665 (top of step k=4: -4+0.1667*5) -> world (5.70,-30.34), 11.1 m from the lens; 1.65 m there = 133 px; ref mask is 63 x 126 px ->
   object scale xy 1.15, z 0.95 (head row 517 -> 523, shoulder cols 750..812).
   G1 after: figures 0.553 -> 0.579 (inter 455, FP 122, FN 246 at 480 scale; ref 701 px, ren 577 px), water 0.811 -> 0.820 (the figure now covers water pixels),
   sky 0.851, steps 0.780, stone 0.719, boat 0.644, foliage 0.434, G3 0.0058, G5 8/11.
3. DIAG view (rebuilt, rendered, delivered in the superposition page, visit 3): the figure reads as a standing mannequin at the top of the flight, feet on the
   tread (no shadow in the diagnostic); remaining DIAG findings: floating roof/disc/boxes above the horizon, boat cluster hovering with no support (water plane is emission -
   no contact), tower pieces detached, roofline foliage clipping the building, grooves on the lower landing not resolving as risers.
4. Still not gate classes: lamps (prompt list; ref lamps 0.0002 bbox [738,222,758,270]) — our lamp objects are inside the stone colour.
5. Verdict FAIL: sky .851, water .820, steps .780 pass; stone .721, boat .644, foliage .434, figures .579 below 0.75; G5 8/11.
   Next: KF-01 foreground meso detail on the measured surfaces: foreground landing slabs (jointed 1.5..2.5 m), flight side walls/parapet at the right end (col 868),
   palace bays as arched openings with pilasters and projecting cornice (bays now shallow rectangular recesses), then boats on the water level that makes the mask rows fit
   (ref near-hull band rows 432..456 needs hull centre z -1.5 at ~29 m = water at z -2.4, not the -4.0 the flight is built to).
Files: scripts/film_gates.py, scripts/film_overlay.py, scripts/film_build_v2.py, out/film/overlays/KF-01_super.{jpg,html}, out/film/diag/Munshi_Ghat_diag.png,
out/film/fits/KF-01_gates.json, out/film/hitch_film.blend, out/film/overlays/Munshi_Ghat_{overlay.jpg,render.png}.

=== L02 loop v: owner correction on the place layout | KF-01 | FAIL (layout, not numbers) ===
Owner: buildings across the river, viewpoint not an intermediate stair; stairs okay, boats okay-ish, buildings placement wrong. Recorded as FR-035.
What the frame shows (r-000 read this loop): the upper flight/terrace terminates at the palace plinth on the same land (upper left); the river is only on the right;
the camera sits on the low water-side landing; the flights rise away to the upper left.
What the build has: camera terrace z 0 at (4.4,-41.3), flight down to waterline P0 (4.66,-28.11) at z -4, water plane from there to the palace blocks at y 14..28
base z 0 -> 42 m of water in front of the palace. Gates unchanged (sky .851, water .820, steps .780, stone .719, boat .644, foliage .434, figures .579, G5 8/11).
Required rework (next loops): invert the vertical order of the whole ghat block: low landing at the water for the KF-01 camera; flights ascending from it to the palace plinth at the top
of the same land; water plane only on the right of the waterline; the palace base on the ground at the head of the flight (plinth z = flight top); boats at the water right;
then re-solve KF-01. This is a layout rebuild, not a nudge: the camera is at the low landing (frame reads palace above-left at rows 0..330, steps 305..752, water right).

=== L02 loop w: FR-035 layout rebuild attempted and dropped (owner: "you leave it") | KF-01 | FAIL, reverted ===
Attempt: water datum z -4 -> 0; 24 steps rise from the waterline to a terrace head at z 4.0; whole building group rigidly rotated 152.6 deg about (-15,14) to the terrace
front at s -10, t -14 (new front centre (-10.67,-35.93)); buildings z +4.0; camera moved to a low landing (10.50,-29.90,1.20), yaw 62.6; new low_landing box.
G1 after the move: sky .410 water .439 steps .440 stone .160 boat .000 foliage .000 figures .000, G3 .1095, G5 5/11 (camera not re-solved; layout guessed).
Owner read of the result: L-shaped / V-shaped platform, a pink building on one side that comes from nowhere; "reference does not allow these things ... you leave it, you cannot do it".
Action: the working tree was reverted to loop v (46980fc): scripts/film_build_v2.py and film_cameras_v2.py restored, blend rebuilt, gates back to sky .851, water .820, steps .780, stone .719, boat .644,
foliage .434, figures .579, G3 .0058, G5 8/11. Recorded as FR-036. The line is stopped on the owner's word: no further layout rebuild without a layout derived from the measured
sources (street-view pano, map, frames) first.

M.6 30 Dec 2026 v1.5: L01 Step B targets + Step C anchors + Step D guess + Step F fit attempted;
    fit failed (cost 2298.6, max residual 58.5 px), verdict FAIL recorded, FR-020 added (place
    layout not measured from masks). Camera unchanged, Step G not run.
M.5 30 Dec 2026 v1.4: L01 steps d, e, f done via scripts/film_build_v3.py (parts from the library,
    materials, KIT kits, sun/lamps, 34 per-keyframe scenes); rebuild order extended (v3); the
    probe of the unrefitted KF-01 camera gives 12/16 raycast-class agreement with the four
    mismatches in the left column. No verdict yet.
M.4 30 Dec 2026 v1.3: first loop started (L01, KF-01): SAM2 mask table completed for 14 classes
    (facade_left re-prompted once), film_parts.py parts library (25 builders) and 11 materials
    smoke-tested, LOOP RECORDS section appended. Steps c..h of L1 not started.
M.3 30 Dec 2026 v1.2: appendix V added (owner order: record all previous
    failures, photo, SAM and text files in the prompt). Every number in V
    measured from disk; no loop run.

### N. THE TRAPS CATALOGUE (Blender / GN / bpy facts measured on this box)
N.1 Stale transforms: object.matrix_world is stale in background sessions
    until evaluated (FR-008); for cameras set co.matrix_world =
    Matrix.LocRotScale(location, rotation_euler, scale) before calling
    world_to_camera_view, and read .location/.rotation_euler after edits.
N.2 world_to_camera_view returns v.x right (0..1), v.y UP (0 at bottom), so
    the pixel row from the top is (1 - v.y) * 756 and the column is
    v.x * 1344. All our tables use rows from the top.
N.3 camera rotation: rotation_euler = (radians(90 + pitch), 0, radians(yaw));
    pitch positive looks UP; the horizon row = 0.5 - tan(pitch) * f_px/756.
N.4 place_cam() signature: (scene, name, loc, lens, horizon_row, yaw_deg,
    frame, active=False, pitch=None); pitch override in degrees, NEGATIVE
    = DOWN (same sign as pitch_deg returns for a row above centre).
N.5 FRAME map in film_overlay.py and film_skyline.py must contain the
    KF-01/03/05/25 entries (r-000/r-005/r-001/r-003) or those shots show
    the wrong reference (FR-010).
N.6 GN helper: constant operands on inputs[1] (FR-005). After every GN
    edit: instance dump and face-normal census.
N.7 EXACT boolean: cutters must not overlap or touch coplanar (FR-006).
    A cutter is a separate mesh; the wall is a joined set of cubes; the
    boolean's Mesh 2 is the realized cutters.
N.8 Set Position default no-op: use the Points node Position input (FR-007).
N.9 Rebuild order and what each script does: film_build_v2 (objects,
    cameras, placements) -> film_gn (GN groups + swap) -> film_props (prop
    boxes). film_gn deletes pavilion_* objects and re-creates pavilion.
N.10 Flat-colour render for gate class masks: film_overlay.py builds
    emission materials from object names (class colours) + a light-blue
    world; the class mask of the render is by colour threshold. NOTE:
    these materials exist only in that process; the shipped file needs
    its OWN real materials (L10, FR-015).
N.11 Cycles CPU render 480x270 16 spp of the whole ghat takes about 30 s;
    with OVERLAY_SPP env you can raise samples. Render with
    sc.cycles.device='CPU', threads fixed at 8 (COMPUTE LAW: CPU jobs max
    8 of 16 threads).
N.12 SAM2: CPU 7 s per frame at 1344x756; use point prompts with at least one
    interior point per part and negative points on neighbours; multimask
    False; score is recorded.
N.13 The GPU: keep at least one GPU user rule (L13); check nvidia-smi before
    any GPU job; Magnitude serve must be stopped by visual_gate first.
N.14 Deleting and recreating an object in a GN group swap: old group links
    refer to the old tree; after film_gn the modifiers point to the new
    groups (groups list printed at the end of the run).
N.15 Material colours are linear in the shader: emission (0.72,0.78,0.86)
    renders as a very light blue; for class masks use distinctive hues.
N.16 The reference .blend's scenes are named KF01..KF33 (no dash); its
    cameras are KF01..KF33. Our scenes use the same name style at the
    port (7.5.3).

### O. SAM2 PROMPT BOOK (first-pass prompt plans per place; adjust after
each mask overlay read; every point is a pixel in the 1344x756 frame)
O.1 GHAT general frame (KF-01, 03, 10, 29, 31 and the wide part of others):
    sky: one point in the top-centre bright area, negative on the tallest
      dark mass; far_bank: one point on the pale horizontal band above
      the water, negative on the water; water: one point in the lower
      right open area (the river), negative on the boats and the bank;
      steps_landing: two points on the broad stone foreground, negative
      on the water; facade_left / facade_right: points on the two big
      buildings; pavilion: a point inside the chhatri body; boats: one
      prompt set per hull (a point on the hull silhouette); foliage: a
      point on the trees above the walls; lamps: a point on each bright
      lamp head; figures: a point on each standing person.
O.2 Archway frames (KF-07, 27): near_occluder: points on the stone frame
      (left pier, right jamb, top spandrel) with negatives in the opening;
      sky: one point inside the opening on the bright upper part; water:
      a point inside the opening on the low left; steps: a point in the
      opening lower right; boats: points on each hull in the opening.
O.3 Night frames (KF-26, 28, 33, 20, 23): sky = dark navy area above the
      buildings (point high, prove against the building mass); lamps =
      bright warm blobs (positive on the blob, negatives on the glow halo
      ring if the halo is class-less); steps = wet steps under the lamps
      (a point on a lit tread, negative on the dark water).
O.4 Macros (KF-02 flower/puddle, KF-06 puddle, KF-14 hand/rail, KF-17 oar,
      KF-19 bowl, KF-20 diya, KF-32 water reflection): class list is small
      and specific; the point must be on the object itself (flower centre,
      oar blade, bowl interior, flame) with negatives on the wet stone.
O.5 PARK general frame (KF-05, 11, 25, 28, 30, 33): sky, water (river
      side), promenade_paving (a point on the near path), balustrade (a
      point on the railing line), lamps (each bright globe), bench (seat
      slats), trees (canopy), palms (crown), colonnade_columns,
      bridge_deck, pylons, far_bank, launches (hulls at the jetty).
O.6 Hand checking of a mask: open out/film/masks/<KF>_masks.png; a mask
      that bleeds across a class boundary is re-prompted with a negative
      point at the bleed; a mask that is empty is re-prompted with a point
      moved inside the object; record the number of attempts.

### P. APPLYING A FIT RESULT (editing the camera table safely)
P.1 Each camera is one tuple in the SHOTS list of scripts/film_cameras_v2.py:
    (scene, 'KF-xx_cam', (x, y, z), lens, horizon_row, yaw_deg, 'r-nnn.png').
    The horizon_row for a fitted pitch p is 0.5 - tan(radians(p)) * f_px /
    756 with f_px = lens * 37.3333 (write 3 decimals). For |pitch| > about
    12 deg at 50 mm (or if the horizon row would fall outside 0..1) call
    place_cam directly after the loop with the pitch override.
P.2 Special cameras are placed after the SHOTS loop by explicit place_cam
    calls (KF-02 pitch override, KF-13, KF-32 etc.); those override the
    tuple, so an edit to the tuple of such a camera has no effect until the
    explicit line is edited too. Check for an explicit line before
    assuming an edit took (this cost a loop on KF-02).
P.3 After editing: run film_build_v2 -> film_gn (-> film_props if props
    were lost) -> then the probe, then the gates.
P.4 Commit the camera edit together with the loop record; message body
    carries the gate numbers.

### Q. DEFINITION OF DONE FOR THE BLOCKOUT (the owner's bar, restated)
Q.1 A file with: one scene per KF (camera named KFnn, caption lens), a sun
    and the lamps of the shot, the place built from part families through
    kits, procedural materials in the file, the place assemblies in the
    MASTER scene; face count under the agreed ceiling.
Q.2 A LOOP LOG row for every KF with a verdict and gate numbers; the
    missing ones recorded as not started.
Q.3 The four review sheets regenerated from the new file and read; the
    owner shown the file in his Blender on request.
Q.4 The failure record (section 1) complete: every failed loop has an FR
    entry or references one; repeated failures are named as repeats.
Q.5 Nothing in the deliverable is a claim without a number.

### R. QUICK COMMAND CARD (paths, in order of use)
R.1 Masks:      ~/Documents/code/sketch-assets/.venv/bin/python
                scripts/film_sam2.py KF-07            (prompt json first)
R.2 Fit:        .venv/bin/python scripts/film_fit_cam.py out/film/targets/KF-07_fit.json
R.3 Rebuild:    .venv/bin/python scripts/film_build_v2.py
                .venv/bin/python scripts/film_gn.py
                .venv/bin/python scripts/film_props.py
R.4 Probe:      .venv/bin/python scripts/film_seen.py KF-07
                (raycast tables are printed by the probe snippets in the
                 loop record template; film_check.py holds the classic ones)
R.5 Overlay:    .venv/bin/python scripts/film_overlay.py KF-07_cam
R.6 Skyline:    .venv/bin/python scripts/film_skyline.py KF-26_cam
R.7 Tables:     .venv/bin/python scripts/film_prompt_tables.py
                .venv/bin/python scripts/film_prompt_factsheets.py
R.8 Part smoke: .venv/bin/python scripts/film_parts.py
R.9 Doc size:   wc -c docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md

### S. STATE OF THE 34 SHOTS AT THE WRITING OF THIS PROMPT (30 Dec, from
the triage sheets; NONE of these states is a gate - gate numbers do not
exist yet; this table is the starting line of the loops)
KF-01 wide (Munshi_Ghat_cam, solved earlier by numbers) - foundation shot.
KF-02 moved to (0,1.6,-0.55) 85 mm yaw 180 pitch -35; reads water not the
  tread; marigold prop at (0,-1.04,-2.33); FAIL.
KF-03 (50) reads ok in triage; anchors not yet measured.
KF-04 boat prow moved to (-1,-14,0) 35 yaw 0 (behind boat_0 canopy); ok.
KF-05 park (Millennium_Park_cam, solved) ok.
KF-06 moved (0,-1.5,0.25) 50 yaw 180; reads grey planes; needs material.
KF-07 fitted to the numbers: (-1.17,3.3,2.0) 50 yaw 180 hrow 0.50; lip
  0.06..0.87 x 0.35..0.96; arch stretch 1.65 gave 2.0 m clear height.
KF-08 moved (6,-1.5,1.2) 24 yaw 180 hrow 0.15; ok in triage.
KF-09 moved (-8,-9,0.2) 85 yaw -57; no figure (prop missing).
KF-10 moved (-12,-6,6.0) 35 yaw -57 hrow 0.65; ok in triage.
KF-11 park ok in triage.
KF-12 (6,1.2,3.6) 135 yaw 117; lantern_2 at 3 m; ok in triage.
KF-13 moved twice; final (8,1.2,-0.3) 50 yaw 135 hrow 0.62; ok in triage.
KF-14 park; hand prop missing.
KF-15 moved (-0.4,16.2,6.2) 35 yaw 180 behind a window wall at y 12.6 with
  a 3 x 3.5 m opening (prop boxes); VLM read said frame not reading.
KF-16 moved (-2,-2,1.5) 135 yaw 67 hrow 0.42; pylon_60 at 158 m; ok.
KF-17 moved to (14,-13.5,-1.4) 50 yaw 90 (hull right by raycast); ok.
KF-18 moved (2,1.6,1.5) 28 yaw 90 hrow 0.52; VLM said mirrored.
KF-19 moved (8,3.2,-0.7) 50 yaw 180 hrow 0.85 with bow prop at (8,1.0,-0.95).
KF-20 moved (6,1.6,-0.85) 85 yaw 90; diya box at (3.5,1.6,-0.97..-0.80).
KF-21 moved (-12,2.0,0.2) 35 yaw -57 hrow 0.53.
KF-22 park (0.5,0.3) ok in triage.
KF-23 moved (-3,-7.5,-1.6) 50 yaw 180 hrow 0.55 (boat_0 3 m).
KF-24 park arch shot: no arch asset in the park (missing).
KF-26 fitted by sky-band sweep to (-9,-7,-0.5) 24 yaw 4 hrow 0.10, sky IoU
  0.25 (from 0.00); still wrong per VLM read.
KF-27 (-2.0,4.9,2.82) 135 yaw 180; lip 0.34..0.36 vs ref 0.32..0.38.
KF-28 park (6,0,1.6) 28 yaw 80.
KF-29 moved (-14,1.5,0.3) 35 yaw -90 hrow 0.52; ok in triage.
KF-30 park (-4,-5.2,1.5) 28 yaw 90.
KF-31 moved (-16,6,2.5) 35 yaw -57 hrow 0.68.
KF-32 moved (-3,-9,0.6) 85 yaw 190 pitch -20; sees boat canopy.
KF-33 park (8,-2.5,1.6) 24 yaw 90.
KF-34 fade to black: no framing target.

### T. WHY THE REFERENCE BLEND IS STILL NOT THE CEILING
T.1 Its own execution was called poor by the owner ("even that is low
    quality"). Its structure is the lesson (parts, kits, materials,
    lights, one scene per keyframe); its correctness is not: 0 UVs, most
    polys flat shaded, only 2 images, 3,918 kit carriers for 23k objects
    suggests heavy per-shot duplication, and its camera lenses differ from
    the captions (KF01 28 vs caption 24; KF02 70 vs 85; KF09 65 vs 85).
T.2 Lenses: the caption lens is the director's number and is used here.
    Where the reference blend disagrees with a caption, the caption wins
    and the disagreement is recorded, not copied.
T.3 Our rebuild takes the structure (7.x) and the gates (2.3), not the
    reference's camera numbers.

### U. DECISIONS TAKEN BY THIS PROMPT THAT THE OWNER MAY OVERRIDE
U.1 Lens is never fitted (caption fixed). Override if the owner says a
    caption lens is wrong for its frame.
U.2 G1 threshold 0.75 IoU; G2 2.5 deg; G4 10 percent; G5 9 of 12. All
    adjustable by the owner in one line; the numbers in force are these.
U.3 One scene per KF named KFnn (reference naming) replaces our KF-xx_cam
    naming at the port.
U.4 SAM2 small (hiera_s) on CPU; larger SAM2 checkpoints are not
    downloaded yet; ask before downloading a multi-GB model.
U.5 VGGT-1B camera prior is optional for the first pass; the one-frame
    pinhole fit is the primary method.
U.6 The 1 M face ceiling for the ghat scene stands (owner rule of 29 Dec)
    unless the owner raises it for the film blockout.

### V. RECORD OF PREVIOUS FAILURES AND ALL ARTIFACT FILES (photo, SAM, text)
(measured from disk 30 Dec 2026 after v1.1; every number here is a file
measurement, re-run the commands of V.6 to refresh)

V.1 FAILURE EVIDENCE INDEX (FR-001..FR-019 -> the files/commits that hold
the evidence; commit ids are in the blagent repo, branch materials-lab)
FR-001 F-STD rejected blockout: out/film/hitch_film.blend (171,801 bytes,
  30 Dec 17:36 rebuild) and out/film/hitch_film.blend1 (172,535 bytes,
  Blender backup of the previous save). Measured gap commit fdb991b.
  State numbers kept in section 1 and appendix D.
FR-002 F-SEE VLM verdicts on flat-colour side-by-sides: out/film/overlays/
  sheet_0.jpg .. sheet_3.jpg (4 review sheets, all 34 multi-angle shots +
  2 place cams), sheet_fix1.jpg, sheet_fix2.jpg (the pre/post-fix triage
  sheets), 32 per-KF overlay pairs KF-02..KF-34. Commit 70ead27 (triage
  recorded). A VLM read of these is triage only, never a gate.
FR-003 F-MATH yaw convention: commit c19fa62 (convention documented);
  KF-26 wrong-facing evidence: overlays/sweep_0.png .. sweep_5.png and
  schedule KF-26_render.png (the pavilion wall 0.5 m from the lens).
FR-004 F-MATH horizon row sign/range: scripts/film_cameras_v2.py (place_cam
  pitch override), scripts/film_fit_cam.py (horizon_row()).
FR-005 F-GEO math_node dropped constant: commit 140e03d.
FR-006 F-GEO side arch cutters overlapped (EXACT boolean dropped them):
  commits 54da10b (pitch 2.2 -> 2.9) and a92b8ea (diagnosis note).
FR-007 F-GEO single_at Set Position no-op: commit 04cae65.
FR-008 F-TOOL stale matrix_world: no file; the rule is L5 / N.1, code in
  scripts/film_check.py and film_fit_cam.py.
FR-009 F-GEO five cameras inside the pavilion footprint: commit b91efd0
  (KF-04/13/17/19/29 re-placed by raycast).
FR-010 F-PROC FRAME map missing KF-01/03/05/25: commit b4f946d; the fixed
  map is in scripts/film_overlay.py and film_skyline.py.
FR-011 F-PROC props by arithmetic not raycast: commit dad88e2
  (film_props.py diya, bowl, marigold, oar, window wall; KF-20 z fixed).
FR-012 F-STD letterbox arch cutter: commit b02b3ef (Arch Stretch 1.65 ->
  about 2.0 m clear at 2.42 m wide).
FR-013 F-SEE skyline metric only: commits 9a5d35e (film_skyline.py),
  17ea14c (night branch, 8-band profile), a0d36b7 (KF-26 IoU 0.00->0.25).
  Evidence: overlays/KF-07_masks.jpg, KF-15_masks.jpg, KF-20_masks.jpg,
  KF-26_masks.jpg and KF-07/15/20/26_skyrender.png, sweep_0..5.png.
FR-014 F-MATH bbox read as surface height: no file; rule L8.
FR-015 F-STD materials only in the overlay script: the flat-colour
  renders are the proof (34 overlays + 2 place cams in out/film/overlays/);
  the shipped file at that moment held 0 materials.
FR-016 F-PROC rebuild order: the three scripts scripts/film_build_v2.py ->
  scripts/film_gn.py -> scripts/film_props.py (order is the fix).
FR-017 F-SEE VLM whole-sheet read (7 ok / 24 wrong then 11 of 17 ok):
  commit 70ead27, overlays/sheet_0..3.jpg, sheet_fix1/2.jpg.
FR-018 F-STD parts written late: scripts/film_parts.py (smoke test:
  baluster 168 verts, rail 36, slab 24, leaf clump 24).
FR-019 F-PROC table generator rewrote the doc: commits 8fc3313 (lost
  appendices restored) and 5bce154 (v1.1 marker-block fix);
  scripts/film_prompt_tables.py.

V.2 PHOTO FILES (the reference photographs and their crops)
- ~/.hermes/cache/scratch/concept/img/r-000.png .. r-045.png: 46 frames,
  1344x756 each, 58 MB directory. r-038..r-045 character close-ups
  (no caption). Frame->KF map in section 3.2.
- ~/.hermes/cache/scratch/concept/p-01.png .. p-39.png: 39 concept pages;
  sheet_a.png, sheet_b.png (contact sheets of the concept pages);
  concept.txt (138,410 bytes, the text layer of the concept pdf).
- out/film/refcrop/ (9 files): captions_0.jpg (frames r-000..r-022),
  captions_1.jpg (r-023..r-045); r-000_grid.jpg, r-001_grid.jpg,
  r-003_grid.jpg (10 percent pixel grid overlays used to choose prompt
  points); r-000_mid.png, r-003_bridge_zoom.jpg (detail crops);
  refs_ghat2.jpg, refs_park2.jpg (reference contact sheets).
- out/film/streetview/ (91 files): kol/ 67 files (Street View panoramas
  and direction sheets for the ghat: kp1_h000/h090/h180/h270 at tilts
  060/090/112, mpA..mpD directions, ps1_* and sv_* compass shots,
  kp1_sheet.jpg, panorama sheets); top level 23 files: pan_h000.jpg,
  ps1_drag00..05.jpg, ps1_h260.jpg, ps1_h320.jpg, ps1_turn00..07.jpg,
  sv_035_ne.png, sv_090_e.jpg, sv_189_s.jpg, sv_199_ssw.jpg,
  sv_226_sw.jpg, sv_261_sw.jpg, sv_270_w.jpg.

V.3 SAM FILES (the 2D segmentation outputs; section 6)
- out/film/masks/KF-01_prompt.json (80 bytes: {"classes": {"sky":
  [[672,60,1],[900,40,1],[400,50,1],[672,400,0]]}}).
- out/film/masks/KF-01_masks.json (11,952 bytes: descriptor table, sky
  area 0.2218 of frame, bbox [270,0,1343,320], centroid (955.0,134.0),
  row_top 0, col_min 270, col_max 1343, score 0.990).
- out/film/masks/KF-01_masks.png (1,532,103 bytes: overlay png).
- Older colour-heuristic sky masks (NOT SAM2; kept as history):
  out/film/overlays/KF-07_masks.jpg, KF-15_masks.jpg, KF-20_masks.jpg,
  KF-26_masks.jpg; KF-07/15/20/26_skyrender.png.
- Tool: scripts/film_sam2.py; venv and checkpoint in section 3.5.
- 33 shots (all except KF-01 sky) have NO SAM mask yet: that is the
  starting state of the loops (appendix C).

V.4 TEXT FILES
- This prompt: docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md (v1.2
  with this appendix; the size is printed by V.6 command 1).
- docs/design/FILM_PLACES_PLAN_2026-12-31.md (54,679 bytes).
- docs/design/FILM_ASSETS_MUNSHI_GHAT.md (10,335 bytes), FILM_ASSETS_
  KOLKATA.md (5,975 bytes).
- Scripts (16): film_build.py, film_build_v2.py, film_cameras.py,
  film_cameras_v2.py, film_check.py, film_cost.py, film_fit_cam.py,
  film_gn.py, film_overlay.py, film_parts.py, film_prompt_factsheets.py,
  film_prompt_tables.py, film_props.py, film_sam2.py, film_seen.py,
  film_skyline.py (all under scripts/).
- Commits: the failure evidence is also in the git history of branch
  materials-lab; git log --oneline -- out/film scripts/film* docs/design
  lists every loop attempt (30 Dec entries above).

V.5 RENDER FILES (blockout renders and overlays; the evidence of every
failed or working camera state)
- out/film/overlays/: 90 files, 8,247,582 bytes: 34 KF_<name>_overlay.jpg
  + 34 KF_<name>_render.png (32 KF cameras + Munshi_Ghat_cam +
  Millennium_Park_cam); sheet_0.jpg..sheet_3.jpg (4 review sheets);
  sheet_fix1.jpg, sheet_fix2.jpg; sweep_0.png..sweep_5.png; 4 masks.jpg
  and 3 skyrender.png (see V.3).
- out/film/hitch_film.blend (171,801 bytes), hitch_film.blend1 (172,535
  bytes).

V.6 HOW TO REFRESH THIS RECORD (measured commands; run from the repo)
1) doc size: wc -c docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md
2) photo counts: ls ~/.hermes/cache/scratch/concept/img/r-*.png | wc -l
   ls ~/.hermes/cache/scratch/concept/p-*.png | wc -l
   find out/film/streetview -type f | wc -l; ls out/film/refcrop | wc -l
3) SAM files: ls -la out/film/masks
4) renders: ls out/film/overlays | wc -l; du -sb out/film/overlays
5) blend: stat -c "%s %n" out/film/hitch_film.blend*
6) failure commits: git log --oneline --since=2026-12-29 -- out/film

====================================================================
LOOP RECORDS (section 9.3 template; newest at the bottom)
====================================================================

LOOP L01 | KF-01 | 30 Dec 2026 | verdict: IN PROGRESS (not yet a PASS/FAIL; loop continues)
Frame: r-000 | lens (caption): 24 mm | scene: Munshi_Ghat (camera Munshi_Ghat_cam)
PRE-FLIGHT (8.0): P1 branch materials-lab, working tree busy (this loop's files);
  P2 no Blender bridge port listening (ss empty) - GUI launch deferred to the showing step;
  P3 bpy 5.3.1 ok in blagent/.venv, torch+sam2 ok in sketch-assets/.venv;
  P4 rebuild run: film_build_v2 -> film_gn -> film_props all exit 0; ghat objects 98, park 69,
     GN groups ['GN_Facade','GN_Flight','GN_Pavilion','GN_Run'], props added (prop_diya_foot..);
  P5 GPU 766 MiB used, 35 percent util (other user) -> SAM2 run on CPU per L13;
  P6 masks dir had KF-01 sky only.
STEP A (SAM2, CPU, 7 s per run, 2 runs): out/film/masks/KF-01_prompt.json now 14 classes, points
  chosen from the 10 percent grid image out/film/refcrop/r-000_grid.jpg (vision read) and a
  crop read of the left block. KF-01_masks.json written. Mask table (area %, bbox px, frac, score):
  sky            22.11%  [272,0,1343,320]    x 0.20..1.00 y 0.00..0.42  score 0.992
  water          23.20%  [412,340,1343,753]  x 0.31..1.00 y 0.45..1.00  score 0.985
  steps_landing  17.74%  [0,394,949,753]     x 0.00..0.71 y 0.52..1.00  score 0.861
  facade_left    10.20%  [..]                score 0.814  (first prompt returned 8 px, score 0.31:
     rejected per 6.3, re-prompted with 3 interior points (50,225),(158,235),(310,240) and
     negatives on foliage/sky/steps -> accepted)
  facade_right    3.67%  [400,60,612,311]    x 0.30..0.46 y 0.08..0.41  score 0.859
  foliage         1.15%  [80,0,861,307]      x 0.06..0.64 y 0.00..0.41  score 0.888
  boats           0.78%  [767,370,980,456]   x 0.57..0.73 y 0.49..0.60  score 0.774
  towers          0.73%  [540,66,616,305]    x 0.40..0.46 y 0.09..0.40  score 0.809
  temple_spire    0.58%  [662,172,743,325]   x 0.49..0.55 y 0.23..0.43  score 0.860
  retaining_wall  0.52%  [681,376,763,447]   x 0.51..0.57 y 0.50..0.59  score 0.907
  figures         0.52%  [750,523,813,649]   x 0.56..0.60 y 0.69..0.86  score 0.938
  pavilion        0.09%  [542,65,579,125]    x 0.40..0.43 y 0.09..0.17  score 0.764
  lamps           0.02%  [738,222,758,270]   x 0.55..0.56 y 0.29..0.36  score 0.855
  far_bank        0.04%  [1063,316,1085,338] x 0.79..0.81 y 0.42..0.45  score 0.678  WEAK: 399 px,
     the far bank is a faint mist band in this frame; box prompt or declared out of scope for L1
     to be decided at Step B with the size number.
  Classes absent in this frame: near_occluder (open wide view, no arch/window frame).
STEP B..H: not started yet.
STEP a (parts, L.0a): scripts/film_parts.py rewritten with 25 builders; smoke test output:
  25 families, 2855 verts, 2531 faces. Per part (verts/faces): baluster 176/162, pillar 220/202,
  capital 96/82, lamp_post 126/114, lamp_head 144/130, lamp_globe 70/58, pot 112/98, bowl 126/110,
  diya 162/146, finial 161/161, dome 240/218, spire_ring 80/62, spire 180/162, rail 30/22,
  oar 24/18, wire 30/26, step 24/26, landing 24/26, wall 24/26, cusped arch cutter 86/45,
  leaves clump 40/10, hull boat 91/74, hull skiff 77/62, figure 287/293, palm fronds 225/198.
STEP b (materials, L.0b): 11 node materials created: stone_wet, stone_dry, step_top, plaster_pale,
  wood, metal_dark, brass, leaf, cloth, brick, lamp_glow (noise colour, bump, wet roughness).
STEP c (kits, L.0c): scripts/film_kits.py builds KIT_array, KIT_scatter, KIT_merge; smoke test in a
  clean scene: KIT_array 12 instances for Count 12 along A->B (12 of 12), KIT_scatter 48 instances
  for density 3.0 on a 4x4 m plane (16 m2 x 3 = 48 of 48), KIT_merge group built.
STEPS d,e,f (scenes, ghat master from parts, sun/lamps): scripts/film_build_v3.py written and run
  on the v2 blend (exit 0). It replaces 24 asset meshes with part-library parts (A_pavilion_pillar ->
  lathe pillar, A_pavilion_spire/finial/drum, A_tower_dome, A_tower_spire, A_temple_shikhara,
  A_temple_amalaka, A_finial, A_boat_hull -> hull loft 7.0x1.8x0.95, A_skiff_hull -> hull 4.5x1.3x0.6,
  A_lamp_post/head/globe, A_lantern_post, A_bowl_prop, A_tree_canopy -> ellipsoid, A_palm_crown ->
  palm fronds, A_column -> fluted-profile lathe, A_rail_unit -> tube rail, A_balcony_bar -> tube,
  steps A_step_flight_unit (10 m wide slab) and A_step_rise_unit (20 m wide slab), landing slab
  60x14x2.4, pavilion plinth/roof slabs), assigns 12 materials to 218 objects (stone_wet, stone_dry,
  step_top, plaster_pale, wood, metal_dark, brass, leaf, cloth, brick, lamp_glow, water), builds 3
  KIT_scatter foliage carriers (density 2.5) on the park tree canopies, 1 KIT_array of 64 balusters
  along the park fence (pitch 0.30 m), adds 4 point lamps at the park lantern points, sun energy
  1.6 (ghat) and 2.0 (park) with world colours, and makes 34 per-keyframe scenes KF01..KF34 each
  with camera named KFnn (caption lens, copy of the place camera) linked to the shared collection
  (Ghat_shared / Park_shared). Rebuild order is now build_v2 -> gn -> props -> build_v3 (L9 extended).
  Measured after v3 (census from evaluated depsgraph): ghat 88 meshes, 1854 verts, 1130 faces,
  285 instances (>= 200 required by L.1); park 59 meshes, 1170 verts, 817 faces, 645 instances;
  37 scenes; 12 materials in file (>= 8 required).
STEP h (partial): probe of the current KF-01 camera, no fit yet. Camera Munshi_Ghat_cam at
  (-34.0, -18.0, 4.0) rot (87.1, 0, -64.0) = pitch -2.9 deg, yaw 296 deg, lens 24 (this is the old
  pre-loop "solved" wide camera; it was NOT refitted against the new SAM2 masks). 4x4 raycast table
  (temp_override scene depsgraph, section 8.5 E1):
  px(168,126) MISS sky   | mask bboxes there: facade_left,foliage       -> MISMATCH
  px(504,126) MISS sky   | sky,facade_right,foliage                    -> hit class in set
  px(840,126) MISS sky   | sky,foliage                                 -> ok
  px(1176,126) MISS sky  | sky                                         -> ok
  px(168,294) MISS sky   | facade_left,foliage                        -> MISMATCH
  px(504,294) facade_right 56.50 m | sky,facade_right,foliage         -> ok
  px(840,294) MISS sky   | sky,foliage                                 -> ok
  px(1176,294) MISS sky  | sky                                         -> ok
  px(168,462) water 51.10 m | steps_landing                           -> MISMATCH
  px(504,462) landing 36.85 m | water,steps_landing                   -> ok
  px(840,462) water 45.35 m | water,steps_landing                     -> ok
  px(1176,462) water 51.10 m | water                                  -> ok
  px(168,630) water 22.81 m | steps_landing                           -> MISMATCH
  px(504,630) water 20.38 m | water,steps_landing                     -> ok
  px(840,630) water 20.38 m | water,steps_landing                     -> ok
  px(1176,630) water 22.81 m | water                                  -> ok
  Agreement 12/16 (0.75); all four mismatches are the left column: the current camera does not frame
  the left palace mass / left steps_landing at all (rays go to sky or water there). G5 is NOT passed
  (needs 9/12 on the 4x3 rule with expected-first-hit names): the camera must go through Step F
  (fit on anchors) before the gate can be judged.
STEP B (targets): out/film/targets/KF-01.json + KF-01_fit.json written. Horizon row_px 340 (water
  mask row_top; far_bank top 316 is the weak 399 px mask, not used). Anchor targets taken from the
  KF-01 mask bboxes: pavilion top (560.5,65); temple_spire top (702.5,172); facade_left right edge
  (419,165); facade_left centre (181,182); facade_right centre (500,191); towers top (578,66);
  boats centre (883,426); steps_landing front (475,753). Sigmas 8 to 15 px, horizon 3 px.
STEP C (anchors, world, read from the v3 blend bboxes): pavilion_finial_top (-2.0,1.0,11.0);
  temple_spire_top (95,-19.4,10.2); palace_left (-13,14,8) and (-26,14,8); palace_right (16,16,7);
  tower_left_top (-14.5,15.5,20.0); boat_0 centre (-2,-10.5,-1.95); landing front edge (0,1,0).
  8 anchors, 5 classes, depths 7 m to 200 m.
STEP D (guess by construction): pitch +2.43 deg from horizon row 340 at 24 mm; camera on the river
  side looking +Y (yaw 0, screen right +X so palace_left is left and temple/right palace are right):
  C = (30, -110, 8).
STEP F (fit): scripts/film_fit_cam.py out/film/targets/KF-01_fit.json from the guess -> cost 2298.6,
  C=(-78.37,-3.95,-7.83) yaw -90.88 pitch 1.65, singular values [7.1, 5.3, 2.4, 0.8, 0.4],
  max residual 58.5 px (not converged to the 0.5 px criterion). A coarse grid over camera
  position on the river side (r 30..300 m, azimuth -50..50 deg, z 2..32 m, 11*21*8 = 1848 starts)
  picked cost 7206 at C=(-107,-85,2) yaw -50; local refine from there fell into the same
  minimum (cost 2298.6). Per-anchor residuals at that minimum (px): pavilion (+40,+119),
  temple (+35,+139), palace_left right edge (-6,+22), palace_left centre (+171,-48),
  palace_right (-31,+72), tower_left (-190,-50), boat_0 (-148,-91), landing front (+127,-439),
  horizon +12. Cost 2298.6 on 17 residuals = rms about 11.6 sigma.
VERDICT L01: FAIL (Step F did not converge; no camera was changed in the blend; Step G not run).
  Failure class: F-MATH + F-GEO. The mask-bbox targets and the blockout world geometry disagree:
  the residual pattern (tower_left -190 px, landing -439 px, pavilion +119 px in row) is a geometry
  contradiction, not noise: the place layout the v2 build placed from earlier guesses does not
  reproduce the class positions the SAM2 masks measure. Root cause: the reference's building layout
  (tower and pavilion relative x positions, landing depth, palace extents) was never measured from
  the masks with the pinhole model; the fit cannot recover a camera that makes contradictory 3D
  points land on their measured 2D places. Recorded as FR-020.
Next action: measure the place layout from the masks before re-running the fit: use the mask
  column edges (sky/facade/water boundaries at known rows) and the horizon-based ground depth to
  fix landmark x positions relative to the pavilion; then redo Step C anchors (at least 6 that
  agree within 2.5 deg at one camera) and rerun Step F. The fit attempt stays recorded here.
What changed (files): scripts/film_parts.py, out/film/masks/KF-01_prompt.json, KF-01_masks.json,
  KF-01_masks.png, docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md.
Failure class if FAIL/BLOCKED: none yet; FR-020 will be added if the weak far_bank or the tiny
  pavilion (0.09%) blocks Step B.
Next action: L.0c kits KIT_array + KIT_scatter + merge; then L.0d per-KF scenes; then L.0e ghat
  master built from the parts (replace box assets), sun and lamps, anchors, targets, fit, gates.
