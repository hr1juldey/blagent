"""The voice stage of the film plugin: lines -> captions -> stems.

The contract (dynamic emotion vectors, knobs, the loop, provenance) is
the kernel's (blagent.voice.contract) and is not edited here. This module
compiles each spoken cue into ONE render job for the caption tier:

  speaker (cast.json: stand-in voice, base vector, base knobs, pan)
  + the written direction (an explicit acting table, provenance script)
  or the speaker's base (provenance inferred, listed for the owner)
  -> EmotionVector + ProsodyKnobs -> a Parler caption.

The engine lives in blvoice (external project, own venv): render_lines.py
renders the job on the GPU and returns measured durations, which become
measured.csv and re-time the film. Nothing here renders audio itself.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from blagent.voice.contract import EmotionVector, ProsodyKnobs
from .cues import CueKind, FilmScript
from . import performance as perf

BLVOICE = os.path.expanduser("~/Documents/code/blvoice")

# The acting vocabulary: the writer's direction -> vector deltas
# [valence, arousal, dominance, intensity], knob deltas [rate, pitch,
# expressivity, closeness], a caption flavour. Written from the film's
# own 39 directions; a new direction falls back to KEYWORDS and is listed.
DIRECTION_SPECS: dict[str, dict[str, Any]] = {
    "dry, exact, amused at himself": {"v": [0.3, -0.1, 0, 0], "k": [-0.05, 0, -0.1, 0], "flavour": "with a dry smile"},
    "the only line where he does not sound amused": {"v": [-0.4, -0.3, 0, 0], "k": [0, 0, -0.15, 0], "flavour": "flat, not amused"},
    "bright, quick, no breath before the first word": {"v": [0.5, 0.5, 0, 0], "k": [0.3, 0.2, 0, 0], "flavour": "bright and quick"},
    "she switches to english for the screen, always": {"v": [0, 0, 0.2, 0], "k": [0.05, 0, -0.1, 0], "flavour": "clearly, for a screen"},
    "to nobody, wiping his hand": {"v": [-0.1, -0.3, 0, 0], "k": [0, 0, 0, -0.2], "flavour": "to nobody in particular"},
    "carefully, too carefully": {"v": [0, -0.2, 0, 0], "k": [-0.3, 0, -0.1, 0], "flavour": "carefully, too carefully"},
    "younger, warmer, unguarded: the best he ever sounded": {"v": [0.6, 0.2, 0.2, 0], "k": [0, 0.1, 0.15, 0], "flavour": "younger, warmer, unguarded"},
    "enters mid-thought, no breath, warmer and faster than arka": {"v": [0.4, 0.5, 0, 0], "k": [0.35, 0, 0, 0], "flavour": "warm and quick"},
    "steady, until the last word": {"v": [0, -0.2, 0.2, 0], "k": [0, 0, -0.1, 0], "flavour": "steady", "end_v": [0, -0.5, -0.2, 0], "ease": "hold"},
    "gently": {"v": [0.2, -0.3, 0, 0], "k": [-0.15, 0, 0, 0], "flavour": "gently"},
    "dry, fond": {"v": [0.3, -0.2, 0, 0], "k": [0, 0, -0.1, 0], "flavour": "dry but fond"},
    "disbelieving": {"v": [0, 0.3, -0.2, 0], "k": [0, 0.1, 0, 0], "flavour": "in disbelief"},
    "laughing and not laughing": {"v": [0.2, 0.2, 0, 0], "k": [0, 0.05, 0.05, 0], "flavour": "with a laugh that is not a laugh"},
    "for him alone": {"v": [0.2, -0.2, 0, 0], "k": [-0.1, 0, 0, 0.2], "flavour": "softly, for one person only"},
    "through the booth glass, on speaker": {"v": [0, 0, 0, 0], "k": [0, 0, 0, -0.6], "flavour": "as through a booth speaker"},
    "breath between the syllables. arka's own decoded voice.": {"v": [0, -0.3, 0, 0], "k": [-0.3, -0.1, 0, -0.2], "flavour": "with a breath between syllables"},
    "through the mask, steady": {"v": [0, -0.1, 0, 0], "k": [0, 0, -0.1, -0.1], "flavour": "steady, slightly muffled through a mask"},
    "polished, courteous, never raises his voice": {"v": [0, -0.2, 0.3, 0], "k": [0, 0, -0.1, 0], "flavour": "polished and courteous, never raising his voice"},
    "dry, rising to leave": {"v": [0, 0.1, 0.1, 0], "k": [0.1, 0, -0.1, 0], "flavour": "dry, rising to leave", "end_v": [0, 0.3, 0.1, 0], "ease": "in_quad"},
    "quiet, genuinely asking": {"v": [0, -0.4, -0.2, 0], "k": [-0.1, 0, 0, 0], "flavour": "quiet, genuinely asking"},
    "very still": {"v": [0, -0.5, 0, 0], "k": [-0.3, 0, -0.1, 0], "flavour": "very still"},
    "to the bed, not the screen, for the first time in the film": {"v": [0.2, -0.1, 0, 0], "k": [0, 0, 0.1, 0.3], "flavour": "warmly, to a person and not to a screen"},
    "flat, not performed": {"v": [0, -0.2, 0, 0], "k": [0, 0, -0.25, 0], "flavour": "flat, not performed"},
    "the quant in him waking up": {"v": [0.1, 0.4, 0.3, 0], "k": [0.2, 0.05, 0.1, 0], "flavour": "alert, waking up"},
    "the same words at the same instant; both hear it": {"v": [0, 0, 0, 0], "k": [0, 0, 0, 0], "flavour": "in unison"},
    "the old dry smile": {"v": [0.3, -0.1, 0, 0], "k": [0, 0, -0.1, 0], "flavour": "with the old dry smile"},
    "low, into the headset": {"v": [0, -0.2, 0.2, 0], "k": [0, -0.4, 0, 0.2], "flavour": "low, into a headset"},
    "to herself, twice": {"v": [0, -0.2, 0, 0], "k": [-0.1, 0, 0, 0.1], "flavour": "to herself"},
    "the old rule, quietly": {"v": [0, -0.3, 0, 0], "k": [-0.1, 0, -0.05, 0], "flavour": "quietly, by an old rule"},
    "hoarse": {"v": [-0.1, -0.1, 0, 0], "k": [-0.1, -0.3, 0, 0], "flavour": "hoarse"},
    "with breath. for the first time in the film, a breath between words.": {"v": [-0.1, -0.3, 0, 0], "k": [-0.3, 0, 0, 0.1], "flavour": "with a breath between words"},
    "each word costing him": {"v": [-0.3, -0.3, -0.2, 0], "k": [-0.5, -0.1, -0.1, 0], "flavour": "slowly, each word costing him", "end_v": [-0.4, -0.6, -0.3, 0], "ease": "in_quad"},
    "stalls in mid-sentence": {"v": [-0.1, -0.1, -0.3, 0], "k": [-0.3, 0, 0, 0], "flavour": "halting"},
    "before he can finish": {"v": [0, 0.2, 0.2, 0], "k": [0.1, 0.05, 0, 0], "flavour": "cutting in"},
    "a breath before it; maa hears the breath": {"v": [-0.1, -0.3, 0, 0], "k": [-0.2, 0, 0, 0.2], "flavour": "after a breath"},
    "she is crying and not hiding it": {"v": [-0.6, 0.2, -0.1, 0], "k": [-0.1, -0.05, 0.15, 0.1], "flavour": "crying and not hiding it"},
    "barely audible": {"v": [-0.2, -0.4, -0.3, 0], "k": [-0.2, -0.1, -0.05, -0.3], "flavour": "barely audible"},
    "with breath": {"v": [0, -0.2, 0, 0], "k": [-0.15, 0, 0, 0], "flavour": "with a breath"},
    "no breath, from nowhere": {"v": [0, -0.1, 0, 0], "k": [0, 0, 0, -0.2], "flavour": "without a breath, from nowhere"},
}

# fallback for directions not in the table (substring match, all applied)
KEYWORDS: dict[str, dict[str, Any]] = {
    "dry": {"v": [0, -0.2, 0, 0], "k": [0, 0, -0.1, 0], "flavour": "dry"},
    "warm": {"v": [0.3, 0, 0, 0], "k": [0, 0.05, 0.1, 0], "flavour": "warm"},
    "sad": {"v": [-0.6, -0.3, 0, 0], "k": [-0.15, -0.1, 0, 0], "flavour": "sad"},
    "angry": {"v": [-0.5, 0.7, 0.3, 0], "k": [0.2, 0.1, 0.15, 0], "flavour": "angry"},
    "afraid": {"v": [-0.5, 0.6, -0.5, 0], "k": [0.1, 0.1, 0.1, 0], "flavour": "afraid"},
    "fear": {"v": [-0.5, 0.6, -0.5, 0], "k": [0.1, 0.1, 0.1, 0], "flavour": "fearful"},
    "slow": {"v": [0, -0.2, 0, 0], "k": [-0.3, 0, 0, 0], "flavour": "slowly"},
    "fast": {"v": [0, 0.3, 0, 0], "k": [0.3, 0, 0, 0], "flavour": "quickly"},
    "quiet": {"v": [0, -0.3, 0, 0], "k": [-0.1, 0, 0, -0.1], "flavour": "quietly"},
    "cry": {"v": [-0.6, 0.2, -0.1, 0], "k": [-0.1, -0.05, 0.15, 0.1], "flavour": "crying"},
    "laugh": {"v": [0.5, 0.3, 0, 0], "k": [0.05, 0.1, 0.1, 0], "flavour": "laughing"},
    "breath": {"v": [0, -0.2, 0, 0], "k": [-0.15, 0, 0, 0], "flavour": "with a breath"},
    "steady": {"v": [0, -0.2, 0.2, 0], "k": [0, 0, -0.1, 0], "flavour": "steady"},
}


def _clamp(v: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def load_cast(vault: str) -> dict[str, Any]:
    p = Path(vault) / "cast.json"
    if not p.exists():
        raise FileNotFoundError(f"{p}: the film has no cast.json (stand-in voices, pan, base delivery)")
    return json.loads(p.read_text(encoding="utf-8"))


def compile_direction(direction: str | None, base_v: list[float], base_k: list[float]) -> tuple[list[float], list[float], str, str]:
    """-> (vector, knobs, flavour, provenance). The writer's direction is
    applied exactly when it is in the table, by keyword otherwise, else
    the speaker's base and the line is listed (inferred, to be asked)."""
    if not direction:
        return list(base_v), list(base_k), "", "inferred"
    key = direction.strip().lower()
    spec = DIRECTION_SPECS.get(key)
    prov = "script"
    if spec is None:
        hits = [s for w, s in KEYWORDS.items() if w in key]
        if not hits:
            return list(base_v), list(base_k), "", "inferred"
        spec = {"v": [sum(h["v"][i] for h in hits) for i in range(4)],
                "k": [sum(h["k"][i] for h in hits) for i in range(4)],
                "flavour": ", ".join(h["flavour"] for h in hits)}
        prov = "script-keyword"
    v = [_clamp(base_v[i] + spec["v"][i]) for i in range(4)]
    k = [_clamp(base_k[i] + spec["k"][i]) for i in range(4)]
    return v, k, spec.get("flavour", ""), prov


