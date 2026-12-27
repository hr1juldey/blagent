# The geometry solver loop (room G): subsystems, cost, generality, edge cases, the Claude split

Design document, 27 Dec 2026. Branch `harness`, commit ec5864a. Answers items 1, 3 and 10 of
`docs/claude_brief_room_27dec.md`. No harness code was run for this document; the numbers marked MEASURED come from the
files under `out/room/` and from one stdlib probe over them (Appendix C).

## 0. Scope

The camera solver is done (`smith/gridcam.py`: a frame with the viewport floor grid gives f, the principal point, the
axes and the height; `out/room/cameras.json` holds twelve). One frame is measured into metres
(`room/measure.py`; `out/room/measurements_k_1380.json`: 8 floor points, 9 heights, 2 planes, 5 gable points, 16 derived
numbers). The house is a control mesh of boxes (`model_parts.json`, 26 masses) with claims on its elements
(`claims.jsonl`), built in the owner's open Blender and audited after every step (`housekeeping_snippet.audit`).

What is missing is the step between them: nobody judges the BUILT boxes against the FRAMES. Today the overlay is drawn by
hand (`out/room/overlay.py`, a state-folder script) and read by eye. This document designs that step as a loop:

> from the solved cameras and the frames, judge the built masses against the frames and propose ONE typed fix per fault,
> with no person and no model needed per cycle.

In scope: the five subsystems (projection, comparison, table, proposal, gate), the cost of a cycle, generality, the
edge cases, and the split of the work between us, Claude and the small executor.
Out of scope (other brief items): the complete collision test (item 2), the executor's JSON schema beyond the text it
reads here (item 4), the open depth problem (item 5, which appears here only as the rule for a shaky reading).

Words: a MASS is a box of the control mesh (`footing1`, `tall_roof`, `steps`, the `ground`); a PART is a claim's box or
construction on a mass's element (`P_window_17`, the shingles); a FRAME is a recording frame with a solved camera; a
READING is one measured feature of a frame (`pier_L`, `deck_top_L`, `tall_apex`); a BINDING says which mass a reading
judges; a ROW is one residual; a PROPOSAL is one typed action; the EXECUTOR is the small model that picks one of at most
three proposals.

## 1. The loop in one page

### 1.1 One cycle, in order

```
 python -m blagent.smith.cycle            (project-neutral; the house is the folder it reads)
 1  audit first       the rules and the Blender audit (seconds). A red audit ends the cycle: its rows are the verdict.
 2  project           every bound mass's silhouette and its 12 edges, through each strong frame's camera (2.a)
 3  compare           each reading against the built feature it is bound to; lines and regions where there is no
                      reading; the residual in px and in m, with the reading's own error (2.b)
 4  table             per mass and per frame, sorted by significance (2.c)  -> table.json, table.txt
 5  propose           one typed action per fault, with its followers (2.d)   -> proposals.json
 6  gate              every candidate through the pure rules (G1); the best through the trial audit (2.e)
 7  choose            the policy: apply the single sure proposal, or show at most three to the executor
 8  apply or roll back   a parts version or a claim line (append-only); audit on the live scene (G3); a new fault
                      rolls it back and records the trade-off
 9  looks + verdict   the four looks, one line, cycle.json, say.txt
```

Step 1 before step 3 is the harness pitfall "the camera check runs last": known wrongs from the rules cost seconds and
are fixed first; the frames judge only a scene whose audit is clean.

### 1.2 The split

| who | writes | decides |
|---|---|---|
| FOR US (plain code) | the projection, the error model, the table, the bindings, the typed actions, the pure rules, the gate's three tiers, the trial worker, the cycle command | nothing per cycle: every number comes from the files |
| FOR CLAUDE (one brief, under 10k tokens) | nothing | the comparison's SCORING and the RANKING: how rows become a per-mass verdict, which member of a support chain gets a fix, how gain and risk are weighed, when a residual pattern is one cause (section 6, as questions). We ship defaults; Claude's answer replaces the `Score` module |
| the executor (small model) | one typed line | which of at most three gated proposals to apply, or `ask` |

The executor never sees a metre, a pixel or a file name: it reads a status in plain words (section 3.3). The loop does not
need the executor either when exactly one proposal passes both gates above the confidence bar (the policy's `reflex`
mode): the harness applies it, as any intent that compiles against existing contracts is a reflex.

### 1.3 End states of a cycle

| verdict | when | what happens |
|---|---|---|
| `CLEAN` | no row at or above the bar, every reading bound, the audit clean, the overlay under its bar | the loop stops; say.txt says so in words |
| `APPLIED <id>` | a proposal passed G1 and G2 and was applied | the next cycle re-judges it |
| `SHOWN n` | two or three proposals passed, none sure enough for reflex mode | the executor (or the owner, in the panel) picks; nothing is applied before |
| `STOP method_cannot_say` | three cycles in a row with no fall in the total severity, or three trade-offs on one mass | the driver's stop rule: the rows are named, nothing more is proposed |
| `NEEDS_DESIGN` | a fault whose every candidate is refused by G1 | the fault and the refusing rules are written down; it is a rule conflict or a reference gap, never worked around |

No end state waits for a person to continue. A person steers between cycles (a hand edit leads, `adopt_live_edits`), or
answers an `ask`.

## 2. Subsystems as pure functions

Every subsystem is a function of files. None reads the scene, the clock, a random source or a session. The only effect
in the whole loop is step 8 (a parts version or a claim line, append-only). The signatures are Python 3.12 with numpy
and OpenCV, the repo's existing dependencies (`gridcam`, `silhouette`, `overlay.py` already use them).

### 2.0 The data model

```
# world: x right, y depth, z up, metres (the builders' frame; the camera's world is the same: Z up, floor z = 0)
# image: u right, v down, pixels of the FULL frame (the readings are in frame pixels; the viewport rect is the
#        solver's search area and never enters the loop)

Frame    = dict(id=str, path=str, size=(w, h), cam=dict(f=float, pp=(u, v), axes=3x3 rows, height=float),
               quality=dict(square=float, periodicity=float, ok=bool),      # from cameras.json <id> and its report
               px_tol=float, mask=str | None)                               # the reading tolerance the readings carry; a fair-mask file
Mass     = dict(id=str, lo=(x, y, z), hi=(x, y, z), asset=str, yaw=float, role=str)   # ControlMesh.from_parts, plus role
Binding  = dict(frame=str, feature=str, mass=str, kind=str)                  # kind: foot | top | eave | apex | edge | span
Sil      = dict(hull=Nx2 px, depth=float, edges={e0..e11: dict(a=px, b=px, visible=float)})
Row      = dict(frame, mass, feature, kind, measured_px, built_px, d_px, measured_m, built_m, d_m, sigma_m, s, verdict)
Fault    = dict(rule=str, part=str, against=str | None, value_m=float, bar_m=float, words=str)
Proposal = dict(id, action, args, fixes=[row ids], followers=[mass ids], base_version=int, gain, risk, rank, words, gate)
```

