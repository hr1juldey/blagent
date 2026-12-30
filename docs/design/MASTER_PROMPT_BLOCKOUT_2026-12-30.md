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
SECTION 2. THE STANDARD (measured, not impressionistic)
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
KF05 | KF-05_cam | Millennium_Park | 28 | 28 | (-9.50, -1.68, 1.60) | 291.0 | -1.7 | 0.540 | r-001
KF06 | KF-06_cam | Millennium_Park | 50 | 50 | (0.00, -1.50, 0.25) | 180.0 | 0.0 | 0.500 | r-007
KF08 | KF-08_cam | Millennium_Park | 24 | 24 | (6.00, -1.50, 1.20) | 180.0 | 16.5 | 0.150 | r-011
KF11 | KF-11_cam | Millennium_Park | 24 | 24 | (3.00, -2.00, 5.00) | 270.0 | 0.0 | 0.500 | r-014
KF12 | KF-12_cam | Millennium_Park | 135 | 135 | (6.00, 1.20, 3.60) | 117.0 | 0.1 | 0.490 | r-015
KF14 | KF-14_cam | Millennium_Park | 85 | 85 | (0.40, 2.20, 1.25) | 180.0 | 0.0 | 0.500 | r-017
KF16 | KF-16_cam | Millennium_Park | 135 | 135 | (-2.00, -2.00, 1.50) | 67.0 | 0.7 | 0.420 | r-019
KF18 | KF-18_cam | Millennium_Park | 28 | 28 | (2.00, 1.60, 1.50) | 90.0 | -0.8 | 0.520 | r-021
KF22 | KF-22_cam | Millennium_Park | 35 | 35 | (2.00, 1.00, 0.30) | 270.0 | 0.0 | 0.500 | r-025
KF24 | KF-24_cam | Millennium_Park | 85 | 85 | (6.50, 2.50, 1.80) | 180.0 | 0.0 | 0.500 | r-027
KF28 | KF-28_cam | Millennium_Park | 28 | 28 | (6.00, 0.00, 1.60) | 80.0 | 0.0 | 0.500 | r-031
KF30 | KF-30_cam | Millennium_Park | 28 | 28 | (-4.00, -5.20, 1.50) | 90.0 | 0.0 | 0.500 | r-033
KF33 | KF-33_cam | Millennium_Park | 24 | 24 | (8.00, -2.50, 1.60) | 90.0 | 0.0 | 0.500 | r-036
KF34 | KF-34_cam | Millennium_Park | 24 | 24 | (0.00, 1.00, 1.50) | 90.0 | 0.0 | 0.500 | r-037
KF03 | KF-03_cam | Munshi_Ghat | 50 | 50 | (-40.00, 0.00, 1.60) | 270.0 | -1.6 | 0.570 | r-005
KF02 | KF-02_cam | Munshi_Ghat | 85 | 85 | (0.00, 1.60, -0.55) | 180.0 | -35.0 | 3.439 | r-004
KF04 | KF-04_cam | Munshi_Ghat | 35 | 35 | (-1.00, -14.00, 0.00) | 0.0 | 0.0 | 0.500 | r-006
KF07 | KF-07_cam | Munshi_Ghat | 50 | 50 | (-1.17, 3.30, 2.00) | 180.0 | 0.0 | 0.500 | r-008
KF09 | KF-09_cam | Munshi_Ghat | 85 | 85 | (-8.00, -9.00, 0.20) | 303.0 | 0.0 | 0.500 | r-012
KF10 | KF-10_cam | Munshi_Ghat | 35 | 35 | (-12.00, -6.00, 6.00) | 303.0 | -5.0 | 0.650 | r-013
KF15 | KF-15_cam | Munshi_Ghat | 35 | 35 | (-0.40, 16.20, 6.20) | 180.0 | 0.0 | 0.500 | r-018
KF17 | KF-17_cam | Munshi_Ghat | 50 | 50 | (14.00, -13.50, -1.40) | 90.0 | 0.0 | 0.500 | r-020
KF19 | KF-19_cam | Munshi_Ghat | 50 | 50 | (8.00, 3.20, -0.70) | 180.0 | -8.1 | 0.850 | r-022
KF20 | KF-20_cam | Munshi_Ghat | 85 | 85 | (6.00, 1.60, -0.85) | 90.0 | 0.0 | 0.500 | r-002
KF21 | KF-21_cam | Munshi_Ghat | 35 | 35 | (-12.00, 2.00, 0.20) | 303.0 | -1.0 | 0.530 | r-024
KF23 | KF-23_cam | Munshi_Ghat | 50 | 50 | (-3.00, -7.50, -1.60) | 180.0 | -1.2 | 0.550 | r-026
KF26 | KF-26_cam | Munshi_Ghat | 24 | 24 | (-9.00, -7.00, -0.50) | 4.0 | 18.6 | 0.100 | r-029
KF27 | KF-27_cam | Munshi_Ghat | 135 | 135 | (-2.00, 4.90, 2.82) | 180.0 | 0.0 | 0.500 | r-030
KF29 | KF-29_cam | Munshi_Ghat | 35 | 35 | (-14.00, 1.50, 0.30) | 270.0 | -0.7 | 0.520 | r-032
KF31 | KF-31_cam | Munshi_Ghat | 35 | 35 | (-16.00, 6.00, 2.50) | 303.0 | -5.9 | 0.680 | r-034
KF32 | KF-32_cam | Munshi_Ghat | 85 | 85 | (-3.00, -9.00, 0.60) | 190.0 | -20.0 | 2.028 | r-035
KF13 | KF-13_cam | Munshi_Ghat | 50 | 50 | (8.00, 1.20, -0.30) | 135.0 | -2.8 | 0.620 | r-016

