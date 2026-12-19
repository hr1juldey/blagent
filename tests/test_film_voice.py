"""The performance model: emotion as an eased, contextual path."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent.plugins.film import performance as perf  # noqa: E402
from blagent.plugins.film import voice as V  # noqa: E402
from blagent.plugins.film.gate import compile_vault_film  # noqa: E402

VAULT = Path(__file__).parents[1] / "films" / "chhayar_pakhi"


# ---------------------------------------------------------------- easing
@pytest.mark.parametrize("name", ["linear", "smoothstep", "in_quad", "out_quad", "in_out_cubic", "hold"])
def test_easings_start_at_zero_and_end_at_one(name):
    assert perf.ease(0.0, name) == pytest.approx(0.0, abs=1e-6)
    assert perf.ease(1.0, name) == pytest.approx(1.0, abs=1e-6)
    assert perf.ease(-1.0, name) == pytest.approx(0.0) and perf.ease(2.0, name) == pytest.approx(1.0)


def test_easings_are_monotonic_and_smoothstep_has_flat_ends():
    for name in ("linear", "smoothstep", "in_quad", "out_quad", "in_out_cubic"):
        vals = [perf.ease(i / 100, name) for i in range(101)]
        assert all(b >= a - 1e-12 for a, b in zip(vals, vals[1:])), name
    assert perf.ease(0.01, "smoothstep") < 0.001          # zero slope at the start
    assert perf.ease(0.99, "smoothstep") > 0.999           # zero slope at the end
    assert perf.ease(0.5, "smoothstep") == pytest.approx(0.5)
    assert perf.ease(0.7, "out_back") > 1.0                # overshoot exists when asked for
    assert perf.ease(0.99, "hold") == 0.0 and perf.ease(1.0, "hold") == 1.0
    with pytest.raises(KeyError):
        perf.ease(0.5, "wobble")


# ---------------------------------------------------------------- path
def test_path_hits_its_keys_and_eases_between():
    p = perf.Path([(0.0, [0.0, 0.0, 0.0, 1.0]), (10.0, [1.0, -1.0, 0.5, 1.0])])
    assert p.sample(0.0) == [0.0, 0.0, 0.0, 1.0] and p.sample(10.0) == [1.0, -1.0, 0.5, 1.0]
    assert p.sample(5.0) == pytest.approx([0.5, -0.5, 0.25, 1.0])       # smoothstep is symmetric
    assert p.sample(-3.0) == p.sample(0.0) and p.sample(40.0) == p.sample(10.0)   # holds outside
    p.set_easing(0, "hold")
    assert p.sample(9.9) == [0.0, 0.0, 0.0, 1.0]                        # hold then step
    with pytest.raises(ValueError):
        perf.Path([])
    curve = p.curve(0.0, 10.0, step=1.0)
    assert len(curve) == 11 and curve[0][0] == 0.0 and curve[-1][0] == 10.0


# ---------------------------------------------------------------- scene arcs
class _Scene:
    def __init__(self, job, t0, t1):
        self.job = job
        self._t0, self._t1 = t0, t1

    def t0(self):
        return self._t0

    def t1(self):
        return self._t1


def test_a_twist_rises_to_its_event_and_breaks_on_it():
    sc = _Scene("TWIST", 100.0, 200.0)
    p = perf.scene_path(sc, [0.0, 0.0, 0.0, 1.0], [], twist_event=160.0)
    aro = lambda t: p.sample(t)[1]
    assert aro(100.0) == pytest.approx(-0.1)
    assert aro(150.0) > aro(120.0) > aro(100.0)          # tension rises toward the event
    assert aro(158.0) == pytest.approx(0.6)              # peak just before
    assert aro(163.0) == pytest.approx(-0.55)            # broken just after
    # the break is fast then settling: more change in the first second than in the fifth
    assert abs(aro(159.5) - aro(160.5)) > abs(aro(162.0) - aro(163.0))
    assert aro(200.0) == pytest.approx(-0.4)


def test_hold_is_flat_and_other_arcs_stay_in_range():
    sc = _Scene("HOLD", 0.0, 100.0)
    p = perf.scene_path(sc, [0.1, 0.2, 0.3, 0.9], [])
    assert p.sample(50.0)[1] <= 0.2 + 1e-9 and p.sample(0.0)[1] == pytest.approx(0.2)
    for job in ("HOOK", "REDIRECT", "PAYOFF", "TWIST"):
        q = perf.scene_path(_Scene(job, 0.0, 100.0), [0.0, 0.0, 0.0, 1.0], [])
        for t in range(0, 101, 5):
            v = q.sample(float(t))
            assert all(-1.0 <= x <= 1.0 for x in v), (job, t, v)


def test_anchors_sit_on_the_path_and_knobs_stay_restrained():
    sc = _Scene("HOLD", 0.0, 100.0)
    p = perf.scene_path(sc, [0.0, 0.0, 0.0, 1.0], [(40.0, [0.8, 0.8, 0.0, 1.0], "hold")])
    assert p.sample(40.0) == pytest.approx([0.8, 0.8, 0.0, 1.0])
    assert p.sample(39.0) != p.sample(40.0)                # eased into, not teleported
    k = perf.knob_offsets([1.0, 1.0, 1.0, 1.0], [0.0, 0.0, 0.0, 1.0], [0.0, 0.0, 0.5, 0.8])
    assert abs(k[0]) <= 0.2 and abs(k[1]) <= 0.15 and abs(k[2] - 0.5) <= 0.1 and k[3] == 0.8


def test_sentences_split_on_the_danda_and_get_time_spans():
    assert perf.sentences("আ। খ। গ") == ["আ।", "খ।", "গ"]
    assert perf.sentences("একটা লাইন") == ["একটা লাইন"]
    spans = perf.sentence_times(10.0, 20.0, ["a b", "c"])
    assert spans[0][0] == 10.0 and spans[-1][1] == pytest.approx(20.0)
    assert spans[0][1] - spans[0][0] > spans[1][1] - spans[1][0]    # two words get more time than one


# ---------------------------------------------------------------- the film
@pytest.fixture(scope="module")
def jobs():
    film = compile_vault_film(str(VAULT))
    return V.compile_jobs(film, V.load_cast(str(VAULT)))


def test_every_line_is_on_a_continuous_restrained_path(jobs):
    assert len(jobs) == 424 and len({j["line"] for j in jobs}) == 202
    for j in jobs:
        cap = j["caption"]
        assert "very expressive" not in cap and "excited" not in cap          # never performed
        assert all(-1.0 <= x <= 1.0 for x in j["vector"])
        assert abs(j["knobs"][0]) <= 1.0 and 0.0 <= j["knobs"][2] <= 1.0
        assert -1.0 <= j["pan"] <= 1.0
        assert j["provenance"] in ("script", "script-keyword", "inferred")
    script = {j["line"] for j in jobs if j["provenance"].startswith("script")}
    assert len(script) == 39                                                   # the writer's directions
    c = V.continuity(jobs)
    assert c["max_slope_per_s"] < 0.25, c                                       # eased, never a jump


def test_sentences_ease_away_from_an_anchor_along_the_path(jobs):
    # S3-004 carries the writer's anchor "younger, warmer, unguarded" (valence 0.6);
    # the following sentences and lines ease away from it on one curve, and
    # tension rises slowly toward the scene's break (no jumps)
    seq = [j for j in jobs if j["line"] in ("S3-004", "S3-005", "S3-006", "S3-007")]
    val = [j["vector"][0] for j in seq]
    aro = [j["vector"][1] for j in seq]
    assert val[0] == pytest.approx(0.6) and all(b <= a + 1e-9 for a, b in zip(val, val[1:]))
    assert all(b >= a - 1e-9 for a, b in zip(aro, aro[1:])) and max(aro) < 0.6
    assert max(abs(b - a) for a, b in zip(val, val[1:])) < 0.1                # eased, step by step
    assert len([j for j in jobs if j["line"] == "S11-005"]) == 1              # "মী... রা?" is one breath


def test_caption_words_follow_the_knobs():
    cap = V.caption("Aditi", "conversation", [0.0, 0.0, 0.0, 1.0], [-0.6, -0.5, 0.1, 0.2], "", {})
    assert "slow in delivery, low pitch, monotone" in cap and "distant-sounding" in cap
    cap = V.caption("Arjun", "narration", [0.0, 0.0, 0.0, 1.0], [0.6, 0.5, 0.6, 0.9], "with a dry smile", {"narration": {"emotion_word": "narrates calmly", "closeness_add": 0.0}})
    assert cap.startswith("Arjun's voice narrates calmly, with a dry smile.")
    assert "fast in delivery, slightly high pitch, expressive. very close recording" in cap
    assert V.emotion_word([-0.6, 0.7, 0.5, 1], "speaks") == "angry"
    assert V.emotion_word([0.0, 0.7, 0.5, 1], "speaks") == "speaks"        # agitated but not unkind: no label
    assert V.emotion_word([-0.6, 0.7, -0.5, 1], "speaks") == "fearful"
    assert V.emotion_word([-0.6, -0.5, 0, 1], "speaks") == "sad"
    assert V.emotion_word([0, -0.6, 0, 1], "speaks") == "tired"
    assert V.emotion_word([0.1, 0.1, 0, 1], "reads the news") == "reads the news"


def test_breaking_event_is_chosen_by_meaning():
    class C:
        def __init__(self, kind, t0, text):
            self.kind, self.t0, self.text = kind, t0, text

    from blagent.plugins.film.cues import CueKind
    sc = _Scene("TWIST", 100.0, 200.0)
    sc.cues = [C(CueKind.SFX, 105.0, "voicemail beep"), C(CueKind.SFX, 160.0, "tyres, IMPACT, rain"),
               C(CueKind.SFX, 190.0, "rain")]
    assert V.breaking_event(sc) == 160.0
    sc.cues = [C(CueKind.SFX, 103.0, "beep")]            # inside the first 10%: not the break
    assert V.breaking_event(sc) is None
    sc.cues = [C(CueKind.SFX, 150.0, "soft click")]      # no hard word: the last sfx
    assert V.breaking_event(sc) == 150.0


# ---------------------------------------------------------------- what the owner sees in Blender
def test_scene_strips_never_overlap_and_end_at_the_cut():
    """Measured re-timing let P's song run 0.3 s into S1; two scene strips
    on one row made the bridge push S1 down onto the VOICE row."""
    from blagent.plugins.film import vse
    film = compile_vault_film(str(VAULT))
    cuts = vse.scene_cuts(film)
    ops, _ = vse.build_storyboard_ops(film, str(VAULT), save=False)
    strips = sorted((o["args"]["frame_start"], o["args"]["frame_end"], o["args"]["name"])
                    for o in ops if o["op"] == "vse.add_scene_strip")
    assert len(strips) == len(film.scenes) == 12
    for (a0, a1, an), (b0, b1, bn) in zip(strips, strips[1:]):
        assert a1 <= b0, (an, a1, bn, b0)
    for s in film.scenes:
        assert cuts[s.id] <= s.t1() + 1e-9 and cuts[s.id] > s.t0()
    p, s1 = film.scenes[0], film.scenes[1]
    assert cuts[p.id] == s1.t0()                      # P's picture ends where S1's starts
    # every scene strip and every shot scene length uses the cut
    ranges = {o["args"]["scene"]: o["args"]["frame_end"] for o in ops if o["op"] == "scene.range"}
    assert ranges["P"] == max(2, int(round((cuts[p.id] - p.t0()) * 24)))


def test_every_voice_row_sound_is_on_its_own_channel():
    from blagent.plugins.film import vse
    film = compile_vault_film(str(VAULT))
    ops, _ = vse.build_storyboard_ops(film, str(VAULT), save=False)
    names = {o["args"]["channel"]: o["args"]["name"] for o in ops if o["op"] == "vse.channel_name"}
    for ch, name in names.items():
        assert name.split()[0] in ("PICTURE", "VOICE", "MUSIC", "SFX", "SILENCE", "SUBTITLES")
    voice = [o for o in ops if o["op"] == "vse.add_sound_strip" and o["args"]["channel"] == 2]
    assert voice and all("♪" not in o["args"]["name"] for o in voice)    # no song on the voice row
    assert all(o["args"]["channel"] == 2 for o in ops if o["op"] == "vse.add_sound_strip" and "replay" in o["args"]["name"])


def test_replay_is_cut_from_its_source_recording(tmp_path):
    import numpy as np, soundfile as sf
    from blagent.plugins.film.cues import Cue, CueKind, FilmScene, FilmScript
    from blagent.plugins.film import voice as V
    vault = tmp_path
    (vault / "stems" / "standin" / "parts").mkdir(parents=True)
    sr = 8000
    for k in (1, 2, 3):
        sf.write(vault / "stems" / "standin" / "parts" / f"S3-001~{k}.wav", np.zeros(sr // 2, dtype="float32"), sr)
    (vault / "stems" / "standin" / "manifest.json").write_text(json.dumps({"engine": "t", "clips": {}}))
    film = FilmScript(title="t", scenes=[FilmScene(id="S3", title="a", why="w", cues=[
        Cue(kind=CueKind.VO, speaker="MEERA_REC", bn="শিলং মনে আছে? আমি আসছি। গেটে দাঁড়িয়ে থাকব। যখন বলব।", dur=4.0)]),
        FilmScene(id="S11", title="b", why="w", cues=[
        Cue(kind=CueKind.REPLAY, text="Voicemail replay: '...শিলং মনে আছে?... যখন বলব।'", dur=8.0)])]).timed()
    made = V.build_replays(str(vault), film)
    assert made == {"S11-001": "S3-001"}                                      # the source line is found
    f = vault / "stems" / "standin" / "S11-001.wav"
    assert f.exists()
    y, _ = sf.read(f, dtype="float32")
    assert abs(len(y) / sr - (0.5 + 0.25 + 0.5)) < 0.05                          # parts 1 and 3 with one gap: not part 2
    man = json.loads((vault / "stems" / "standin" / "manifest.json").read_text())
    assert man["clips"]["S11-001"]["replay_of"] == "S3-001"
