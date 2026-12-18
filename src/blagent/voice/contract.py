"""The voice contract (owner rulings 18 Dec, verbatim): "emotion
vectors should not be static — dynamic, with a gradient to figure out
how the acting is"; "make a gradiated loop... a closed loop system
proper feedback, not prompt and pray"; "when the story is written it
will be compiled down to phrase and subphrase for these emotions, or
it will ask the user for emotions, or it will try to figure out the
emotions and tell".

INSIDE blagent: this contract, the compiler, the loop controller,
the gates. OUTSIDE (blvoice home, pulled like ComfyUI): Parler
(caption tier), Dhee-Indic-F5 (cloning tier, OWNER's voices),
emotion2vec+ (the judge), ACE-Step 1.5 (songs), Stable Audio 3
medium (foley). All audio except songs renders through the 3D
ray-traced environment (owner law); songs are diegetic, from the
environment, if we decide they are in the scene.
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class EmotionProvenance(str, Enum):
    script = "script"        # the writer marked it
    inferred = "inferred"    # compiler guessed (confidence attached)
    asked = "asked"          # user answered when ambiguous
    loop = "loop"            # adjusted by the gradient loop


class EmotionVector(BaseModel, extra="forbid"):
    """DYNAMIC, continuous — never a static tag. The target of the
    loop and the output space of the judge are the same space."""
    valence: float = Field(0.0, ge=-1.0, le=1.0)   # sad .. happy
    arousal: float = Field(0.0, ge=-1.0, le=1.0)   # calm .. agitated
    dominance: float = Field(0.0, ge=-1.0, le=1.0) # small .. in control
    intensity: float = Field(1.0, ge=0.0, le=1.0)  # how hard to push

    def distance(self, other: "EmotionVector") -> float:
        return sum((getattr(self, k) - getattr(other, k)) ** 2
                   for k in ("valence", "arousal", "dominance",
                             "intensity")) ** 0.5


class ProsodyKnobs(BaseModel, extra="forbid"):
    """The loop's actuator levers (Parler caption space)."""
    rate: float = Field(0.0, ge=-1.0, le=1.0)      # slow .. fast
    pitch: float = Field(0.0, ge=-1.0, le=1.0)     # low .. high
    expressivity: float = Field(0.5, ge=0.0, le=1.0)
    closeness: float = Field(0.5, ge=0.0, le=1.0)  # distant .. close


class SubPhrase(BaseModel, extra="forbid"):
    """The compile target: the script breaks into phrases, phrases
    into subphrases, each carrying its own dynamic emotion."""
    id: str
    text: str
    emotion: EmotionVector
    provenance: EmotionProvenance = EmotionProvenance.script
    inference_confidence: Optional[float] = None
    knobs: ProsodyKnobs = ProsodyKnobs()


class Phrase(BaseModel, extra="forbid"):
    id: str
    character: str
    subphrases: list[SubPhrase] = Field(min_length=1)


class DialogueLine(BaseModel, extra="forbid"):
    id: str
    character: str
    language: str = "bn"
    phrases: list[Phrase] = Field(min_length=1)


class VoiceBankEntry(BaseModel, extra="forbid"):
    """OWNER-SUPPLIED voices only (preset voices banned). One entry
    per character x emotion context — the oversampled reference bank
    that dissolves the single-5-second-clip problem."""
    character: str
    emotion_context: str                # e.g. "sad-tender", "angry"
    reference_path: str                 # audio file, outside the repo
    duration_s: float


class RenderVerdict(BaseModel, extra="forbid"):
    """emotion2vec's measured answer — the loop's sensor."""
    measured: EmotionVector
    label: str = ""
    distance: float = 0.0
    accepted: bool = False


class LoopAttempt(BaseModel, extra="forbid"):
    attempt: int
    knobs: ProsodyKnobs
    distance: float
    at: float = Field(default_factory=time.time)


