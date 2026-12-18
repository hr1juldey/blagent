"""Blender-side bridge: the blagent socket server inside Blender 5.3.

ARCHITECTURE (the pattern that survives inside Blender):
- A background thread runs a ThreadingTCPServer speaking JSON lines.
  bpy is NEVER touched from this thread (not thread-safe).
- Requests land on a queue; a modal timer operator on the main thread
  drains the queue, executes through the Dispatcher, and completes the
  waiting handler with the response.
- Server-push events (scene deltas after each op) ride the same socket:
  multi-client, multi-session — the reason we are a socket and not MCP.

Skeleton status: wiring complete; bpy store methods land in P0
(snapshot/rollback first, then ops).
"""
from __future__ import annotations

import json
import queue
import socketserver
import threading
import traceback
from typing import Any, Optional

PORT_DEFAULT = 9841

try:
    import bpy  # type: ignore
    HAVE_BPY = True
except ImportError:  # tests / host side
    bpy = None  # type: ignore[assignment]
    HAVE_BPY = False


class _Job:
    __slots__ = ("raw", "response", "done")

    def __init__(self, raw: bytes):
        self.raw = raw
        self.response: Optional[bytes] = None
        self.done = threading.Event()


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        server: "Server" = self.server  # type: ignore[assignment]
        for line in self.rfile:
            if not line.strip():
                continue
            job = _Job(line)
            server.jobs.put(job)
            job.done.wait(timeout=60.0)
            if job.response is None:
                job.response = json.dumps({
                    "ok": False, "exit_code": 6,
                    "refusal": {"code": 6, "message": "bridge timeout"},
                }).encode()
            self.wfile.write(job.response + b"\n")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port: int = PORT_DEFAULT):
        self.jobs: "queue.Queue[_Job]" = queue.Queue()
        super().__init__(("127.0.0.1", port), Handler)


def execute_frame(raw: bytes, dispatcher) -> bytes:
    """Main-thread: decode, dispatch, encode. Never raises."""
    from ...contract.common import ExitCode, Refusal, RefusalError
    from ...contract.envelope import Request, Response
    from ..protocol import decode_line, error_response

    in_reply_to: Optional[str] = None
    session = "default"
    try:  # correlate refusals even when decode refuses the frame
        _head = json.loads(raw)
        in_reply_to = _head.get("id")
        session = _head.get("session", "default")
    except Exception:
        pass
    try:
        frame = decode_line(raw)
        if not isinstance(frame, Request):
            raise RefusalError(Refusal(code=ExitCode.INVALID,
                                       message="only requests are executed"))
        in_reply_to = frame.id
        session = frame.session
        resp = dispatcher.dispatch(frame)
        return (json.dumps(resp.model_dump(), separators=(",", ":")) + "\n").encode()
    except RefusalError as e:
        return (json.dumps(error_response(in_reply_to, e.refusal, session)
                           .model_dump(), separators=(",", ":")) + "\n").encode()
    except Exception:
        return (json.dumps(
            Response(in_reply_to=in_reply_to, session=session, ok=False,
                     exit_code=ExitCode.INTERNAL,
                     refusal=Refusal(code=ExitCode.INTERNAL,
                                     message=traceback.format_exc(limit=3))
                     ).model_dump(), separators=(",", ":")) + "\n").encode()


def process_jobs(server: Server, dispatcher, limit: int = 8) -> int:
    """Drain jobs on the MAIN thread. Returns the number processed."""
    n = 0
    while n < limit:
        try:
            job = server.jobs.get_nowait()
        except queue.Empty:
            break
        job.response = execute_frame(job.raw, dispatcher)
        job.done.set()
        n += 1
    return n


def make_server_and_pump(dispatcher, port: int = PORT_DEFAULT):
    """Host-side / test-side server that processes jobs in a simple loop
    thread (used when not inside Blender)."""
    server = Server(port)

    def _loop():
        while True:
            job = server.jobs.get()
            job.response = execute_frame(job.raw, dispatcher)
            job.done.set()

    threading.Thread(target=_loop, daemon=True).start()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# ---------------------------------------------------------------------------
# Blender addon entry points (5.3)
# ---------------------------------------------------------------------------
def _register_addon():  # pragma: no cover — needs a real Blender
    import bpy  # local import keeps the module importable headless

    class BLAGENT_OT_pump(bpy.types.Operator):
        bl_idname = "blagent.pump"
        bl_label = "blagent bridge pump"
        _timer = None

        def modal(self, context, event):
            if event.type == "TIMER":
                server = getattr(bpy, "blagent_server", None)
                dispatcher = getattr(bpy, "blagent_dispatcher", None)
                if server and dispatcher:
                    process_jobs(server, dispatcher)
            return {"PASS_THROUGH"}

        def execute(self, context):
            wm = context.window_manager
            self._timer = wm.event_timer_add(0.05, window=context.window)
            wm.modal_handler_add(self)
            return {"RUNNING_MODAL"}

    def register():
        bpy.utils.register_class(BLAGENT_OT_pump)
        server = Server(PORT_DEFAULT)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        bpy.blagent_server = server
        bpy.ops.blagent.pump()

    def unregister():
        server = getattr(bpy, "blagent_server", None)
        if server:
            server.shutdown()
        try:
            bpy.utils.unregister_class(BLAGENT_OT_pump)
        except RuntimeError:
            pass

    return register, unregister


if HAVE_BPY:  # pragma: no cover
    register, unregister = _register_addon()
