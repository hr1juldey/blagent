# The fix-proposal engine and the executor contract (room H, 27 Dec 2026)

Design only; no code here changes. Read with it: `src/blagent/smith/room/room_driver.py` (KINDS 12-15, `answer()` 284-353, the vocabulary 352), `room/templates_snippet.py` (TOL 11-15, every group's sockets), `smith/housekeeping.py` (claims 11-28, state 111-121, check 123-137), `room/housekeeping_snippet.py` (audit 17-172, rebuild 183-225), `smith/elements.py` (the element grammar 6-15, `resolve()` 102-127), `docs/claude_brief_room_27dec.md` (items 1, 3, 4), and the live `out/room/` files (`cycle.json`, `claims.jsonl`, `model_parts.json`, `tree.json`, `measurements_k_1380.json`).

## 0. The one rule, the inputs, the outputs

THE RULE. A fault becomes at most three options; each option is ONE typed action with its numbers; each is simulated through the gate before it is shown; one that fails is never shown. A small model picks one by number or refuses by a code; it never writes metres, nodes or words of its own. The harness writes the claim first, builds, audits once, reports in fixed lines.

Inputs, read ONCE per batch into one `world` (section 6):

| what | from | used for |
|---|---|---|
| claims (last line per id) | claims.jsonl | parts, cutters, constructions |
| masses (at, params, yaw, adopted) | model_parts.json | boxes, supports, roofs |
| the tree | tree.json | focus, scope, ids |
| the audit's rows and boxes | `audit()` after a build | faults, the collision table |
| the solver's table | room item 1 | residual faults, measured values |
| provenance per number | section 4.3 | P1-P3 |
| TOL | templates_snippet.py:11 | every clearance |

Outputs per batch: appended claims (append-only), a parts version (masses), `state.json` (fault ids open, the last verdict), `history.jsonl` (ids and numbers only), `say.txt` (the owner's six lines).

## 1. Typed actions

### 1.1 The verbs (10)

`place`, `move`, `resize`, `remove`, `set`, `align` are the fix verbs.
`cut`, `focus` are planning verbs (a cut repairs nothing; a focus moves nothing).
`pick`, `none` are the executor's two replies.

### 1.2 The element grammar (the `on` field, elements.py:6-15)

`<mass>/f<N>` N 0..5 (f0 -x, f1 +x, f2 -y, f3 +y, f4 -z, f5 +z); `<mass>/f<N>/<i>,<j>` a cut sub-face; `<mass>/e<N>` N 0..11; `<mass>/v<N>` N 0..7 (even = bottom corners, odd = top).
Face coordinates: `u` along the first tangent, `v` along the second, both 0..1 from the min corner. Edge: `t` 0..1 from the min end.

### 1.3 The forms (24), each field typed

Every number field: metres to 2 decimals unless said; counts as integers. A value outside its range is REFUSED with the range named (never clamped: Blender clamps a socket silently, so the gate must refuse first, T2). A construction's ranges are its sockets' (1.4); a box asset's ranges (below) are the engine's rule ranges, new in this design, chosen to contain KINDS' defaults and the house.

**place, box assets** (`window`, `door`, `post`, `beam`, `pier`; KINDS room_driver.py:12-14)

| field | window | door | post | beam | pier |
|---|---|---|---|---|---|
| on | a side face f0..f3 of a mass with walls | same | an edge e0..e11, or a face | an edge e0..e7 | a bottom vertex v0, v2, v4, v6 |
| at | u, v | u, v | t (edge) or u, v (face) | t | none |
| size.w | 0.30..3.00 | 0.50..2.00 | 0.08..0.60 | 0.08..0.60 | 0.10..2.00 |
| size.h | 0.30..3.00 | 1.60..3.20 | 0.30..12.00 | 0.08..0.60 | 0.10..4.00 |
| size.d / l | d 0.05..1.00 | d 0.05..1.00 | d = w | l 0.30..60.00 | d = w |
| offset | 0..1.00 (face only) | 0..1.00 | 0 | 0 | 0 |
| flip | 0 or 1 | 0 or 1 | no | no | no |
| KINDS default | 0.8 x 1.0 x 0.12 | 0.95 x 2.0 x 0.14 | 0.22 x 2.2 x 0.22 | 0.18 x 0.2 x 1.0 | 0.5 x 1.2 |

`repeat` (optional, any place): `{n 1..8, along u | v | t, step 0.30..4.00}`; each repeated placement passes the gate on its own.

**place, constructions** (`shingle`, `tile`, `plank`, `frame`, `rail`, `walls`, `gable`, `stair`; KINDS line 15, `construction_for()` 230-282). Sizes come from the block, never from the model (the brief: swapping a slab for shingles keeps the parameters). The model may add live params only (1.4).

| asset | on | element rule (R5) |
|---|---|---|
| shingle, tile | `<roof mass>/f5` | the mass's asset is roof_slab; two slopes A and B are made |
| plank | a face of a deck/floor mass | the face is f5 of a slab (a vertical face is refused until a cladding asset exists) |
| frame | a side face f0..f3 | the mass has NO walls shell (a shell carries its own frame; the standalone one is superseded, room_driver.py:347-351) |
| rail | a top edge e4..e7, or a face (its first top edge) | the edge belongs to the mass; the railing stands on the mass's top, inset half its thickness |
| walls | `<mass>/f2` (nominal) | the mass is a block in the parts file; the shell REPLACES the block's geometry |
| gable | `<gable mass>/f2` | its roof and its wall are masses (long_roof/long_wall or tall_roof/tall_wall_upper) |
| stair | `<stair mass>/f2` (nominal) | the block's box is the stair: run along +x from its bottom-front-left corner |

**move**
claim: `{part: <claim id>, to: {u, v} | {t}}` (the resolver re-derives origin and axes; an opening's cut follows).
mass: `{part: <mass id>, to: {x, y, z}}` = the bottom centre; x, y in -100..100, z in -10..50 (the Walls group's Cx, Cy, Cz). A new parts version.

**resize**
opening: `{part, size: {w, h}}` within 1.3's ranges.
mass: `{part, size: {w, d, h}}`; a roof: `{length 0.50..80.00, span 0.50..40.00, rise 0.05..12.00}`; a stair block: `{run 0.50..8.00, width 0.50..4.00, rise 0.30..4.00}`; a wall or slab: `{w or d 0.50..60.00, h 0.50..12.00}` (the Walls group's L, D, H). The bottom centre stays.

**remove** `{part: <claim id>}`: appends `{id, superseded: true}` (housekeeping.py:21). A mass is never removed by the executor; a mass leaves only by a parts version the owner or the planner writes.

**set** `{part: <claim id of a construction>, inputs: {name: value}}` from the live columns of 1.4.

**align** `{row: <solver row id>}`: moves or resizes ONE mass field TO its measured value. The model sends the row id, never the number.

**cut** `{face: <element>, n: [nu, nv]}`, nu, nv 1..8. Planning only.

**focus** `{on: <tree path>}`; the path must be in `tree_paths()` (housekeeping.py:30). Planning only.

**pick** `{n: 1..3}`. **none** `{why: measured | hand_edited | intent | unknown}`.

### 1.4 The live parameters and their ranges (the groups' sockets, templates_snippet.py)

Derived columns (L, S, R, W, H, Cx..Cz, Run, Rise, Width) are NEVER set: `rederive_claims()` rewrites them from the block at every build (room_driver.py:131-161). Live columns only:

| asset | live parameter | range | unit |
|---|---|---|---|
| shingle, tile | TileW | 0.08..1.50 | m |
| | TileH | 0.08..1.00 | m |
| | Overlap | 0.00..0.45 | fraction |
| | Thick | 0.005..0.30 | m |
| | Loft | 0..35 | degrees |
| plank | PlankW | 0.05..0.60 | m |
| | Gap | 0.00..0.10 | m |
| | Thick | 0.01..0.30 | m |
| frame, walls | N | 2..40 | count |
| | Post | 0.08..0.60 | m |
| | KeepClear (frame) | 0.00..3.00 | m |
| walls | t | 0.05..1.00 | m |
| rail | H | 0.30..2.00 | m |
| | Spacing | 0.08..1.00 | m |
| | Thick | 0.02..0.30 | m |
| stair | Steps | 2..24 | count |
| | Rail | 0.50..1.50 | m |
| | Thick | 0.02..0.30 | m |
| window | Frame | 0.03..0.20 | m |
| | Mullions | 0..6 | count |
| | PaneT | 0.00..0.05 | m |
| | Hinge | 0 or 1 | left / right |
| | BarAt | 0.10..0.90 | fraction |
| door | Frame | 0.03..0.15 | m |
| | Leaf | 0.03..0.10 | m |
| | Hinge | 0 or 1 | left / right |
| | Boards | 3..16 | count |
| strip | L, W, T | 0.05..50 / 0.02..2.0 / 0.001..0.05 | m |

The driver's spoken set today (room_driver.py:296): shingle TileW, plank PlankW, frame N, rail H, walls N or t, stair Steps. The gate covers every live column above; what the driver accepts is widened to match.

### 1.5 The rule each action must satisfy

| action | must pass | must never |
|---|---|---|
| place window / door | R1-R4, T1, O1-O8, C1, C3, P3 | sit on f4 or f5; sit on a wall without a shell; be wider than its face minus 4t and 2t |
| place post | R1, R2, R5, S1, S2, C1, C3 | stand on nothing; carry nothing (a post's top carries a part that extends over it) |
| place beam | R1, R2, R5, S1 (two supports), O6 (no cutter under it), C1, C3 | cross a window or a door; rest on one support |
| place pier | R1, R5, S1, S2, C1, C3 | rise into the slab it carries (an underpinning pier goes on ground/f5 under the corner, h = the gap) |
| place shingle / tile | R5, RF1-RF3, T1 | go on a box that is not a roof; leave a valley open wider than TileW |
| place plank | R5, C1, C3, T1 | sink into its face (it sits half Thick + 1 mm out) |
| place frame | R5, O6 (posts planned around the openings), C1 | go on a shelled mass |
| place rail | R5, S1, C1 | float: it stands on the mass's top, inset half its thickness |
| place walls | R5, O1-O8 for every opening on the mass, C3 | cut an opening the audit then refuses |
| place gable | R5, RF1, S1 | stand where its roof or wall is missing |
| place stair | R5, ST1-ST3, S1 | rise past the deck it serves, or stop short |
| move (claim) | the claim's own gates, re-run on the new position | change a size; touch a measured or adopted number (P1, P2) |
| move (mass) | every claim on it re-resolves and passes; S, RF, C re-run | P1, P2; move the bottom off its supports |
| resize | as move, plus the asset's socket ranges (T2) | P1, P2 |
| remove | no dependent left needing it (a walls shell's openings go first) | remove a mass; remove what the owner placed by hand (P2) |
| set | T2 (the socket range), C2 after the build | set a derived column |
| align | P1 (toward the measured value only), S, RF, C re-run | move a measured number away from its measurement |
| cut | each sub-face at least 0.30 x 0.30 m | be proposed as a fix |

## 2. The rules gate

Every gate: an id, its inputs, its pass condition. Table gates run in memory (3.3); scene gates run in the one audit after an apply and confirm or roll back.

### 2.0 PREFLIGHT
PF1. Inputs: templates_snippet.py, node_catalog.json. Pass: `check_nodes()` returns no problem (housekeeping.py:58). Else the whole batch is refused before any code is sent.

### 2.1 TOL (the tolerance policy, templates_snippet.py:9-15)
T1. Inputs: the engine's constants. Pass: every clearance the engine uses is a TOL key or a rule constant of 2.10; a fix that needs another number is refused ("no rule constant for x").
T2. Inputs: a set or resize value, the asset's sockets. Pass: min <= value <= max for the socket (1.4). A derived column is refused outright.

TOL, the policy (every clearance reads these): cut 0.003, member 0.001, contact 0.0005, hinge_gap 0.002, latch_gap 0.003, floor_gap 0.005, head_gap 0.002, sill_gap 0.003, board_gap 0.004, pane_gap 0.001.

### 2.2 RESOLVER (elements.py:102-127)
R1. Inputs: `on`. Pass: the element exists in the mesh (face, sub-face, edge or vertex). Else `no element named X`.
R2. Inputs: u, v, t. Pass: each in 0..1.
R3. Inputs: w, h; the face's width and height. Pass: w <= width, h <= height.
R4. Inputs: an opening's face. Pass: a side face f0..f3 of a mass that carries a walls shell.
R5. Inputs: a construction's element. Pass: the element rule of its asset (1.3).

### 2.3 OPENINGS (housekeeping_snippet.py:102-170; t = the wall's thickness)
Let W, H be the face's width and height; cw = w + 2 TOL.cut, ch = h + 2 TOL.cut the cutter; (u, v) its centre.
O1 cut exists. Inputs: the openings mesh of the mass. Pass: a vertex on the same face within 0.06 m of the asset's origin.
O2 edge clearance. Inputs: cw, ch, u, v, W, H, t. Pass: u W - cw/2 >= 2t; (1 - u) W - cw/2 >= 2t; v H - ch/2 >= 0 for a door, >= t for a window.
O3 lintel. Inputs: the face's top, the cutter's head, every slab block of another mass. Pass: (1 - v) H - ch/2 >= t; OR a slab of another mass with |lo.z - head_top| <= 0.05 whose xy covers the opening's centre.
O4 door clear height. Inputs: the claim's H and Frame. Pass: H - Frame >= 1.80 m.
O5 corners. Inputs: the cutter's box: centre +- tu (cw/2 + 2t), +- tv (ch - 0.006)/2, from t + 0.01 behind the face to 0.01 in front; every wall, roof, gable and base block of another mass. Pass: no such block intersects the box.
O6 no two cutters overlap. Inputs: every cutter on the face. Pass: for each pair, |du| W >= (cw1 + cw2)/2 OR |dv| H >= (ch1 + ch2)/2.
O7 the hole is real (scene). Inputs: a ray 0.6 m outside the opening's centre along the normal, 3.0 m; a second ray 0.75 m beside it. Pass: the first is not stopped; the second is.
O8 the asset in its cut. Inputs: the asset's built box (or its stated size), the cutter. Pass: cutter = built box + 2 TOL.cut on every side (make_openings builds it so; the gate checks the stated size against the built one within TOL.cut).

### 2.4 SUPPORTS (new; the brief's rules 2 to 4)
Gap: two stacked masses touch when 0 <= upper.lo.z - lower.hi.z <= TOL.member.
S1 chain to the ground. Inputs: every mass's box; ground. Pass: each mass reaches ground through a chain of contacts (bottom face overlapping a support's top face in xy) or stands on z = 0. Else `X has no support (gap 0.47 m under it)`.
S2 a post's top carries a part that extends over it. Inputs: each post, pier or footing mass (and each placed post or pier); the masses above it. Pass: some mass's bottom face touches its top and extends past its footprint in at least one horizontal direction.
S3 no overhang past the outer supports. Inputs: a slab's bottom rectangle R; its supports' top faces (point: posts, piers, footings; continuous: base, wall, ground); the wall faces it rests against. Pass: every support's centre lies inside R, and R is covered by the supports' top faces each widened by half that support's least width, plus the wall-contact strips unwidened. Area outside = 0.
S4 a floor has its supports. Inputs: each slab named floor or deck; its supports by kind. Pass: one continuous support over its whole bottom, OR at least two point supports, OR one point support and one wall contact.

### 2.5 ROOFS
RF1 covers its wall, passes through none. Inputs: the roof prism (box lo, hi, yaw: k = 2 rise / span); every wall mass under it. Pass: the wall's top rectangle lies inside the roof's eave rectangle, and each of its four top corners is at least TOL.member below the prism's surface at that point.
RF2 the eave at the plate. Inputs: the roof's lo.z; the top of the wall it shelters. Pass: |eave_z - wall_top_z| <= 0.50 m (the eave sits at the wall-plate level, a little under or over it: the built long roof's eave 4.900 against its wall's top 4.904 is 4 mm under, the measured eave 4.74 is 0.16 under; both pass. A one-sided test would fail the present house).
RF3 the valley as geometry (room_driver.py:41-129). Inputs: every pair of shingled roofs whose boxes intersect; their slope claims and strips. Pass: (a) each slope claim of both roofs carries `carve` = the partner and its Carve inputs equal the partner's CURRENT box (planes, box, ridge side); (b) for each crossing slope pair the two flashing strips exist and are not superseded; (c) the audit's pairs between the two roofs = 0; (d) the open valley is at most TileW wide.

STAIR (a shell on its block; the brief's common sense):
ST1 the top meets what it serves. Inputs: the stair block's lo, rise; the slab in front of its top. Pass: |lo.z + rise - slab.hi.z| <= TOL.member and the stair's top edge touches the slab's face within TOL.member.
ST2 riser. Inputs: rise, steps. Pass: 0.15 <= rise / steps <= 0.20 m.
ST3 tread and comfort. Inputs: run, steps, rise. Pass: 0.22 <= run / steps <= 0.32 m and 0.59 <= 2 riser + tread <= 0.65 m; width >= 0.80 m.

### 2.6 COLLISIONS (housekeeping_snippet.py:33-101)
C1 between parts. Inputs: the audit's `overlaps` (oriented boxes by separating axes; a realized part by its islands). Pass: the list is empty. An overlap shallower than TOL.contact in every axis is a contact, not a collision.
C2 inside a part. Inputs: `internal`. Pass: empty (shingles are exempt: their loft is by design).
C3 parts against masses and shells. Inputs: the table's boxes (today untested, the brief's item 2). Pass: no part box enters a mass box beyond TOL.contact, except an opening asset within its wall's thickness (its frame's 1 cm projections stay outside) and a member fixed on a face (planks 1 mm out, frames on the outer surface). When room item 2 lands, C3 reads its rows `[a, b, depth_mm]` instead of the table.

### 2.7 PROVENANCE
P1 measured. Inputs: the provenance of the number a fix would change. Pass: the number is not measured, OR the action is `align` and the new value IS the measured one.
P2 adopted. Inputs: the `adopted` flag of the claim or part (room_driver.py:177-211). Pass: the action does not touch an adopted part, unless the owner's own command names it.
P3 assumed or derived. Pass: an assumed number may move within its range; a derived number is never set directly (its source changes and `rederive_claims()` follows).

Provenance today (until room item 9's state document): adopted = the flag in the file; measured = a solver row with confidence >= 0.80, or a number of measurements_k_1380.json mapped to (mass, field) by the solver's table; derived = a construction's inputs; assumed = everything else. The engine reads one function `prov(part, field)`; the state document replaces its body, not its callers.

### 2.8 FILING (self-healing; no option is shown)
H1 loose. Pass: no object outside the tree and the parts; else it is filed under House/loose and named.
H2 orphan. Pass: every part's `on` names a mass of the tree.
H3 missing. Pass: every claim has a part (or a shell); else the claim is re-applied.
H4 unfiled. Pass: nothing in the scene's root collection; else `organize()`.

### 2.9 The solver's residual (the brief's item 1)
X1. Inputs: a solver row. Pass: |built - measured| <= 0.10 m OR confidence < 0.80 (reported, not acted on). A failing row is a fault of kind `residual`; its only fix is `align`.

### 2.10 The rule constants (not TOL; each with its source)

| constant | value | source |
|---|---|---|
| opening side clearance | 2t | the audit (owner, 27 Dec) |
| opening sill below | t (window), 0 (door) | the audit |
| lintel | t, or a slab within 0.05 m | the audit |
| door clear height | 1.80 m | the audit |
| cutter position match | 0.06 m | the audit |
| hole test | 0.6 m out, 3.0 m long, 0.75 m beside | the audit |
| corner box depth | t + 0.01 behind, 0.01 in front; height ch - 0.006 | the audit |
| stacking gap | TOL.member | parts note, 27 Dec |
| slab overhang | half the support's least width; 0 at a wall | S3, new |
| floor supports | 1 continuous, or 2 point, or 1 point + 1 wall | S4, new |
| riser, tread, comfort | 0.15..0.20, 0.22..0.32, 0.59..0.65 m; width >= 0.80 | ST2-ST3, new (the owner's 0.23 and 0.26 builds sit inside) |
| eave at the plate | within 0.50 m under or over the wall's top | RF2, new |
| open valley | <= TileW | the brief's item 6 |
| residual tolerance, confidence | 0.10 m, 0.80 | the brief's item 1 |
| sub-face minimum | 0.30 x 0.30 m | R for cut |
| options, candidates, repeat | 3, 5, 8 | the brief's item 3 |

## 3. The proposal

### 3.1 The fault row (one schema for every source)

`F<n>` = `{id, kind: opening | collision | support | roof | stair | residual | filed | refused, part, mass, rule, detail, source: audit | solver | gate}`.

Audit rows map by their text: openings `[name, reason, ...]` to O1..O7 (the reason string names the rule); `overlaps` to C1 with n and volume; `internal` to C2; loose, orphan, missing, unfiled to H1..H4 (healed, never proposed). The solver's rows map to X1 with dimension, measured, built, difference, confidence. A refused command is a fault of kind `refused` whose part is the action's target.

### 3.2 The candidate generators (closed form; the engine never searches)

Per rule, the candidates in their natural order; the gate then filters and 3.4 ranks. One candidate = one typed action.

| rule | candidates |
|---|---|
| O2 (too close to an edge) | move to the nearest allowed u or v; resize to the largest that fits where it stands; remove |
| O3 (no lintel) | move down so the lintel is t; resize h down to fit; (a wall of assumed height) resize the wall's h up; else none |
| O4 (door too low) | resize h up to 1.80 + Frame; else none |
| O5 (a corner) | move away along u past the corner's clearance; resize w down; (the other mass assumed) move the other mass; remove |
| O6 (two cutters overlap) | move the later or the non-adopted one apart; resize one; remove the later one |
| O1 / O7 (no cut, no hole) | after the batch's rebuild: place walls on the mass if it has no shell; else none (a template fault: to the planner) |
| C1 (two parts) | move the part with fewer dependents by the measured depth along the shallowest axis + TOL.member; set its parameter if one governs the depth; remove the later one; (both measured) none |
| C2 (inside a part) | set the governing parameter (N, Post, t, Thick, Spacing) to the nearest value that passes; else none (to the planner) |
| S1 (no support) | move the mass down onto its support (assumed z only); place a pier on ground/f5 under its lowest unsupported corner with h = the gap; else none |
| S2 (a post carries nothing) | move the post under a part that extends over it; place a beam on the mass's edge over it; remove the post |
| S3 (overhang) | move the slab over its supports; resize it; place a pier under the overhang (repeat for a row); else none |
| S4 (a floor without supports) | place piers under it (one action, `repeat` n along the long side, step <= 3.0 m); else none |
| RF1 / RF2 (roof through a wall, off its plate) | move the roof's z (assumed); resize its span; else none |
| RF3 (valley) | healed by `valley_claims()` at the cycle; a yaw not 0 or 90: none (to the planner) |
| ST1-ST3 (stair) | set Steps to round(rise / 0.19); resize the block's rise or run (assumed); else none |
| X1 (residual) | align to the measured value, one field per row |
| refused (command path) | the same action with ONE field changed to the nearest passing value, per field that can change (u or v; w; h; a parameter); at most three |

### 3.3 The simulation (a proposal is shown only after it passes here)

1. Apply the typed action to a COPY of `world`: the resolver (pure, in memory) gives box assets their boxes; a moved or removed claim's box and cutter move or go; a changed mass re-resolves every claim on it; `rederive_claims()` and `valley_claims()` run dry (no append) so planks, frames, shells, slopes and strips follow their blocks.
2. Evaluate the table gates: PF, T, R, O1-O6, O8, S, RF, ST, C1-C3 on boxes, P, X.
3. Pass condition for the option: the target fault is cleared; no other fault's numbers get worse; no new fault appears in any table gate (first, do no harm).
4. The scene gates (O7, the realized-geometry collisions, H) are confirmed by the one audit after the apply; a failure there rolls back (4, case 7).
5. No Blender call inside the gate. A `set` changes instance boxes the table cannot know (N posts, TileW); the table checks T2 and dependents, the scene audit confirms C1-C3.

### 3.4 The ranking: fewest side effects

cost(option) = the tuple (deleted, masses, dependents, changed, added, metres), compared left to right: deleted = claims removed; masses = blocks changed; dependents = derived claims that change; changed = parts moved or resized; added = parts placed; metres = the sum of |change| over the moved numbers. Rank by (faults cleared, descending) then cost ascending; ties keep the generator's order. The first three are shown; a fourth is never shown. A removal is always last: it destroys the owner's intent.

### 3.5 Never shown

An option that fails any gate in simulation; one that moves a measured number (except `align`); one that touches an adopted part; a cut; a mass removal; a fourth option; anything in words.

## 4. Edge cases

| # | case | behaviour |
|---|---|---|
| 1 | no passing option | The status says `NO FIX F<n> <part>: <fault with its numbers>` and, in one line, why each candidate failed (rule id and numbers). The executor replies `none`. Nothing is applied, no tolerance is relaxed, no number is guessed. The owner decides (say.txt: the two lines and `yours to decide`). |
| 2 | two faults share a cause | Faults are grouped by part and by interaction set (the parts their clearance boxes touch). A candidate is simulated against every fault of its group; one that clears k > 1 is ranked first and shown once, naming both (`clears F3 and F5`). Two faults on one mass are one batch: the executor does 1, then 2 (7, example 3). Two candidates that fight (one moves a part right for F1, the other left for F2) are never both shown. |
| 3 | a fix would move a measured number | Never. The generator skips it; if every candidate needs it, case 1 applies with the reason `measured`. The exception is `align`, which moves a built value TO its measurement and only to it (P1). |
| 4 | a proposal touches a hand-edited part | The generator produces no action on an adopted claim or block (P2). If every candidate touches it: `NO FIX ... <part> was moved by hand (adopted); yours to decide`. The owner's own later command naming the part is applied (his newer word wins over his older hand edit), still gated. |
| 5 | the executor's reply is not in the vocabulary | `REFUSED <token>: not in the vocabulary`; the scene is untouched; the status is re-sent once. |
| 6 | the executor does not understand (`none unknown`) | The status is re-sent once with the fault's numbers only (no options). A second `unknown`: the fault goes to the owner and is parked in state.json. |
| 7 | the apply fails or the audit disagrees | Blender error, or the fault persists, or a new fault appears: ROLL BACK by the append-only way (re-append the previous claim; re-append a removed claim; supersede a placed one; restore the parts version), audit once more, report `ROLLED BACK` with the rule. |
| 8 | the same fault returns after two rollbacks | Stop. Report `stopped: two fixes for F<n> rolled back; the method is wrong, not the fix` (the owner's rule 4, 27 Dec). Nothing further is proposed for it in this batch. |
| 9 | the scene changed by hand between propose and apply | At the apply boundary the table is read again and hand edits adopted first (`adopt_live_edits()`); the exact action is re-gated on the new table; if it no longer passes, `REFUSED ... <rule>` and nothing is applied. |
| 10 | two measured parts collide | Case 1 with the reason: `both measured (A x, B y): the reference has them meet; this is an abutment or a valley, not a collision`, routed to RF3 or S if a rule covers it, else to the owner. |
| 11 | an unknown id or element | `REFUSED: no element named X` (R1). Nothing is applied. |
| 12 | a wall without a shell gets an opening | R4 refuses the place; the status offers ONE option: `place walls on <mass>`; the opening is re-proposed after it. |
| 13 | the solver's confidence is low | Below 0.80 the row is reported in say.txt as `unmeasured`, never aligned. |

## 5. The executor contract

### 5.1 The status (engine to executor), fixed lines, one fault per turn

```
F<n> <part> on <element>: <fault> (<numbers>)
<k> <verb> <part> <change>; <effect>; touches <ids | none>
REPLY pick 1..3 | none <why>
```
Line budgets: fault <= 25 words; option <= 35 words; whole status <= 150 words (hard cap 200, the brief). `<change>` is always `field old -> new` with its unit; `<effect>` is a template of 5.3. The no-fix status:
```
NO FIX F<n> <part> on <element>: <fault> (<numbers>)
  <candidate 1>: <RULE> <have>, need <need>
  ...
REPLY none <why>
```

### 5.2 The vocabulary (closed; anything else is refused)

| field | values |
|---|---|
| action | place, move, resize, remove, set, align, cut, focus, pick, none |
| asset | window, door, post, beam, pier, shingle, tile, plank, frame, rail, walls, gable, stair |
| part, on, face | an id or element present in the table (exact match; never typed free) |
| u, v, t | 0..1, two decimals |
| x, y | -100..100; z -10..50 |
| w, h, d, l and the live parameters | 1.3 and 1.4 ranges |
| n (pick) | 1, 2, 3 |
| why | measured, hand_edited, intent, unknown |
| repeat | n 1..8, along u | v | t, step 0.30..4.00 |

In the command path the only numbers the model sends are the owner's own spoken ones, relayed ("window 1.2 wide"); it estimates none. In the fix path it sends no number at all: a pick, or a row id.

### 5.3 The effect templates (one per verb; slots are ids and numbers)

place opening: `<asset> <w> x <h> m on <face> at u <u> v <v>; cut +<TOL.cut in mm> mm all round`.
move opening: `<id> u <old> -> <new> v <old> -> <new> (<delta> m <dir>); cut follows`.
resize opening: `<id> w <old> -> <new> h <old> -> <new>; cut follows`.
remove: `<id> leaves; its cut closes`.
move mass: `<mass> (<x>, <y>, <z>) -> (<x>, <y>, <z>); <n> derived claim(s) follow`.
resize mass: `<mass> <field> <old> -> <new>; <n> derived claim(s) follow`.
set: `<id>.<param> <old> -> <new> <unit>`.
align: `<mass>.<field> <built> -> <measured> (measured, <source>); <n> derived`.
place construction: `<asset> on <mass>; sizes from the block`.
place pier or post: `<asset> <w> square, <h> m tall, at <element>; foot on <what>, top under <what>`.

### 5.4 The reply (executor to engine): one line, <= 12 words

`pick <k>` or `none <why>`. On the command path, one JSON object of 5.2's fields (<= 12 keys).

### 5.5 The refusal (engine to executor and owner)

`REFUSED <verb> <part> <change>: <RULE> <have>, need <need>[; allowed <bound>]`
`REFUSED place window long_wall/f2 v 0.85: O3 lintel 0.02 m, need 0.20 m; allowed v <= 0.79`
`REFUSED set stair_steps Steps 6: ST2 riser 0.252 m, need 0.15..0.20; allowed Steps 8`
`REFUSED move porch_deck z 1.20: P1 porch_deck z is measured (1.26); align only`
`REFUSED remove window_long_2: P2 window_long_2 was moved by hand (adopted); yours to decide`
`REFUSED pick 4: VOC no option 4 (1..3)`
`REFUSED place window on long_wall/f9: R1 no element named long_wall/f9`

### 5.6 The loop and the context budget per step

| step | who | what | budget |
|---|---|---|---|
| 1 propose | engine | group faults, generate, simulate, rank; write the status | to the executor <= 150 words (about 280 tokens) |
| 2 gate | engine | the table simulation of 3.3; no Blender | 0 context |
| 3 reply | executor | `pick k` or `none why`, or one typed command | <= 12 words |
| 4 apply | engine | validate the vocabulary; re-read the table, adopt hand edits; re-gate the exact action; append the claim (rule 1: the claim first); build the touched claims and shells | 0 context |
| 5 audit | engine, Blender | ONE audit; compare with the proposal's prediction | to the executor <= 30 words |
| 6 report | engine | say.txt: the applied or refused line, the audit line, the next fault or CLEAN | <= 6 lines x 120 chars (the panel's limit, room_blender.py:92) |

Per turn into the executor <= 200 words. The executor keeps no history: the files are the memory (housekeeping.py:4). One fault per turn; a shared-cause batch is two turns.

say.txt shapes:
```
APPLIED move window_long_2 v 0.386 -> 0.334 (down 0.18 m)
AUDIT CLEAN | collisions 0 openings 0 supports 0 roofs 0 | 26 masses 23 constructions
Nothing to fix.
```
```
NO FIX F3 window_long_2 on long_wall/f2: lintel 0.12 m over the head, need 0.20 m
  the wall's height is measured (3.51 m); floor_upper over it is yours (adopted)
  yours to decide: lower the head by hand, or say "window_long_2 h 1.1"
```

## 6. Resource rules

R1 one audit per proposal batch, never per option. The audit runs once after each apply and once when a batch opens; every option is simulated on the table (3.3). A second audit in a step happens only after a roll back.
R2 the table in memory, not re-read. `load_world()` reads claims, parts, tree, the audit, the solver's table and provenance once per step boundary into `world`; every gate and generator takes `world` and returns a new `world`; no file is read inside a step. (Today `read_claims(ROOM)` runs up to six times per step in the driver; this rule is a change there too.)
R3 nothing printed that the next step does not use. The executor gets the status only; the owner gets say.txt only; history.jsonl gets fault ids, option numbers, the pick, the verdict; the full audit goes to cycle.json, a file, never a context.
R4 no Blender inside the gate. The only calls in a step are the apply's build of the touched claims and the one audit.
R5 bounded work: <= 5 candidates per fault, <= 3 shown, `repeat` <= 8; the generators are closed form (3.2), no numeric search.
R6 the audit returns its boxes (one addition to its return, 9.9) so the simulation keeps the collision table instead of recomputing it; cycle.json carries them.
R7 state.json gains `faults_open` and `last_verdict` (ids and a line); nothing else grows.

## 7. Three worked examples (real ids and numbers from out/room, 27 Dec 17:20)

### 7.1 A window on a face (the command path)
The owner presses long_wall/f2 at u 0.50, v 0.85 and says "window 1.2 wide". Face f2 (-y): W 7.80, H 3.51, t 0.20. The executor sends `{"action":"place","asset":"window","on":"long_wall/f2","u":0.50,"v":0.85,"w":1.20,"h":1.00}`.
Gate: R1 yes; R2 yes; R3 1.20 <= 7.80, 1.00 <= 3.51; R4 f2 with walls_long_wall; T2 W 0.30..3.00, H 0.30..3.00; O2 sides 3.30 m, need 0.40; bottom 2.48 m, need 0.20; O3 above = 0.15 x 3.5089 - 0.503 = 0.02 m, need 0.20: REFUSED `O3 lintel 0.02 m, need 0.20 m; allowed v <= 0.79`.
Fault F1 (refused). Candidates, simulated: (1) place v 0.79: O3 0.23 m; O6 against window_long_2 (u 0.68) 1.40 m, need 1.11; against door_long (u 0.85) 2.73 m, need 1.03; O5 no mass in the corner box (x 6.09..8.09): passes. (2) place h 0.64 at v 0.85: O3 0.20 m: passes. (3) place w 0.80 at v 0.85: O3 still 0.02: fails, not shown.
Ranking: both change nothing yet (added 1); metres 0.21 against 0.36: (1) first.
Status:
```
F1 window (new) on long_wall/f2: lintel 0.02 m over the head, need 0.20 m
1 place window 1.20 x 1.00 m on long_wall/f2 at u 0.50 v 0.85 -> 0.79 (down 0.21 m); cut +3 mm all round; touches none
2 place window 1.20 x 0.64 m on long_wall/f2 at u 0.50 v 0.85 (h 1.00 -> 0.64); cut +3 mm all round; touches none
REPLY pick 1..2 | none <why>
```
Reply `pick 1`. Apply: the claim `window_<id>` appended with at {u 0.50, v 0.79}, size {1.20, 1.00, 0.12}, inputs W 1.20 H 1.00 t 0.20 Frame 0.08 Mullions 1 PaneT 0.006; built; openings_long_shell rebuilt with the cutter 1.206 x 1.006. Audit: O1-O8 pass (O7 by ray), C1-C3 empty. Say: `APPLIED place window 1.20 x 1.00 m on long_wall/f2 at u 0.50 v 0.79` / `AUDIT CLEAN | collisions 0 openings 0 supports 0 roofs 0` / `Nothing to fix.`

### 7.2 A stair on a block (the command path, one parameter refused)
The owner presses steps/f2 and says "stair 6". The block: run 2.058, rise 1.51, width 1.46. `{"action":"place","asset":"stair","on":"steps","Steps":6}`.
Gate: R5 yes; ST2 riser 2.058? no: 1.51 / 6 = 0.252 m, need 0.15..0.20: REFUSED `ST2 riser 0.252 m, need 0.15..0.20; allowed Steps 8` (round(1.51 / 0.19) = 8). F1. Candidates: (1) set Steps 8: riser 0.189, tread 0.257, 2R + T 0.635; ST1 |1.51 - 1.51| <= 0.001 against porch_deck's top 1.51 and the top edge at x 10.498 against the deck's face 10.4985: passes. (2) set Steps 7: riser 0.216: fails, not shown.
Status: `1 set stair_steps.Steps 8; riser 0.189 m, tread 0.257 m; touches none`. Reply `pick 1`. Apply: the shell claim stair_steps with Steps 8; the Stair modifier on the block. Audit: CLEAN. Say: `APPLIED set stair_steps.Steps 8` / the audit line / `Nothing to fix.`

### 7.3 A valley between two roofs (two faults, one cause; the align path)
Solver rows: tall_roof z: measured 6.58 (k_1380 tall_eave_R), built 6.11, difference 0.47, confidence 0.90: F1. tall_roof ridge: measured 11.69 (tall_apex), built 10.18, difference 1.51, confidence 0.90: F2. tall_roof span: measured 10.66 (derived from the pitch 43.8 degrees and the rise 5.11), built 8.14, confidence 0.60: reported `unmeasured`, not acted on.
Group: F1 and F2 share the mass tall_roof (4, case 2). Candidates: `align F1` (z -> 6.58): dependents 13: tall_roof_gable (zc 7.02 -> 7.72 and zr 10.18 -> 10.65 once F2 follows; 10.65 after F1 alone), shingle_tall_roof_A/B and shingle_long_roof_A/B (their carve inputs; the plane's k stays 1.00 until F2), 8 strips (their positions follow); RF2 eave 6.58 against tall_wall_upper's top 6.11: 0.47 <= 0.50: passes; RF1 the walls' corners 1.6 m under the prism: passes. `align F2` (rise -> 5.11): the ridge 11.22 after F2 alone, still 0.47 short of 11.69 until F1; RF1-RF3 pass; k 1.26, the carve inputs and the strips re-derive. Each clears its own fault and worsens none. Two turns.
Turn 1 status: `F1 tall_roof z: built 6.11, measured 6.58 (k_1380 tall_eave_R)` / `1 align tall_roof.z 6.11 -> 6.58 (measured); 13 derived claims follow; the walls stay at 6.11` / `REPLY pick 1 | none <why>`. Reply `pick 1`: a parts version with tall_roof at z 6.58; `rederive_claims()` and `valley_claims()` re-claim the gable, the slopes' carve inputs and the strips; audit: pairs between the roofs 0, CLEAN.
Turn 2: `F2 tall_roof rise: built 4.07, measured 5.11 (tall_apex 11.69 with the eave 6.58)` / `1 align tall_roof.rise 4.07 -> 5.11; 13 derived follow` / `pick 1` / parts version rise 5.11; the valley's planes at k 1.26; the strips re-claimed; audit: pairs 0, CLEAN. Say after turn 2: `APPLIED align tall_roof.rise 4.07 -> 5.11` / `AUDIT CLEAN | collisions 0 openings 0 supports 0 roofs 0 | valley pairs 0` / `Nothing to fix. tall_roof span unmeasured (0.60): 8.14 built, 10.66 derived.`

## 8. The pass list (checked against the FAIL list)

Every action typed with ranges: 1.3, 1.4 (24 forms, every field enumerated; no free field).
Every gate has a pass condition: section 2 (PF 1, T 2, R 5, O 8, S 4, RF 3, ST 3, C 3, P 3, H 4 = 36 checks in 10 families; with the residual rule X1, 37).
Every edge case has a behaviour: section 4 (13 cases).
The contract without free text: 5.1-5.5 (fixed lines, closed vocabulary, template effects, fixed refusal).
Not free-text proposals; not a gate without a condition; not an edge case left open.

## 9. Findings in the present code this design stands on (for the driver's owner; not changed here)

9.1 The say line says the cut is "2 cm larger all round" (room_driver.py:323) and the brief says 2 cm; TOL.cut is 0.003 (templates_snippet.py:11). The engine reads TOL; the sentence should say 3 mm.
9.2 The resolver range-checks u, v, t, w, h only (elements.py:111-115); a construction's socket value outside its range is clamped by Blender without a word. T2 is new.
9.3 A cut lives in the driver's memory only (room_driver.py:305, elements.py:93): a restart loses the sub-faces. A cut must become a claim to be state.
9.4 The lintel check reads blocks with `lo` (housekeeping_snippet.py:111, 135): a placed beam part never counts as a lintel. Either a lintel beam is a parts entry, or the check reads P_ beams.
9.5 Blocks and shells are outside the collision test (housekeeping_snippet.py:56-57; the brief's item 2). C3 runs on the table's boxes until the collision engine lands.
9.6 The door clear-height check reads the modifier (housekeeping_snippet.py:137); a box door without a modifier would raise. The gate reads the claim's inputs.
9.7 `read_claims(ROOM)` runs five or more times per step in the driver (answer twice, after, adopt_live_edits, write_state; more when a part was adopted or re-derived). Rule R2 is a driver change, not only an engine one.
9.8 The panel shows six lines of 120 characters (room_blender.py:92): the say budget is a hard limit of the UI.
9.9 The audit returns its lists but not the boxes it tested (housekeeping_snippet.py:171). The simulation needs them: add `boxes` to the return (R6).
9.10 A pier on a vertex rises from the vertex (apply_placements); an underpinning pier is placed on ground/f5 under the corner with h = the gap, which the engine computes. No new resolver field.

## 10. Counts

Actions: 10 verbs (place, move, resize, remove, set, align, cut, focus, pick, none); 24 typed forms (place for 13 assets; move and resize for a claim and for a mass; remove, set, align, cut, focus, pick, none).
Gates: 10 families, 36 checks (PF 1, T 2, R 5, O 8, S 4, RF 3, ST 3, C 3, P 3, H 4); with the residual rule X1 of 2.9, 37.
Edge cases: 13, each with a behaviour.
Sections: 0 the rule and the inputs; 1 typed actions; 2 the rules gate; 3 the proposal; 4 edge cases; 5 the executor contract; 6 resource rules; 7 three worked examples; 8 the pass list; 9 findings; 10 counts.
