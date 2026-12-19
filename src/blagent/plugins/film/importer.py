"""import_dsl — the owner's cue DSL (build_v2.py) -> FilmScript.

The DSL file is loaded as a Python module (runpy, never as text), so
editing lines in its SCRIPT section and re-importing is the whole
workflow. Narrative layer (job, why, accent, logline, notes) is NOT in
the DSL: it comes from a meta JSON the writer edits, keyed by scene id.
Nothing film-specific lives in blagent code.
"""
from __future__ import annotations

import json
import os
import runpy
from pathlib import Path
from typing import Any, Optional

from blagent.story import Accent, Job
from .cues import ALIASES, Cue, CueKind, FilmScene, FilmScript

_JOBS = {j.value for j in Job}
_ACCENTS = {a.value for a in Accent}


def load_meta(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def import_dsl(dsl_path: str | Path, meta: Optional[dict[str, Any]] = None
               ) -> FilmScript:
    g = runpy.run_path(str(dsl_path), run_name="blagent_story_import")
    if "cues" not in g:
        raise ValueError(f"{dsl_path}: no 'cues' list — not a cue DSL file")
    cues_in = g["cues"]
    names: dict[str, str] = dict(g.get("NAMES", {}))
    meta = meta or {}
    smeta = meta.get("scenes", {})
    scenes: list[FilmScene] = []
    used: set[str] = set()
    for c in cues_in:
        k = c.get("k")
        if k == "H":
            m = smeta.get(c["sid"], {})
            job = m.get("job", "HOLD")
            accent = m.get("accent", "amber")
            scenes.append(FilmScene(
                id=c["sid"], title=c["en"], bn_title=c["bn"], place=c["place"],
                job=Job(job) if job in _JOBS else Job.HOLD,
                why=m.get("why", ""),
                accent=Accent(accent) if accent in _ACCENTS else Accent.AMBER))
            continue
        if not scenes:
            raise ValueError("first cue must be a heading H(...)")
        scene = scenes[-1]
        if k in ("D", "V", "DEC"):
            spk = c.get("spk") or ("ARKA_DEC" if k == "DEC" else "")
            used.add(spk)
            scene.cues.append(Cue(
                kind=ALIASES[k], speaker=spk, bn=c["bn"], en=c["en"],
                direction=c.get("d", ""), pre=float(c.get("pre", 0.0)),
                post=float(c.get("post", 0.0))))
        elif k in ("A", "X", "R"):
            scene.cues.append(Cue(kind=ALIASES[k], dur=float(c["dur"]),
                                  text=c["text"]))
        elif k == "M":
            scene.cues.append(Cue(kind=CueKind.MUSIC, dur=float(c["dur"]),
                                  text=c["name"], direction=c.get("note", ""),
                                  off=float(c.get("off", 0.0))))
        elif k == "F":
            scene.cues.append(Cue(kind=CueKind.SFX, dur=float(c["dur"]),
                                  text=c["text"], off=float(c.get("off", 0.0))))
        else:
            raise ValueError(f"unknown cue kind {k!r} in {dsl_path}")
    return FilmScript(
        title=meta.get("title", "Untitled Film"),
        format=meta.get("format", "feature"),
        logline=meta.get("logline", ""),
        speakers={k: v for k, v in names.items() if k in used},
        notes=list(meta.get("notes", [])), scenes=scenes)


def import_to_vault(dsl_path: str | Path, vault: str,
                    meta_path: Optional[str | Path] = None) -> dict[str, Any]:
    """DSL (+ meta) -> timed film -> vault files + timeline.json."""
    film = import_dsl(dsl_path, load_meta(meta_path) if meta_path else {})
    measured = os.path.join(vault, "measured.csv")
    film = film.timed(_load_measured(measured))
    from .cues import write_vault
    files = write_vault(film, vault, source=str(dsl_path))
    return {"film": film, "files": files}


def _load_measured(path: str) -> dict[str, float]:
    from .timing import load_measured
    return load_measured(path)
