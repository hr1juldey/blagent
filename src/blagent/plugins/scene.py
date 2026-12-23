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
    out = {"alive": alive(a.port), "file": None}
    if not out["alive"]:
        return out
    try:
        r = rt("import bpy; print(bpy.data.filepath)", port=a.port)
    except (OSError, ValueError) as e:                   # the port answered the probe and then failed the request
        return {"alive": False, "file": None, "error": str(e)}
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
    l = sub.add_parser("lane", help="the Blender Lab bridge: alive and the open file")
    l.add_argument("--port", type=int, default=9877)


def run_cli(a) -> int:
    out = HANDLERS[a.cmd](a)
    print(json.dumps(out, default=list))
    return 0 if out.get("ok", out.get("alive", True)) else 1


def register() -> None:
    from blagent import extensions
    if "scene" not in extensions.REGISTRY["commands"]:
        extensions.register_command("scene", add_parser, run_cli,
                                    help="the scene pack's numbers: floor (pixel -> metres), check (bounds), cloth (rag bake), lane (the Blender Lab bridge)")
