# Hitch

![hitch: any coding agent, real 3D](docs/brand/block/hitch_block_dark_lockup.svg)

**Your agent can code. Now it can check the room.**

Hitch ties your coding agent to Blender. It reads the room from a photograph, checks every placement, and builds once you say go. A model only points; code builds; every error is a number. Open source, MIT: your agent, your model, your machine or server.

![The stairwell photograph beside the scene built from it](docs/brand/renders/stairwell_photo_vs_render.jpg)

*Left: one 675 x 899 JPEG. Right: the scene built from it, through the photograph's own camera: 41 things, 14 minutes, no model and no human. Four gate findings stay open on it, written as numbers in `report.json`.*

## See it

| The house, weathered as a family | The stair at 4 m | Moss, placed by a sun raycast |
|---|---|---|
| ![](docs/brand/renders/house_materials_v44.png) | ![](docs/brand/renders/stairs_close_v48.png) | ![](docs/brand/renders/stairs_foot_moss_v48.png) |

## The agent points. Code builds.

A coding agent can write Python all day and still put a barrel through a wall. Hitch gives it measurements and checks instead of guesswork.

1. **Camera first.** The vanishing point comes from two lines in the photograph; the lens and the camera height are the operator's numbers. After that every row of the picture is a distance, so depth comes from perspective, not from guessing.
2. **Small questions.** The model is asked small typed questions and names things in boxes. The geometry, the checks and the common sense are code.
3. **Physical checks.** A thing goes on the floor at its foot row, on a support, on a wall, stepped back, lifted; each is checked against the walls, the ceiling and what is already there. Floating, penetrating or outside the room gets caught. When nothing is consistent it refuses, and the refusal becomes the next question.
4. **Your approval.** You see every question, you answer when asked, you approve before a build.

## Worlds that age

Materials come as families, written as recipes and compiled to node graphs: grain, grime in the recesses, dust on true up faces, rot at the ground line, slime and algae (`assets/recipes/oak_weathered.yaml`, the processes under `src/hitch/scene/processes`). On the delivered house file, counted headless on 1 January 2027: 94 objects; 16 members under the wood materials at 464,640 evaluated triangles; 36,102 moss instances on the stair, kept only where a ray toward the sun is blocked.

## Bring your own agent

```
git clone https://github.com/hr1juldey/hitch && cd hitch
uv sync
uv run python -m hitch.smith check                       # builds every part headless, prints ok
uv run python -m hitch.smith new out/room photo.jpg --calib 850,325,390,1.35
uv run python -m hitch.smith next out/room               # the one open question, with its crop
uv run python -m hitch.smith run out/room --backend cli:YOUR_AGENT_COMMAND --approve
```

Any coding-agent CLI under its own login, or any OpenAI compatible server (`--backend openai:URL:MODEL:KEY_ENV`): `KEY_ENV` names an environment variable, never the key. `--calib` is the camera as four numbers (focal length in pixels, the vanishing point's column and row, camera height in metres); left out, the harness asks for it first. Blender 5.3.1 comes as the Python package `bpy`, pinned in `pyproject.toml`. `--help` lists the other commands.

## Shipped, with its number

1. **Photo to room.** The acceptance run replays the recorded answers for the stairwell with no model and no human: 41 things, 815 seconds end to end, `render.png`, `scene.blend`, `compare.png`, `report.json`; four gate findings stay open on it (two penetrations, two no-fits) and are reported, not hidden.
2. **Materials as a family.** The house above: 16 wood members weathered from one recipe, compiled to node graphs.
3. **Moss as instances.** 36,102 tufts on the stair, each kept only where a ray toward the sun is blocked.
4. **Live Blender.** `scripts/launch_blender.sh` opens your Blender with the bridge; edits land in the window.

## What it measures

`NO_FIT`, `NO_SUPPORT`, `BLOCKED_BY`, `OUTSIDE_ROOM` before any render; `PENETRATES`, `FLOATING`, `OUTSIDE_ROOM` on the built meshes; `MISMATCH` and `HIDDEN` against the photograph. A declared attachment (a cloth, a tray) may touch within 2 cm.

## It's an alpha

1. One photograph: hidden sides are assumptions; depth rests on where things meet the floor and their supports.
2. Thin, overlapping and see-through things are the hard ones.
3. Materials are colour with the light divided out, not a physical fit; wear is not yet read from the photograph.
4. Heavy scenes render slowly: the acceptance scene is 14 minutes, three of them in Blender.
5. The build is headless; steering it live in the running Blender is the next thing.

## Send us your room

One photo, and which coding agent you use. It is an alpha, so your room may well break it, and that is what we want to see. Issues on GitHub are public, so share only a photo you are happy to show. If it fails, send the photo and `report.json`: that is a hitch reported.

## Layout

`src/hitch/smith` the harness, `tests/smith` its tests and recorded pins, `scripts/` the gates and lab scripts, `docs/design` plans and measured evidence, `docs/brand` the renders and the brand kit (`docs/brand/block`). Licence: `LICENSE`. Blender is a trademark of the Blender Foundation; Hitch is an independent project.