def emotion_word(v: list[float], mode_word: str) -> str:
    val, aro, dom = v[0], v[1], v[2]
    # restrained: a named emotion only when the path really goes there,
    # never 'excited'; everything else is the speaker's mode
    if aro > 0.55 and val < -0.4:
        return "angry" if dom > 0 else "fearful"
    if aro < -0.4 and val < -0.4:
        return "sad"
    if aro < -0.4 and val > 0.3:
        return "content"
    if aro < -0.5:
        return "tired"
    if val < -0.5:
        return "sad"
    if val > 0.5 and aro > 0.2:
        return "pleased"
    return mode_word


def _band(x: float, cuts: list[float], words: list[str]) -> str:
    for c, w in zip(cuts, words):
        if x <= c:
            return w
    return words[-1]


def caption(voice: str, mode: str, v: list[float], k: list[float], flavour: str, modes: dict[str, Any]) -> str:
    m = modes.get(mode, {})
    word = emotion_word(v, m.get("emotion_word", "speaks"))
    close = _clamp(k[3] + m.get("closeness_add", 0.0), 0.0, 1.0)
    rate = _band(k[0], [-0.5, -0.15, 0.15, 0.5], ["slow", "slightly slow", "moderate", "slightly fast", "fast"])
    pitch = _band(k[1], [-0.4, -0.15, 0.15, 0.5], ["low", "slightly low", "moderate", "slightly high", "high"])
    expr = _band(k[2], [0.2, 0.5], ["monotone", "slightly expressive", "expressive"])
    dist = _band(close, [0.35, 0.55, 0.8], ["distant-sounding", "at a slight distance", "close-sounding", "very close"])
    parts = [f"{voice}'s voice {word}"]
    if flavour:
        parts[0] += f", {flavour}"
    parts.append(f"{rate} in delivery, {pitch} pitch, {expr}")
    parts.append(f"{dist} recording" + (f", {m['texture']}" if m.get("texture") else ""))
    parts.append("very clear audio with no background noise")
    return ". ".join(parts) + "."


