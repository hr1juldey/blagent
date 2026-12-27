"""Where the Blender code runs. SocketLane: the owner's open Blender through the blender-mcp add-on (execute_code only).
LocalLane: the bpy module in this process, headless, so the whole harness can be tested with no window and no add-on."""
import contextlib, io, json, socket


class SocketLane:
    def __init__(s, host='127.0.0.1', port=9876, timeout=120):
        s.address, s.timeout = (host, port), timeout

    def run(s, code):
        with socket.create_connection(s.address, timeout=s.timeout) as sock:
            sock.sendall(json.dumps(dict(type='execute_code', params=dict(code=code))).encode())
            buf = b''
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    raise RuntimeError('Blender closed the connection before answering')
                buf += chunk
                try:
                    reply = json.loads(buf.decode())
                    break
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
        if reply.get('status') != 'success':
            raise RuntimeError(f'Blender refused the code: {str(reply.get("message", reply))[:400]}')
        return (reply.get('result') or {}).get('result', '')


class LocalLane:
    def run(s, code):
        import bpy  # noqa: F401  (fails here with a clear message when bpy is not installed)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(code, '<room>', 'exec'), {'__name__': 'room_snippet'})
        return out.getvalue()
