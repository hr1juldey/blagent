# HITCH next checkpoint: architecture

26 Dec 2026 · @Hrijul Dey

## What the pixels say went wrong

Detail has nowhere to go: a card carries a box plus at most a label, wave count or item count, and nothing scores the inside of an item. The first render (blobs, ring wallpaper) is the harness output; it matches the middle mask panel. In the mask, red is photo-only, cyan render-only, white both.

| Finding | Measured | Cause |
| --- | --- | --- |
| Most false edges are one material | 74% of cyan lies in the back-wall rectangle, 27% of the frame | Ring wallpaper stands in for the real print |
| Edge score is low and mixed | Edge F1 0.43 at ±2 px | Material, lighting and geometry share one number |
| Small structure is absent | Drum edge recall 0.11, floor 0.14, right wall 0.16 | Label lettering, tile borders, window and door frame are not built |
| Dark hanging cloth is invisible | It sits at 4.26–5.78 m, behind the 4.25 m back wall | Side cloths are placed at 0.72 × wall x, so the wall move pushed it back; at the card’s wall it sits at 2.79–3.81 m |
| Window became a grey pipe | `window_shutter` is a `rod` card | No kind for an opening with a shutter |
| Colours are washed or shifted | Sari RGB 173,29,35 → 189,91,91; drum 1,148,222 → 31,163,183 | Albedo fitted without de-lighting or ownership |

The gate count cannot choose the wall. I reran `smith_core.py` with three left walls:

| Left wall x (m) | Source | Intersecting pairs |
| --- | --- | --- |
| −1.083 | Junction sweep | 11 |
| −0.823 | Room card | 13 |
| −0.65 | Corner read | 15 |

Of the 11 remaining pairs, 7 involve the ledge or pillar, which are architecture modelled as free items. One more is the dark cloth pushed through the wall.

`parts.py` and the full harness were not attached, so part behaviour here is read from `smith_core.py`. Blender was not run.

## 1. Where 3D common sense lives

Shape knowledge lives in the part library, perception in the card, and metric truth in the harness. The model never writes metres or depth, including `nudge`, which the expert cards use today.

| Layer | Owns | Receives → returns | Never does |
| --- | --- | --- | --- |
| Part library | Sub-structure, proportions, anchors, collision hulls | Parameters in metres → geometry, anchor frames, hulls, ID tags | Read the photo |
| Card vocabulary | Identity, box or points, attachment, material family, the part’s few declared asks | Crop + schema → one typed card | State metres, depth or coordinates |
| Harness | Camera, unprojection, fitting, placement, gates, recovery, renders, scores | Cards → scene + findings + fix cards | Invent identity |
| Model-written network | One missing part | Envelope, anchors, allowed nodes → a node graph | Call `bpy`, or place itself in the world |

**Room structure is its own vocabulary.** Walls, ledge, pillar, lintel, stairs, window and door cut or extrude the shell. Items collide against the shell; shell pieces are not item-tested against each other.

**A library part ships as:**

- Manifest: name, version, kinds it serves, parameters with units, ranges and defaults.
- Anchors: `rest`, `back`, `hang`, `fixed`, named in the part’s own frame.
- Asks: at most four fields the model can answer from pixels, such as `folds`, `rings` or `fringe: yes/no`.
- Hulls computed from the evaluated geometry. Today’s hand-mirrored boxes can drift from the builders.
- Tests: finite and non-empty mesh, inside its envelope across parameter ranges, anchors on the surface, triangle budget.
- Example renders: front, three-quarter and a parameter sweep.

`stairwell_scene.py` already holds most of this sub-structure: pleated cloth, fringe, wrapped label, corrugation, straws, rims and handles. Port those into manifested parts before writing new ones.

**Fallback order.** The harness triggers each step from a per-item score inside that item’s visible mask: silhouette overlap, edge F1 and colour error. The model does not decide that it failed.

![Diagram: Each failed score moves one rung down the ladder (fallback order · 4 rungs)](outside_review_images/chart-7d1bad5fbecf233a.png)

+ Library part · defaults + card asks
+ Parameter fit · harness, 2 rounds
+ Model network · sandboxed, 2 tries
+ Human · one question + image
+ Passes gates and item score: accept and record which rung (highlighted)
+ Library part → Parameter fit
+ Parameter fit → Model network
+ Model network → Human
+ Library part → Passes gates and item score: accept and record which rung
+ Parameter fit → Passes gates and item score: accept and record which rung
+ Model network → Passes gates and item score: accept and record which rung
+ Human → Passes gates and item score: accept and record which rung

