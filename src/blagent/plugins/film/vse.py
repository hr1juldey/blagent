"""Film EDL -> Blender, by the mix plan (mix.json), never by code.

Two shapes, one EDL:

storyboard (the Storyboarding template): a shot scene per film scene
(board camera + Grease Pencil stroke, ready to draw), held in the Edit
scene's sequencer as SCENE strips = the cut; the timing strips (dialogue,
music, sfx, silence) sit above so boards are cut against the lines and
songs. A shot scene that already exists is kept as it is: its boards are
the owner's. Re-syncing re-cuts the Edit, never the drawings.

vse (the Video Editing template): flat colour strips on the channel map,
becoming sound strips as stems/<cue_id>.wav land.

Channel map, colours, gain and ducking all come from mix.json; song
titles from songs.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from blagent.engine.lanes import SyncBridgeClient
from .cues import CueKind, FilmScript
from .plan import DEFAULT_MIX, effective_span, ensure_mix, load_songs

ACCENT = {"amber": [0.9, 0.66, 0.2], "coral": [0.88, 0.4, 0.31],
          "green": [0.35, 0.79, 0.54]}

# the Storyboarding template's own shot setup, measured from its startup.blend
BOARD_CAMERA = {"location": [0.0, -12.0, 0.0], "target": [0.0, 0.0, 0.0], "focal_mm": 50.0}
EDIT_SCENE = "Edit"


def _speaker_color(spk: str, mix: dict[str, Any]) -> list[float]:
    pal = {"ARKA": [0.95, 0.72, 0.3], "CHHOTO": [0.3, 0.75, 0.85],
           "MEERA": [0.9, 0.45, 0.5], "SABITRI": [0.6, 0.8, 0.45],
           "PRITHWISH": [0.7, 0.6, 0.9]}
    for k, v in pal.items():
        if (spk or "").startswith(k):
            return v
    return mix["buses"][1]["color"]


class _Plan:
    """mix.json + songs.json read once, shared by both shapes."""

    def __init__(self, vault: str | None):
        self.mix = ensure_mix(vault) if vault else DEFAULT_MIX
        self.songs = load_songs(vault) if vault else {"songs": []}
        self.fps = int(self.mix["fps"])
        self.bus = {b["name"]: b for b in self.mix["buses"]}
        self.stems = os.path.join(vault, "stems") if vault else ""
        # the stand-in render (blvoice, labelled): used until the owner's
        # voice exists for the line; a strip from it is NAMED stand-in
        self.standin = os.path.join(vault, "stems", "standin") if vault else ""
        cast_p = os.path.join(vault, "cast.json") if vault else ""
        self.cast = json.loads(Path(cast_p).read_text(encoding="utf-8")) \
            if cast_p and os.path.isfile(cast_p) else {}
        self.ops: list[dict[str, Any]] = []
        self.counts: dict[str, int] = {}

    def pan(self, speaker: str | None) -> float:
        sp = self.cast.get("speakers", {}).get(speaker or "")
        return float(sp.get("pan", self.cast.get("spatial", {}).get("default_pan", 0.0))) if sp else 0.0

    def name_channels(self, scene: str) -> None:
        """Every channel names what it holds and why it exists (owner)."""
        for b in self.mix["buses"]:
            if b.get("channel_name"):
                self.ops.append({"op": "vse.channel_name", "args": {
                    "scene": scene, "channel": b["channel"], "name": b["channel_name"],
                    "mute": True if b["name"] == "subtitles" else None}})

    def frames(self, t: float) -> int:
        return int(round((t - self.origin) * self.fps)) + (1 if self.origin else 0)

    @property
    def origin(self) -> float:
        """0 for the Edit (film time); a shot scene's t0 while its own strips
        are written, so its frames start at 1 (the scene strip plays 1..n)."""
        return getattr(self, "_origin", 0.0)

    @origin.setter
    def origin(self, v: float) -> None:
        self._origin = float(v)

    def strip(self, scene: str, name: str, ch: int, t0: float, t1: float,
              color: list[float], stem: str | None, pan: float = 0.0, gain_db: float = 0.0) -> None:
        f0, f1 = self.frames(t0), self.frames(t1)
        final = stem
        standin = os.path.join(self.standin, os.path.basename(stem)) if (stem and self.standin) else None
        if final and os.path.isfile(final):
            self.ops.append({"op": "vse.add_sound_strip", "args": {
                "scene": scene, "path": final, "name": name, "channel": ch,
                "frame_start": f0, "pan": pan, "volume_db": gain_db}})
            self.counts["sound"] = self.counts.get("sound", 0) + 1
        elif standin and os.path.isfile(standin):
            self.ops.append({"op": "vse.add_sound_strip", "args": {
                "scene": scene, "path": standin, "name": f"stand-in {name}", "channel": ch,
                "frame_start": f0, "pan": pan, "volume_db": gain_db}})
            self.counts["standin"] = self.counts.get("standin", 0) + 1
        else:
            self.ops.append({"op": "vse.add_color_strip", "args": {
                "scene": scene, "name": name, "channel": ch, "frame_start": f0,
                "frame_end": max(f0 + 1, f1), "color": color}})
            self.counts["color"] = self.counts.get("color", 0) + 1

    def marker(self, scene: str, name: str, frame: int) -> None:
        self.ops.append({"op": "vse.add_marker", "args": {"scene": scene, "name": name, "frame": frame}})

    def stem(self, cue_id: str) -> str | None:
        return os.path.join(self.stems, f"{cue_id}.wav") if self.stems else None

    def timing(self, film: FilmScript, scene: str, subtitles: bool, markers: bool,
               scene_strips: bool = False, known: dict | None = None,
               scene_only: FilmScene | None = None, picture_row: bool = True) -> None:
        """Everything above the scene row: lines, music, sfx, silence, replay.
        scene_strips=True also makes channel 1 SCENE strips of shot scenes.
        scene_only= writes one film scene's cues (a shot scene's own copy of
        the sound, so play has audio there too); picture_row=False leaves
        channel 1 empty so the shot's camera view shows through."""
        sub = self.bus.get("subtitles", {})
        for s in film.scenes:
            if scene_only is not None and s is not scene_only:
                continue
            if not scene_strips and picture_row:
                self.strip(scene, f"{s.id} {s.title}", self.bus["scenes"]["channel"],
                           s.t0(), s.t1(), ACCENT[s.accent.value], None)
            if markers:
                self.marker(scene, f"{s.id} {s.title}", self.frames(s.t0()))
            for c in s.cues:
                if c.is_spoken():
                    who = film.speakers.get(c.speaker or "", c.speaker or "")
                    self.strip(scene, f"{c.id} {who}", self.bus["dialogue"]["channel"],
                               c.t0, c.t1 - c.post, _speaker_color(c.speaker or "", self.mix),
                               self.stem(c.id), pan=self.pan(c.speaker),
                               gain_db=self.bus["dialogue"].get("gain_db", 0.0))
                    if subtitles and sub.get("kind") == "text":
                        f0 = self.frames(c.t0)
                        self.ops.append({"op": "vse.add_text_strip", "args": {
                            "scene": scene, "name": f"{c.id} sub", "channel": sub["channel"],
                            "frame_start": f0, "frame_end": max(f0 + 1, self.frames(c.t1 - c.post)),
                            "font_size": 26, "color": sub.get("color", [1, 1, 1]), "location": [0, 40],
                            "text": f"{who}\n{c.bn}\n{c.en}"}})
                        self.counts["text"] = self.counts.get("text", 0) + 1
                elif c.kind == CueKind.MUSIC:
                    song = next((x for x in self.songs.get("songs", [])
                                 if x["scene"] == s.id and x["title"].lower() in c.text.lower()), None)
                    t0, t1 = effective_span(film, c, song)
                    name = f"{c.id} ♪ {song['title']}" if song else f"{c.id} ♪ {c.text[:40]}"
                    self.strip(scene, name, self.bus["music"]["channel"], t0, t1,
                               self.bus["music"]["color"], self.stem(c.id),
                               gain_db=self.bus["music"].get("gain_db", 0.0))
                    if markers and song:
                        self.marker(scene, f"♪ {song['title']}", self.frames(t0))
                elif c.kind == CueKind.SFX:
                    self.strip(scene, f"{c.id} sfx {c.text[:40]}", self.bus["sfx"]["channel"],
                               c.t0, c.t1, self.bus["sfx"]["color"], self.stem(c.id),
                               gain_db=self.bus["sfx"].get("gain_db", 0.0))
                elif c.kind == CueKind.SILENCE:
                    self.strip(scene, f"{c.id} silence", self.bus["silence"]["channel"],
                               c.t0, c.t1, self.bus["silence"]["color"], None)
                elif c.kind == CueKind.REPLAY:
                    self.strip(scene, f"{c.id} replay", self.bus["dialogue"]["channel"], c.t0, c.t1,
                               _speaker_color("MEERA_REC", self.mix), self.stem(c.id),
                               pan=self.pan("MEERA_REC"), gain_db=self.bus["dialogue"].get("gain_db", 0.0))


