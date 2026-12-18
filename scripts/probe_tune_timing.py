
import asyncio
import sys
import time

sys.path.insert(0, "src")

from blagent.bridge.client import BlagentClient


def sel(n):
    return {"kind": "named", "value": n}


async def main():
    c = BlagentClient(port=9841)
    await c.connect()

    async def act(intent, ops):
        r = await c.request("act", {"intent": intent, "ops": ops, "gates": []})
        assert r.ok, str(r.refusal or r.result)[:300]
        return r.result["ops"]

    ops = await act("setup cell", [
        {"op": "object.add_primitive",
         "args": {"kind": "cube", "name": "TCell", "size": 0.3,
                  "location": [0.0, 0.0, -15.0]}}])
    ops = await act("grid chain", [
        {"op": "gn.pipe", "args": {"target": sel("TCell"), "chain": [
            {"fx": "array_grid",
             "params": {"count_x": 4, "count_y": 4, "size_x": 4.0, "size_y": 4.0}},
            {"fx": "realize", "params": {}}]}}])
    grid_fx = ops[0].get("chain", [None])[0]
    print("grid fx:", grid_fx)

    ops = await act("stats 1", [
        {"op": "gn.stats", "args": {"target": sel("TCell")}}])
    print("before tune:", ops[-1].get("vertices"))

    ops = await act("tune", [
        {"op": "gn.tune", "args": {"target": sel("TCell"), "fx": grid_fx,
                                   "param": "Count X", "value": 9.0}}])
    await asyncio.sleep(2.0)  # many timer ticks; depsgraph gets cycles

    ops = await act("stats 2", [
        {"op": "gn.stats", "args": {"target": sel("TCell")}}])
    print("after tune + 2s:", ops[-1].get("vertices"))

    # second tune to a wilder value to remove doubt
    ops = await act("tune 2", [
        {"op": "gn.tune", "args": {"target": sel("TCell"), "fx": grid_fx,
                                   "param": "Count X", "value": 20.0}}])
    await asyncio.sleep(2.0)
    ops = await act("stats 3", [
        {"op": "gn.stats", "args": {"target": sel("TCell")}}])
    print("after tune 20 + 2s:", ops[-1].get("vertices"))
    await c.close()


asyncio.run(main())