HARD_EVENT_WORDS = ("impact", "crash", "glass", "slam", "break", "broke", "tyre", "tire",
                    "shot", "thunder", "collide", "hits", "explode")


def breaking_event(scene) -> float | None:
    """The time a scene's TWIST breaks: its hardest sfx, by meaning, else
    its last sfx; None when that sits in the first or last 10% (then the
    job arc stays proportional)."""
    sfx = [c for c in scene.cues if c.kind == CueKind.SFX]
    if not sfx:
        return None
    hard = [c for c in sfx if any(w in (c.text or "").lower() for w in HARD_EVENT_WORDS)]
    c = hard[-1] if hard else sfx[-1]
    t0, t1 = scene.t0(), scene.t1()
    if c.t0 < t0 + 0.1 * (t1 - t0) or c.t0 > t1 - 0.1 * (t1 - t0):
        return None
    return c.t0


def compile_jobs(film: FilmScript, cast: dict[str, Any]) -> list[dict[str, Any]]:
    """One render job per SENTENCE. Each speaker's path runs across the
    scene (base + job prior + the writer's anchors, eased); a line samples
    it at its start, each sentence at its own mid-time, so delivery moves
    on one continuous curve instead of one value per line."""
    jobs: list[dict[str, Any]] = []
    speakers = cast["speakers"]
    modes = cast.get("modes", {})
    for s in film.scenes:
        # the scene's breaking event: the hard sfx (impact, glass, slam...),
        # else the scene's last sfx; only when it sits inside the scene's body
        ev = breaking_event(s)
        paths: dict[str, perf.Path] = {}
        meta: dict[str, dict[str, Any]] = {}
        for spk in {c.speaker for c in s.cues if c.is_spoken()}:
            sp = speakers.get(spk or "")
            if sp is None:
                raise KeyError(f"cast.json has no speaker '{spk}' (scene {s.id})")
            anchors = []
            for c in s.cues:
                if not c.is_spoken() or c.speaker != spk or not c.direction:
                    continue
                key = c.direction.strip().lower()
                spec = DIRECTION_SPECS.get(key)
                if spec is None:
                    continue
                v = [_clamp(sp["vector"][i] + spec["v"][i]) for i in range(4)]
                anchors.append((c.t0, v, spec.get("ease", "smoothstep")))
                if spec.get("end_v"):
                    anchors.append((max(c.t0 + 0.05, c.t1 - c.post),
                                    [_clamp(sp["vector"][i] + spec["end_v"][i]) for i in range(4)],
                                    spec.get("ease", "smoothstep")))
            paths[spk] = perf.scene_path(s, sp["vector"], anchors, twist_event=ev)
        for c in s.cues:
            if not c.is_spoken():
                continue
            spk = c.speaker or ""
            sp = speakers[spk]
            path = paths[spk]
            v = path.sample(c.t0)
            v_end = path.sample(max(c.t0 + 0.05, c.t1 - c.post))
            spec = DIRECTION_SPECS.get((c.direction or "").strip().lower()) or {}
            _, _, flavour, prov = compile_direction(c.direction, sp["vector"], sp["knobs"])
            k_dir = spec.get("k", [0, 0, 0, 0]) if spec else [0, 0, 0, 0]   # deltas, never a second base
            if spec:
                # on the path, the direction's vector IS the anchor at this time
                prov = "script"
            texts = perf.sentences(c.bn)
            spans = perf.sentence_times(c.t0, v_end and max(c.t0 + 0.05, c.t1 - c.post), texts)
            for i, (txt, (ta, tb)) in enumerate(zip(texts, spans), 1):
                vm = path.sample((ta + tb) / 2.0)
                k = [a + b for a, b in zip(perf.knob_offsets(vm, sp["vector"], sp["knobs"]), k_dir)]
                k = [_clamp(x, 0.0 if j >= 2 else -1.0, 1.0) for j, x in enumerate(k)]
                cap = caption(sp["voice"], sp["mode"], vm, k, flavour if i == 1 else "", modes)
                jobs.append({
                    # a one-sentence line IS the line: its id is the line id, so the
                    # engine writes <line>.wav and the sync finds it (84 lines were
                    # rendered as <line>~1.wav and never picked up: silent in Blender)
                    "id": c.id if len(texts) == 1 else f"{c.id}~{i}", "line": c.id, "part": i, "n_parts": len(texts),
                    "text": txt, "speaker": spk, "voice": sp["voice"], "mode": sp["mode"],
                    "pan": sp.get("pan", cast.get("spatial", {}).get("default_pan", 0.0)),
                    "t": round((ta + tb) / 2.0, 3),
                    "vector": [round(x, 3) for x in vm], "knobs": [round(x, 3) for x in k],
                    "vector_start": [round(x, 3) for x in v], "vector_end": [round(x, 3) for x in v_end],
                    "provenance": prov, "direction": c.direction, "caption": cap, "scene": s.id,
                })
    return jobs