def build_ops(film: FilmScript, vault: str | None, scene: str = "Timeline",
              subtitles: bool = True, markers: bool = True) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The flat VSE shape (Video Editing template)."""
    p = _Plan(vault)
    p.ops.append({"op": "vse.clear", "args": {"scene": scene}})
    p.name_channels(scene)
    p.timing(film, scene, subtitles, markers)
    p.ops.append({"op": "vse.state", "args": {"scene": scene}})
    return p.ops, p.counts


def scene_cuts(film: FilmScript) -> dict[str, float]:
    """Where each scene's picture ends: the next scene's first frame, or
    the film's end. Measured re-timing made P's song outlast P by 0.3 s
    into S1; the cut is still the cut (the song carries over on its row)."""
    cuts = {}
    scenes = film.scenes
    for i, s in enumerate(scenes):
        nxt = scenes[i + 1].t0() if i + 1 < len(scenes) else s.t1()
        cuts[s.id] = max(s.t0() + 0.5, min(s.t1(), nxt))
    return cuts


def build_storyboard_ops(film: FilmScript, vault: str | None, edit_scene: str = EDIT_SCENE,
                         known: dict[str, Any] | None = None, subtitles: bool = False,
                         markers: bool = True, save: bool = True) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The Storyboarding template's shape. `known` holds scene.info replies
    for the shot scenes that already exist (kept untouched otherwise)."""
    known = known or {}
    p = _Plan(vault)
    from .boards import beats, board_ops
    colors = {sp: _speaker_color(sp, p.mix) for sp in
              {c.speaker for s in film.scenes for c in s.cues if c.is_spoken() and c.speaker}}
    p.ops.append({"op": "vse.clear", "args": {"scene": edit_scene}})
    p.name_channels(edit_scene)
    for s in film.scenes:
        shot = s.id
        info = known.get(shot)
        if info is None:
            p.ops.append({"op": "scene.ensure", "args": {"name": shot, "activate": True}})
            p.counts["shot_scenes"] = p.counts.get("shot_scenes", 0) + 1
        if info is None or not info.get("camera"):
            p.ops.append({"op": "camera.add", "args": {
                "name": f"Camera.{shot}", "scene": shot, **BOARD_CAMERA}})
        if info is None or not info.get("grease_pencil"):
            p.ops.append({"op": "object.add_grease_pencil",
                          "args": {"scene": shot, "name": f"Stroke.{shot}"}})
        # the shot scene is as long as the scene it boards, and a scene ENDS
        # where the next scene's picture starts (a song may carry over the
        # cut on its own channel; two scene strips may never overlap: the
        # bridge pushes an overlapping strip down onto the voice row)
        cut = scene_cuts(film)[s.id]
        p.ops.append({"op": "scene.range", "args": {
            "scene": shot, "frame_start": 1, "frame_end": max(2, p.frames(cut - s.t0())),
            "fps": p.fps}})
        # one Grease Pencil board per action beat, drawn into the shot's own
        # stroke object at its frame (the owner draws over these by hand)
        p.ops += board_ops(s, colors, p.fps)
        # and the shot scene carries ITS OWN copy of the sound (frames 1..n):
        # the sequencer follows the window's scene in 5.3, so a shot that is
        # active must still play its lines (the Edit alone left it silent)
        p.ops.append({"op": "vse.clear", "args": {"scene": shot}})
        p.name_channels(shot)
        p.origin = s.t0()
        p.timing(film, shot, False, False, scene_only=s, picture_row=False)
        p.origin = 0.0
        p.counts["shot_sound_copies"] = p.counts.get("shot_sound_copies", 0) + 1
        p.counts["boards"] = p.counts.get("boards", 0) + len(beats(s))
        # and in the Edit it IS a scene strip: the cut
        p.ops.append({"op": "vse.add_scene_strip", "args": {
            "scene": edit_scene, "source": shot, "name": f"{s.id} {s.title}",
            "channel": p.bus["scenes"]["channel"], "frame_start": p.frames(s.t0()),
            "frame_end": max(p.frames(s.t0()) + 1, p.frames(cut))}})
        p.counts["scene_strips"] = p.counts.get("scene_strips", 0) + 1
    p.timing(film, edit_scene, subtitles, markers, scene_strips=True)
    p.ops.append({"op": "ui.scene", "args": {"scene": edit_scene}})
    p.ops.append({"op": "vse.state", "args": {"scene": edit_scene}})
    if save and vault:
        # the film's storyboard file: open it directly, no bridge needed to look
        p.ops.append({"op": "file.save_as", "args": {"path": os.path.join(vault, "storyboard.blend")}})
    return p.ops, p.counts


