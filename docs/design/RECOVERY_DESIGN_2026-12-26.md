# Recovery mechanism: design for the next checkpoint

Order: Q1 and Q4 first, then Q2, Q3, Q5, Q6.

**What was run.** The slice has no `prims`, `materials`, `stairs_graph` or `damage`, so nothing ran in Blender and the 22 tests were not run. I replayed the `parts.py` builders in pure Python (`replay.py`). Against `exam/world_boxes.csv`, 15 of 16 comparable items match within 2.2 cm; `dark_cloth` is off by 9 cm. Stair `TREAD=0.25` comes from `parts.frame`; `LANDING=0.542` is inferred from the recess wall. The prototypes `place.py`, `recover.py` and `silhouette.py` have 23 passing tests. The diffs to existing files below are **not applied**. To reproduce, unzip `prototype.zip` and run `pytest test_*.py`, then `python3 exam_place.py <slice>`, `lines.py <slice>`, `matgate.py <slice>`.

## Findings that change the plan

| # | Finding | Evidence |
|---|---|---|
| F1 | The left wall is probably wrong, not only the items in it | The room click `[75,800]` is inside the `grey_bucket` box `[4,715,136,874]`. Junction-line support at x=−0.82: floor 0.22, ceiling 0.30. Peaks: x=−1.12 (0.62), −1.04 (0.72) |
| F2 | `frame()` lifts floor items off the floor | `d=min(d, back-deep)` moves depth but keeps the pixel row. `blue_drum` and `table` float 9 cm (also in `world_boxes.csv`) |
| F3 | "Push along the camera ray" (PLAN F5 step 2) cannot keep bottom-on-support | Sliding depth at a fixed pixel row changes z. With the support fixed, depth is fixed by the row, within pointing tolerance |
| F4 | An AABB gate cannot read 0 | The stairs AABB is 0.45 × 3.3 × 1.8 m, so anything on tread 1 is inside it. Use one prism per step and one box per primitive |
| F5 | "No overlap" is not enough | My first solver put the table wholly behind the 12 cm back wall and passed it. Walls must be half-spaces |
| F6 | Exhausted fixes are silent | `steps.after_build` skips an item with `n>=2`, then sets `done=True`. Nobody is told |
| F7 | A retry costs a full build | `run()` rebuilds after each fix (116.7 s), and the expert returns the same fields. Geometry gates must run before any render |
| F8 | `test_snap_policy` pins mean overlap 0.862 ± 0.002 through `build.build` | Placement must be a separate pass that `build()` obeys only when `item['place']` exists. Otherwise that test has to be edited |

## Q1. Placement

### Algorithm

A new `place.py`, pure maths, run by `full_build` before the clay pass.

```
relation(child, parent):                       # only when on = item
  parent is bucket|barrel and child is rod|bristles            -> inside
  parent is bucket|barrel and child bottom sunk > 8 px in top  -> inside
  |child bottom - parent top| <= max(8, 0.15*parent_h)         -> atop
  else                                                         -> in_front

supports(v1):                                  # floor and stairs
  for plane in floor(z=0), tread k (z=k*h, y in [y_k, y_k+0.25]):
     d = (1.35 - z)*f / (v1 - vy)              # reject if the plane cannot show at this row
     near = clamp(d, plane y range); err = |row(z, near) - v1|; need err <= 8 px
     tread needs x overlap with the flight; floor is rejected if it lies INSIDE the flight
  sort by err; top two within 4 px -> AMBIGUOUS finding (conf 0.4)

variants(item), each with a cost:
  floor/tread: 25 depths inside the +-8 px band x thickness {1, .75, .5, .35} (round: 1)
               cost = (row_err/8)^2 + 0.5*(1 - thickness)
  atop:        21 depths across the parent, bottom = parent top, same cost
  side wall:   protrusion p in {.3,.25,.35,.2,.4,.15,.45,.12,.08};
               y_near = wx*f/(u_outer - vx); y_far = (wx +- p)*f/(u_inner - vx)
  cloth:       line plane x = 0.72*wx, 4 cm layers; recompute from pixels (projection kept)
  back wall:   max y = back - 5 mm, shrink thickness first
  shim:        floor band fails -> bottom at z in (0, 0.10], cost 1 + z + 0.5*shrink
  drop variants whose overlap with the pointed box falls under 0.55

solve: cheapest variant with no penetration > 5 mm into walls (half-spaces), step prisms or placed items
order: floor (large first), wall, children, hanging. Child of an unplaced parent -> BLOCKED_BY, not judged
shared_cause: >= 3 items needing one wall moved the same way (spread <= 0.2 m) -> ONE room failure
```

