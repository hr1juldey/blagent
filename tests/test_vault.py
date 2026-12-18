"""Vault tests: the free StudioBinder — fountain-ish scene cards, the
non-linear cut list (story order != presentation order), compile,
outputs, index/query without token burn, watcher fingerprints."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent.story import Accent, Job  # noqa: E402
from blagent.story.vault import (compile_vault, index_vault,  # noqa: E402
                                 init_vault, load_cut, load_scene_card,
                                 query, vault_fingerprint, write_outputs)


def build(tmp_path):
    v = init_vault(str(tmp_path), title="The Sketch Is the Bridge",
                   format_s=60)
    (tmp_path / "script" / "s1.md").write_text(
        "id: S1\ntitle: The hook\njob: HOOK\naccent: amber\n"
        "why: Impossible thing in the first second.\n"
        "voice: Watch a page squash to its sketch | and build back.\n\n"
        "A page of code on screen. It compresses.\n")
    (tmp_path / "script" / "s2.md").write_text(
        "id: S2\ntitle: The build\njob: HOLD\naccent: coral\n"
        "why: A machine simple enough to follow.\n"
        "voice: Four parts. A reader. A dictionary.\n\n"
        "The machine assembles itself part by part.\n")
    (tmp_path / "script" / "s3.md").write_text(
        "id: S3\ntitle: The payoff\njob: PAYOFF\naccent: green\n"
        "why: The small thing wins, measured.\n"
        "voice: The sketch is the whole game.\n\n"
        "The number lands. The reversal is against the writer.\n")
    (tmp_path / "cut.md").write_text(
        "# presentation order\nS1 6s\nS2 8s\nS3 6s\n")
    return v


def test_scene_card_front_matter(tmp_path):
    build(tmp_path)
    card = load_scene_card(str(tmp_path / "script" / "s1.md"))
    assert card["id"] == "S1"
    assert card["job"] == "HOOK"
    assert card["accent"] == "amber"
    assert "|" in card["voice"]
    assert "compresses" in card["body"]


def test_cut_list_order_and_duration(tmp_path):
    build(tmp_path)
    cut = load_cut(str(tmp_path / "cut.md"))
    assert [e["id"] for e in cut] == ["S1", "S2", "S3"]
    assert cut[0]["duration"] == 6.0
    assert cut[1]["duration"] == 8.0


def test_compile_follows_the_cut_not_the_script(tmp_path):
    build(tmp_path)
    sb = compile_vault(str(tmp_path))
    order = [s.id for s in sb.scenes]
    assert order == ["S1", "S2", "S3"]
    assert sb.scenes[0].t0 == 0.0 and sb.scenes[0].t1 == 6.0
    assert sb.scenes[1].t0 == 6.0 and sb.scenes[1].t1 == 14.0


def test_nonlinear_reorder_recuts_the_timeline(tmp_path):
    build(tmp_path)
    # the EDIT: presentation order becomes S3, S1, S2 with a retime
    (tmp_path / "cut.md").write_text("S3 4s\nS1 6s\nS2 8s\n")
    sb = compile_vault(str(tmp_path))
    assert [s.id for s in sb.scenes] == ["S3", "S1", "S2"]
    assert sb.scenes[0].t0 == 0.0 and sb.scenes[0].t1 == 4.0
    assert sb.scenes[1].t0 == 4.0
    assert sb.scenes[2].t1 == 18.0


def test_uncut_scenes_are_appended(tmp_path):
    build(tmp_path)
    (tmp_path / "cut.md").write_text("S2 8s\n")
    sb = compile_vault(str(tmp_path))
    assert [s.id for s in sb.scenes][0] == "S2"
    assert set(s.id for s in sb.scenes) == {"S1", "S2", "S3"}


def test_default_duration_from_word_count(tmp_path):
    build(tmp_path)
    (tmp_path / "cut.md").write_text("S1\nS2\nS3\n")
    sb = compile_vault(str(tmp_path))
    for s in sb.scenes:
        assert s.duration() >= 2.0


def test_outputs_written_deterministic(tmp_path):
    build(tmp_path)
    sb = compile_vault(str(tmp_path))
    out1 = write_outputs(str(tmp_path), sb)
    assert (tmp_path / "timeline.json").exists()
    assert (tmp_path / "animatic.html").exists()
    t1 = (tmp_path / "timeline.json").read_text()
    write_outputs(str(tmp_path), compile_vault(str(tmp_path)))
    assert (tmp_path / "timeline.json").read_text() == t1


def test_index_and_query_no_token_burn(tmp_path):
    build(tmp_path)
    idx = index_vault(str(tmp_path))
    assert idx["n_scenes"] == 3
    hits = query(str(tmp_path), "machine")
    assert {h["id"] for h in hits} == {"S2"}
    assert any("assembles" in ln for h in hits for ln in h["lines"])
    hits2 = query(str(tmp_path), "sketch")
    assert {h["id"] for h in hits2} == {"S1", "S3"}


def test_fingerprint_changes_on_edit(tmp_path):
    build(tmp_path)
    fp1 = vault_fingerprint(str(tmp_path))
    (tmp_path / "cut.md").write_text("S1 6s\nS2 8s\nS3 6s\nS1 2s\n")
    fp2 = vault_fingerprint(str(tmp_path))
    assert fp1 != fp2


def test_jobs_and_accents_survive_compile(tmp_path):
    build(tmp_path)
    sb = compile_vault(str(tmp_path))
    assert sb.scenes[0].job == Job.HOOK
    assert sb.scenes[2].accent == Accent.GREEN
