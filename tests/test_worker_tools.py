"""Worker-tier tool surface tests: typed contracts emit correct ops
through a fake bridge; refusals become tool errors; audit parses into
tier-1 verdicts. Needle itself is not loaded here (weights cost)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent.engine.worker import _build_tools  # noqa: E402


class FakeBridge:
    def __init__(self, replies=None):
        self.requests = []
        self.replies = list(replies or [])

    def request(self, method, payload):
        self.requests.append((method, payload))
        if self.replies:
            return self.replies.pop(0)
        return {"ok": True, "result": {"ops": [{}]}}


def tools_from(bridge):
    table = {}
    for t in _build_tools(bridge):
        # cactus @tool wraps callables; the schema carries the name
        name = getattr(t, "name", None) or getattr(
            getattr(t, "__wrapped__", t), "__name__", "")
        table[name] = getattr(t, "__wrapped__", t)
    return table


AUDIT_OK = {"ok": True, "result": {"ops": [{
    "n_objects": 2, "n_audited": 2, "truncated": False, "floor_z": 0.0,
    "n_bbox_overlaps": 0,
    "entries": [{"name": "Depot", "world_bounds": [7, -1, 0, 9, 1, 2],
                 "world_location": [8.0, 0.0, 1.0],
                 "evaluated_vertices": 8, "below_floor": False}],
    "issues": []}]}}


def test_add_object_emits_primitive_op():
    b = FakeBridge()
    t = tools_from(b)
    r = t["add_object"]("cube", "Depot", 2.0, 8.0, 0.0, 1.0)
    assert r["ok"]
    method, payload = b.requests[0]
    assert method == "act"
    op = payload["ops"][0]
    assert op["op"] == "object.add_primitive"
    assert op["args"]["location"] == [8.0, 0.0, 1.0]
    assert op["args"]["size"] == 2.0


def test_move_object_targets_named_selector():
    b = FakeBridge()
    t = tools_from(b)
    t["move_object"]("Ghost", 0.0, 0.0, 5.0)
    op = b.requests[0][1]["ops"][0]
    assert op["op"] == "transform.set_location"
    assert op["args"]["target"] == {"kind": "named", "value": "Ghost"}


def test_refusal_becomes_structural_error():
    b = FakeBridge([{"ok": False, "refusal": {"code": 4, "message": "nope"}}])
    t = tools_from(b)
    r = t["move_object"]("Ghost", 0.0, 0.0, 5.0)
    assert "error" in r and "nope" in r["error"]


def test_audit_scene_reports_tier1():
    b = FakeBridge([AUDIT_OK])
    t = tools_from(b)
    r = t["audit_scene"]()
    assert r["n_objects"] == 2
    assert r["tier1"].startswith("TIER-1 PASS")
    assert r["floor_violations"] == 0


def test_apply_fx_array_grid_chain():
    b = FakeBridge()
    t = tools_from(b)
    t["apply_fx"]("Depot", "array_grid", 3, 5)
    op = b.requests[0][1]["ops"][0]
    assert op["op"] == "gn.pipe"
    chain = op["args"]["chain"]
    assert chain[0]["fx"] == "array_grid"
    assert chain[0]["params"]["count_x"] == 3