What the prototype does not have yet: the `AMBIGUOUS` finding, the swap with a blocker, the `SHIMMED` finding and `attached`. It changes thickness by scaling recorded boxes, not through the builder diff below.

Diffs:

```diff
 # parts.py, frame()
     d += it.get('nudge', 0.0)
+    pl = it.get('place')                      # solved; absent -> byte-identical to today
+    if pl: d = pl['d']
     ...
     if depth_ratio and v0 > cam.vy: ...
+    if pl: z1, z0 = pl['z'] + (z1 - z0), pl['z']
 # parts.py, builders: depth *= it.get('place', {}).get('t', 1); cloth and rod read place['x']
 # build.py
+Obj.box/cone/tube/blob/add also append an analytic AABB to s.boxes      # what the gate reads
+full_build: spec = place.solve(cam, R, spec) before the first build()
+critic: PENETRATES | OUTSIDE_ROOM | FLOATING  (value = metres, bar = 0.005)
 # steps.py
+HINTS entries for the new codes      # next_card does HINTS[f['code']]: a missing one is a KeyError
```

### Measured on the 31 exam items (solve time about 40 ms)

| Room | Intersecting pairs | Placement findings | Mean overlap* |
|---|---|---|---|
| today, no solver | 31 | none reported | 0.786 |
| solver, wall as clicked | 13 | 10 | 0.797 |
| solver, wall at −1.083 (Q2) | **11** | **7** | 0.792 |

\* 8-corner projection, which reads lower than Blender's vertex overlap (0.862). Compare these rows only with each other. No item ends below 0.55; `pipe` drops from 0.90 to 0.62 when the wall moves. The solver rows also allow the `ledge`/`pillar` masonry join and contact with a container.

**Q1 alone does not reach 0.** The 11 left:

| Pairs | Cause | Owner |
|---|---|---|
| 7 (`ledge`, `pillar`, `dark_cloth` against walls and each other) | these are masonry of an alcove, modelled as items; `ledge` column 55 is also outside the room (needs ≥ about 116) | Q2 vocabulary, then re-ask |
| 2 (`tray`, `table`) | the table stands in the alcove behind the back wall | Q2 |
| 1 (`basin` × `white_cloth`) | layering between a cloth and a solid | solver |
| 1 (`jerrycan` × stairs) | its row misses tread 2 by 9.7 px (limit 8): the model flight does not match the photo | Q2, stair silhouette |

### Degenerate cases

- **The shim hides a wrong wall.** `blue_drum` gets a 10 cm shim and the photo shows a brick there, so that is right. `table` gets 9 cm and its legs are on the floor in an alcove, so that is wrong. A shim therefore emits `SHIMMED` (conf 0.4, asks "is it standing on something?").
- Row within 2 px of the horizon: no horizontal support; use wall or hanging, else ask.
- Floor and tread explain the same row exactly: rejected only because that floor is inside the flight. Beside the flight, two real candidates give `AMBIGUOUS`.
- Side-wall item crossing column `vx`: the protrusion formula has no solution; try the next `p`, then ask.
- Greedy order can block a later item. Allow one swap with the blocker, then report both.
- Attached things (`white_pipe` into `meter_box`) read as penetration. They need an `attached` relation.

### Recovery when nothing fits

The brief lists a better crop before a second view. Here the second view goes first because its price is lower (Q4), on guessed priors.

| Order | Action | Cost | Fires when |
|---|---|---|---|
| 1 | size prior (thickness, protrusion, shim), inside `solve` | 0 tokens, ms | always |
| 2 | second view (Q5) | ~1500 tokens, 8 s | video exists |
| 3 | better crop: item ∪ blocker, 1.5× padded, predicted outline drawn | ~1500 tokens, 8 s, ≤2 | |
| 4 | one plain question: "Is the *table* in front of the back wall, or in a gap in it?" | 60 s of a person | |
| 5 | placeholder: magenta box at the pointed position, `item['degraded']` | 0 | |

### Tests (`tests/smith/test_placement.py`)

Run now, in `test_place.py`: a tread-top row lands on `tread 2`; the same row beside the flight is floor only; a row between treads has no stair support; floor inside the flight is rejected; the cheapest fitting variant wins; an item wholly behind a wall is rejected; a table's primitives leave room for a shoe while its AABB does not; the three relations; three items make one wall failure and two do not.

To add with bpy: the expert spec without `place` gives today's scores exactly; with `place`, `blue_drum` has z0 = 0.09–0.10 with a `SHIMMED` finding and `white_bucket` penetrates the stairs by 0.

## Q4. The recovery system

### Types

