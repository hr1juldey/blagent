"""The sand3d we track, as a report instead of a surprise. Their API is sacred: our verbs live in sand3d_ext.py and are
attached, never written into their package. Two one-line-per-entry files sit next to this module:
  SAND3D_UPSTREAM   the upstream commit we track (git -C <sand3d> rev-parse HEAD), one line
  SAND3D_VERBS.txt  the upstream public names at that commit (dir(sand3d), no underscore, callable), one a line
report() compares the live checkout with them: the verbs we would shadow (must be none), the verbs new upstream, the
verbs gone, and whether the checkout moved (drift). record() rewrites both after an upgrade we adopted.
Pure Python and no git needed for report(); scripts/sand3d_sync.py is the command that reads the live checkout."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from blagent.scene import sand3d_ext

SAND3D_ROOT = os.environ.get("SAND3D_ROOT", "/home/riju279/Documents/code/sand3d")
HEAD_FILE = Path(__file__).with_name("SAND3D_UPSTREAM")
VERBS_FILE = Path(__file__).with_name("SAND3D_VERBS.txt")

_NAMES = ("import json, sand3d\n"
          "pub = sorted(n for n in dir(sand3d) if not n.startswith('_') and callable(getattr(sand3d, n)))\n"
          "print(json.dumps({'version': sand3d.__version__, 'names': pub}))\n")


def read_lines(path):
    """The non-empty lines of a text file, stripped; [] when it does not exist."""
    try:
        with open(path) as fh:
            return [l.strip() for l in fh if l.strip()]
    except OSError:
        return []


def public_names(module):
    """The names of a module a program may call: no leading underscore, callable."""
    return sorted(n for n in dir(module) if not n.startswith("_") and callable(getattr(module, n)))


def report(upstream_file, verbs_file, upstream_commit, upstream_version, upstream_names, added=sand3d_ext.ADDED):
    """The sync report. ok = nothing shadowed (a new or gone upstream verb and a moved commit are reported, not faults)."""
    recorded = (read_lines(upstream_file) or [None])[0]
    stored = set(read_lines(verbs_file))
    live = set(upstream_names or [])
    shadowed = sorted(set(added) & live)
    return {"recorded_commit": recorded, "recorded": recorded is not None,
            "upstream_commit": upstream_commit, "upstream_version": upstream_version,
            "ext_adds": sorted(added), "shadowed": shadowed,
            "new_upstream": sorted(live - stored), "gone_upstream": sorted(stored - live),
            "n_upstream": len(live), "drift": bool(recorded) and bool(upstream_commit) and recorded != upstream_commit,
            "ok": not shadowed}


def record(directory, commit, names):
    """Write SAND3D_UPSTREAM (one line) and SAND3D_VERBS.txt (one name a line, sorted) into `directory`."""
    with open(Path(directory) / HEAD_FILE.name, "w") as fh:
        fh.write(commit.strip() + "\n")
    with open(Path(directory) / VERBS_FILE.name, "w") as fh:
        fh.write("".join(n + "\n" for n in sorted(names)))
    return sorted(names)


def upstream_commit(root=SAND3D_ROOT):
    """`git rev-parse HEAD` of the checkout, or None."""
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def upstream_version(root=SAND3D_ROOT):
    """sand3d.__version__ read from its __init__.py (the release-please block), or None."""
    m = re.search(r'^__version__\s*=\s*"([^"]+)"', Path(root, "src", "sand3d", "__init__.py").read_text(), re.M)
    return m.group(1) if m else None


def upstream_names(root=SAND3D_ROOT):
    """The live public names: import sand3d in THIS process when it can (its own venv), else in the checkout's venv
    (PYTHONPATH=src, never an install). None when neither can."""
    try:
        import sand3d
        return public_names(sand3d)
    except ImportError:
        pass
    py = Path(root, ".venv", "bin", "python")
    if not py.exists():
        return None
    env = {"PYTHONPATH": str(Path(root, "src")), "PATH": "/usr/bin:/bin"}
    try:
        r = subprocess.run([str(py), "-c", _NAMES], capture_output=True, text=True, env=env, cwd=root, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])["names"] if r.returncode == 0 and r.stdout.strip() else None


def main(argv=None):
    """`--record` rewrites the two files from the live checkout; default prints the report. Exit 1 on a shadow."""
    argv = list(sys.argv[1:] if argv is None else argv)
    root = os.environ.get("SAND3D_ROOT", SAND3D_ROOT)
    roots = [a.split("=", 1)[1] for a in argv if a.startswith("--sand3d=")]
    root = roots[-1] if roots else root
    commit, names = upstream_commit(root), upstream_names(root)
    if "--record" in argv:
        if not commit or not names:
            print(json.dumps({"error": "cannot read the upstream checkout", "sand3d": root, "commit": commit, "names": names}))
            return 2
        record(HEAD_FILE.parent, commit, names)
    rep = report(HEAD_FILE, VERBS_FILE, commit, upstream_version(root), names)
    rep.update({"sand3d": root, "head_file": str(HEAD_FILE), "verbs_file": str(VERBS_FILE), "recorded_now": "--record" in argv})
    print(json.dumps(rep, indent=1))
    print("SYNC OK" if rep["ok"] else "SYNC FAULT: our extension would shadow " + ", ".join(rep["shadowed"]))
    if rep["new_upstream"]:
        print(f"new upstream since {rep['recorded_commit'][:7] if rep['recorded_commit'] else '?'}: {', '.join(rep['new_upstream'])}")
    if rep["drift"]:
        print(f"upstream moved: recorded {rep['recorded_commit'][:7]}, checkout {rep['upstream_commit'][:7]}: adopt, then --record")
    return 0 if rep["ok"] else 1