def continuity(jobs: list[dict[str, Any]]) -> dict[str, Any]:
    """The owner's complaint as numbers. A lone value per line makes the
    JUNCTION between two lines of one speaker discontinuous (end of A
    against start of B). A path makes that gap ~0 by construction; what
    remains is the SLOPE of the change, which easing keeps finite.
    Reported: the largest junction gap and the steepest slope (per
    second) within a scene, per speaker."""
    lines: dict[str, dict[str, Any]] = {}
    for j in jobs:
        lines.setdefault(j["line"], j)
    rows = sorted(lines.values(), key=lambda j: j["t"])
    gap: dict[str, float] = {}
    slope: dict[str, float] = {}
    last: dict[str, dict[str, Any]] = {}
    for j in rows:
        spk = j["speaker"]
        prev = last.get(spk)
        if prev and prev["scene"] == j["scene"]:
            dt = max(1e-3, j["t"] - prev["t"])
            d = max(abs(a - b) for a, b in zip(prev["vector_end"], j["vector_start"]))
            gap[spk] = max(gap.get(spk, 0.0), d)
            slope[spk] = max(slope.get(spk, 0.0), d / dt)
        last[spk] = j
    return {"junction_gap": {k: round(v, 3) for k, v in gap.items()},
            "max_junction_gap": round(max(gap.values()), 3) if gap else 0.0,
            "max_slope_per_s": round(max(slope.values()), 3) if slope else 0.0}


