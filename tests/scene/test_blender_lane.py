import json
import socket
import threading

import pytest

from blagent.scene.blender_lane import alive, rt


def _fake_server(reply):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def run():
        conn, _ = srv.accept()
        buf = b""
        while not buf.endswith(b"\0"):
            buf += conn.recv(4096)
        assert json.loads(buf[:-1])["type"] == "execute"
        conn.sendall(reply + b"\0")
        conn.close()

    threading.Thread(target=run, daemon=True).start()
    return srv, port


def test_rt_returns_stdout_and_stderr():
    srv, port = _fake_server(json.dumps({"status": "ok", "stdout": "2\n", "stderr": "", "message": ""}).encode())
    try:
        r = rt("print(1 + 1)", port=port)
    finally:
        srv.close()
    assert r["status"] == "ok" and r["stdout"] == "2\n"


def test_rt_surfaces_an_error_message():
    srv, port = _fake_server(json.dumps({"status": "error", "message": "Please select a file"}).encode())
    try:
        r = rt("bpy.ops.x()", port=port)
    finally:
        srv.close()
    assert r["status"] == "error" and "select a file" in r["message"]


def test_alive_is_false_on_a_dead_port():
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    assert alive(port=port) is False
