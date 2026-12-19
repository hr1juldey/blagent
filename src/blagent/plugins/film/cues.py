"""Cue-level script — the writer's format for narrative film.

The owner's build_v2.py (19 Dec 2026) is the source of truth: a Python
DSL of cues (heading, action, silence, replay, music, sfx, dialogue,
voice-over, decoded voice) with per-speaker timing. This module is the
bridge between that DSL and the vault:

    build_v2.py  --import-->  vault (story.md, script/S*.md, cut.md)
                              --compile-->  timeline.json  --> VSE

A scene card is the screenplay AND the data: front matter (id, title,
job, why, accent, place) then one line per cue, in order:

    @ action 3.0 Empty road, rain, wipers. A phone on speaker, ringing.
    @ dialogue ARKA | মীরা, আমি। | Meera, it's me. | younger, warmer, unguarded
    @ vo ARKA_VO | ... | ... | the only line where he does not sound amused | post=1.0
    @ dialogue CHHOTO | ... | ... | the same words at the same instant | pre=-0.2
    @ decoded ARKA_DEC | মী... রা? | Mee... ra? | breath between the syllables
    @ silence 3.0 SILENCE. Rain only. No music, no score.
    @ music 9.0 'Je Rate Mor Duarguli' (instrumental swell) | swells under the last line
    @ sfx 1.0 Voicemail beep.
    @ replay 8.0 Voicemail replay (excerpt): ...

Only ORDER and DURATION live in the card; starts are computed at
compile time with the owner's clock (timing.py), so editing one number
re-times everything after it. The direction field is the writer's
stated emotion — the voice contract's provenance 'script'.

The '|' character is the field separator and may not appear inside a
field (a card that contains one is refused by name, never guessed).
"""
from __future__ import annotations

import json
import os
import re
from enum import Enum
from typing import Any, Optional

from pydantic import Field, field_validator

from blagent.contract.common import StrictModel
from blagent.story import Accent, Job
from .timing import (DEFAULT_GAP, SCENE_GAP, density_per_minute,  # noqa: F401
                     load_measured, speech_seconds)


class CueKind(str, Enum):
    ACTION = "action"
    SILENCE = "silence"
    REPLAY = "replay"
    MUSIC = "music"
    SFX = "sfx"
    DIALOGUE = "dialogue"
    VO = "vo"
    DECODED = "decoded"


SPOKEN = {CueKind.DIALOGUE, CueKind.VO, CueKind.DECODED}
TIMED = {CueKind.ACTION, CueKind.SILENCE, CueKind.REPLAY}   # clock += dur
OVERLAY = {CueKind.MUSIC, CueKind.SFX}                       # clock unchanged
# the owner's DSL letters are accepted when hand-editing a card
ALIASES = {"A": CueKind.ACTION, "X": CueKind.SILENCE, "R": CueKind.REPLAY,
           "M": CueKind.MUSIC, "F": CueKind.SFX, "D": CueKind.DIALOGUE,
           "V": CueKind.VO, "DEC": CueKind.DECODED}


class Cue(StrictModel):
    id: str = ""
    scene: str = ""
    kind: CueKind
    dur: Optional[float] = None          # spoken: None = estimate; dur= overrides
    speaker: Optional[str] = None
    bn: str = ""
    en: str = ""
    direction: str = ""
    text: str = ""
    pre: float = 0.0
    post: float = 0.0
    off: float = 0.0
    # compiled by FilmScript.timed()
    t0: float = 0.0
    t1: float = 0.0
    words: int = 0
    syllables: float = 0.0
    measured: bool = False

    @field_validator("bn", "en", "direction", "text")
    @classmethod
    def _no_pipe(cls, v: str) -> str:
        if "|" in v:
            raise ValueError("'|' is the field separator and may not appear in a field")
        return v.strip()

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: CueKind) -> CueKind:
        return v

    def is_spoken(self) -> bool:
        return self.kind in SPOKEN

    def label(self, speakers: dict[str, str]) -> str:
        return speakers.get(self.speaker or "", self.speaker or "")


class FilmScene(StrictModel):
    id: str
    title: str
    bn_title: str = ""
    place: str = ""
    job: Job = Job.HOLD
    why: str = ""
    accent: Accent = Accent.AMBER
    cues: list[Cue] = Field(default_factory=list)

    def t0(self) -> float:
        return self.cues[0].t0 if self.cues else 0.0

    def t1(self) -> float:
        return max((c.t1 for c in self.cues), default=0.0)

    def spoken(self) -> list[Cue]:
        return [c for c in self.cues if c.is_spoken()]

    def words(self) -> int:
        return sum(c.words for c in self.cues)


