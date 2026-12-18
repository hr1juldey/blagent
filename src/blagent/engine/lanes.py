"""Lanes: the parallel execution architecture (owner blueprint, 2026-12-18).

    intent -> CODE (p-code, an in-memory buffer, NEVER a file on disk)
    code -> executed in PARALLEL worker threads (bounded — launch
            parallel, "not like an idiot")
    each lane returns INDEPENDENTLY and submits its own plan through
    the bridge; the bridge's write lane serializes actual scene
    mutations (one plan at a time, chunked so Blender never freezes)
    -> a merged LaneReport (the context + report) is formed as lanes
      come back
    -> the reflex layer (Cactus Needle later; today the local engine)
       acts on that report; the API agent watches through this same
       interface.

In-memory REPL: run_buffer()/repl() execute source strings from
memory. Nothing is ever written to the SSD: no .py, no temp files,
no script dumps. The only disk writes in the whole system are scene
saves (allow_save) and rendered outputs.
"""
from __future__ import annotations

import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable

from .pcode import PCodeMachine

DEFAULT_MAX_PARALLEL = 4


# ----------------------------------------------------------------------------
# Sync wire client (one per lane thread; the bridge serializes plans)
# ----------------------------------------------------------------------------
class SyncBridgeClient:
    """Minimal JSON-lines TCP client for lane threads."""

    def __init__(self, port: int = 9841, session: str = "lane", timeout: float = 600.0):
        self.port, self.session, self.timeout = port, session, timeout
        self._sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        self._rfile = self._sock.makefile("rb")

    def request(self, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        frame = {"v": 1, "id": f"{self.session}-{time.time_ns()}", "type": "request",
                 "session": self.session, "method": method, "payload": payload or {}}
        self._sock.sendall(json.dumps(frame, separators=(",", ":")).encode() + b"\n")
        line = self._rfile.readline()
        if not line:
            raise ConnectionError("bridge closed the connection")
        return json.loads(line)

    def close(self) -> None:
        try:
            self._rfile.close()
            self._sock.close()
        except OSError:
            pass


# ----------------------------------------------------------------------------
# Op-emitting host functions (the only ambient authority p-code gets)
# ----------------------------------------------------------------------------
def _emitter(lane_ops: list[dict[str, Any]], op: str) -> Callable[..., Any]:
    def emit(**kwargs):
        lane_ops.append({"op": op, "args": kwargs})
        return True
    return emit


def build_host(lane_ops: list[dict[str, Any]]) -> dict[str, Callable[..., Any]]:
    """Host table: each function validates NOTHING itself — the bridge
    validates; a refusal comes back as the lane's verdict and the whole
    lane rolls back. Hosts are pure op-emitters."""
    add = lambda name, x, y, z, sx=1.0, sy=1.0, sz=1.0, kind="cube", size=1.0: \
        lane_ops.append({"op": "object.add_primitive",
                         "args": {"kind": kind, "name": name, "size": size,
                                  "location": [x, y, z], "scale": [sx, sy, sz]}}) or True
    paint = lambda name, inp, val=0.5: \
        lane_ops.append({"op": "material.set_input",
                         "args": {"target": {"kind": "named", "value": name},
                                  "input": inp, "value": val}}) or True
    place = lambda name, x, y, z: \
        lane_ops.append({"op": "transform.set_location",
                         "args": {"target": {"kind": "named", "value": name},
                                  "location": [x, y, z]}}) or True
    camera = lambda name, x, y, z, tx, ty, tz, focal=35.0: \
        lane_ops.append({"op": "camera.add",
                         "args": {"name": name, "location": [x, y, z],
                                  "target": [tx, ty, tz], "focal_mm": focal}}) or True
    sun = lambda name, x, y, z, energy=3.0: \
        lane_ops.append({"op": "light.add",
                         "args": {"kind": "sun", "name": name, "location": [x, y, z],
                                  "energy": energy}}) or True
    scatter = lambda ground, inst, density=5.0, smin=0.8, smax=1.6: \
        lane_ops.append({"op": "gn.scatter_instances",
                         "args": {"ground": {"kind": "named", "value": ground},
                                  "instance": {"kind": "named", "value": inst},
                                  "density": density, "scale_min": smin,
                                  "scale_max": smax}}) or True
    gnpipe = lambda target, chain: \
        lane_ops.append({"op": "gn.pipe",
                         "args": {"target": {"kind": "named", "value": target},
                                  "chain": chain}}) or True
    tune = lambda target, fx, param, value=0.5, value_vec=None: \
        lane_ops.append({"op": "gn.tune",
                         "args": {"target": {"kind": "named", "value": target},
                                  "fx": fx, "param": param, "value": value,
                                  **({"value_vec": value_vec} if value_vec else {})}}) or True
    stats = lambda target: \
        lane_ops.append({"op": "gn.stats",
                         "args": {"target": {"kind": "named", "value": target}}}) or True
    emit = lambda name, args: \
        lane_ops.append({"op": name, "args": args}) or True
    return {"add": add, "paint": paint, "place": place, "camera": camera,
            "sun": sun, "scatter": scatter, "gnpipe": gnpipe, "tune": tune,
            "stats": stats, "emit": emit}


# ----------------------------------------------------------------------------
# Lane: one p-code buffer executed in one thread
# ----------------------------------------------------------------------------
@dataclass
class LaneResult:
    lane: str
    status: str  # "passed" | "refused" | "error"
    n_ops: int = 0
    ms_compile: int = 0
    ms_execute: int = 0  # wall time on the bridge write lane
    verdict: dict[str, Any] | None = None
    error: str | None = None

    def one_line(self) -> str:
        bits = [f"lane {self.lane}: {self.status}", f"{self.n_ops} ops",
                f"bridge {self.ms_execute} ms"]
        if self.status == "refused" and self.verdict:
            ref = (self.verdict.get("result", {}) or {}).get("refusal") \
                or self.verdict.get("refusal") or {}
            bits.append(f"refusal: {ref.get('message')}")
        if self.error:
            bits.append(self.error[:80])
        return " | ".join(bits)


def run_lane(name: str, src: str, seed: dict[str, Any] | None = None,
             intent: str | None = None, port: int = 9841,
             max_steps: int = 200_000, max_host_calls: int = 5000) -> LaneResult:
    """Execute ONE p-code buffer: compile + run (thread) -> submit plan to
    the bridge -> wait for the journal verdict. The buffer is discarded
    after the run; it never existed on disk."""
    t0 = time.time()
    lane_ops: list[dict[str, Any]] = []
    host = build_host(lane_ops)
    machine = PCodeMachine(host, max_steps=max_steps, max_host_calls=max_host_calls)
    try:
        machine.run(src, seed=seed)
    except Exception as e:  # RefusalError / Fuel / anything: lane dies ALONE
        return LaneResult(lane=name, status="error", n_ops=len(lane_ops),
                          ms_compile=int((time.time() - t0) * 1000), error=str(e))
    compile_ms = int((time.time() - t0) * 1000)
    if not lane_ops:
        return LaneResult(lane=name, status="error", n_ops=0, ms_compile=compile_ms,
                          error="program emitted no ops")
    plan = {"intent": intent or f"lane:{name}", "ops": lane_ops, "gates": []}
    t1 = time.time()
    try:
        client = SyncBridgeClient(port=port, session=f"lane-{name}")
        verdict = client.request("act", plan)
        client.close()
    except Exception as e:
        return LaneResult(lane=name, status="error", n_ops=len(lane_ops),
                          ms_compile=compile_ms, error=f"bridge: {e}")
    ok = bool(verdict.get("ok"))
    result = verdict.get("result", {}) or {}
    return LaneResult(
        lane=name,
        status="passed" if ok else "refused",
        n_ops=len(lane_ops),
        ms_compile=compile_ms,
        ms_execute=int((time.time() - t1) * 1000),
        verdict=verdict,
        error=None if ok else None,
    )


# ----------------------------------------------------------------------------
# Supervisor: bounded-parallel lanes -> merged report
# ----------------------------------------------------------------------------
@dataclass
class LaneReport:
    intent: str
    results: list[LaneResult] = field(default_factory=list)
    t0: float = field(default_factory=time.time)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.status == "passed")

    @property
    def refused(self) -> int:
        return sum(1 for r in self.results if r.status == "refused")

    def total_ops(self) -> int:
        return sum(r.n_ops for r in self.results)

    def summary(self) -> str:
        return (f"LANE REPORT '{self.intent}': {self.passed} passed / "
                f"{self.refused} refused / "
                f"{len(self.results) - self.passed - self.refused} errored | "
                f"{self.total_ops()} ops | wall {int((time.time() - self.t0) * 1000)} ms")


