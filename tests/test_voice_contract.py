"""Voice contract tests: dynamic emotion vectors, closed loop
convergence + three-strike escalation, phrase/subphrase compile."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from blagent.voice.contract import (EmotionProvenance,  # noqa: E402
                                     EmotionVector, LoopRecord,
                                     ProsodyKnobs, RenderVerdict,
                                     act_on, check_escalations,
                                     compile_dialogue,
                                     knobs_toward)


def test_emotion_vector_bounds():
    with pytest.raises(ValidationError):
        EmotionVector(valence=2.0)
    with pytest.raises(ValidationError):
        EmotionVector(arousal=-1.5)


def test_distance_zero_for_identical():
    a = EmotionVector(valence=0.4, arousal=-0.2)
    assert a.distance(a) == 0.0
    assert a.distance(EmotionVector()) > 0.0


def test_compile_splits_bengali_clauses():
    line = compile_dialogue(
        "আমি জানি না এরপর কী হবে।|তুমি থাকো আমার পাশে।", "Arka",
        [EmotionVector(valence=-0.6, arousal=-0.3),
         EmotionVector(valence=0.1, arousal=-0.1)])
    subs = line.phrases[0].subphrases
    assert len(subs) == 2
    assert subs[0].emotion.valence == -0.6
    assert subs[0].provenance == EmotionProvenance.script
    assert line.language == "bn"


def test_compile_requires_matching_emotions():
    with pytest.raises(ValueError):
        compile_dialogue("a।b", "X",
                         [EmotionVector(), EmotionVector(),
                          EmotionVector()])


def test_compile_defaults_to_neutral_dynamic_vector():
    line = compile_dialogue("একটা লাইন।", "Meera")
    assert line.phrases[0].subphrases[0].emotion == EmotionVector()


def test_knobs_toward_moves_arousal_into_rate():
    target = EmotionVector(arousal=0.8)
    k0 = ProsodyKnobs()
    k1 = knobs_toward(target, k0)
    assert k1.rate > k0.rate
    assert k1.pitch > k0.pitch


def test_loop_converges_when_judge_agrees():
    target = EmotionVector(valence=-0.6, arousal=-0.2)
    rec = LoopRecord(line_id="L1", subphrase_id="p1.s1",
                     engine="parler")
    verdict = RenderVerdict(measured=target, distance=0.10)
    rec, _ = act_on(rec, target, verdict)
    assert rec.converged and not rec.escalated
    assert len(rec.attempts) == 1


def test_loop_three_strikes_escalates():
    target = EmotionVector(arousal=0.9)
    rec = LoopRecord(line_id="L1", subphrase_id="p1.s1",
                     engine="parler")
    far = RenderVerdict(measured=EmotionVector(), distance=0.9)
    for _ in range(3):
        rec, knobs = act_on(rec, target, far)
    assert rec.escalated and not rec.converged
    assert len(rec.attempts) == 3
    assert check_escalations([rec]) == ["L1/p1.s1"]


def test_loop_actuates_each_iteration():
    target = EmotionVector(arousal=0.8, intensity=0.9)
    rec = LoopRecord(line_id="L1", subphrase_id="p1.s1",
                     engine="parler")
    v = RenderVerdict(measured=EmotionVector(), distance=0.8)
    rec, k1 = act_on(rec, target, v)
    v2 = RenderVerdict(measured=EmotionVector(arousal=0.3),
                       distance=0.6)
    rec, k2 = act_on(rec, target, v2)
    assert k2.rate >= k1.rate
    assert rec.attempts[-1].knobs == k2
