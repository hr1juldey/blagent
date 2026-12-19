"""Songs and mix — the plan as DATA, rendered for the owner.

songs.json (per film, in the vault) says which song, where, in what
form, diegetic or score, which engine, which bus, how loud, how it
enters and leaves, and why. mix.json (per film, defaults below) says
the buses, the VSE channel map, the silence rule, the order of
rendering. The plugin reads both; the kernel knows nothing of songs.

OWNER LAWS encoded here, verbatim sources:
  "all audio will be rendered in the either in the 3D ray tracing mode
   other than the songs"            -> songs: bus music, no ray trace
  "Silence is scored" (voice rule 4) -> a written silence admits no
                                       music and no dialogue
  "the caching was the blagent's job"-> stems/<cue_id>.wav, measured.csv
Rights: Tagore's compositions (d. 1941) are public domain in India
since 2002; recordings are not. Every song is therefore a GENERATED
rendition (ACE-Step 1.5), never a recording.
"""
from __future__ import annotations

import json
import os
from typing import Any

from .cues import FilmScript, CueKind

DEFAULT_MIX: dict[str, Any] = {
    "fps": 24, "target_lufs": -16, "duck_db": 10,
    "silence_rule": "a written silence admits no music and no dialogue; ambience continues",
    "ray_trace_rule": "NO ray tracing of sound until the rooms are decided (owner, 19 Dec): dialogue and sfx are made dry first, placed and rendered only after the blockout lock",
    "quality": {
        "lufs": -16, "true_peak_dbtp": -1.0,
        "spectrogram": "librosa: every stem and the master checked for an exploding start (the 18 Dec ray-traced render blew up at the start)",
        "intelligibility": "dialogue: the direct path never sits under the reverb; a line stays readable through the room",
        "judge": "never by ear alone: numbers from librosa and the emotion judge, shown to the owner"},
    "buses": [
        {"name": "scenes", "channel": 1, "kind": "color", "color": "accent",
         "channel_name": "PICTURE  shot scenes",
         "reason": "what the camera sees: one scene strip per film scene, the boards are drawn inside it",
         "content": "scene strips by accent until the 3D scene strips exist"},
        {"name": "dialogue", "channel": 2, "kind": "sound", "color": [0.95, 0.72, 0.3],
         "channel_name": "VOICE  lines by speaker",
         "reason": "every spoken line at its cue frame; colour = speaker, pan = where the voice sits; stand-in voices until the owner's are recorded",
         "render": "3d", "gain_db": 0,
         "engine": "voice tier: Parler (caption) / Dhee-Indic-F5 (clones); the loop is judged by emotion2vec",
         "emitters": {
             "ARKA": "at the bed, mouth height, face up (he cannot speak: his lines are V.O. or DECODED)",
             "ARKA_VO": "inner voice: emitter at Arka's own head, distance 0 — the room leaks in, nothing else",
             "ARKA_DEC": "the decoder speaker on the bedside tablet: small speaker, no room of its own, breath between words",
             "CHHOTO": "the tablet speaker ( Construct lines are dry and close: a screen, not a room )",
             "CHHOTO_VO": "same tablet, closer ( his thoughts have no room at all )",
             "MEERA": "standing or sitting where the blockout places her: chair beside the bed, stairwell, corridor",
             "MEERA_REC": "the phone speaker on the car mount ( recorded: band-limited, no room )",
             "SABITRI": "at the bed, beside him",
             "PRITHWISH": "home office / airport lounge / doorway",
             "MAA": "the phone at his ear, held by Sabitri-di",
             "OTHER": "where the blockout places the speaker"}},
        {"name": "music", "channel": 3, "kind": "sound", "color": [0.6, 0.4, 0.9],
         "channel_name": "MUSIC  songs",
         "reason": "the Tagore songs as stems where the script places them; never ray traced; ducked under every line",
         "render": "none", "gain_db": -8, "duck_under": ["dialogue", "replay"],
         "engine": "ACE-Step 1.5 instrumental renditions (songs are exempt from the 3D render: owner law)"},
        {"name": "sfx", "channel": 4, "kind": "sound", "color": [0.4, 0.6, 0.7],
         "channel_name": "SFX  in the room",
         "reason": "ventilator, beeps, the impact, rain: sounds that happen in the space; dry now, rendered in the room after the blockout lock",
         "render": "3d", "gain_db": -4,
         "engine": "Stable Audio 3 medium; emitters at the source",
         "emitters": {
             "ventilator": "the machine at the bed head, 12 breaths a minute, under everything",
             "beep": "the monitor at the bedside",
             "rain": "outside the window, through the glass transmission (GLASS_8BAND), louder when Sabitri-di opens it",
             "phone": "the phone speaker: beep, voicemail, the restored record",
             "impact": "tyres and impact: the car interior, then nothing but rain",
             "click": "the bridge switch at the bed"}},
        {"name": "silence", "channel": 5, "kind": "color", "color": [0.18, 0.18, 0.2],
         "channel_name": "SILENCE  written",
         "reason": "a written silence admits no music and no dialogue: the strip is the rule made visible, so anyone cutting sees where not to put sound",
         "render": "none", "rule": "no music, no dialogue inside"},
        {"name": "subtitles", "channel": 6, "kind": "text", "color": [1, 1, 1],
         "channel_name": "SUBTITLES  bn + en",
         "reason": "for review only, off while boarding; never part of the picture",
         "content": "bn line + en gloss, for review"},
    ],
    "markers": ["scene titles at scene starts", "song titles at music cue starts"],
    "order": ["story lock",
              "voice: every spoken cue -> phrases -> sub-phrases -> emotion vector (provenance: script, asked, or inferred) -> render -> judge (emotion2vec) -> actuate: the closed loop, never prompt and pray",
              "songs: one stem per music cue, no room (songs are exempt)",
              "sfx: one DRY stem per sfx cue",
              "rooms decided: the spaces of the film are fixed (blockout lock) — nothing is ray traced before this",
              "3d: emitters placed in the locked rooms, Steam Audio renders dialogue + sfx",
              "mix: strips at cue frames, ducking by volume keyframes, master to target LUFS",
              "quality gate, measured: spectrogram (librosa) shows no exploding start on any stem or the master; LUFS at target; true peak under the ceiling; dialogue direct path never under the reverb; silence strips hold no music or dialogue"],
}


