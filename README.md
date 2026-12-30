# Hitch

**A room from one photograph, built in Blender to your approval. A model only points; code builds; every error is a number.**

![The stairwell photograph beside the scene built from it](docs/brand/renders/stairwell_photo_vs_render.jpg)

*Left: one 675 x 899 JPEG. Right: the scene built from it, rendered through the photograph's own camera.
41 things, 14 minutes, no model and no human. Four gate findings stay open on it, recorded as numbers.*

## See it

| The house, weathered as a family | The stair at 4 m | Moss, placed by a sun raycast |
|---|---|---|
| ![](docs/brand/renders/house_materials_v44.png) | ![](docs/brand/renders/stairs_close_v48.png) | ![](docs/brand/renders/stairs_foot_moss_v48.png) |

## Why it is different

1. **The camera comes first.** Focal length, horizon row and camera height are solved from the photograph; after that every
   row of the picture is a distance, so depth comes from perspective, not from guessing.
2. **The room is measured, not imagined.** Walls, ceiling, landing, openings and doors come from the photograph's own lines.
3. **A model points, it never builds.** It is asked small typed questions and names things in boxes. The geometry, the
   checks and the common sense are code.
4. **Every placement is physical.** A thing goes on the floor at its foot row, on a support, on a wall, stepped back,
   lifted; each is checked against the walls, the ceiling and what is already there. When nothing is consistent it refuses,
   and the refusal becomes the next question.
5. **You judge.** You see every question, you answer when asked, you approve before a build.
6. **An error is a number.** Penetration, floating, missing support, leaving the room, a box that does not match the
   photograph: all measured before any render and written to `report.json`.

## Quick start

```
uv sync
uv run python -m blagent.smith check                       # builds every part headless, prints ok
uv run python -m blagent.smith new out/room photo.jpg --calib 850,325,390,1.35
uv run python -m blagent.smith next out/room               # the one open question, with its crop
uv run python -m blagent.smith run out/room --backend openai:URL:MODEL:KEY_ENV --approve
```

`--calib` is the camera as four numbers (focal length in pixels, the vanishing point's column and row, camera height in
metres); left out, the harness asks for it first. `KEY_ENV` names an environment variable, never the key.
Blender 5.3.1 comes as the Python package `bpy`, pinned in `pyproject.toml`. `--help` lists the other backends and commands.

## Shipped, with its number

1. **Photo to room.** The acceptance run replays the recorded answers for the stairwell with no model and no human:
   41 things, 14 minutes end to end, `render.png`, `scene.blend`, `compare.png`, `report.json`.
2. **Materials as a family.** 13 wood processes (grain, grime in recesses, dust on true up faces, rot at the ground line,
   slime, algae) compiled from `assets/recipes/oak_weathered.yaml` onto 20 wood members: each one watertight, boundary
   edges 0 and non-manifold 0 in Blender's own check, 1,162,272 wood faces.
3. **Moss as instances.** 35,429 tufts on the stair, each one 4 faces, kept only where a ray toward the sun is blocked;
   dark green, varied per tuft.
4. **Ground.** Soil grain at 220 per metre and 8 to 20 mm pebbles on the terrain material.
5. **Live Blender.** `scripts/launch_blender.sh` opens your Blender with the bridge; edits land in the window.

## What it measures

`NO_FIT`, `NO_SUPPORT`, `BLOCKED_BY`, `OUTSIDE_ROOM` before any render; `PENETRATES`, `FLOATING`, `OUTSIDE_ROOM` on the
built meshes; `MISMATCH` and `HIDDEN` against the photograph. A declared attachment (a cloth, a tray) may touch within 2 cm.

## Next

1. Moss that reads from a few metres and its placement verified in a render (the strands are 1.8 mm wide today).
2. Sky and weather system; the photograph's sky is still empty.
3. Torn wood ends per member (the first cut was per object and is off).
4. Steering a build live in the running Blender, not only headless.

## Honest limits

1. One photograph: hidden sides are assumptions; depth rests on where things meet the floor and their supports.
2. Thin, overlapping and see-through things are the hard ones.
3. Materials are colour with the light divided out, not a physical fit; wear is not yet read from the photograph.
4. Heavy scenes render slowly; the acceptance scene is 14 minutes, three of them in Blender.
5. The moss above is placed but not yet proven in a render; that is the first item under Next.

## Layout

`src/blagent/smith` the harness, `tests/smith` its tests and recorded pins, `scripts/` the gates and lab scripts,
`docs/design` plans and measured evidence, `docs/brand` the renders. The product is Hitch; the package is `blagent.smith`
until the rename. Licence: `LICENSE`.
