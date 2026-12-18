import asyncio

import pytest

from blagent.bridge.blender_addon import make_server_and_pump
from blagent.bridge.client import BlagentClient


def _free_port() -> int:
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.mark.asyncio
async def test_round_trip_catalog_and_act(dispatcher):
    port = _free_port()
    make_server_and_pump(dispatcher, port=port)
    client = BlagentClient(port=port)
    await client.connect()

    resp = await client.catalog()
    assert resp.ok
    assert '"transform.set_location"' in resp.result["ops"]

    resp = await client.request("act", {
        "intent": "move the cube",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [2.0, 0.0, 1.0]}}],
        "gates": ["contact"],
    })
    assert resp.ok
    assert resp.result["status"] == "passed"
    await client.close()


@pytest.mark.asyncio
async def test_bad_method_refuses_with_did_you_mean(dispatcher):
    port = _free_port()
    make_server_and_pump(dispatcher, port=port)
    client = BlagentClient(port=port)
    await client.connect()
    resp = await client.request("catlog")
    assert not resp.ok
    assert resp.exit_code == 3
    assert "did you mean 'catalog'" in (resp.refusal.fix or "")
    await client.close()


@pytest.mark.asyncio
async def test_gate_failure_survives_the_wire(dispatcher):
    port = _free_port()
    make_server_and_pump(dispatcher, port=port)
    dispatcher.store.objects["Cube"]["penetration"] = 5.0
    client = BlagentClient(port=port)
    await client.connect()
    resp = await client.request("act", {
        "intent": "penetrating move",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [0.0, 0.0, -1.0]}}],
        "gates": ["contact"],
    })
    assert resp.ok is False
    assert resp.result["status"] == "rolled_back" if resp.result else True
    # the refusal path carries the gate verdict
    assert resp.result["exit_code"] == 4
    await client.close()
