"""The story gate — what "script locked" means, as evidence.

Passing is a refusal-free script: every scene says why it exists, every
spoken line has a speaker and both languages, no two lines collide
unless the writer declared the collision (pre=), and no hole in the
timeline runs longer than DEAD_AIR_MAX without a single cue (silence
must be written, never accidental).

Reported but not failing (the refinement list): lines longer than
LONG_CUE seconds (split for TTS), lines with no direction (the voice
stage must ask the owner or infer the emotion — voice contract), and
dense or sparse minutes.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .cues import FilmScript, load_film
from .timing import density_per_minute, load_measured

LONG_CUE = 14.0
DEAD_AIR_MAX = 3.0
OVERLAP_TOL = 0.05


def compile_vault_film(vault: str | Path) -> FilmScript:
    vault = Path(vault)
    return load_film(str(vault)).timed(load_measured(vault / "measured.csv"))


def _dead_air(film: FilmScript) -> tuple[float, float]:
    spans = sorted((c.t0, c.t1) for s in film.scenes for c in s.cues if c.t1 > c.t0)
    total = longest = 0.0
    if not spans:
        return 0.0, 0.0
    cur0, cur1 = spans[0]
    for a, b in spans[1:]:
        if a > cur1:
            gap = a - cur1
            total += gap
            longest = max(longest, gap)
            cur1 = b
        else:
            cur1 = max(cur1, b)
    return round(total, 2), round(longest, 2)


def story_evidence(vault: str | Path) -> dict[str, Any]:
    film = compile_vault_film(vault)
    spoken = film.spoken()
    issues: list[str] = []
    for s in film.scenes:
        if not s.cues:
            issues.append(f"{s.id}: no cues")
        if not s.why:
            issues.append(f"{s.id}: why is empty (every scene says its job)")
    for c in spoken:
        if not c.speaker:
            issues.append(f"{c.id}: no speaker")
        if not c.bn or not c.en:
            issues.append(f"{c.id}: needs both bn and en")
    overlaps = []
    for i, a in enumerate(spoken):
        for b in spoken[i + 1:]:
            if b.t0 >= a.t1:
                continue
            o = min(a.t1, b.t1) - max(a.t0, b.t0)
            if o > OVERLAP_TOL and a.pre >= 0 and b.pre >= 0:
                overlaps.append({"a": a.id, "b": b.id, "overlap_s": round(o, 2)})
    if overlaps:
        issues.append(f"{len(overlaps)} unintended spoken overlaps")
    dead_total, dead_longest = _dead_air(film)
    if dead_longest > DEAD_AIR_MAX:
        issues.append(f"dead air: a {dead_longest:.1f}s hole with no cue at all")
    long_cues = [{"id": c.id, "s": round(c.t1 - c.t0 - c.post, 1)}
                 for c in spoken if (c.t1 - c.t0 - c.post) > LONG_CUE]
    no_direction = [c.id for c in spoken if not c.direction]
    density = density_per_minute(spoken, film.duration())
    words = sum(c.words for c in spoken)
    duration = film.duration()
    return {
        "ok": not issues, "message": "; ".join(issues[:6]),
        "issues": issues,
        "title": film.title, "format": film.format,
        "n_scenes": len(film.scenes), "n_cues": sum(len(s.cues) for s in film.scenes),
        "n_spoken": len(spoken), "words": words,
        "duration_s": round(duration, 1),
        "words_per_min": round(words / (duration / 60), 1) if duration else 0.0,
        "measured_cues": sum(1 for c in spoken if c.measured),
        "scenes": [{"id": s.id, "t0": round(s.t0(), 1), "t1": round(s.t1(), 1),
                    "job": s.job.value, "words": s.words(),
                    "wpm": round(s.words() / ((s.t1() - s.t0()) / 60)) if s.t1() > s.t0() else 0}
                   for s in film.scenes],
        "overlaps": overlaps,
        "dead_air_s": dead_total, "dead_air_longest_s": dead_longest,
        "long_cues": long_cues, "no_direction": no_direction,
        "density": [d for d in density if d["flag"]],
    }


def story_gate(vault: Path) -> dict[str, Any]:
    return story_evidence(vault)


def check_vault(vault: str | Path, lock: bool = True) -> dict[str, Any]:
    """Compile + gate; on pass write .locks/story.lock (the stage
    machine's evidence) so the audio stage may run."""
    from blagent.engine.film_pipeline import run_stage
    vault = Path(vault)
    ev = story_evidence(vault)
    if not lock:
        return ev
    verdict = run_stage(vault, "story", story_gate)
    return {**ev, "locked": verdict.ok, "lock_file": str(vault / ".locks" / "story.lock")}
