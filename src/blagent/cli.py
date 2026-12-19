"""blagent CLI — the agent-first setup surface (owner law: setup is
done BY agents like Hermes, not humans; a human gets the readable
rendering by omitting --json).

  uv run blagent doctor          # human-readable
  uv run blagent doctor --json   # machine: [{name, ok, fix, how}]
  uv run blagent stage-report /path/to/vault --json

doctor checks are READ-ONLY; each failure carries a fix string the
calling agent can execute (never auto-executed here). Idempotent by
construction — run it as many times as you like.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import sys
from pathlib import Path

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


@check("python")
def _python():
    ok = sys.version_info >= (3, 11)
    return ok, ("upgrade python (need >=3.11)",
                f"found {platform.python_version()}")


@check("cactus")
def _cactus():
    """The local tier (Needle hands / Mirage eye / Whistle ear) is
    blagent's own dependency (owner: 'the caching was the blagent's
    job'): the package AND the pulled weights are checked here, and
    the fix names the exact pull."""
    try:
        import cactus  # noqa: F401
    except ImportError:
        return False, ("uv add cactus-compute", "package missing")
    import os
    root = os.path.expanduser("~/.cache/cactus/models")
    missing = [m for m in ("needle3", "mirage") if not
               os.path.isdir(os.path.join(root, m))]
    if missing:
        return False, (
            "uv run python -c \"from cactus import Needle, Mirage; "
            "Needle(); Mirage()\"  # pulls the weights once",
            f"weights not cached: {', '.join(missing)}")
    return True, ("", "package + weights cached")


@check("sculta")
def _sculta():
    """The blockout engine (deterministic watertight rooms). Caching
    is blagent's job: the check names the exact pull."""
    import os
    exe = os.path.expanduser("~/.hermes/tools/sculta/sculta")
    if not os.path.exists(exe):
        return False, (
            "mkdir -p ~/.hermes/tools/sculta && cd ~/.hermes/tools/sculta "
            "&& gh release download v0.4.7 -R wrong-nebula/sculta -p "
            "'sculta-linux-x86_64-musl.tar.gz' && tar xzf "
            "sculta-linux-x86_64-musl.tar.gz",
            "binary missing")
    return True, ("", "0.4.7 at ~/.hermes/tools/sculta")


@check("numpy")
def _numpy():
    try:
        import numpy  # noqa: F401
        return True, ("", numpy.__version__)
    except ImportError:
        return False, ("uv add numpy", "missing")


@check("pydantic")
def _pydantic():
    try:
        import pydantic  # noqa: F401
        return True, ("", pydantic.VERSION)
    except ImportError:
        return False, ("uv add pydantic", "missing")


@check("ffmpeg")
def _ffmpeg():
    p = shutil.which("ffmpeg")
    return p is not None, ("install ffmpeg (bounce path)",
                           p or "not found")


@check("bridge")
def _bridge():
    import socket
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", 9841))
        return True, ("", "listening on 9841")
    except OSError:
        return False, ("launch: flatpak run --command=blender "
                       "org.blender.Blender --background --python "
                       "src/blagent/bridge/blagent_bridge.py",
                       "not running (fine for offline work)")
    finally:
        s.close()


def doctor(as_json: bool):
    rows = []
    for name, fn in CHECKS:
        ok, (fix, detail) = fn()
        rows.append({"name": name, "ok": ok, "fix": fix, "detail": detail})
    if as_json:
        print(json.dumps({"ok": all(r["ok"] for r in rows
                                    if r["name"] != "bridge"),
                          "checks": rows}, indent=2))
    else:
        for r in rows:
            print(f"{'PASS' if r['ok'] else 'FAIL':4} {r['name']:10} "
                  f"{r['detail']}")
            if not r["ok"] and r["fix"]:
                print(f"     fix: {r['fix']}")
    return 0


def stage_report(vault: str, as_json: bool):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from blagent.engine.film_pipeline import stage_report as _sr
    rep = _sr(Path(vault))
    if as_json:
        print(json.dumps(rep, indent=2))
    else:
        for r in rep:
            print(f"{'LOCKED' if r['locked'] else 'open':6} {r['stage']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="blagent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("doctor")
    d.add_argument("--json", action="store_true")
    s = sub.add_parser("stage-report")
    s.add_argument("vault")
    s.add_argument("--json", action="store_true")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    # plugins add their own commands here; the kernel never grows for a feature
    from blagent import extensions as _plugins
    _plugins.load()
    for name, spec in _plugins.REGISTRY["commands"].items():
        p = sub.add_parser(name, help=spec["help"])
        p.set_defaults(_plugin=name)
        spec["add_parser"](p)
    a = ap.parse_args(argv)
    if getattr(a, "_plugin", None) in _plugins.REGISTRY["commands"]:
        return int(_plugins.REGISTRY["commands"][a._plugin]["run"](a) or 0)
    if a.cmd == "doctor":
        return doctor(a.json)
    return stage_report(a.vault, a.json)


if __name__ == "__main__":
    raise SystemExit(main())
