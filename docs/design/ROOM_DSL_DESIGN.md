# ROOM_DSL_DESIGN: the house as text, a thin front over the three files

Room E, 27 Dec 2026. Design only: nothing written, nothing run. The numbers below were read from
`out/room/` at version 11 of the parts file and line 222 of the claims file.

## 0. The lesson, the rule, the test of the rule

**The lesson (Eidograph, 22 Dec):** a language was designed before it could reach the kernel, and
weeks went into connecting the two. The language became a second thing to keep true.

**Here the kernel exists already.** Three files in `out/room/` and the typed functions over them:

| file | what it holds | who writes it today |
|---|---|---|
| `model_parts.json` | the blocks: 26 parts, each `id, asset, at, yaw, params`, with `kind, assumed, adopted, note` | the parts writer (`room_driver.py` 209-210: load, change, version + 1, `json.dump(indent=1)`) |
| `tree.json` | the filing: `House` → 6 assemblies → the mass ids | by hand so far (no writer in the driver) |
| `claims.jsonl` | append-only claims, one JSON per line, last line per id wins, `"superseded": true` retires | `H.append_claim` (one line), from `answer()`, `construction_for`, `rederive_claims`, `valley_claims`, `adopt_live_edits` |

**The rule.** The text is a view of the files and an edit surface for them. It defines no verb, no
key, no default and no number that the files do not hold. The cycle (`python -m blagent.smith.cycle`)
never reads it.

**The test of the rule.** Files → text → files gives the same world (section 4). If the text could
hold something the files do not, or the files something the text cannot say, that test fails.

## 1. The grammar

### 1.1 Four line types, one per kind of thing the files hold

| line | says | writes | shape |
|---|---|---|---|
| **part** | one block of `model_parts.json` | the parts file, whole | `<asset> <id> at <x> <y> <z> <params…> [yaw N] [kind word] [assumed w…] [adopted] [note text]` |
| **group** | one assembly of `tree.json` | the tree, whole | `group <root>/<assembly>: <mass id>…` |
| **opening** | one window or door claim | one line of `claims.jsonl` | `window\|door <id> on <face> at u U v V W w H h d D <inputs…> color #hex [adopted]` |
| **construction** | one walls, shingle, plank, frame, rail, gable or stair claim | one line of `claims.jsonl` | `<verb> <id> on <element> <inputs…> color #hex` |
| **remove** | take one back | one supersede line, or the parts file without it, or the tree without the assembly | `remove <id>` |

Every claim line names its id: the id is what the write is keyed by (last line wins per id), so it is
said, never derived. The verb is the file's own word. A part's verb is its `asset` (`mass`,
`roof_slab`, `gable`, `stair`); a construction's verb is one of `CONSTRUCTIONS` (`shingle, tile,
plank, frame, rail, walls, gable, stair`); an opening's is `window` or `door`. Every parameter name
is the file's key, verbatim (`w d h`; `length span rise`; `run width rise steps`; `W H t Frame
Mullions PaneT Hinge BarAt Leaf Boards`; `N t Post`). Capitalisation is the file's.

### 1.2 The whole grammar

```
listing       := line*
line          := blank | comment | part | group | opening | construction | remove
comment       := '#' text-to-end-of-line
part          := ('mass'|'roof_slab'|'gable'|'stair') id 'at' num num num pairs
                 ['yaw' num] ['kind' word] ['assumed' word+] ['adopted'] ['note' text-to-end-of-line]
group         := 'group' path ':' id+                                   path: the text up to ':', root '/' assembly, spaces allowed
opening       := ('window'|'door') id 'on' face 'at' 'u' num 'v' num 'W' num 'H' num 'd' num pairs 'color' hex ['adopted']
construction  := verb id 'on' element pairs 'color' hex                 verb in CONSTRUCTIONS; a shingle's or tile's slope is its id's last letter
remove        := 'remove' id
pairs         := (key value)*                                                key: a key of that verb in the files
value         := num | hex        num: a decimal in metres (an 'm' may follow a length and is dropped);
                                 counts and degrees are bare (N, Steps, Mullions, Boards, Hinge, yaw)
