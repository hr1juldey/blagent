# TESTCASE FILES 2026-12-20: two real .blend files run through the ISA pipeline

REAL-LIFE TEST CASES (owner, 20 Dec 19:05): parts of two downloaded files rebuilt through the
pipeline (ISA pack -> load_isa -> make program -> make round -> delta vs the file). The reference is
the 3D FILE itself: every number below is the object's EVALUATED world AABB/volume in mm read through
the cli-anything-blender harness (`blend_study.py` + `graph_probe_dump.py`, the read-only probe run
through the same backend; never raw `blender -b`, no factory startup, 9841 untouched). Copies of the
files live in `~/.hermes/cache/scratch/testcases/` (originals in `~/Downloads` untouched).

- FILE A: `Scissor Lift_Tutorial2_file_v01.blend` (1.3 MB, 60 objects: 51 MESH, 3 ARMATURE, 2 EMPTY,
  4 FONT; 17 mesh data blocks; 2 materials; TWO complete lifts: "Rig finished" (Armature.001, lift A,
  x ~ +442..+1592) and "Rig no control" (Armature, lift B, x ~ -4957..-3807)). Lift A parts (top 15
  by role): 12 leg bars Plane.001..012 (mesh Plane.001, 56 verts each; bar 3066 x 190.9 x 81 mm
  local, scale 0.4176, tilt 90/-45 deg -> evaluated world AABB 961.7 x 33.8 x 961.7), 8 pivot pins
  Cylinder.009..016 (mesh Cylinder.002/.007, dia 60.6 x 103.9 long), platform wagon.001 (mesh
  Cube.001 + MIRROR, evaluated AABB 1437.7 x 772.3 x 470.4), crank lever.001 (mesh Cylinder.004,
  dia 33.2 x 222.1), base blocks Cube/Cube.003 (219 x 236 x 386), wheels Cylinder.001..008
  (32.3 x 11.8 rollers), lift-B copies (wagon.002, Plane.013..024, lever, spinner crank wheel dia
  206.8). MODIFIERS: 6 MIRROR, 4 NODES ("Smooth by Angle"). Parenting IS the joint structure:
  Plane.007..012 are children of Plane.001..006; pins are children of legs; wagons are children of
  the armatures (bone-driven: Bone.001..007 chains with LIMIT_ROTATION + TRANSFORM constraints
  driven by the `spinner` crank).
- FILE B: `Jet Exhaust_Rig_YT_free.blend` (0.6 MB, 282 objects: 281 MESH + 1 ARMATURE; 40 mesh
  data blocks; no materials; static copy + Armature-driven copy at the same coordinates). FAN
  STAGE (rigged copies): 12 fan blades (mesh Cylinder.010, 416 verts, 2 loose pieces, local
  18.3 x 19.0 x 203.5), 12 blade-root boots (mesh Cylinder.011, 1364 verts, 3 pieces), 12 stator
  vanes (mesh Cube.007, 432 verts, 4 pieces), hub body Cylinder.001/.082 (500 dia x 500, 128
  verts), spinner shaft Cylinder.037 (mesh Cylinder.009, dia 42.4 x 240.5). The evaluated fan is a
  PLANAR disk: axis = X, blade centres at x ~ +151, ring radius ~ 304, 30 deg pitch starting at
  60 deg; boot ring radius 306.5 at the hub face (x ~ +250); vane ring radius ~ 260-250 around x ~
  +397; the exhaust is 12 x 7 flap sets (Cube.008..014 x 12) + 11 link pairs (Cube.007 mesh x 12,
  340 x 230 x 270) - NOT rebuilt here. Every stage part is bone-parented (Bone.107..131 chains,
  IK + LIMIT_ROTATION + TRANSFORM).

## Sub-assemblies chosen (owner's scoping)

- SCISSOR LIFT = one leg pair (the crossed bars Plane.001 + Plane.007, linked duplicates of mesh
  Plane.001), the pivot pin at the crossing (Cylinder.009, dia 60.6, axis Y - the physically
  correct pivot axis, confirmed by its evaluated AABB 60.6 x 103.9 x 60.6), the actuator
  (lever.001 crank rod, dia 33.2 x 222.1 - the file's hand-crank/screw drive: `spinner` -> TRANSFORM
  -> Bone.001 chain), and the platform edge they carry (wagon.001, mirror-evaluated).
