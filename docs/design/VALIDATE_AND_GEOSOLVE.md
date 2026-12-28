# Validation loop and joint camera + geometry solver

## Nothing stands in an opening (`smith/validate.py`)

    PYTHONPATH=src python -m blagent.smith.validate --fix          # the open Blender; the cycle only reports, --fix carves
    PYTHONPATH=src python -m blagent.smith.validate --blend x.blend [--fix --save] [--collisions]

One rule: an object with `asset` = window or door (or a custom property `void`) owns its box, grown 2 mm in the wall plane
and 12 cm out of both faces. Built triangles of anything else in there are a fault. `--fix` adds one modifier, VoidCarve,
to each intruder and measures again. Per-object overrides: `void_axis`, `void_margin`, `void_reach`. Deleting the
modifier undoes it. Objects marked `kind=data` or hidden are skipped, so a focus that hides objects also hides their faults.

Two openings that overlap are reported, never cut. A thing within 12 cm of a wall face in front of a window is carved:
lower `void_reach` on an opening where something is meant to stand there.

## Camera and geometry together (`smith/geosolve.py`)

    python -m blagent.smith.geosolve out/room bind      # writes bindings.json; READ IT before going on
    python -m blagent.smith.geosolve out/room table
    python -m blagent.smith.geosolve out/room apply [--camera]

Least squares over every bound mass's dimensions against reading pixels in all frames. `--camera` also refines the
cameras, holding the squarest grid solve fixed. A number no reading shows stays as built and is counted. `apply` writes a
parts version only if the readings then agree better and no masses newly run into each other; the old file is kept as
`model_parts.json.v<n>`. This covers subsystems 2.a to 2.d of GEOMETRY_SOLVER_LOOP.md for readings; its line and region
evidence (2.b ii) and typed proposals for the executor are not built.
