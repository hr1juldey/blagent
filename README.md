# Hitch

A room from one photo, built to your approval: the artist judges, the tool builds, every number is measured.

![The stairwell photo beside the scene built from it](docs/brand/renders/stairwell_photo_vs_render.jpg)

The photograph on the left, one 675 x 899 JPEG. On the right the scene built from it and rendered through the
photograph's own camera: 41 things, 14 minutes on CPU with no model and no human (27 Dec 2026). Four gate findings
stay open on it and are recorded as numbers, not hidden.

A model is asked small typed questions and points at the photograph; it never builds anything. The camera, the
geometry, the checks and the common sense are code. You judge: you see every question, you answer when asked, you
approve before a build.

## What it does

1. Solves the camera first: the focal length in pixels, the horizon row, the camera height. After that every row of
   the photograph maps to a distance, so depth comes from perspective.
2. Measures the room from the photograph's own lines: the back wall, the side walls, the ceiling, and the alcove,
   the landing, the openings and the doors cut from it.
3. Takes your meaning one thing at a time: each thing pointed at as a box in the photograph and named by kind.
4. Places each thing by choosing among physical placements (on the floor at its foot row, on a support, on a wall,
   slid along it, stepped back, lifted), checked against the walls, the ceiling and what is already placed. When
   nothing is consistent it refuses, and the refusal becomes a typed question.
5. Builds each thing as a procedural family in Blender (box, cylinder, tube, cloth, rod, door, stairs).
6. Measures the result: gates for penetration, floating, missing support, leaving the room; then every built box
   projected back into the photograph and compared with what was pointed at. An error is a number.
7. Takes colour from the photograph with the light divided out, read outside the boxes of other things.
8. Records every answer and replays it exactly; the tests pin the measured numbers.

## What you need

1. Python 3.13 and [uv](https://docs.astral.sh/uv/).
2. Blender 5.3.1, installed by uv as the Python package `bpy` (pinned in `pyproject.toml`). Nothing else to install.
3. One photograph of the room.

## Quick start

```
uv sync
uv run python -m blagent.smith check
uv run python -m blagent.smith new out/room photo.jpg --calib 850,325,390,1.35
uv run python -m blagent.smith next out/room
```

`check` builds every part headless and prints `ok`. `new` starts a project from the photograph; `--calib` is the
camera as four numbers (focal length in pixels, the vanishing point's column and row, the camera height in metres);
left out, the harness asks for it as its first question. `next` prints the one open question with its crop of the
photograph. `answer` replies to it in JSON, `human` replies in plain words when the harness asks you something.

Then the run. With a model answering the questions through any OpenAI compatible endpoint:

```
uv run python -m blagent.smith run out/room --backend openai:URL:MODEL:KEY_ENV --approve
```

`KEY_ENV` names an environment variable that holds the key, never the key itself. `--approve` stops before the
build whenever approval is needed. `--help` lists the other backends.

The acceptance run of this repository replays the recorded answers for the stairwell photograph with no model and
no human (the photograph is not distributed):

```
uv run python -m blagent.smith new out/stairwell stairwell.jpg --calib 850,325,390,1.35
uv run python -m blagent.smith run out/stairwell --backend blind --approve
```

It writes `render.png`, `scene.blend`, `compare.png` and `report.json` in the project folder.

## Commands

```
new PROJECT photo.jpg [--calib F,VX,VY,H]   start a project
next PROJECT                                the one open question (card and crop)
answer PROJECT 'JSON'                       reply to it (@file.json reads a file)
human PROJECT "words"                       answer a question the harness asked you
build PROJECT [--library x.blend]
say PROJECT "words" --url U --model M       change the scene by talking
run PROJECT --url U --model M [--blind] [--approve]
check                                       build every part headless
damage [--seed N]                           the plaster fall's statistics and gate list
shots PROJECT [hero,nosing,cloth,door]      measured hero stills
```

## What it measures

1. Placement, before any render: `NO_FIT` (no consistent placement), `NO_SUPPORT`, `BLOCKED_BY`, `OUTSIDE_ROOM`.
2. On the built boxes and the meshes: `PENETRATES`, `FLOATING`, `OUTSIDE_ROOM`.
3. Against the photograph: each thing's projected box against the box pointed at (`MISMATCH`), and whether it is
   visible at all (`HIDDEN`).
4. All of it in `report.json`; the comparison in `compare.png`; one audit sheet with
   `scripts/smith_audit_sheet.py PROJECT`.

A declared attachment (a cloth against what it hangs on, a tray on its table) may touch within 2 cm.

## Proof: the house materials and weathering (30 to 31 Dec 2026)

The same room, every wood surface weathered as a family: 13 wood processes (grime, dust, rot, slime and algae placed by a mask sheet:
grime only in recesses, dust on true up faces, rot a fact at the ground line), compiled from `assets/recipes/oak_weathered.yaml`
through `src/blagent/scene/compile_material.py` onto 20 wood members of the house.

![The house with its materials: plaster, stone, weathered wood](docs/brand/renders/house_materials_v44.png)

![The stair at 4 m: treads, rail, balusters, all weathered](docs/brand/renders/stairs_close_v48.png)

![The foot of the stair: moss as Geometry Nodes instances, placed by a sun raycast](docs/brand/renders/stairs_foot_moss_v48.png)

Measured, not said:

- Every one of the 20 wood members is watertight: boundary edges 0, non-manifold 0 (`Select Non-Manifold` in Blender returns 0 vertices
  on each), 1,162,272 wood faces in all. The SDF torn-end cut was taken off after it chewed through the stair's pieces; it comes back
  per member, not per object bounding box.
- Moss is Geometry Nodes instances of one 4-face cone: 35,429 tufts on the stair, each 1.8 mm wide and 6 mm tall, kept only where a
  ray toward the sun is blocked (`GeometryNodeRaycast`, the lab_sun direction), with a dark green material varied per tuft.
- Soil: `own_ground` carries a 220 per m grain and 8 to 20 mm pebbles.
- Open: the moss strands are too small to read at the test resolution and their placement is not yet verified in a render; the sky
  and the weather system are not built; two Xid 79 GPU drops happened during bursts of renders, so renders run one at a time.

## Limits

1. One photograph: hidden sides are assumptions, and depth rests on where things meet the floor and their supports.
2. Thin, overlapping and see-through things are the hard ones.
3. Materials are colour with the light divided out, not a physical fit; wear is not yet read from the photograph.
4. Heavy scenes render slowly: the acceptance scene is 14 minutes end to end, three of them in Blender.
5. It runs headless. Seeing edits in a running Blender and steering them live is the next thing to build.

## Repository layout

1. `src/blagent/smith`: the harness.
2. `tests/smith`: its tests, the recorded pins (`pins_exam.json`) and fixtures.
3. `scripts/smith_audit_sheet.py`, `scripts/smith_truth_exam.py`: the audit sheet and the generalisation exam.
4. `docs/design`: plans, measured evidence, the council's verdict. `docs/research`, `docs/scene`: the reading.
5. `docs/brand`: the naming work and the renders.

## The name

The product is Hitch. The package is still `blagent.smith` until the rename.

## Licence

See `LICENSE`.
