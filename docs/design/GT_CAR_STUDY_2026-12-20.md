# GT car from scratch: what the 3,809-line script does, and what we take

Research deliverable, 20 Dec 2026. Source: github.com/satyam-fp/gt-car-from-scratch
(retrieved via gh CLI / shallow clone; zread returned "repo not found"). Read-only:
no Blender run, no ports touched. All line numbers below are `kit/tools/gtcar.py`
unless another file is named. Tavily calls: 0.

---

## 1. WHAT IT IS

Repo facts (gh api, repos/.../git/trees):

- One purpose, described in its own README L3-5: "how Claude built the Tachyon
  racing game's GT race car with a script and no downloaded model". Created
  2026-11-27; default branch `main`; languages Python (5,231,653 B) and Shell
  (41,187 B). Description: "How Claude built a GT race car from scratch in
  3,809 lines of Blender Python: the script, every commit, the prompts and the
  judges' verdicts".
- Languages and line counts (measured on the clone): the car is ONE script,
  `kit/tools/gtcar.py`, 3,809 lines / 194,336 B (identical to the last commit
  snapshot `history/gtcar-by-commit/35_12d5494.py`). Around it: `kit/tools/
  props.py` (3,004 lines, builds the driver from CC0 Human Base Meshes),
  `compress.py` (380), `keep.py` (220), `sky.py` (127), `kit/build.sh` (16).
  First-pass blocks in `scripts/first-pass/` (block_body.py 446, block_livery.py
  629, patch_*.py). kit/*.py total: 7,540 lines.
- The pack also archives the process, not only the code: 35 commit snapshots
  (`history/gtcar-by-commit/INDEX.txt`: 745 -> 3,809 lines over 3 days, 19-21
  Nov 2026), 15 versions with briefs (`history/versions/v1..v15/brief.md`),
  builder briefs (`prompts/helpers/`), judge briefs and verdicts
  (`prompts/judges/`, `judgements/SCORE-car-sections.md` 73 KB), and check
  renders for every stage (`pictures/01-first-pass-tries/a..h, t1..t5`).
- Engine: bpy directly + bmesh + numpy + mathutils (imports, L110-120). No
  add-ons, no helper library, no DSL: ten one-screen local helpers (L145-356)
  are the whole vocabulary. Blender's own operators are barely used; the script
  constructs bmesh geometry by hand and calls `bm.to_mesh`.
- How it is run (header L1-12, `kit/build.sh`): `Blender --background --python
  gtcar.py -- <out-dir> [--check ...] [--size|--grey|--steer|--bump ...]`.
  One headless process; `build.sh` wraps it with the sky HDR. README L9-12:
  about 35 s for the full build (glb + 8 liveries + check renders), and the
  2026-11-27 rebuild "reproduced the shipped gtcar.glb (3,129,024 bytes) ...
  byte for byte". The header (L12) says the glb export alone is "about five
  seconds". A per-step timer prints elapsed seconds (L136-140).
- What it produces: `gtcar.glb` (the car in three shapes A/B/C hanging from
  empties, header L20-27), `gtcar_shadow.glb` (hull + 4 discs, ~3,600 tris,
  header L19, `shadow_hull` L3657), 8 livery JPEGs painted at 4096^2 in numpy,
  and `--check` renders from 11 game cameras (`shoot` L3570, `stage` L3501).
- Execution model: ONE Python process, fully procedural, deterministic (the
  byte-identical rebuild is the proof). No scene inspection, no search loop,
  no LLM at run time. The livery lettering uses Blender's font renderer once,
  to masks (L2656, `render_masks`), then everything is numpy arithmetic.

## 2. HOW THE CAR IS DECOMPOSED

The body: a control cage, not a primitive (header L82-91 states it: "the body
is a control cage lofted from cross-sections (14 points a side, one section per
station along the car, the wheel arches part of the grid, a shut line three
sections close together) under a subdivision surface. Openings are cage cells
pushed in").

- Shape knowledge lives in 11 smooth curves (L361-377): W (plan width), ZS
  (shoulder), ZV (valley), XV (valley x), ZCF (bonnet), ZCR (roof), XR (rear
  width), ZF (floor), D4/D5/D6 (door cut-in). Each is `curve(keys, soft)`
  (L163-175): np.interp through hand-picked keys, then a Hanning-window
  convolution for smoothness -- a function, sampled anywhere.
- ~34 stations along y (`stations()` L398-410): fixed y positions plus 9
  stations per wheel arch at THETAS 12..168 deg (L157), plus a groove triplet
  (three stations 9 mm apart, middle inset) per shut line (L406-409).
- `section(y, arch, theta)` (L435-492): 14 points per half-section from floor
  middle to roof middle, with case branches (door zone, arch override, corner
  cut-away, nose, cowl step, deck crowning L484-491). `round_ends` (L495-505)
  rounds nose/tail in plan; the whole tail face is one function `tail_y(x, z)`
  (L512-523) that the last cage section, the face's own rows and every tail
  part are set by (header L32-36).
- `body_cage()` (L567-698): builds the quad grid n x 14 in bmesh, nose cap
  paired rows, tail face with its own 5 rows on tail_y (L595-607), then paints
  material indices per cell (CARBON underfloor, PAINT sides, DARK arches,
  GLASS screens, L618-643) and sets per-edge crease weights for crisp lines
  (L627-664). Mirrored across X with remove_doubles, normals made consistent
  by scoring side faces (`face_out` L554-564).
- `build_body()` (L700-722): SUBSURF modifier, levels 2, evaluated once via
  depsgraph `new_from_object`, then the modifier object is deleted -- the
  subdivided mesh IS the body.
- Real openings and shut lines: `recess()` pushes cage cells in with
  inset_region and sets creases (L532-551); `carve()` (L735-762) runs BOOLEAN
  DIFFERENCE, solver EXACT, material_mode TRANSFER with cutter meshes;
  `tail_cutters()` (L799-829) derives cutter ribbons from BVHTree ray hits
  onto the pre-cut body (`Surface` class L844: a ray-cast wrapper); shut-line
  grooves are swept ribbons along 30-53 ray hits (`groove_cutter` L777-796).
- Everything else is built from five tiny solid helpers (L276-356): `lathe`
  (revolve a (x,r) profile about the axle -- wheels, hub, discs, lamp bowls),
  `prism` (loft between two same-count polygons), `box`, `tube` (sweep a ring
  along a polyline -- pipes, cage bars), `plate`; plus `sheet` (thickened
  surface, L875), `slats` (L894), `aerofoil` (NACA-like section, L913),
  `lattice`, `stud`, `inset`/`dense`/`face` (L1193-1240).
- Wheels (L2190-2429): a hand-measured tyre section profile (`tyre_section`
  L2210-2245) revolved by `lathe` at 48 segments; rim barrel, machined lip,
  hub, 5 pairs of forked spokes (SPOKES=5, SPLAY 14 deg, L2197-2200) each one
  skinned prism; disc, caliper pads. Built TWICE (kind F/R), not four times;
  the right wheels are `mesh.copy().transform(Rotation pi about Z)` (L2399-2409);
  the four placements come from the WHEELS table (L149-150) via `link_copy`
  (L2410-2429). Speed stand-ins (TyreBlur, Streak1-3) are extra meshes the
  game cross-fades. Per-edge sharp angles marked by `calc_face_angle` (L2394-2396).
- Cabin/lamps (L2049, L1897): projector lamps built from the inside (fluted
  chrome bed via lattice, three projectors, light guide, lens), seats, harness,
  roll cage from `tube` along points, window net as modelled webbing.
- Placement: hard numbers everywhere, but RELATIVE to functions. Wheel nodes
  at literal (x, y) pairs (L149-150); tail parts at `tail_y(x,z)`; grooves at
  ray hits on the actual body; livery panels at metres-to-pixel projections
  (`to_px` L2461-2484). 91 module-level UPPER-case constants (measured) hold
  the design's numbers; the rest are in-function literals.
- Materials: one `material()` factory (L190-233) building Principled BSDF
  node trees by name; assignment is by material_index on bmesh faces / mesh
  polygons (body cage L618-643, lathe `mat=` args), 30+ named materials
  (header L58-63). The livery is NOT geometry: UVs are laid by projection per
  panel (`lay_uv` L2491, `box_uv` L2565) into one 4096 picture whose texels
  are painted in numpy from each texel's metre-position on the car
  (`body_positions` L2583, `paint_livery` L2846, `Canvas` L2748) -- decals,
  seams, roundels, pinstripes are all pixels.
- Repetition: wheels x4 by copy; spokes built once per wheel kind; louvre
  slats and lattice bars by loops; stud/fastener rings by looped `stud` calls.
  There is no instancing -- every copy is a real mesh.

Literal counts (AST count of numeric constants, measured):
- Whole script: 5,763 numeric literals. By family: tail 1,356; cabin/front
  lamps 1,070; livery painting 996; body cage/profiles 731; livery UV panels
  581; materials/stage/cameras 554; wheels 300; config (wheel tables, arches)
  133; main 38. So the MECHANICAL car (body+wheels+config) is ~1,164 numbers;
  most literals are tail/lamp dressing and the painted livery.
- For comparison, our station pack is ~1.1k tokens with numbers in a table;
  this script spends ~5.8k literals for a whole car -- the number budget of a
  full vehicle is roughly 30x one of our stations, mostly at the dressed ends.

## 3. WHY IT IS FAST

Structural reasons, each visible in the code:

1. Everything happens in one Python process: read_factory_settings(use_empty)
   (L3699), build, export, render, exit. No worker round-trips, no IPC, no
   per-part process startup, no prompt between parts.
2. No search loop: nothing is looked up or discovered. Every placement is an
   arithmetic fact already decided by the author (91 constants + in-function
   literals). The only "queries" are ray casts against the script's own body
   (Surface L844) -- deterministic, microseconds.
3. All geometry goes through Blender's fast mesh APIs: bmesh.new ->
   verts/faces.new -> bm.to_mesh (dozens of sites), foreach_set for smooth
   flags (L718), one SUBSURF evaluation, EXACT booleans, one depsgraph get.
   Blender's C mesh kernels do the heavy work; Python only states topology.
4. No per-part verification: no floating probe, no clash check, no census.
   The only check is optional pretty renders (`--check`). The gates we spend
   round-trips on do not exist here because nothing is required to hold --
   see section 4.
5. Measured evidence: README L9-12 (~35 s whole build incl. 8 livery renders
   at 4096 and ~11 check renders; glb ~5 s, header L12) and the byte-for-byte
   reproduction on rebuild -- deterministic output makes caching and timing
   honest. The INDEX.txt history shows the SLOW part was not building but
   deciding: 35 commits over 3 days to converge the shape.

## 4. THE ACCURACY QUESTION

- The shape is right by an external loop, not by the script: reference
  screenshots from GT7 / Forza / F1 24 were studied first and written down
  (`judgements/first-pass-notes.md`, GUIDE L66); each stage's renders were put
  beside references (`beside.sh`); a FRESH judge agent that did not build the
  piece answered in a fixed form ("told apart: yes|no", GUIDE L88-93);
  verdicts drove the next commit (`judgements/SCORE-car-sections.md`). The
  tail alone was rebuilt depth-first after "no as made" (GUIDE L125-129;
  INDEX commits 19-21). Three rules the judges forced are recorded at GUIDE
  L97-108. So: accuracy = reference images + a judge loop + taste, iterated
  35 times; nothing is measured in metres from the references.
- Nothing floats because nothing must: it is an artistic script; parts may
  and do intersect freely (lamps sunk into recesses, pipes through cut-outs,
  studs on faces). The only alignment discipline is self-referential: parts
  are set ON the body by `tail_y` (body stands 0.5-1.2 cm inside, header
  L36) and by ray hits, so they hug the surface the script itself built.
  Suspension, ground contact (WZ = TYRE_R = 0.3838, L148,151) and the game
  contract (wheel nodes, driver eye at (0, 0.93, 0.20), L56-57) are honoured
  because the game reads the same names -- a convention, not a gate.

## 5. THE MAPPING ONTO OUR ISA

Per our verb table (GN_LANGUAGE_SPEC_v0 section 1; ISA_NOTATION_v0 section 2):

| its technique | our verb | note |
| --- | --- | --- |
| `lathe` profile about an axle (L276) | rv | direct: (x,r) profile = our revolve profile |
| `prism` two polygons lofted (L308), `sheet`/`dense` (L875, L1210) | lf | loft: our verb covers it if sections can be arbitrary polygons |
| `tube` ring swept along a polyline (L333) | sw | sweep along a path with a constant section |
| `plate` outline extruded (L352) | at (extrude sense) / gd | thin solid from a 2D outline |
| `box` (L322) | bx | identical |
| wheel x4 via `link_copy` (L2410-2429) | at | placement into frames; ours adds one-object instancing, it copies meshes |
| material_index per face (L618-643), `material()` factory | mt | ours is per-part; theirs is per-face-region, richer |
| `Surface.ray` probes to seat parts (L824-828) | (proof sense) | this is a runtime anchor our ISA has no opcode for |
| render check views (L3800-3806) | .proof block | theirs: pictures for a judge; ours: numeric gates + verdict |

What it does that our ISA cannot express today (candidate gaps, section 6):

1. Free-form body panels from per-station section functions under SUBSURF
   (L700-722): no rv/lf variant takes "section = function of y, 14 points,
   creases, per-cell materials, then subdivide level 2".
2. Booleans with material transfer (carve L747-749, solver EXACT,
   material_mode TRANSFER): our hl (hole) has no "leave the inside this
   material" operand.
3. Inset/push-in of cage cells (recess L532) with crease weights per edge:
   no ii / cr opcodes.
4. Decals/liveries: projected UV panels + a numpy-painted texture (L2451-2484,
   L2846): no dc opcode; our mt has no texture-paint story.
5. Emissive layers, speed stand-in meshes, per-edge sharp-angle marking
   (L2394-2396): presentation-level features below our model's abstraction.

What we do that it lacks: proofs (exact clash, floating, bounds, census --
it has none); floating/clash gates as hard verdicts; one-object instancing
(it duplicates full meshes; our counts stay small); rig inputs as a contract
(it approximates one with naming conventions the game reads); assembler
errors and abstention (a wrong number here builds silently and is only caught
by a judge's eye); token discipline (5,763 literals in one file vs our packs).

## 6. WHAT TO TAKE

1. Body-panel technique as candidate opcodes (fits BUILD_OPTIONS A + C: this
   is exactly option C's "solids from MEASURED profiles" done by hand):
   - `lf` upgraded: loft through per-station sections where each section is
     14 typed points (width, shoulder, valley, roof...) with per-cell
     material indices and crease weights -- the cage IS a pack row format.
   - `sd` subdivide/solidify: cage in, subdivided mesh out, one shot.
   - `bl` boolean with named tool + "inside material" operand (DIFFERENCE,
     EXACT, TRANSFER are the proven settings, L748-749).
   - `ii` inset (push a face region in, keep a rim) and `cr` crease (per-edge
     weight) -- together they give shut lines and panel recesses.
   - `sw` sweep with constant ring along a measured polyline (pipes, cage).
   - `ry` ray-anchor: project a part onto the body surface with an offset --
     the one alignment trick it uses, and cheap to express.
2. The number discipline: a whole car needed ~1,164 literals for the
  mechanical object (body cage + wheels + config) and ~4,600 more for the
  dressed tail/lamps and the painted livery; 91 named constants carry the
  design. Our E-option library arithmetic holds: families are few, and a
  family costs hundreds of numbers, not thousands of tokens -- but the
  literals live in code, not in a validated pack, which is exactly the gap
  our ISA closes.
3. The one-process execution model: compile the pack, build, export, check in
   ONE Blender process (their whole build 35 s; our per-build 0.2-0.6 s is
   already better); their per-step timer (L139-140) is worth copying into the
   worker verdict (each gate reports its own elapsed ms).
4. The curve helper (interp + Hanning smooth, L163-175) as the standard way
   to turn sparse measured keys into a smooth profile function -- the missing
   bridge between option C's measured points and rv/lf profiles.
5. NOT to take: judge-loop-in-the-loop as our delta check (ours is the
   view-diff of option C, numeric, not a fresh agent's taste); mesh copies
   instead of instances; unvalidated literals.

## 7. THE HONEST LIMITS

- One author's hand-tuned script: every number was chosen by one builder
  (Claude, with the owner and judge agents) against THIS design brief over 3
  days and 35 commits. Nothing in it is parametric across designs -- change
  "GT coupé" to "McLaren road car" and the 11 curves, the section function's
  case branches (L435-492) and the tail function (L512) are all new work.
- What generalizes to "any car tomorrow": the TECHNIQUE vocabulary (cage
  loft + subsurf, recess, boolean grooves, lathe wheels, projected livery),
  the build-and-judge loop shape (references -> build -> beside -> fixed-form
  judge), the small-helper discipline (~10 helpers build everything), the
  one-process/deterministic build, and the number budgets.
- What does not generalize: the actual numbers and the case branches (door
  zone, arch overrides, deck crowning) are this car's anatomy, not a schema;
  accuracy came from a human-visible judge loop, which neither converges
  alone nor produces a verdict our gates can check; there is no proof, no
  measured grounding, no abstention -- it is the "artist" half of the loop
  our options A+C are building the "engineer" half around.
