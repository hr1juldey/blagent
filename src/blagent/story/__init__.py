"""Storyboard spec — the deterministic, agent-exchangeable timeline
format (owner ruling, 18 Dec 2026).

Blagent GENERATES this; it never receives it. The spec is the FIRST
stage of filmmaking: story -> timeline of scenes -> animatic. It is
the OpenTimeline-IO-shaped exchange object: JSON core any agent can
read deterministically (me, Claude, anything), plus an HTML player
render of the same data (story/engine/html.py).

OWNER FILM LAW baked in (2026-12-09): formats 60/120/300 s; SECOND
BY SECOND storyboarding (rows() yields one row per second — collisions
and overlaps are caught there, not scene by scene); narrative jobs
carry emotion as DATA (HOOK/REDIRECT/HOLD/TWIST/PAYOFF + why); word
times are ESTIMATES until real audio exists.

The animatic convention from the reference file: 4 fps stepped, every
frame is render(t) — a pure function of time, the same doctrine as
the parametric GN trees.
"""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import Field, field_validator

from ..contract.common import StrictModel

VALID_FORMATS = (60, 120, 300)  # owner film law
ANIMATIC_FPS = 4
BEAT_MARK = "|"


class Job(str, Enum):
    HOOK = "HOOK"
    REDIRECT = "REDIRECT"
    HOLD = "HOLD"
    TWIST = "TWIST"
    PAYOFF = "PAYOFF"


class Accent(str, Enum):
    AMBER = "amber"
    CORAL = "coral"
    GREEN = "green"


class Voice(StrictModel):
    """Narration for one scene. '|' separates beats (breath/emphasis
    boundaries). Words carry ESTIMATED times until audio exists."""
    text: str

    @field_validator("text")
    @classmethod
    def _nonempty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("voice text cannot be empty")
        return v.strip()

    def beats(self) -> list[str]:
        return [b.strip() for b in self.text.split(BEAT_MARK) if b.strip()]

    def words(self) -> list[str]:
        out: list[str] = []
        for beat in self.beats():
            out.extend(beat.split())
        return out

    def estimated_word_times(self, t0: float, t1: float,
                             wps: float = 2.4) -> list[dict[str, Any]]:
        """Flat word timing estimate (2.4 words/sec default) across the
        scene window. Replaced by real timings when audio exists."""
        words = self.words()
        if not words:
            return []
        span = t1 - t0
        per = min(1.0 / wps, span / len(words))
        return [{"w": w, "t": round(t0 + i * per, 2)}
                for i, w in enumerate(words)]


class CameraMove(StrictModel):
    """View interpolation across the scene — v is the animatic's zoom/
    view value; in the 3D stage it maps to the camera lane (t0/v0 ->
    t1/v1 parametric retune)."""
    v0: float
    v1: float


class Construct(StrictModel):
    """Placeholder for a 3D construct this scene will need (a GN recipe
    reference, an object spec, a light state). The storyboard stage
    names WHAT must exist; the build stage compiles it to ops."""
    kind: str
    params: dict[str, Any] = Field(default_factory=dict)


class Scene(StrictModel):
    id: str
    t0: float = Field(ge=0.0)
    t1: float = Field(gt=0.0)
    title: str
    job: Job
    accent: Accent = Accent.AMBER
    why: str = ""
    camera: Optional[CameraMove] = None
    voice: Optional[Voice] = None
    constructs: list[Construct] = Field(default_factory=list)

    @field_validator("t1")
    @classmethod
    def _ordered(cls, v: float, info) -> float:
        t0 = info.data.get("t0")
        if t0 is not None and v <= t0:
            raise ValueError("t1 must be after t0")
        return v

    def duration(self) -> float:
        return self.t1 - self.t0


class Storyboard(StrictModel):
    """The whole film: title + timeline of scenes. Deterministic JSON
    out via model_dump(); every agent reads the same bytes."""
    title: str
    format_s: int = 120
    scenes: list[Scene] = Field(min_length=1)

    @field_validator("format_s")
    @classmethod
    def _format_law(cls, v: int) -> int:
        if v not in VALID_FORMATS:
            raise ValueError(f"format must be one of {VALID_FORMATS} (owner law)")
        return v

    def duration(self) -> float:
        return max(s.t1 for s in self.scenes)

    def total_frames(self) -> int:
        return int(self.duration() * ANIMATIC_FPS)

    def rows(self) -> list[dict[str, Any]]:
        """ONE ROW PER SECOND (owner film law): catches collisions,
        overlaps and dynamic effects scene-by-scene cannot."""
        out = []
        for t in range(int(self.duration())):
            live = [s for s in self.scenes if s.t0 <= t < s.t1]
            out.append({
                "t": t,
                "scenes": [s.id for s in live],
                "jobs": [s.job.value for s in live],
                "overlap": len(live) > 1,
            })
        return out

    def overlaps(self) -> list[dict[str, Any]]:
        """Scenes sharing the same second — storyboard collisions."""
        return [r for r in self.rows() if r["overlap"]]

    def gaps(self) -> list[dict[str, Any]]:
        """Seconds with NO scene — dead air in the timeline."""
        return [{"t": r["t"]} for r in self.rows() if not r["scenes"]]

    def check(self) -> list[str]:
        """Storyboard gates: full coverage, no dead air, ordered."""
        issues = []
        if self.gaps():
            issues.append(f"dead air: {len(self.gaps())} s uncovered")
        prev_end = 0.0
        for s in self.scenes:
            if s.t0 < prev_end - 1e-6:
                issues.append(f"{s.id} starts before the previous scene ends")
            prev_end = max(prev_end, s.t1)
        if abs(self.duration() - self.format_s) > 1.0:
            issues.append(f"duration {self.duration():.0f}s != format {self.format_s}s")
        return issues