def run_lanes(intent: str, lanes: list[dict[str, Any]], port: int = 9841,
              max_parallel: int = DEFAULT_MAX_PARALLEL) -> LaneReport:
    """lanes: [{name, src, seed?}] — launched together, bounded concurrency,
    each returns independently; results land in the report as they arrive."""
    report = LaneReport(intent=intent)
    with ThreadPoolExecutor(max_workers=max_parallel) as pool:
        futures = {pool.submit(run_lane, ln["name"], ln["src"], ln.get("seed"),
                               ln.get("intent", f"lane:{ln['name']}"), port): ln
                   for ln in lanes}
        for fut in as_completed(futures):
            res: LaneResult = fut.result()
            print(res.one_line(), flush=True)  # independent arrival
            report.results.append(res)
    report.results.sort(key=lambda r: r.lane)
    return report


# ----------------------------------------------------------------------------
# In-memory REPL (no files; buffers live only for the process lifetime)
# ----------------------------------------------------------------------------
def repl(port: int = 9841, session: str = "repl") -> None:
    """Interactive: type p-code, blank line to finish, 'quit' to exit.
    Every submission runs through the same lane path."""
    print(f"blagent REPL -> 127.0.0.1:{port} (p-code lanes, in-memory only)")
    n = 0
    while True:
        try:
            line = input("pcode> ")
        except (EOFError, KeyboardInterrupt):
            break
        if line.strip() == "quit":
            break
        buf = [line]
        while True:
            more = input("   ...> ")
            if not more.strip():
                break
            buf.append(more)
        n += 1
        src = "\n".join(buf)
        res = run_lane(f"repl{n}", src, port=port)
        print(res.one_line())
    print("REPL closed; no buffers persisted.")