- JET ENGINE = the fan stage: hub body (Cylinder.082), ONE fan blade proto (Cylinder.117/
  Cylinder.094 shape, 219.5 x 27.6 x 27.3 evaluated AABB) instanced 12x, the 12-boot blade-root
  ring (rg boot_ring hub 12 r=306.47 start=60deg), the 12-vane stator/casing ring, and the spinner
  shaft (Cylinder.037). Chosen because it is the only fully-instantiated repetition in the file
  (12x blades/boots/vanes) and exercises cp + rg + a revolute joint on the file's own axis.

## Packs (src/blagent/isa/packs/)

- `scissor_pair.isa`: 105 lines, 5 parts, 5 frames, 2 joints (leg_cross rev about Y at f_pin,
  crank_lift pri), 4 bores, 5 contacts claimed, 34 sourced numbers. o200k_base tokens: ISA 1,570 |
  JSON 3,609 | TOON 1,840.
- `jet_fan.isa`: 225 lines, 26 parts (hub + 12 cp blades + 12 cp vanes + spinner + rg boot ring),
  27 frames, 1 joint (fan_spin rev about X), 2 bores, 78 sourced numbers. o200k_base tokens:
  ISA 3,723 | JSON 10,584 | TOON 5,632.
- Both load with `load_isa`; `.isa -> JSON -> .toon` round-trips are byte-equal to the same model
  (encode_dict equality, both files). Wrong-copy refusals re-verified live: 2 mm clearance joint
  (refused with "...bore at 'f_pin' is 2.0 mm away..."), joint on a mismatched surface, number
  without a source, unknown opcode (`rr` -> nearest `fr`), wrong operand count on `bx` - 5/5 fire.

## Make rounds (worker on 9843, `blagent make ... --views unit --sheet ... --json`)

- scissor_pair (corpus/scissor_pair.py): 5 parts, 37 GN nodes, 70 faces, build 625 ms. Census
  AABBs per part within 0.5 mm of the file (see delta). exact clashes 2 (leg1/platform, leg2/
  platform - the AABB-box leg fills the file's tilted-bar bounding box). floating 5/5 (float_probe:
  0 touching, nearest gaps 6.6..398 mm) - honest: the leg is a THIN BAR inside its AABB, so a
  box-swept reproduction cannot make pin-through-bar contact by construction. Sheet non-blank
  (luma 0.28), but the shared worker scene still holds the wheel-station program (hub cage,
  wheel_unit, pencil proxies visible and overlapping our object in frame).
- jet_fan (corpus/jet_fan.py): 38 parts, 250 GN nodes, 436 faces, build 3959 ms. exact 46,
  float_probe 32/38 touching, 6 floating (worst gap 1.76 mm: spinner vs blade12; blades 3/9 sit
  0.54 mm off their boots - the file blades are TWISTED, ours are straight boxes). Sheet non-blank
  (luma 0.35), same stale-scene crowding.