### B. SCENE INVENTORY (name, vertices, world bbox x/y/z ranges)

object | verts | x | y | z
---|---|---|---|---
**scene KF01** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF02** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF03** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF04** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF05** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF06** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF07** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF08** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF09** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF10** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF11** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF12** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF13** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF14** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF15** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF16** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF17** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF18** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF19** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF20** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF21** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF22** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF23** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF24** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF25** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF26** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF27** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF28** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF29** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF30** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF31** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF32** (110 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
wire_0 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.6..21.4
wire_1 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.4..21.6
wire_2 | 12 | -26.0..-26.0 | 13.4..13.4 | -8.2..21.8
wire_pole_0 | 16 | -40.1..-39.9 | 13.2..13.4 | 0.0..8.0
wire_pole_1 | 16 | -12.1..-11.9 | 13.2..13.4 | 0.0..8.0
**scene KF33** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene KF34** (81 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene Millennium_Park** (79 objects)
A_baluster_obj | 154 | -0.1..0.1 | -0.1..0.1 | -30.0..-29.1
A_leaves_clump_obj | 40 | -0.7..0.5 | -0.6..0.5 | -30.4..-29.8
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
park_water | 4 | -300.0..300.0 | -300.0..300.0 | -1.4..-1.4
pavers | 96 | -9.8..8.2 | -5.0..1.0 | -0.2..0.0
picket_fence | 104 | -9.7..9.7 | -4.4..-4.4 | 0.0..0.9
planter_wall | 48 | -9.8..6.8 | -5.4..-5.0 | 0.0..0.5
pylon_300 | 12 | -152.6..-147.4 | 297.0..303.0 | 0.0..60.0
pylon_60 | 12 | -152.6..-147.4 | 57.0..63.0 | 0.0..60.0
red_brick_band | 96 | -9.8..8.2 | -1.1..-0.5 | 0.0..0.0
tree_canopy_0 | 20 | -12.5..-7.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_1 | 20 | -4.5..0.5 | -8.1..-2.9 | 3.5..7.5
tree_canopy_2 | 20 | 7.5..12.5 | -8.1..-2.9 | 3.5..7.5
tree_trunk_0 | 16 | -10.2..-9.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_1 | 16 | -2.2..-1.8 | -5.7..-5.3 | 0.0..3.0
tree_trunk_2 | 16 | 9.8..10.2 | -5.7..-5.3 | 0.0..3.0
**scene Munshi_Ghat** (108 objects)
bank_far | 8 | -160.0..160.0 | -132.0..-128.0 | -3.4..3.6
boat_0 | 8 | -5.5..1.5 | -11.5..-9.5 | -2.0..-1.1
boat_0_thwart_0 | 8 | -4.2..-3.7 | -11.6..-10.3 | -1.9..-1.9
boat_0_thwart_1 | 8 | -2.3..-1.7 | -11.2..-9.8 | -1.9..-1.9
boat_0_thwart_2 | 8 | -0.3..0.2 | -10.7..-9.4 | -1.9..-1.9
boat_1 | 8 | 12.5..19.5 | -10.3..-8.7 | -2.0..-1.1
boat_1_thwart_0 | 8 | 13.8..14.2 | -9.9..-8.6 | -1.9..-1.9
boat_1_thwart_1 | 8 | 15.8..16.2 | -10.2..-8.8 | -1.9..-1.9
boat_1_thwart_2 | 8 | 17.8..18.2 | -10.4..-9.1 | -1.9..-1.9
boat_2 | 8 | 26.6..33.4 | -9.3..-6.7 | -2.0..-1.1
boat_canopy_0 | 8 | -3.5..-0.5 | -11.2..-9.8 | -1.2..-0.5
boat_canopy_1 | 8 | 14.5..17.5 | -10.2..-8.8 | -1.2..-0.5
boat_canopy_2 | 8 | 28.3..31.7 | -9.2..-6.8 | -1.2..-0.5
dome_left | 32 | -17.0..-12.0 | 13.0..18.0 | 20.0..21.6
dome_right | 32 | 25.0..30.0 | 14.5..19.5 | 22.0..23.6
flag | 8 | 98.5..98.5 | -21.9..-20.9 | 6.1..6.7
flag_post | 16 | 98.4..98.6 | -21.9..-21.9 | 0.0..7.0
jharokha_0 | 8 | -30.5..-29.5 | 13.2..13.8 | 7.2..8.8
jharokha_1 | 8 | -22.5..-21.5 | 13.2..13.8 | 7.2..8.8
jharokha_2 | 8 | -14.5..-13.5 | 13.2..13.8 | 7.2..8.8
jharokha_3 | 8 | 7.5..8.5 | 15.2..15.8 | 7.2..8.8
jharokha_4 | 8 | 13.5..14.5 | 15.2..15.8 | 7.2..8.8
jharokha_5 | 8 | 19.5..20.5 | 15.2..15.8 | 7.2..8.8
ladder | 8 | -23.0..-17.0 | 12.7..13.1 | 2.0..2.1
landing | 24 | -30.0..30.0 | 1.0..15.0 | -3.6..-1.2
lightning_rod | 12 | 98.5..98.5 | -21.9..-21.9 | 7.0..7.9
litter_bin | 8 | 30.8..31.2 | 12.1..12.6 | 1.9..2.8
palace_left | 8 | -39.0..-13.0 | 14.0..26.0 | 0.0..16.0
palace_right | 8 | 4.0..28.0 | 16.0..28.0 | 0.0..14.0
pavilion | 874 | -6.5..2.5 | -3.5..5.5 | 1.0..4.2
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
retaining_wall | 8 | -36.0..36.0 | 13.4..14.0 | 1.9..5.2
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
skiff_0 | 8 | 4.0..8.0 | -13.2..-12.8 | -2.0..-1.4
skiff_1 | 8 | 22.0..26.0 | -12.7..-11.3 | -2.0..-1.4
skiff_2 | 8 | -9.8..-6.2 | -16.2..-13.8 | -2.0..-1.4
skiff_3 | 8 | 38.4..41.6 | -17.6..-14.4 | -2.0..-1.4
stall_tarp_0 | 8 | -19.3..-16.7 | 1.0..3.0 | 0.9..1.3
stall_tarp_1 | 8 | 6.7..9.3 | 4.5..6.5 | 0.9..1.3
stall_tarp_2 | 8 | 20.7..23.3 | 0.5..2.5 | 0.9..1.3
temple_amalaka | 32 | 93.9..96.1 | -20.5..-18.3 | 9.0..9.4
temple_finial | 16 | 94.8..95.2 | -19.6..-19.2 | 9.4..10.2
temple_pillar_0 | 8 | 93.0..93.3 | -23.8..-23.5 | 0.0..2.6
temple_pillar_1 | 8 | 96.7..97.0 | -23.8..-23.5 | 0.0..2.6
temple_pillar_2 | 8 | 93.0..93.3 | -22.1..-21.9 | 0.0..2.6
temple_pillar_3 | 8 | 96.7..97.0 | -22.1..-21.9 | 0.0..2.6
temple_porch_roof | 8 | 92.5..97.5 | -24.5..-20.5 | 2.6..2.9
temple_shikhara | 16 | 92.6..97.4 | -21.8..-17.0 | 0.0..9.0
tower_left | 16 | -17.0..-12.0 | 13.0..18.0 | 0.0..20.0
tower_right | 16 | 25.0..30.0 | 14.5..19.5 | 1.0..21.0
tspire_left | 24 | -15.0..-14.0 | 15.0..16.0 | 21.6..24.6
tspire_right | 24 | 27.0..28.0 | 16.5..17.5 | 23.6..26.6
wall_notices | 72 | -34.3..-0.0 | 13.3..13.4 | 2.5..4.6
wall_sign | 8 | -1.5..5.5 | 13.3..13.4 | 3.3..5.3
water | 4 | -300.0..300.0 | -300.0..300.0 | -2.4..-2.4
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
REMAINING for a verdict: Step B targets json (from the mask table; horizon row candidates: water
  row_top 340 or far_bank row_top 316), Step C anchors from the v3 geometry (pavilion corners/spring,
  palace corners, tower tops, boats, lamp head, figure), Step D guess by construction, Step F
  Gauss-Newton fit with film_fit_cam.py, apply through SHOTS, rebuild (build_v2 -> gn -> props -> v3),
  probe again, Step G render + class-mask IoU, Step H verdict.
What changed (files): scripts/film_parts.py, out/film/masks/KF-01_prompt.json, KF-01_masks.json,
  KF-01_masks.png, docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md.
Failure class if FAIL/BLOCKED: none yet; FR-020 will be added if the weak far_bank or the tiny
  pavilion (0.09%) blocks Step B.
Next action: L.0c kits KIT_array + KIT_scatter + merge; then L.0d per-KF scenes; then L.0e ghat
  master built from the parts (replace box assets), sun and lamps, anchors, targets, fit, gates.
