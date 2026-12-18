"""AudioRoom v2 — continuous walls (owner correction: 'one
continuous wall would have done the job').

The design: plan splines + wall_sweep (curve -> rectangle profile,
ONE mesh per wall), two floor/ceiling planes, concrete shell +
wood partition, camera-listener, speaker. Minimal geometry, fully
parametric (Thickness / Height live on each sweep modifier).

Run against the LIVE headful bridge (relaunch with this code first).
"""
import json
import sys

sys.path.insert(0, "src")
from blagent.engine.lanes import SyncBridgeClient  # noqa: E402

W, D, H = 8.0, 4.0, 3.0
PX = 3.5
DY0, DY1, DH = 0.9, 2.1, 2.1
TH = 0.1
OUT = "/home/riju279/Documents/code/blagent/vault/audioroom.blend"


class B:
    def __init__(self):
        self.c = SyncBridgeClient(port=9841, session="roomv2")

    def act(self, intent, ops):
        r = self.c.request("act", {"intent": intent, "ops": ops,
                                   "gates": []})
        if not r.get("ok"):
            ref = ((r.get("result") or {}).get("refusal")
                   or r.get("refusal") or {})
            print("REFUSAL:", ref.get("message", "?")[:300])
            raise SystemExit(1)
        return r["result"]["ops"]

    def close(self):
        self.c.close()


def main():
    from blagent.contract.material import load_library
    lib = load_library("tests/fixtures/materials_test.json")
    conc = lib["concrete_block_coarse"].bind_json()
    wood = lib["wood_panel_hollow"].bind_json()
    b = B()
    try:
        # A. wipe
        b.act("wipe", [{"op": "object.delete", "args": {
            "targets": ["Cube", "Camera", "Light", "Room",
                        "WallPlan", "PartA", "PartB", "DoorHead"],
            "purge": 1.0}}])
        print("A: wiped")

        # B. plan splines + floor/ceiling planes
        ops = [
            {"op": "curve.new", "args": {
                "name": "WallPlan", "mode": "closed",
                "points": [[0, 0, 0], [W, 0, 0], [W, D, 0], [0, D, 0]]}},
            {"op": "curve.new", "args": {
                "name": "PartA", "mode": "open",
                "points": [[PX, 0, 0], [PX, DY0, 0]]}},
            {"op": "curve.new", "args": {
                "name": "PartB", "mode": "open",
                "points": [[PX, DY1, 0], [PX, D, 0]]}},
            {"op": "curve.new", "args": {
                "name": "DoorHead", "mode": "open",
                "points": [[PX, DY0, DH], [PX, DY1, DH]]}},
            {"op": "object.add_primitive", "args": {
                "kind": "plane", "name": "Floor",
                "location": [W / 2, D / 2, 0]}},
            {"op": "gn.pipe", "args": {
                "target": {"kind": "named", "value": "Floor"},
                "chain": [{"fx": "transform", "params": {
                    "scale": [W, D, 1.0], "translate": [0, 0, 0]}}]}},
            {"op": "object.add_primitive", "args": {
                "kind": "plane", "name": "Ceiling",
                "location": [W / 2, D / 2, H]}},
            {"op": "gn.pipe", "args": {
                "target": {"kind": "named", "value": "Ceiling"},
                "chain": [{"fx": "transform", "params": {
                    "scale": [W, D, 1.0], "translate": [0, 0, 0]}}]}},
        ]
        b.act("splines + shells", ops)
        print("B: splines + floor + ceiling")

        # C. continuous walls: sweep each plan curve
        for name, height in (("WallPlan", H), ("PartA", H),
                             ("PartB", H), ("DoorHead", H - DH)):
            b.act(f"sweep {name}", [{
                "op": "gn.pipe", "args": {
                    "target": {"kind": "named", "value": name},
                    "chain": [{"fx": "wall_sweep", "params": {
                        "thickness": TH, "height": height}}]}}])
        print("C: 4 continuous walls swept")

        # D. materials: concrete shell, wood partition. Sweep output
        # takes the object's material slot — bind each.
        for target, spec in (("WallPlan", conc), ("Floor", conc),
                             ("Ceiling", conc), ("PartA", wood),
                             ("PartB", wood), ("DoorHead", wood)):
            b.act(f"material {target}", [{
                "op": "material.apply", "args": {
                    "target": {"kind": "named", "value": target},
                    "spec_json": spec}}])
        print("D: materials bound (concrete shell, wood partition)")

        # E. camera-listener in room A at the doorway sightline;
        # speaker in room B
        b.act("listener + source", [
            {"op": "camera.add", "args": {
                "name": "Listener", "location": [1.5, 2.0, 1.5],
                "target": [PX, (DY0 + DY1) / 2, 1.2]}},
            {"op": "scene.set_camera", "args": {"name": "Listener"}},
            {"op": "object.add_primitive", "args": {
                "kind": "speaker", "name": "Voice1",
                "location": [6.0, 2.0, 1.5]}},
        ])
        print("E: Listener camera (active) + Voice1 speaker")

        # F. verify + save
        a = b.act("audit", [{"op": "scene.audit",
                             "args": {"floor_z": -0.06}}])
        for e in sorted(a[0].get("entries", []),
                        key=lambda e: e["name"]):
            print("  %-10s verts=%-5s bounds=%s" % (
                e["name"], e.get("evaluated_vertices"),
                e.get("world_bounds")))
        sv = b.act("save", [{"op": "file.save_as",
                             "args": {"path": OUT}}])
        print("F: saved", sv[0].get("changed"))
        print("ROOM v2 COMPLETE")
    finally:
        b.close()


main()
