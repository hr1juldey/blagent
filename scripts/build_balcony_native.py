"""The balcony, NATIVELY in Blender through blagent's solid layer —
the same 20-second result without sculta: solid.box + exact
booleans + the strict gate (mesh.verify) + contact critique.
Placed at x+12, beside the audio room."""
import json
import sys

sys.path.insert(0, "src")
from blagent.engine.lanes import SyncBridgeClient  # noqa: E402

X = 12.0  # park beside the audio room


def box(c, name, size, at, intent="solid"):
    return c.request("act", {"intent": intent, "ops": [
        {"op": "solid.box", "args": {
            "name": name, "size": size,
            "at": [at[0] + X, at[1], at[2]]}}], "gates": []})


def union_into(c, target, cutter):
    r = c.request("act", {"intent": "union", "ops": [
        {"op": "solid.boolean", "args": {
            "target": target, "cutter": cutter,
            "operation": "union"}}], "gates": []})
    if not r.get("ok"):
        print("UNION REFUSAL:", json.dumps(
            r.get("refusal"), default=str)[:300])
        raise SystemExit(1)


c = SyncBridgeClient(port=9841, session="balcony_native")

# wall with door cut (one closed solid)
box(c, "B_Wall", (4, 0.2, 3), (2, 0.1, 1.5))
box(c, "B_Door", (0.9, 0.4, 2.1), (2, 0.1, 1.05))
r = c.request("act", {"intent": "cut door", "ops": [
    {"op": "solid.boolean", "args": {
        "target": "B_Wall", "cutter": "B_Door",
        "operation": "cut"}}], "gates": []})
print("wall+door:", r.get("ok"))

# slab
box(c, "B_Slab", (3, 1.5, 0.15), (2, 0.95, -0.075))

# railing: rails unioned with posts and balusters into ONE solid
box(c, "B_Rail", (3, 0.05, 0.05), (2, 1.675, 1.025))     # front rail
box(c, "B_L", (0.05, 1.5, 0.05), (0.525, 0.95, 1.025))   # left rail
box(c, "B_R", (0.05, 1.5, 0.05), (3.475, 0.95, 1.025))   # right rail
union_into(c, "B_Rail", "B_L")
union_into(c, "B_Rail", "B_R")
n = 0
for x in (0.525, 3.475):                                  # corner posts
    n += 1
    box(c, f"B_P{n}", (0.05, 0.05, 1.02), (x, 1.675, 0.51))
    union_into(c, "B_Rail", f"B_P{n}")
for i in range(1, 24):                                    # front balusters
    n += 1
    box(c, f"B_P{n}", (0.025, 0.025, 1.02),
        (0.55 + i * 0.12, 1.675, 0.51))
    union_into(c, "B_Rail", f"B_P{n}")
for i in range(1, 12):                                    # side balusters
    for x in (0.525, 3.475):
        n += 1
        box(c, f"B_P{n}", (0.025, 0.025, 1.02),
            (x, 0.2 + i * 0.125, 0.51))
        union_into(c, "B_Rail", f"B_P{n}")
print("railing unioned from", n + 2, "solids")

# THE STRICT GATE — same law as sculta, native bmesh
r = c.request("act", {"intent": "strict gate", "ops": [
    {"op": "mesh.verify", "args": {"targets": [
        "B_Wall", "B_Slab", "B_Rail"]}}], "gates": []})
print("VERIFY:", json.dumps(r["result"]["ops"][0],
                            default=str)[:400])

# THE CONTACT CRITIQUE — native BVH
r = c.request("act", {"intent": "contacts", "ops": [
    {"op": "contact.check", "args": {"pairs": [
        ["B_Rail", "B_Slab"], ["B_Rail", "B_Wall"],
        ["B_Slab", "B_Wall"]]}}], "gates": []})
for ct in r["result"]["ops"][0]["contacts"]:
    print("  contact:", ct["a"], "<->", ct["b"], ct["kind"],
          "d=", ct["min_distance"])

# a practical light so the balcony reads at night
c.request("act", {"intent": "light the balcony", "ops": [
    {"op": "light.add", "args": {
        "kind": "area", "name": "KeyBalcony",
        "location": [2 + X, 0.95, 2.8],
        "target": [2 + X, 0.95, 0.0], "energy": 120.0}}],
    "gates": []})
c.request("act", {"intent": "persist", "ops": [
    {"op": "file.save_as", "args": {
        "path": "/home/riju279/Documents/code/blagent/vault/"
                "audioroom.blend"}}], "gates": []})
print("saved")
c.close()
