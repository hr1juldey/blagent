"""The `blagent scene` group, called through its handler functions (no subprocess, no Blender: the lane talks to a fake bridge)."""
import json
import socket
import threading
from argparse import Namespace

import pytest

from blagent import extensions
from blagent.cli import main
from blagent.plugins import scene as cli
from blagent.scene import checks

REP = {"bounds": {"drum": [[0.06, 5.31, 0.075], [0.64, 5.89, 0.955]]},
       "items": {"drum": [[0.06, 5.31, 0.075], [0.64, 5.89, 0.955]]},
       "supports": {"brick": [[0.2, 5.5, 0.0], [0.5, 5.7, 0.075]], "floor": [[-1.2, 0, -0.1], [1, 6, 0.0]]},
       "corridor": [0.0, 0.95, 0.0, 1.2], "ignore_prefixes": ["floor"]}


def test_check_report_ok_is_true_for_a_clean_report(tmp_path):
    out = checks.run_report(REP)
    assert out["ok"] is True and out["support_gaps"] == {}
    path = tmp_path / "rep.json"
    path.write_text(json.dumps(REP))
    assert cli.cmd_check(Namespace(report=str(path))) == out


def test_run_report_names_each_fault():
    rep = {"bounds": {"drum": [[0.06, 5.31, 0.075], [0.64, 5.89, 0.955]], "brick": [[0.2, 5.5, 0.0], [0.5, 5.7, 0.075]],
                     "box": [[0.3, 0.5, 0], [0.6, 0.8, 0.4]]},
           "items": {"drum": [[0.06, 5.31, 0.2], [0.64, 5.89, 0.955]]},
           "supports": {"brick": [[0.2, 5.5, 0.0], [0.5, 5.7, 0.075]]}, "corridor": [0.0, 0.95, 0.0, 1.2]}
    out = checks.run_report(rep)
    assert out["ok"] is False
    assert out["support_gaps"] == {"drum": ("brick", 125.0)} and out["corridor"] == ["box"]
    assert checks.run_report({"bounds": {"a": [[0, 0, 0], [0.3, 0.3, 0.3]], "b": [[0.1, 0.1, 0.1], [0.4, 0.4, 0.4]]}})["intersections"] == [("a", "b", [200, 200, 200])]


def test_the_shell_is_excluded_by_prefix_from_every_check():
    rep = {"bounds": {"room_floor": [[-1.2, 0, -0.1], [1.0, 6, 0.0]], "box": [[0.3, 0.5, 0], [0.6, 0.8, 0.4]], "drum": [[0.1, 5.3, 0], [0.6, 5.9, 0.9]]},
           "items": {"box": [[0.3, 0.5, 0], [0.6, 0.8, 0.4]]}, "supports": {"room_floor": [[-1.2, 0, -0.1], [1.0, 6, 0.0]]},
           "corridor": [0.0, 0.95, 0.0, 1.2], "ignore_prefixes": ["room_"]}
    out = checks.run_report(rep)
    assert out["intersections"] == [] and out["support_gaps"] == {} and out["corridor"] == ["box"]


def test_floor_is_the_metrology_in_metres():
    a = Namespace(u=337, v=450, f=720, cx=337, cy=450, h=1.5, pitch=45.0, roll=0.0)
    out = cli.cmd_floor(a)
    assert out["ok"] is True and out["point_m"][0] == 1.5 and out["point_m"][2] == pytest.approx(2.1213, abs=1e-4)
    above = cli.cmd_floor(Namespace(u=337, v=0, f=720, cx=337, cy=450, h=1.5, pitch=10.0, roll=0.0))
    assert above == {"ok": False, "point_m": None, "error": "pixel at or above the horizon"}


def test_cloth_report_through_the_group(tmp_path):
    path = tmp_path / "rag.json"
    path.write_text(json.dumps({"rag": {"bounds": {"inside_bucket": 0, "nan": 0, "z": [0.151, 0.48]}}}))
    assert cli.cmd_cloth(Namespace(report=str(path))) == {"ok": True, "inside_bucket": 0, "nan": 0, "z_min": 0.151}


def _fake_bridge(reply, connections=2):
    """A bridge that answers each of `connections` requests (the lane probes, then asks)."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(2)
    port = srv.getsockname()[1]

    def run():
        for _ in range(connections):
            conn, _ = srv.accept()
            conn.settimeout(5.0)
            buf = b""
            while not buf.endswith(b"\0"):
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
            if buf.endswith(b"\0"):
                conn.sendall(json.dumps(reply).encode() + b"\0")
            conn.close()

    threading.Thread(target=run, daemon=True).start()
    return srv, port


def test_lane_reads_the_open_file_from_the_bridge():
    srv, port = _fake_bridge({"status": "ok", "stdout": "/home/riju279/scenes/x_v1.blend\n", "stderr": "", "message": ""})
    try:
        assert cli.cmd_lane(Namespace(port=port)) == {"alive": True, "file": "/home/riju279/scenes/x_v1.blend", "hold": None}   # 23 Dec: status carries the hold state
    finally:
        srv.close()
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    dead = probe.getsockname()[1]
    probe.close()
    assert cli.cmd_lane(Namespace(port=dead)) == {"alive": False, "file": None, "hold": None}


def test_the_group_is_registered_and_runs_one_json_line(capsys):
    extensions.load()
    assert "scene" in extensions.REGISTRY["commands"]
    assert main(["scene", "floor", "337", "450", "--f", "720", "--cx", "337", "--cy", "450", "--h", "1.5", "--pitch", "45"]) == 0
    line = capsys.readouterr().out.strip().splitlines()[-1]
    assert json.loads(line)["point_m"][0] == 1.5
    assert main(["scene", "floor", "337", "0", "--f", "720", "--cx", "337", "--cy", "450", "--h", "1.5", "--pitch", "10"]) == 1
