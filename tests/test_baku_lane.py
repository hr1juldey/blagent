"""BakuLane: blagent's headless worker lane (owner ruling 18 Dec:
headless for the agent, headful for the owner to watch). Ports
Baku's loop: session per document, one script.run per round with
rollback, review with numbers (render stats, exact overlaps, contact
sheets), save as the round's last step."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402

from blagent.engine.lanes import BakuLane  # noqa: E402


def test_script_run_parses_baku_json(monkeypatch):
    lane = BakuLane(session="t1", runner=lambda cmd: (
        0, '{"result":{"n":3},"summary":{"elapsed_ms":12.5},'
           '"truncated":false}', ""))
    r = lane.script("D.objects.new('x')")
    assert r["ok"] and r["result"] == {"n": 3}
    assert r["elapsed_ms"] == 12.5


def test_script_failure_raises_with_rolled_back(monkeypatch):
    lane = BakuLane(session="t2", runner=lambda cmd: (
        6, '{"error":{"code":"TIMEOUT","details":{'
           '"rolled_back":true}}}', ""))
    with pytest.raises(RuntimeError, match="rolled_back"):
        lane.script("throw new Error('x')")


def test_review_frame_stats_gates(monkeypatch):
    lane = BakuLane(session="t3", runner=lambda cmd: (
        0, '{"path":"x.png","stats":{"mean_luma":0.52,'
           '"is_blank":false,"clipped_pct":0.0}}', ""))
    st = lane.review_frame("x.png")
    assert st["mean_luma"] == 0.52 and not st["is_blank"]
    lane_blank = BakuLane(session="t4", runner=lambda cmd: (
        0, '{"path":"x.png","stats":{"mean_luma":0.01,'
           '"is_blank":true,"clipped_pct":0.0}}', ""))
    with pytest.raises(RuntimeError, match="blank|black"):
        lane_blank.review_frame("x.png")


def test_overlaps_exact_zero(monkeypatch):
    lane = BakuLane(session="t5", runner=lambda cmd: (
        0, '{"overlap_count":0,"pairs":[]}', ""))
    assert lane.overlaps(["shell", "part"]) == []
    lane_bad = BakuLane(session="t6", runner=lambda cmd: (
        0, '{"overlap_count":1,"pairs":[{"a":"A","b":"B"}]}', ""))
    assert lane_bad.overlaps(["A", "B"]) == [{"a": "A", "b": "B"}]


def test_round_is_edit_save_review(monkeypatch):
    calls = []

    def runner(cmd):
        calls.append(cmd)
        if "script" in cmd[1]:
            return 0, '{"result":{"objects":["shell"]}}', ""
        if "save" in cmd[1]:
            return 0, '{"bytes":1,"path":"x.blend"}', ""
        return 0, '{"stats":{"mean_luma":0.4,"is_blank":false}},', ""

    lane = BakuLane(session="t7", runner=runner)
    out = lane.round(code="D.objects.new('shell')",
                     save="/tmp/x.blend", preview="/tmp/x.png")
    assert out["saved"] == "/tmp/x.blend"
    assert any("script" in " ".join(c) for c in calls)
    assert any("save" in " ".join(c) for c in calls)