def _load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def ensure_mix(vault: str) -> dict[str, Any]:
    """mix.json for the vault; keys the defaults gained later (a channel's
    name and reason) are merged in, the film's own values are kept."""
    p = os.path.join(vault, "mix.json")
    m = _load_json(p, None)
    if m is None:
        m = {}
    changed = m == {}
    for k, v in DEFAULT_MIX.items():
        if k not in m:
            m[k] = v
            changed = True
    by_name = {b["name"]: b for b in m.get("buses", [])}
    for d in DEFAULT_MIX["buses"]:
        b = by_name.get(d["name"])
        if b is None:
            continue
        for k, v in d.items():
            if k not in b:
                b[k] = v
                changed = True
    if changed:
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(m, fh, indent=1, ensure_ascii=False)
    return m


def load_songs(vault: str) -> dict[str, Any]:
    p = os.path.join(vault, "songs.json")
    s = _load_json(p, None)
    return s or {"songs": [], "candidates_not_placed": []}


def _find(film: FilmScript, scene: str, title: str):
    for s in film.scenes:
        if s.id != scene:
            continue
        for c in s.cues:
            if c.kind == CueKind.MUSIC and title.lower() in c.text.lower():
                return c
    return None


def placement(film: FilmScript, songs: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per music cue (placed, with its song data) plus the
    proposals (songs with no cue yet) and the unmatched cues."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for s in film.scenes:
        for c in s.cues:
            if c.kind != CueKind.MUSIC:
                continue
            data = next((x for x in songs.get("songs", [])
                         if x["scene"] == s.id and x["title"].lower() in c.text.lower()), None)
            rows.append({"cue": c, "scene": s.id, "song": data})
            if data:
                seen.add(f"{s.id}:{data['title']}")
    for x in songs.get("songs", []):
        if f"{x['scene']}:{x['title']}" not in seen:
            rows.append({"cue": None, "scene": x["scene"], "song": x})
    return rows


def effective_span(film: FilmScript, cue, song: dict[str, Any] | None) -> tuple[float, float]:
    """A 'hard cut' song ends at the next sfx in its scene (the impact)."""
    t0, t1 = cue.t0, cue.t1
    if song and "hard" in str(song.get("cut", "")).lower():
        for s in film.scenes:
            if s.id != cue.scene:
                continue
            for c in s.cues:
                if c.kind == CueKind.SFX and c.t0 >= t0 and c.t0 <= t1:
                    t1 = c.t0
    return t0, t1


def tc(t: float) -> str:
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


def write_plan(vault: str, film: FilmScript) -> str:
    songs = load_songs(vault)
    mix = ensure_mix(vault)
    L: list[str] = []
    L.append(f"# {film.title} — songs and mix plan\n")
    L.append("Compiled from the cue DSL, songs.json and mix.json in this vault. "
             "Edit those, not this file.\n")
    L.append("## Law\n")
    L.append("- All audio renders through the 3D ray-traced scene, except songs (owner). "
             "Songs sit on the music bus with no room.")
    L.append("- Silence is scored: a written silence admits no music and no dialogue; ambience continues.")
    L.append("- Rights: Tagore's compositions (d. 1941) are public domain in India since 2002; recordings are not. "
             "Every song is a generated rendition (ACE-Step 1.5), never a recording.")
    L.append("- Word times are estimates until audio exists; measured.csv overrides cue by cue.")
    L.append(f"- {mix.get('ray_trace_rule', '')}\n")
    spoken = film.spoken()
    with_dir = [c for c in spoken if c.direction]
    L.append("## Prosody and emotion (the voice contract)\n")
    L.append(f"- Every spoken line is compiled to phrases and sub-phrases, each with a DYNAMIC emotion vector "
             f"(valence, arousal, dominance, intensity), rendered, judged by emotion2vec, and actuated until the "
             f"judge accepts: a closed loop, never prompt and pray.")
    L.append(f"- {len(with_dir)} of {len(spoken)} lines carry a written direction (provenance: script). "
             f"The other {len(spoken) - len(with_dir)} are asked from the owner or inferred by the compiler, "
             f"and every one is labelled by provenance; nothing is silently guessed.")
    L.append("- Breath is the tell: Arka's lines carry breath, Chhoto's never do; the decoded voice is slow with breath. "
             "The breath rule is a knob on the loop, not a hope.\n")
    L.append("## Sequence (chronological)\n")
    L.append("| t | scene | cue | what | form | diegetic | engine | bus | gain | in / out | rule |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    rows = placement(film, songs)
    rows.sort(key=lambda r: (r["cue"].t0 if r["cue"] else 1e9, r["scene"]))
    for r in rows:
        c, x = r["cue"], r["song"]
        if c is None:
            L.append(f"| proposed | {r['scene']} | — | **{x['title']}** ({x.get('year')}, {x.get('raga')}) | "
                     f"{x.get('form')} | score | {x.get('engine')} | {x.get('bus')} | {x.get('gain_db')} dB | "
                     f"{x.get('fade_in_s')}s in | not in the DSL: {x.get('anchor')} | {x.get('why')} |")
            continue
        t0, t1 = effective_span(film, c, x)
        if x is None:
            L.append(f"| {tc(c.t0)}–{tc(c.t1)} | {c.scene} | {c.id} | {c.text} | | | | music | | "
                     f"{c.direction} | **UNPLACED: no song data in songs.json** |")
            continue
        notes = []
        if t1 < c.t1 - 1e-6:
            notes.append(f"cut at {tc(t1)} ({x.get('cut')})")
        if x.get("duck_under"):
            notes.append("duck under " + ", ".join(x["duck_under"]))
        if x.get("ends"):
            notes.append("ends " + x["ends"])
        L.append(f"| {tc(t0)}–{tc(t1)} | {c.scene} | {c.id} | **{x['title']}** ({x.get('year')}, {x.get('raga')}) | "
                 f"{x.get('form')} | {'diegetic' if x.get('diegetic') else 'score'} | {x.get('engine')} | "
                 f"{x.get('bus')} | {x.get('gain_db')} dB | {x.get('fade_in_s')}s / {x.get('fade_out_s')}s | "
                 f"{'; '.join(notes + [x.get('why', '')])} |")
    L.append("\n## Candidates not placed\n")
    for x in songs.get("candidates_not_placed", []):
        L.append(f"- **{x['title']}** ({x.get('year')}, {x.get('raga')}): {x.get('form')} — {x.get('where')}. {x.get('note')}")
    L.append("\n## Channels: what each one holds and why it exists\n")
    L.append("Every channel is named in Blender's sequencer (owner, 19 Dec: no 'channel 1 2 3 4').\n")
    for b in mix["buses"]:
        L.append(f"{b['channel']}. **{b.get('channel_name', b['name'])}** ({b['kind']}): {b.get('reason', b.get('content', ''))}"
                 f" Strip type {b['kind']}, render {b.get('render', '—')}, gain {b.get('gain_db', 0)} dB.\n")
    L.append("\nMarkers: " + "; ".join(mix["markers"]) + ".\n")
    for b in mix["buses"]:
        if b.get("engine"):
            L.append(f"**{b['name']} engine**: {b['engine']}")
        if b.get("emitters"):
            L.append(f"**{b['name']} emitters**:")
            for k, v in b["emitters"].items():
                L.append(f"- {k}: {v}")
    L.append("\n## Order of rendering\n")
    for i, step in enumerate(mix["order"], 1):
        L.append(f"{i}. {step}")
    L.append(f"\nMaster: {mix['target_lufs']} LUFS. Ducking: −{mix['duck_db']} dB by volume keyframes on the music strip "
             "while a dialogue or replay strip is live.")
    q = mix.get("quality", {})
    L.append("\n## Quality gate (measured, never by ear alone)\n")
    L.append(f"- Loudness: {q.get('lufs', mix['target_lufs'])} LUFS integrated; true peak under {q.get('true_peak_dbtp')} dBTP.")
    L.append(f"- Spectrogram: {q.get('spectrogram')}")
    L.append(f"- Intelligibility: {q.get('intelligibility')}")
    L.append(f"- Judging: {q.get('judge')}")
    L.append("\n## Silence strips (channel 5)\n")
    for s in film.scenes:
        for c in s.cues:
            if c.kind == CueKind.SILENCE:
                L.append(f"- {tc(c.t0)}–{tc(c.t1)} {c.id}: {c.text}")
    text = "\n".join(L) + "\n"
    with open(os.path.join(vault, "MIX_PLAN.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return text