face          := mass '/f'0..5     element := mass | face | mass '/e'0..11 | mass '/v'0..7
```

That is all. There is no expression, no reference, no repetition, no condition (section 6).

### 1.3 The words

- `at x y z` is the file's `at`: the centre in x and y, the **bottom** in z. The control mesh builds
  `lo = (x − w/2, y − d/2, z)`, `hi = lo + (w, d, h)` for every asset (`elements.py` 60-72).
- `on` names an element of the control mesh as the files do: faces `f0 -x, f1 +x, f2 -y (front),
  f3 +y, f4 -z, f5 +z (top)`, edges `e0..e11`, vertices `v0..v7`. A construction that takes a mass
  is said on one of its faces as the file has it (`walls on long_wall/f2`, `shingle on long_roof/f5`).
- `at u U v V` is the opening's place on its face: u along the face, v up it, both 0..1 of the face.
- A number is written as the file holds it (`repr` of the float): `7.800000000000001` is not `7.8`.
  Typing `7.8` is a change of one line, by 1e-15, and is written as such.
- `assumed x y`, `adopted`, `kind floor`, `note …` are the part's own provenance fields
  (`assumed`: the dimensions a measurement could not reach; `adopted`: a hand edit was adopted;
  `kind`: the floors). An opening may carry `adopted` the same way.
- A blank line and a `#` line are nothing. The printer emits them for reading only.

### 1.4 The house as it reads today (53 sentences: 6 groups, 26 parts, 6 openings, 15 constructions)