class FilmScript(StrictModel):
    title: str
    format: str = "feature"              # "sketch" (60/120/300 law) | "feature"
    logline: str = ""
    speakers: dict[str, str] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    scenes: list[FilmScene] = Field(min_length=1)

    def duration(self) -> float:
        return max((s.t1() for s in self.scenes), default=0.0)

    def spoken(self) -> list[Cue]:
        return [c for s in self.scenes for c in s.spoken()]

    def timed(self, measured: Optional[dict[str, float]] = None) -> "FilmScript":
        """Apply the owner's clock: scene gap between scenes, spoken
        lines advance by speech + gap, action/silence/replay by their
        duration, music/sfx overlay without advancing. Durations come
        from dur= overrides, then measured.csv, then the rate model."""
        measured = measured or {}
        film = self.model_copy(deep=True)
        t = 0.0
        for k, scene in enumerate(film.scenes):
            if k:
                t += SCENE_GAP
            seq = 0
            for cue in scene.cues:
                seq += 1
                cue.scene = scene.id
                if not cue.id:
                    cue.id = f"{scene.id}-{seq:03d}"
                if cue.is_spoken():
                    est, cue.words, cue.syllables = speech_seconds(
                        cue.speaker or "", cue.bn, cue.kind == CueKind.DECODED)
                    if cue.dur is not None:
                        secs = cue.dur
                    elif cue.id in measured:
                        secs, cue.measured = measured[cue.id], True
                    else:
                        secs = est
                    start = t + max(cue.pre, -0.4)
                    cue.t0, cue.t1 = start, start + secs + cue.post
                    t = cue.t1 + DEFAULT_GAP
                elif cue.kind in TIMED:
                    cue.t0, cue.t1 = t, t + (cue.dur or 0.0)
                    t = cue.t1
                else:  # overlay
                    cue.t0 = t + cue.off
                    cue.t1 = cue.t0 + (cue.dur or 0.0)
        return film

    def timeline(self) -> dict[str, Any]:
        """The exchange object every agent reads: cues carry times."""
        return {
            "title": self.title, "format": self.format,
            "fps": 24, "duration": round(self.duration(), 3),
            "speakers": self.speakers,
            "scenes": [{
                "id": s.id, "title": s.title, "bn_title": s.bn_title,
                "place": s.place, "job": s.job.value, "why": s.why,
                "accent": s.accent.value,
                "t0": round(s.t0(), 3), "t1": round(s.t1(), 3),
                "cues": [{
                    "id": c.id, "kind": c.kind.value, "t0": round(c.t0, 3),
                    "t1": round(c.t1, 3), "speaker": c.speaker,
                    "bn": c.bn, "en": c.en, "direction": c.direction,
                    "text": c.text, "measured": c.measured,
                    "words": c.words,
                } for c in s.cues],
            } for s in self.scenes],
        }


# ------------------------------------------------------------------ card grammar
_LINE = re.compile(r"^@\s+(\w+)\s+(\S+)(?:\s+(.*))?$")
_OPT = re.compile(r"^(pre|post|off|dur)=(-?\d+(?:\.\d+)?)$")