`role` is new: `support` (a footing, a post, a pier), `slab` (a deck, a floor, a beam), `wall`, `roof`, `stair`, `site`.
Today the audit infers it from the NAME (`any(k in o.name for k in ('wall', 'roof', 'gable', 'base'))`,
`('floor', 'deck', 'beam')`), which is a house constant in code (section 4). The role is written once into
`model_parts.json`; a part without one is `mass` and no role rule applies to it.

### 2.a Projection: `silhouettes(frame, masses) -> {mass: Sil}`

Input: one frame (its camera), the masses. Output: per mass its convex hull in pixels, its depth, and its 12 edges with
the share of each that is visible (not hidden behind a nearer mass and inside the frame).

1. The 8 corners in the order `x in (lo, hi), y in (lo, hi), z in (lo, hi)` (the control mesh's vertex order,
   `v = 4 x-hi + 2 y-hi + 1 z-hi`). Project each: `q = R.T @ (P - C)`, `px = pp + f * q[:2] / q[2]` (the exact
   `GridCam.project`; q[2] > 0 required, a corner behind the camera marks the mass `clipped` and the hull is not used).
2. The hull: `cv2.convexHull` on the 8 points (a box is convex, so the hull IS the silhouette of the box).
3. Depth: the mean q[2] of the 8 corners.
4. Visibility, by an ID map instead of per-sample tests: rasterize every mass's hull with `cv2.fillConvexPoly` into a
   `int16` map, far to near by depth, each mass writing its index; a pixel ends with the NEAREST mass. A sample on an
   edge is visible when the map there is the mass's own index. The share over 100 samples per edge is `visible`.
   The `site` role (the ground plane) is not rasterized: it is under everything and would own the floor.
5. The edges in the control mesh's own names (`e0..e11`, `elements.py`) so a row can name one.

Cost: 26 masses, 1920 x 1080: about 10 ms of rasterization and 10 ms for the map per frame (estimate; 8 points a mass).

### 2.b Comparison: `compare(frames, sils, measurements, bindings, greys, masks, score) -> [Row]`

Input: the frames with their cameras, the silhouettes, the measurement tables (`measurements_<frame>.json`), the
bindings (`bindings.json`, section 4.2), the frames' grey images and fair masks, and a `Score` (the declared interface
of section 6). Output: the rows. Two kinds of evidence, in two weights:

**(i) A reading against its bound feature** (the primary evidence; weight 1).

