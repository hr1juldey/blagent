"""Build the AudioRoom in the LIVE headful Blender through the bridge:
ONE holder object, ONE parametric geometry-node graph, floor-plan
splines swept by instanced cubes (the owner's law). Everything
controllable from the single modifier.

Phases (each an act call; refusals print and stop the build):
  A. wipe the default scene (object.delete)
  B. plan curves (curve.new) + holder plane
  C. materials (material.apply on the holder — creates datablocks)
  D. the graph: gn.new_group + add_node/link/set_param/expose
  E. gn.attach + verify (gn.stats / scene.audit)
"""
import json
import sys
import time

sys.path.insert(0, "src")
from blagent.engine.lanes import SyncBridgeClient  # noqa: E402

PORT = 9841
GROUP = "AudioRoom"

# ---- room constants (two_room_box: 8x4x3, partition x=3.5,
# door y 0.9..2.1, h 2.1)
W, D, H = 8.0, 4.0, 3.0
PX = 3.5
DY0, DY1, DH = 0.9, 2.1, 2.1
SP = 0.1          # sweep spacing
TH = SP + 0.1     # square footprint (length == thickness): the
                  # axis-aligned plan needs no rotation, so the
                  # footprint is square and yaw is irrelevant

SWEEPS = [
    # (tag, curve, cube_len, cube_h_expr, z_lift, material)
    ("Wall", "WallPlan", SP + TH, H, H / 2, "concrete_block_coarse"),
    ("PartA", "PartA", SP + TH, H, H / 2, "wood_panel_hollow"),
    ("PartB", "PartB", SP + TH, H, H / 2, "wood_panel_hollow"),
    ("DoorHead", "DoorHead", SP + TH, H - DH, DH + (H - DH) / 2,
     "wood_panel_hollow"),
]


class Build:
    def __init__(self):
        self.c = SyncBridgeClient(port=PORT, session="roombuild")
        self.batches = []

    def act(self, intent, ops):
        r = self.c.request("act", {"intent": intent, "ops": ops,
                                   "gates": []})
        if not r.get("ok"):
            ref = r.get("refusal", {})
            print("REFUSAL:", ref.get("message", "")[:200])
            if ref.get("fix"):
                print("  fix:", ref["fix"][:200])
            raise SystemExit(1)
        for op in r["result"]["ops"]:
            if not op.get("ok", True):
                print("OP FAILED:", json.dumps(op, default=str)[:300])
                raise SystemExit(1)
        return r["result"]["ops"]

    def close(self):
        self.c.close()


def phase_a(b):
    b.act("wipe default scene", [
        {"op": "object.delete", "args": {
            "targets": ["Cube", "Camera", "Light"], "purge": 1.0}}])
    print("A: wiped Cube/Camera/Light")


def phase_b(b):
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
            "kind": "plane", "name": "Room", "location": [0, 0, 0]}},
    ]
    b.act("plan curves + holder", ops)
    print("B: 4 plan curves + Room holder")


def phase_c(b, spec):
    b.act("materials", [
        {"op": "material.apply", "args": {
            "target": {"kind": "named", "value": "Room"},
            "spec_json": spec}}])
    print("C: material bound (datablock exists)")


