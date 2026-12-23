# Cloth: NeDO, not Blender's cloth

When to read: when cloth must land on something (a rag over a bucket, cloths on a line) and before any bake.

## The simulator
1. Cloth that lands on something is NOT sculpted lumps and not a displaced sphere: plain quad cloth, released above the
   object, perturbed, simulated against invisible collision shells, then frozen.
2. NeDO bakes in 9 to 50 s; Blender's cloth takes minutes. `rag_sim.py` (Blender's cloth, in the project) is kept as a
   record; the NeDO verb is the working path.
3. NeDO bakes on the CPU here (there is no GPU backend in this build): nothing cloth needs the GPU, and it stays free.
4. The runner: `env -u VIRTUAL_ENV -u CONDA_PREFIX uv run --no-project python scripts/cloth_drape_run.py --job=<job.json> --script=<verb>.py`
   from `/home/riju279/Documents/code/blagent`. The verb is the `--script`; the job is plain JSON.
5. Two verbs: `scripts/rag_throw_nedo.py` (a rag thrown onto a body) and `scripts/cloth_drape_nedo.py` (cloths folded over a
   rope, the hanging line). Both through the same runner with `--job=<job.json>`.
6. The runner copies the job to ONE shared path (`~/.cache/cli-anything-blender/drape_job.json`): never two bakes at once.

## Fidelity is a job switch (OWNER 23 Dec: fast, low fidelity)
1. Set `"final_quality": "LOW"` in the job. Without it the verb defaults to HIGH on the last pass: it silently doubles the
   frames, forces 10 substeps, 15 iterations and self-collision (a 4 minute bake for five cloths).
2. LOW with `"frames": 30, "substeps": 4, "self_collision": false` settles a hanging line in well under a minute.
3. Raise fidelity only when the low bake shows a fault the numbers name (a fold slipped, a hem through the rope), one knob
   at a time, and say so in the job.

## The job
1. A rag job names a cylinder proxy (`bucket`: centre, radius, height) and a bail (`radius`, `wire`, `axis_deg`), a floor box
   is added under it, and the `rag` (width, depth, colour in linear RGB, tilt, roll, yaw, drop, offset).
2. A rope job names the rope (`span`, `z1`, `z2`) and the cloths (`name`, `x`, `width`, `height`, `colour`, `fullness`).
3. The verb's cloth `height` is the length per SIDE, not the folded length: a cloth folded over the line shows `height` on
   each side of the rope, so the piece is twice that.
4. Cloth width includes fullness (W + fullness x H): leave at least 2.5 cm between full widths, or the cloths overlap.

## The proxy is measured, never guessed (R5)
1. Read the real body from the scene first: the world bounds of the body meshes (bail, cord, ring excluded), the rim radius
   from the vertices above 85 percent of the height, the true height, the handle's rise above the rim.
2. The cylinder proxy = rim radius + 8 mm clearance, the true height. A guessed cylinder 30 mm short settles the cloth
   inside the real rim, and the owner sees the intersection at once (a guessed 300 mm against a 332 mm bucket).
3. A standing handle is HALF a ring cut across the ring (delete the local y < 0), never across the tube (a cut through the
   tube leaves a full circle). Radius = the handle's rise above the rim, so its ends sit on the rim.
4. Keep the measurements in a `bucket_bodies.json` beside the jobs and generate the jobs from it; version jobs by name.

## Judging a bake
1. Judge by the result JSON, never the exit code (the runner may exit 1 with every output written).
2. The numbers: `inside_bucket 0` (no vertex sunk into the proxy), `nan 0`, the lowest vertex at or above the floor
   (`z_min >= 0`, `floor_sink_mm` negative). Then ONE close look at the worst case (`08`).
3. Placement into the copy appends the frozen cloth from the bake library and keeps the shells as hidden wire objects in a
   `COLLISION_SHELLS` collection (`04`). Rags are `RAG_<item>`, outside the ITEM_ namespace.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python -c "import json; r = json.load(open('<result.json>')); print(r['rag']['bounds'])"
# inside_bucket 0, nan 0, z[0] >= 0; then the same verdict as a command:
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene cloth <result.json>        # {"ok": true, ...}
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_checks.py -q
```