A model-written network is a JSON graph over the library’s primitives (box, frustum, tube, slab, corrugated, blob, straws, text, cloth, instance, mirror). It runs sandboxed and must pass the part tests. It enters the library only after a human reviews it and it works on three separate instances. If every step fails, keep the best proxy and mark it unresolved.

## 2. Surfaces versus objects

A surface may sample a pixel only after geometry has given that surface the pixel. Fabric is always an object, never a material of the wall behind it.

1. **Camera and shell.** Planes, openings and structure.
2. **Full inventory.** Every hanging, leaning and resting thing gets a card. Cloth carries an outline polygon and a hang line, not only a box.
3. **Place and gate.** Geometry only, in neutral grey.
4. **ID, depth and normal passes** from the fitted camera.
5. **Ownership map.** A pixel belongs to a surface when the ID pass and the photo mask agree. Drop a few pixels at every boundary.
6. **Orphan check.** Inside each surface’s pixels, find compact regions whose colour or pattern is an outlier. Each is a suspected missing object: ask the model, and fit nothing from it.
7. **De-light.** Render the grey scene under an estimated sun, sky and fill. Divide linear photo colour by that shading, with a floor on the divisor to limit noise in dark areas.
8. **Fit material** from owned, de-lit pixels only. Rectify to the surface plane; take the tile from the largest clean patch.
9. **Render and compare per surface**, inside the ownership mask.
10. **Fill unseen areas** from the same surface’s statistics and tag them `invented`.

Step 6 is what stops the sari. If the sari has no object, the ID pass alone would assign its pixels to the wall.

A surface with too little support takes its family default and is flagged. Starting thresholds, to be tuned: 2,000 owned pixels, and a clean patch holding two pattern repeats. Cloth patterns are fitted the same way, in the cloth’s own UV space.

## 3. A room behind an opening

Depth is measurable only where the photo shows an inner face; darkness alone does not give it. Today the harness assigns every `shallow` opening 0.6 m.

A visible jamb or sill face does give depth. For a jamb at lateral offset x, wall distance d, depth D and focal length f, its width is f·x·(1/d − 1/(d+D)) pixels. For this opening’s left edge (x = −0.57, d = 4.25), 0.6 m shows as about 14 px and 1.5 m as about 30 px. Near 0.6 m, a ±2 px reading is about ±0.1 m.

| Who | Supplies | Rule |
| --- | --- | --- |
| Harness measures | Opening rectangle, jamb and sill widths, floor or shelf contacts of things inside, brightness ratio to the same wall outside | An inner edge gives depth with an error bar; contents give a minimum depth |
| Model is asked | Is this an opening, a painted panel or a shadow? What stands inside? Which drawn line is the inner back edge, or none? | Picks and names; no numbers |
| Human is asked | How deep: shelf (under 0.5 m), cupboard (0.5–1 m), or room (over 1 m)? | Only if no edge is visible and depth changes the picture |

**Test before asking.** Render the shallowest and deepest candidates. If the photo view barely differs, keep the default, tag it `assumed`, and ask nothing.

**Darkness comes from light, not paint.** Build the recess, give it the albedo of its visible material, and let occlusion darken it. Then tune one interior fill light to the measured ratio. Here the reported greys are 0.323 inside and 0.482 outside, roughly 0.43 in linear light. That ratio mixes material and light, so it stays an appearance fit, not evidence of depth.

The detector’s box on this photo holds a rack, shoes and a patterned panel. Confirm with the model what it is before cutting the wall.

## 4. Recovery as the product

A measurement must report how much of its evidence was visible, and gates may veto a choice but never elect one.

The junction sweep has no occlusion mask. Over its search range, a median 5% of the left floor line lies outside the item boxes, and at most 27%. It was still scored as evidence and moved the wall. With a 50% visibility rule, that line gives no opinion; one remaining line cannot move a wall.

| Situation | Decided by | Action |
| --- | --- | --- |
| Two independent lines, each ≥ 50% visible, agree within 0.10 m | Harness | Commit, reversibly |
| A line under 50% visible | Harness | No opinion; it cannot vote |
| One visible line, or visible lines disagree | Model | Pick A, B, C or none on a crop |
| Model says none, is unsure, or contradicts a committed measurement | Human | One question with the image |
| Solver blames one wall for several misfits | Model, then human | Re-ask that wall; do not move it on gate counts |
| Room-card click falls inside an item | Model | Point again on visible wall |
| Candidates render almost identically | Harness | Keep default, tag `assumed`, ask nothing |
| Item still intersects after the solver | Harness | Check structure versus item, then fix card to the model |

