# blagent

**The agent layer for Blender — built so cheap, local models can do complex scene work.**

Blender's Python API has 3,259 operators and 8,204 parameters (measured, see
`data/blender_api_map.json`). No small model can hold that surface, and no
context window should. blagent's position: the interface is the problem, not
Blender and not the model — so correctness is moved out of the model and into
typed contracts, transactions, and measured gates. Model quality changes
iteration count, never correctness.

## What runs today (v0.1)

- **A live bridge inside Blender** — one stdlib-only file
  (`src/blagent/bridge/blagent_bridge.py`), no addons, no pip inside Blender.
  JSON-lines TCP socket on `127.0.0.1:9841`, multi-client.
- **Never-freeze co-existence** — all bpy work runs on Blender's main thread
  through a timer pump, chunked with a ~25 ms budget per 50 ms tick. You keep
  working in the same Blender while the agent does. A HUD in the 3D view shows
  port, queue depth, last op, and scene state hash.
- **Transactions** — every plan is validated, snapshotted, then applied;
  a failing op rolls the scene back to the snapshot. Verified live.
- **Typed refusals with did-you-mean** — typos and unknown ops refuse with
  the closest valid name instead of half-applying.
- **In-memory p-code lanes** — model-written code runs on a confined
  interpreter (no imports, no attribute access, no file system — every
  effect is a catalog op), in bounded-parallel threads, as run-and-dispose
  buffers. Nothing is ever written to disk as a temp script.
- **Measured API census** — `api.map` walks the entire live bpy surface
  inside your running Blender (chunked, UI never blocks) and emits a durable
  JSON map the catalog validates against.

Measured on Blender 5.3.0 (this machine): ~0.9 ms of engine compute per op;
round-trip p50 51 ms (dominated by the deliberate 50 ms UI co-existence tick,
not Python). 33 tests green.

## Quickstart

```sh
uv sync
uv run pytest -q                                  # 33 tests

# start Blender with the bridge (any Blender ≥ 4.2; example: flatpak)
flatpak run org.blender.Blender --python \
    src/blagent/bridge/blagent_bridge.py

# from another terminal: run the live end-to-end test
uv run python scripts/p0_live_test.py            # spawn, paint, typo-refusal, rollback
uv run python scripts/api_map.py                 # measure your Blender's whole bpy surface
```

## Layout

```
src/blagent/contract/   strict schemas: plan, catalog, gates, journal, observation, wire
src/blagent/engine/     executor, gate engine, confined p-code, parallel lanes
src/blagent/ops/        op registry and validation
src/blagent/bridge/     the in-Blender addon + host-side clients
scripts/                live tests and tools (p0_live_test, api_map)
data/                   measured bpy surface map (generated, durable)
docs/design/            system design, workflows and gates, tier split
tests/                  33 tests: contract, catalog, executor, p-code, wire
```

## Design in one paragraph

The catalog is small (a plan is ops, not scripts); every op validates before
any mutation; a failing plan rolls back; observations are delta-first
structured text (screenshots never enter the model context by default);
gates are declared data, checked after mutation. Loop inversion: one model
call carries a whole plan, all verification is local. See
`docs/design/SYSTEM_DESIGN.md`.

## Roadmap

1. Geometry Nodes op families — intent stated, trees built declaratively
   (non-destructive, parametric, editable in the modifier panel).
2. Vision gates — local VLM verdicts on rendered crops; delta-first
   scene digests.
3. Worker tier through the Cactus Compute platform (Needle-class tool
   calling, Whistle voice steering) as a dependency, for speed.
4. City-scale live demo — the acceptance bar.

## Laws (binding for this project)

1. Blender is driven only through the blagent bridge — never raw
   `blender -b` / `--factory-startup`.
2. A .blend is never written without `allow_save` and passing gates.
3. Agent edits are always visible live in the viewport; stop-anytime.
4. One-off code runs from in-memory buffers; no temp script files on disk.
5. Correctness lives in the rails, not the model.

## License

MIT. The in-Blender bridge file is designed to be GPL-compatible
(stdlib-only, single file).
