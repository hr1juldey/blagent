# Verification: the numbers first, then one look

When to read: before any claim that a scene, a placement or a bake is done.

## The gate list, in order
1. The compile report of every asset: `contract_ok true` (0 open or non-manifold edges on the source mesh) and `units_ok true`
   (the GLB's metres equal the printed size). A failing asset is fixed or dropped, never placed.
2. The placement result: `placed`, `moved`, `removed`, `missing_files`, `saved`, `error`. Every name is one you meant;
   `missing_files` empty; `moved` only what you named.
3. `blagent scene check <project>/out/scene_check.json`: intersections (bounds overlapping on all three axes by more than
   2 mm), support gaps (every item on a support within 3 mm), corridor intrusions (nothing in the route below head height).
4. The cloth report: `blagent scene cloth <result.json>`: `inside_bucket 0`, `nan 0`, `z_min >= 0`.
5. The sand3d sync: `scripts/sand3d_sync.py` prints SYNC OK (our extension shadows nothing).
6. The pack: `scripts/scene_pack_check.py` prints `pack ok` (every doc present, 120 lines or fewer, no dangling path).
7. THEN exactly one screenshot, read as the cross-check of what the numbers already say.

## The bounds dump (the input of the check)
1. `scripts/scene_dump_bounds.py` runs INSIDE Blender and is read-only: for every `ITEM_<name>` root the union of its mesh
   children's world bounds, for every shell mesh its own bounds; it writes `<project>/out/scene_check.json` (metres).
2. Through the 9877 lane, from the blagent venv:
   `rt("exec(open('/home/riju279/Documents/code/blagent/scripts/scene_dump_bounds.py').read())")`.
3. Or headless, on a COPY of the file, in a venv that has bpy:
   `blender -b <copy.blend> --python scripts/scene_dump_bounds.py`.
4. Its DEFAULTS are the worked example (the stairwell: scene ROOM, supports bricks, table, the flight, the floor, the
   corridor, the `room_` prefixes ignored); override any key with a JSON file in `SCENE_DUMP_CONFIG`.
5. It updates the scene's OWN view layers before reading `matrix_world`: `bpy.context.view_layer` may belong to another scene
   (the owner's window), and then every child reads at the origin.
6. The shell is excluded by name prefix from the intersections and the corridor (things stand ON it); a wall in the route
   is a shell fault, caught by the shell compile and the one look.

## What ok means, and the named exceptions
1. `ok` is true only when all three lists are empty. Anything else is an exception NAMED in the commit or the report: items
   deliberately off supports (wall-mounted pipes, jars on a shelf, the bulb on its wire), never a silent pass.
2. Support gaps within 3 mm count as seated; a gap of 5 mm is a floating thing, fix the height, never the tolerance.
3. The exceptions list shrinks: each round, an exception is either fixed or stays because the scene says so.

## The one look
1. Frame it by vectors: `view_location` = the target, `view_distance` about 1.5 x the largest dimension,
   `view_rotation = (target - eye).to_track_quat("-Z", "Y")`; one viewport screenshot (`07`).
2. Read it for what the numbers cannot say: a part that reads wrong though it measures right, a cloth that looks pasted,
   a colour that reads as a game default (`09`). The look never overrules a number; it raises the next number to take.
3. A claim of "done" needs the numbers AND the look saying the same thing. The owner sets the order when he is in the loop.

## Reporting
1. Report the lines, not adjectives: the report json lines, the check's output, the screenshot's path.
2. A masked path in a tool's output is a display artifact: operate through the terminal, never re-type a masked path.
3. When the look and the numbers disagree, the numbers win the claim and the disagreement is the next task.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene -q
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene check <project>/out/scene_check.json    # ok true, or the named exceptions
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python scripts/scene_pack_check.py                    # pack ok
# the report says ok and the screenshot shows the same thing
```
