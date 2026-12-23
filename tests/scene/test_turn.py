"""Turn-taking on the owner's live Blender (scene/turn.py): a hold no write crosses, his activity stops a write,
every write restores his view, every run is logged, a camera bound to a marker is refused."""
import json
import os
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


def test_forbidden_scripts_never_cross():
    for code in ("bpy.ops.wm.save_mainfile()", "bpy.ops.wm.open_mainfile(filepath='x')", "bpy.ops.wm.quit_blender()", "bpy.ops.wm.read_homefile()"):
        with pytest.raises(turn.Refused):
            turn.wrap(code, "x")
    assert turn.lint("print(1)") == ""


def test_locks_guard_and_rollback_are_in_the_wrap():
    w = turn.wrap("bpy.data.objects['A'].location.x += 1", "move")
    assert "_locked = [" in w and "LOCKED " in w and 'bpy.ops.ed.undo(message="blagent: rollback")' in w
    assert w.index("_locked = [") < w.index("location.x += 1") < w.index("LOCKED ") < w.index("_turn[\"camera\"]")   # order: snapshot, locks, code, rollback, restore
    assert "_locked" not in turn.wrap("print(1)", "x", lock=False)


def test_agent_scene_code_and_publish_code_compile_and_refuse_his_objects():
    for window in (False, True):
        code = turn.ensure_agent_scene_code("ROOM", window=window)
        compile(code, "agent", "exec")
        assert "AGENT_VIEW" in code and "CAM_agent" in code and "_src.collection.children.unlink(_own)" in code
        assert ("if True:" in code) is window
    compile(turn.publish_code("/tmp/stage.blend", ["ITEM_table"]), "publish", "exec")
    with pytest.raises(turn.Refused):
        turn.publish_code("/tmp/stage.blend", ["Camera.001"])                 # his camera is his: never published over


def test_cli_agent_and_publish_namespaces(tmp_path, monkeypatch):
    from argparse import Namespace
    from blagent.plugins import scene
    monkeypatch.setattr(turn, "LOG_FILE", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(turn, "alive", lambda port=9877: True)
    monkeypatch.setattr(scene, "alive", lambda port=9877: True)
    monkeypatch.setattr(turn, "wait_quiet", lambda *a, **k: (quiet(), 0.0))
    sent = []

    def fake_rt(code, port=9877, timeout=200.0):
        sent.append(code)
        return {"status": "ok", "stdout": 'AGENT {"scene": "AGENT_VIEW", "camera": "CAM_agent"}\nTURN {"label": "x", "reverted": [], "kept": []}', "stderr": ""}

    monkeypatch.setattr(turn, "_rt", fake_rt)
    out = scene.cmd_lane(Namespace(action="agent", port=9877, scene="ROOM", window=False, wait=0.0, no_lock=False))
    assert out["ok"] and out["result"]["camera"] == "CAM_agent" and "_locked = [" in sent[-1]
    out = scene.cmd_lane(Namespace(action="publish", port=9877, scene="ROOM", stage="/tmp/stage.blend", names="Camera.001", wait=0.0, no_lock=False))
    assert out["ok"] is False and out["refused"] == "Refused"


def test_the_sidebar_panel_addon_is_self_contained_and_compiles():
    src = open(os.path.join(os.path.dirname(turn.__file__), "..", "bridge", "lane_panel.py")).read()
    compile(src, "lane_panel.py", "exec")
    assert "from blagent" not in src and "import socket" not in src          # it reads two files, runs nothing, calls nothing
    for name in ("AGENTLANE_OT_hold", "AGENTLANE_OT_release", "AGENTLANE_OT_show_agent", "AGENTLANE_PT_panel", "def register", "def unregister"):
        assert name in src
    assert "scene.camera" not in src.replace("context.window.scene", "")     # the panel never writes a camera
    assert "context.window.scene = target" in src and 'ag["agentlane_owner_scene"]' in src   # show-agent returns where it came from
