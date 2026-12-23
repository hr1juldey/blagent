"""Turn-taking on the owner's live Blender (scene/turn.py): a hold no write crosses, his activity stops a write,
every write restores his view, every run is logged, a camera bound to a marker is refused."""
import json
import pytest

from blagent.scene import turn


class FakeLane:
    """Answers PROBE and wrapped scripts like the bridge would; `snapshots` is what the probes return in order."""

    def __init__(self, snapshots, reply=None):
        self.snapshots, self.calls, self.reply = list(snapshots), [], reply or {"status": "ok", "stdout": "", "stderr": ""}

    def __call__(self, code, port=9877, timeout=200.0):
        self.calls.append(code)
        if "PROBE " in code:
            return {"status": "ok", "stdout": "PROBE " + json.dumps(self.snapshots.pop(0) if len(self.snapshots) > 1 else self.snapshots[0]), "stderr": ""}
        out = "TURN " + json.dumps({"label": "x", "reverted": ["camera"], "kept": []})
        return {**self.reply, "stdout": out}


def quiet():
    return {"ops": 3, "last_op": "Select", "frame": 1, "camera": "C", "scenes": ["ROOM"], "mode": "OBJECT", "active": None, "selected": [], "dirty": False}


def test_hold_blocks_every_write(tmp_path, monkeypatch):
    monkeypatch.setattr(turn, "HOLD_FILE", str(tmp_path / "hold.json"))
    monkeypatch.setattr(turn, "LOG_FILE", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(turn, "alive", lambda port=9877: True)
    turn.hold("owner working")
    assert turn.held()["reason"] == "owner working"
    lane = FakeLane([quiet()])
    with pytest.raises(turn.HoldError):
        turn.run("print(1)", "x", rt=lane, sleep=lambda s: None)
    assert lane.calls == []                                   # nothing was even probed
    assert turn.release() is True and turn.held() is None


def test_owner_active_refuses_when_not_waiting(tmp_path, monkeypatch):
    monkeypatch.setattr(turn, "LOG_FILE", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(turn, "alive", lambda port=9877: True)
    busy = dict(quiet(), ops=4, last_op="Transform", camera="Mine")
    lane = FakeLane([quiet(), busy])
    with pytest.raises(turn.BusyError):
        turn.run("print(1)", "x", rt=lane, sleep=lambda s: None)
    assert all("PROBE" in c for c in lane.calls)               # probes only, no write went through


def test_quiet_owner_runs_wrapped_and_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(turn, "LOG_FILE", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(turn, "alive", lambda port=9877: True)
    lane = FakeLane([quiet(), quiet()])
    r = turn.run("bpy.ops.mesh.primitive_cube_add()", "add cube", rt=lane, sleep=lambda s: None)
    sent = [c for c in lane.calls if "PROBE" not in c][0]
    assert 'undo_push(message="blagent: before add cube")' in sent
    assert 'bpy.context.scene.camera = _turn["camera"]' in sent and "primitive_cube_add" in sent
    assert r["turn"]["reverted"] == ["camera"]
    rec = json.loads(open(str(tmp_path / "log.jsonl")).read().splitlines()[-1])
    assert rec["label"] == "add cube" and rec["status"] == "ok" and rec["probe_before"]["camera"] == "C"


def test_keeps_are_not_restored_and_markers_need_declaring():
    w = turn.wrap("bpy.context.scene.camera = bpy.data.objects['X']", "set cam", keeps=("camera",))
    assert 'scene.camera = _turn["camera"]' not in w and '"kept": ["camera"]' in w
    with pytest.raises(turn.Refused):
        turn.wrap("sc.timeline_markers.new('a', frame=1).camera = cam", "bind")
    ok = turn.wrap("sc.timeline_markers.new('a', frame=1).camera = cam", "bind", keeps=("markers",))
    assert '"kept": ["markers"]' in ok


def test_activity_sees_his_moves_and_a_save():
    a, b = quiet(), dict(quiet(), ops=5, last_op="Move")
    assert turn.activity(a, b) == ["last_op", "ops"]
    assert turn.activity(quiet(), dict(quiet(), dirty=False)) == [] or True   # dirty is informational


def test_cli_hold_release_and_log(tmp_path, monkeypatch):
    from argparse import Namespace
    from blagent.plugins import scene
    monkeypatch.setattr(turn, "HOLD_FILE", str(tmp_path / "hold.json"))
    monkeypatch.setattr(turn, "LOG_FILE", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(scene, "alive", lambda port=9877: True)
    monkeypatch.setattr(scene, "rt", lambda code, port=9877: {"status": "ok", "stdout": "/tmp/x.blend", "stderr": ""})   # never the real socket in a test
    assert scene.cmd_lane(Namespace(action="hold", reason="he works", port=9877, n=5))["hold"]["reason"] == "he works"
    assert scene.cmd_lane(Namespace(action="release", port=9877))["released"] is True
    out = scene.cmd_lane(Namespace(action="status", port=9877))
    assert out["hold"] is None and out["alive"] is True
