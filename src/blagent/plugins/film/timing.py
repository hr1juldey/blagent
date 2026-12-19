"""Cue timing — the syllable-rate model, ported verbatim from the
owner's build_v2.py (19 Dec 2026) so the vault and his script agree to
the millisecond.

Speaker rates are PLANNING estimates (syllables per second), never
measurements. Once real audio exists, measured.csv (cue_id,seconds)
overrides the estimate cue by cue — the voice loop closes through that
file, never by editing rates by hand.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

# articulation rate, syllables per second (Bengali); English = x ENG_FACTOR
RATES = {
    "ARKA_VO": 4.0, "ARKA": 4.7, "CHHOTO": 5.2, "CHHOTO_VO": 5.0, "MEERA": 4.6,
    "PRITHWISH": 4.5, "SABITRI": 4.1, "VIKRAM": 4.9, "MAA": 4.0, "PARAMEDIC": 5.8,
    "CLEANER": 4.2, "MEERA_REC": 5.0, "TECH": 5.0,
}
DEFAULT_RATE = 4.6
ENG_FACTOR = 0.95
DEC_SEC_PER_WORD = 1.55   # decoded voice: ~39 words/min (real speech BCIs: 15-78 wpm)
DEFAULT_GAP = 0.30        # turn-taking gap after each spoken line
SCENE_GAP = 1.0
PUNCT = {",": 0.18, ";": 0.25, ":": 0.22, "-": 0.0, "\u2014": 0.28, "\u2013": 0.28,
         "\u0964": 0.38, ".": 0.38, "?": 0.40, "!": 0.32, "\u2026": 0.55}

BN = re.compile(r"[\u0980-\u09FF]+")
TOK = re.compile(r"[\u0980-\u09FF]+|[A-Za-z][A-Za-z'\u2019\-]*")
CONS = {chr(c) for c in range(0x0995, 0x09BA)} | {chr(0x09DC), chr(0x09DD), chr(0x09DF)}
INDEP = {chr(c) for c in range(0x0985, 0x0995)}
SIGNS = {chr(c) for c in (0x09BE, 0x09BF, 0x09C0, 0x09C1, 0x09C2, 0x09C3, 0x09C4,
                          0x09C7, 0x09C8, 0x09CB, 0x09CC)}
VIRAMA = chr(0x09CD)
MODS = {chr(0x0981), chr(0x0982), chr(0x0983)}


def bn_syll(word: str) -> float:
    nuclei: list[str] = []   # 'E' explicit vowel, 'I' inherent
    n = len(word)
    for i, ch in enumerate(word):
        if ch in INDEP or ch in SIGNS:
            nuclei.append("E")
        elif ch in CONS:
            nxt = word[i + 1] if i + 1 < n else ""
            if nxt == VIRAMA or nxt in SIGNS:
                continue
            nuclei.append("I")
    # word-final inherent vowel (schwa deletion) when the word ends in a bare consonant
    tail = [c for c in word if c not in MODS]
    if tail and tail[-1] in CONS and nuclei and nuclei[-1] == "I" and len(nuclei) > 1:
        nuclei.pop()
    total = 0.0
    for idx, t in enumerate(nuclei):
        if t == "E" or idx == 0 or idx == len(nuclei) - 1:
            total += 1.0
        else:
            total += 0.45
    return max(total, 1.0)


def en_syll(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def count(text: str) -> tuple[int, float, float]:
    words = syl_bn = syl_en = 0
    for t in TOK.findall(text):
        words += 1
        if BN.fullmatch(t):
            syl_bn += bn_syll(t)
        else:
            syl_en += en_syll(t)
    return words, syl_bn, syl_en


def speech_seconds(speaker: str, text: str, decoded: bool = False
                   ) -> tuple[float, int, float]:
    """(seconds, words, syllables) for one spoken line."""
    words, sb, se = count(text)
    if decoded:
        return words * DEC_SEC_PER_WORD, words, sb + se
    r = RATES.get(speaker, DEFAULT_RATE)
    sec = sb / r + se / (r * ENG_FACTOR)
    sec += sum(PUNCT.get(c, 0.0) for c in text)
    return sec, words, sb + se


def load_measured(path: str | Path) -> dict[str, float]:
    """measured.csv (cue_id,seconds) — real durations from the voice
    pass. Missing file = no overrides (estimates stand)."""
    p = Path(path)
    if not p.exists():
        return {}
    out: dict[str, float] = {}
    with open(p, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                out[row["cue_id"]] = float(row["seconds"])
            except (KeyError, ValueError, TypeError):
                continue
    return out


def density_per_minute(cues: list[Any], total: float) -> list[dict[str, Any]]:
    """Minute by minute spoken words, syllables and seconds of speech
    (cues crossing a minute boundary are split by overlap)."""
    out = []
    for m in range(int(total // 60) + 1):
        a, b = m * 60.0, (m + 1) * 60.0
        words = syl = sp = 0.0
        for c in cues:
            d = c.t1 - c.t0
            ov = min(b, c.t1) - max(a, c.t0)
            if ov > 0 and d > 0:
                f = ov / d
                words += getattr(c, "words", 0) * f
                syl += getattr(c, "syllables", 0) * f
                sp += ov
        flag = ("DENSE" if words > 170 else "sparse" if words < 25 else "")
        out.append({"minute": m, "words": round(words), "syllables": round(syl),
                    "speech_s": round(sp, 1), "flag": flag})
    return out
