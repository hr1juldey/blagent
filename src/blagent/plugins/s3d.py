"""sand3d inside blagent: solids as short programs, held to digests.

The owner pointed at https://github.com/Sandflow-ai/sand3d (19 Dec 2026) as the
standard to meet: a vocabulary small enough to sit in a prompt whole (API
reference 11.7k tokens), programs 1.4-15x shorter than LLM-written bpy (9 of
30 LLM bpy programs build the right part; sand3d programs match their
references at F 0.95), every verb deterministic, digests recorded per Blender
version and held by a test. blagent does not re-implement that vocabulary: it
runs sand3d inside Blender through the bridge and adds what sand3d leaves to
its host: the live scene the owner is looking at, the gates (every mesh a
closed solid, measured), and the golden file for this Blender.

    blagent s3d run docs/examples/bracket.py --call bracket   # live, in the owner's Blender
    blagent s3d golden                                          # two fresh processes must agree
    blagent s3d golden --write                                  # record the digests for this bpy
    blagent s3d digest                                          # digest of everything in the scene
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # src/blagent/plugins/s3d.py -> repo root
BRIDGE_DIR = ROOT / "src" / "blagent" / "bridge"
GOLDEN_DIR = ROOT / "tests" / "golden"
MARK = "@@blagent-s3d "

#: The corpus held to its digest: sand3d's own examples, built under OUR Blender.
#: "path:call" relative to the sand3d checkout.
CORPUS = [
    "docs/examples/bracket.py:bracket",
    "docs/examples/lamp.py:lamp",
    "docs/examples/chair.py:chair",
    "docs/examples/gate.py:gate",
    "docs/examples/rack.py:rack",
    "docs/examples/curved_stem.py:curved_stem",
    "programs/washing_machine.py:washer",
    "programs/washing_machine.py:washer_open",
]


def sand3d_root() -> Path:
    src = Path(os.environ.get("SAND3D_SRC", "~/Documents/code/sand3d/src")).expanduser()
    if not (src / "sand3d").is_dir():
        raise FileNotFoundError("sand3d checkout not found; clone Sandflow-ai/sand3d or set SAND3D_SRC")
    return src.parent


def blender_command() -> list[str]:
    """How to start a fresh Blender on this machine (BLAGENT_BLENDER overrides)."""
    if os.environ.get("BLAGENT_BLENDER"):
        return shlex_split(os.environ["BLAGENT_BLENDER"])
    if shutil.which("flatpak") and subprocess.run(["flatpak", "info", "org.blender.Blender"], capture_output=True).returncode == 0:
        return ["flatpak", "run", "org.blender.Blender"]
    for name in ("blender", "blender-softwaregl"):
        if shutil.which(name):
            return [name]
    raise FileNotFoundError("no Blender found: set BLAGENT_BLENDER")


def shlex_split(s: str) -> list[str]:
    import shlex

    return shlex.split(s)


def _fresh_run(jobs: list[str], seed: str) -> dict:
    cmd = blender_command()
    env = {**os.environ, "PYTHONHASHSEED": seed, "SAND3D_ROOT": str(sand3d_root())}
    if cmd[:2] == ["flatpak", "run"]:        # the sandbox: absolute paths only, env passed explicitly
        cmd = cmd[:2] + [f"--env=PYTHONHASHSEED={seed}", f"--env=SAND3D_ROOT={env['SAND3D_ROOT']}"] + cmd[2:]
    argv = cmd + ["-b", "--python", str(BRIDGE_DIR / "s3d_headless.py"), "--", *jobs]
    done = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=1800)
    lines = [ln for ln in done.stdout.splitlines() if ln.startswith(MARK)]
    if not lines:
        raise RuntimeError(f"fresh Blender printed no digests (seed {seed}):\n{done.stderr[-3000:]}\n{done.stdout[-1500:]}")
    return json.loads(lines[-1][len(MARK):])


def golden(write: bool = False, corpus: list[str] | None = None, quiet: bool = False) -> dict:
    """Build the corpus twice in fresh Blenders (seeds 0 and 1, second reversed).

    Returns {"agree": bool, "solid": bool, "errors": {...}, "first": {...}, "second": {...},
             "golden": path, "drift": {...}}.
    """
    root = sand3d_root()
    corpus = corpus or CORPUS
    jobs = [f"{root / p.split(':')[0]}:{p.split(':')[1]}" for p in corpus]
    first = _fresh_run(jobs, "0")
    second = _fresh_run(jobs, "1")
    agree = first["digests"] == second["digests"]
    errors = {k: v for k, v in first["digests"].items() if str(v).startswith("error")}
    solid = all(first["solid"].values()) and not errors
    version = first["bpy"].split(".")
    path = GOLDEN_DIR / f"bpy-{version[0]}.{version[1]}.json"
    drift: dict = {}
    if write:
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"bpy": first["bpy"], "digests": first["digests"], "solid": first["solid"]}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    elif path.exists():
        held = json.loads(path.read_text(encoding="utf-8"))["digests"]
        drift = {k: (held.get(k), v) for k, v in first["digests"].items() if held.get(k) != v}
    out = {"agree": agree, "solid": solid, "errors": errors, "first": first, "second": second, "golden": str(path), "drift": drift}
    if not quiet:
        print(f"sand3d on bpy {first['bpy']}  two fresh processes: {'AGREE' if agree else 'DISAGREE'}"
              f"  solids: {'all closed' if solid else 'OPEN MESHES'}  golden: {path.name}{' written' if write else (' holds' if not drift else ' DRIFTED')}")
        for k, v in first["digests"].items():
            print(f"  {v}  {k}")
        for k, (h, v) in drift.items():
            print(f"  DRIFT {k}: held {h}, now {v}")
    return out


def _bridge(port: int, code: str, intent: str) -> dict:
    from blagent.engine.lanes import SyncBridgeClient

    c = SyncBridgeClient(port=port, session="s3d")
    try:
        r = c.request("act", {"intent": intent, "ops": [{"op": "script.run", "args": {"rollback": 1, "code": code}}], "gates": []})
    finally:
        c.close()
    res = r["result"]
    return res["ops"][0].get("result") if res.get("ops") else {"refusal": res.get("refusal")}


def run(program: str, call: str | None = None, remove: bool = False, port: int = 9841) -> dict:
    program = str(Path(program).expanduser().resolve())
    code = ("import sys; sys.path.insert(0, %r)\nimport s3d_run\nresult = s3d_run.run_program(%r, %r, keep=%r)\n"
            % (str(BRIDGE_DIR), program, call, not remove))
    out = _bridge(port, code, f"run sand3d program {Path(program).name} in the live scene")
    if "refusal" in out:
        print("REFUSED:", out["refusal"])
        return out
    print(f"{out['digest']}  {out['program']}:{out['call']}  sand3d {out['sand3d']} on bpy {out['bpy']}  {'kept in the scene' if not remove else 'removed'}")
    for name, kind, verts in out["objects"]:
        h = out["health"].get(name)
        health = f"  closed, {h['volume_mm3']:.0f} mm3" if h and h["solid"] else (f"  OPEN: {h}" if h else "")
        print(f"  {kind:5} {name:24}{'' if verts is None else str(verts) + ' verts'}{health}")
    if out["health"] and not out["solid"]:
        print("  NOT A SOLID: every mesh a program builds must be closed with positive volume")
    return out


def digest(port: int = 9841) -> str:
    out = _bridge(port, "import sys; sys.path.insert(0, %r)\nimport s3d_run\nresult = {'digest': s3d_run.digest(), 'objects': len(bpy.data.objects)}" % str(BRIDGE_DIR), "digest of the live scene")
    if "refusal" in out:
        print("REFUSED:", out["refusal"])
        return ""
    print(f"{out['digest']}  {out['objects']} objects in the live scene")
    return out["digest"]


def add_parser(p: argparse.ArgumentParser) -> None:
    p.add_argument("--port", type=int, default=9841, help="the live Blender's bridge (default 9841)")
    ss = p.add_subparsers(dest="s3d_cmd", required=True)
    r = ss.add_parser("run", help="build a sand3d program in the live Blender; reports digest, objects, solidity")
    r.add_argument("program", help="a .py with the head function (the file's name, or its last def)")
    r.add_argument("--call", help="the head function to call (default: the file's name)")
    r.add_argument("--remove", action="store_true", help="remove what it built after measuring (default: keep it in the scene)")
    g = ss.add_parser("golden", help="build the corpus twice in fresh Blenders; agree + hold to tests/golden")
    g.add_argument("--write", action="store_true", help="record the digests for this Blender version")
    g.add_argument("--corpus", nargs="*", help="path:call entries relative to the sand3d checkout (default: CORPUS)")
    ss.add_parser("digest", help="digest of everything in the live scene")


def run_cli(a: argparse.Namespace) -> int:
    if a.s3d_cmd == "run":
        out = run(a.program, a.call, a.remove, a.port)
        if "refusal" in out:
            return 1
        return 0 if (out["health"] == {} or out["solid"]) else 1
    if a.s3d_cmd == "digest":
        return 0 if digest(a.port) else 1
    if a.s3d_cmd == "golden":
        out = golden(write=a.write, corpus=a.corpus or None)
        return 0 if (out["agree"] and out["solid"] and not out["drift"]) else 1
    return 2


def register() -> None:
    from blagent import extensions

    extensions.register_command("s3d", add_parser, run_cli,
                                help="sand3d programs in the live Blender, held to digests (run / golden / digest)")