class LoopRecord(BaseModel, extra="forbid"):
    line_id: str
    subphrase_id: str
    engine: str                          # "parler" | "dhee-f5"
    attempts: list[LoopAttempt] = Field(default_factory=list)
    final: Optional[RenderVerdict] = None
    escalated: bool = False

    @property
    def converged(self) -> bool:
        return self.final is not None and self.final.accepted


def compile_dialogue(text: str, character: str,
                     emotions: Optional[list[EmotionVector]] = None,
                     language: str = "bn") -> DialogueLine:
    """The compiler: raw dialogue text -> phrases -> subphrases.
    Emotions arrive three ways (owner's list): written in the script,
    inferred by the compiler, or asked of the user. This function
    takes them EXPLICITLY; ambiguity resolution (ask vs infer) is the
    calling agent's gate, recorded as provenance."""
    clauses = [c.strip(" ,।") for c in text.replace("।", "।|").split(
        "|") if c.strip(" ,।")]
    if not clauses:
        clauses = [text.strip()]
    n = len(clauses)
    if emotions is None:
        emotions = [EmotionVector() for _ in clauses]
    if len(emotions) != n:
        raise ValueError(f"{n} subphrases but {len(emotions)} emotions")
    subs = [SubPhrase(id=f"p1.s{i + 1}", text=c, emotion=e,
                      provenance=EmotionProvenance.script)
            for i, (c, e) in enumerate(zip(clauses, emotions))]
    return DialogueLine(id="L1", character=character, language=language,
                        phrases=[Phrase(id="p1", character=character,
                                        subphrases=subs)])


def knobs_toward(target: EmotionVector, knobs: ProsodyKnobs,
                 step: float = 0.25) -> ProsodyKnobs:
    """One actuation step of the gradient loop: move the caption
    knobs in the direction the target vector implies. Coordinate
    descent on (valence, arousal) — measured by the judge, actuated
    here. Not backprop: the loop is closed by MEASUREMENT."""
    k = knobs.model_dump()
    # arousal drives rate and pitch; valence drives pitch center and
    # expressivity; dominance leans on closeness/presence.
    k["rate"] = _clamp(k["rate"] + step * target.arousal)
    k["pitch"] = _clamp(k["pitch"] + step * (
        0.6 * target.arousal + 0.4 * target.valence))
    k["expressivity"] = _clamp(
        k["expressivity"] + step * target.intensity)
    k["closeness"] = _clamp(
        k["closeness"] + step * 0.5 * target.dominance)
    return ProsodyKnobs(**k)


def _clamp(v: float) -> float:
    return max(-1.0, min(1.0, v))


def act_on(record: LoopRecord, target: EmotionVector,
           verdict: RenderVerdict, tolerance: float = 0.35,
           max_attempts: int = 3) -> tuple[LoopRecord, ProsodyKnobs]:
    """CLOSED LOOP LAW: render -> judge -> distance -> actuate ->
    re-render. Converge, or three strikes, then escalate to the
    owner's ears. Never prompt-and-pray."""
    record.attempts.append(LoopAttempt(
        attempt=len(record.attempts) + 1,
        knobs=record.attempts[-1].knobs if record.attempts else
        ProsodyKnobs(),
        distance=verdict.distance))
    if verdict.distance <= tolerance:
        record.final = verdict
        record.final.accepted = True
        return record, record.attempts[-1].knobs
    if len(record.attempts) >= max_attempts:
        record.final = verdict
        record.escalated = True
        return record, record.attempts[-1].knobs
    knobs = knobs_toward(target, record.attempts[-1].knobs)
    record.attempts[-1].knobs = knobs
    return record, knobs


def check_escalations(records: list[LoopRecord]) -> list[str]:
    """Every escalated line is named for the owner — nothing silently
    passes; nothing silently fails."""
    return [f"{r.line_id}/{r.subphrase_id}"
            for r in records if r.escalated]
