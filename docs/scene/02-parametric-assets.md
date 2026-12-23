# Parametric assets: one builder per kind, every number with a source

When to read: when an asset must be modelled from the photo and its references, and before any compile.

## 0. The asset gate (OWNER 23 Dec 21:22): nothing is placed until the asset list is CLOSED
1. Reference images first, as many as possible; detect the assets from them; make the owner say which to create.
2. A round = one batch on one sheet; his verdict per asset: keep, fix, drop. Fast, many at a time.
3. Fix and recompile in rounds until every asset has a verdict; then he closes the list and layout begins (`04`).
4. The harness forces him to help; it never guesses (a model that could do this alone is months away).

## The layering (R1: build on sand3d, never fight it)
1. Their verbs (`import sand3d as s3d`) are frozen and sacred. Never edit their package, never break or shadow a verb.
2. `src/blagent/scene/family.py`: one builder per KIND (revolved, lofted, slab, moulded, footwear, bundle, lump, stairs,
   room, table, pipe, jar, clip, pan, catenary, junk, tiled_floor), each with its OWN topology contract (Experiment A).
3. `src/blagent/scene/compile_asset.py` is the engine: params -> program.py -> build -> GLB export in metres -> report.json.
4. It needs `--project DIR` (or SCENE_PROJECT): the dir where assets/ and out/ live. It is pure Python: the family is
   imported only when compiling, so the engine loads where sand3d cannot.
5. The project's tables stay in the project: `<project>/sand3d/compile_spec.py` (KIND, PROFILE_M, PRIOR, params_for, the
   runner import of `comfy_ref_drawing.py`), loaded by importlib from the project dir.
6. A project's `sand3d/compile_asset.py` is a shim: it puts blagent's src on sys.path (BLAGENT_SRC) and calls the engine
   with its own dir as the project. The command a project documents does not change.
7. Our own verbs go in the extension layer, `src/blagent/scene/sand3d_ext.py`, written in their style: `attach(s3d)` adds
   only names absent upstream (bail, coil, tangent_fit today) and raises before touching anything if one would shadow.
8. Import it where sand3d runs and it attaches at once: a program written against their API keeps running unchanged.
9. `scripts/sand3d_sync.py` reports the upstream commit we track (`src/blagent/scene/SAND3D_UPSTREAM`), the verbs we add,
   any we would shadow (must be none) and the verbs new upstream: an upgrade is a report, not a surprise.
10. `--record` rewrites the recorded commit and names only after an upstream upgrade is adopted, never to silence a shadow.

## Their semantics (worth a line each; learned the hard way)
1. A solid's origin is its BASE: `at(z=H)` puts the base at H (a sphere at z=H sits ON a tube of height H; to centre it
   there use `at(z=H - R)`). `box()` sits on its base at z = 0.
2. `cut` refuses a tool that misses or only touches (MissedCut: logged, the object returned WHOLE): inside a generated
   program this is swallowed and the build "succeeds" with the uncut part. Make every tool overlap by a real volume.
3. `merge` is no boolean: one object holding the meshes; touching parts stay separate shells.
4. bbox readings on a fresh cut are STALE: measure the exported GLB (the report does) or the source mesh through the
   family's `measure`, never `bbox`.

## Parameters
1. A parameter is `{value, source, confidence, lo, hi, pinned, units}`, built by `P(value, source, conf, lo, hi, pinned)`.
2. Sources: PRINTED (the measured overall, the authority, pinned), TRACED (read off a tile), PRIOR, OWNER with his words
   and the date. Every owner correction is a pinned parameter.
3. An existing `params.json` overrides every re-derived value: when a derivation changes, delete the file (or the stale
   key) first or the fix never applies.
4. Worked example: the room failed with `KeyError: 'x0'` because its committed params.json kept a beam without x0 while
   the builder had moved on.
5. Author from the photo object by object; keep the automatic path for the objects it already wins (Experiment C: the broom's
   error fell 0.074 to 0.041, the jerry can 0.208 to 0.143, the table 0.057 to 0.036; the drum and stairs stayed automatic).
6. The tile-to-params merge lives in the compiler's params_for, never only in params.json: a deleted file must cost nothing.

## Programs and files
1. Programs are in millimetres, exports in metres (sand3d's export scales); the report asserts the GLB's metres against the
   printed size: `units_ok` false means the SHAPE is wrong (a unit fault is x1000, not a few percent).
2. Compile EVERY asset before placing: `Error: Please select a file` from the glTF importer means the GLB was never compiled.
3. Write files with `with open(...)`: an unclosed handle left a 0-byte params.json and a misleading parse error.
4. Templates by string replace, never `.format` (braces in the code are read as fields).
5. Measure topology on the SOURCE mesh: a glTF import splits edges at seams and reports thousands on a closed mesh.
6. Damage order on any solid: `displace` first on the clean solid, then `chamfer`, then `dent`.

## Fittings, hoses, curves (R6)
1. A fitting sits on the axis along the tangent, never a peg upright on the end point: `tangent_fit(ob, pts, offset=...)`.
2. Hoses, cables and ropes are curves from equations: a spiral plus a tail as one `wire` (`coil`), a catenary, a spline.
3. `cone(name, base, height, top)`: the arguments are base diameter, height, top diameter.

## Verify
```
cd /home/riju279/Documents/code/sand3d && PYTHONPATH=src .venv/bin/python /home/riju279/Documents/code/sketch-bpy/sand3d/compile_asset.py sack
# one JSON line: "contract_ok": true (faults 0: source.open_or_nonmanifold_edges 0) and "units_ok": true; size_error_pct small
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_compile_engine.py tests/scene/test_sand3d_ext.py -q
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python scripts/sand3d_sync.py          # SYNC OK
```