def _num(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def write_cue(c: Cue) -> str:
    if c.is_spoken():
        fields = [c.speaker or "", c.bn, c.en]
        opts = ""
        if c.pre:
            opts += f" | pre={_num(c.pre)}"
        if c.post:
            opts += f" | post={_num(c.post)}"
        if c.dur is not None:
            opts += f" | dur={_num(c.dur)}"
        if c.direction or opts:
            fields.append(c.direction)
        return f"@ {c.kind.value} " + " | ".join(fields) + opts
    head = f"@ {c.kind.value} {_num(c.dur or 0.0)} {c.text}"
    tail = ""
    if c.direction:
        tail += " | " + c.direction
    if c.off:
        tail += f" | off={_num(c.off)}"
    return head + tail


def parse_cue(line: str, n: int) -> Cue:
    m = _LINE.match(line.strip())
    if not m:
        raise ValueError(f"cue line {n}: expected '@ <kind> ...': {line[:60]!r}")
    kind_tok, second, rest = m.group(1), m.group(2), (m.group(3) or "").lstrip("|").strip()
    kind = ALIASES.get(kind_tok)
    if kind is None:
        try:
            kind = CueKind(kind_tok)
        except ValueError:
            raise ValueError(
                f"cue line {n}: unknown kind '{kind_tok}' (kinds: "
                f"{', '.join(k.value for k in CueKind)})") from None
    fields = [f.strip() for f in rest.split("|")] if rest.strip() else []
    opts: dict[str, float] = {}
    while fields and _OPT.match(fields[-1]):
        om = _OPT.match(fields[-1])
        k, v = om.groups()
        opts[k] = float(v)
        fields.pop()
    if kind in SPOKEN:
        if len(fields) < 2:
            raise ValueError(f"cue line {n}: spoken cue needs speaker | bn | en")
        if len(fields) > 3:
            raise ValueError(f"cue line {n}: too many fields (a '|' inside text?)")
        return Cue(kind=kind, speaker=second, bn=fields[0], en=fields[1],
                   direction=fields[2] if len(fields) == 3 else "",
                   dur=opts.get("dur"), pre=opts.get("pre", 0.0),
                   post=opts.get("post", 0.0))
    if len(fields) > 2:
        raise ValueError(f"cue line {n}: too many fields (a '|' inside text?)")
    return Cue(kind=kind, dur=float(second), text=fields[0] if fields else "",
               direction=fields[1] if len(fields) == 2 else "",
               off=opts.get("off", 0.0))


def write_card(scene: FilmScene) -> str:
    head = [f"id: {scene.id}", f"title: {scene.title}"]
    if scene.bn_title:
        head.append(f"bn_title: {scene.bn_title}")
    if scene.place:
        head.append(f"place: {scene.place}")
    head += [f"job: {scene.job.value}", f"why: {scene.why}",
             f"accent: {scene.accent.value}"]
    body = [write_cue(c) for c in scene.cues]
    return "\n".join(head) + "\n\n" + "\n".join(body) + "\n"


def parse_card(text: str) -> FilmScene:
    meta: dict[str, str] = {}
    cues: list[Cue] = []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if s.startswith("@"):
            cues.append(parse_cue(s, n))
            continue
        m = re.match(r"^([A-Za-z_ ]+):\s*(.*)$", s)
        if m and not cues:
            meta[m.group(1).strip().lower()] = m.group(2).strip()
    sid = meta.get("id") or ""
    job = meta.get("job", "HOLD")
    accent = meta.get("accent", "amber")
    return FilmScene(
        id=sid, title=meta.get("title", sid), bn_title=meta.get("bn_title", ""),
        place=meta.get("place", ""),
        job=Job(job) if job in {j.value for j in Job} else Job.HOLD,
        why=meta.get("why", ""),
        accent=Accent(accent) if accent in {a.value for a in Accent} else Accent.AMBER,
        cues=cues)


# ------------------------------------------------------------------ vault IO
def write_story(film: FilmScript) -> str:
    head = [f"title: {film.title}", f"format: {film.format}"]
    if film.logline:
        head.append(f"logline: {film.logline}")
    head.append(f"runtime: {_num(film.duration())}")
    out = "\n".join(head) + "\n\n"
    if film.speakers:
        out += "# Speakers\n\n" + "\n".join(
            f"- {k}: {v}" for k, v in film.speakers.items()) + "\n\n"
    if film.notes:
        out += "# Notes\n\n" + "\n".join(f"- {n}" for n in film.notes) + "\n\n"
    out += "# Scenes\n\n" + "\n".join(
        f"- {s.id} {s.title} ({s.job.value}): {s.why}" for s in film.scenes) + "\n"
    return out


def write_cut(film: FilmScript) -> str:
    return ("# The cut (presentation order — the .md IS the EDL)\n"
            "# lines: <scene-id>   (durations come from the scene's cues)\n\n"
            + "\n".join(s.id for s in film.scenes) + "\n")


def write_vault(film: FilmScript, path: str, source: Optional[str] = None) -> dict[str, str]:
    """Write story.md, one card per scene, cut.md, timeline.json (and a
    copy of the DSL source so the vault is self-contained)."""
    os.makedirs(os.path.join(path, "script"), exist_ok=True)
    os.makedirs(os.path.join(path, "boards"), exist_ok=True)
    os.makedirs(os.path.join(path, "source"), exist_ok=True)
    w = {}
    w["story"] = os.path.join(path, "story.md")
    open(w["story"], "w", encoding="utf-8").write(write_story(film))
    for s in film.scenes:
        p = os.path.join(path, "script", f"{s.id}.md")
        open(p, "w", encoding="utf-8").write(write_card(s))
        w[s.id] = p
    w["cut"] = os.path.join(path, "cut.md")
    open(w["cut"], "w", encoding="utf-8").write(write_cut(film))
    w["timeline"] = os.path.join(path, "timeline.json")
    open(w["timeline"], "w", encoding="utf-8").write(
        json.dumps(film.timeline(), indent=1, ensure_ascii=False))
    if source:
        dst = os.path.join(path, "source", os.path.basename(source))
        open(dst, "w", encoding="utf-8").write(
            open(source, encoding="utf-8").read())
        w["source"] = dst
    return w


def load_film(path: str) -> FilmScript:
    """Vault -> FilmScript (unTimed): story.md meta + cards in cut order."""
    from blagent.story.vault import _front_matter, _read, load_cut
    meta, body = _front_matter(_read(os.path.join(path, "story.md")))
    sdir = os.path.join(path, "script")
    cards = {}
    for fn in sorted(os.listdir(sdir)):
        if fn.endswith(".md"):
            c = parse_card(_read(os.path.join(sdir, fn)))
            cards[c.id] = c
    order = [e["id"] for e in load_cut(os.path.join(path, "cut.md"))]
    order += [sid for sid in cards if sid not in order]
    speakers: dict[str, str] = {}
    notes: list[str] = []
    section = ""
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("#"):
            section = s.lstrip("#").strip().lower()
            continue
        if not s.startswith("- "):
            continue
        if section.startswith("speakers") and ":" in s:
            k, _, v = s[2:].partition(":")
            speakers[k.strip()] = v.strip()
        elif section.startswith("notes"):
            notes.append(s[2:])
    return FilmScript(
        title=meta.get("title", "Untitled Film"),
        format=meta.get("format", "feature"), logline=meta.get("logline", ""),
        speakers=speakers, notes=notes,
        scenes=[cards[sid] for sid in order if sid in cards])
