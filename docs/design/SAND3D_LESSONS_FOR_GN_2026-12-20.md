# Why Sand3D is faster and easier, and what the Geometry Nodes side of the Blender agent must copy

Owner, 20 Dec 2026 (verbatim): "I gave you the task so that you can study why making this in Sand three D is faster and easier and implement that in the blender agent. Specifically for the geometry nodes."
Measured the same day: the wheel station in Sand3D = ~100 lines, 0.6 s build, ~5 min cycle; in our GN make programs = 25 min cycles of build/clash/probe loops (car_wheel2.py 358 lines, wheel_unit v1 290 lines).

## 1. The reasons, from Sand3D's own source (docs/guidelines.md, "Eight rules", drawn from a review of 1,089 generated programs)
1. THE HEAD IS THE TABLE OF CONTENTS. The first function is named after the object, builds no geometry: one line per part, placed; runners call it first.
2. ONE FUNCTION PER DISTINCT PART, built about its own origin, returns one object. join = fused for good (one solid, one material); group = moving together (each keeps mesh and material); joint = moving against each other.
3. NAME EACH DIMENSION ONCE, DERIVE THE REST. Target 15 numbers per part, ceiling 40; clean programs median 15, programs that fought the library 53. 31 % of programs declared a dimension they never read. No `if x == 28`, no unexplained fractions.
4. PLACE EACH PART ONCE, IN ITS PARENT'S FRAME. Frames carry the relation: `on=ob.face("+Z")`, `bbox`, `local`. Every solid starts at z=0 centred in x,y. The fault: a part built at its world position then shifted back (every coordinate written in the world, then undone).
5. REPEAT WITH FRAMES, MIRROR WITH A COPY. Copies go through `on=grid(...)|ring(...)|along(...)`; the mirror is `transform(copy(x), mirror="x")`. Never cos and sin in a loop.
6. SAY EACH SHAPE WITH THE VERB THAT NAMES IT. revolve(profile), shell(ob, t, open), hole(ob, d, on), wire(path, d, fillet), loft(station...), body(plan, top, bottom), stroke(path, t). bpy/bmesh forbidden for the writer; a missing verb is an issue, not a workaround.
7. DRESS ONCE, BEFORE REPEATING. material on the prototype, once; on a group it reaches every part without its own.
8. ONE FRAME PER JOINT. `f = local(parent, x, y, z)`; the same f goes to `at(child, on=f)` and `joint(name, child, f, kind, axis, range, follows)`. Joints live in the head. Build at rest. The axis sign decides the opening direction (8 of 23 drafts fixed by a sign alone). What does not move has no joint.

Plus the engineering around the rules: informative errors that name the fix ("'fork' is a group, not a solid: give its parts, or join them into one first"); determinism + golden tests; a prompt-sized API reference (one line per signature, ~11.6k tokens); worked examples; millimetres.

## 2. What our GN side lacks (the measured causes of the 25-minute loops)
- No frame system: children hand-compose world transforms (rule 4 fault is our normal mode).
- No repetition frames: children loop with cos/sin and per-row numbers (rule 5).
- No shape verbs: no revolve/shell/hole/wire/loft/stroke; children assemble hulls of boxes (rule 6) -> the "boxes and cylinders" look the owner rejects.
- Joints are hand-derived chain math (AimLink from P0 toward targets rotated by Swing...): no `joint(name, child, frame, kind, axis, range, follows)` that compiles the chain (rule 8).
- No dimension discipline: 100+ literals per program, derived values re-typed (rule 3).
- The clash gate is used as a search loop instead of passing by construction: fits come from frames, not from iteration.
- No one-line-per-signature API reference, no eight rules, no golden fingerprints for the make programs.

## 3. The implementation (nodekit + make plugin), in order
A. nodekit/verbs.py, the verb layer with field semantics (every verb also works per point):
   Frame(origin, normal, up); face(proto, "+X") / bbox(proto, "+Z") / local(parent, x, y, z) -> pure matrices;
   ring(n, r, start, angle), grid(nx, ny, px, py), along(path, n) -> frame lists -> Instance on Points;
   at(proto, on=frame|list, x, y, z); copy + mirror; hole(proto, d, on); shell(proto, t, open);
   solids at prototype build: revolve(profile, n), wire(path, d), loft(stations), chamfer/fillet BY NAME ('top', 'bottom', 'side', '+X', edges a hole created) on the prototype mesh;
   joint(name, child, frame, kind, axis, range, follows) -> compiles the rig: modifier inputs per joint with the range as soft limits, cumulative follows, the child instances transformed by the composed chain (on top of rig.py's AimLink/StretchLink);
   assembly(name, *parts) -> ONE object, ONE modifier, part names as attributes; material(kind, color) presets.
B. Program shape: templates rewritten to the eight rules; the wheel station is the worked example (head + part functions, <= 15 numbers per part).
C. Reference: nodekit API one line per signature (prompt-sized) + the eight rules adapted to GN + the station example + golden fingerprints (faces, bounds, exact per state).
D. Make plugin: inputs generated from the joint list; the exact census stays as the gate that must pass FIRST TIME.

## 4. Acceptance
The station program in verbs.py: <= 120 lines, <= 15 numbers per part, builds in one make round with exact = [] and all five joints live; the 21 x 5 array = the same program with one `ring` + one `grid` call, one object.