1. Pick the built feature: for the binding's `kind`, the candidates of the mass are
   `foot`: its 4 bottom corners; `top`: the 4 top corners; `eave`: for a roof its 4 eave corners (the box's lo z) and
   the two eave lines; `apex`: the two ridge ends (the midpoints of the box's top edges along the ridge, the ridge axis
   being the mass's long axis, as `rederive_claims` takes it); `edge`: one of e0..e11 by name. The candidate is the one
   whose projection is nearest the reading's pixel. Two candidates within 2 px of each other: the row is `ambiguous`
   with both named (edge case 2).
2. The residual in pixels: point to point for a corner, point to line for an eave or an edge (the perpendicular
   distance to the projected segment, and the position along it).
3. The residual in metres, along the same construction the reading used (`room/measure.py`): a `foot` reading is the
   ray met with z = 0, so d_m = measured_xy - built_xy of the corner, per axis; a `top` reading is the height over its
   foot, so d_m = measured_z - built_top_z at that corner; a `eave` or `apex` reading lies on a plane through two
   feet, so d_m = measured_xyz - the nearest point of the built feature, decomposed into the dominant axis.
4. The reading's own error `sigma_m`, by the jitter rule (below).
5. The significance `s = |d_m| / sigma_m`, and the verdict by the `Score` (our default: `within` under 2, `fault` at or
   over 2, `shaky` when sigma_m > 0.4 m, `ambiguous`, `weak_frame`, `unbound`).

**The jitter rule (the error model).** A reading was taken by eye on a zoomed crop; its notes say how closely
(`+-4 px` in `measurements_k_1380.json`). `sigma_m(feature)` is the largest change of the feature's metre value when
every pixel it depends on is moved by `px_tol` in u and in v, recomputed through the SAME functions the measurement
used (`on('z', 0)`, `height_over`, the plane intersection; the feet of a height, both feet of a plane). This is the rule
`massing.shaky` already applies to claims (jitter 4 px, limit 0.4 m), applied to readings. It needs no closed form and
no constant of the house. MEASURED on the hero frame (Appendix C): a floor reading's own error is 0.11 m at 12 m depth
and 0.34 m at 20 m, driven by the ROW (depth) and not the column; a height's is 0.06 to 0.09 m; a gable point's 0.16 m
near and 0.41 m far; the one grazing plane point (`long_apex`, 32 m along the end plane) has 9.5 m and is no evidence
at all.

**(ii) Lines and regions where there is no reading** (the secondary evidence; weight 0.3 in our default).

6. Edge sweep: for each visible edge (visible >= 0.5) of a bound mass, the share of 100 samples with an image gradient
   across the edge (`|Sobel| / 4 >= 0.08` within +-2 px; the constants of `silhouette.py`) at the projected place and
   at offsets along the edge's normal, every 2 px out to 20 px. The line is KEPT when its best offset has support
   >= 0.4; it DISAGREES with the built edge when the support at offset 0 is under 0.6 of that peak (the R3 rules of
   `silhouette.py`); the best offset k is the miss: the row's `d_px` is k, `d_m` is k px at the edge's depth
   (k * depth / f along the normal), `sigma_m` is the sweep's step at that depth, the verdict comes from the same
   bar. No kept line: `no_opinion` (never agreement, the R3 rule). An edge hidden (`visible < 0.5`): `hidden`.
7. Regions: the fair mask of the frame (everything in the house's region that is not the background's two greys,
   `references/asset-mode-claims.md`; a file per frame, made once, never a region typed in code) against the union of
   the bound masses' hulls. `photo_only` components inside the dilated union are attributed to the nearest hull: a
   missing or too-small mass; `render_only` pixels of a hull are a too-big mass. Both become rows with `d_px` the
   component's extent and `d_m` at the hull's depth; their `sigma_m` is the reading tolerance at that depth (a region
   is not a reading: its weight is the secondary one).
8. The self-test of a table: each reading's metres, projected through its frame's camera, must land within 1 px of the
   reading's pixel (MEASURED on the hero table: 0.01 to 0.27 px). A frame whose table fails it is `stale` (the camera
   was re-solved after the readings): its rows are refused and the status says re-measure, never compare.

### 2.c The table: `make_table(rows, score) -> Table`

Input: the rows. Output: `table.json` (every row), `table.txt` (one line a row), the per-mass and per-frame summaries.
A pure grouping and sorting; no judgement of its own beyond the Score's verdicts.

1. Group by mass, then frame. A mass's line: its worst row's `s`, its verdict (the Score's `mass_verdict`), the count of
   rows within error, the unjudged kinds.
2. Sort: faults by `s` times the frame weight, descending; then `ambiguous`, `unbound`, `shaky`, `hidden`; the rows
   within error last, counted, not listed (the token budget, section 3.3).
3. The per-frame line: the frame's quality, its bound readings, its kept lines, its regions.
4. The row line (the file's text form; about 25 tokens):
   `k_1380 footing2 pier_M foot d_px 21 d_m x+0.86 y+0.07 sigma 0.23 s 3.7 fault`
5. The totals the verdict line needs: faults, ambiguous, unbound readings, unjudged masses, shaky readings, the overlay
   distance (the mean distance from the mask's boundary to the nearest hull boundary and back, in px and as a percent of
   the frame's width; the brief's bar is 1 percent).

The table carries `measured against built per mass and per frame, with the residual in pixels and in metres`: the
columns `measured_m`, `built_m`, `d_m` and `measured_px`, `built_px`, `d_px` are both present in every row; the text
line prints `d_px` and `d_m` per axis.

### 2.d The proposal: `propose(row, masses, claims, tree, rules, score) -> [Proposal]`

Input: one fault row, the state. Output: zero or more candidates for THAT fault, each one typed action. One fault, one
action: a candidate never fixes two rows on purpose (a second row improving is a consequence, listed under the
proposal as `also_fixes`).

The typed actions (the existing vocabulary, nothing new):

| action | args | what changes | generated from |
|---|---|---|---|
| `move_mass` | `id, by=(dx, dy, dz)` | a new parts version: `at` | a `foot` residual on a `support` or `stair`; a `top`/`eave` residual on a `roof` along z when its wall is right |
| `size_mass` | `id, params={w, d, h}` or `{length, span, rise}` | a new parts version | a `foot` residual on one corner of a `wall` or `slab` (that corner moves, the others stay: a resize plus a move); a `top` residual on a mass that stands on the ground (h); an `apex` residual (rise); a `span` residual (span) |
| `add_mass` | `id, asset, at, params` | a new parts version; every value `assumed` | a `photo_only` region farther than one mass depth from every hull (asset mode's `on`/`near` claims give the box) |
| `retire_mass` | `id` | a parts version without it | a `render_only` region of a bound mass with no reading within 2 sigma; refused while anything stands on it or any claim sits on it |
| `place_part` | `kind in KINDS, on, at, size` | a claim line | a `photo_only` region on a face or edge where a KIND fits (a post, a window): the resolver places it |
| `construction` | `kind in CONSTRUCTIONS, on, inputs` | claim lines through `construction_for` | an audit row on a construction (a member gap, a tile count): out of this loop's scope beyond the row |
| `supersede` | `id` | a claim line `{id, superseded: true}` | a part the frames never show and no rule needs |

How a candidate is built from a row:

1. The target: the Score's `attribute` decides WHICH mass of the faulted mass's support chain takes the change (our
   default: the faulted mass itself when it stands on the ground; otherwise the lowest member of its chain that has a
   fault of its own; otherwise the faulted mass, and the row is marked `attributed_by_default`).
2. The amount: exactly the residual (`d_m`), rounded to the millimetre, never more: a candidate that moves a mass by
   less than 1 sigma of its reading is dropped (a sub-sigma move is noise, edge case 4).
3. The followers: every mass whose contact chain runs through the target and would break (the rules of Appendix B tell
   which): a footing moves with its post, the post with the deck's edge it carries; a wall does not follow (it is
   fixed): when a follower cannot move, the candidate is refused by G1 with that rule named, and the generator's next
   candidate resizes instead (a deck whose far post moved outward widens to the posts' outer faces, the slab rule).
4. The constructions: none is written by the generator. `rederive_claims` (made pure: `rederive(claims, parts) ->
   claims'`, the appends separated out) recomputes planks, frames, shingles, shells from the moved box at the apply, as
   today. The candidate's `followers` lists the constructions that will re-derive, for the executor's words.
5. `gain` and `risk` from the Score; `rank` after the gate.

### 2.e The gate: `gate(proposal, state', rules, tol, tier) -> Gate`

Input: one proposal, the state after it (`parts'` with its targets and followers moved or resized, `claims'`
re-derived and the proposal's line appended), the rules, `TOL`, the tier. Output: `Gate = dict(tier, ok, faults:
[Fault])`, every fault a rule's name, the part, the measured value against its bar and a sentence. A proposal is shown
only after it passes the rules. Three tiers, cheap to expensive:

**G1, pure, every candidate, before anything is shown** (numpy on the parts and the claims; no Blender; about 50 ms):

1. The resolver: a `place_part`'s claim through `ControlMesh.resolve`; its refusal words are the gate's.
2. The state after the proposal: `parts'` with the target and its followers moved or resized, `claims'` re-derived
   (`rederive`) and the proposal's claim line appended. All rules run on `state'`, so a candidate that fixes its row and
   breaks a neighbour is caught here (edge case 5).
3. The rules (Appendix B), each a module with the declared interface:
   ```
   class Rule(Protocol):
       name: str          # 'post_on_support'
       subject: str       # which parts it reads: 'support', 'slab', 'wall', 'roof', 'opening', 'part', '*'
       def check(self, state: State, tol: Tolerances) -> list[Fault]: ...
   ```
   Today's rules, ported from `housekeeping_snippet.audit`, `room-in-blender.md` and the brief: the contact chain to the
   ground (within 4 mm); a post on a support under its whole section; a slab with no overhang past its outer supports
   (2 cm) and supports under 3 m apart; a roof covers its wall's box with the overhang; a gable on its wall's top
   (1 mm); members that meet keep 1 mm; masses never share a volume (oriented boxes by separating axes, the audit's
   `separated`); the openings' placement rules from the claims (two thicknesses from each side, a door to its floor, a
   window's sill, a lintel of one thickness or a slab over the head, a door's 1.8 m clear height, no two cutters
   overlapping, no other mass meeting the wall at the cutter); the valley (no corner of one roof inside the other's
   prism). `Tolerances` is `TOL` of `templates_snippet.py` (cut 3 mm, member 1 mm, contact 0.5 mm, the leaf and sash
   gaps), moved to one file both the templates and the gate read (section 4.1).
4. The prediction: re-project `state'` through the row's frame; the row's own residual must fall under 1 sigma and no
   other row of the same frame may rise to the bar (the trade-off test, predicted).
5. The proposal's `base_version` must equal the parts file's version (a hand edit since the proposal voids it).

**G2, the trial audit, the best candidate only, before it is shown** (about 2 to 4 s): the real `rebuild(claims', parts')`
and `audit(claims')` on a COPY, in the in-process bpy worker (a persistent child process with the venv's bpy, the
harness's own lane; his Blender is not touched). The snippets take the scene as a parameter (`scene='Room_trial'`
today is the literal `'Room'`). The audit's own rows decide: the hole test behind every opening, the instance overlaps on
the real geometry, the internal collisions of a construction. A red row refuses the proposal with its words.

**G3, after the apply, on the live scene** (as today, 1.4 s MEASURED: rebuild 0.2, audit 1.2): a row that was not
there before is a fault the proposal created: the apply is rolled back in the same cycle (the parts file restored to
`base_version`, or a `supersede` line for a claim), the pair is appended to `tradeoffs.jsonl` (`fixed`, `created`, the
mass, the cycle), and the Score's `risk` reads that file for the next proposal on that mass.

## 3. The cost of one cycle

### 3.1 Seconds

| step | what | cost | source |
|---|---|---|---|
| 1 audit | rebuild 0.2 s + audit 1.2 s on the live scene (26 masses, 23 constructions, 4412 instances) | 1.4 s | MEASURED `cycle.json` |
| 2 project | 26 hulls, the ID map, Sobel: 4 strong frames | 0.2 s | estimate (10 + 10 ms a frame) |
| 3 compare | the bound readings (22) by arithmetic; the sweep over about 130 visible edges a frame at 21 offsets x 100 samples x 5 lookups; the regions | 1.2 s | estimate (0.3 s a frame) |
| 4 table | grouping and sorting | < 0.05 s | |
| 5 propose | the generators and the Score | < 0.05 s | |
| 6 gate G1 | the rules on each candidate's `state'` (26 masses, 325 pairs) | 0.05 s a candidate | estimate |
| 6 gate G2 | the trial rebuild and audit in the warm worker, one candidate | 2 to 4 s | estimate from the measured 1.4 s |
| 7 choose | the executor's turn | 17 s local (bonsai, MEASURED in the skill) or 2 s remote (GLM, MEASURED); 0 s in reflex mode | |
| 8 apply | parts version or claim line, rebuild, audit, re-derive | 1.4 s | MEASURED |
| 9 looks | four looks at 0.75 s | 3.0 s | MEASURED |

Totals: reflex mode about 9 s; with the remote executor about 11 s; with the local executor about 26 s. All under 30 s.
The camera solves (0.8 to 33 s a frame, MEASURED in `cameras.json`) are done once per frame when the frame is
calibrated, never in a cycle. The sweep is the one step that grows with the house: at 100 masses it is about 3 s a frame
and the budget holds to about 300 masses; beyond that the sweep runs on the frames of the faulted masses only.

To keep a cycle under 30 s: the audit before the frames (a red audit skips steps 2 to 7); the sweep only on visible
edges of bound masses; G2 once a cycle; the looks last and only when the owner looks (the policy's `looks: on_change`).

### 3.2 Where the time goes and where it does not

The expensive things are Blender's depsgraph (the audit, 1.2 s for 4412 instances) and the model's turn. Everything the
loop decides is arithmetic on files: under 2 s. So the loop is designed to call Blender twice (the trial and the apply)
and the model at most once.

### 3.3 Tokens

The per-cycle context of any model in the loop stays under 4k. Where it goes:

| reader | what it reads | tokens |
|---|---|---|
| the executor | the status in plain words (under 200 words: the verdict, the counts, the faults by mass in words, the unjudged and the shaky) | about 260 |
| | at most three proposals, each with its consequence in words and its gate result | about 400 |
| | one question, when the policy asks | about 60 |
| | its answer (`pick A`, `pick B`, `ask`) | under 20 |
| a reviewing reader (the planner, the owner's page) | the status + `table.txt`: about 25 tokens a row, at most 80 rows listed (the rest are counted) | under 2,300 |
| the driver agent | the verdict line + the top three rows | under 300 |

The rules that keep it there: rows within error are counted, never listed; a row is one line; no pixel, metre or file
name reaches the executor (its words say "about a metre short", "sure" or "unsure"); the history is in files
(`tradeoffs.jsonl`, `cycle.json`), never in the prompt; one question a turn.

The status the executor reads (a worked form of today's files, section 8):

```
Cycle 12. Audit clean. 4 frames judged, 3 refused (a weak camera fit), 5 with no camera, 1 stale.
Faults: 4 of 17 bound masses. Unjudged: 9 masses (hidden in every frame). Shaky readings: 1.
1. tall_roof: its ridge stands about one and a half metres low in the hero frame (sure).
2. footing3 and footing2: the right and middle porch piers stand about a metre short of their readings (sure).
3. steps: the stair's foot is about forty centimetres off its reading (sure).
Options:
A. Raise tall_roof's rise by the measured amount; the gables and the shingles follow. Rules: pass. Trial: clean.
B. Move footing3 and footing2 outward with their posts; the deck widens to the posts' outer faces. Rules: pass. Trial: clean.
C. Move the steps. Rules: pass. Trial: clean.
Reply with one letter, or ask.
```

## 4. Generality: no scene constant in the loop

### 4.1 What is code and what is data

The loop's code is project-neutral and lives in a package `smith/solver/` (today `smith/cycle.py` forwards to the
house's driver). It reads ONE folder. Another house is another folder:

| file | content | who writes it |
|---|---|---|
| `cameras.json` | per frame: f, pp, axes, height, the solver's report (square, periodicity), the frame's path | `gridcam.solve`, once a frame |
| `frames/<id>.jpg`, `masks/<id>.png` | the frame; its fair mask (made once by the asset-mode recipe) | a tool, once |
| `measurements_<frame>.json` | the readings in metres, with `px_tol` and the notes | `room/measure.py` from the readings file |
| `bindings.json` | which mass each reading judges, and as what kind | authored once per house (4.2) |
| `model_parts.json` | the masses with `role` | the blockout, the hand edits, the loop's applies |
| `tree.json`, `claims.jsonl` | assemblies and masses; the claims | the driver, as today |
| `policy.json` | `auto_apply: reflex | ask`, `looks: on_change | always`, the bars (the overlay's 1 percent) | the owner, once |
| `tradeoffs.jsonl` | the fixed/created pairs | the loop |

Method constants belong to the modules and are declared in their interfaces, never to the house: the reading tolerance
(`px_tol`, 4 px, overridable per readings file), the fault bar (2 sigma), the shaky limit (0.4 m), the sweep's window
(20 px, 2 px steps, 100 samples), the gradient constants of `silhouette.py`, the frame quality bars (square within
0.98 to 1.02, periodicity at least 0.4: the solver's own trust measures; on the twelve frames they keep k_540, k_960,
k_1380 and k_1650 and refuse k_660, k_1950 and k_2010, whose f came out 3931, 49 and 26 px against 749 for the hero),
`TOL` (one file for the templates and the gate).

### 4.2 The bindings are data

Today the readings have free names (`pier_L`, `deck_top_L`) and nothing says which mass they judge; the loop cannot
guess it per cycle. `bindings.json` is written ONCE per house:

```
{"k_1380": [{"feature": "pier_L", "mass": "footing1", "kind": "foot"},
            {"feature": "deck_top_L", "mass": "porch_deck", "kind": "top"},
            {"feature": "tall_eave_R", "mass": "tall_roof", "kind": "eave"}, ...]}
```

A helper proposes the bindings (the nearest projected candidate for each reading, the comparison's own step 1) and a
person confirms them once, with the frame; after that no cycle touches them. A residual over 1.5 m on a binding flags
it `binding_review` (the reading names a corner the built mass does not have where the reading says): the loop does not
propose from it until the binding is confirmed or the mass is corrected by another row. This is data authoring, like
the readings themselves, not a per-cycle human.

### 4.3 House numbers that live in code today, and where each goes

| today | where | becomes |
|---|---|---|
| the valley partner: `'tall_roof' if mass == 'long_roof' else ...` | `room_driver.construction_for` | computed: roof boxes that intersect are partners (as `valley_claims` already does) |
| the gable's wall: `'long_wall' if name.startswith('long') else 'tall_wall_upper'` | `construction_for` | the wall whose top the gable's box stands on (a rule), or a `gable_of` field in the tree |
| the roles by name: `('wall', 'roof', 'gable', 'base')`, `('floor', 'deck', 'beam')` | `housekeeping_snippet.audit` | `role` on each part (4.1) |
| `'long_wall' not in sc.objects` as "no control mesh" | `rebuild` | `not any(o.get('kind') == 'block' for o in sc.objects)` |
| the scene `'Room'`, the collection `'House'` | every snippet | parameters of the snippets, read from the folder's `policy.json` |
| `KINDS` sizes and colours | `room_driver` | the LIBRARY's defaults (not the house's): stay in code, as defaults a claim overrides |
| the house's region of the mask `reg[150:900, 180:1260]` | `asset-mode-claims.md` | the mask FILE per frame |

After these, `grep` of `smith/solver` for any mass name of this house must be empty: the overfitting check of the
harness skill, applied to this loop.

### 4.4 The same loop on another house

A second house arrives as its frames, its camera solves, its readings, its bindings, its parts and its tree, in another
folder. Nothing in the loop changes: the roles, the rules and the bindings carry the house's structure. What may change
is a METHOD (a new asset type with its own features, a roof with a hip: a new `kind` in the bindings and its feature
function in `project.py`), added as a module, red test first, for every house at once.

## 5. Edge cases

Each with the behaviour wanted.

1. **A mass hidden in every frame.** Its rows are `hidden` or `no_opinion` (`visible < 0.5` on every edge; no reading
   bound to it). It is counted under `unjudged`, never faulted and never passed. No proposal touches it. The status says
   how many and names them. The cure is data: a reading from another frame or a relation (`asset-mode-claims`: a shaky
   or hidden part gets a second view or a relation), which is the owner's or the driver's to add between cycles. The
   `site` role (the ground) and any unbound mass are unjudged the same way: one mechanism, no special case.
2. **Two masses with the same silhouette.** A post on its footing, two footings in line with the view: the comparison
   finds two candidates within 2 px and writes `ambiguous` with both names. The rows judge the feature where they
   differ (their tops), or a frame that separates them; when nothing does, no proposal comes from that row, and the
   executor's status says "two masses share this outline in the hero frame: judged by nothing". A silhouette residual
   alone never moves one of a pair.
3. **A frame whose camera solve is weak.** `quality.ok` is false (square outside 0.98 to 1.02, periodicity under 0.4,
   or no fit): the frame is not a judge. Its readings, if any, are rows with the verdict `weak_frame`, listed, never
   proposed from; its mask and edges are not read. A weak camera is never averaged with a strong one. The cure is a
   re-solve with the rect over more bare floor (the solver's own message), done once, outside the cycle.
4. **A residual within the measurement's own error.** `s < 2`: the row is `within`, counted and not listed; no proposal.
   The generator drops any candidate under 1 sigma of its reading. So a 0.13 m offset of a pier's top (s 1.9 today,
   section 8) is left alone, and the 0.86 m one (s 3.7) is fixed.
5. **A proposal that fixes one fault and creates another.** Caught three times: predicted in G1 (the rules on `state'`
   and the other rows of the frame), for real in G2 (the trial audit), and after the fact in G3 (the live audit rolls
   the apply back). The pair is a row of `tradeoffs.jsonl`; the Score's `risk` grows with it; the generator's next
   candidate for that fault is the next in its order (a resize where a move was refused); three trade-offs on one mass
   end the loop in `STOP method_cannot_say`.
6. **A reading with no mass** (the nearest candidate farther than 1.5 m at the reading's depth): `unbound`. The loop
   proposes `add_mass` when a `photo_only` region sits there, or the binding is reviewed (4.2). Never a silent
   nearest-match.
7. **One cause behind many faults** (the porch's piers each off by a different amount in one direction, every top of a
   floor off by the same 15 cm): a per-mass move would fit each and leave the cause. The Score's `common_cause` test
   (section 6, question 7) runs before the generators: residuals that grow with depth along one axis, or agree in sign
   and size across a chain, propose ONE action (a camera re-solve constrained by the readings, or one resize of the
   chain's base) and no per-mass moves.
8. **A stale table** (the camera re-solved after the readings; the metres no longer re-project within 1 px): the frame's
   rows are refused with `stale`; nothing is compared; the status says re-measure that frame.
9. **A hand edit between the proposal and the apply**: `base_version` differs from the parts file's; the proposal is
   dropped, the cycle recomputes from the adopted edit (the owner's hand leads).
10. **A yaw'd or non-box mass**: judged by its box (`ControlMesh.from_parts` already folds the yaw of a roof, a gable
    or a stair into the box); its `eave` and `apex` features come from its asset type (the ridge along its long axis,
    the convention `rederive_claims` uses). A mass the mesh cannot box is `unjudgeable` and listed.
11. **A proposal that would move a mass a hand edit placed** (`adopted: true`): allowed, but the row's words say so
    and the executor's option says "you moved this by hand; the frames say otherwise"; the policy may set
    `adopted: never_move`, then such a row is `owner_holds` and no candidate is made.

## 6. FOR CLAUDE

The brief is this section, the data model of 2.0, the error model of 2.b, the rules list of Appendix B and one worked
table (section 8): about 2.5k tokens; the whole brief stays under 10k with the three crops of the hero frame. Decided
things first (the harness rule for an outside model): the camera is solved by code, the readings are data, the
executor never handles numbers, the gate is binary, the loop is one fix a cycle. The questions are about the two parts
worth a design: the comparison's scoring and the ranking. Each is answerable as pseudocode or as a diff against the
`Score` interface below. Our default stands in for each until the answer comes.

```
class Score(Protocol):
    def frame_weight(self, frame: Frame) -> float: ...                 # default: 1.0 when quality.ok, else 0.0
    def evidence_weight(self, kind: str) -> float: ...                 # default: 1.0 a reading, 0.3 a sweep or a region
    def mass_verdict(self, rows: list[Row]) -> tuple[str, float, float]: ...   # default: the worst s; fault at s >= 2
    def attribute(self, row: Row, state: State) -> str | None: ...      # default: 2.d step 1
    def common_cause(self, rows: list[Row], frames) -> Cause | None: ... # default: none
    def gain(self, proposal: Proposal, rows: list[Row]) -> float: ...   # default: the sum of s over the fixed rows, weighted
    def risk(self, proposal: Proposal, history: list[Tradeoff]) -> float: ...   # default: 1 + followers + 3 x trade-offs
    def order(self, proposals: list[Proposal]) -> list[Proposal]: ...   # default: gain / risk, supports before carried
```

### 6.1 The comparison's scoring

1. **From rows to a mass verdict.** A mass has up to four feet, a top, an eave or an apex, over several frames, each
   with its own sigma. When they disagree in sign (one foot says the mass is too far right, another too far left),
   which residual is the outlier: the one with the lower s, the one from the farther frame, the one whose reading is
   the shakiest? Is the mass verdict the worst row, a weighted mean of the rows, or a least-squares fit of the box
   (position and size) to its rows with 1/sigma as the weights, judged by the fit's residual? We default to the worst
   row; a fit would also settle `size_mass` versus `move_mass` from the data instead of from the role.
2. **The bar.** Is `s >= 2` right when a reading's sigma is itself a maximum over four jitters (a bound, not a standard
   deviation)? Should the bar fall when two frames agree on the same residual within their sigmas, or when a sweep line
   corroborates a reading? Should a `within` row whose sign agrees with a fault on the same mass count for the fault?
3. **The weights.** A reading was taken by eye at +-4 px; a sweep line is the frame's own edge at +-2 px but its
   attribution to a mass is ours. Is 0.3 the right weight for the sweep, and should a region (the mask) weigh less
   than a line? When a frame is strong (square 1.000, periodicity 0.73) and another only fair (0.999, 0.41), is the
   second worth 1.0, or a function of periodicity?
4. **Attribution along a chain.** A deck's top reads 17 cm low. Its posts could be short, its footings low, or the deck
   thin. Which member gets the fix: the lowest member with a fault of its own, the member with no reading at all, a
   joint change that keeps every member's own reading within sigma? When the chain has two readings that conflict
   (the footing's top reads high, the deck's top low), is the post the one at fault by subtraction?
5. **Aliasing.** Two masses share an outline in a frame. When is a different feature of the same frame enough (their
   tops), when is a second frame required, and when should the loop leave the pair alone? Is there a general rule for
   "the frame cannot tell these apart" that is not a per-case judgement?
6. **The shaky reading.** `long_apex` has sigma 9.5 m (a grazing plane). The asset-mode rule says a shaky part gets a
   second view or a relation, never a re-pointed pixel. In the comparison, should a shaky reading be dropped (our
   default), down-weighted by 1/sigma, or turned into a question for the planner ("read the far gable from frame X,
   where its plane faces the view")?
7. **One cause behind many faults.** The three porch piers read 0.27, 0.86 and 1.15 m short at 13, 17 and 20 m depth;
   the porch deck's top and the footing's top read 0.17 and 0.13 m high. Is the first a span error (the porch built
   too short), a depth scale (the camera's height), or three faults; the second a floor level, the posts, or the deck?
   What is the general test: a residual that grows linearly with depth along one axis is a scale; residuals of one sign
   across a chain with one missing reading are that member? When should the loop propose a constrained re-solve of the
   camera (the readings as constraints) instead of any move, and what is its bar?
8. **When the reading is wrong.** A residual no legal proposal can fix (every candidate refused by G1, or the fix
   contradicts a rule-bound neighbour) is more likely a misread pixel or a wrong binding than a wrong house. What
   distinguishes "move the mass" from "re-read the pixel" from "re-bind the reading"? Is there a cheap consistency
   check across frames (the same feature in two frames must give the same metres within sigma) that should run before
   any proposal?

### 6.2 The ranking

9. **Gain and risk.** A proposal's gain is the severity it removes (our default: the sum of s over its rows, weighted);
   its risk is the severity it may add. Before the gate, risk can only come from the proposal's shape (its followers,
   the mass's history of trade-offs, a shaky reading). Is there a better prior from the rules it touches (a proposal
   that moves a mass with three contact neighbours is riskier than one with none)? After the gate, the trial audit is
   binary; should a near-miss (a contact within a millimetre of the bar) lower the rank?
10. **The order.** Supports before the carried (a footing before its post, a post before the deck, a wall before its
    roof, the roofs last): a hard order, a prior in the rank, or nothing once the gate guarantees every rule? When two
    faults share a wall (the roof too low and the wall too short), is fixing the lower one first always right?
11. **Batch or single.** The loop is one fix a cycle (the owner's "one typed action per fault"). When N faults share
    one cause (question 7), the single action is the cause's; when they are independent, should the loop still apply
    them one by one (each re-judged), or may it apply a set whose members touch disjoint masses in one cycle? What is
    the test for disjointness beyond "different masses" (shared followers, shared frames)?
12. **Stopping.** Three cycles with no fall in the total severity stop the loop (the driver's stop rule). Is total
    severity the right measure (it can fall while the worst fault stays), or should the worst row's s, or the count
    of faults, decide? What should the loop report at the stop: the rows, the refused candidates with their rules, or
    the pattern it could not resolve?

Verdicts first, numbered as here, each as pseudocode or a diff against `Score`; where our default is right, say so in
one line and move on.

## 7. FOR US

Plain code, in the build order, each piece red test first (`tests/smith/test_solver_*.py`; a synthetic house from the
test file's own `box_corners`, as `test_geometry_general.py` does). Nothing here needs a model.

1. `solver/frames.py`: load `cameras.json`, the frames, the quality rule, the staleness self-test. Test: the twelve
   frames load, four are judges, three are refused with the reason; a table whose metres were shifted by 3 px is stale.
2. `solver/project.py`: `silhouettes`. Tests: a unit box in front of a synthetic camera projects to a known hull; a box
   behind a nearer box has `visible` under 0.5 on its hidden edges and 1.0 on its visible ones; the `site` role is not
   rasterized; the hero frame's 26 hulls match `overlay.py`'s drawing within 1 px (same arithmetic, two writers).
3. `solver/compare.py`: the bound readings, the jitter rule, the sweep, the regions. Tests: a synthetic reading at the
   exact projection gives d = 0 and the sigma of its depth; the hero table's 22 readings re-project within 1 px and
   their sigmas match Appendix C to 0.01 m; a wall moved 0.3 m in the synthetic room is found by the sweep at the right
   offset; a hidden edge is `no_opinion`; two boxes in line are `ambiguous`.
4. `solver/table.py`: the files, the sort, the counts. Test: 80 rows listed at most; the within-error rows counted.
5. `bindings.json` and its helper (nearest candidate), authored once for the house; `role` on every part. Tests: a
   binding to a mass not in the parts is refused at load.
6. `solver/rules/*.py`: the rules of Appendix B ported from the audit into the declared interface, each with a wrong
   copy it must refuse (the brief's ten wrong actions: a post off its footing, a slab overhanging, a roof not covering
   its wall, a gable in the air, two masses sharing a volume, a cutter too close to an edge, no lintel, a door under
   1.8 m, two cutters overlapping, a valley corner inside the partner). `TOL` to one file.
7. `solver/propose.py`: the generators, the followers, the prediction. Tests: perturb-then-fix: move one mass of the
   synthetic house by a known amount, the loop's only proposal moves it back by that amount and nothing else; a
   sub-sigma residual gives no candidate; a follower that cannot move refuses the move and offers the resize.
8. `solver/gate.py` G1; the trial worker (the in-process bpy child running the snippets with `scene=` a parameter) for
   G2; the rollback for G3. Tests: a candidate that fixes its row and breaks a neighbour is refused with the rule
   named; the trial reports the hole test on a synthetic wall with a window.
9. `solver/cycle.py`: the orchestration, the policy, the end states, `say.txt` in words. Tests: the scripted oracle
   (no model) reaches CLEAN end to end on the synthetic house; the local executor's status is under 200 words and names
   no number; the loop stops after three no-gain cycles.
10. The `Score` defaults, swappable for Claude's answer by a drop-in module, its tests the same.

The verification bars of the brief, kept as tests: the hero table reproduces the measured table within 0.1 m (today
within 0.01 m by the self-test); applying the proposals brings the overlay distance under 1 percent of the frame's
width; ten wrong actions refused with the rule named, ten right ones applied.

## 8. A worked example from today's files

Computed by the arithmetic of 2.a to 2.c over `cameras.json`, `measurements_k_1380.json` and `model_parts.json`
(version 11), bindings assumed nearest-candidate, hero frame k_1380 (f 748.7, height 5.33 m, square 1.000, periodicity
0.66). These rows show what the table will hold; they are not a verdict on the house: the bindings are unconfirmed and
one of them is wrong on purpose (the last row).

| mass | reading | kind | measured m | built m | d_m | sigma m | s | verdict |
|---|---|---|---|---|---|---|---|---|
| footing1 | pier_L | foot (corner x-hi, y-lo) | (11.28, 7.26) | (11.02, 7.32) | 0.27 | 0.15 | 1.8 | within |
| footing2 | pier_M | foot | (14.79, 7.26) | (13.93, 7.19) | 0.86 | 0.23 | 3.7 | fault |
| footing3 | pier_R | foot | (18.17, 7.49) | (17.04, 7.70) | 1.15 | 0.33 | 3.5 | fault |
| steps | stair_bottom_L | foot | (8.87, 7.96) | (8.44, 8.02) | 0.43 | 0.11 | 3.9 | fault |
| porch_deck | deck_top_L | top z | 1.68 | 1.51 | +0.17 | 0.07 | 2.4 | fault |
| footing1 | pier_L_top | top z | 1.39 | 1.26 | +0.13 | 0.07 | 1.9 | within |
| post1 | beam_top | top z | 3.60 | 3.44 | +0.16 | 0.09 | 1.7 | within |
| long_roof | long_eave_far_end | eave z | 4.74 | 4.90 | -0.16 | 0.08 | 2.0 | fault, at the bar |
| tall_roof | tall_eave_R | eave | (19.35, 7.53, 6.58) | (17.95, 7.17, 6.11) | 1.50 | 0.41 | 3.7 | fault |
| tall_roof | tall_apex | apex z | 11.69 | 10.18 | +1.51 | 0.16 | 9.4 | fault |
| long_roof | long_apex | apex | (3.62, 32.0, 13.19) | ridge end (2.5, 14.8, 7.9) | 18.0 | 9.5 | 1.9 | shaky: no opinion |
| tall_wall_ground | tall_front_right_base | foot | (17.92, 7.22) | (17.05, 9.44) | 2.38 | 0.31 | 7.6 | binding_review |

What the example teaches the design:

- Three piers are each off by a different amount in the same direction, growing with depth (0.27, 0.86, 1.15 m at 13,
  17, 20 m): the porch's span reads 6.89 m against 6.01 m built. Per-mass moves would fit all three and leave a
  one-cause question open (6.1 question 7); the loop's first proposal here should be the span, or the question.
- The deck's top and the footing's top are both about 0.15 m high, one a fault and one within error by a hair: the
  pattern is the same; the bar decides differently. That is 6.1 question 2.
- The tall roof's apex reads 1.5 m high; its left eave reads 0.4 m out (s 2.5, just over the bar) and its right eave
  1.4 m out and 0.47 m up: the span reads 9.94 m against 8.14 m built and the roof's centre reads 0.5 m toward +x of
  where it stands, with the pitch right (43.8 against 45.0 degrees). Two sizes and a place, or one cause (a wall
  narrower than read): the chain's attribution (6.1 question 4) decides whether the change goes to the span, the
  roof's x, the walls' w or the floors'.
- The last row is a reading bound to a corner the mass does not have where the reading says (the tall wing's ground
  floor stands 2.2 m behind the porch line in the parts; the reading puts its base on the porch line). A 2.4 m
  residual on a binding is a question about the BINDING or the plan, not a move: hence `binding_review`.
- The grazing apex (`long_apex`, 32 m along the end plane, the brief's open depth problem) is the shaky case made
  real: sigma 9.5 m, no evidence.

## 9. PASS and FAIL against the brief

PASS: a reader can write each subsystem as a pure function from section 2 alone (signatures, steps, the data model);
the split is explicit (1.2, sections 6 and 7); the cost is there in seconds and in tokens with its sources (3); the
edge cases are enumerated with the behaviour wanted (5); no scene constant sits in the loop (4, with the list of the
ones in code today and where each goes).
FAIL would be: a human needed per cycle (none: bindings and policy are authored once; the end states never wait), a
constant of this house inside the loop (4.3 names the ones to move), no cost estimate (3 has it, measured where it
could be).

## Appendix A: file schemas

`bindings.json`: `{frame: [{feature, mass, kind}]}`. `policy.json`: `{auto_apply: "reflex" | "ask", looks: "on_change"
| "always", bars: {overlay_pct: 1.0}, adopted: "move" | "never_move", scene: "Room", root: "House"}`.
`table.json`: `{cycle, rows: [Row], masses: {id: {verdict, worst_s, within, unjudged}}, frames: {id: {quality, bound,
kept_lines, regions}}, overlay_px, overlay_pct}`; `table.txt`: one line a listed row, then the counts.
`proposals.json`: `{cycle, proposals: [Proposal]}`; `tradeoffs.jsonl`: `{cycle, mass, fixed: row, created: Fault}`.
`cycle.json` gains `table`, `proposals`, `tokens: {status, options}`, `seconds` per step (today: rebuild, audit, looks).

## Appendix B: the rules ported into the declared interface

| rule | subject | check (on the parts and claims, metres) | bar | source |
|---|---|---|---|---|
| `contact_chain` | every part above the ground | the part's bottom overlaps in plan with the top of a part that itself reaches the ground through such contacts | 4 mm | room-in-blender.md, mechanics 1 |
| `post_on_support` | support under a support, or a part with `on` | the support's box covers the post's whole section; the post's top touches the carried part's underside over its whole section | TOL.contact | mechanics 2 |
| `slab_overhang` | slab | no plan overhang past the outer supports; supports under 3 m apart; a back may tuck into a wall | 2 cm, 3 m | mechanics 3 |
| `gable_on_wall` | roof with the gable asset | the gable's box stands on a wall's top, as wide as the wall, inside its footprint | 1 mm | mechanics 4 |
| `members_gap` | parts | two boxes never share a face or a volume | TOL.member | room-in-blender.md, the millimetre |
| `masses_disjoint` | masses | oriented boxes by separating axes; a contact within TOL.contact is not a collision | TOL.contact | audit `separated` |
| `roof_covers_wall` | roof | the roof's box covers its wall's box in plan | the overhang rule | asset-mode-claims (a roof centred on its wall) |
| `opening_sides` | opening | two thicknesses clear of each side of the face; a door to its floor (bottom exempt); a window keeps a sill | 2 t, t | audit openings |
| `opening_lintel` | opening | one thickness above the head, or a slab of another mass over the head | t; 2 cm in the comment, 5 cm in the code: ONE number in TOL | audit openings (a finding) |
| `door_height` | door | clear height under the head | 1.8 m | audit openings |
| `cutters_apart` | opening | no two cutters of one face overlap | 0 | audit openings |
| `no_corner_at_cutter` | opening | no wall, roof or base of another mass meets the wall beside the cutter | 0 | audit openings |
| `hole` | opening | a ray through the opening's centre passes the wall; beside it the wall is solid | | audit (Blender-side: G2, G3 only) |
| `valley` | two roofs whose boxes intersect | no corner of one roof lies inside the other's prism | 0 | mechanics 6 (pure on the boxes) |

## Appendix C: where each number comes from

- Cycle seconds, masses, constructions, instances: `out/room/cycle.json` (rebuild 0.2 s, audit 1.2 s, looks 3.0 s; 26,
  23, 4412).
- Camera fits and their seconds: `out/room/cameras.json` (0.8 to 33.3 s a frame; square and periodicity per frame).
- The model's turn: the harness skill's measured facts (bonsai local 17 s a turn; GLM remote 2 s a turn).
- TOL: `room/templates_snippet.py` lines 11 to 14; CONTACT_TOL 0.0005 in `housekeeping_snippet.py`.
- The sweep and sweep-line constants: `smith/silhouette.py` (GRAD 0.08, TOL 2 px, N 400, PEAK 0.4, RATIO 0.6, VIS_MIN
  0.5, DARK_VIS 0.18); the window of 20 px and 100 samples is this design's (costed in 3.1).
- The jitter rule: `smith/massing.py` `shaky` (4 px, 0.4 m); the reading tolerance: the notes of
  `measurements_k_1380.json` (+-4 px on 2.2x to 3x crops).
- The self-test, the sigmas and the worked rows: one stdlib probe over the three JSON files (`gs_probe.py`, in
  scratch, not in the repo): every reading re-projects within 0.27 px; the sigmas as listed in 2.b and section 8.
  The eave and apex rows compare the reading with the roof box's eave z (lo z) and its ridge z (hi z).
- Everything marked estimate in 3.1 is arithmetic over the measured counts (26 masses, 1920 x 1080, 4412 instances),
  not a timing.