- Pencil containment (proxy = the file's own AABB per mapped object, tol 2 mm): scissor 5/5
  contained, worst 0.5 mm. jet: hub, spinner and the 8 diagonal blades contained; the 4 on-axis
  blades 3.8 mm over (twist), boots/vanes over by 20-38 mm (their AABBs are of TILTED shapes; ours
  are a shared axis-aligned proto) -> 12/38 contained.

## Delta table (make-round census vs the file, mm per axis, volume ratio ours/file)

scissor: leg1/leg2 dlo+dhi <= 0.4 mm on every axis, vol_ratio 9.19 (bar vs AABB box); pin <= 0.4 mm,
1.006; lever <= 0.5 mm, 1.276; platform_edge <= 0.4 mm, 1.436. Repetition: file has 12 legs + 8 pins
per lift; the pack rebuilds ONE leg pair (2 bars, 1 pin) as scoped.
jet: hub 0.0 mm / 1.714; spinner <= 0.5 mm / 1.029; blades <= 3.8 mm / 3.09; boots 20-28 mm (tilted
disc vs straight cylinder) / 8.3; vanes up to 38.8 mm on the 30-deg vanes (tilted AABB vs shared
axis-aligned proto) / 35.8. Repetition: 12 blades, 12 boots, 12 vanes - counts MATCH the file
(instance_of edges below prove the sharing).

## GRAPH DIFF (per the owner's correction; file graph = graph_probe_dump.py output)

- scissor_lift_graph.json (56 nodes, 46 contact edges in the whole file). Rebuilt scope = 5 objects:
  file edges touching the scope: parent 4 (leg2->leg1, pin->leg1 MATCHED; Plane.001->Bone.001 and
  wagon.001->root are BONE parents - not expressible, missing), instance 1/1 MATCHED (leg2 ==
  leg1 proto), constraint 0, contact 16 (4 matched - the 12 misses are contacts to parts outside
  the one-leg-pair scope: base block, wheels, other pins). Score 33.3% (7/21). Worst errors: none
  geometric (no pivot/axis error to compare - the file's pivots are bone-driven, not object
  constraints); the bone-parent edges are the structural gap.
- jet_fan_graph.json (282 nodes, 2655 contact edges). Rebuilt scope = 38 objects: parent 24
  (0 matched - every blade/boot/vane is BONE-parented: Bone.107..131; the ISA has no bone layer),
  instance 187/187 MATCHED (12 blades, 12 boots, 12 vanes, 12x7 flap families), constraint 0,
  contact 602 in scope (69 matched - the file's boots/vanes/blades touch along twisted surfaces;
  our straight boxes/prisms touch only where the shared proto aligns). Score 31.5% (256/813).
- Our reproduction graphs (parent from PARENTS, instance from PROTO, contacts from the round):
  scratch/testcases/{scissor,jet}_graph.json + graph_diff_and_delta.json.

## What the pipeline could NOT express from these files

1. BONE RIGS: both files drive the parts through armatures (TRANSFORM/LIMIT_ROTATION/IK chains,
  bone-parented objects). The ISA has fr/lc/jo but no bone, no driver, no armature - every
  bone-parent edge in both files is unmatched.
2. PART ROTATION (roll): frames carry origin + normal only; a 45-deg tilted leg bar or a 30-deg
  pitched vane cannot be oriented - we rebuild their AABBs instead (vol_ratio 9.19 / 35.8 are this
  gap, not sloppiness). A `.rot` (roll about the normal) opcode is the missing piece.
3. FREE-FORM / TWISTED SECTIONS: the fan blade is a twisted 416-vert solid with 2 loose pieces; rv
  is a lathe profile, bx a box - the blade section (and the lever's fluted crank, vol_ratio 1.276)
  are out of the opcode set.
4. THIN-SHELL CONTACT: the scissor legs are 34 mm bars crossing inside a 961 mm AABB; contact by
  construction (pin through bored bar) is unreachable when the pack can only place the bar's
  bounding box - the whole scissor float/floating census is this expressibility gap.
5. MIRROR-evaluated shape nuance: wagon.001's MIRROR + bevels (vol_ratio 1.436) and the boots'
  elliptical rim (vol_ratio 8.3) need a sweep/loft opcode (rg only does ring placement).
6. Threads/springs/deform: not present in these files, still absent from the opcode table (wl wire
  exists; no thread/spring verbs were needed here).

## Files written

- src/blagent/isa/packs/scissor_pair.isa (+ .json, .toon), jet_fan.isa (+ .json, .toon)
- ~/.agents/skills/procedural-blender-nodes/templates/corpus/scissor_pair.py, jet_fan.py (make
  programs; GENERATED headers, regenerate from the packs)
- docs/design/TESTCASE_FILES_2026-12-20.md (this file)
- ~/.hermes/cache/scratch/testcases/: file copies, scissor_study.json, Jet Exhaust_Rig_YT_free_study.json,
  scissor_graph.json, jet_graph.json (FILE relation graphs), scissor_nums.json, jet_nums.json,
  graph_diff_and_delta.json, scissor_sheet.png, jet_sheet.png, graph_probe_dump.py, graph_diff.py
