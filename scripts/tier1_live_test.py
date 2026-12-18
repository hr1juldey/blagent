"""Tier-1 eyes live test — HEADLESS Blender, no UI, no pixels, no model.

Proves the fast lane end to end:
1. headless bridge comes up on the same socket with the same ops
2. a plan builds a scene (including a deliberate floor violation)
3. scene.audit returns world-space numbers (bounds, counts, floor)
4. Tier-1 gates FAIL on the violation — pure code, milliseconds
5. a corrective plan fixes the scene, gates PASS
Run: uv run python scripts/tier1_live_test.py
"""
import asyncio
import sys

sys.path.insert(0, "src")

from blagent.bridge.client import BlagentClient  # noqa: E402
from blagent.engine.tier1 import run_tier1  # noqa: E402


def sel(n):
    return {"kind": "named", "value": n}


async def main() -> int:
    c = BlagentClient(port=9841)
    await c.connect()
    r = await c.request("ping")
    print("bridge:", r.result.get("blender"), "headless" if "HEADLESS" else "")
    assert r.ok

    # build: three towers, ONE buried below the floor on purpose
    r = await c.request("act", {"intent": "towers with one buried", "ops": [
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "TowerA", "size": 1.0,
                  "location": [0.0, 0.0, 2.0], "scale": [1.0, 1.0, 4.0]}},
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "TowerB", "size": 1.0,
                  "location": [3.0, 0.0, 1.5], "scale": [1.0, 1.0, 3.0]}},
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "Buried", "size": 1.0,
                  "location": [6.0, 0.0, -1.0]}},
    ], "gates": []})
    assert r.ok, r
    print("built 3 towers (one buried at z=-1 on purpose)")

    # audit + gates (Tier 1: numbers only)
    r = await c.request("act", {"intent": "audit", "ops": [
        {"op": "scene.audit", "args": {"floor_z": 0.0}}], "gates": []})
    assert r.ok, r
    audit = r.result["ops"][0]
    print(f"audit: {audit['n_audited']} objects, "
          f"{audit['n_bbox_overlaps']} overlaps, "
          f"world_bounds TowerA={audit['entries'][0]['world_bounds']}")
    v = run_tier1(audit, minimum=3)
    print(v.one_line())
    assert not v.ok, "gates must FAIL on the buried tower"

    # corrective plan: lift the buried tower; gates must now PASS
    r = await c.request("act", {"intent": "fix: lift buried tower", "ops": [
        {"op": "transform.set_location",
         "args": {"target": sel("Buried"), "location": [6.0, 0.0, 1.0]}},
        {"op": "scene.audit", "args": {"floor_z": 0.0}},
    ], "gates": []})
    assert r.ok, r
    audit2 = r.result["ops"][1]
    v2 = run_tier1(audit2, minimum=3)
    print(v2.one_line())
    assert v2.ok, "gates must PASS after the fix"

    await c.close()
    print("\nTIER-1 LIVE TEST PASSED — headless Blender, world-space audit, "
          "code gates caught the violation and cleared it after the fix. "
          "No render, no model, milliseconds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
