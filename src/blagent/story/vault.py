"""The vault — a free, better StudioBinder as plain markdown.

The owner's ruling (18 Dec 2026): storyboarding and NON-LINEAR story
telling and editing, "a studiobinder of sorts but free and better",
one-click, open source, no packaging — the vault IS the format; any
editor (Logseq default, Obsidian, vim) is just a lens. MCP servers
(mdvault & co) speak markdown vaults directly — zero dev from us.

LAYOUT (created by init_vault):
    story.md      the whole story first: title, format, logline, acts
    script/*.md   scene cards: front-matter (id, title, job, why,
                  accent, voice with | beats) + body (action)
    boards/       mood boards + shot cards (image refs + notes)
    cut.md        THE EDIT LIST: scene ids in PRESENTATION order with
                  optional retimes ("S3 8s"). Story order and cut
                  order are decoupled — move one line, the timeline
                  re-cuts itself. The .md IS the EDL.
    timeline.json COMPILED (never hand-edited): the exchange spec

Baking law (owner): everything compiles down to the one format the
reference HTML showed — t0/t1, job, why, accent, beats, render(t).
Agents never read the script wholesale: index() once, query() many
(no token burn).
"""
from __future__ import annotations

import os
import re
import time
from typing import Any, Optional

from . import (Accent, CameraMove, Construct, Job, Scene, Storyboard,  # noqa: F401
               Voice)

VAULT_FILES = ("story.md", "cut.md", "timeline.json")
_JOBS = {j.value for j in Job}
_ACCENTS = {a.value for a in Accent}


def init_vault(path: str, title: str = "Untitled Film",
               format_s: int = 60) -> str:
    """Create the vault layout (idempotent). One click = one folder."""
    os.makedirs(os.path.join(path, "script"), exist_ok=True)
    os.makedirs(os.path.join(path, "boards"), exist_ok=True)
    story = os.path.join(path, "story.md")
    if not os.path.exists(story):
        _write(story, f"title: {title}\nformat: {format_s}\n"
                      f"logline: one line, the whole film\n\n"
                      f"# Acts\n\n- Act I:\n- Act II:\n- Act III:\n")
    cut = os.path.join(path, "cut.md")
    if not os.path.exists(cut):
        _write(cut, "# The cut (presentation order — the .md IS the EDL)\n\n"
                    "# lines: <scene-id> [duration]   e.g.  S3 8s\n")
    return path


