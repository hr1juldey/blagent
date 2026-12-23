"""The scene pack cannot drift: every doc exists, is 120 lines or fewer, names no path that is missing, and the
Hermes router points only at files that exist. scripts/scene_pack_check.py runs it; `blagent scene` docs route to it.
Paths in backticks are checked when they are absolute (/home/riju279/...) or repo-relative (scripts/x.py, src/blagent/x.py);
anything else (a project's own files, a research doc still being written) is prose, not a promise."""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]                 # src/blagent/scene/pack_check.py -> the repo root
DOCS = str(ROOT / "docs" / "scene")
ROUTER = str(Path("~/.hermes/skills/creative/scene-authoring/SKILL.md").expanduser())
EXPECTED = ["00_README.md", "01-photo-metrology.md", "02-parametric-assets.md", "03-shell-architecture.md",
            "04-merge-placement.md", "05-cloth-nedo.md", "06-clutter-and-scene-sense.md", "07-live-blender-lanes.md",
            "08-verification.md", "09-material-realism.md"]
MAX_LINES = 120
NAMED = re.compile(r"`(/home/riju279/[^`\s]+|scripts/[\w./-]+\.py|src/blagent/[\w./-]+\.py)`")
ROUTER_PATH = re.compile(r"(/home/riju279/Documents/code/blagent/[^`\s),;]+)")   # a comma or semicolon after a path is prose


def check(docs_dir=DOCS, router=ROUTER, root=None):
    """The list of problems ([] = the pack is whole). `root` resolves repo-relative paths: the docs dir's grandparent by default."""
    problems = []
    root = root or os.path.dirname(os.path.dirname(docs_dir))
    for name in EXPECTED:
        path = os.path.join(docs_dir, name)
        if not os.path.exists(path):
            problems.append(f"missing doc {name}")
            continue
        with open(path) as fh:
            lines = fh.read().splitlines()
        if len(lines) > MAX_LINES:
            problems.append(f"{name} has {len(lines)} lines (max {MAX_LINES})")
        for m in NAMED.findall("\n".join(lines)):
            full = m if m.startswith("/") else os.path.join(root, m)
            if not os.path.exists(full):
                problems.append(f"{name} names a missing path {m}")
    if os.path.exists(router):
        with open(router) as fh:
            for m in ROUTER_PATH.findall(fh.read()):
                if not os.path.exists(m):
                    problems.append(f"router names a missing path {m}")
    else:
        problems.append("router missing")
    return problems
