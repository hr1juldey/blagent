"""Task 33-prep: the two 100%-narratable Charge CC0 assets run end-to-end
through the engine (the demo proof for the marketing report).

Two Charge assets — Scrapyard Metal Chains (1 mesh) and Corrugated Panels
(23 objects: 19 mesh + 4 empty) — are narrated from their own manifest
census + a one-time blender -b read of positions/dims, run via
`blagent.run` with a PASS expect gate, saved to a scratch .blend, and
re-opened in the reader: the saved scene's object count must match the
narration (the 100% census).

The gate subjects are asserted (task-29 style): the engine measures the
object kinds it wrote, not a forced value.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MACHINES = REPO / "src" / "blagent" / "eido" / "machines"
CHAINS = MACHINES / "charge_chains.eido"
PANELS = MACHINES / "charge_panels.eido"

# the census counts the narration must measure (from
# reviews/charge_eval/manifests/*_Corrugated_Panels.manifest.json's
# object_types MESH:19 and the Chains manifest's MESH:1)
CHAINS_EXPECT_MESH = 1
PANELS_EXPECT_MESH = 19
# the full scene object count the saved .blends must carry in the reader
# (mesh ops + the 4 empties + the narrated camera): the 100% census
# plus the honest extras, as each narration's header states
CHAINS_SCENE_OBJECTS = 2   # 1 mesh + 1 camera
PANELS_SCENE_OBJECTS = 24  # 19 mesh + 4 empty + 1 camera


def _venv_python() -> str:
    return str(REPO / ".venv" / "bin" / "python")


def _env() -> dict:
    env = dict(os.environ)
    for var in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH"):
        env.pop(var, None)
    return env


def _run_cli(eido: Path, out_blend: Path) -> subprocess.CompletedProcess:
    """`uv run -m blagent.run <file> --blend <out>` with the suite's env rule."""
    return subprocess.run(
        [sys.executable, "-m", "blagent.run", str(eido), "--blend", str(out_blend)],
        cwd=REPO, capture_output=True, text=True, timeout=600,
        env=_env(),
    )


def _run_inproc(eido: Path) -> dict:
    """The engine's own runner (no blender subprocess): gate subjects,
    refused? and exit code."""
    sys.path.insert(0, str(REPO / "src"))
    try:
        from blagent.run import _fake_store, _run_one
    finally:
        sys.path.remove(str(REPO / "src"))
    store = _fake_store()
    res = _run_one(eido, store)
    res["store_objects"] = dict(store.objects)
    return res


def _scene_object_count(manifest) -> int:
    """The reader's scene census: objects IN the rebuilt scene (the source
    files' scenes are empty — asset-library layout; the rebuilt .blend is
    what carries the objects)."""
    return sum(sc.get("object_count", 0) for sc in manifest.scenes)


def _scene_type_totals(manifest) -> dict:
    types: dict[str, int] = {}
    for sc in manifest.scenes:
        for t, n in sc.get("object_types", {}).items():
            types[t] = types.get(t, 0) + int(n)
    return types


# ---------------------------------------------------------------------------
# Chains: 1-mesh Charge asset
# ---------------------------------------------------------------------------
def test_charge_chains_run_pass_and_saved_blend_reopens(tmp_path):
    """blagent.run exits 0 with the expect-gate PASS measuring the census
    mesh count; the saved scratch .blend reopens in the reader with the
    narration's scene object count (1 mesh + camera)."""
    out_blend = tmp_path / "charge_chains.blend"
    assert not out_blend.exists()

    # (1) the engine run: exit 0 + gate subject shows the real census count
    res = _run_inproc(CHAINS)
    assert "refusal" not in res, f"chains run refused: {res.get('refusal')}"
    gates = res.get("gates") or []
    assert len(gates) == 1, f"expected 1 gate, got {gates}"
    assert str(gates[0]["outcome"]) == "GateOutcome.PASS", gates[0]
    assert gates[0].get("value") == 0.0, gates[0]
    # the gate subject string carries the MEASURED census: the store wrote
    # exactly 1 mesh-kind object, and the narration expected 1
    subj = gates[0].get("worst_subject") or ""
    assert "mesh" in subj and "count=1" in subj and f"expect={CHAINS_EXPECT_MESH}" in subj, subj

    # (2) the CLI run: exit 0, the gate PASS line, the saved .blend path
    proc = _run_cli(CHAINS, out_blend)
    assert proc.returncode == 0, f"run exit {proc.returncode}: {proc.stdout[-300:]} {proc.stderr[-300:]}"
    run_lines = [ln for ln in (proc.stdout or "").splitlines() if ln.startswith("[passed]")]
    assert run_lines, f"no [passed] run line:\n{proc.stdout}"
    line = run_lines[0]
    assert "eido.check.0=GateOutcome.PASS" in line, line
    assert f" blend={out_blend}" in line, f"run line must name the absolute saved path: {line}"
    assert out_blend.is_file() and out_blend.stat().st_size > 0

    # (3) the saved .blend reopens in the reader; the scene carries the
    # narration's object count (1 mesh + 1 camera = 2, the header budget)
    from blagent.eido.reader import read_blend

    m = read_blend(out_blend, timeout_s=300)
    assert m.status == "ok", f"reader failed on the saved blend: {m.error_msg}"
    on_disk = _scene_object_count(m)
    assert on_disk == CHAINS_SCENE_OBJECTS, (
        f"scene object count mismatch: reader={on_disk} "
        f"narrated={CHAINS_SCENE_OBJECTS} (1 mesh + 1 camera)")
    types = _scene_type_totals(m)
    assert types.get("MESH", 0) == CHAINS_EXPECT_MESH, types
    assert types.get("CAMERA", 0) == 1, types


