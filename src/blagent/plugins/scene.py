"""`blagent scene`: the scene pack's numbers as commands, one JSON line each (docs/scene/00_README.md routes to them).
Wired as a plugin command (extensions.register_command), the pattern `blagent director` uses for a group with
subcommands: the kernel (cli.py) stays closed. Pure Python; the only socket is the lane probe.

  blagent scene floor U V --f F --cx CX --cy CY --h H --pitch P [--roll R]   a photo pixel -> floor metres (metrology)
  blagent scene check REPORT.json        intersections, support gaps, corridor intrusions (checks.run_report); ok = all empty
  blagent scene cloth REPORT.json        a NeDO rag bake judged: inside_bucket 0, nan 0, nothing under the floor
  blagent scene lane [--port 9877]       the Blender Lab bridge: alive, and the file it has open
Exit code 0 when the line says ok, 1 otherwise (the numbers decide).
"""
from __future__ import annotations

import json

from blagent.scene import checks, metrology
import os
from blagent.scene.blender_lane import alive, rt

HANDLERS = {}


def _handler(name):
    def deco(fn):
        HANDLERS[name] = fn
        return fn
    return deco


def _load(path):
    with open(path) as fh:
        return json.load(fh)


@_handler("floor")
def cmd_floor(a) -> dict:
    r = metrology.floor_point(a.u, a.v, a.f, a.cx, a.cy, a.h, a.pitch, a.roll)
    if r is None:
        return {"ok": False, "point_m": None, "error": "pixel at or above the horizon"}
    return {"ok": True, "point_m": [r[0], r[1], r[2]], "axes": ["forward_m", "right_m", "range_m"]}


@_handler("check")
def cmd_check(a) -> dict:
    return checks.run_report(_load(a.report))


@_handler("cloth")
def cmd_cloth(a) -> dict:
    ok, d = checks.cloth_report_ok(_load(a.report))
    return {"ok": ok, **d}


@_handler("lane")
def cmd_lane(a) -> dict:
    from blagent.scene import turn
    action = getattr(a, "action", "status") or "status"
    if action == "hold":
        return {"ok": True, "hold": turn.hold(a.reason)}
    if action == "release":
        return {"ok": True, "released": turn.release()}
    if action == "log":
        return {"ok": True, "log": turn.log_tail(a.n)}
    out = {"alive": alive(a.port), "file": None, "hold": turn.held()}
    if action in ("run", "agent", "publish"):
        if not out["alive"]:
            return {**out, "ok": False, "error": "no live Blender"}
        try:
            if action == "run":
                code, label, keeps = open(a.script).read(), a.label or os.path.basename(a.script), tuple(k for k in a.keep.split(",") if k)
            elif action == "agent":
                code, label, keeps = turn.ensure_agent_scene_code(a.scene, window=a.window), "agent scene", ()
            else:
                names = [n for n in a.names.split(",") if n]
                code, label, keeps = turn.publish_code(a.stage, names, a.scene), "publish " + ",".join(names)[:40], ()
            r = turn.run(code, label, keeps=keeps, wait=a.wait, port=a.port, lock=not a.no_lock)
        except (turn.HoldError, turn.BusyError, turn.Refused) as e:
            return {**out, "ok": False, "refused": type(e).__name__, "error": str(e)}
        extra = None
        for line in (r["reply"].get("stdout") or "").splitlines():
            if line.startswith(("AGENT ", "PUBLISH ")):
                extra = json.loads(line.split(" ", 1)[1])
        out.update({"ok": r["reply"].get("status") == "ok", "turn": r["turn"], "result": extra, "waited": r["log"]["waited"],
                    "duration": r["log"]["duration"]})
        if r["reply"].get("status") != "ok":
            out["error"] = r["reply"].get("message") or r["reply"].get("stderr")
        return out
    if not out["alive"]:
        return out
    try:
        r = rt("import bpy; print(bpy.data.filepath)", port=a.port)
    except (OSError, ValueError) as e:                   # the port answered the probe and then failed the request
        return {**out, "error": str(e)}
    lines = [l for l in (r.get("stdout") or "").splitlines() if l.strip()]
    out["file"] = lines[-1] if lines else None
    if r.get("status") != "ok":
        out["error"] = r.get("message") or r.get("stderr") or "bridge status " + str(r.get("status"))
    return out


def add_parser(p):
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("floor", help="a photo pixel -> the floor point it sees, in metres")
    f.add_argument("u", type=float)
    f.add_argument("v", type=float)
    f.add_argument("--f", type=float, required=True, help="focal length in pixels")
    f.add_argument("--cx", type=float, required=True)
    f.add_argument("--cy", type=float, required=True)
    f.add_argument("--h", type=float, required=True, help="camera height above the floor, metres")
    f.add_argument("--pitch", type=float, required=True, help="camera pitched DOWN, degrees")
    f.add_argument("--roll", type=float, default=0.0)
    c = sub.add_parser("check", help="a bounds report through every numeric check")
    c.add_argument("report")
    r = sub.add_parser("cloth", help="a NeDO rag bake report judged")
    r.add_argument("report")
    l = sub.add_parser("lane", help="the Blender Lab bridge: status | hold [--reason] | release | log [-n] | run SCRIPT | agent [--window] | publish --stage F --names a,b")
    l.add_argument("action", nargs="?", default="status", choices=["status", "hold", "release", "log", "run", "agent", "publish"])
    l.add_argument("script", nargs="?", default=None, help="run: a python file to run as ONE agent turn")
    l.add_argument("--port", type=int, default=9877)
    l.add_argument("-n", type=int, default=20, help="log: last n lines")
    l.add_argument("--reason", default="owner working", help="hold: why")
    l.add_argument("--label", default=None, help="run: a name for the undo step and the log")
    l.add_argument("--keep", default="", help="run: view keys the script may change for good (camera,frame,scenes,active,selected,mode,viewport,markers)")
    l.add_argument("--wait", type=float, default=0.0, help="seconds to wait for the owner to go quiet before refusing")
    l.add_argument("--no-lock", action="store_true", help="run without the per-object locks (never needed normally)")
    l.add_argument("--scene", default="ROOM", help="agent/publish: his scene")
    l.add_argument("--window", action="store_true", help="agent: also open a second window on the agent scene")
    l.add_argument("--stage", default=None, help="publish: the stage .blend the agent prepared")
    l.add_argument("--names", default="", help="publish: comma-separated agent objects (ITEM_*, RAG_*, HANG_*)")


def run_cli(a) -> int:
    out = HANDLERS[a.cmd](a)
    print(json.dumps(out, default=list))
    return 0 if out.get("ok", out.get("alive", True)) else 1


def register() -> None:
    from blagent import extensions
    if "scene" not in extensions.REGISTRY["commands"]:
        extensions.register_command("scene", add_parser, run_cli,
                                    help="the scene pack's numbers: floor (pixel -> metres), check (bounds), cloth (rag bake), lane (the Blender Lab bridge)")
