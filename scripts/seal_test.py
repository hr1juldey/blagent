"""Seal test on the LIVE exported room: rays through the partition,
the cage test (200 random rays), the doorway/lintel/floor/ceiling."""
import json
import sys

import numpy as np

sys.path.insert(0, "src")
from blagent.engine.lanes import SyncBridgeClient  # noqa: E402
from blagent.engine.audio import MeshScene  # noqa: E402

c = SyncBridgeClient(port=9841, session="seal2")
out = "/home/riju279/.hermes/cache/scratch/room_live.json"
r = c.request("act", {"intent": "export", "ops": [
    {"op": "audio.export_scene", "args": {"path": out}}],
    "gates": []})
if not r.get("ok"):
    print("EXPORT REFUSAL:", json.dumps(r.get("refusal") or {},
                                        default=str)[:400])
    raise SystemExit(1)
print("export:", json.dumps(r["result"]["ops"][0], default=str)[:300])
c.close()

data = json.load(open(out))
mesh = data["meshes"][0]
V = np.array(mesh["vertices"], dtype=float)
F = np.array(mesh["triangles"], dtype=int)
scene = MeshScene(V, F, np.zeros((len(F), 8)))
print("mesh: %d verts %d tris" % (len(V), len(F)))

origin = np.array([[2.0, 2.0, 1.5]])
tests = [
    ("wall PartB y=3.5", [7.0, 3.5, 1.5], True),
    ("wall PartA y=0.4", [7.0, 0.4, 1.5], True),
    ("DOORWAY open y=1.5 z=1.0", [7.0, 1.5, 1.0], False),
    ("lintel y=1.5 z=2.6", [7.0, 1.5, 2.6], True),
    ("floor down", [2.0, 2.0, -2.0], True),
    ("ceiling up", [2.0, 2.0, 6.0], True),
    ("-x wall", [-3.0, 2.0, 1.5], True),
    ("+y wall", [2.0, 8.0, 1.5], True),
]
dirs = np.array([t[1] for t in tests], dtype=float) - origin[0]
dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
origins = np.repeat(origin, len(tests), axis=0)
t_hit, f_idx = scene.intersect(origins, dirs)
ok_all = True
for (name, _, expect), t in zip(tests, t_hit):
    hit = bool(np.isfinite(t) * (t > 0))
    status = "OK " if hit == expect else "FAIL"
    if hit != expect:
        ok_all = False
    print("%s %-26s hit=%s (expected %s) t=%.2f" % (
        status, name, hit, expect, t))

rng = np.random.default_rng(7)
ys = rng.uniform(0.0, 4.0, 200)
zs = rng.uniform(0.05, 2.95, 200)
tg = np.stack([np.full(200, 7.0), ys, zs], axis=1)
dd = tg - origin[0]
dd /= np.linalg.norm(dd, axis=1, keepdims=True)
oo = np.repeat(origin, 200, axis=0)
tt, _ = scene.intersect(oo, dd)
hitmask = np.isfinite(tt) * (tt > 0)
hits = int(np.sum(hitmask))
door = (ys > 0.95) * (ys < 2.05) * (zs < 2.05)
print("cage test: %d/200 rays hit something; door-region rays: %d "
      "(they may pass through the doorway to the far wall)"
      % (hits, int(np.sum(door))))
print("SEAL:", "PASS" if (ok_all and hits == 200) else "FAIL")
