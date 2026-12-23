# Merge placement: one file, nothing moves unless it is named

When to read: before anything is placed into, moved in or removed from the scene file.

## The file
1. ONE constant file per scene, `scenes/<scene>_v1.blend` (the stairwell: `scenes/stairwell_full_scene_v1.blend`), saved after
   every change. Items live under `ITEM_<name>` roots in a scene of their own (ROOM); the shell is `ITEM_room`.
2. The owner's finished file is never touched (OWNER 23 Dec: v1 is done well). Work happens in a COPY: the copy is made from
   v1 when it does not exist yet, and every experiment lands in the copy.
3. Re-import items into the copy with `sketch-bpy/place_in_copy.py <copy.blend> <item> [<item> ...]` (the project's venv,
   the one with bpy): it copies v1 when the copy is missing, replaces the named items, saves the copy.
4. Each named item gets its current GLB at the transform it has in the copy (a hand placement survives); the script prints
   one RESULT json line: copy, replaced, missing, bounds_m.
5. Hanging cloths go in the same way: `sketch-bpy/place_hang_nedo.py <copy.blend> <bake.json> <line_y>`.
6. A hand edit in v1 is read back from the scene and written into the parameters; it is never overwritten by a placement.
   (The pier: y 2.714, w 0.322, x -1.286 to -1.076, top 1.746, placed by hand, read back, now a pinned parameter.)

## What one placement run does (a pure decision, `src/blagent/scene/merge_plan.py`)
1. `plan_actions(items, existing, remove, moved, reimport, missing)` returns the ordered actions: import, move, remove, skip, missing.
2. Nothing moves unless it is named in MOVED; nothing is removed unless in REMOVE; nothing is re-imported unless in REIMPORT.
3. The shell is never in REIMPORT unless the owner asks for it by name: his edits in the shell survive every run.
4. An item already in the file and not named is skipped: it stays exactly where he left it. (23 Dec: an automatic diff
   against a stale manifest re-seated 17 items he had not asked to move.)
5. An item in REMOVE is skipped in the loop and removed once at the end, only if it is in the file.
6. An item whose GLB is missing on disk is reported as missing, never fatal: compile it (`02`) and run again.

## Placing with sense (R4)
1. What stands on what is explicit, with the height it stands at: the drum on the bricks at z 0.075, the broom bucket on the
   first step at z 0.18. A height is read from the support's top, never eyeballed (`blagent scene floor`, `01`).
2. Things on stairs hug the wall so people can pass (the jerry can on the fourth step, against the right wall).
3. The walking route from the entrance to the first step stays clear; nothing in its first 1.2 m (`06`).
4. Rags and cloth are separate objects outside the ITEM_ namespace (`RAG_<item>`): a placement never touches them (`05`).
5. Cameras by vectors: target, eye, `rotation = (target - eye).to_track_quat("-Z", "Y")`; one marker per view.

## The lane
1. Placement runs inside the live Blender through the 9877 lane (`src/blagent/scene/blender_lane.py`, `07`); a reload of the
   file from inside the bridge kills the 7701 pump: the file is opened by the owner, the script iterates it in place.
2. The run prints its result: placed, moved, removed, missing_files, saved, error. Read it, never assume it.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_merge_plan.py -q
# bounds dumped from the copy (08-verification.md, scripts/scene_dump_bounds.py), then:
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene check <project>/out/scene_check.json
# ok true, or the exceptions named in the commit: items DELIBERATELY off supports (wall-mounted, on a shelf) and nothing else
```
