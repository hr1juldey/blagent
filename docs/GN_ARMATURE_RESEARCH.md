# GN Armature Research — Boneless Mechanical Rig for the Steampunk Rover Wheel

Blender 5.3, Geometry Nodes. Goal: a purely procedural, per-frame mechanical solve —
no armature, no bones — for a ~4 m rover wheel built as instanced GN assemblies
(hub disc, two banks of hydraulic cylinders, carrier bars, tread links, connector
plates, suspension knuckle, coilovers, chassis rails), driven by existing scalar
inputs: Bump, Steer, Roll, Stroke, Squash, Contact, StrokeMid.
Tavily usage for this research: 4 calls (2 web_extract, 2 web_search); all other
searches used the Z.ai search backend.

## 1. Simulation Nodes: what they can and cannot do for a mechanical solve

Sources: Simulation Zone manual https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/simulation/simulation_zone.html · GN Workshop Nov 2023 (loops, sim clock, delta time) https://code.blender.org/2023/11/geometry-nodes-workshop-november-2023 · Sim sub-steps https://blender.stackexchange.com/questions/309101/sub-steps-setting-for-simulation-nodes · XPBD solver node PR (WIP) https://projects.blender.org/blender/blender/pulls/145341

CAN do:
- State across frames: a Simulation Input/Output zone carries arbitrary state
  (values, geometries, matrices stored as bake items) from frame N to N+1; inputs
  wired into Simulation Input are evaluated once at sim start, everything inside
  re-evaluates every step (manual, "Simulation Zone").
- Delta Time: the Simulation Input node exposes dt = 1/fps so rate-dependent
  setups stay consistent when frame rate changes (manual, "Delta Time"). Needed
  for any spring-damper smoothing of body height or coilover settle.
- Caching/baking: playback is auto-cached (purple timeline line); "Cache" can be
  disabled per-modifier when only the current frame matters; results can be baked
  to disk for non-sequential render (manual, "Baking"). Disable cache for the
  rover: a mechanical solve is stateless, so caching only costs memory.
- Iteration inside one frame exists too — see Repeat Zone (§2).

CANNOT do (why a sim zone is the wrong tool here):
- No constraint solving: a sim zone only forwards state; it has no joints,
  no pin constraints, no closed-loop solver. Hydraulic cylinders bridging hub→rim
  form closed kinematic loops; sim zones cannot enforce them, you must compute
  them analytically (or iterate — §2).
- Sub-steps are not configurable; iterative solvers inside a sim zone are limited
  (stackexchange 309101). Blender's own direction is a dedicated XPBD *solver
  node* (PR 145341), i.e. even devs treat constraint solving as a solver
  primitive, not something you get free from a sim zone.
- Sim zones are Modifier-context only and cannot run as Tools; anonymous
  attributes are not propagated unless explicitly stored in the sim state
  (manual notes). Storing matrices/points as named bake items is the workaround.

Conclusion: use a sim zone ONLY for optional time smoothing (dt-based critically
damped spring on body height / coilover force). The pose itself must be an
analytic per-frame function of the inputs — stateless, cache-free, scrub-safe.

## 2. Driving rigid parts from few scalars: the primitive toolkit

Sources: distance-driven instance scaling https://blender.stackexchange.com/questions/238159/geometry-nodes-scale-instances-based-on-distance-between-two-planes · Repeat Zone manual (Iterations, Iteration index, external inputs constant per iteration, Inspection Index for per-iteration debug) https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/utilities/repeat_zone.html · Bforartists GN add-menu https://www.bforartists.co/docs/editors-geometry-node-editor-header-add-menu-simulation · Blender Studio "drive a stack from Index == 0" pattern https://www.typingmind.com/skills/scenario-labs-scenario-blender-geometry-nodes

(a) Strut = prototype aligned A→B, length by distance. Build each hydraulic
cylinder once as a unit-length prototype (origin at the hub pin, +Z along bore,
length 1). Per instance: pin A and pin B positions → `vector_direction = normalize(B−A)`;
rotation = Align Rotation to Vector (or Axis Angle to build the matrix); scale Z =
|B−A| (cylinder body) with the piston rod scaled separately by |B−A| − body_len
so the overlap/telescoping looks right. This is exactly the community pattern for
"scale a pillar between two planes" (stackexchange 238159) extended with a
two-piece telescoping prototype. Because pin B depends on the solved body pose
(§3) and pin A on the hub pose, cylinder length automatically equals the exact
pin-to-pin distance every frame — no faking.

