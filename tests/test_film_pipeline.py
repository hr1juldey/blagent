"""Gate machine tests: order enforced, locks carry evidence, failure
does not lock, upstream re-edit re-opens downstream gates."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402

from blagent.engine.film_pipeline import (STAGES, StageRefusal,  # noqa: E402
                                           is_locked, read_locks, reset_locks,
                                           run_stage, stage_report)


def ok_check(vault):
    return {"ok": True, "n_scenes": 3}


def bad_check(vault):
    return {"ok": False, "message": "dead air at 12s"}


def test_stage_order_enforced(tmp_path):
    with pytest.raises(StageRefusal) as e:
        run_stage(tmp_path, "blockout", ok_check)
    assert "story" in e.value.missing and "audio" in e.value.missing
    assert not is_locked(tmp_path, "blockout")


def test_lock_written_only_on_pass(tmp_path):
    run_stage(tmp_path, "story", ok_check)
    assert is_locked(tmp_path, "story")
    v = run_stage(tmp_path, "audio", bad_check)
    assert not v.ok
    assert not is_locked(tmp_path, "audio")


def test_chain_all_stages(tmp_path):
    for s in STAGES:
        v = run_stage(tmp_path, s, ok_check)
        assert v.ok
    locks = read_locks(tmp_path)
    assert set(locks) == set(STAGES)
    assert locks["story"]["evidence"]["n_scenes"] == 3


def test_reset_reopens_downstream(tmp_path):
    for s in STAGES:
        run_stage(tmp_path, s, ok_check)
    dropped = reset_locks(tmp_path, from_stage="blockout")
    assert dropped == ["blockout", "passes", "keyframes",
                       "interpolation", "upscale", "encode"]
    rep = {r["stage"]: r["locked"] for r in stage_report(tmp_path)}
    assert rep["story"] and rep["audio"]
    assert not rep["blockout"] and not rep["encode"]


def test_unknown_stage_refused(tmp_path):
    with pytest.raises(ValueError):
        run_stage(tmp_path, "render", ok_check)
