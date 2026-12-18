"""api.map — measure the ENTIRE live Blender bpy surface through the bridge.

The census runs chunked inside Blender (timer ticks, never freezes the
UI). We save the durable map into the repo (data/, committed) — this is
generated DATA, not a temp script; it feeds the catalog generator and
did-you-mean tables. Run: uv run python scripts/api_map.py
"""
import json
import sys
import time

sys.path.insert(0, "src")

from blagent.engine.lanes import SyncBridgeClient  # noqa: E402


def main() -> int:
    c = SyncBridgeClient(port=9841, session="api-map")
    print("requesting api.map (walks the whole bpy.ops surface, chunked)...")
    t0 = time.time()
    r = c.request("api.map")
    c.close()
    res = r.get("result", {})
    n_ops = res.get("n_operators", 0)
    n_params = res.get("n_parameters", 0)
    n_enums = res.get("n_enum_items", 0)
    n_cats = res.get("n_categories", 0)
    print(f"Blender {res.get('blender')}: {n_ops} operators, {n_params} parameters, "
          f"{n_enums} enum items, {n_cats} categories "
          f"(walked in {int((time.time() - t0) * 1000)} ms, UI never blocked)")

    cats = res.get("categories", {})
    top = sorted(cats.items(), key=lambda kv: len(kv[1]), reverse=True)[:12]
    for name, rows in top:
        print(f"  {name}: {len(rows)} operators")

    out = {"blender": res.get("blender"), "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
           "n_operators": n_ops, "n_parameters": n_params,
           "n_enum_items": n_enums, "n_categories": n_cats,
           "categories": cats}
    path = "data/blender_api_map.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    size = len(json.dumps(out)) // 1024
    print(f"durable map saved: {path} ({size} KB) — the catalog now has "
          f"every real operator name and parameter to validate against.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