def phase_d(b, wood_spec):
    # material datablocks for both halves
    for s in (wood_spec,):
        b.act("bind wood too", [
            {"op": "material.apply", "args": {
                "target": {"kind": "named", "value": "WallPlan"},
                "spec_json": s}}])
    ops = [{"op": "gn.new_group", "args": {"name": GROUP}}]
    ops.append({"op": "gn.add_node", "args": {
        "group": GROUP, "type": "NodeGroupInput", "name": "GIn",
        "x": -900, "y": 0}})
    ops.append({"op": "gn.add_node", "args": {
        "group": GROUP, "type": "NodeGroupOutput", "name": "GOut",
        "x": 700, "y": 0}})
    b.act("graph shell", ops)

    # ---- floor + ceiling grids (constant, matches the plan curve)
    for tag, z in (("Floor", 0.0), ("Ceil", H)):
        pre = tag
        ops = [
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeMeshGrid",
                "name": f"Grid{pre}", "x": -500,
                "y": 300 if tag == "Floor" else 150}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Grid{pre}",
                "input": "Size X", "value": W}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Grid{pre}",
                "input": "Size Y", "value": D}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Grid{pre}",
                "input": "Vertices X", "value": 2}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Grid{pre}",
                "input": "Vertices Y", "value": 2}},
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeSetPosition",
                "name": f"SetPos{pre}", "x": -300,
                "y": 300 if tag == "Floor" else 150}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"SetPos{pre}",
                "input": "Offset", "value_vec": [W / 2, D / 2, z]}},
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": f"Grid{pre}",
                "from_socket": "Mesh", "to_node": f"SetPos{pre}",
                "to_socket": "Geometry"}},
        ]
        b.act(f"grid {tag}", ops)
    print("D1: floor + ceiling grids")

    # ---- the sweeps
    for tag, curve, clen, ch, zlift, mat in SWEEPS:
        ops = [
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeObjectInfo",
                "name": f"Obj{tag}", "x": -700, "y": -150}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Obj{tag}", "input": "Object",
                "value_obj": {"kind": "named", "value": curve}}},
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeResampleCurve",
                "name": f"Res{tag}", "x": -550, "y": -150}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Res{tag}",
                "input": "Length", "value": SP}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Res{tag}",
                "input": "Count", "value": int(40)}},
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeSetPosition",
                "name": f"SetPos{tag}", "x": -430, "y": -150}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"SetPos{tag}",
                "input": "Offset", "value_vec": [0, 0, zlift]}},
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeMeshCube",
                "name": f"Cube{tag}", "x": -550, "y": -300}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": f"Cube{tag}", "input": "Size",
                "value_vec": [clen, clen, ch]}},
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeInstanceOnPoints",
                "name": f"IOP{tag}", "x": -280, "y": -220}},
            # links
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": f"Obj{tag}",
                "from_socket": "Geometry", "to_node": f"Res{tag}",
                "to_socket": "Curve"}},
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": f"Res{tag}",
                "from_socket": "Curve", "to_node": f"SetPos{tag}",
                "to_socket": "Geometry"}},
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": f"SetPos{tag}",
                "from_socket": "Geometry", "to_node": f"IOP{tag}",
                "to_socket": "Points"}},
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": f"Cube{tag}",
                "from_socket": "Mesh", "to_node": f"IOP{tag}",
                "to_socket": "Instance"}},
        ]
        b.act(f"sweep {tag}", ops)
        print(f"D2: sweep {tag} <- {curve}")

    # ---- joins: concrete (floor+ceil+Wall), wood (PartA+PartB+DoorHead)
    for jname, parts in (("JoinConc", ["SetPosFloor", "SetPosCeil",
                                       f"IOP{SWEEPS[0][0]}"]),
                         ("JoinWood", [f"IOP{SWEEPS[1][0]}",
                                       f"IOP{SWEEPS[2][0]}",
                                       f"IOP{SWEEPS[3][0]}"])):
        ops = [{"op": "gn.add_node", "args": {
            "group": GROUP, "type": "GeometryNodeJoinGeometry",
            "name": jname, "x": -100, "y": 0}}]
        for i, src in enumerate(parts):
            ops.append({"op": "gn.link", "args": {
                "group": GROUP, "from_node": src,
                "from_socket": "Geometry" if src.startswith(
                    "SetPos") else "Instances",
                "to_node": jname, "to_socket": "Geometry"}})
        b.act(f"join {jname}", ops)
    print("D3: two stream joins")

    # ---- SetMaterial per stream (the coupling: material INSIDE the
    # graph so one object carries both acoustic surfaces)
    for sname, jname, mat in (("MatConc", "JoinConc",
                               "concrete_block_coarse"),
                              ("MatWood", "JoinWood",
                               "wood_panel_hollow")):
        ops = [
            {"op": "gn.add_node", "args": {
                "group": GROUP, "type": "GeometryNodeSetMaterial",
                "name": sname, "x": 50, "y": 0}},
            {"op": "gn.set_param", "args": {
                "group": GROUP, "node": sname, "input": "Material",
                "value_mat": mat}},
            {"op": "gn.link", "args": {
                "group": GROUP, "from_node": jname,
                "from_socket": "Geometry", "to_node": sname,
                "to_socket": "Geometry"}},
        ]
        b.act(f"material {sname}", ops)
    print("D4: SetMaterial nodes (coupling)")

    # ---- final: join the two streams, realize, output
    ops = [
        {"op": "gn.add_node", "args": {
            "group": GROUP, "type": "GeometryNodeJoinGeometry",
            "name": "JoinAll", "x": 200, "y": 0}},
        {"op": "gn.link", "args": {
            "group": GROUP, "from_node": "MatConc",
            "from_socket": "Geometry", "to_node": "JoinAll",
            "to_socket": "Geometry"}},
        {"op": "gn.link", "args": {
            "group": GROUP, "from_node": "MatWood",
            "from_socket": "Geometry", "to_node": "JoinAll",
            "to_socket": "Geometry"}},
        {"op": "gn.add_node", "args": {
            "group": GROUP, "type": "GeometryNodeRealizeInstances",
            "name": "Realize", "x": 350, "y": 0}},
        {"op": "gn.link", "args": {
            "group": GROUP, "from_node": "JoinAll",
            "from_socket": "Geometry", "to_node": "Realize",
            "to_socket": "Geometry"}},
        {"op": "gn.link", "args": {
            "group": GROUP, "from_node": "Realize",
            "from_socket": "Geometry", "to_node": "GOut",
            "to_socket": "Geometry"}},
        {"op": "gn.link", "args": {
            "group": GROUP, "from_node": "GIn",
            "from_socket": "Geometry", "to_node": "Realize",
            "to_socket": "Geometry", "from_index": 0}},
    ]
    # fix: input geometry ignored; GIn -> nothing. Remove that last link.
    ops.pop()
    b.act("final join+realize+output", ops)
    print("D5: graph complete")

    # ---- expose the controls on the modifier panel
    expose = [
        ("Res" + SWEEPS[0][0], "Length", "Sweep Spacing"),
        ("Cube" + SWEEPS[0][0], "Size", None),  # vector; skip for now
    ]
    for node, sock, name in expose[:1]:
        b.act("expose spacing", [
            {"op": "gn.expose_param", "args": {
                "group": GROUP, "node": node, "socket": sock,
                "name": name or sock, "kind": "float"}}])
    print("D6: Sweep Spacing exposed")


def phase_e(b):
    b.act("attach graph", [
        {"op": "gn.attach", "args": {
            "target": {"kind": "named", "value": "Room"},
            "group": GROUP}}])
    r = b.act("verify stats", [
        {"op": "gn.stats", "args": {
            "target": {"kind": "named", "value": "Room"}}}])
    print("E:", json.dumps(r, default=str)[:400])
    a = b.act("audit", [
        {"op": "scene.audit", "args": {"floor_z": -0.06}}])
    print("AUDIT:", json.dumps(a, default=str)[:400])
    sv = b.act("save", [
        {"op": "file.save_as", "args": {
            "path": "/home/riju279/Documents/code/blagent/vault/"
                    "audioroom.blend"}}])
    print("SAVED:", sv[0])


def main():
    from blagent.contract.material import load_library
    lib = load_library("tests/fixtures/materials_test.json")
    conc = lib["concrete_block_coarse"].bind_json()
    wood = lib["wood_panel_hollow"].bind_json()
    b = Build()
    try:
        phase_a(b)
        phase_b(b)
        phase_c(b, conc)
        phase_d(b, wood)
        phase_e(b)
        print("ROOM BUILD COMPLETE")
    finally:
        b.close()


main()