```python
Failure(cls,        # room | placement | geometry | material
        item, code, value, bar,      # the gate's number and what it had to reach
        conf,       # the DETECTOR's confidence
        evidence)   # inputs of the gate; its hash is the "sig"
Budget(rounds=3, tokens=30000, seconds=300, questions=3)   # rounds = model or human actions per failure
```

### Policy

1. Upstream first: room, then geometry, placement, material. Within a class, largest `|value-bar|/bar` first.
2. `conf < 0.5`: only `ask_human`. An unsure detector never edits.
3. Otherwise take the lowest `price = (seconds + 0.004*tokens) / p_fix`.
4. `p_fix = (4*prior + times_fixed) / (4 + times_tried)`, read from the ledger.
5. Never repeat an action on the same `sig`. `reask` at most twice.
6. Nothing left: an item gets a placeholder; a room failure stays **open** and is printed.

The priors and seconds are my guesses. The ledger replaces the priors; take seconds from measured calls.

| Class | Actions in starting price order |
|---|---|
| room | recalibrate (1.7), second view (17.5), re-ask (31), ask (67) |
| placement | solve (0.14), second view, re-ask, ask |
| geometry | second view, change part (27), re-ask, ask |
| material | second view, re-ask, ask |

`solve` for material means the code-only corrections of Q3; add it to `LADDER['material']` when they exist.

| Action | Executor |
|---|---|
| `solve` | `place.solve` for the item and its children |
| `recalibrate` | `silhouette.wall`: line search on the room parameter |
| `reask` | fix card with the better crop |
| `change_part` | menu of 3 kinds from `capabilities.match`, plus "keep" |
| `second_view` | two-crop card (Q5); unavailable without video |
| `ask_human` | existing `questions` queue |
| `placeholder` | magenta box, listed in the report |

### Ledger: `<project>/failures.jsonl`, append only

```json
{"run":"…","photo_sha":"…","round":1,"cls":"placement","item":"ledge","code":"OUTSIDE_ROOM",
 "value":0.105,"bar":0.005,"conf":1.0,"sig":"9f1c…","action":"reask","tokens":1480,"seconds":7.9,
 "outcome":"still","after":0.105}
```

A later run preloads every `still` row as already tried for that `sig`. `p_fix` pools rows by class and action. Filter by `photo_sha` for the preload only. The prototype has no `run` or `photo_sha` yet; `__main__` adds them.

### Loop

The brief says `steps.run`; the loop is `__main__.run`.

```diff
         if c['step'] == 'build':
             if p.d['done']: return print('done:', p.root)
             if approve and steps.needs_approval(p): ...
+            out = recover.recover(lambda: gates.pre_render(p), Executors(p, brain, eyes), ledger)   # ms, no render
+            if any(f.cls == 'room' for f in out['open']): steps.ask(p, out['open']); continue
             do_build(p, library)
+            out = recover.recover(lambda: gates.post_render(p), ...)        # material only; rebuild once if changed
             continue
 # steps.after_build
-        if prev['n'] >= 2: continue
+        if prev['n'] >= 2: p.d.setdefault('gave_up', []).append(f); continue     # printed, never silent
 # models.py: keep usage (OpenAI r['usage']; CLI envelope 'usage' when present) so tokens are counted, not guessed
```

`recover()` itself (about 40 lines) is in `recover.py`. Each round it takes one action per failure of the highest open class, reruns the detector, and writes each row's outcome.

### Degenerate cases

- A fix creates a new failure: it gets its own budget, but the global tokens and seconds cap the run.
- Two actions oscillate A → B → A: the `sig` repeats, so both are already tried.
- Budget exhausted: items degrade, the room stays open, exit code 2 as with `--approve`.
- A gate hovering at its bar: the per-failure round cap bounds it.
- No human present: the question is queued and the item becomes a placeholder.
- A `value` that improves but still fails counts as `still`, which is conservative.

### Tests (`test_recover.py`, run now with fake detectors and executors)

Each class converges within budget; an unfixable item walks solve → second view → re-ask → ask → placeholder; an unfixable room stays open; an unsure detector only asks; with no tokens left, model actions are skipped; the room is handled before items; a second run reads the ledger and goes straight to placeholder; without video there is no second view.

Still to write with bpy, one real fixture per class, each required to pass within budget with a scripted backend: **room**, the exam's clicked left wall; **placement**, a bucket clicked 10 px into the wall; **geometry**, a synthetic wall with an opening and a room without one; **material**, one region given the wrong recipe.

## Q2. Geometry from pixels

### Detect (prototype: `silhouette.py`, side walls only)