```
# --- the filing (tree.json) ---
group House/Long wing: long_base long_wall
group House/Tall wing: tall_wall_ground tall_wall_upper footing4 footing5 footing6
group House/Porch: porch_deck side_deck side_footing1 side_footing2 footing1 footing2 footing3 post1 post2 post3 steps
group House/Roofs: long_roof long_roof_gable tall_roof tall_roof_gable
group House/Floors: floor_long floor_tall floor_upper
group House/Site: ground

# --- the blocks (model_parts.json), under their group ---
# Long wing
mass long_base at 7.0885 14.7638 0 w 7.8 d 4.9693 h 1.3948 assumed x adopted
mass long_wall at 7.0885093490111135 14.763890485771599 1.3947842013822296 w 7.800000000000001 d 4.969283058873234 h 3.5088999326288732 assumed h
# Tall wing
mass tall_wall_ground at 13.885 13.345 1.51 w 6.327 d 7.807 h 1.93 assumed y h
mass tall_wall_upper at 13.885 12.425 3.44 w 6.327 d 9.65 h 2.67
mass footing4 at 10.7733 16.9985 0 w 0.5 d 0.5 h 1.26 note the back piers of the tall wing: the front three copied to the back wall (the owner, 27 Dec: the reference built them; a floor needs its supports)
mass footing5 at 13.6842 16.9985 0 w 0.5 d 0.5 h 1.26 note the back piers of the tall wing: the front three copied to the back wall (the owner, 27 Dec: the reference built them; a floor needs its supports)
mass footing6 at 16.7867 16.9985 0 w 0.5 d 0.5 h 1.26 note the back piers of the tall wing: the front three copied to the back wall (the owner, 27 Dec: the reference built them; a floor needs its supports)
# Porch
mass porch_deck at 13.75 8.3443 1.26 w 6.503 d 2.1925 h 0.25 assumed y adopted note trimmed to the ground wall's outer face (it ran 26 cm under the wall and met the interior floor's planks)
mass side_deck at 9.0982 10.99 1.26 w 2.796 d 3.02 h 0.25 assumed x adopted
mass side_footing1 at 7.95 9.73 0 w 0.5 d 0.5 h 1.26 adopted
mass side_footing2 at 10.47 12.25 0 w 0.5 d 0.5 h 1.26 adopted
mass footing1 at 10.7733 7.5693 0 w 0.5 d 0.5 h 1.259 adopted
mass footing2 at 13.6842 7.443 0 w 0.5 d 0.5 h 1.259 adopted
mass footing3 at 16.7867 7.4514 0 w 0.5 d 0.5 h 1.259 adopted
mass post1 at 10.7733 7.5693 1.511 w 0.35 d 0.35 h 1.929 assumed x y adopted
mass post2 at 13.6842 7.443 1.511 w 0.35 d 0.35 h 1.929 adopted
mass post3 at 16.7867 7.4514 1.511 w 0.35 d 0.35 h 1.929 adopted
stair steps at 9.469235117460533 8.75 0 run 2.058 width 1.46 rise 1.51 steps 8 yaw 0
# Roofs (a `gable` block is the 0.2 m slab that marks the gable's plane; the wall on it is said below)
roof_slab long_roof at 6.6102 14.765 4.9 length 8.2205 span 6 rise 3 yaw 0 assumed far note ends at the tall wall's outer face (it ran 28 cm into the tall wing)
gable long_roof_gable at 2.5 14.765 4.9 length 0.2 span 6 rise 3 yaw 0 assumed gable
roof_slab tall_roof at 13.885 13.22 6.11 length 12.1 span 8.14 rise 4.07 yaw 90
gable tall_roof_gable at 13.885 7.17 6.11 length 0.2 span 8.14 rise 4.07 yaw 90 assumed gable
# Floors
mass floor_long at 7.0885 14.7639 1.3958 w 7.398 d 4.5673 h 0.1142 kind floor note the ground floor of the long wing: a timber platform on the stone base, flush with the decks
mass floor_tall at 13.885 13.345 1.26 w 5.925 d 7.405 h 0.25 kind floor note the ground floor of the tall wing: a platform on the footings at the deck level
mass floor_upper at 13.885 12.425 3.441 w 5.925 d 9.248 h 0.249 kind floor note the upper floor inside the tall wing, on the beam level (the posts top at 3.40)
# Site
mass ground at 9.5 14.5 -0.02 w 60 d 60 h 0.02 note the ground plane (the owner, 27 Dec): its top at z 0, everything stands on it

# --- the openings (claims.jsonl) ---
window window_1798354065544 on long_wall/f2 at u 0.33 v 0.386 W 1.0 H 1.3 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 0 BarAt 0.5 color #15110c adopted
window window_long_2 on long_wall/f2 at u 0.68 v 0.386 W 1.0 H 1.3 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 1 BarAt 0.5 color #15110c
window window_upper_1 on tall_wall_upper/f2 at u 0.3 v 0.35 W 0.55 H 0.95 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 0 BarAt 0.5 color #15110c
window window_upper_2 on tall_wall_upper/f2 at u 0.55 v 0.35 W 0.55 H 0.95 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 1 BarAt 0.5 color #15110c
door door_long on long_wall/f2 at u 0.85 v 0.332 W 0.85 H 2.0 d 0.12 t 0.2 Frame 0.06 Mullions 0 PaneT 0.0 Leaf 0.045 Hinge 1 Boards 7 color #3a2a1a
door door_tall on tall_wall_ground/f2 at u 0.3 v 0.505 W 0.95 H 1.86 d 0.12 t 0.2 Frame 0.06 Mullions 0 PaneT 0.0 Leaf 0.045 Hinge 0 Boards 6 color #3a2a1a

# --- the constructions (claims.jsonl) ---
walls walls_long_wall on long_wall/f2 N 5 t 0.2 Post 0.2 color #5e524a
walls walls_tall_wall_ground on tall_wall_ground/f2 N 4 t 0.2 Post 0.2 color #5e524a
walls walls_tall_wall_upper on tall_wall_upper/f2 N 4 t 0.2 Post 0.2 color #5e524a
shingle shingle_long_roof_A on long_roof/f5 color #d1bba8
shingle shingle_long_roof_B on long_roof/f5 color #d1bba8
shingle shingle_tall_roof_A on tall_roof/f5 color #d1bba8
shingle shingle_tall_roof_B on tall_roof/f5 color #d1bba8
plank plank_floor_long on floor_long/f5 color #a89a82
plank plank_floor_tall on floor_tall/f5 color #a89a82
plank plank_floor_upper on floor_upper/f5 color #a89a82
plank plank_porch_deck_f5 on porch_deck/f5 color #a89a82
plank plank_side_deck_f5 on side_deck/f5 color #a89a82
gable gable_long_roof_gable on long_roof_gable/f2 color #5e524a
gable gable_tall_roof_gable on tall_roof_gable/f2 color #5e524a
stair stair_steps on steps/f2 color #8f7d62
```

Every sentence above is a line of one of the three files with its quotes removed. The order is the
tree's (the printer's choice; the files compare order aside, section 4). Ids are the file's, stamps
and all (`window_1798354065544` is a message stamp; `plank_floor_long` predates the face suffix
that `construction_for` gives a plank today, `plank_porch_deck_f5`). Because the id is said, the
compiler never derives one, and a rename is `remove` plus one new line, which re-derives the same
origin from the same u and v.

### 1.5 What the listing does not say, and why it need not

These numbers are in the files but are **derived**: a function computes them from the blocks at
every cycle, so the text never carries them (to carry them would be a second copy that can go stale).