def sync(film: FilmScript, port: int = 9841, scene: str | None = None, vault: str | None = None,
         show: bool = True, mode: str = "storyboard", subtitles: bool | None = None,
         save: bool = True) -> dict[str, Any]:
    """mode 'storyboard' (default, the Storyboarding template) or 'vse'."""
    client = SyncBridgeClient(port=port, session="film-sync")
    try:
        if mode == "storyboard":
            edit = scene or EDIT_SCENE
            reads = [{"op": "scene.info", "args": {"scene": s.id}} for s in film.scenes]
            r = client.request("act", {"intent": "which shot scenes already exist (never duplicate boards)",
                                       "ops": reads, "gates": []})
            known = {}
            for s, o in zip(film.scenes, (r.get("result") or {}).get("ops", [])):
                if o.get("ok") and not (o.get("result") or o).get("missing"):
                    known[s.id] = o.get("result") or o
            ops, counts = build_storyboard_ops(film, vault, edit, known,
                                               subtitles=True if subtitles is None else subtitles,
                                               save=save)
            scene = edit
        else:
            scene = scene or "Timeline"
            ops, counts = build_ops(film, vault, scene, subtitles=True if subtitles is None else subtitles)
        reply = client.request("act", {"intent": f"film EDL -> {mode} (mix.json channel map)",
                                       "ops": ops, "gates": []})
        shown = None
        if show:
            shown = client.request("act", {"intent": "put the sequencer on screen, whole cut framed",
                                           "ops": [{"op": "ui.editor", "args": {"type": "SEQUENCE_EDITOR"}},
                                                   {"op": "ui.view_all", "args": {"type": "SEQUENCE_EDITOR"}}],
                                           "gates": []})
    finally:
        client.close()
    return {"ops": len(ops), "counts": counts, "reply": reply, "shown": shown}
