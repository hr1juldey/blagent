"""Eido reader tests: the headless .blend 'look' step on real files.

(a) the smallest real file reads to an ok manifest (vertex_total >= 0,
    non-empty object list);
(b) a non-existent path raises FileNotFoundError with an honest message;
(c) the JSONL manifest writer appends one line per file and the summary
    counts match the line count (including error entries).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from blagent.eido.reader import SceneManifest, _error_manifest, read_blend, scan_folder

SMALL = Path("/home/riju279/Downloads/sample_sound_frequencies.blend")
BIG_SPLAT = Path("/home/riju279/Downloads/4D_Gaussian_Splatting-Nunchucks_and_cat.blend")


@pytest.mark.skipif(not SMALL.exists(), reason="owner's Downloads files not present")
def test_smallest_real_blend_reads_ok():
    m = read_blend(SMALL, timeout_s=300)
    assert m.status == "ok"
    assert m.blender_version
    assert m.scene_count >= 1
    assert m.vertex_total >= 0
    assert m.top_level_objects, "a real file has top-level objects"
    # per-scene armature census is present even when the count is zero
    for sc in m.scenes:
        assert sc["armature_count"] == len(sc["armatures"])


def test_missing_path_honest_filenotfound():
    with pytest.raises(FileNotFoundError, match="blend file not found"):
        read_blend("/home/riju279/Downloads/no_such_file.blend")


def test_jsonl_writer_one_line_per_file_and_summary_counts(tmp_path):
    d = tmp_path / "blends"
    d.mkdir()
    (d / "a.blend").touch()
    (d / "b.blend").touch()
    (d / "a.blend1").touch()  # backup: skipped
    out = tmp_path / "manifest.jsonl"

    # fake the per-file results: one ok, one error — a failed file must
    # still get its line, and the summary must count both.  read_blend is
    # faked per-file, so b.blend's line comes from _error_manifest: a
    # FileNotFoundError, exactly what the existence check yields for a
    # missing .blend.
    (d / "b.blend").touch()
    ok = SceneManifest(path=str(d / "a.blend"), open_ms=1234,
                       scenes=[{"name": "Scene", "object_count": 1,
                                "object_types": {"MESH": 1}, "vertex_total": 7}],
                       node_groups_total=2)
    err = _error_manifest(d / "b.blend", FileNotFoundError("blend file not found: b.blend"))

    def fake_read(p, timeout_s=120, **kw):
        # a.blend -> the canned ok manifest; b.blend -> honest error
        # (what read_blend's existence check would produce).
        if p.name == "a.blend":
            return ok
        raise FileNotFoundError(f"blend file not found: {p}")

    summary = scan_folder(d, out, read_fn=fake_read)

    lines = out.read_text().splitlines()
    assert len(lines) == 2 + 1  # one line per file + the summary line
    recs = [json.loads(ln) for ln in lines[:-1]]
    names = {r["name"] for r in recs}
    assert names == {"a.blend", "b.blend"}
    ok_rec = next(r for r in recs if r["name"] == "a.blend")
    err_rec = next(r for r in recs if r["name"] == "b.blend")
    assert ok_rec["status"] == "ok"
    assert ok_rec["vertex_total"] == 7
    assert ok_rec["open_ms"] == 1234
    assert ok_rec["node_groups"] == 2
    assert err_rec["status"] == "error"
    assert err_rec["error"] == "FileNotFoundError"

    summary_rec = json.loads(lines[-1])
    assert summary_rec["__summary__"] is True
    s = {k: v for k, v in summary_rec.items() if k != "__summary__"}
    assert s == summary
    # summary counts match the line count, ok+failed == files == data lines
    assert s["files"] == len(recs)
    assert s["ok"] + s["failed"] == s["files"] == len(lines) - 1
    assert s["ok"] == 1 and s["failed"] == 1
    assert s["failed_names"] == ["b.blend"]


@pytest.mark.skipif(not BIG_SPLAT.exists(), reason="owner's 938M splat file not present")
def test_big_splat_file_reads_with_long_timeout():
    """The 938M 4D Gaussian Splatting file must open within 300s and
    record its open time in the manifest."""
    m = read_blend(BIG_SPLAT, timeout_s=300)
    assert m.status == "ok"
    assert m.open_ms is not None and m.open_ms < 300_000
    print(f"\n[splat open_ms={m.open_ms} vertex_total={m.vertex_total} scenes={m.scene_count}]")