**Question budget.** Rank open questions by pixels changed × items affected, and ask the top one. Store the answer as a locked constraint that no later sweep can overwrite.

**The one question for this photo:** “Where does the left wall meet the wallpapered back wall: A, B, C or none?”

![Back-left corner of the photo with candidate lines A, B and C](outside_review_images/image-39d46eb018f469ea.png)

| Line | Column | Left wall x at 4.25 m | Source |
| --- | --- | --- | --- |
| A | 109 | −1.08 | Junction and column sweeps |
| B | 160 | −0.82 | Room card |
| C | 195 | −0.65 | Corner read |

**Answered: the corner is B, column 155.** The print is a sari on a rope, not wallpaper, so it gives no bound on the back plane. Lock the column, not x: column 155 is −0.85 m at 4.25 m and −0.98 m at 4.88 m.

## 5. The model side

Train the 4B to fill and repair cards, not to write networks. Network writing stays with a larger model, offline, and feeds the reviewed library.

One example is one call and its correct reply:

```json
{"task": "locate",
 "images": ["crop.png", "room_overlay.png"],
 "context": {"schema": "card-1", "kind": "cloth", "known_anchors": ["back_wall", "left_wall", "line_1"]},
 "reply": {"id": "c3", "kind": "cloth", "outline": [[148,291],[171,303],[168,590],[150,585]],
           "on": "line_1", "attach": "hangs", "material": "printed_fabric", "asks": {"folds": 2, "fringe": true}},
 "verdict": {"gates": [], "item_score": {"mask_iou": 0.0, "edge_f1": 0.0}, "origin": "synthetic"}}
```

The scores are placeholders for measured values.

**The harness makes the data from its own rooms:**

- **Self-rendered rooms.** Random shell, library parts, materials, lights, clutter and camera. The ID pass gives exact boxes, outlines and occlusion.
- **Perturbed replies.** Shifted box, wrong anchor, wrong kind, missing item. Run the gates; the target is the corrected card, given the finding.
- **Fix trajectories.** Card, finding, fix card, new reply, until clean. Keep only runs that converge.
- **Abstentions.** Hide the wall line or inner edge; the correct reply is `none`. Without these the model learns to guess.

A label is kept only if the true card passes the same gates and item scores. A perturbation that passes them is either within tolerance or exposes a missing gate; log it, and do not train it as an error.

Synthetic-to-real is the main risk. Hold out this photo and hand-label a few dozen real rooms for evaluation only. Report first-reply gate pass, field accuracy, fixes to convergence and how often `none` is correct.

**Freeze first, in this order:**

1. Pixel, axis and unit conventions.
2. Card schema and kind vocabulary, versioned.
3. Manifest format, anchor names and each part’s asks.
4. Finding codes, fix-card wording and gate thresholds.
5. Item scores and ownership rules.
6. Generator version, seeds and held-out split.

Part internals stay free to change while the manifest and tests hold.

## Build order and exit gates

Do the measurement fixes first, because every later score and training label depends on them.

| Stage | Build | Exit gate |
| --- | --- | --- |
| 1 | Sweep visibility, ledge and pillar as structure, window kind, ID pass, per-item scores | Dark cloth is in front of the wall; no unexplained wall move; scores reported per item |
| 2 | Manifests; port sub-structure from `stairwell_scene.py` | Every kind in the exam passes part tests and has example renders |
| 3 | Ownership map, orphan check, de-light, material fit | No hanging object’s pixels enter a wall material |
| 4 | Decision table and single-question flow | Every committed measurement states its visible share |
| 5 | Freeze, then generator | Ground-truth cards from synthetic rooms pass the gates |
| 6 | LoRA on the 4B | Beats the untrained 4B on held-out real rooms |

## Wiring 1: back wall depth and focal length

4.25 m is wrong: floor row 660 is open floor among the shoes. The floor runs on under the table to about row 625, which is **4.88 m** (4.81–4.97 for ±4 px). That is the back face under the ledge. The wall behind the sari is hidden, so keep it `assumed`. 4.62 m is closer but was hand-set, not measured.