```
for each side wall: for z in (floor, ceiling):
    sweep x = x_model +- 0.30 m by 1 cm
    support = share of 400 line samples with gradient >= 0.08 across the line, within 2 px
    keep the line only if its peak >= max(p90 of sweep, 0.4)
    it disagrees if support(x_model) < 0.6 * peak
two disagreeing lines within 0.10 m -> move (conf = 1 - gap/0.2)
any other disagreement              -> ask (conf 0.3)
```

On the exam photo: **left → move to −1.083, conf 0.6; right → ask** (lines peak at 1.14 and 0.65). Extend to the back wall (rows), the ceiling height, and the four edges of each opening. A second trigger needs no lines: any item whose blocker is a wall after `solve` (`table` × `back_wall`). A validator for the room card: a wall point inside a later item box is `OCCLUDED_CLICK`; re-ask with those boxes shaded.

### Vocabulary

Keep the current room fields and add:

```json
"features": [
 {"type":"opening",   "wall":"back_wall", "box":[u0,v0,u1,v1], "depth":"shallow|to_stairs"},
 {"type":"half_wall", "wall":"back_wall", "box":[…]},
 {"type":"landing",   "row":v, "at":"stair_top"},
 {"type":"door",      "in":"<opening id>"}]
```

An opening is cut from the wall as up to four boxes (two jambs, lintel, sill). A door is a leaf inside an opening, never a box on a solid wall.

### Validator (rejects with a fix message)

- camera inside: `left < 0 < right`, width 1–8 m; ceiling 2.0–4.0 m
- opening inside its wall, at least 0.3 × 0.3 m, openings disjoint; recess depth 0.1–3 m
- landing z within 0.10 m of `n*h`; a flight reaching past `back` needs an opening covering its flank
- every door has an opening; every floor item stays inside room ∪ openings

### Recovery

`recalibrate` (move the wall) → re-ask the room with the predicted lines drawn in magenta over the photo → menu card on the failing region: "solid wall / opening / half wall / landing" → ask the human → degrade: keep the wall, tint the unexplained region magenta.

### Degenerate cases

Tile joints and beams parallel to a junction make false peaks (the right wall here). Occluded junctions give no peak: "no opinion", which must not read as "agrees" (conf 0.0). A wrong vanishing point shifts all four lines together: if both walls disagree in opposite directions, re-run calibrate before moving either. The moved wall must still pass the items: check `shared_cause` after it.

### Tests

Run now (`test_silhouette.py`, synthetic): a wall drawn at −1.00 is recovered within 2 cm; a correct wall is `ok`; lines that disagree give `ask`; a blank image gives no opinion. To add: an opening narrower than 0.3 m and a door with no opening are rejected; a rendered room with an opening, described without it, is flagged.

## Q3. Material

### The number

Per region, photo against render through the same camera, on the box shrunk 15% per side: `chroma` = distance of median Lab a,b; `tex` = |log2 ratio| of high-pass L standard deviation (σ=3); `coarse` = the same for blurred L (σ=4); `hi` = difference in the share of pixels with L above median+25. Score = max(metric / bar). **Fail when score > 2.** Each bar is the 95th percentile of the photo against itself shifted 6 px: chroma 3.16, tex 0.37, coarse 0.55, hi 0.03.

| Control, 12 hand-picked regions | Result |
|---|---|
| shifted self (must pass) | 0 of 48 fail |
| wrong region (must fail) | 130 of 132 fail |
| the current render | **11 of 12 fail**: shelf 12.9, blue_drum 9.2, pink_bin 6.7, red_sari 6.0; only tin_sheet passes (1.5) |

These controls show that it separates, not that a passing score looks right. Label 20 region pairs by eye before trusting the threshold. Texture period (FFT peak ratio, for wallpaper and weave) is not built. Roughness cannot be separated from lighting in one view, so `hi` only asks and never edits.

### Recovery order

1. **Gate placement first.** A misplaced region measures the wall behind it.
2. Code, 0 tokens: colour gain `c *= lin(photo_median)/lin(render_median)` clipped to [0.5, 2]; pattern scale from the period ratio.
3. Material card: the photo crop beside 3 rendered swatches, lettered; reply is a letter. Menus: recipe, scale {0.5, 1, 2}, wear {none, light, heavy}, finish {matte, satin, gloss}.
4. Ask the human. 5. Degrade to flat photo-median colour, listed in the report.

### Stairs as the template

A part declares `material_gates = [(statistic, bar, how the bar was measured)]` in its capability manifest. The test is the staircase's: the gate passes on the right recipe over 3 seeds, fails on a named wrong recipe, and transfers to a second crop.

### Degenerate cases

