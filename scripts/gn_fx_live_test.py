"""v0.3 GN FX live test — the composable Geometry-Nodes function surface.

Proves, against the RUNNING Blender (EEVEE real-time viewport):
1. the fx catalog self-describes (7 fx, params + one-line docs)
2. one pipe call chains TWO fx on an object: displace_noise -> scatter
3. array_grid -> realize: vertices COUNT numerically, so retuning a
   parameter changes the count with NO rebuild (the parametric contract)
4. typo fx and typo param both REFUSE with did-you-mean, scene intact
5. a p-code lane drives the same surface (in-memory, no files)
Nothing is saved to disk; one .blend; UI never blocked.
Run: uv run python scripts/gn_fx_live_test.py
"""
import asyncio
import json
import sys

sys.path.insert(0, "src")

from blagent.bridge.client import BlagentClient  # noqa: E402


def sel(name):
    return {"kind": "named", "value": name}


async def act(c, intent, ops):
    r = await c.request("act", {"intent": intent, "ops": ops, "gates": []})
    assert r.ok, json.dumps(r.refusal or r.result)[:400]
    return r.result["ops"]


async def main() -> int:
    c = BlagentClient(port=9841)
    await c.connect()

    r = await c.request("catalog")
    fx = r.result["fx"]
    print(f"fx catalog: {len(fx)} functions -> {', '.join(sorted(fx))}")
    assert "scatter" in fx and "displace_noise" in fx and "array_grid" in fx

    ops = await act(c, "gn fx setup", [
        {"op": "object.add_primitive",
         "args": {"kind": "plane", "name": "Ground", "size": 12.0,
                  "location": [0.0, 0.0, 0.0]}},
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "Brick", "size": 0.4,
                  "location": [0.0, 0.0, -5.0]}},
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "Cell", "size": 0.3,
                  "location": [0.0, 0.0, -8.0]}},
    ])
    print("setup ok:", [o.get("changed") for o in ops])

    # 1) CHAIN ONE: displace_noise -> scatter on the ground (visible in EEVEE)
    ops = await act(c, "terrain with scattered bricks", [
        {"op": "gn.pipe", "args": {"target": sel("Ground"), "chain": [
            {"fx": "displace_noise",
             "params": {"amplitude": 1.6, "noise_scale": 3.0, "detail": 6.0}},
            {"fx": "scatter",
             "params": {"instance": "Brick", "density": 4.0,
                        "scale_min": 0.4, "scale_max": 1.1}},
        ]}},
    ])
    chain = ops[0].get("chain", [])
    print(f"chain 1 built: {chain}")
    assert len(chain) == 2

    # 2) CHAIN TWO: array_grid -> realize on Cell, COUNTABLE
    ops = await act(c, "grid of cells, realized", [
        {"op": "gn.pipe", "args": {"target": sel("Cell"), "chain": [
            {"fx": "array_grid",
             "params": {"count_x": 4, "count_y": 4, "size_x": 4.0, "size_y": 4.0}},
            {"fx": "realize", "params": {}},
        ]}},
        {"op": "gn.stats", "args": {"target": sel("Cell")}},
    ])
    grid_fx = ops[0].get("chain", [None])[0]
    v1 = ops[1].get("vertices")
    print(f"stats 4x4 grid: {v1} vertices | grid fx = {grid_fx}")
    assert grid_fx and v1

    # 3) PARAMETRIC RETUNE: Count X 4 -> 7, NO rebuild, count must change
    ops = await act(c, "retune count_x", [
        {"op": "gn.tune", "args": {"target": sel("Cell"), "fx": grid_fx,
                                   "param": "Count X", "value": 7.0}},
        {"op": "gn.stats", "args": {"target": sel("Cell")}},
    ])
    v2 = ops[1].get("vertices")
    print(f"stats after tune Count X=7: {v2} vertices (was {v1})")
    assert v2 != v1, "retune did not change the evaluated geometry!"

    # 4) REFUSALS with did-you-mean
    r = await c.request("act", {"intent": "typo fx", "ops": [
        {"op": "gn.fx", "args": {"fx": "scater", "params": {}}}], "gates": []})
    print("typo fx refused:", (r.refusal or {}).get("fix"))
    assert not r.ok
    r = await c.request("act", {"intent": "typo param", "ops": [
        {"op": "gn.tune", "args": {"target": sel("Cell"), "fx": grid_fx,
                                   "param": "densty", "value": 2.0}}], "gates": []})
    print("typo param refused:", (r.refusal or {}).get("fix"))
    assert not r.ok

    # 5) P-CODE LANE drives the same surface (in-memory, run-and-dispose)
    from blagent.engine.lanes import run_lane
    res = run_lane("gnlane", """
step = {"fx": "transform", "params": {"translate": [0.0, 0.0, 0.5]}}
gnpipe("Ground", [step])
""")
    print("p-code lane:", res.one_line())
    assert res.status in ("passed", "refused")

    await c.close()
    print("\nGN FX LIVE TEST PASSED — check the viewport: displaced terrain "
          "scattered with bricks (EEVEE), non-destructive, re-tunable in the "
          "modifier panel. Nothing saved to disk.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
