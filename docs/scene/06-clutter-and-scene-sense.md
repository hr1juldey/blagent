# Clutter and scene sense

When to read: when the placed room still reads as a showroom: before clutter is added, and before any item is set down.

## A room reads real by its clutter
1. Buckets, pipes, crates, sacks, rags, rubble, bricks, hoses, bottles, stools, papers: one builder with a kind switch
   (`junk()` in `src/blagent/scene/family.py`), one params file per item, the same compile as any asset (`02`).
2. Clutter goes through the asset gate like everything else (`00`): the owner names what to create and gives his verdict.
3. The big things stand against walls; the small things stand on and around them (jars on the shelf, bottles on the table).
4. Nothing floats: a thing stands on the floor, on a step, on a brick or on another thing, at that support's top (`04`).
5. Things on stairs hug the wall; a thing on a step sits at the tread's height, never half over the edge.
6. Rags go over buckets by cloth (`05`), never modelled as lumps; a displaced sphere reads as a ball and intersects the bucket.
7. A pile is a few items with their own rotations and a seed, never one box: bricks two by one, rubble as stones of
   different sizes, papers as a warped stack.

## The walking route
1. The route from the entrance to the first step along the stair wall stays walkable; it is a corridor in the scene
   document: x0, x1, y0, y1 in metres (the stairwell's: 0.0 to 0.95 across, the first 1.2 m in).
2. Nothing in the first 1.2 m of the route: `blagent scene check` lists every bound that intrudes below head height.
3. A hose may lie across the floor beside the route, never in it; a coil's tail is part of its bounds.
4. The corridor is decided by the camera as much as by the photo: what the entrance view shows first is what must be clear.

## Placement numbers
1. Every item's location comes from its foot pixel through the solved camera (`blagent scene floor`) or from a support's
   top; depth by eye was the day's main fault (23 Dec).
2. Rotations are in degrees about z; a rotation that matters (the broom against the wall) is a parameter with its source.
3. Items placed in a round are listed in the placement's result (placed, missing_files); a missing file is compiled, never
   worked around.

## Scale and density
1. Every clutter item's printed size is pinned (`02`): a bucket 33 cm, a brick 23 x 11 x 7.5, a bottle 26 cm tall. Clutter at
   the wrong scale is the first thing an eye catches.
2. Density follows the photo: count the items of a kind in the photo before adding more; an empty corner in the photo stays empty.
3. A kind the photo does not show is the owner's call (creative liberty is his word, recorded as the source), never the agent's.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_checks.py -q
# the bounds dumped from the copy (08-verification.md), then the corridor must be empty and the support gaps only the named ones:
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene check <project>/out/scene_check.json
```