def write_job(vault: str, jobs: list[dict[str, Any]]) -> Path:
    p = Path(vault) / "voice_job.jsonl"
    p.write_text("\n".join(json.dumps(j, ensure_ascii=False) for j in jobs) + "\n", encoding="utf-8")
    return p


def run_engine(vault: str, jobs: list[dict[str, Any]], limit: int = 0) -> dict[str, Any]:
    """blvoice renders the job in its own venv (GPU). Returns the manifest."""
    out = Path(vault) / "stems" / "standin"
    out.mkdir(parents=True, exist_ok=True)
    job = write_job(vault, jobs)
    py = Path(BLVOICE) / ".venv" / "bin" / "python"
    if not py.exists():
        raise FileNotFoundError(f"{py}: blvoice venv missing (see skill blagent references/voice-stack.md)")
    env = dict(os.environ, HF_TOKEN=(Path.home() / ".cache/huggingface/token").read_text().strip()
               if (Path.home() / ".cache/huggingface/token").exists() else "")
    cmd = [str(py), str(Path(BLVOICE) / "render_lines.py"), "--job", str(job), "--out", str(out)]
    if limit:
        cmd += ["--limit", str(limit)]
    t0 = time.time()
    subprocess.run(cmd, check=True, env=env, cwd=BLVOICE)
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    man["wall_s"] = round(time.time() - t0, 1)
    return man


def write_measured(vault: str, manifest: dict[str, Any]) -> Path:
    """measured.csv: the real durations that re-time the film (cue by cue)."""
    rows = ["cue_id,seconds"]
    for cid, clip in manifest["clips"].items():
        rows.append(f"{cid},{clip['seconds']:.3f}")
    p = Path(vault) / "measured.csv"
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return p


