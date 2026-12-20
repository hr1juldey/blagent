# ROVER: PRE-PLAN (20 Dec 2026) build it like a web server with a CDN: spec, a known tool per layer, a check per step

Owner's orders: articulation now, simulation only for RC driving later. No looping: plan what, how, how it
interacts and reacts. Primitives: build or gather. Shapes: not cubes and rings for everything. Accuracy: measured.
Standard for the formalized workflow that follows this proof: better than Sand3D, competing with Astra.

## WHAT "NO SURPRISES" REQUIRES AND WHAT WE HAVE
Proven today: the builder (nodekit Graph, Merkle cache: warm rebuilds equal cold ones), the worker builds and the
live Blender shows, the measurement (realize modifier), the exact gate in all rig states, rounds of 1 s.
Missing (the axe): a SPEC FILE (numbers are scattered in code, so every rebuild is a code edit), a MEASURE tool
(I eyeball pixels, a child hallucinated a 460 px wheel in a 360 px frame), a COMPARE tool (renders are looked at,
never scored), a PRIMITIVES library (box, cyl, cone, sphere, torus, arc tube, sdf boolean only), an ARTICULATION
layer (Stroke, Squash, StrokeMid are independent scalars: semantic, not mechanical), a WORKER command (the self
kill by pgrep happened three times today).

## PHASE 0: THE AXE (tools only, no vehicle)
0.1 SPEC FILE  rover_spec.json: every dimension (wheel D, hub D, band width, pad count and size, spoke count and
    planes, chassis L W H, clearance, track, wheelbase, cab, turret, crane) and every mechanism (joint type, what
    moves relative to what, driver, travel). The builders read it. Its hash is in the cache key. Rebuilds change
    numbers in the spec, never the builder.
0.2 REFERENCE READER (object independent: a wheel, a turbofan, anything). Input: frames (12 fps) plus the
    artist's own rig or build videos when they exist (ground truth for linkages, per the hard-surface skill).
    Pipeline, every step numeric: (a) EDGES: Canny per frame plus Mirage segmentation maps (labelled masks) so
    every part has a mask and its edge contours; (b) PERSPECTIVE: recover the camera from the image: vanishing
    points from parallel edge families, focal length from two orthogonal vanishing points (a right angle in the
    scene), circles seen as ellipses give each plane's normal, homography rectification of planar faces (vehicle
    side, hub face, flange faces) with a metric constraint, so lengths become true ratios; (c) SCALE: one known
    reference per scene (a human 1.8 m, a standard bolt, a wheel from another view) gives metres per pixel in the
    rectified plane, cross checked across views of a turntable or rolling shot; (d) SHAPE INFERENCE, 2D to 3D,
    per part from evidence: REVOLVE (concentric ellipses about an axis, profile symmetric about it in the
    rectified side view), EXTRUDE (two parallel contours of constant width across views), SWEEP or LOFT (a curved
    spine: pipes, blades), BOOLEAN CUT (holes with visible depth), LATTICE (a repeating cell in the rectified
    view), INSTANCE ON CURVE (rivets, bolts along a seam). Output: the spec entry per part (op, profile points in
    rectified metres, axis, placement, joint type, what moves relative to what).
    RULE: the reader's vocabulary IS the builder's vocabulary (0.4): nothing is emitted that the primitive library
    cannot execute, and no primitive exists without a reader that detects its evidence.
    (e) FEATURES AND CORRESPONDENCE: SIFT keypoints and descriptors per frame (ORB as the fast fallback), matched
    across frames of the same reel and across reels; RANSAC fundamental or essential matrix from the matches gives
    the relative camera pose between frames, so a turntable or rolling shot becomes a multi-view reconstruction:
    triangulated 3D points for the part, metric once the scale reference is applied. Perspective is handled by
    construction here, not by rectification alone. Repeated parts (pads, bolts, spokes, blades) are counted by
    keypoint clustering: the repetition cell, its count and its pitch, robust to partial occlusion.
    (f) MOTION READING: shift estimation per part mask between consecutive frames (phase correlation, optical flow
    as the dense variant): the travel of each moving part in pixels per frame, turned into metres and angles by
    the recovered camera. This is how the articulation is read: what moves, how far, in which order, driven by
    what, frame by frame at 12 fps, instead of by eye.
