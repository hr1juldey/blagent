"""Probe: does a manually-wired GN tree (raw primitives) retune correctly?
Uses ONLY existing ops — no bridge changes. If manual wiring retunes but
the fx-built tree does not, the bug is in the fx builder's link order."""
import asyncio
import sys

sys.path.insert(0, "src")

from blagent.bridge.client import BlagentClient  # noqa: E402


def sel(n):
    return {"kind": "named", "value": n}


GROUP = f"mg_{__import__("time").time_ns() % 100000}"


def grp():
    return GROUP


async def main():
    c = BlagentClient(port=9841)
    await c.connect()

    async def act(intent, ops):
        r = await c.request("act", {"intent": intent, "ops": ops, "gates": []})
        if not r.ok:
            import json
            print("FAILED:", json.dumps(r.result)[:600])
        print(intent, "->", r.ok)
        assert r.ok
        return r.result["ops"]

    ops = await act("setup", [
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "ProbeCell", "size": 0.3,
                  "location": [0.0, 0.0, -12.0]}},
    ])

    # manual tree via raw primitives
    ops = await act("manual gn tree", [
        {"op": "gn.new_group", "args": {"name": GROUP}},
        {"op": "gn.add_node", "args": {"group": grp(),
                                       "type": "NodeGroupInput", "name": "gin"}},
        {"op": "gn.add_node", "args": {"group": grp(),
                                       "type": "NodeGroupOutput", "name": "gout"}},
        {"op": "gn.add_node", "args": {"group": grp(),
                                       "type": "GeometryNodeMeshGrid", "name": "grid",
                                       "x": -250.0, "y": 100.0}},
        {"op": "gn.add_node", "args": {"group": grp(),
                                       "type": "GeometryNodeInstanceOnPoints",
                                       "name": "inst", "x": 150.0, "y": 50.0}},
        {"op": "gn.add_node", "args": {"group": grp(),
                                       "type": "GeometryNodeRealizeInstances",
                                       "name": "rz", "x": 300.0, "y": 0.0}},
        {"op": "gn.set_param", "args": {"group": grp(), "node": "grid",
                                        "input": "Vertices X", "value": 4.0}},
        {"op": "gn.set_param", "args": {"group": grp(), "node": "grid",
                                        "input": "Vertices Y", "value": 4.0}},
        {"op": "gn.expose_param", "args": {"group": grp(), "node": "grid",
                                           "socket": "Vertices X", "name": "Count X",
                                           "kind": "int"}},
        {"op": "gn.link", "args": {"group": grp(), "from_node": "gin",
                                   "from_socket": "Geometry", "to_node": "inst",
                                   "to_socket": "Instance"}},
        {"op": "gn.link", "args": {"group": grp(), "from_node": "grid",
                                   "from_socket": "Mesh", "to_node": "inst",
                                   "to_socket": "Points"}},
        {"op": "gn.link", "args": {"group": grp(), "from_node": "inst",
                                   "from_socket": "Instances", "to_node": "rz",
                                   "to_socket": "Geometry"}},
        {"op": "gn.link", "args": {"group": grp(), "from_node": "rz",
                                   "from_socket": "Geometry", "to_node": "gout",
                                   "to_socket": "Geometry"}},
        {"op": "gn.attach", "args": {"target": sel("ProbeCell"), "group": GROUP}},
    ])

    ops = await act("stats A", [
        {"op": "gn.stats", "args": {"target": sel("ProbeCell")}}])
    v1 = ops[-1].get("vertices")
    print("manual stats 4x4 (separate plan):", v1)

    ops = await act("tune manual", [
        {"op": "gn.tune", "args": {"target": sel("ProbeCell"), "fx": GROUP,
                                   "param": "Count X", "value": 8.0}},
        {"op": "gn.stats", "args": {"target": sel("ProbeCell")}},
    ])
    v2 = ops[-1].get("vertices")
    print("manual stats after tune 8:", v2)

    await c.close()
    print("VERDICT:", "manual wiring RETUNES (link/expose ops fine; bug in fx builder)"
          if v2 != v1 else "manual wiring ALSO does not retune (tune/eval mechanism)")


asyncio.run(main())
