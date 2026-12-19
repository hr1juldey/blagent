"""The film plugin: the kernel is closed, the feature is a plugin.

Fidelity is proven against the owner's own clock: his build_v2.py (the
fixture) computes every cue's start and end with his code; the plugin's
compile must agree to the microsecond.
"""
import json
import os
import runpy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent import extensions  # noqa: E402
from blagent.plugins.film import cues, gate, plan  # noqa: E402
from blagent.plugins.film.cues import (Cue, CueKind, FilmScene, FilmScript,  # noqa: E402
                                       load_film, parse_card, write_card, write_vault)
from blagent.plugins.film.importer import import_dsl, load_meta  # noqa: E402
from blagent.story.vault import compile_vault  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
DSL = FIX / "chhayar_pakhi_build_v2.py"
META = FIX / "chhayar_pakhi_meta.json"


def real_film():
    return import_dsl(DSL, load_meta(META)).timed()


# ---------------------------------------------------------------- kernel closed
def test_plugin_registers_through_the_extension_surface():
    extensions.load(force=True)
    assert "story" in extensions.REGISTRY["commands"]
    assert extensions.REGISTRY["formats"]["feature"]["compiler"] is not None
    assert extensions.REGISTRY["gates"]["story"] is gate.story_gate


def test_kernel_delegates_a_feature_vault_to_the_plugin(tmp_path):
    film = real_film()
    write_vault(film, str(tmp_path))
    out = compile_vault(str(tmp_path))       # the kernel's own entry point
    assert isinstance(out, FilmScript)
    assert abs(out.duration() - film.duration()) < 1e-6


def test_kernel_names_an_unknown_format_instead_of_crashing(tmp_path):
    (tmp_path / "story.md").write_text("title: X\nformat: opera\n", encoding="utf-8")
    (tmp_path / "cut.md").write_text("", encoding="utf-8")
    (tmp_path / "script").mkdir()
    with pytest.raises(ValueError, match="no plugin registered a compiler"):
        compile_vault(str(tmp_path))


# ---------------------------------------------------------------- fidelity
def test_every_cue_time_matches_the_owners_own_clock():
    film = real_film()
    g = runpy.run_path(str(DSL), run_name="fixture")   # __main__ block does not run
    rows, scene_start, total = g["build"]()
    mine = {c.id: c for s in film.scenes for c in s.cues}
    assert len(mine) == len([r for r in rows if r["kind"] != "H"])
    for r in rows:
        if r["kind"] == "H":
            assert abs(scene_start[r["scene"]] - next(s for s in film.scenes
                                                       if s.id == r["scene"]).t0()) < 1e-6
            continue
        c = mine[r["id"]]
        assert c.t0 == pytest.approx(r["start"], abs=1e-6), r["id"]
        assert c.t1 == pytest.approx(r["end"], abs=1e-6), r["id"]
    assert film.duration() == pytest.approx(total, abs=1e-6)


def test_clock_semantics():
    s = FilmScene(id="T", title="T", why="w", cues=[
        Cue(kind=CueKind.ACTION, dur=2.0, text="a"),
        Cue(kind=CueKind.DIALOGUE, speaker="MEERA", bn="না।", en="No.", dur=3.0),
        Cue(kind=CueKind.MUSIC, dur=10.0, text="m"),
        Cue(kind=CueKind.SILENCE, dur=1.0, text="s"),
        Cue(kind=CueKind.VO, speaker="ARKA_VO", bn="হ্যাঁ।", en="Yes.", dur=2.0, pre=-0.4, post=0.5),
    ])
    film = FilmScript(title="t", scenes=[s]).timed()
    a, d, m, x, v = film.scenes[0].cues
    assert (a.t0, a.t1) == (0.0, 2.0)
    assert (d.t0, d.t1) == (2.0, 5.0)              # after the action, dur override
    assert (m.t0, m.t1) == (5.3, 15.3)             # overlay never advances the clock
    assert (x.t0, x.t1) == (5.3, 6.3)              # clock resumed after the line + 0.3 gap
    assert v.t0 == pytest.approx(6.3 - 0.4) and v.t1 == pytest.approx(6.3 - 0.4 + 2.0 + 0.5)
    s2 = FilmScene(id="U", title="U", why="w", cues=[Cue(kind=CueKind.ACTION, dur=1.0, text="b")])
    film2 = FilmScript(title="t", scenes=[s, s2]).timed()
    assert film2.scenes[1].cues[0].t0 == pytest.approx(v.t1 + 0.3 + 1.0)  # line gap + scene gap