| in the file | on | written by | from |
|---|---|---|---|
| `origin`, `axes` | every opening | `rederive_claims` (144-148) | u, v on the face |
| `origin`, `axes`, `L`, `W` | plank | `rederive_claims` (149-152) | the face |
| `origin`, `axes`, `L`, `S`, `R`, the nine `Carve*` keys, `CarveAx0..2`, `CarveObj`, `carve` | shingle | `rederive_claims` (153-158), `valley_claims` | the roof box; the partner roof |
| `Cx Cy Cz L D H` | walls | `rederive_claims` (140-142) | the block's box |
| `Run Rise Width`, `lo` | stair | `rederive_claims` (143) | the block's box |
| `Steps`, `Rail`, `Thick` | stair | `construction_for` (249-250): `Steps = round(height / 0.19)`, `Rail 0.95`, `Thick 0.08` | constants and the box; the function reads no parameter for them, so the sentence has none |
| the gable spec (`base z0 zc zr t yaw c0 c1 along0 along1`), twice (`inputs` and `gable`) | gable | `construction_for` (233-246) at claim time | the roof's and the wall's boxes |
| the eight `strip` claims of the valley | long_roof, tall_roof | `valley_claims` | the two roofs |
| `shell`, `construction` | constructions | the verb | walls, gable, stair are shells; the rest are not |

Hand check on today's files (arithmetic on the file's numbers, nothing run): both gable specs,
the window `window_1798354065544`'s adopted origin `[5.7625, 12.2792, 2.7492]` from u 0.33 v 0.386,
the stair's 8 steps and the walls' N 5 and 4 all come out of these formulas as the file holds them.
So the live folder sits at the cycle's fixed point, which is what section 4 needs.

## 2. The compile rule

### 2.1 One sentence, one write, through the functions that exist