0.3 VERIFIER  blagent compare : renders from the RECOVERED camera at the same crop as the reference frame,
    then numbers before any vision call: silhouette IoU per part (from the masks), edge distance between the
    Canny maps of reference and render (Chamfer and Hausdorff, in pixels), ratios of landmarks, and SIFT matches between
    the reference frame and the render (reprojection error per part in pixels, the strictest check); then five fixed
    orthographic views (front, side, top, back, free) and a fresh judge with picture files only (the hard-surface
    skill's forms: pass or fail per view, first fault, engineering logic, can it reach the bar, rebuild first).
    Stop rule: IoU and edge distance within tolerance on every part, judge pass on all five views.
0.4 PRIMITIVES gather then build. GATHER: Blender 5.3 bundled node assets (datafiles/assets), our nodekit. BUILD,
    one prototype each, settings only, one test render each: revolve(profile) for lathe shapes (hub drum, caps,
    boiler ends); extrude(outline) plus bevel for plates, brackets, chamfered pads; the JOINT family: clevis with
    pin, rose joint, hinge leaf, bearing ring, turntable, spline flange coupling; lattice and truss for the crane;
    grating for catwalks; pipe runs with elbows; a riveted seam (rivets along a curve); sweep and loft (curved
    spines, blades, shells) and boolean cut (holes with depth), so the builder executes every op the reader emits;
    a beveled box with window
    cut outs for the cab.
0.5 WORKER     blagent worker restart: port based kill of the real port owner, never a name pattern.

## PHASE 1: THE WHEEL AT TRUE SCALE, SPEC DRIVEN
Thin rods (36, two planes, ball ends), a few pink cylinders, lug hub 0.28 D, drum band 0.15 D, 28 chamfered bolted
pads on hinged carriers. Working scale: D = 2.5 humans = 4.5 m (orthographic side view, Hough wheel 174.8 px
against a 70 px human on the same ground line; the perspective frame gives 2.4). Every ratio from the reader,
scored by the verifier, iterated in the spec.

## PHASE 2: ARTICULATION LAYER (no simulation)
RIG group = a point cloud plus analytic transforms, stateless per frame. Inputs per wheel: ground height, steer,
tilt, expansion, pad contacts; inputs per body: drop, pitch bias, roll bias. Derived (closed form, 1 DOF chains):
leading arm angle from ground height, hub matrix on the arm arc, coilover length = pin to pin distance (prototype
scaled on Z to exactly that), pad carrier angle per pad from its own contact (local deformation), wheel tilt about
the universal joint, body plane from the four hub heights, centre of gravity from load shares. Every assembly
instances through attributes (hub_xform, strut_len, pad_angle). Test per DOF: set the input, read evaluated
positions, compare with the closed form to 1e-4. Simulation zones are added only for the RC phase.

## PHASE 3: THE VEHICLE
Ladder frame 6x6, leading arms, coilovers, cab, boiler tanks and pipes, turret with crane (slew and luffing as two
more DOF through the same RIG group), catwalk and railings, antenna. Per assembly: build on the worker, compare,
show in the live Blender.

## PHASE 4: THE LOOP THAT NEVER RE-EDITS THE BUILDER
His annotations map to spec fields (part, field, value or frame). MEASURE fills the number, the spec changes, the
cache rebuilds only what the spec hash touches, COMPARE scores, the live Blender shows.

## WHAT CAN STILL SURPRISE
Blender GN evaluation quirks (now guarded: realize modifier, complete cache keys, dead node check). Reference
details not measurable from the videos (angles never shown): flagged as assumptions in the spec, never silent.
My own loops: bounded by the per step checks and the spec file. Sand3D and Astra: their capabilities are studied
when the workflow is formalized, not assumed.
