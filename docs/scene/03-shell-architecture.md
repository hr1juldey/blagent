# The shell: walls, recesses, roof, floor, stairs, beams, openings

When to read: when the room itself is built (the asset of kind `room`), before any item is placed in it.

## What a shell is
1. The shell is ONE asset of kind `room`, built by `room()` in `src/blagent/scene/family.py` from the scene document's room
   block (its parameters carry the owner's corrections like any other asset). Its contract is an assembly: each part a closed
   solid, the openings present.
2. Compile it before anything is placed; the shell's GLB is imported ONCE and then never re-imported unless the owner asks
   (`04-merge-placement.md`): his hand edits in the shell are sacred.
3. Every dimension comes from the scene document or the photo (`01-photo-metrology.md`); a correction is a parameter.

## Walls and recesses
1. A wall shared with another room is not a free wall: it runs past both ends (the right wall of the stairwell runs 0.6 m
   before and 1.2 m past the room), so no gap shows where the rooms meet.
2. A recess (a cabinet niche) is a RECESS: 20 mm of skin stays behind it. It is never a through hole. (`niche_skin`.)
3. A recess gets what makes it read real: patterned tiles on its back, a frame, a ledge, racks (the drum's cabinet niche).

## Roof
1. A roof is SHEETS, at least four, lapped 10 to 20 percent both ways (`roof_lap`, `roof_sheets_x`, `roof_sheets_y`).
2. Each later sheet sits a thickness higher at the laps: sheets stack, they never interpenetrate.
3. The sheets rest ON the beams by supports with a gap (`sheet_gap`): the tin never cuts the I-beam.

## Floor
1. A floor is tiles over a dark base: the base shows through where tiles are missing.
2. Tiles have a missing fraction, a cracked fraction and broken corner pieces; rubble lies where tiles are missing
   (`tiled_floor()` with a seed: the same seed, the same floor, so a rebuild is comparable).
3. The tile size and the gaps are parameters read from the photo; the palette is the photo's.

## Stairs, landings, beams
1. Stairs are one solid mass with a waist, the side face showing the stepped profile (`stairs()`: riser, tread, width, n).
2. The flight starts where the landing ends (`stairs_start` = the depth of the rear strip minus the treads), never in the
   walking route.
3. The landing slab closes the back wall under it to the full width: from outside, no gap shows under the landing.
4. A beam is a pier thick enough to hold the wall above it, its top below the shelf (`beam`: y, w, x0, x1, top). When the
   owner places it by hand, its placement is read back from the scene into these numbers, never moved by the script.
5. Edge and corner wear on old concrete and stone: `stairs_damage`, the block's `damage` (chips, chip_mm, warp).

## Openings
1. Doors and windows are openings cut WITH frames: a hole without a frame reads as a game shell.
2. A window with louvers has them angled in the wall's plane (`window_slats`, `slat_angle`).
3. An opening's position comes from the photo or the reference sheet, and its source says which.

## Verify
```
cd /home/riju279/Documents/code/sand3d && PYTHONPATH=src .venv/bin/python /home/riju279/Documents/code/sketch-bpy/sand3d/compile_asset.py room
# "contract_ok": true (every part closed) and "units_ok": true; a KeyError here is a stale params.json (02, Parameters 2)
# then, from outside the placed shell: one screenshot, no gap under the landing (08-verification.md)
```
