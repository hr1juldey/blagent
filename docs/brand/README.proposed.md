# (name pending, see NAME.md)
<!-- Proposed README for the repo root. The H1 becomes the product name once chosen. -->

![The stairwell photo beside the scene built from it](renders/stairwell_photo_vs_render.jpg)
The photo on the left, one 675 x 899 JPEG. On the right the scene built from it, rendered through
the photo's own camera: 31 items, 110 s on CPU (25 Dec 2026).

A harness where any model can build a real room from one photo. The model answers small typed
questions; the code owns the camera, the geometry, the gates and the common sense.

The model is asked one question at a time: a card under 2400 characters with one crop of the photo.
It points, names a kind, says how sure it is. Everything else is code: the camera solved from two
receding lines, 14 parts built with Geometry Nodes, a critic that returns numbers (box overlap
against the photo, visibility by ray), seven gates on the plaster fall that can fail, a render
through the photo camera, and a comparison with the photo. The cards are small enough for a small
model: the prototype these cards come from ran end to end on a hosted small model, 27 of 31 items.
Swap the model and the scene does not move.

You judge. You never write a prompt. You see the card, the crop, the reply and the verdict; you
answer in plain words when the model asks a question; you approve before the build when the model
is not sure (identity confidence under 0.55). Everything else runs unattended.

## Commands
```
uv run python -m blagent.smith check                      # builds all 14 parts headless, prints ok
uv run python -m blagent.smith new out/stairwell photo.jpg
uv run python -m blagent.smith run out/stairwell --approve --url <endpoint> --model <model>
```
`new` starts a project from a photo. `next` prints the open card and its crop. `run` answers the
cards through any OpenAI compatible endpoint, pauses for approval when it must, then writes
`render.png` and `scene.blend`. The plaster gates alone:
`uv run python -m blagent.smith damage --seed 1`.

## Measured on 25 Dec 2026
| What | Number | Re-measure with |
|---|---|---|
| Items built from the photo | 31 in 110 s on CPU | `build` |
| Drawn box against its declared box, mean overlap | 0.86 over 30 boxes, 0 findings | `build` |
| Edge F1, render against the photo, 2 px tolerance | 0.377, the first baseline | `tests/smith/test_compare.py` |
| Plaster fall gates, seed 1 | 7 pass: count, spread, size, lattice, exposure, brick, chisel | `damage --seed 1` |
| Parts, tests | 14 parts, 19 tests | `check`, `pytest tests/smith` |

![The plaster fall on the staircase, close up](renders/plaster_fall.jpg)
The staircase part with its plaster damage: pockets near nosings and edges, bricks 19 mm behind
the skin, pocket floors chiselled. Seven gates decide whether this ships; a lattice or an even
spread is refused.

## Cannot do yet
- Tilted cameras. The camera is level; a photo taken looking up or down calibrates wrong.
- Rooms that are not boxes: four walls, a flat ceiling or open sky.
- Arbitrary objects from a still: 14 kinds; anything else becomes the nearest kind.
- Second views: one photo, one scene.
- Materials and lighting are a first draft: the recess under the stairs reads dark, a bright line
  where the side walls meet the floor.
- Telling a good box from a bad one: the critic snaps every box to the photo's edges, and on the
  expert's boxes that lowers the mean overlap from 0.86 to 0.65; the rule is open.
- A full model-driven run of these 31 items is not measured on this harness yet.

## Adding a part
A part is a function in `src/blagent/smith/parts.py`. Its name is the kind the inventory card
lists, with a one-line help; `needs` are the fields the locate card asks and the validators check;
`frame` turns pixels into metres; `o.box` and its siblings make geometry through Geometry Nodes.
```python
@part({'box': 'tight bounding box [left,top,right,bottom] in pixels'},
      'plastic', 'crate, meter box, tin')
def crate(o, cam, it, ctx, m, c1, c2):
    x, d, z, w, h = frame(cam, it, ctx)
    o.box((x, d + w * 0.4, z + h / 2), (w, w * 0.8, h), m, c1, c2)
```
Then a manifest beside the others, `src/blagent/smith/capabilities/crate.json` (copy a sibling:
11 fields saying what it needs, what it builds, how it is judged, how it fails), and
`tests/smith/test_manifest.py` pins the part count, so raise its 14. `uv run python -m blagent.smith
check` then prints `crate      ok`; the suite is `uv run python -m pytest tests/smith -q`.

The flow in one picture: [ARCHITECTURE.svg](ARCHITECTURE.svg). The brand and the human's role:
[BRAND.md](BRAND.md), [INTERACTION.md](INTERACTION.md).