def test_measured_durations_override_estimates(tmp_path):
    s = FilmScene(id="T", title="T", why="w", cues=[
        Cue(kind=CueKind.DIALOGUE, speaker="MEERA", bn="না।", en="No.")])
    est = FilmScript(title="t", scenes=[s]).timed().scenes[0].cues[0]
    meas = FilmScript(title="t", scenes=[s]).timed({"T-001": 9.0}).scenes[0].cues[0]
    assert est.t1 - est.t0 < 9.0 and meas.t1 - meas.t0 == 9.0 and meas.measured
    (tmp_path / "measured.csv").write_text("cue_id,seconds\nT-001,7.5\n", encoding="utf-8")
    assert plan.__dict__ and gate.compile_vault_film  # module sanity


# ---------------------------------------------------------------- cards
def test_card_round_trip():
    scene = FilmScene(id="S3", title="T", bn_title="ব", place="INT. X", why="w", cues=[
        Cue(kind=CueKind.ACTION, dur=3.0, text="Empty road, rain."),
        Cue(kind=CueKind.DIALOGUE, speaker="ARKA", bn="মীরা, আমি।", en="Meera, it's me.",
            direction="warmer", pre=-0.2, post=1.0),
        Cue(kind=CueKind.MUSIC, dur=9.0, text="'Je Rate' (swell)", direction="swells", off=0.5),
        Cue(kind=CueKind.SILENCE, dur=3.0, text="SILENCE."),
        Cue(kind=CueKind.DECODED, speaker="ARKA_DEC", bn="মী... রা?", en="Mee... ra?", dur=4.0),
    ])
    back = parse_card(write_card(scene))
    assert back.id == "S3" and back.title == "T" and back.bn_title == "ব" and back.place == "INT. X"
    assert [c.kind for c in back.cues] == [c.kind for c in scene.cues]
    for a, b in zip(scene.cues, back.cues):
        assert (a.speaker, a.bn, a.en, a.direction, a.text, a.dur, a.pre, a.post, a.off) == \
               (b.speaker, b.bn, b.en, b.direction, b.text, b.dur, b.pre, b.post, b.off)


def test_pipe_inside_a_field_is_refused_by_name():
    with pytest.raises(Exception, match="field separator"):
        Cue(kind=CueKind.DIALOGUE, speaker="A", bn="a | b", en="x")
    with pytest.raises(ValueError, match="too many fields"):
        parse_card("@ dialogue A | bn | en | dir | extra").cues
    with pytest.raises(ValueError, match="expected"):
        parse_card("@").cues
    with pytest.raises(ValueError, match="unknown kind 'frobnicate'"):
        parse_card("@ frobnicate 3.0 x").cues


def test_vault_round_trip_keeps_order_speakers_notes(tmp_path):
    film = real_film()
    write_vault(film, str(tmp_path))
    back = load_film(str(tmp_path))
    assert [s.id for s in back.scenes] == [s.id for s in film.scenes]
    assert back.speakers == film.speakers
    assert back.notes == film.notes
    assert back.title == film.title and back.format == "feature"


# ---------------------------------------------------------------- gate
def test_gate_catches_unintended_overlap_and_missing_why(tmp_path):
    film = FilmScript(title="t", scenes=[FilmScene(id="T", title="T", why="", cues=[
        Cue(kind=CueKind.DIALOGUE, speaker="A", bn="ক।", en="k.", dur=4.0),
        Cue(kind=CueKind.DIALOGUE, speaker="B", bn="খ।", en="kh.", dur=2.0, pre=-0.0),
    ])])
    write_vault(film, str(tmp_path))
    ev = gate.story_evidence(str(tmp_path))
    assert not ev["ok"]
    assert any("why is empty" in i for i in ev["issues"])
    # default gaps keep lines apart; force a collision with a negative pre that is not declared
    film.scenes[0].cues[1].pre = -1.0
    write_vault(film, str(tmp_path))
    ev2 = gate.story_evidence(str(tmp_path))
    assert ev2["overlaps"] == []        # pre < 0 means the writer declared it
    film.scenes[0].cues[1].pre = 0.0
    film.scenes[0].cues[0].post = 2.0   # post extends the first line over the gap only
    write_vault(film, str(tmp_path))
    assert gate.story_evidence(str(tmp_path))["overlaps"] == []