Regions under 24 px a side; glass and emitters; dark regions where chroma is noise (skip below L=15); printed labels (`ASTRA`) raising `tex`; a coloured bounce light that gain would bake into albedo (cap the gain, and apply only when the walls' chroma passes).

### Test

`test_material.py` runs `matgate.py`'s two controls as assertions (≤2 of 48 false, ≥95% detected) and requires the current `blue_drum` to fail.

## Q5. Video

### When it helps

Depth noise from two views is `√2·d²·σ_track/(f·B)`. From one floor row it is `d²·σ_point/(f·Δz)`, where Δz is camera height above the support. So video wins only when **B > √2·Δz·σ_track/σ_point**. With σ_track 0.5 px, σ_point 4 px (both assumed) and Δz 1.35 m, that is B > 0.24 m.

| d | B | σ, two views (f=850, 0.5 px) |
|---|---|---|
| 2.5 m | 0.3 m | 1.7 cm |
| 3.7 m | 0.3 m | 3.8 cm |
| 3.7 m | 1.0 m | 1.1 cm |

Its main value is where one view has no contact row: hanging, wall-mounted, hidden bottoms, openings and walls.

### Minimum

A 3 s clip with about 0.3–0.5 m of sideways motion. OpenCV only, already a dependency: track corners (LK), `findEssentialMat` and `recoverPose`, set scale from the floor plane at 1.35 m, `triangulatePoints`. Use the median depth of at least 8 tracks inside the item as the placement oracle, entered as a variant band of ±2σ.

`Camera` is level by construction, so each frame needs `R, t`: add them to `Camera` with identity defaults.

- **Keyframe pair:** largest baseline that keeps ≥60% of tracks and has homography residual > 1 px.
- **Material frame:** item most visible, then sharpest (Laplacian variance).
- **Occluded item:** frame with the largest unoccluded fraction of its predicted outline.
- **Card:** two crops labelled A and B, reply `{"box_a":[…],"box_b":[…]}`; reject if the box centres break the epipolar line by more than 8 px.

### Degenerate cases and test

Pure rotation (no parallax), forward motion (none near the epipole), texture-free walls, moving cloth (discard tracks with reprojection error > 2 px), no visible floor (no scale: ask one length). `test_video.py`, run now: synthetic noise matches the formula within 10%, and a homography fits pure rotation but not translation. To add: pose recovery on a synthetic clip with scale within 3%.

## Q6. Next exam

### Numbers and bars

| Measure | Now | Pass bar |
|---|---|---|
| intersections > 5 mm (primitive boxes, half-space walls) | 31 | 0, or each one a listed placeholder |
| outside room / floating without a shim | not measured | 0 |
| silent give-ups | possible | 0 |
| placeholders | none exist | ≤ 2 of 31 |
| mean overlap (Blender) | 0.862 | ≥ 0.85 |
| minimum overlap | 0.62 | ≥ 0.55 |
| wall lines: disagreeing and unasked | 2 walls (1 to move, 1 unclear), unnoticed | 0 |
| material regions failing | 11 of 12 (my regions) | ≤ 6 of 12 |
| edge F1 | 0.3825 | ≥ 0.42 (a target, not a prediction) |
| rejections per card | 0 of 38 | ≤ 0.1 with a real model |
| questions / approvals | 0 / 0 | ≤ 3 / report |
| tokens | 0 (blind) | 0 blind; ≤ 30k recovery with a model |
| seconds | 118 | ≤ 180 blind |

Also report, per card: rejections, seconds, tokens. Per class: found, fixed, degraded, open. Per item: intersections, outline overlap, material score. All come from the ledger and `report.json`.

A placeholder lowers overlap or material score; do not let it count as a pass for either.

### Order of work, one task per run

| # | Task | Test | Bar after it |
|---|---|---|---|
| 1 | `Failure`, ledger, honest gates (report only), F6 fix | gate reads 31 on today's spec | the number exists and fails |
| 2 | Q1 `place.py` and diffs | `test_placement.py`; F8: old tests unedited | ≤ 13 pairs |
| 3 | Q2 side walls and occluded click | `test_silhouette.py`; exam says move left, ask right | ≤ 11 pairs, 1 question |
| 4 | Q2 openings and alcove | validator tests; rendered opening detected | ≤ 2 pairs (prediction) |
| 5 | Q4 executors wired into `run` | four class fixtures | 0 pairs or placeholders |
| 6 | Q3 gate, then colour gain | `test_material.py` | ≤ 6 regions fail |
| 7 | Q5 | synthetic clip | depth σ ≤ 4 cm at 3.7 m |

Task 1 goes first because every later bar is read from it.