(b) Instancing with rotation fields: instance-on-points over a small control
point cloud (one point per strut/bars/knuckle, with `index`-keyed attributes for
pin A, pin B, prototype id). All per-part transforms live as fields on those
points; the solver writes the fields, the downstream instancers just read them.
Keeps the solve numeric and the assembly layout untouched.

(c) Repeat Zone for iterative solves: runs its nodes N times per frame; inside,
outputs feed the next iteration's inputs; external inputs are constant across
iterations; Iteration socket = loop counter; Inspection Index lets the Viewer
inspect a chosen iteration (manual). Use it for: Gauss–Seidel constraint relaxation
(body plane fit vs 4 hub contacts), multi-contact ground snapping, or a few
Jacobi passes when you want a least-squares body pose instead of the closed form.
N iterations of a cheap solve ≪ sim-zone cache overhead, and it is deterministic
per frame.

(d) Solve-per-frame vs simulation caching: the rover solve is a *function* of
(frame, ground height under each wheel, body target) — no history. Prefer the
stateless per-frame solve: scrubbing, frame stepping, baking to render farm, and
test harnesses (§6) all work; cache stays empty; changing a parameter re-evaluates
any frame directly. Reserve the sim zone for (i) dt-based damping smoothing,
(ii) optional momentum/lag effects (body overshoot after a bump), and switch it
on only at the end, because it makes every earlier frame part of the test.

## 3. Analytic body pose from contact points (rigid body on N springs)

No external source needed beyond GN primitives; this is standard rigid-body
statics, evaluated in nodes per frame:

1. Ground height per wheel: from a height field / mesh input, Raycast straight
   down (or Sample Nearest Surface on a Z-map) at each wheel's (x, y) →
   h_i = ground Z under wheel i. Add wheel radius → contact point C_i.
2. Static ride height: body plane Z0 = mean(h_i) + rest_suspension, modulated by
   the global Stroke input (wheel expansion) — this is the "body drops" scalar.
3. Body plane fit: roll and pitch from the contact heights:
   pitch ≈ atan2(mean(h_front) − mean(h_rear), wheelbase);
   roll ≈ atan2(mean(h_left) − mean(h_right), track). With 4+ contacts this is
   the least-squares plane slope in closed form (averages, no iteration). A
   Repeat Zone with 2–3 relaxation passes can replace it if you need per-wheel
   compliance weighting (softer coilover → less contribution).
4. Centre of gravity shift: CoG height = plane height + h_cog(constant); its
   (x, y) shifts toward the compressed side: Δx ∝ Σ(m_i·(x_i − x̄)) with m_i the
   per-wheel load share ∝ (rest_len − current_strut_len). Feed the CoG point as
   the anchor from which the chassis rails and knuckle positions hang.
5. Outputs of the solve group (one value per wheel + one body transform):
   hub position/rotation per wheel, body plane (position + roll + pitch),
   per-strut pin-to-pin length, coilover compression = rest − |pinA−pinB|,
   contact squash angle = local terrain slope at C_i (from ground normal).
6. Feeding the existing inputs: Stroke (global extension) enters step 2;
   StrokeMid (mid-span articulation) adds a twist/curvature term to the body
   plane between front and rear banks; Squash scales the local flattening of the
   rim/tread near C_i (scale rim points toward the wheel plane by
   1 − squash·exp(−angdist²/σ²) with squash driven by Contact angle); Bump and
   Steer offset h_i and hub yaw before the plane fit; Contact carries the
   ground-normal angle at the contact patch.

## 4. Community practice (what exists, what was found)

- Node-based rigging is an actively discussed GN direction; artists on
  BlenderArtists call procedural node rigging "the future" while noting limits —
  https://blenderartists.org/t/geometry-nodes-development-discussion/1382153?page=57
- Blender devs discussed "could go as far as outputting the armature" from GN at
  the 2021 Anim & Rigging meeting, i.e. GN-as-rig was acknowledged but kept out
  of core — https://forum.blender.org/t/2021-09-16-animation-rigging-meeting/20467