def quality(vault: str, manifest: dict[str, Any]) -> dict[str, Any]:
    """Measured, never by ear: peak, body RMS, and the START check (the
    18 Dec ray-traced render blew up at its start): RMS of the first
    50 ms against the body. librosa for the spectrogram numbers."""
    import numpy as np
    import soundfile as sf
    try:
        import librosa
    except Exception:  # pragma: no cover
        librosa = None
    out = Path(vault) / "stems" / "standin"
    rows = {}
    failed = []
    for cid, clip in manifest["clips"].items():
        if not clip.get("file"):
            failed.append(cid)                      # the engine produced no audio at all
            continue
        y, sr = sf.read(out / clip["file"], dtype="float32")
        if y.ndim > 1:
            y = y.mean(axis=1)
        n50 = int(0.05 * sr)
        def rms(x):
            return float(np.sqrt(np.mean(np.square(x)) + 1e-12))
        body = rms(y)
        start = rms(y[:n50])
        row = {"peak_dbfs": round(20 * np.log10(float(np.max(np.abs(y))) + 1e-9), 2),
               "rms_dbfs": round(20 * np.log10(body), 2),
               "start_over_body_db": round(20 * np.log10((start + 1e-9) / (body + 1e-9)), 2),
               "clipped_samples": int(np.sum(np.abs(y) >= 0.999)),
               "seconds": clip["seconds"], "sr": int(sr)}
        if librosa is not None:
            S = np.abs(librosa.stft(y, n_fft=1024, hop_length=256))
            hi = S[400:, :].mean()          # above ~18 kHz at 44.1k: energy that means a click/explosion
            row["hf_ratio_start"] = round(float(S[200:, :4].mean() / (S[200:, 4:].mean() + 1e-9)), 3)
        rows[cid] = row
    peaks = [r["peak_dbfs"] for r in rows.values()]
    bad = [c for c, r in rows.items() if r["start_over_body_db"] > 6 or r["clipped_samples"] > 0]
    silent = [c for c, r in rows.items() if r["rms_dbfs"] < -40.0]
    return {"n": len(rows), "peak_max_dbfs": max(peaks) if peaks else None,
            "start_blowups": bad, "silent": silent, "failed": failed, "clips": rows}


def short_caption(job: dict[str, Any]) -> str:
    """A clip the engine drops (a description far longer than the text:
    'মানে?' came out 0.2 s of silence) is rendered again with the SAME
    words and a caption of one clause. Measured 19 Dec: 1.3 s of speech."""
    verb = {"narration": "narrates", "replay": "speaks", "decoded": "speaks, decoded slowly"}.get(job.get("mode", ""), "speaks")
    emo = emotion_word(job.get("vector", [0, 0, 0, 1]), verb.split(",")[0])
    word = "" if emo == verb.split(",")[0] else f", {emo.replace(verb.split(',')[0], '').strip()}"
    return f"{job['voice']}'s voice {verb}{word}."


def repair_silent(vault: str, jobs: list[dict[str, Any]], silent: list[str]) -> list[str]:
    """Re-render the silent clips with a short caption (same text); returns
    the ids that are STILL silent after one repair (reported, never hidden)."""
    out = Path(vault) / "stems" / "standin"
    by_id = {j["id"]: j for j in jobs}
    fix = [dict(by_id[c], caption=short_caption(by_id[c])) for c in silent if c in by_id]
    if not fix:
        return list(silent)
    for j in fix:
        for f in (out / f"{j.get('line', j['id'])}.wav", out / "parts" / f"{j['id']}.wav"):
            if f.exists():
                f.unlink()
    import numpy as np
    job = Path(vault) / "voice_repair.jsonl"
    job.write_text("\n".join(json.dumps(j, ensure_ascii=False) for j in fix) + "\n", encoding="utf-8")
    py = Path(BLVOICE) / ".venv" / "bin" / "python"
    env = dict(os.environ, HF_TOKEN=(Path.home() / ".cache/huggingface/token").read_text().strip()
               if (Path.home() / ".cache/huggingface/token").exists() else "")
    subprocess.run([str(py), str(Path(BLVOICE) / "render_lines.py"), "--job", str(job), "--out", str(out)],
                   check=True, env=env, cwd=BLVOICE)
    still = []
    for j in fix:
        y, sr = sf_read(out / f"{j.get('line', j['id'])}.wav")
        if 20 * np.log10(float(np.sqrt(np.mean(np.square(y if y.ndim == 1 else y.mean(axis=1))) + 1e-12))) < -40.0:
            still.append(j["id"])
    return still


def sf_read(path: Path):
    import soundfile as sf
    return sf.read(path, dtype="float32")


