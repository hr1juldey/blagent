"""Blender Lab bridge client (127.0.0.1:9877): request = JSON + ONE NUL byte, response = JSON + NUL.
Returns status, stdout, stderr, message. Use this lane for anything that runs an operator or needs the error text;
the 7701 pump returns none of that and dies when a file is reloaded inside it (23 Dec)."""
import json
import socket


def rt(code, port=9877, host="127.0.0.1", timeout=200.0):
    """Run Python inside the live Blender; returns the reply dict."""
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall((json.dumps({"type": "execute", "strict_json": True, "code": code}) + "\0").encode())
        buf = b""
        while not buf.endswith(b"\0"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    finally:
        s.close()
    return json.loads(buf[:-1] or b"{}")


def alive(port=9877, host="127.0.0.1", timeout=1.0):
    """True when a bridge answers on the port."""
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False