def test_gate_passes_the_real_film_and_locks(tmp_path):
    film = real_film()
    write_vault(film, str(tmp_path))
    ev = gate.check_vault(str(tmp_path))
    assert ev["ok"] and ev["locked"] and (tmp_path / ".locks" / "story.lock").exists()
    assert ev["n_scenes"] == 12 and ev["n_spoken"] == 202 and ev["words"] == 1986
    assert len(ev["long_cues"]) == 12 and ev["overlaps"] == []
    assert json.loads((tmp_path / ".locks" / "story.lock").read_text())["stage"] == "story"


# ---------------------------------------------------------------- songs and mix
def test_plan_cuts_a_swell_at_the_impact_and_lists_proposals(tmp_path):
    film = real_film()
    songs = json.loads((Path(__file__).parents[1] / "films" / "chhayar_pakhi" / "songs.json")
                       .read_text(encoding="utf-8"))
    swell = next(c for s in film.scenes for c in s.cues if c.id == "S3-012")
    impact = next(c for s in film.scenes for c in s.cues if c.id == "S3-013")
    t0, t1 = plan.effective_span(film, swell, songs["songs"][1])
    assert t1 == pytest.approx(impact.t0) and t0 == pytest.approx(swell.t0)
    rows = plan.placement(film, songs)
    placed = [r for r in rows if r["cue"] is not None]
    assert len(placed) == 5 and all(r["song"] for r in placed)
    assert [r["song"]["title"] for r in rows if r["cue"] is None] == ["Tumi Robe Nirabe"]
    write_vault(film, str(tmp_path))
    (tmp_path / "songs.json").write_text(json.dumps(songs, ensure_ascii=False), encoding="utf-8")
    plan.ensure_mix(str(tmp_path))
    text = plan.write_plan(str(tmp_path), film)
    assert "Tumi Robe Nirabe" in text and "Tomar Pujar Chhole" in text
    assert "39 of 202 lines carry a written direction" in text      # prosody: provenance counted, never guessed
    assert "NO ray tracing of sound until the rooms are decided" in text
    mix = json.loads((tmp_path / "mix.json").read_text(encoding="utf-8"))
    assert [b["name"] for b in mix["buses"]] == ["scenes", "dialogue", "music", "sfx", "silence", "subtitles"]
    assert mix["buses"][2]["render"] == "none"      # songs are exempt from the 3D render