| Evidence (f 850, h 1.35, horizon 390) | Reading | What it fixes |
| --- | --- | --- |
| Floor junction under the table | Row 625 | Depth 4.88 m |
| Stone under the drum | Front foot row 693 | 3.79 m; drum radius 0.265 m, so its back is near 4.32 m (±0.1) |
| First riser foot | Row 806 | 2.76 m |
| Nosings crossing the horizon | Between nosing 7 (row 404) and 8 (row 373) | Rise 0.178 m, independent of f |
| Nosing and riser spacing | Fit residual 4–6 px | Going 0.25–0.40 m by subset: too loose to fix f |
| Drum’s bottom arc | Half-width 50.5 px, sag 16.4 px | f 836, but 580–930 fit almost as well |
| Converging lines | Vanishing point | Nothing about f |
| Landing and door | Rows 2–3 px apart, door cropped | No usable constraint |

**The photo does not fix f.** With one finite vanishing point, f only stretches depth. Heights and sideways positions come from h and the horizon. To fix f, supply one length that runs in depth (first riser to back wall, by tape) or the lens metadata.

Check your blind path: `calibrate()` defaults to `fov_deg=43`, which gives f = 1141, not 850.

Remove the clamp in `frame()` that pulls floor items forward of the back wall. It hides depth contradictions. With corner B, moving the floor row from 660 to 625 in a rerun of `smith_core.py` drops intersecting pairs from 13 to 5. That is consistent with the fix, though gate counts alone do not prove it. The worked figures in sections 3 and 4 above still use 4.25 m.

## Wiring 2: the per-item score

Align first, then score, so a misplaced part is not mistaken for a badly shaped one. M is the item’s photo mask (needs an `outline` on the card). V is its visible pixels in the ID pass.

```python
t*     = argmax over |dx|,|dy| <= 12 of IoU(M, shift(V, (dx,dy)))   # apply t* to render and ID
IoU    = |M & V| / |M | V|
Omega  = dilate(M | V, 3)
Ep, Er = edges(photo) & Omega, edges(render) & Omega       # sobel()/4 magnitude >= 0.18
P      = |Er & dilate(Ep, 2)| / |Er|
R      = |Ep & dilate(Er, 2)| / |Ep|
F      = 2PR / (P + R)
W      = erode(M & V, 2)
dE     = mean over q in {25,50,75} of norm(Lab_q(photo[W]) - Lab_q(render[W]))   # per channel
```

`dilate(A, n)` uses a square of side 2n+1. If |t\*| > 3 px, fix the pose and rescore before any rung.

| Check, in this order | Route |
| --- | --- |
| Visible M under 400 px, or under 30% of the whole item | Unscored; keep the library part |
| IoU < 0.40 | Back to the card: wrong kind or anchor |
| Gates pass, IoU ≥ 0.80, F ≥ 0.45 | Accept the library part |
| IoU < 0.80 or F < 0.45 | Parameter fit, at most 2 rounds; stop early if gain < 0.02 |
| After fit, IoU < 0.70 or F < 0.30 | Model network, at most 2 tries; keep one only if it gains 0.05 |
| After network, IoU < 0.60 or F < 0.20, and M ≥ 1,500 px | Human |
| ΔE > 10 | Material fit only; never a geometry rung |

Rank candidates by S = 0.5·IoU + 0.35·F + 0.15·max(0, 1 − ΔE/30). For thin items (2·area/perimeter < 8 px), replace IoU with the F formula on outline pixels at 3 px.

The thresholds are starting values. On the current render, using card boxes instead of masks, F is 0.83 for the basin, 0.55 table, 0.21 drum, 0.12 shelf and 0.07 bag. Tune on 30 hand-judged items once ID masks exist.

## Wiring 3: shell data and collision

Free space is the room's half-spaces plus cuts. Blockers are the walls outside the cuts, added solids, leaves and other items. Metres: x right, y depth, z up.