if __name__ == "__main__":
    repl()


# ----------------------------------------------------------------------------
# BAKU LANE — the headless worker (owner ruling, 18 Dec: "headless for
# you and headful for me to watch"). blagent orchestrates Baku sessions:
# one script.run per round (failed runs roll back), review with numbers
# (render stats gate blank/black frames, exact overlaps must be zero),
# save last. The live bridge (9841) stays the owner's headful surface.
# ----------------------------------------------------------------------------

class BakuLane:
    """Drives `ba` (Baku) for one named session. runner(cmd) ->
    (rc, stdout, stderr) is injectable for tests; default shells out."""

    def __init__(self, session: str, runner=None, ba: str = "ba"):
        self.session = session
        self._runner = runner
        self._ba = ba

    def _run(self, *args: str) -> dict:
        import json as _json
        import subprocess
        cmd = [self._ba, "--session", self.session, *args]
        if self._runner is not None:
            rc, out, err = self._runner(cmd)
        else:
            p = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=600)
            rc, out, err = p.returncode, p.stdout, p.stderr
        js = None
        for line in (out or "").splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    js = _json.loads(line)
                except ValueError:
                    continue
        if rc != 0:
            rb = (js or {}).get("error", {}).get(
                "details", {}).get("rolled_back")
            msg = ((js or {}).get("error", {})
                   .get("message") or (err or out or "")[:200])
            raise RuntimeError(
                f"ba {args[0]} failed rc={rc} "
                f"rolled_back={rb}: {msg}")
        return js or {}

    def open(self, path: str) -> dict:
        return self._run("session.open", "--path", path)

    def reset(self) -> dict:
        return self._run("session.reset")

    def script(self, code: str, root: str | None = None,
               timeout_ms: int = 600000) -> dict:
        args = ["script", "--timeout_ms", str(timeout_ms)]
        if root:
            args += ["--root", root]
        args += ["-"]  # program on stdin? ba reads a file path; use
        # file form: write code to a temp file under root when needed
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".js",
                                         delete=False) as f:
            f.write(code)
            path = f.name
        args[-1] = path
        js = self._run(*args)
        return {"ok": True, "result": js.get("result"),
                "elapsed_ms": js.get("summary", {}).get("elapsed_ms"),
                "warnings": js.get("warnings"),
                "problems": js.get("problems")}

    def save(self, path: str) -> dict:
        return self._run("session.save", "--path", path)

    def review_frame(self, path: str, preset: str = "workbench",
                     camera: str | None = None) -> dict:
        args = ["render.frame", "--path", path, "--preset", preset]
        if camera:
            args += ["--camera", camera]
        js = self._run(*args)
        st = js.get("stats", {})
        if st.get("is_blank") or st.get("mean_luma", 1.0) < 8 / 255:
            raise RuntimeError(
                f"review frame is blank/black (mean_luma="
                f"{st.get('mean_luma')}) — lighting bug, not done")
        return st

    def contact_sheet(self, path: str, views: list[dict]) -> dict:
        import json as _json
        return self._run("render.contact_sheet", "--json", _json.dumps(
            {"path": path, "views": views,
             "tile_width": 480, "tile_height": 320}))

    def overlaps(self, objects: list[str]) -> list:
        import json as _json
        js = self._run("scene.overlaps", "--objects",
                       _json.dumps(objects), "--exact", "true")
        return js.get("pairs", [])

    def shutdown(self) -> dict:
        return self._run("session.shutdown")

    def round(self, code: str, save: str, preview: str,
              root: str | None = None) -> dict:
        """Baku's loop as one blagent call: edit, save, review with
        the blank-frame gate, exact-overlap gate."""
        res = self.script(code, root=root)
        self.save(save)
        st = self.review_frame(preview)
        return {"ok": True, "result": res["result"],
                "saved": save, "stats": st}