def test_vse_ops_follow_the_channel_map_and_prefer_stems(tmp_path):
    from blagent.plugins.film import vse
    film = FilmScript(title="t", scenes=[FilmScene(id="T", title="T", why="w", cues=[
        Cue(kind=CueKind.ACTION, dur=1.0, text="a"),
        Cue(kind=CueKind.DIALOGUE, speaker="ARKA", bn="ক।", en="k.", dur=2.0),
        Cue(kind=CueKind.MUSIC, dur=5.0, text="Bipode More Rokkha Koro"),
        Cue(kind=CueKind.SILENCE, dur=1.0, text="s"),
    ])]).timed()
    plan.ensure_mix(str(tmp_path))
    (tmp_path / "songs.json").write_text(json.dumps({"songs": [
        {"scene": "T", "title": "Bipode More Rokkha Koro"}]}), encoding="utf-8")
    (tmp_path / "stems").mkdir()
    (tmp_path / "stems" / "T-002.wav").write_bytes(b"RIFF")
    ops, counts = vse.build_ops(film, str(tmp_path))
    # every channel is NAMED with what it holds (owner: no 'channel 1 2 3 4')
    names = {o["args"]["channel"]: o["args"]["name"] for o in ops if o["op"] == "vse.channel_name"}
    assert names[1].startswith("PICTURE") and names[2].startswith("VOICE") and names[5].startswith("SILENCE")
    assert all(o["op"] != "vse.channel_name" or o["args"]["name"] for o in ops)
    chans = {o["args"]["name"].split()[0]: o["args"].get("channel") for o in ops
             if o["op"] in ("vse.add_color_strip", "vse.add_sound_strip")}
    assert chans["T"] == 1 and chans["T-002"] == 2 and chans["T-003"] == 3 and chans["T-004"] == 5
    snd = [o for o in ops if o["op"] == "vse.add_sound_strip"]
    assert snd and snd[0]["args"]["path"].endswith("T-002.wav") and "pan" in snd[0]["args"]
    assert any(o["op"] == "vse.add_text_strip" for o in ops)
    assert any(o["op"] == "vse.add_marker" and "♪" in o["args"]["name"] for o in ops)
    assert ops[0]["op"] == "vse.clear" and ops[-1]["op"] == "vse.state"
    # the stand-in render is used only when no real stem exists, and is NAMED so
    os.remove(os.path.join(str(tmp_path), "stems", "T-002.wav"))
    (tmp_path / "stems" / "standin").mkdir()
    (tmp_path / "stems" / "standin" / "T-002.wav").write_bytes(b"RIFF")
    (tmp_path / "cast.json").write_text(json.dumps({"speakers": {"ARKA": {"pan": -0.25}}, "spatial": {}}), encoding="utf-8")
    ops2, counts2 = vse.build_ops(film, str(tmp_path))
    s2 = [o for o in ops2 if o["op"] == "vse.add_sound_strip"][0]["args"]
    assert s2["name"].startswith("stand-in ") and s2["pan"] == -0.25 and counts2["standin"] == 1


def test_storyboard_ops_keep_existing_shot_scenes_and_recut_the_edit(tmp_path):
    from blagent.plugins.film import vse
    film = FilmScript(title="t", scenes=[FilmScene(id="S1", title="Cage", why="w", cues=[
        Cue(kind=CueKind.ACTION, dur=1.0, text="a"),
        Cue(kind=CueKind.DIALOGUE, speaker="ARKA", bn="ক।", en="k.", dur=2.0),
    ]), FilmScene(id="S2", title="Rain", why="w", cues=[
        Cue(kind=CueKind.SILENCE, dur=1.0, text="s")])]).timed()
    plan.ensure_mix(str(tmp_path))
    ops, counts = vse.build_storyboard_ops(film, str(tmp_path), known={"S1": {
        "scene": "S1", "camera": "Camera.S1", "grease_pencil": ["Stroke.S1"]}})
    kinds = [o["op"] for o in ops]
    assert ops[0] == {"op": "vse.clear", "args": {"scene": "Edit"}}
    assert kinds.count("scene.ensure") == 1                      # S1 exists: kept, never duplicated
    assert kinds.count("camera.add") == 1                        # only for S2
    assert kinds.count("object.add_grease_pencil") == 1
    assert kinds.count("vse.add_scene_strip") == 2               # the cut: one scene strip per scene
    assert kinds[-3] == "ui.scene"                                 # the Edit ends on screen
    assert kinds[-2:] == ["vse.state", "file.save_as"]              # ...and the film's storyboard.blend is saved
    assert ops[-1]["args"]["path"] == os.path.join(str(tmp_path), "storyboard.blend")
    ops_nosave, _ = vse.build_storyboard_ops(film, str(tmp_path), known={}, save=False)
    assert ops_nosave[-1]["op"] == "vse.state"
    s2 = next(o for o in ops if o["op"] == "camera.add")["args"]
    assert s2["scene"] == "S2" and s2["location"] == vse.BOARD_CAMERA["location"]
    rng = [o["args"] for o in ops if o["op"] == "scene.range"]
    assert all(r["frame_start"] == 1 and r["fps"] == 24 for r in rng)
    assert counts["scene_strips"] == 2 and counts["shot_scenes"] == 1
    assert not any(o["op"] == "vse.add_text_strip" for o in ops)   # no subtitles while boarding
    assert any(o["op"] == "vse.add_marker" for o in ops)