```json
{"shell": "1",
 "camera": {"f": 850, "vx": 325, "vy": 390, "h": 1.35, "f_state": "assumed"},
 "features": [
  {"id":"floor","type":"wall","plane":{"axis":"z","at":0,"inside":1},"state":"assumed"},
  {"id":"left_wall","type":"wall","plane":{"axis":"x","at":-0.98,"inside":1},"px":{"u":155},"state":"human","lock":"px"},
  {"id":"right_wall","type":"wall","plane":{"axis":"x","at":0.95,"inside":-1},"state":"assumed"},
  {"id":"back_wall","type":"wall","plane":{"axis":"y","at":4.88,"inside":-1},"px":{"v":625},"state":"measured"},
  {"id":"ledge","type":"ledge","host":"back_wall","op":"add","box":[-0.98,4.60,1.50, 0.54,4.88,1.63],"px":[55,338,424,362],"state":"assumed"},
  {"id":"pillar","type":"pillar","host":"back_wall","op":"add","box":[0.44,4.60,0.00, 0.54,4.88,2.65],"px":[406,150,424,500],"state":"assumed"},
  {"id":"door_lintel","type":"lintel","host":"upper_wall","op":"add","box":[0.55,5.35,2.90, 1.00,5.45,3.00],"state":"assumed"},
  {"id":"flight","type":"stairs","op":"add","n":11,"d1":2.76,"rise":0.178,"going":0.25,"x":[0.51,0.93],"landing":0.54,"state":"assumed"},
  {"id":"window","type":"window","host":"right_wall","op":"cut","box":[0.95,3.13,1.51, 1.17,3.82,2.06],
   "leaf":{"hinge":"top","open_deg":29,"thick":0.03},"state":"assumed"},
  {"id":"upper_door","type":"door","host":"upper_wall","op":"cut","box":[0.55,5.45,1.96, 1.00,5.60,2.90],
   "leaf":{"hinge":"left","open_deg":0,"thick":0.04},"px":[424,135,484,315],"state":"assumed"}
 ]}
```

`box` is \[x0,y0,z0,x1,y1,z1\]. `upper_wall` is a wall entry you add once its depth is known. Values marked `assumed` are placeholders to refit.

| Type | Operation | Supports items | Accepts attachment | Blocks |
| --- | --- | --- | --- | --- |
| wall, floor | Plane | Floor only | Sides: fixed, back | Yes |
| ledge, lintel | Add | Top face | Front: fixed; underside and edge: hang | Yes |
| pillar | Add | No | Sides: fixed | Yes |
| stairs | Add, one prism per tread | Each tread top | Flanks: lean | Yes |
| window, door | Cut plus leaf | Sill or threshold | Frame: fixed | Leaf only; the cut frees space |

- **Support:** |item bottom − face top| ≤ 5 mm, and the item's footprint centre lies on the face.
- **Blocker:** minimum-axis overlap > 5 mm.
- **Cut:** removes its box from the host only. An item centred inside is tested against the recess faces.
- **Shell against shell:** never tested.
- **Ropes** stay items; cloth anchors to a rope's line.

## Wiring 4: ownership and orphan check

Render the ID pass at photo size (675×899), one sample, no anti-aliasing.

```python
own_surface[s] = erode(ID == s, 6) & ~dilate(union(M_i), 3)
own_item[i]    = erode((ID == i) & M_i, 2)          # erosion 0 if 2*area/perimeter < 8 px
light_px[s]    = own_surface[s] & (0.02 < Y < 0.98) & ~dilate(orphans, 8)
```

Six pixels on surfaces absorbs much of a geometry error of up to 10 px; the photo masks must cover the rest.

**Orphan statistic**, per surface:

1. Take 16 px patches at stride 8 with at least 75% owned pixels.
2. Features: mean L, a, b and the standard deviation of L.
3. Remove a robust (Huber) plane in x, y from L, a, b, which takes out the lighting gradient. Centre the fourth feature on its median.
4. Scale each by 1.4826·MAD, with floors 4, 3, 3, 4.
5. z = root mean square of the four scaled residuals. A patch is an outlier if z > 2.0.
6. Mark each outlier’s central 8×8. A connected region of 600 px or more is an orphan candidate: ask the model what it is.

I tried it on three rectangles of your photo, without item masks, so real objects should be flagged. At z > 2.0 it found the broom area and the shutter on the right wall, two left-wall objects, and the grey towel. It missed the white pipe on the white wall. Without step 3 it missed the shutter. The threshold was chosen on this photo, so confirm it on others.

**It cannot see a majority orphan.** On the rectangle filled by the sari, the sari becomes the reference and is never flagged. So before the first fit of any surface, show the model the owned region and ask: plaster, paint, brick, tile, hanging fabric or object? Fabric or object means it is not that surface; make it an item.

**Wiring:** emit one 8-bit label image (0 = unowned, else surface ID) and the orphan list with boxes. Your R6 is not defined in what I have, so check that this is the input it expects.