def _write(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _read(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _front_matter(text: str) -> tuple[dict[str, str], str]:
    """Flat 'key: value' header lines at the top of a scene card."""
    meta: dict[str, str] = {}
    body: list[str] = []
    in_meta = True
    for line in text.splitlines():
        if in_meta and re.match(r"^[A-Za-z_ ]+:\s*", line):
            k, _, v = line.partition(":")
            meta[k.strip().lower()] = v.strip()
        else:
            if line.strip() or meta:
                in_meta = False
            body.append(line)
    return meta, "\n".join(body).strip()


def load_scene_card(path: str) -> dict[str, Any]:
    meta, body = _front_matter(_read(path))
    sid = meta.get("id") or os.path.splitext(os.path.basename(path))[0]
    voice = meta.get("voice") or ""
    words = len((body + " " + voice).split())
    return {"id": sid, "title": meta.get("title", sid),
            "job": meta.get("job", "HOLD"), "why": meta.get("why", ""),
            "accent": meta.get("accent", "amber"), "voice": voice,
            "v0": meta.get("v0"), "v1": meta.get("v1"),
            "camera": None, "body": body, "n_words": words,
            "file": os.path.basename(path)}


def load_cut(path: str) -> list[dict[str, Any]]:
    """The EDL: scene ids in presentation order, optional duration."""
    out: list[dict[str, Any]] = []
    for line in _read(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([A-Za-z0-9_]+)(?:\s+([0-9.]+)\s*s?)?", line)
        if not m:
            continue
        out.append({"id": m.group(1),
                    "duration": float(m.group(2)) if m.group(2) else None})
    return out


def load_vault(path: str) -> dict[str, Any]:
    meta, story_body = _front_matter(
        _read(os.path.join(path, "story.md")))
    cards = {}
    sdir = os.path.join(path, "script")
    if os.path.isdir(sdir):
        for fn in sorted(os.listdir(sdir)):
            if fn.endswith(".md"):
                card = load_scene_card(os.path.join(sdir, fn))
                cards[card["id"]] = card
    cut = load_cut(os.path.join(path, "cut.md"))
    fmt = meta.get("format", "60")
    return {"title": meta.get("title", "Untitled Film"),
            "format": int(fmt) if fmt.isdigit() else fmt,
            "logline": meta.get("logline", ""),
            "story": story_body, "cards": cards, "cut": cut}


def compile_vault(path: str) -> Storyboard:
    """Vault -> the exchange spec. t0/t1 follow the CUT (presentation)
    order, NOT the script order — non-linear by construction. Scenes
    missing from the cut are appended after (flagged by check())."""
    v = load_vault(path)
    if not isinstance(v["format"], int):
        # another vault format: a plugin owns its compiler (extensions.py)
        from ..extensions import REGISTRY
        compiler = REGISTRY["formats"].get(v["format"], {}).get("compiler")
        if compiler is None:
            raise ValueError(
                f"'{v['title']}' is a '{v['format']}' vault and no plugin "
                f"registered a compiler for it")
        return compiler(path)
    t = 0.0
    scenes: list[Scene] = []
    for entry in v["cut"]:
        card = v["cards"].get(entry["id"])
        if card is None:
            continue
        dur = entry["duration"] or _default_duration(card)
        camera = None
        if card["v0"] is not None and card["v1"] is not None:
            camera = CameraMove(v0=float(card["v0"]), v1=float(card["v1"]))
        voice = Voice(text=card["voice"]) if card["voice"] else None
        scenes.append(Scene(
            id=card["id"], t0=t, t1=t + dur, title=card["title"],
            job=Job(card["job"]) if card["job"] in _JOBS else Job.HOLD,
            accent=Accent(card["accent"]) if card["accent"] in _ACCENTS
            else Accent.AMBER,
            why=card["why"], camera=camera, voice=voice))
        t += dur
    for sid, card in v["cards"].items():  # uncut scenes: appended
        if any(e["id"] == sid for e in v["cut"]):
            continue
        dur = _default_duration(card)
        voice = Voice(text=card["voice"]) if card["voice"] else None
        scenes.append(Scene(id=sid, t0=t, t1=t + dur, title=card["title"],
                            job=Job.HOLD,
                            voice=voice, why=card["why"]))
        t += dur
    return Storyboard(title=v["title"], format_s=v["format"], scenes=scenes)


def _default_duration(card: dict[str, Any]) -> float:
    """No duration given: estimate from word count (2.4 wps) with a
    floor of 2s — a first guess the cut list is free to override."""
    return max(2.0, round(card["n_words"] / 2.4, 1))


def write_outputs(path: str, sb: Storyboard) -> dict[str, str]:
    """timeline.json + the exchange HTML animatic into the vault."""
    import json
    from .html import render
    tj = os.path.join(path, "timeline.json")
    _write(tj, json.dumps(sb.model_dump(), indent=1, sort_keys=True))
    ah = os.path.join(path, "animatic.html")
    _write(ah, render(sb))
    return {"timeline": tj, "html": ah}


def index_vault(path: str) -> dict[str, Any]:
    """One-time index for cheap queries: agents grep THIS, not the
    script (owner: no token burn searching the script)."""
    v = load_vault(path)
    entries = []
    for sid, card in v["cards"].items():
        entries.append({"id": sid, "title": card["title"],
                        "job": card["job"], "n_words": card["n_words"],
                        "file": card["file"],
                        "voice_words": card["voice"].split()[:12]})
    return {"title": v["title"], "n_scenes": len(entries),
            "entries": entries}


def query(path: str, text: str) -> list[dict[str, Any]]:
    """Fragment search over the index + scene bodies: returns scene ids
    and matching lines only — never the whole script."""
    hits = []
    needle = text.lower()
    v = load_vault(path)
    for sid, card in v["cards"].items():
        lines = [ln.strip() for ln in card["body"].splitlines()
                 if needle in ln.lower()]
        if needle in (card["title"] + " " + card["voice"]).lower():
            lines.insert(0, f"[{card['title']}]")
        if lines:
            hits.append({"id": sid, "title": card["title"],
                         "lines": lines[:4]})
    return hits


def vault_fingerprint(path: str) -> str:
    """Cheap change detection for the watcher: content hash of every
    .md file (mtime alone can lie within the same second)."""
    import hashlib
    h = hashlib.md5()
    for root, _, files in os.walk(path):
        for fn in sorted(files):
            if fn.endswith(".md"):
                p = os.path.join(root, fn)
                h.update(fn.encode())
                with open(p, "rb") as fh:
                    h.update(fh.read())
    return h.hexdigest()


class VaultWatcher:
    """Polls the vault's markdown mtimes; on change, recompiles and
    re-cuts the VSE through the frozen bridge (clear + re-add). The
    owner writes undisturbed; the timeline follows behind."""

    def __init__(self, path: str, port: Optional[int] = 9841,
                 timeline_scene: str = "Scene"):
        self.path = path
        self.port = port
        self.timeline_scene = timeline_scene
        self._fp = vault_fingerprint(path)
        self.last_spec: Optional[Storyboard] = None

    def poll(self) -> bool:
        """One poll tick: True if a recompile happened."""
        fp = vault_fingerprint(self.path)
        if fp == self._fp:
            return False
        self._fp = fp
        self.recompile()
        return True

    def recompile(self):
        sb = compile_vault(self.path)
        # a registered format owns its outputs and sync (extensions.py);
        # otherwise this kernel's sketch path applies
        from ..extensions import REGISTRY
        fmt = REGISTRY["formats"].get(load_vault(self.path)["format"], {})
        (fmt.get("outputs") or write_outputs)(self.path, sb)
        self.last_spec = sb
        if self.port is not None:
            sync = fmt.get("sync")
            if sync is not None:
                sync(sb, port=self.port)
            else:
                self._sync_vse(sb)
        return sb

    def _sync_vse(self, sb: Storyboard) -> None:
        from ..engine.lanes import SyncBridgeClient
        client = SyncBridgeClient(port=self.port, session="vault-sync")
        try:
            ops: list[dict[str, Any]] = [
                {"op": "vse.clear", "args": {"scene": self.timeline_scene}}]
            for s in sb.scenes:
                f0, f1 = int(s.t0 * 24), int(s.t1 * 24)
                ops.append({"op": "vse.add_color_strip", "args": {
                    "scene": self.timeline_scene, "name": s.id,
                    "channel": 1, "frame_start": f0, "frame_end": f1,
                    "color": {"amber": [0.9, 0.66, 0.2],
                              "coral": [0.88, 0.4, 0.31],
                              "green": [0.35, 0.79, 0.54],
                              "grey": [0.4, 0.4, 0.4]}[s.accent.value]}})
            ops.append({"op": "vse.state", "args": {
                "scene": self.timeline_scene}})
            client.request("act", {"intent": "vault re-cut", "ops": ops,
                                   "gates": []})
        finally:
            client.close()

    def watch(self, interval: float = 0.5, stop_after: float = 0.0) -> int:
        """Blocking loop (the demo/REPL entry). Returns recompile count."""
        t0 = time.time()
        n = 0
        while True:
            if self.poll():
                n += 1
                print(f"[vault] recompiled #{n}")
            if stop_after and time.time() - t0 > stop_after:
                return n
            time.sleep(interval)
