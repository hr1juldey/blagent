"""Storyboard spec + HTML animatic tests: the exchange format is
deterministic, second-by-second rows per owner film law, gates catch
dead air and collisions, HTML carries the same data."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent.story import (Accent, CameraMove, Construct, Job, Scene,  # noqa: E402
                           Storyboard, Voice)
from blagent.story.html import render  # noqa: E402


def spec():
    return Storyboard(
        title="The Sketch Is the Bridge", format_s=60,
        scenes=[
            Scene(id="S1", t0=0.0, t1=6.0, title="The hook", job=Job.HOOK,
                  accent=Accent.AMBER,
                  why="An impossible thing in the first second.",
                  camera=CameraMove(v0=0.35, v1=5.6),
                  voice=Voice(text="Watch a page of code squash to its sketch "
                                   "| and build back. | Word for word."),
                  constructs=[Construct(kind="gn_recipe",
                                        params={"fx": "array_grid"})]),
            Scene(id="S2", t0=6.0, t1=14.0, title="The build", job=Job.HOLD,
                  accent=Accent.CORAL,
                  why="A machine simple enough to follow.",
                  voice=Voice(text="Four parts. A reader. A dictionary. "
                                   "A writer. | A readout.")),
            Scene(id="S3", t0=14.0, t1=20.0, title="The payoff", job=Job.PAYOFF,
                  accent=Accent.GREEN, why="The small thing wins, measured.",
                  voice=Voice(text="The sketch is the whole game.")),
        ])


def test_rows_are_second_by_second():
    sb = spec()
    rows = sb.rows()
    assert len(rows) == 20
    assert all(r["t"] == i for i, r in enumerate(rows))
    assert rows[0]["scenes"] == ["S1"]
    assert not sb.overlaps()


def test_gaps_and_check():
    sb = spec()
    assert sb.gaps() == []
    # 20s of storyboard against the 60s format: coverage is clean,
    # the duration gate correctly flags the unfilled format window
    assert sb.check() == ["duration 20s != format 60s"]
    holed = Storyboard(title="Holed", format_s=60, scenes=[
        Scene(id="S1", t0=0.0, t1=4.0, title="A", job=Job.HOOK),
        Scene(id="S2", t0=10.0, t1=14.0, title="B", job=Job.HOLD)])
    assert len(holed.gaps()) == 6
    assert any("dead air" in i for i in holed.check())


def test_format_law():
    import pytest
    with pytest.raises(Exception):
        Storyboard(title="Bad", format_s=90,
                   scenes=[Scene(id="S1", t0=0, t1=2, title="A", job=Job.HOOK)])


def test_scene_window_ordered():
    import pytest
    with pytest.raises(Exception):
        Scene(id="S1", t0=5.0, t1=5.0, title="A", job=Job.HOOK)


def test_beats_and_word_estimates():
    v = spec().scenes[0].voice
    assert len(v.beats()) == 3
    words = v.words()
    assert "sketch" in words
    times = v.estimated_word_times(0.0, 6.0)
    assert times[0]["t"] == 0.0
    assert times[-1]["t"] < 6.0


def test_json_roundtrip_deterministic():
    sb = spec()
    a = sb.model_dump()
    b = Storyboard(**a).model_dump()
    assert a == b


def test_html_carries_the_spec():
    h = render(spec())
    assert "The Sketch Is the Bridge".upper() in h
    assert "S1" in h and "HOOK" in h and "amber" in h
    assert "20.0" in h  # duration
    assert "Copy JSON spec" in h
    assert "render(t)" in h
    # determinism: same spec -> identical bytes
    assert h == render(spec())


def test_html_embeds_estimated_words():
    h = render(spec())
    assert '"w": "Watch"' in h or '"w":"Watch"' in h
