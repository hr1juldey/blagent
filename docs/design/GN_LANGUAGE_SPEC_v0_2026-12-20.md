# GNL v0: the Geometry Nodes verb language

Research deliverable of GN_LANGUAGE_RESEARCH_BRIEF_2026-12-20 (R1-R6). No code; this spec is the
product. Units are metres unless said otherwise. Source tags: [BLEN] = blender/blender
(scripts/startup/bl_ui/node_add_menu_geometry.py, retrieved 20 Dec 2026 via zread); [S3D] =
Sandflow-ai/sand3d docs/guidelines.md "eight rules" + programs/rover_station.py; [LESS] =
docs/design/SAND3D_LESSONS_FOR_GN_2026-12-20.md; [BAKU] = ~/.local/share/baku/current/skills/baku/
SKILL.md (+ js.md, scene.md); [PROOF] = docs/design/MARKET_PROOF_PLAN_2026-12-20.md; [SPEC] =
templates/corpus/rover_spec.json; [MEAS] = token counts run 20 Dec 2026 (tiktoken unavailable:
chars/3.5 + identifier and literal counts, per the brief's fallback).

---

## 1. NOUNS, VERBS, FIELDS, ZONES: the node taxonomy as a type algebra

Source: [BLEN] the 5.x add-menu categories (Attribute, Input, Output, Geometry, Curve, Instance(s),
Mesh, Point, Text, Texture, Utilities, Zones), cross-checked against the GN framework overview
(zread blender/blender, "20-geometry-nodes-framework": the tree is a DAG of typed operations over
GeometrySet).

GNL keeps Blender's own decomposition and adds nothing:

- NOUNS (geometry components of one GeometrySet): mesh, curve, point cloud, instances, volume
  (grids). A value of type Geometry may hold several components at once; GNL verbs say which
  component they act on.
- VERBS: one node type = one verb, typed by (noun in, field args, noun out).
- FIELDS: per-element functions (the GN field system) - a Field<T> is a value parameterised over an
  element domain, not a value.
- ZONES: iteration/laziness constructs - Simulation, For Each Element, Repeat, Closure ([BLEN] the
  Zones menu calls simulation_zone / for_each_element_zone / repeat_zone / closure_zone; zone nodes
  are registered C++-side: GeometryNodeSimulationInput/Output, GeometryNodeForeachGeometryElementInput/
  Output, GeometryNodeRepeatInput/Output, GeometryNodeClosureInput/Output).

Typing rules (geometry x field compatibility):

1. A Field<T> may only be consumed by a verb input whose socket accepts fields on the verb's
   element domain: Position/Normal read on POINT domain, face area on FACE, spline length on SPLINE,
   instance transforms on INSTANCE ([BLEN] GeometryNodeInputPosition, GeometryNodeInputMeshFaceArea,
   GeometryNodeInputSplineLength, GeometryNodeInputInstanceRotation).
2. A constant is a field evaluated at every element; GNL forbids promoting a constant into per-point
   data unless a verb writes it (StoreNamedAttribute) - this is the measured "SetPosition needs
   Combine XYZ for constant pins" pitfall turned into a rule.
3. Geometry x field: every Write verb (Set* family) takes (Geometry, selection: Field<bool> on a
   named domain, value: Field<T>) and returns Geometry; a Sample verb takes (Geometry, Field at the
   target domain) and returns a field evaluated per element ([BLEN] GeometryNodeSetPosition,
   GeometryNodeSampleIndex, GeometryNodeTransferAttributes).
4. AttributeDomainSize / AttributeStatistic need a linked Geometry input, never a bare domain
   constant ([LESS] "nodekit limits" - encoded as a type error).
5. Zones capture state explicitly: a Repeat zone cannot carry a stateful solver that needs unrolling
   (FABRIK), so GNL's joint verbs never emit Repeat for rig chains ([LESS] nodekit limits).

### The ~40 node types that cover 95 percent of mechanisms

Selection rule: what the wheel station and a flange/scissor mechanism class need, one identifier
each (all from [BLEN]).

| # | GNL verb | Blender identifier | Category |
|---|----------|--------------------|----------|
| 1 | mesh.cube | GeometryNodeMeshCube | Mesh/Primitives |
| 2 | mesh.cylinder | GeometryNodeMeshCylinder | Mesh/Primitives |
| 3 | mesh.cone | GeometryNodeMeshCone | Mesh/Primitives |
| 4 | mesh.circle | GeometryNodeMeshCircle | Mesh/Primitives |
| 5 | mesh.grid | GeometryNodeMeshGrid | Mesh/Primitives |
| 6 | mesh.line | GeometryNodeMeshLine | Mesh/Primitives |
| 7 | mesh.uvsphere | GeometryNodeMeshUVSphere | Mesh/Primitives |
| 8 | curve.line | GeometryNodeCurvePrimitiveLine | Curve/Primitives |
| 9 | curve.circle | GeometryNodeCurvePrimitiveCircle | Curve/Primitives |
| 10 | curve.quad | GeometryNodeCurvePrimitiveQuadrilateral | Curve/Primitives |
| 11 | revolve (= curve to mesh around an axis) | GeometryNodeCurveToMesh | Curve/Operations |
| 12 | wire (= curve + radius to mesh) | GeometryNodeCurveToMesh + SetCurveRadius | Curve/Operations |
| 13 | resample | GeometryNodeResampleCurve | Curve/Operations |
| 14 | trim | GeometryNodeTrimCurve | Curve/Operations |
| 15 | loft/stations | GeometryNodeFillCurve | Curve/Operations |
| 16 | boolean | GeometryNodeMeshBoolean | Mesh/Operations |
| 17 | hole (= boolean DIFFERENCE with a cylinder on a frame) | GeometryNodeMeshBoolean + GeometryNodeMeshCylinder | Mesh/Operations |
| 18 | extrude | GeometryNodeExtrudeMesh | Mesh/Operations |
| 19 | bevel/chamfer/fillet | GeometryNodeMeshBevel | Mesh/Operations |
| 20 | subdivide | GeometryNodeSubdivideMesh | Mesh/Operations |
| 21 | scale_elements | GeometryNodeScaleElements | Mesh/Operations |
| 22 | triangulate | GeometryNodeTriangulate | Mesh/Operations |
| 23 | merge_by_distance | GeometryNodeMergeByDistance | Mesh/Operations |
| 24 | delete | GeometryNodeDeleteGeometry | Mesh/Operations |
| 25 | separate | GeometryNodeSeparateGeometry | Geometry |
| 26 | join | GeometryNodeJoinGeometry | Geometry |
| 27 | to_instance | GeometryNodeGeometryToInstance | Geometry |
| 28 | transform | GeometryNodeTransform | Geometry |
| 29 | bounds | GeometryNodeBoundBox | Geometry |
| 30 | hull | GeometryNodeConvexHull | Geometry |
| 31 | realize | GeometryNodeRealizeInstances | Instances |
| 32 | instance_on_points | GeometryNodeInstanceOnPoints | Instances |
| 33 | translate_instances | GeometryNodeTranslateInstances | Instances |
| 34 | rotate_instances | GeometryNodeRotateInstances | Instances |
| 35 | scale_instances | GeometryNodeScaleInstances | Instances |
| 36 | instance_bounds | GeometryNodeInputInstanceBounds | Instances/Read |
| 37 | points | GeometryNodePoints | Point |
| 38 | points_to_vertices | GeometryNodePointsToVertices | Point |
| 39 | distribute_on_faces | GeometryNodeDistributePointsOnFaces | Point |
| 40 | set_position | GeometryNodeSetPosition | Mesh/Write |
| 41 | set_material | GeometryNodeSetMaterial | Material |
| 42 | store_named_attribute | GeometryNodeStoreNamedAttribute | Attribute |
| 43 | capture_attribute | GeometryNodeCaptureAttribute | Attribute |
| 44 | attribute_statistic | GeometryNodeAttributeStatistic | Attribute |
| 45 | domain_size | GeometryNodeAttributeDomainSize | Attribute |
| 46 | transfer_attributes | GeometryNodeTransferAttributes | Attribute |
| 47 | viewer | GeometryNodeViewer | Output |
| 48 | warning | GeometryNodeWarning | Output |
| 49 | switch | GeometryNodeSwitch | Utilities |
| 50 | menu_switch | GeometryNodeMenuSwitch | Utilities |
| 51 | duplicate_elements | GeometryNodeDuplicateElements | Curve/Operations |
| 52 | combine_xyz / separate_xyz / vector_rotate / math | ShaderNodeCombineXYZ, ShaderNodeSeparateXYZ, ShaderNodeVectorRotate, ShaderNodeMath | Utilities/Vector & Math |
| 53 | constant inputs | FunctionNodeInputVector, FunctionNodeInputInt, FunctionNodeInputBool | Input/Constant |
| 54 | read fields | GeometryNodeInputPosition, GeometryNodeInputNormal, GeometryNodeInputIndex, GeometryNodeInputID | Input/Read |
| 55 | white_noise / noise | ShaderNodeTexWhiteNoise, ShaderNodeTexNoise | Texture |
| 56 | string_to_curves (engraving) | GeometryNodeStringToCurves | Text |
| 57 | zones (4) | GeometryNodeSimulationInput/Output, GeometryNodeRepeatInput/Output, GeometryNodeForeachGeometryElementInput/Output, GeometryNodeClosureInput/Output | Zones |

Count of distinct node identifiers in the table: 67 (57 rows; several rows pair two identifiers, and
zone pairs share prefixes); the 40 mechanically load-bearing ones (rows
1-40 plus zones) are the GNL kernel's direct compilation targets; everything else is reachable but
not promised. GNL programs never name any of them: verbs do (Dependency Inversion, section 2).

---

## 2. THE GRAMMAR (EBNF) and the SOLID mapping

Source: [S3D] docs/guidelines.md eight rules and the informative-error convention; [LESS] section 3A
(the verb list); SOLID literature cited per principle.

### Value types

```
Frame   : {origin: Vec3, normal: Vec3, up: Vec3}          -- pure data, no geometry, no cost
Part    : solid prototype ABOUT ITS ORIGIN, immutable     -- built once, placed many times
Field<T>: per-element function over a named domain        -- never a stored constant
Instance: Part x Frame list                               -- what instance_on_points emits
Joint   : {name, kind: revolute|prismatic|ball, axis, range, follows?}  -- reads ONE Frame on BOTH parts
Scene   : tree of Frames                                  -- checkable before geometry exists
Proof   : obligations + source table                      -- section 3
```

### EBNF

```
program      = { import | decl | part_def | scene_def } ;
decl         = number_decl | frame_decl | proto_decl ;
number_decl  = "let" IDENT ":" unit "=" literal "src" source_kind "(" citation ")" ";" ;
frame_decl   = "frame" IDENT ( "at" expr | "on" IDENT "local" vec3 ) ( "normal" axis )? ";" ;
part_def     = "part" IDENT "(" params? ")" "{" { shape_stmt } "}" ;
shape_stmt   = verb_call | boolean_stmt | pattern_stmt | dress_stmt ;
verb_call    = verb_name "(" arg_list ")" ;                -- revolve, wire, shell, hole, loft, ...
boolean_stmt = expr ( "+" expr | "-" expr ) ";" ;          -- fuse / cut, both by frames
pattern_stmt = at "(" IDENT "on" placement ")" ";" ;
placement    = frame_ref | face_ref | bbox_ref | ring_call | grid_call | along_call ;
dress_stmt   = "material" "(" preset "," color ")" ";" ;   -- once, on the prototype (rule 7, [S3D])
scene_def    = "scene" IDENT "{" frame_block part_block joint_block proof_block "}" ;
joint_def    = IDENT ":" kind "at" frame_ref "reads" part_ref "." bore_ref
               "and" part_ref "." pin_ref "axis" axis "range" range
               ( "follows" IDENT )? ";" ;
proof_block  = "proof" "{" contact_list clash_bound sources census "}" ;
source_kind  = "MEASURED" | "DERIVED" | "OWNER" ;
```

### Move semantics

- `at(part, on=frame)` MOVES the prototype: after the call `part` is consumed; the compiler rejects
  any later use. Reuse is explicit: `copy(part)`. This is Rust's affine ownership over geometry
  values; it makes "place each part once, in its parent's frame" (rule 4, [S3D]) a type fact.
- A Part function receives no world coordinates and may not call `at`: it builds about its own
  origin and returns a Part. Placement happens only in the head, only by Frame. Violations are
  compile errors ("no raw world coordinates in a part function: place in the head with a frame").
- No null, no partial values: every constructor is total.

### Errors name the fix

Every error is `Result<T, Fix>` - the error string carries the remedy, after [S3D]'s convention
("'fork' is a group, not a solid: give its parts, or join them into one first"). Examples fixed by
the grammar: a clearance passed to a joint is a type error reading "a Joint is a pin through a
bore on one frame: give the bore, not a gap; if the parts do not touch, move them with a frame".

### SOLID as language rules

- Single Responsibility - one verb, one operation; a part function returns one Part about one
  origin (rule 2, [S3D]). Enforced: a verb may emit exactly one node type (the verb table, section
  1). R. C. Martin, "Design Principles and Design Patterns", 2000, on SRP: one reason to change.
- Open/Closed - new parts are new VALUES, never new kernel code; the verb table is closed, the part
  vocabulary open. B. Meyer, Object-Oriented Software Construction, 1988 (OCP as originally stated);
  enforced by: `part` definitions cannot call node constructors, only verbs.
- Liskov - any Part wherever a Part is expected: frames (`face`, `bbox`, `local`) are readable on
  EVERY Part; a Part that cannot report its faces does not typecheck. B. Liskov and J. Wing, "A
  Behavioral Notion of Subtyping", ACM TOPLAS 16(6), 1994.
- Interface Segregation - the protocols Frame, Solid, Field, Instance, Joint are separate; a
  placement function takes a Frame, never a whole Part. Martin 2000 (ISP).
- Dependency Inversion - programs depend on verbs, never on node identifiers; the compiler binds
  verbs to [BLEN] identifiers in one table. Martin 2000 (DIP). This is what survives Blender
  version churn (the add-menu file above is the binding point).

Determinism: same program + same spec file fingerprint => same tree and same golden fingerprint
(faces, bounds, exact census per state) - the cache-key discipline already in wheel_unit.py
(SPEC_SHA1 into the top group's cache key, [MEAS] wheel_unit.py lines 44-45) becomes a language rule.

---

## 3. AUTOPROVABLE: the Proof block

Source: [PROOF] (census, float_probe.py, verdict classes); brief R3; [S3D] rule 8.

Every program carries:

```
proof {
  contacts : { swing_a : pin_through_bore(f_pin, hub.lug_bore, stage_a.eye_bore),
               swing_b : pin_through_bore(f_ab,  stage_a.eye_bore, stage_b.eye_bore),
               swing_c : pin_through_bore(f_bc,  stage_b.clevis_bore, stage_c.eye_bore),
               stroke  : telescopes(f_bc, stage_c.rod, stage_b.sleeve, never_leaves),
               pad_pitch : pin_through_bore(f_fork, stage_c.fork_bore, pad.block_bore),
               pad_bolts : flange(pad.step_face, block.outer_face, pattern=grid(2,2)) }
  clash    : placement = frames_on_faces only ;   // no raw coordinates anywhere
  bounds   : { tread_outer_face == r_pad, hub_axis_height == 0 }
  sources  : { r_pad: MEASURED(f0013), pitch: MEASURED(f0085), profile: OWNER(20 Dec lathe), ... }
  census   : exact() == 0 ; floats() == undeclared(0) ;
}
```

How the compiler discharges each obligation by construction:

1. CONTACT. A `joint` declaration names ONE frame and reads it on BOTH parts (`reads a.bore and
   b.pin`). Both parts are cut/placed from the same Frame value, so the pin centre = the bore
   centre by construction; contact is a definition, not a measured outcome. A declared gap between
   a pin and its bore does not typecheck ("a Joint is contact: give a clearance only as a
   `telescopes ... never_leaves` sleeve fit"). This is the direct fix for the measured failure in
   [PROOF]/brief evidence: verbs slice 1 shipped joints carrying 2 mm clearances (stage B 2.0 mm off
   A, C 1.98 mm off the pad) because contact was not a guarantee.
2. CLASH FREEDOM. The grammar admits only frame placements (`on=` face/bbox/local/ring/grid); a
   Part function cannot see world coordinates at all. Parts land where their parents' faces are, so
   rest-state clash is a type error, and `placement = frames_on_faces` is checkable by reading the
   program, before any build.
3. BOUNDS. The shell: the compiler folds every Part's stamped extent through its frame chain and
   compares the outermost claimed bound (`tread_outer_face == r_pad`) against the computed bound;
   mismatch is refused.
4. NUMBERS WITH SOURCE. Every `let` needs `src MEASURED|DERIVED|OWNER(citation)`; a number without
   a source builds as `PROVISIONAL` and is drawn magenta ([PROOF] stage 2: "built provisional in
   magenta, or ask the owner").

The proof compiles to three deterministic checks the harness already runs ([PROOF] stage 5,
analyze_mesh): the exact clash census (pairwise, with sector), the true floating probe
(float_probe.py, BVH per part - the gap to the nearest undeclared neighbour), and bounds; plus the
frame-level checks of section 4 run before geometry. The gate: build once, exact == 0, undeclared
floats == 0, first time.

---

## 4. THE HIERARCHY AS DATA, WITHOUT OBJECTS

Source: brief R4; [BAKU] SKILL.md (the scene plan as data: "Keep the script as source"; Psychoscript
modules under --module_paths); [BLEN] instancing (GeometryNodeInstanceOnPoints,
GeometryNodeGeometryToInstance, GeometryNodeInputInstanceBounds; nested instances = a geometry
component inside a geometry component, per the GN framework overview via zread).

A Scene value is a tree of Frames:

```
scene Wheel {
  frame root  at (0,0,0) normal +Z ;
  frame hub   on root local (0,0,0) normal +Z ;
  frame pin   on hub  local (0.52,0,0) normal +Z ;
  frame ab    on pin  local (0,0,0.14) normal +Z ;
  ...
  parts  { hub: 1, stage_a: 1, ... }
  joints { swing_a at pin, ... }
}
```

Checks BEFORE geometry exists, all on matrices: frame-to-frame clearance (min distance between any
two frames' claimed extents), reach (chain length vs joint ranges: the rod must reach the block for
all Stroke in [0, 0.15]), bounds. These are pure linear algebra on the declared tree; the compiler
runs them in milliseconds. Only if the tree checks does ONE verb instantiate it: every leaf Frame x
Part pair becomes one instance via `instance_on_points` (the frame's loc/rot/scale become per-point
instance attributes: Position carries loc, the Rotation field carries rot, Scale carries scale;
parentage = nested instances via `GeometryNodeGeometryToInstance`, so a child moving inside its
parent's instance is one transform [BLEN]).

Mapping onto Blender's own structures: the Frame tree compiles 1:1 onto the object parentage
(ID hierarchy: parent_inverse matrices) when a scene needs real objects, and onto GN instance
attributes when it needs ONE object/ONE modifier (the proven configuration, [PROOF]: station
7,436 faces, 5 rig inputs, exact 0). Mapping onto Baku's plan-as-data ([BAKU]): the scene block IS
Baku's JSON plan (loc/rot/scale/parent per node) plus typing; the one `script.run` per round maps
to GNL's one `build(scene)` per round; "numbers before eyes" ([BAKU]: overlaps --exact,
spatial.clearance, render.frame stats, camera.project before Cycles) maps to the proof compiling to
those same ops (section 7).

---

## 5. TOKEN EFFICIENCY: metric and measured baseline

Metric: program tokens per part (a "part" = one distinct prototype); plus reference tokens
(API surface the model must hold) and model calls per build. Tokenizer: tiktoken unavailable in this
environment - chars/3.5 per the brief's fallback, with identifier and numeric-literal counts as the
honest cross-check ([MEAS]; scripts: the three files measured verbatim on disk today).

| Program | Lines | Est. tokens | Identifiers | Numeric literals | Parts | Tokens/part |
|---|---|---|---|---|---|---|
| wheel_unit.py (nodekit graph API) | 411 | 8,294 | 2,959 | 743 | 7 (hub, A, B, C, block+pad, stag, unit) | ~1,185 |
| wheel_unit_v.py (verbs slice 1) | 256 | 4,844 | 1,731 | 681 | 6 | ~807 |
| sand3d rover_station.py | 136 total (station() body: 57) | 2,704 | 1,164 | 278 | 8 | ~338 |

Per part function ([MEAS], ids + numbers are the library-fight signature):

| Function | Lines | Tokens | Ids | Nums |
|---|---|---|---|---|
| rover_station lug | 8 | 131 | 55 | 16 |
| rover_station pin | 9 | 128 | 69 | 9 |
| rover_station rod | 8 | 132 | 71 | 10 |
| rover_station station() (head) | 57 | 1,351 | 549 | 173 |
| wheel_unit_v hub_part | 35 | 822 | 279 | 137 |
| wheel_unit_v pad_part | 31 | 640 | 216 | 129 |
| wheel_unit_v stage_b_part | 24 | 498 | 173 | 97 |
| wheel_unit_v head | 23 | 479 | 169 | 21 |

Observations that set the targets:

- The jump 8,294 -> 4,844 -> 2,704 tokens for the same station is the verb layer paying for itself;
  Sand3D still wins 1.8x on the head because its helper `pin`/`eye`/`rod` are language verbs
  (wheel_unit_v re-derives each pin by hand: three `_rcyl` calls per pin, ~30 tokens each).
- wheel_unit_v's `head` costs 479 tokens against rover_station's 1,351, but 169 identifiers for 5
  joints shows Python ceremony (imports, `g.node(...)` remnants in part bodies) that GNL deletes.
- TARGETS, argued FOR: station <= 100 lines / <= 1.2k tokens - reachable (Sand3D measures 2,704
  total incl. export harness; a GNL station without that harness projects ~1,100-1,400, section 6);
  reference <= 12k tokens - arguable from [S3D]'s ~11.6k one-line-per-signature reference plus the
  eight rules + one worked example; <= 4 model calls per build - supported by [PROOF]'s stage table
  (plan, fix, look, record) which measured today's children at 47-76 API calls.

---

## 6. THE STATION IN GNL (text) with its proof trace

Sources: [SPEC] rover_spec.json (all provenance strings); [PROOF] queue read (frames De230sFz9y_/
f0085 stages A/B/C at r 0.45-0.60 / 0.60-1.28 / 1.28-1.80 m); the joints law [SPEC]
("every connection is a pin joint with visible pin heads... nothing embedded").

```
// wheel_station.gnl  -- one rover wheel station (unit of the 4.5 m wheel)
use gnl::{Frame, Part, Joint, Scene, Proof, verbs::*};

src let pitch   = 17.142857 deg : MEASURED("f0085: pad ring 520 px, ~21 pads");
src let r_wheel = 2.25 m        : MEASURED("f0013: Hough 174.8/70 px, ratio 2.5");
src let r_pin   = 0.52 m        : DERIVED("hub flange ratio 0.23 x D; hub pin at r 0.52");
src let pitch_r = 1.28 m        : MEASURED("De230sFz9y_/f0085: stage C starts 0.57 R");
src let r_fork  = 1.80 m        : MEASURED("f0085 queue: fork pin 0.80 R");
src let r_tread = r_wheel       : DERIVED("outer row step face = wheel radius");
src let lathe   = [(0,300),(70,300),(320,150),(360,150),(430,60),(580,60),
                   (580,-240),(500,-300),(0,-300)] mm : OWNER("12:55 slanted lathe");

part hub() {                          // about its own origin, axis = +Z, never placed here
  revolve(lathe) + chamfer(by_name: all_band_edges, 0.02)
  + bolts(ring(36, 0.34), hex_bolt_m50)          // MEASURED: "bolt ring 36 heads r 0.32..0.36"
  + lugs(ring(3, r_pin, start=-pitch, angle=2*pitch), cast_lug(taper 0.20->0.12))
  + roots(ring(2, 0.55, start=-pitch/2, angle=pitch), pink_root)
}
part stage_a() { eye(r=0.09, bore=pin_bore) + stem + prongs + pin(0.04, l=0.22, heads=2) }
part stage_b() { eye(r=0.07, bore=pin_bore) + rod(r=0.07) + boot(pink, ribs=7)
                + sleeve(r=0.085) + clevis(slotted, bore=pin_bore) + pin(0.04, l=0.22) }
part stage_c() { rod(r=0.055, silver) + fork(cheeks=2, bore=pin_bore) + pin(0.05, l=0.45) }
part block()  { carrier(0.30,0.30,0.18, chamfer 0.02) + boss + bolts(grid(2,2)) }
part pad()    { tread(0.65,0.28,0.27, step 0.06, weave) + screws(grid(2,2), countersunk) }

scene Station {
  frames {
    f_hub  at (0,0,0) normal +Z ;                          // the lathe axis = the wheel axis
    f_pin  on f_hub local (r_pin, 0, 0) normal +Z ;        // the hub pin
    f_ab   on f_pin local (0,0,0.14)  normal +Z ;          // stage A length
    f_bc   on f_ab  local (0,0,0.62)  normal +Z ;          // stage B length (pin r 1.28)
    f_fork on f_bc  local (0,0,0.52)  normal +Z ;          // fork pin (r 1.80)
    f_stag on f_hub local (0, ROW_DX, 1.18) rot +pitch/2 ; // inner row, half a pitch
  }
  place {
    hub      at f_hub ;
    stage_a  at f_pin ;          // its eye bore is CUT at f_pin in its own frame
    stage_b  at f_ab  ;          // eye bore cut at f_ab
    stage_c  at f_bc  ;          // rod from f_bc, fork bore cut at f_fork
    block    at f_fork ;         // its bore is the same frame
    pad      at face(block, "+Z", gap = 0.0005) ;   // bolted: the 0.5 mm seat is a FACE fit
    stag     at f_stag ; mirror(stag) on mirror_of(f_stag) ;
  }
  joints {
    swing_a  : revolute at f_pin  reads hub.lug_bore     and stage_a.eye_bore   axis +X range -8..8 deg ;
    swing_b  : revolute at f_ab   reads stage_a.eye_bore and stage_b.eye_bore   axis +X range -8..8 deg follows swing_a ;
    swing_c  : revolute at f_bc   reads stage_b.clevis   and stage_c.eye_bore   axis +X range -8..8 deg follows swing_b ;
    stroke   : prismatic at f_bc  reads stage_b.sleeve   and stage_c.rod        axis +Z range 0..0.15 m
               fit telescopes(never_leaves) follows swing_c ;
    pad_pitch: revolute at f_fork reads stage_c.fork     and block.bore         axis +X range -15..15 deg follows stroke ;
  }
  proof {
    contacts : swing_a, swing_b, swing_c, pad_pitch = pin_through_bore ;   // contact by definition
               stroke = telescopes(never_leaves) ;                         // the sleeve fit
               pad = flange(grid(2,2)) ;
    clash    : placements all frames_on_faces -> census exact() == 0 at rest ;
    floats   : undeclared == 0 ;   // pad's 0.5 mm seat is DECLARED, so the probe passes it
    bounds   : tread_outer_face == r_tread (2.25 m +- 1 mm) ; hub_cap at +0.312 m ;
    sources  : table above; unknowns: pink_cyl_count, wheel_tilt -> PROVISIONAL magenta ;
  }
}
```

Proof trace (which Frame each joint reads on both sides, and the source of every number):

- swing_a: f_pin read on hub (the lug's bore is cut at f_pin => bore centre = f_pin) and on
  stage_a (eye bore cut at f_pin). Touching by definition. pitch = MEASURED f0085; r_pin = DERIVED.
- swing_b: f_ab on stage_a / stage_b. A-B pin = same frame. 0.14 m = MEASURED stage-A length
  (queue read 0.45-0.60 m hub-to-clevis).
- swing_c: f_bc on stage_b clevis / stage_c eye. 0.62 m = DERIVED from the queue read (1.28-0.66).
- stroke: f_bc read on sleeve and rod; the rod's rest length 0.52 m is DERIVED (r_fork - r_bc);
  never_leaves means the compiler checks rod min length > sleeve depth for Stroke in [0, 0.15].
- pad_pitch: f_fork on stage_c fork / block bore. 1.80 m = MEASURED (queue 0.80 R).
- pad: face(block,"+Z") with a declared 0.5 mm seat (wheel_unit.py's PAD_GAP, [MEAS] line 68) -
  declared floats are not failures ([PROOF] verdict class is "undeclared floating").
- Sources flagged provisional in [SPEC] open_issues: pink cylinder count, wheel tilt joint -> built
  magenta, listed in the proof.

Estimated tokens of the GNL program above ([MEAS] chars/3.5: 3,969 chars, 457 identifiers, 113
numeric literals): ~1,134 tokens; with the section-2
rules header reused from the shared reference, the station text itself sits under the 1.2k target
while carrying MORE than wheel_unit_v does (proof block included). Target <= 100 lines: the program
is ~70 lines. Argued: plausible on first implementation; the risk is the part bodies' shape verbs
(revolve/chamfer-by-name), which today need the wheel_unit.py fallback machinery.

---

## 7. WHAT TO PORT FROM BAKU

Source: [BAKU] SKILL.md (ops and the rollback model); brief R6.

1. Verification ops become verbs (names kept, so the LLM's Baku knowledge transfers):
   - `overlaps(objects, exact)` -> `proof.census` (the exact clash census; [BAKU]: "numbers before
     eyes", scene.overlaps exact:true before Cycles).
   - `spatial.clearance(a, b)` -> `proof.floats` (gap in mm, state, world points; --near-gap-mm 5
     linting of hovering props = the undeclared-floating rule).
   - `camera.project(objects, exact, occlusion)` -> `proof.frame_project` (visibility/crop without
     rendering; used by the verdict sheet).
   - `render.frame` stats / `image.stats --luma-above` -> `proof.render_stats` (blank/misplaced
     detection without a model).
   - `scene.lint` with `--baseline`/`--allowlist` -> the golden-fingerprint diff: findings exit 0 by
     default, gates are explicit - exactly the "gate on data, not on a model's word" law.
2. The one-round-with-rollback execution model ([BAKU]: "scripts roll back by default", "stop on
   the first failure", snapshot.save/restore): GNL builds are transactional - the tree is generated,
   the census + float probe run on the RESULT, and any gate failure rolls the scene back to the
   snapshot before the fix round. The build never half-lands; the verdict table ([PROOF] stage 5
   verdict classes) is the only thing the model sees.

---

## 8. SLICE PLAN (ordered, each with acceptance numbers)

Source: [PROOF] day plan and gate; [LESS] section 4 acceptance; brief deliverable.

- S1 THE PROOF BY CONSTRUCTION (first slice; makes today's station pass the floating gate).
  Rewrite wheel_unit_v's head in GNL: joints read ONE frame on both parts (pins through bores at
  f_pin/f_ab/f_bc/f_fork), pad seated by face(block,"+Z") with the declared 0.5 mm fit, rod
  telescoping with never_leaves, the lug/stage/block bores cut by `hole(bore, on=joint_frame)`.
  Acceptance: float_probe = 0 undeclared (today: stage B 2.0 mm off A, C 1.98 mm off the pad,
  13 floating parts); census exact == 0 first round; build <= 2.2 min (slice-1 measured time).
- S2 VERB CLOSURE: pin(), eye(), rod(), sleeve(), flange bolts from section 5's per-function data
  (each pin today costs ~90 tokens of _rcyl calls -> one verb call <= 15 tokens). Acceptance:
  station head <= 1.2k tokens, <= 15 numbers per part (hard stop 40, [S3D] rule 3), same golden
  fingerprint as S1.
- S3 THE API REFERENCE + RULES: one line per signature, ~11.6k-token scale ([S3D]), the eight rules
  adapted, the station as the worked example. Acceptance: a fresh program written from the reference
  alone builds in one round with exact == 0.
- S4 THE SCENE-AS-DATA CHECKER: frame tree checks (clearance, reach, bounds) before build;
  one-verb instantiation. Acceptance: the checker rejects a deliberately moved bore before any
  geometry; build unchanged otherwise.
- S5 ARRAY: the station x ring(21, r=0) x rows(5) as one object ([SPEC]: 105 pads, stagger
  half-pitch, StrokeMid differential). Acceptance: the same program with one ring + one grid call,
  one object, exact 0 actuated, <= 5 min.
- S6 GOLDEN TESTS + THE LOOP: rollback build rounds, verdict-table-only loop, <= 4 model calls.
  Acceptance: three demos (flange, scissor lift, wheel) <= 5 min each, exact 0, zero undeclared
  floating - the day-3 gate of [PROOF]; failing that, ship the floor.

---

## Open questions (carried, not resolved here)

1. Does a GNL `revolve`+`chamfer(by_name)` cover the owner's multi-slant hub lathe, or does slice 1
   need wheel_unit.py's convex-hull fallback behind a verb?
2. Tokenizer honesty: chars/3.5 vs a real tokenizer - rerun the table when tiktoken installs.
3. Whether `hole(bore, on=joint_frame)` can cut both mating parts from one verb call
   (the `fasten(a, b, pattern)` of [PROOF] layer 2) without double-boolean artifacts.
4. Frame attributes for follows-chains: does cumulative SwingA+B+C stay exact under nested
   instances, or does the compiler need to realize the chain (the unroll limit already measured on
   Repeat zones)?
5. Provisional-magenta rendering: which field carries "provisional" to the viewport material.