_BN_IN = chr(0x0980) + "-" + chr(0x09FF)             # the Bengali block, for a regex class
_BN = "[" + _BN_IN + "]"
_BN_TAIL = "[" + _BN_IN + r"\s,?!'" + chr(0x0964) + "]*"   # what a quoted fragment may contain


def build_replays(vault: str, film: FilmScript) -> dict[str, str]:
    """A REPLAY cue is an excerpt of a recording the film already made
    (S11-009 replays Meera's voicemail of S3-002). Its stem is CUT from
    the source line's sentence parts, in the order the cue quotes them,
    with the cue's ellipses as short gaps: the same recording heard
    again, never a new render. Returns {replay cue: source line}."""
    import re
    import numpy as np
    import soundfile as sf
    out = Path(vault) / "stems" / "standin"
    parts = out / "parts"
    spoken = {c.id: c for s in film.scenes for c in s.cues if c.is_spoken()}
    made: dict[str, str] = {}
    for s in film.scenes:
        for c in s.cues:
            if c.kind != CueKind.REPLAY:
                continue
            frags = [f.strip(" ,?'" + chr(0x0964)) for f in
                     re.findall(_BN + "+" + _BN_TAIL, c.text or "")]
            frags = [f for f in frags if len(f) > 3]
            best, best_n = None, 0
            for cid, line in spoken.items():
                sents = perf.sentences(line.bn)
                n = sum(1 for f in frags if any(f[:12] in x or x[:12] in f for x in sents))
                if n > best_n:
                    best, best_n = (cid, sents), n
            if not best:
                continue
            cid, sents = best
            pieces, sr = [], None
            for k, x in enumerate(sents, 1):
                if not any(f[:12] in x or x[:12] in f for f in frags):
                    continue
                f = parts / f"{cid}~{k}.wav"
                if not f.exists():
                    f = out / f"{cid}.wav"
                if not f.exists():
                    continue
                y, sr = sf.read(f, dtype="float32")
                pieces += [y, np.zeros(int(0.25 * sr), dtype="float32")]
            if not pieces:
                continue
            audio = np.concatenate(pieces[:-1])
            sf.write(out / f"{c.id}.wav", audio, sr, subtype="PCM_16")
            man_p = out / "manifest.json"
            man = json.loads(man_p.read_text(encoding="utf-8"))
            man["clips"][c.id] = {"file": f"{c.id}.wav", "seconds": round(len(audio) / sr, 3), "sample_rate": int(sr),
                                  "text": c.text, "caption": f"replay of {cid}", "speaker": spoken[cid].speaker or "",
                                  "replay_of": cid}
            man_p.write_text(json.dumps(man, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
            made[c.id] = cid
    return made


def stage(vault: str, limit: int = 0, render: bool = True) -> dict[str, Any]:
    from .gate import compile_vault_film
    film = compile_vault_film(vault)
    cast = load_cast(vault)
    jobs = compile_jobs(film, cast)
    cont = continuity(jobs)
    res = {"jobs": len(jobs), "lines": len({j["line"] for j in jobs}),
           "asked": sorted({j["line"] for j in jobs if j["provenance"] == "inferred"}),
           "script": len({j["line"] for j in jobs if j["provenance"].startswith("script")}),
           "max_junction_gap": cont["max_junction_gap"], "max_slope_per_s": cont["max_slope_per_s"],
           "junction_gap_by_speaker": cont["junction_gap"],
           "cast": {k: v["voice"] for k, v in cast["speakers"].items()}, "engine": cast["engine"]}
    write_job(vault, jobs)
    if not render:
        return res
    man = run_engine(vault, jobs, limit)
    q = quality(vault, man)
    if q["silent"] and not limit:
        still = repair_silent(vault, jobs, q["silent"])
        man = json.loads((Path(vault) / "stems" / "standin" / "manifest.json").read_text(encoding="utf-8"))
        q = quality(vault, man)
        q["still_silent"] = still
    res["replays"] = build_replays(vault, film)
    man = json.loads((Path(vault) / "stems" / "standin" / "manifest.json").read_text(encoding="utf-8"))
    res["measured_csv"] = str(write_measured(vault, man))
    res["wall_s"] = man.get("wall_s")
    res["quality"] = q
    (Path(vault) / "voice_report.json").write_text(
        json.dumps({**res, "jobs": [{k: j[k] for k in ("id", "speaker", "voice", "pan", "provenance", "caption")}
                                    for j in jobs]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return res
