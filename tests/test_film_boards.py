"""Boards: what the owner needs from them, over the WHOLE film. Each test
states a requirement; when one fails, the board code is wrong, not the test."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from blagent.plugins.film import boards as B  # noqa: E402
from blagent.plugins.film import vse  # noqa: E402
from blagent.plugins.film.cues import Cue, CueKind, FilmScene, FilmScript  # noqa: E402
from blagent.plugins.film.gate import compile_vault_film  # noqa: E402

VAULT = Path(__file__).parents[1] / "films" / "chhayar_pakhi"
X0, X1, Y0, Y1 = -B.FRAME[0] - 0.02, B.FRAME[0] + 0.02, -B.FRAME[1] - 0.02, B.FRAME[1] + 0.02
NAMES = re.compile(r"\b(ARKA|CHHOTO|MEERA|PRITHWISH|SABITRI|VIKRAM|MAA|PARAMEDIC|CLEANER|TECH)\b")


def _film():
    return compile_vault_film(str(VAULT))


def _colors():
    mix = vse.ensure_mix(str(VAULT))
    return {sp: vse._speaker_color(sp, mix) for sp in
            {c.speaker for s in _film().scenes for c in s.cues if c.is_spoken() and c.speaker}}


def _boards():
    colors = _colors()
    for s in _film().scenes:
        for b in B.beats(s):
            yield s, b, B.board(s, b, colors)


# ------------------------------------------------------------------ text
def test_long_text_wraps_and_stays_in_the_caption_band():
    long = ("S3 INSIDE THE CAR (EM Bypass) 1:04 A.M. eleven months earlier, monsoon: rain, wipers, "
            "a phone on speaker ringing, an empty road, the city asleep, and nobody answers for a long time")
    st, y_end = B.text_strokes(long, 0.14, -4.05, B.CAPTION_Y - 0.25, 2 * B.FRAME[0] - 0.3)
    xs = [p[0] for s in st for p in s]
    ys = [p[1] for s in st for p in s]
    assert len(st) > 40                                   # a long caption has many strokes
    assert min(xs) >= X0 and max(xs) <= X1                # never runs off the sides
    assert max(ys) <= B.CAPTION_Y + 1e-9                   # the top of the caption stays under the caption line
    assert y_end < B.CAPTION_Y - 0.25 - 0.14 * 1.3        # it wrapped onto more than one line


def test_every_character_of_the_captions_renders():
    sample = "S0123456789 ICU (EM Bypass) 'THE LAST NIGHT' 02:48 - who's there? a.m., ..."
    st, _ = B.text_strokes(sample, 0.12, 0.0, 0.0)
    assert sum(len(s) for s in st) > len(sample) * 4      # every glyph left strokes (no silent blanks)


# ------------------------------------------------------------------ beats
def test_every_beat_has_a_known_place_that_follows_the_headers():
    for s in _film().scenes:
        beats = B.beats(s)
        assert beats, s.id
        for b in beats:
            assert b["loc"] in B.SETS, (s.id, b["header"])
            assert b["t1"] > b["t0"]
        assert beats[0]["loc"] == B.location_key((s.place or "").split(" / ")[0]), s.id   # opens on its first place
    film = _film()
    assert [b["loc"] for b in B.beats(next(s for s in film.scenes if s.id == "S3"))] == ["car", "trauma_bay", "trauma_bay"]
    assert B.beats(next(s for s in film.scenes if s.id == "S5"))[-1]["loc"] == "ot"   # INT. OT. NIGHT.
    assert B.location_key("INT. PRITHWISH'S FLAT, 9:15 A.M.") == "office"


def test_every_line_of_the_film_belongs_to_exactly_one_beat():
    for s in _film().scenes:
        spoken = [c for c in s.cues if c.is_spoken()]
        assert sum(len(b["lines"]) for b in B.beats(s)) == len(spoken), s.id


# ------------------------------------------------------------------ boards
def test_nothing_runs_off_any_board_in_the_film():
    for s, b, bd in _boards():
        for strokes, _ in bd["groups"]:
            for st in strokes:
                assert len(st) >= 2, (s.id, b["t0"])
                for p in st:
                    assert X0 <= p[0] <= X1 and Y0 <= p[1] <= Y1, (s.id, b["t0"], p)


def test_every_beat_is_one_board_at_its_frame_with_the_action_written():
    colors = _colors()
    for s in _film().scenes:
        ops = B.board_ops(s, colors, 24)
        beats = B.beats(s)
        assert [o["args"]["frame"] for o in ops if o["args"]["clear_frame"]] == \
            [int(round((b["t0"] - s.t0()) * 24)) + 1 for b in beats], s.id      # one clear per beat, at its frame
        assert [o["args"]["frame"] for o in ops] == sorted(o["args"]["frame"] for o in ops)
        for b in beats:
            bd = B.board(s, b, colors)
            assert bd["action"].strip(), (s.id, b["t0"])                      # the action is written on every board
            assert any(tuple(c) == tuple(B.AMBER) and g for g, c in bd["groups"]), (s.id, b["t0"])


def test_everyone_present_is_on_the_board_and_no_line_is_lost():
    for s, b, bd in _boards():
        present = set(NAMES.findall(b["raw"])) | {sp.split("_")[0] for sp, _ in b["lines"]}
        # everyone present is either a standing figure at the set's place, or named with how they are there
        named = set(bd["figures"]) | {t.split(" (")[0] for t in bd["tags"]}
        assert present <= named, (s.id, b["t0"], present - named)
        for sp, (x, y) in bd["figures"].items():
            assert X0 < x < X1 and -0.6 <= y <= 1.7, (s.id, b["t0"], sp)      # standing in the plan zone, name above the caption
        # lines shown + lines counted as "more" = the beat's lines: nothing silently dropped
        assert bd["lines_shown"] + bd["more"] == len(b["lines"]), (s.id, b["t0"])
        assert bd["more"] == 0 or bd["lines_shown"] >= 1, (s.id, b["t0"])      # never "all lines hidden"


def test_the_boards_cover_the_whole_film():
    n = sum(len(B.beats(s)) for s in _film().scenes)
    assert n >= 40 and all(len(B.beats(s)) >= 1 for s in _film().scenes)


def test_storyboard_sync_draws_boards_and_ranges_every_shot_scene():
    film = FilmScript(title="t", scenes=[
        FilmScene(id="S1", title="Cage", why="w", place="INT. ICU. MORNING.", cues=[
            Cue(kind=CueKind.ACTION, dur=1.0, text="INT. ICU. MORNING. Rain on glass."),
            Cue(kind=CueKind.DIALOGUE, speaker="ARKA", bn="ক।", en="k.", dur=2.0)]),
        FilmScene(id="S2", title="Rain", why="w", place="INT. STAIRWELL.", cues=[
            Cue(kind=CueKind.SILENCE, dur=1.0, text="s")])]).timed()
    ops, counts = vse.build_storyboard_ops(film, str(VAULT), save=False)
    assert counts["boards"] == sum(len(B.beats(s)) for s in film.scenes)
    draws = [o for o in ops if o["op"] == "gp.draw"]
    assert draws and {o["args"]["object"] for o in draws} == {"Stroke.S1", "Stroke.S2"}
    ranges = [o for o in ops if o["op"] == "scene.range"]
    assert len(ranges) == len(film.scenes) and all(o["args"]["frame_start"] == 1 for o in ranges)
    assert [o for o in ops if o["op"] == "vse.channel_name"][0]["args"]["scene"] == "Edit"
    assert ops[-1]["op"] == "vse.state"                       # save=False: no file op