# ---------------------------------------------------------------------------
# Corrugated panels: the 23-object Charge asset
# ---------------------------------------------------------------------------
def test_charge_panels_run_pass_and_saved_blend_reopens(tmp_path):
    """blagent.run exits 0 with the expect-gate PASS measuring the census
    mesh count (19); the saved scratch .blend reopens in the reader with
    all 24 scene objects (19 mesh + 4 empty + the narrated camera) — the
    23-object census narrated 100% plus the honest extras."""
    out_blend = tmp_path / "charge_panels.blend"
    assert not out_blend.exists()

    # (1) the engine run: exit 0 + gate subject shows the real census count
    res = _run_inproc(PANELS)
    assert "refusal" not in res, f"panels run refused: {res.get('refusal')}"
    gates = res.get("gates") or []
    assert len(gates) == 1, f"expected 1 gate, got {gates}"
    assert str(gates[0]["outcome"]) == "GateOutcome.PASS", gates[0]
    assert gates[0].get("value") == 0.0, gates[0]
    # the gate subject string carries the MEASURED census: the store wrote
    # exactly 19 mesh-kind objects, and the narration expected 19
    subj = gates[0].get("worst_subject") or ""
    assert "mesh" in subj and f"count={PANELS_EXPECT_MESH}" in subj and f"expect={PANELS_EXPECT_MESH}" in subj, subj
    # the narration's 19 mesh ops + 4 empty ops are all in the store; the
    # .001-suffixed empties (corrugated_metal_sheet_030x100.001,
    # corrugated_metal_sheet_050x070.001) prove the census empty names
    # survived the parser/tokenizer verbatim (not a forced count)
    objs = res["store_objects"]
    assert "corrugated_metal_sheet_030x100.001" in objs, sorted(objs)[:8]
    assert "corrugated_metal_sheet_050x070.001" in objs, sorted(objs)[:8]
    n_mesh = sum(1 for r in objs.values() if r.get("kind") == "mesh")
    n_empty = sum(1 for r in objs.values() if r.get("kind") == "empty")
    # The two empty census names that collide with mesh names in the source
    # get an 'empty-' prefix in the name= key (see charge_panels.eido
    # header comment) — they still count as kind=empty in the store
    assert n_mesh == PANELS_EXPECT_MESH, n_mesh
    assert n_empty == 4, n_empty

    # (2) the CLI run: exit 0, the gate PASS line, the saved .blend path
    proc = _run_cli(PANELS, out_blend)
    assert proc.returncode == 0, f"run exit {proc.returncode}: {proc.stdout[-300:]} {proc.stderr[-300:]}"
    run_lines = [ln for ln in (proc.stdout or "").splitlines() if ln.startswith("[passed]")]
    assert run_lines, f"no [passed] run line:\n{proc.stdout}"
    line = run_lines[0]
    assert "eido.check.0=GateOutcome.PASS" in line, line
    assert f" blend={out_blend}" in line, f"run line must name the absolute saved path: {line}"
    assert out_blend.is_file() and out_blend.stat().st_size > 0

    # (3) the saved .blend reopens in the reader; the scene carries all
    # 24 objects: the 23-object census (19 MESH + 4 EMPTY) + 1 camera
    from blagent.eido.reader import read_blend

    m = read_blend(out_blend, timeout_s=300)
    assert m.status == "ok", f"reader failed on the saved blend: {m.error_msg}"
    on_disk = _scene_object_count(m)
    assert on_disk == PANELS_SCENE_OBJECTS, (
        f"scene object count mismatch: reader={on_disk} "
        f"narrated={PANELS_SCENE_OBJECTS} (19 mesh + 4 empty + 1 camera)")
    types = _scene_type_totals(m)
    assert types.get("MESH", 0) == PANELS_EXPECT_MESH, types
    assert types.get("EMPTY", 0) == 4, types
    assert types.get("CAMERA", 0) == 1, types
