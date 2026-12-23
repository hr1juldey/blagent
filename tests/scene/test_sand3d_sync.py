"""The sand3d sync report on temp files: no git, no sand3d import, no venv needed."""
import pytest

from blagent.scene import sand3d_sync as sync
from blagent.scene import sand3d_ext


def _files(tmp_path, commit="b9d392fac95fc0f327190f7f816c79458b9aefff", names=("box", "cut", "wire")):
    up, verbs = tmp_path / "SAND3D_UPSTREAM", tmp_path / "SAND3D_VERBS.txt"
    sync.record(tmp_path, commit, names)
    return up, verbs


def test_record_writes_a_one_line_commit_and_one_name_a_line(tmp_path):
    up, verbs = _files(tmp_path)
    assert up.read_text() == "b9d392fac95fc0f327190f7f816c79458b9aefff\n"
    assert verbs.read_text() == "box\ncut\nwire\n"


def test_a_clean_report_has_no_shadow_and_nothing_new(tmp_path):
    up, verbs = _files(tmp_path)
    rep = sync.report(up, verbs, "b9d392fac95fc0f327190f7f816c79458b9aefff", "1.8.0", ["box", "cut", "wire"], added=sand3d_ext.ADDED)
    assert rep["ok"] is True and rep["shadowed"] == [] and rep["new_upstream"] == [] and rep["drift"] is False
    assert rep["ext_adds"] == sorted(sand3d_ext.ADDED) and rep["recorded_commit"].startswith("b9d392f") and rep["upstream_version"] == "1.8.0"


def test_a_new_upstream_verb_is_listed_and_one_of_ours_would_shadow(tmp_path):
    up, verbs = _files(tmp_path)
    rep = sync.report(up, verbs, "b9d392fac95fc0f327190f7f816c79458b9aefff", "1.9.0", ["box", "cut", "wire", "helix", "coil"])
    assert rep["new_upstream"] == ["coil", "helix"] and rep["shadowed"] == ["coil"] and rep["ok"] is False   # coil is ours: a shadow


def test_a_moved_upstream_commit_is_drift(tmp_path):
    up, verbs = _files(tmp_path)
    rep = sync.report(up, verbs, "cafecafecafecafecafecafecafecafecafecafe", "1.8.0", ["box", "cut", "wire"])
    assert rep["drift"] is True and rep["ok"] is True                  # drift is a report, not a fault: record it after the upgrade is adopted


def test_a_missing_record_is_reported(tmp_path):
    rep = sync.report(tmp_path / "nope", tmp_path / "nope.txt", None, None, [])
    assert rep["recorded_commit"] is None and rep["upstream_commit"] is None and rep["recorded"] is False and rep["ok"] is True


def test_the_recorded_files_in_this_repo_are_consistent():
    rep = sync.report(sync.HEAD_FILE, sync.VERBS_FILE, sync.read_lines(sync.HEAD_FILE)[0], None, sync.read_lines(sync.VERBS_FILE))
    assert rep["ok"] is True and rep["shadowed"] == [] and rep["drift"] is False
    assert len(sync.read_lines(sync.VERBS_FILE)) >= 90                 # sand3d 1.8.0: 96 public callables


def test_public_names_are_the_non_underscore_callables():
    class Fake:
        __version__ = "1.8.0"
        x = 1

        def verb(self):
            pass
    assert sync.public_names(Fake) == ["verb"]