- In-tree movement confirms the gap: a Bone Info node PR (read bone data into
  GN) and a WIP XPBD solver node PR are recent (2026) —
  https://projects.blender.org/blender/blender/pulls/145870 ,
  https://projects.blender.org/blender/blender/pulls/145341
- Erindale (E.R.I.N.D.A.L.E.): the reference channel for advanced GN/simulation;
  "Intro to Simulation Nodes" and Simulation Playlists are catalogued in
  awesome-blender — https://github.com/agmmnn/awesome-blender ; channel https://www.youtube.com/@Erindale ; paid Erindale Toolkit (100+ node groups) reviewed at https://blog.cgcookie.com/posts/the-ultimate-guide-to-the-best-blender-add-ons
- Default Cube (CGMatter's tutorial channel) has GN mechanics/physics content
  including an "Armature Blending – Blender Geometry Nodes Tutorial" —
  https://www.youtube.com/c/DefaultCube/about
- CartoGene: no verified primary link surfaced in this research's searches;
  their known GN work is landscape/terrain generation rather than mechanical
  rigs — treat as out of scope rather than mis-cite.
- Academic/thesis attempts at GN character rigs exist and report the approach as unsuccessful/repurposed, reinforcing that GN rigs work best for *mechanical*, transform-driven problems — https://www.theseus.fi/bitstreams/aef22213-5713-466a-9724-13051738a759/download (Lappi 2023)
- Constraint solvers in GN on GitHub: no mature general-purpose GN constraint solver repo surfaced; closest are engine-side rig plans (https://github.com/tksuoran/erhe/blob/main/doc/plans/rigging/rigging_tools.md) and the extension PinSolver (GN point output as solver targets, https://extensions.blender.org/add-ons/pin-solver ). Expect to write the closed-form solve yourself; it is small (§3).

## 5. Can a bone armature deform GN-generated geometry — and why not here

Mechanically yes: an Armature modifier after the GN modifier deforms whatever
mesh the GN stack outputs (this is how people skin GN output; Default Cube's
"Armature Blending" video covers blending such deformations). Blender is also
building the bridge the other way (Bone Info node, PR 145870).

Why NOT for the rover:
- The model is a hierarchy of *instanced assemblies*; armature deformation
  requires realized, weighted meshes — you would have to Realize Instances and
  paint weights for hydraulic cylinders, tread links and coilovers, destroying
  the instancing memory model and the assembly parametrics.
- Bone poses are artist-authored FK/IK targets (manual:
  https://docs.blender.org/manual/en/latest/animation/armatures/posing/bone_constraints/inverse_kinematics/introduction.html );
  the rover needs *derived* poses: strut length is an output of ground contact,
  not an input a rigger would pose. A bone chain cannot know the pin-to-pin
  distance without a second solver anyway (stretch-IK hacks).
- Closed kinematic loops (hub→cylinder→rim, both banks + carrier bars) are
  exactly what bone chains cannot represent; the analytic solve enforces them
  by construction.
- Determinism/testing: the acceptance test is "evaluated strut length == analytic
  pin-to-pin distance" (§6). Bone transforms add a non-procedural layer between
  cause (ground) and effect (length), making frame-stepped tests indirect.
- Keep the input contract: Bump/Steer/Roll/Stroke/Squash/Contact/StrokeMid stay
  the only drivers; no bone poses are ever authored.

## 6. Recommended architecture for the rover

One root GN modifier on a small "RIG" control object (empty point cloud), plus
the existing assembly GN graphs consuming its outputs via Object Info /
attributes. Node groups:

- `RIG_solve` (per frame, stateless) — inputs: GroundHeight×4 (or a ground
  object + wheel x/y), BodyTarget (Stroke), StrokeMid, Squash, Bump, Steer,
  Contact. Steps: raycast ground → wheel contact points → ride height (§3.2) →
  plane fit (§3.3) → body matrix (translate + roll + pitch) → CoG point
  (§3.4) → hub local→world transforms. Outputs (as attributes on the control
  cloud, one point per wheel, plus one body point): `hub_xform`, `body_xform`,
  `cog_pos`, `strut_len_L/R`, `coil_comp_L/R`, `squash_ang`.
- `RIG_strut` — prototype cylinder instance between pin A (hub frame) and pin B
  (body frame): direction → rotation, |B−A| → scale (§2a). Two prototypes
  (banked cylinders, coilover) share the group.
- `RIG_squash` — rim/tread point flattening near contact using squash_ang
  (exp falloff, §3.6).
- Optional `RIG_smooth` — Simulation zone, dt-spring on body height and
  coilover compression for overshoot/settle; added last, cache off.

Hook-up to existing inputs: Bump→h_i offset; Steer→hub yaw pre-solve; Roll→
direct roll bias added to plane fit; Stroke→ride-height offset; Squash→
flattening gain; Contact→squash angle bias; StrokeMid→curvature term between
front/rear bank heights. The solve writes the same attribute names every frame,
so each assembly's instancer reads only what it needs.

Testing loop (no armature to pose, so tests are numeric):
1. Set Steer=0, Stroke=0, flat ground (Bump=0) → evaluated `strut_len` must equal
   rest length ±1e-4 m for all struts.
2. Drop body: Stroke=0.2 m down → every bank-1 cylinder shrinks by exactly Δ
   and bank-2 grows by Δ; verify with a Spreadsheet/Viewer read of `strut_len`
   against the closed form |B−A| recomputed in a spreadsheet.
3. Ramp Bump on one wheel → coilover compression on that wheel = bump height
   (within spring travel clamp), body roll = atan(Δh/track); compare node output
   to hand-computed values at 3 frames.
4. Uneven ground (heights h = [0, 0.1, 0.05, −0.05]) → per-wheel `strut_len`
   differs exactly per wheel; plane-fit roll/pitch vs a Python analytic check.
5. Frame-step test: step the frame one at a time (no sim zone yet) and confirm
   position at frame N depends only on inputs at frame N (scrub determinism);
   then enable `RIG_smooth` and confirm it only adds lag, not offset.
6. Smoke test on the real assembly: tread links stay coincident with the rim
   under Squash (no gaps at contact), pins coincide visually at both cylinder
   ends at 4× zoom.

## 7. Build plan (each step with its test)

1. **Control rig object.** Create the RIG point cloud (4 wheel points + body
   point), `RIG_solve` group skeleton with the 7 scalar Group Inputs wired as
   attributes. Test: attributes visible in Spreadsheet with rest values; changing
   Stroke changes only ride-height attribute.
2. **Ground sampling.** Raycast/Sample ground height per wheel point; clamp to
   spring travel. Test: flat plane → all h_i equal; tilt the plane 5° → h_i
   differ by wheelbase·tan5°.
3. **Plane fit + body matrix.** Closed-form roll/pitch + ride height + body
   transform; StrokeMid curvature term. Test: §6.3 ramp test — node roll equals
   atan2(Δh, track) to 1e-4 rad at 3 sample frames.
4. **Hub transforms + strut solve.** Hub local→world; pin A/B per strut;
   `RIG_strut` prototypes placed between pins with length |B−A|. Test: §6.1
   (rest lengths exact) and §6.2 (Stroke=0.2 → banks change by exactly Δ).
5. **CoG shift + coilover compression.** Load-share weighting, CoG point,
   coil_comp attributes. Test: §6.4 uneven-height case vs Python analytic
   solution (same numbers in a script).
6. **Squash at contact.** `RIG_squash` flattening of rim/tread near contact
   angle; drive gain from Squash/Contact. Test: §6.6 visual coincidence +
   measured rim point offset = expected falloff at 3 sampled angles.
7. **Assembly re-wiring.** Point each existing instancer (cylinder banks,
   carrier bars, knuckle, coilovers, chassis rails) at the new attributes;
   delete any placeholder transforms. Test: toggle each input alone (Steer,
   Bump, Roll, Stroke) and confirm only the intended assemblies move.
8. **Determinism + optional smoothing.** Frame-scrub determinism check (§6.5);
   then add `RIG_smooth` sim zone (dt spring) if overshoot is wanted, cache off
   until final. Test: with smoothing on, steady-state values equal the stateless
   solve after settling; a 1-frame hold in inputs produces no motion.
9. **Automated regression harness.** Python/bpy script: sets inputs per table,
   steps frames, reads evaluated attributes via depsgraph, asserts against the
   analytic closed form, prints PASS/FAIL per case. Test: the harness itself
   passes all §6 cases on the finished file.