| line | the sentence fills | the fixed fields the writer adds | the existing function | the one write |
|---|---|---|---|---|
| part | `id, at, params, kind, assumed, adopted, note`; `yaw` when said (a mass's is 0) | `asset` = the verb | the parts writer (`adopt_live_edits` 209-210: load, replace or append the part with that id, version + 1, `json.dump(indent=1)`) | `model_parts.json`, whole |
| group | the assembly's mass list, in order | the root (`House`) | none today; the writer is the file's present format: `json.dump(tree, indent=1)` | `tree.json`, whole |
| opening | `id, on, at{u,v}, size{w,h,d}, inputs, color, adopted` | `asset` = the verb, `construction: true`; `size.w = W`, `size.h = H` (the file's two copies of one number, as `answer()` keeps them) | gate: `mesh.resolve(claim)`; then `H.append_claim` | one line |
| construction | `id, on`, the inputs keys the verb's function reads (`walls`: `N t Post`; `shingle`: `TileW`; `plank`: `PlankW`; `frame`: `N`; `rail`: `H Thick`; `stair`, `gable`: none); `color` | `asset, construction: true, shell` (true for walls, gable, stair; false for the rest), the claim-time numbers the function computes | `construction_for(k, about, params)` with `about = dict(element=on, kind=face|edge|mass)`; for shingle and tile its two results are told apart by the said id's last letter; the said `id` replaces the function's own; then `H.append_claim` | one line |
| remove | the id | `superseded: true` for a claim | a claim id → `H.append_claim(dict(id, superseded=True))`; a part id → the parts writer without it; an assembly → the tree writer without it | one line, or one file |

After the write the compile is over. `origin`, `axes` and the rest of 1.5 are appended by
`rederive_claims` and `valley_claims` when the cycle runs, exactly as they are today for a plank
(claims lines 44-46 said, 47-49 derived). The compiler computes no geometry; it says what was said.

Two lifts this needs in the existing code, so that the compiler defines nothing (no behaviour changes):
the opening dict that `answer()` builds inline (316-322) becomes a function `opening_claim()` both
call; the parts write inside `adopt_live_edits` becomes `write_parts()` both call.

### 2.2 Three sentences compiled by hand

**A part.** `mass post1 at 10.7733 7.5693 1.511 w 0.35 d 0.35 h 1.929 assumed x y adopted`
replaces the part `post1` and writes `model_parts.json` whole, version 12, with this part:

```json
{"id": "post1", "asset": "mass", "at": [10.7733, 7.5693, 1.511], "yaw": 0, "assumed": ["x", "y"], "params": {"w": 0.35, "d": 0.35, "h": 1.929}, "adopted": true}
```

**An opening.** `door door_tall on tall_wall_ground/f2 at u 0.3 v 0.505 W 0.95 H 1.86 d 0.12 t 0.2
Frame 0.06 Mullions 0 PaneT 0.0 Leaf 0.045 Hinge 0 Boards 6 color #3a2a1a` passes `resolve` (0.95 ≤ the
face's 6.327, 1.86 ≤ its 1.93) and appends line 223:

```json
{"id": "door_tall", "on": "tall_wall_ground/f2", "asset": "door", "construction": true, "at": {"u": 0.3, "v": 0.505}, "size": {"w": 0.95, "h": 1.86, "d": 0.12}, "inputs": {"W": 0.95, "H": 1.86, "t": 0.2, "Frame": 0.06, "Mullions": 0, "PaneT": 0.0, "Leaf": 0.045, "Hinge": 0, "Boards": 6}, "color": "#3a2a1a"}
```

The next cycle's `rederive_claims` appends the same claim with `"origin": [12.6196, 9.4415, 2.4847]`
and its axes: the file's live line 120.

**A construction.** `walls walls_tall_wall_upper on tall_wall_upper/f2 N 4 t 0.2 Post 0.2 color
#5e524a` is `construction_for('walls', dict(element='tall_wall_upper/f2', kind='face'), dict(N=4,
t=0.2, Post=0.2))`, whose one dict is appended (its id happens to be the said one):

```json
{"id": "walls_tall_wall_upper", "on": "tall_wall_upper/f2", "inputs": {"Cx": 13.885, "Cy": 12.425, "Cz": 4.775, "L": 6.327, "D": 9.65, "H": 2.67, "t": 0.2, "Post": 0.2, "N": 4}, "color": "#5e524a", "construction": true, "shell": true}
```

`shingle shingle_long_roof_A on long_roof/f5 color #d1bba8` calls `construction_for('shingle', …)`,
which returns the A and the B slope; the one whose letter the id ends in is appended, because one
sentence is one write.

### 2.3 What exists at run time

The three files; the control mesh `ControlMesh.from_parts` builds from them at import and at every
cycle; the Blender scene the cycle rebuilds from them. The text is not among them: the cycle never
opens it. After a compile the text is printed again, and the print must equal what was compiled
(section 4, step 5): that is the proof that it carries nothing of its own.

## 3. The refusal rule

### 3.1 Four gates, in order; a refusal writes nothing

| gate | the sentence must | refused by | the answer |
|---|---|---|---|
| verb | start with a verb of 1.1 | the grammar | the verb is not one of `mass roof_slab gable stair group window door shingle tile plank frame rail walls remove`; nearest: … |
| element | name an element of the control mesh built from the **current** `model_parts.json`; an opening must fit its face (u, v in 0..1; w, h not over the face) | `construction_for` ("X is not a mass of the house", "A plank needs a face; you pressed … (edge)") and `mesh.resolve` ("no element named …", "w = 9 is wider than the face (7.80 m)") | the element's own words, then the valid ones: `long_wall/f2 is a face; faces are f0..f5` |
| parameter | use only keys that verb's claims or parts hold in the files, and none of the derived ones (1.5) | the live `claims.jsonl` and `model_parts.json` are the schema: the keys of that asset's live entries | `colour is not a key of window; nearest: color. Keys: W H t Frame Mullions PaneT Hinge BarAt d` |
| value | be a number in metres (an `m` may follow a length), a `#hex` color, or a tag word | the grammar | `1+0.2 is not a number; the file holds no arithmetic. Say the number` |

The schema being the file has a consequence worth keeping: a new key (say `Transom`) enters the
grammar only by way of the function that builds the asset (`answer()`, `construction_for`) writing
it into a claim once. Then it is a key of the files, and the text may say it. The file leads; the
text follows.

### 3.2 The nearest valid sentence

The refusal echoes the sentence with **one token replaced**: the verb, the element or the key that
was wrong, each by the closest valid one (for a name the files already hold, by the verb the files
use for it; otherwise by name distance). The rest stands as written, so the reader sees that
everything else was understood. Nothing is invented: no default is filled in, no number is changed,
no sentence is applied.

### 3.3 Eight refusals as they read

| said | refused because | nearest valid sentence |
|---|---|---|
| `post post4 at 10.7733 16.9985 1.26 w 0.35 d 0.35 h 1.929` | `post` places a box through `apply()`; no claim in the file carries it; the house's posts are masses | `mass post4 at 10.7733 16.9985 1.26 w 0.35 d 0.35 h 1.929` |
| `roof long_roof at …` | not a verb | `roof_slab long_roof at …` |
| `wall walls_long_wall on long_wall/f2 N 5` | not a verb | `walls walls_long_wall on long_wall/f2 N 5` |
| `window w3 on long_wall/f9 at u 0.5 v 0.5 …` | no element `long_wall/f9` | `window w3 on long_wall/f2 at u 0.5 v 0.5 …` (f2 is the front; the faces are f0..f5) |
| `plank plank_steps on steps/e3` | a plank needs a face; you pressed an edge | `plank plank_steps on steps/f5` (a face of steps; today the stair stands there, so the audit would report it) |
| `window w3 on long_wall/f2 … colour #ffffff` | `colour` is not a key | the same with `color #ffffff` |
| `shingle shingle_long_roof_A on long_roof/f5 L 8.3` | `L` is derived from the roof's box | `shingle shingle_long_roof_A on long_roof/f5` (to lengthen the roof: `roof_slab long_roof at … length 8.3 …`) |
| `window w3 … W 1+0.2 …` / `walls walls_long_wall on long_wall/f2 t 200mm` | not a number in metres | the same with the number written out: `W 1.2`, `t 0.2` |

`cut 3 by 2` and `focus on Porch` are refused too: the first lives in a session (sub-faces in
memory, nothing in a file), the second writes `focus.json`, not one of the three files. "Focus is a
view of the house, not the house."

## 4. The round trip

### 4.1 What "the same" means

`world(room)` is three things read from a room folder: the live claims by id (`H.read_claims`, which
already keeps the last line per id and drops the superseded), the parts by id, the tree. Compared
after these are set aside, and nothing else:

- `line` on a claim (the file line number `read_claims` adds, and the older stamps a few claims
  carry under the same key) and `by` (a supersede's reason): history pointers, meaningless in a
  fresh file;
- a key whose value is `null` on a claim (`lo hi yaw gable` are null on many), and a part's
  `assumed` absent or empty (the file has both, `footing1` and `footing4`): no information;
- `version` and the top-level `note` of `model_parts.json`: a counter and a running history;
- the order of lines, of parts and of keys.

Everything else is compared exactly, floats included: `origin`, `axes`, `inputs`, `at`, `size`,
`color`, `shell`, `carve`, `adopted`, `assumed`, `kind`, every part `note`. The fresh folder has had
the same derivation the cycle runs (`rederive_claims`, `valley_claims`), so the derived numbers of
1.5 are produced by the same code from the same blocks, not copied.

### 4.2 The test

```python
# tests/smith/test_room_dsl.py
"""Room E: the text is a view of the three files and nothing else (docs/design/ROOM_DSL_DESIGN.md, section 4)."""
import json, pathlib, subprocess, sys
import pytest
from blagent.smith import housekeeping as H

REPO = pathlib.Path(__file__).resolve().parents[2]
LIVE = REPO / 'out' / 'room'
DSL = [sys.executable, '-m', 'blagent.smith.room_dsl']            # the thin front: two commands, print and compile

def world(room):
    """the live world of a room folder as the round trip compares it: history keys and order aside, floats exact"""
    claims = {c['id']: {k: v for k, v in c.items() if k not in ('line', 'by') and v is not None} for c in H.read_claims(room)}
    parts = {p['id']: dict(p, assumed=p.get('assumed') or []) for p in json.load(open(room / 'model_parts.json'))['parts']}
    tree = json.load(open(room / 'tree.json'))
    return json.dumps(dict(claims=claims, parts=parts, tree=tree), sort_keys=True)

@pytest.mark.skip('design only: the printer and the compiler do not exist yet; drop the skip when they land, never before')
def test_round_trip_files_text_files(tmp_path):
    """files -> text -> files: the same world. Named in ROOM_DSL_DESIGN.md section 4."""
    # 1  text = run(DSL + ['print', str(LIVE)]).stdout                      the listing of the live folder (section 1.4 is this print)
    # 2  fresh = tmp_path / 'room'; run(DSL + ['compile', str(fresh)], input=text)
    #                                                                       one write per sentence, into the empty folder
    # 3  run([sys.executable, '-c', DERIVE], env=dict(os.environ, ROOM=str(fresh)))
    #     DERIVE = 'from blagent.smith.room import room_driver as rd, json, pathlib;'
    #              'c = rd.H.read_claims(rd.ROOM); p = json.load(open(rd.ROOM / "model_parts.json"))["parts"];'
    #              'rd.rederive_claims(c, p); rd.valley_claims(rd.H.read_claims(rd.ROOM), p)'
    #                                                                       the derivation the cycle runs, on the fresh folder
    #                                                                       (ROOM is read at import: it must point there before the import)
    # 4  assert world(fresh) == world(LIVE)                                  the same world
    # 5  assert run(DSL + ['print', str(fresh)]).stdout == text               and the text is a fixed point too
    # Preconditions, or the test is not measuring the design:
    #   LIVE sits at the cycle's fixed point: a cycle on a COPY of LIVE appends nothing (check it first in the test);
    #   valley_claims ends with a scene clean-up over the add-on lane (room_driver.py 126-128): with no Blender on
    #   9876 it raises; run the test with the owner's Blender open, or behind a one-line guard on that lane.

@pytest.mark.skip('design only: the compiler does not exist yet')
def test_a_refusal_writes_nothing(tmp_path):
    """section 3: a refused sentence leaves the folder byte-identical"""
    # before = {p.name: p.read_bytes() for p in LIVE.rglob('*') if p.is_file()}
    # out = run(DSL + ['compile', str(LIVE)], input='window w9 on long_wall/f9 at u 0.5 v 0.5 W 1 H 1 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 0 BarAt 0.5 color #15110c')
    # assert out.returncode != 0 and 'f9' in out.stderr and 'nearest' in out.stderr
    # assert {p.name: p.read_bytes() for p in LIVE.rglob('*') if p.is_file()} == before

@pytest.mark.skip('design only: the printer does not exist yet')
def test_the_listing_in_the_document_is_the_live_folder():
    """the fenced listing in docs/design/ROOM_DSL_DESIGN.md section 1.4 is what print(LIVE) says today"""
    # doc = (REPO / 'docs/design/ROOM_DSL_DESIGN.md').read_text()
    # listing = doc.split('### 1.4')[1].split('```')[1]
    # sentences = [l for l in listing.splitlines() if l.strip() and not l.startswith('#')]
    # assert sentences == [l for l in run(DSL + ['print', str(LIVE)]).stdout.splitlines() if l.strip() and not l.startswith('#')]
```

The third stub is the guard against drift: when the house changes, the listing in this document is
re-printed, and the document changes by the same lines.

### 4.3 What the test proves, and what it would catch

It proves the text is a view: nothing in the files is unsayable, nothing in the text is extra. It
would catch: a derived number typed into the text (step 5 fails: the print differs), a key the
compiler invents (step 4: the live claims differ), a default that drifted from the function's
constant (step 4), a block at a stale gable (step 4: the gable spec from today's boxes differs from
the frozen one), a stray hand-adopted origin that u and v do not reproduce (step 4).

It has already caught one, on paper, while this listing was derived: three plank ids
(`plank_floor_long`, `plank_floor_tall`, `plank_floor_upper`) predate the naming `construction_for`
gives a plank today (`plank_<face>`, as `plank_porch_deck_f5` has). A compiler that derived ids
would have renamed three parts on the first compile. So the id is said on every claim line (1.1);
the function's own id is replaced, nothing else of its result.

## 5. Edits as diffs

### 5.1 One number, one line

The porch deck, widened 10 cm:

```
- mass porch_deck at 13.75 8.3443 1.26 w 6.503 d 2.1925 h 0.25 assumed y adopted note trimmed to the ground wall's outer face (it ran 26 cm under the wall and met the interior floor's planks)
+ mass porch_deck at 13.75 8.3443 1.26 w 6.503 d 2.2925 h 0.25 assumed y adopted note trimmed to the ground wall's outer face (it ran 26 cm under the wall and met the interior floor's planks)
```

A window moved along its wall:

```
- window window_long_2 on long_wall/f2 at u 0.68 v 0.386 W 1.0 H 1.3 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 1 BarAt 0.5 color #15110c
+ window window_long_2 on long_wall/f2 at u 0.7 v 0.386 W 1.0 H 1.3 d 0.12 t 0.2 Frame 0.08 Mullions 1 PaneT 0.006 Hinge 1 BarAt 0.5 color #15110c
```

The noise a hand edit left, cleaned:

```
- mass long_wall at 7.0885093490111135 14.763890485771599 1.3947842013822296 w 7.800000000000001 d 4.969283058873234 h 3.5088999326288732 assumed h
+ mass long_wall at 7.0885093490111135 14.763890485771599 1.3947842013822296 w 7.8 d 4.969283058873234 h 3.5088999326288732 assumed h
```

A sentence never changes a second number unless it says it. The diff is the edit; there is no
other record to keep.

### 5.2 How the audit receives it

The compile ends at the file write. From there the path is today's, unchanged:
`python -m blagent.smith.cycle` re-derives (`rederive_claims`: the deck's planks take the new
2.2925 from the face and are re-claimed; `valley_claims`), rebuilds from the files, audits (the deck
over its posts, the posts within the deck edge, a millimetre between stacked parts; for the window:
its cut 2 cm larger, two thicknesses clear of its neighbours, a lintel), takes the four looks and
writes one verdict to `cycle.json`. The verdict line is the receipt of the edit. For the window at
u 0.7 the audit's opening rules decide, as they do today; the DSL has no opinion.

A claim edit is one appended line, the last wins. A part edit is one replaced part and version + 1;
the file's own `note` line gains the part's id, as `adopt_live_edits` writes it today. The
supersede path is `remove`: `remove plank_side_deck_f5` appends `{"id": "plank_side_deck_f5",
"superseded": true}` and the cycle's stale sweep takes the object out of the scene; `remove
walls_tall_wall_upper` retires the shell, and the audit then reports the openings on that wall as
uncut, which is the truth of the files.

### 5.3 The other direction

A hand edit in Blender goes `adopt_live_edits` → the files → the printed listing differs by one
line. The hand edit and the typed edit meet in the same place: a one-line diff of the text over the
same files, judged by the same cycle.

## 6. What the DSL must never grow into

| never | as it would be said | why refused | where it lives today, in Python |
|---|---|---|---|
| a condition | `if tall_wall then walls N 4` | the text states; it does not decide | `construction_for` (233-257: the gable on the long or the tall roof by name; `N` from the length), the audit's rules |
| a loop | `for each post: footing under it` | a loop hides how many lines were written | `construction_for` (the two slopes), `valley_claims` (per slope, per side), `rederive_claims` (per claim) |
| an expression | `W 1+0.2`, `t 200mm`, `d w/2` | the file holds numbers, not arithmetic; a unit conversion is arithmetic | `answer()` (`n / 1000 if n > 10`), `construction_for` (`round(dx, 3)`, `zc = zr − …`) |
| a reference | `mass post4 like post3 at …` | a reference is a second copy that goes stale when post3 changes | say the four numbers; or `construction_for` derives from the block |
| a default that computes | `walls walls_X on X/f2` with `N` from the length | a default is a number the file did not hold | `construction_for` (`N = round(L / 2.2) + 1`, `Steps = round(h / 0.19)`): written into the claim at claim time, then in the file |
| a variable, a include, a macro | `define porch = …` | another state | the files |
| a verb without a function | `post`, `beam`, `pier`, `cut`, `focus` | nothing in the three files answers to it | `apply()` and `mesh.cut()` are session paths; `focus` writes `focus.json` |
| ordering or sequence | `then`, `after`, `before` | the files have no order that matters (order aside, 4.1) | the cycle's order: re-derive, valley, rebuild, audit |
| a derived number typed | `shingle shingle_long_roof_A on long_roof/f5 L 8.22 CarveOrigin …` | a second copy of what the cycle computes | `rederive_claims`, `valley_claims` |

The growth rule, in one line: a new capability is a new typed function in `room_driver.py` with its
own test, writing its claim into the file; the grammar gains a word for it only when the file
holds what the word says. The grammar itself gains no construct.

## 7. PASS and FAIL against this document

| the task's bar | where it is met |
|---|---|
| PASS: a reader compiles a sentence by hand from this document alone | 1.2 (the grammar), 1.3 (the words), 2.2 (three compiled, line by line) |
| PASS: the round-trip test is a pytest stub, body a comment | 4.2, `test_round_trip_files_text_files`, and two more stubs |
| PASS: no sentence of the listing needs a construct outside the grammar | 1.4: 53 sentences, every one of the shapes of 1.2 |
| FAIL: a new runtime | 2.3: the cycle never reads the text; the compile is one write and stops |
| FAIL: a grammar with logic | 1.2 has no expression, reference, repetition or condition; 6 refuses each |
| FAIL: a listing that cannot be produced from the current files | 1.4 was derived from the three files (29 live claims, 26 parts, 6 assemblies) |

Counts, from the files: 26 parts (6 groups), 29 live claims of which 21 are said (6 openings, 15
constructions) and 8 are the valley's strips (derived), so 53 sentences. The task guessed about 30;
the files hold 53 once every part has its line and every said claim has its own.

Not in this document, on purpose: any code; any run; the lane guard the headless test needs
(4.2); the two lifts of 2.1 (`opening_claim`, `write_parts`), which are refactors of existing lines.
