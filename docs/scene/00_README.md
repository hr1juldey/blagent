# Scene authoring: from a photo to a measured, realistic Blender scene

When to read: at the start of any 3D scene task, before anything is modelled or placed; then the leaf it routes to.

## The three laws
1. Build on sand3d (R1): their verbs are frozen and sacred. A new shape is a new kind composed from their verbs, or a verb in
   our extension layer (`src/blagent/scene/sand3d_ext.py`), never an edit inside their package.
2. Measure, never eyeball (R2): the camera is solved once and checked in pixels; sizes come from colour masks and rulers;
   depth comes from the foot pixel through the solved camera. Depth by eye was the main placement fault of 23 Dec.
3. A correction is a parameter and a hand edit is sacred (R3): `P(value, "OWNER <date>: <his words>", confidence)`;
   a hand edit in Blender is read back from the scene into the parameters; nothing moves unless it is named.

## 1. The asset gate: assets first, the owner in the loop (OWNER 23 Dec 21:22)
Nothing is placed until the asset list is CLOSED.
1. Demand reference images first, as many as possible: the photo, crops of every object, web photos, reference sheets.
2. Detect the assets in the scene from them; list every one with its pixel box and where it stands.
3. Make the owner say which assets to create. The harness forces the decision and never guesses: a model that could do
   this alone is about six months away; until then the harness makes him help.
4. Review assets fast and many at a time: a round = one batch on one sheet; his verdict per asset: keep, fix, drop.
5. Repeat rounds (fix, recompile, new sheet) until every asset carries a verdict; a dropped asset is recorded as dropped.
6. Close the list in his word. Only then does layout begin, with him in the feedback loop (`04-merge-placement.md`).
7. A body with 3D complexity may stay at its traced plan and base (his ruling): rely on an existing asset or work it out
   with him; never invent a profile.

## 2. The loop and the routing
| Step | You are doing | Read |
|---|---|---|
| 0 | the asset gate above | `02-parametric-assets.md`, `08-verification.md` |
| 1 | the photo and its camera | `01-photo-metrology.md` |
| 2 | assets from parameters | `02-parametric-assets.md` |
| 3 | the shell: walls, roof, floor, stairs | `03-shell-architecture.md` |
| 4 | ONE file, merged and placed | `04-merge-placement.md` |
| 5 | cloth | `05-cloth-nedo.md` |
| 6 | clutter and scene sense | `06-clutter-and-scene-sense.md` |
| 7 | the live Blender lanes: read before ANY live step | `07-live-blender-lanes.md` |
| 8 | numbers first, then one look | `08-verification.md` |
| 9 | materials | `09-material-realism.md` |

## 3. Where the numbers live
1. Code with the numbers, pure Python, no bpy, tested, under `src/blagent/scene/`: `metrology.py` (pixel to floor
   metres), `checks.py` (intersections, support gaps, corridor, rag bake), `merge_plan.py` (one placement run's actions).
2. The same dir: `blender_lane.py` (the 9877 client), `family.py` (one builder per kind), `compile_asset.py` (the engine),
   `sand3d_ext.py` (our verbs on their namespace), `pack_check.py` (this pack cannot drift).
3. Commands the blender agent runs itself: `blagent scene floor|check|cloth|lane` (`src/blagent/plugins/scene.py`),
   `scripts/sand3d_sync.py` (the upstream we track), `scripts/scene_pack_check.py` (this pack).
4. A project's own data stays in the project: parameters, tiles, the scene document, the scene file. The worked example
   throughout is the stairwell, `/home/riju279/Documents/code/sketch-bpy` (its tables: `sand3d/compile_spec.py`).
5. Hermes holds ONE router skill and no copy of the numbers (`~/.hermes/skills/creative/scene-authoring/SKILL.md`):
   skills alone bloat and drift; the pack is the single source of truth.

## 4. Laws that hold everywhere
1. No agent work 12:00 to 18:00 IST. CPU jobs at most 8 threads (`taskset -c 0-7`). Nothing here needs the GPU.
2. A project runs only in its own venv; `uv run` or the venv's binary, never a bare `python3`.
3. Files for Blender go under the home dir, never /tmp; never touch the owner's open file (07, 04).
4. Delete nothing that already exists; name it a cleanup candidate instead.
5. Each rule here came from a fault; when a new fault happens, the fix is a rule in the leaf it belongs to, never a note
   in a chat. The pack check keeps every leaf at 120 lines or fewer.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene -q
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python scripts/scene_pack_check.py     # pack ok
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python scripts/sand3d_sync.py           # SYNC OK: our extension shadows nothing
```
