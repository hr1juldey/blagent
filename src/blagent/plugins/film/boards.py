"""Storyboard boards drawn natively in Grease Pencil.

One drawing per ACTION beat of a film scene: the set as a plan (seen
from the board camera), a figure for everyone present at their place,
the beat's action as a caption, the lines spoken inside the beat. The
owner reads what happens in the scene without sound; he redraws over
it by hand in the same drawing (the Storyboarding template's own way).

Board space: the template's shot camera at (0, -12, 0), 50 mm, sees
about x -4.3..4.3, y -2.4..2.4 at z = 0 (metres). Text is DejaVu Bold
turned into strokes with fontTools, so it is strokes, not an object.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from .cues import CueKind

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FRAME = (4.2, 2.35)                 # half width, half height of the board frame
CAPTION_Y = -1.3                    # top of the caption band (figures stand above it)
GREY = (0.55, 0.55, 0.6)
WHITE = (0.95, 0.95, 0.95)
AMBER = (0.95, 0.72, 0.3)

# ---------------------------------------------------------------------------- text
@lru_cache(maxsize=1)
def _font():
    from fontTools.ttLib import TTFont
    from fontTools.pens.boundsPen import BoundsPen
    f = TTFont(FONT)
    gs = f.getGlyphSet()
    cap = getattr(f["OS/2"], "sCapHeight", 0) or 0
    if not cap:                                   # OS/2 version 1 has none: measure 'H'
        pen = BoundsPen(gs)
        gs[f.getBestCmap()[ord("H")]].draw(pen)
        cap = pen.bounds[3]
    return f, gs, f["head"].unitsPerEm, f["hmtx"].metrics, f.getBestCmap(), cap


def _flatten(pen_value, steps=6):
    strokes, cur = [], []

    def seg(a, b):
        if cur:
            cur.append(b)
        else:
            cur.append(a)
            cur.append(b)
    for op, pts in pen_value:
        if op == "moveTo":
            if cur:
                strokes.append(cur)
            cur = [pts[0]]
        elif op == "lineTo":
            cur.append(pts[0])
        elif op in ("curveTo", "qCurveTo"):
            ctrl = list(pts)
            p0 = cur[-1]
            pts_ = [p0] + ctrl
            # de Casteljau over whatever degree the operator gave
            for i in range(1, steps + 1):
                t = i / steps
                work = pts_
                while len(work) > 1:
                    work = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(work, work[1:])]
                cur.append(work[0])
        elif op == ("closePath", "endPath"):
            if cur:
                strokes.append(cur + [cur[0]])
                cur = []
    if cur:
        strokes.append(cur)
    return strokes


@lru_cache(maxsize=512)
def _glyph(ch: str):
    f, gs, upm, metrics, cmap, cap = _font()
    name = cmap.get(ord(ch))
    if name is None:
        return [], 0.0
    from fontTools.pens.recordingPen import RecordingPen
    pen = RecordingPen()
    gs[name].draw(pen)
    return _flatten(pen.value), metrics[name][0]


def text_strokes(text: str, size: float, x: float, y: float, max_width: float | None = None):
    """Text as strokes (closed outlines), baseline at y, left at x; wraps on
    spaces to max_width (metres). Returns (strokes, next_y)."""
    f, gs, upm, metrics, cmap, cap = _font()
    scale = size / max(1, cap)
    space = metrics[cmap[ord(" ")]] if ord(" ") in cmap else upm // 4

    def width(s):
        return sum(metrics[cmap[ord(c)]][0] for c in s if ord(c) in cmap) * scale

    lines, line = [], ""
    for word in text.split(" "):
        trial = (line + " " + word).strip()
        if max_width and line and width(trial) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    strokes = []
    for li, ln in enumerate(lines):
        cx = x
        yy = y - li * size * 1.3
        for ch in ln:
            polys, adv = _glyph(ch)
            for poly in polys:
                if len(poly) >= 2:                      # a one-point stroke draws nothing
                    strokes.append([(cx + px * scale, yy + py * scale, 0.0) for px, py in poly])
            cx += adv * scale
    return strokes, y - len(lines) * size * 1.3


# ---------------------------------------------------------------------------- shapes
def rect(x, y, w, h):
    return [[(x, y, 0.0), (x + w, y, 0.0), (x + w, y + h, 0.0), (x, y + h, 0.0), (x, y, 0.0)]]


def line(x1, y1, x2, y2):
    return [[(x1, y1, 0.0), (x2, y2, 0.0)]]


def dashed(x1, y1, x2, y2, dash=0.18, gap=0.12):
    import math
    out, n = [], int(math.hypot(x2 - x1, y2 - y1) / (dash + gap)) or 1
    for i in range(n + 1):
        a = i * (dash + gap)
        b = min(a + dash, math.hypot(x2 - x1, y2 - y1))
        if a > math.hypot(x2 - x1, y2 - y1):
            break
        f = lambda d: (x1 + (x2 - x1) * d / max(1e-9, math.hypot(x2 - x1, y2 - y1)),
                       y1 + (y2 - y1) * d / max(1e-9, math.hypot(x2 - x1, y2 - y1)))
        p, q = f(a), f(b)
        out.append([(p[0], p[1], 0.0), (q[0], q[1], 0.0)])
    return out


def circle(x, y, r, n=24):
    import math
    return [[(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), 0.0) for i in range(n + 1)]]


def figure(x, y):
    """Head and shoulders, standing, seen from the board camera."""
    import math
    out = circle(x, y + 0.62, 0.16)
    arc = [(x + 0.38 * math.cos(math.pi - math.pi * i / 12), y + 0.38 * math.sin(math.pi - math.pi * i / 12) * 0.9 + 0.08, 0.0) for i in range(13)]
    out.append(arc)
    out += line(x - 0.12, y + 0.08, x - 0.16, y - 0.5) + line(x + 0.12, y + 0.08, x + 0.16, y - 0.5)
    return out


# ---------------------------------------------------------------------------- sets
# A set is a plan: furniture, openings, and where each character stands.
# (x, y) in board space; the camera is at the bottom edge looking up.
SETS: dict[str, dict[str, Any]] = {
    "black": {"label": "BLACK", "shapes": [], "figures": {}},
    "icu": {"label": "ICU (the flat)", "shapes": [
        ("grey", rect(-0.9, -0.4, 1.6, 2.2)),                                   # the bed
        ("grey", rect(-0.9, 1.6, 1.6, 0.2)),                                    # headboard
        ("grey", rect(3.6, -0.6, 0.12, 1.6)),                                   # doorway side wall
        ("grey", dashed(3.66, -0.6, 3.66, 0.9)),                                # the door itself
        ("grey", line(-3.9, 1.8, -2.2, 1.8)),                                   # window (left wall)
        ("grey", line(-3.9, 1.7, -2.2, 1.7)),
        ("grey", rect(2.1, 0.9, 0.7, 0.5)),                                     # monitor
        ("grey", rect(-2.2, -1.0, 0.6, 0.4)),                                   # bedside tablet
        ("grey", rect(-2.6, -0.2, 0.5, 0.5)),                                   # chair
    ], "labels": [(-3.05, 1.9, "window"), (2.1, 1.5, "monitor"), (-2.5, -0.55, "tablet"), (3.0, -0.9, "door")],
       "figures": {"ARKA": ("bed",), "MEERA": (-2.35, -0.1), "SABITRI": (2.4, -0.4), "PRITHWISH": (3.1, -0.5),
                   "CHHOTO": ("tablet",), "MAA": (1.4, -0.5), "ARKA_DEC": ("bed",)}},
    "stairwell": {"label": "STAIRWELL", "shapes": [
        ("grey", line(-3.8, 0.6, -1.2, 0.6)), ("grey", line(-3.4, 0.1, -0.8, 0.1)), ("grey", line(-3.0, -0.4, -0.4, -0.4)),
        ("grey", line(-2.6, -0.9, 0.0, -0.9)),                                  # steps
        ("grey", line(3.0, -2.0, 3.0, 2.0)), ("grey", line(3.2, 0.4, 3.2, 1.8)),  # wall + window slit
    ], "labels": [(-3.0, 0.75, "steps"), (2.3, 1.1, "window slit")],
       "figures": {"MEERA": (-1.6, -0.5), "CHHOTO": ("phone", -1.6, 0.4)}},
    "car": {"label": "INSIDE THE CAR (EM Bypass)", "shapes": [
        ("grey", rect(-3.6, -0.3, 7.2, 2.0)),                                   # car body, seen from above
        ("grey", dashed(-3.3, 1.6, 3.3, 1.6, 0.25, 0.15)),                      # windscreen
        ("grey", circle(-0.6, 1.1, 0.3)), ("grey", circle(1.6, 1.1, 0.3)),     # two seats
        ("grey", rect(0.4, 1.5, 0.4, 0.25)),                                    # the phone on speaker
        ("grey", dashed(-4.1, -1.6, 4.1, -1.6, 0.08, 0.22)),                    # rain line
    ], "labels": [(0.0, 1.85, "phone on speaker"), (2.2, 0.2, "road ahead, wipers")],
       "figures": {"ARKA": (-0.6, 0.6), "CHHOTO_VO": ("phone",), "MEERA_REC": ("phone",)}},
    "trauma_bay": {"label": "TRAUMA BAY", "shapes": [
        ("grey", rect(-1.2, 0.4, 2.4, 1.2)), ("grey", rect(2.2, 0.6, 0.9, 0.6)), ("grey", rect(-3.2, 0.6, 0.8, 0.9)),
    ], "labels": [(0.0, 1.7, "bay bed"), (2.3, 1.3, "tray"), (-3.15, 1.6, "trolley")],
       "figures": {"MEERA": (1.6, -0.4), "PARAMEDIC": (-2.0, -0.4)}},
    "corridor": {"label": "OT CORRIDOR", "shapes": [
        ("grey", line(-4.1, 1.9, 4.1, 1.9)),                                    # the OT wall
        ("grey", rect(-0.8, 1.4, 0.8, 0.5)), ("grey", rect(0.0, 1.4, 0.8, 0.5)),  # OT doors
        ("grey", rect(-3.8, -0.4, 0.6, 0.5)), ("grey", rect(-3.0, -0.4, 0.6, 0.5)), ("grey", rect(-2.2, -0.4, 0.6, 0.5)),  # plastic chairs
    ], "labels": [(0.0, 1.95, "OT doors"), (-3.0, -0.6, "plastic chairs")],
       "figures": {"PRITHWISH": (-3.0, 0.2), "CLEANER": (2.0, 0.4), "MEERA": (3.4, 0.6), "ARKA_VO": None}},
    "ot": {"label": "OT (operating theatre)", "shapes": [
        ("grey", rect(-1.6, -0.4, 3.2, 1.5)),                                   # table
        ("grey", circle(0.0, 1.6, 0.45)), ("grey", line(-0.3, 1.95, 0.3, 1.95)),  # lights
        ("grey", rect(-3.8, 0.3, 0.8, 1.0)), ("grey", rect(3.0, 0.3, 0.8, 1.0)),
    ], "labels": [(0.6, 1.7, "lights"), (-3.75, 1.4, "trays"), (3.05, 1.4, "trays")],
       "figures": {"ARKA_DEC": ("table",), "TECH": (-2.4, -0.5), "MEERA": (2.6, -0.4), "PRITHWISH": (3.4, 0.8)}},
    "office": {"label": "PRITHWISH'S HOME OFFICE", "shapes": [
        ("grey", rect(-2.0, -0.6, 4.0, 0.9)),                                   # desk
        ("grey", rect(-1.6, 0.3, 1.4, 0.9)), ("grey", rect(0.3, 0.3, 1.4, 0.9)),  # two monitors
        ("grey", circle(-2.6, -0.3, 0.12)), ("grey", circle(-2.3, -0.3, 0.12)),  # two empty mugs
    ], "labels": [(0.0, 1.3, "two monitors"), (-2.45, -0.6, "two empty mugs")],
       "figures": {"PRITHWISH": (0.0, -0.5), "CHHOTO": ("screen", 0.3, 0.3), "MEERA": (3.0, 0.2), "VIKRAM": ("screen", -1.6, 0.3)}},
    "lounge": {"label": "AIRPORT LOUNGE", "shapes": [
        ("grey", line(2.6, -1.5, 2.6, 2.0)), ("grey", line(2.8, -1.5, 2.8, 2.0)),  # window wall
        ("grey", rect(-3.6, 0.8, 1.6, 0.7)),                                    # departure board
        ("grey", rect(-3.4, -0.6, 0.7, 0.5)), ("grey", rect(-2.5, -0.6, 0.7, 0.5)), ("grey", rect(-1.6, -0.6, 0.7, 0.5)),
    ], "labels": [(-2.8, 1.6, "departures"), (2.0, 1.4, "window")],
       "figures": {"VIKRAM": (-1.0, 0.2), "CHHOTO": ("screen", -2.0, 0.6)}},
    "veranda": {"label": "DURGAPUR VERANDAH", "shapes": [
        ("grey", dashed(-4.0, -1.2, 4.0, -1.2, 0.1, 0.1)),                      # railing (open side)
        ("grey", line(-4.0, 2.0, -1.0, 2.0)), ("grey", line(1.0, 2.0, 4.0, 2.0)),  # wall with doorway
        ("grey", rect(-1.0, 1.5, 0.8, 0.5)),                                    # landline
        ("grey", circle(1.6, 1.3, 0.12)),                                       # steel glass
    ], "labels": [(0.0, 2.1, "doorway"), (-0.9, 1.4, "landline"), (1.6, 1.1, "steel glass of tea")],
       "figures": {"MAA": (-0.4, 0.3), "CHHOTO": ("phone", -0.6, 1.2), "ARKA_VO": None}},
    "construct": {"label": "THE CONSTRUCT (the golden flat, dark)", "shapes": [
        ("grey", dashed(-4.0, -1.8, 4.0, -1.8, 0.2, 0.12)), ("grey", dashed(-4.0, 2.0, 4.0, 2.0, 0.2, 0.12)),
        ("grey", dashed(-4.0, -1.8, -4.0, 2.0, 0.2, 0.12)), ("grey", dashed(4.0, -1.8, 4.0, 2.0, 0.2, 0.12)),  # a rendered room
        ("grey", dashed(0.4, -1.8, 0.4, 2.0, 0.12, 0.1)),                      # the translucent pane
    ], "labels": [(0.5, 1.85, "translucent pane")],
       "figures": {"CHHOTO": (-1.6, 0.2), "ARKA": (1.8, 0.2)}},
}

LOCATIONS = [  # (key, regex on the latest INT./EXT. header, or on the scene place)
    ("icu", r"\bICU\b"),
    ("stairwell", r"STAIRWELL"),
    ("car", r"BYPASS|CAR\b"),
    ("trauma_bay", r"TRAUMA BAY"),
    ("corridor", r"OT CORRIDOR|CORRIDOR"),
    ("ot", r"\bOT\."),
    ("office", r"HOME OFFICE|FLAT\b(?!. ICU)"),
    ("lounge", r"AIRPORT LOUNGE|LOUNGE"),
    ("veranda", r"VERANDAH"),
    ("construct", r"CONSTRUCT"),
    ("black", r"^BLACK"),
]


def location_key(header: str) -> str:
    for key, rx in LOCATIONS:
        if re.search(rx, header):
            return key
    return "icu"


_HEAD = re.compile(r"((?:INT\.|EXT\.)(?:/INT\.|/EXT\.)?\s[^.]{2,80}\.)")


def beats(scene) -> list[dict[str, Any]]:
    """ACTION cues split a scene into beats; each beat knows the location
    (the latest INT./EXT. header), who speaks in it, and the lines."""
    out = []
    actions = [c for c in scene.cues if c.kind == CueKind.ACTION]
    if not actions:
        actions = [type("A", (), {"t0": scene.t0(), "t1": scene.t1(), "text": scene.place, "en": scene.place})()]
    for i, a in enumerate(actions):
        t1 = actions[i + 1].t0 if i + 1 < len(actions) else scene.t1()
        lines = [(c.speaker, (getattr(c, "en", "") or c.text or "").strip())
                 for c in scene.cues if c.is_spoken() and a.t0 <= c.t0 < t1]
        out.append({"t0": a.t0, "t1": t1, "text": (getattr(a, "en", "") or a.text or "").strip(),
                    "raw": a.text or "", "lines": lines, "loc": None, "header": ""})
    # the location follows the latest header seen so far in the scene
    header = (scene.place or "").split(" / ")[0]      # a scene opens on its FIRST place
    for b in out:
        heads = _HEAD.findall(" ".join([b["raw"], ""]) + " " + b["text"])
        if heads:
            header = heads[-1]
        elif not header:
            header = b["text"][:60]
        b["header"] = header
        b["loc"] = location_key(header)
    return out


def board(scene, beat: dict[str, Any], speaker_colors: dict[str, Any]) -> dict[str, Any]:
    """One board: strokes grouped by colour, plus WHAT it drew, so a test
    can state the requirement (everyone present is on it, nothing runs
    off, no line is lost) instead of guessing at stroke shapes."""
    st = SETS.get(beat["loc"], SETS["icu"])
    groups: list[tuple[list, tuple]] = []
    groups.append((rect(-FRAME[0], -FRAME[1], 2 * FRAME[0], 2 * FRAME[1]) + line(-FRAME[0], CAPTION_Y, FRAME[0], CAPTION_Y), GREY))
    shapes = [stroke for _, sh in st.get("shapes", []) for stroke in sh]
    labels: list = []
    for lx, ly, txt in st.get("labels", []):
        labels += text_strokes(txt, 0.11, lx, ly)[0]
    groups.append((shapes, GREY))
    groups.append((labels, GREY))
    groups.append((text_strokes(f"{scene.id}  {st['label']}", 0.16, -FRAME[0] + 0.15, FRAME[1] - 0.3, 2 * FRAME[0] - 3.0)[0], WHITE))
    groups.append((text_strokes(f"{int(beat['t0'] // 60):02d}:{int(beat['t0'] % 60):02d}", 0.16, FRAME[0] - 1.1, FRAME[1] - 0.3)[0], WHITE))
    where = st.get("figures", {})

    def place(sp):
        return where.get(sp, where.get(sp.split("_")[0]))
    present = sorted(set(re.findall(r"\b(ARKA|CHHOTO|MEERA|PRITHWISH|SABITRI|VIKRAM|MAA|PARAMEDIC|CLEANER|TECH)\b", beat["raw"]))
                    | {sp.split("_")[0] for sp, _ in beat["lines"]})
    figures: dict[str, tuple[float, float]] = {}
    tags: list[str] = []
    for sp in present:
        col = tuple(speaker_colors.get(sp, speaker_colors.get(sp.split("_")[0], WHITE)))
        w = place(sp)
        if isinstance(w, tuple) and w and w[0] not in ("bed", "table", "tablet", "screen", "phone"):
            x, y = w
            groups.append((figure(x, y), col))
            figures[sp] = (x, y)
            tags.append(sp)
            groups.append((text_strokes(sp.replace("_", " "), 0.12, x - 0.5, y - 0.72)[0], WHITE))
            continue
        if isinstance(w, tuple) and w and w[0] in ("bed", "table"):
            note = "in the bed" if w[0] == "bed" else "on the table"
        elif isinstance(w, tuple) and w and w[0] in ("tablet", "screen"):
            note = "on screen"
        else:
            note = "V.O." if sp.endswith("_VO") else "voice, off"
        tags.append(f"{sp} ({note})")
    # everyone not standing: one line of names, top right under the timecode
    others = [t for t in tags if "(" in t]          # present, but not a standing figure
    if others:
        groups.append((text_strokes("  ".join(others), 0.105, 0.6, FRAME[1] - 0.6, FRAME[0] - 0.75)[0], GREY))
    # caption: the action, then the beat's lines, all INSIDE the band.
    # The action gets three rows when the beat has no lines, two when it
    # has, one if that is what leaves room; every line is cut to one row
    # by measurement; the rest are counted, never drawn off the board.
    lines = beat["lines"]
    bottom = -FRAME[1] + 0.08
    cap_base, cap_pitch = CAPTION_Y - 0.25, 0.14 * 1.3
    lp, W = 0.105 * 1.3, 2 * FRAME[0] - 0.3

    def fit(text: str, size: float, max_rows: int) -> str:
        words = text.split(" ")
        while len(words) > 1 and -text_strokes(" ".join(words) + "...", size, 0, 0, W)[1] > (max_rows + 0.05) * size * 1.3:
            words.pop()
        return " ".join(words) + ("..." if len(words) < len(text.split(" ")) else "")

    def rows(text: str, size: float) -> int:
        return int(round(-text_strokes(text, size, 0, 0, W)[1] / (size * 1.3)))

    act = fit(beat["text"], 0.14, 3 if not lines else 2)
    room = int((cap_base - rows(act, 0.14) * cap_pitch - 0.06 - bottom) / lp)
    if lines and room < 2:
        act = fit(beat["text"], 0.14, 1)
        room = int((cap_base - rows(act, 0.14) * cap_pitch - 0.06 - bottom) / lp)
    s_, y_end = text_strokes(act, 0.14, -FRAME[0] + 0.15, cap_base, W)
    groups.append((s_, AMBER))
    shown = lines[:room] if len(lines) <= room else lines[:max(1, room - 1)]
    for sp, txt in shown:
        s_, y_end = text_strokes(fit(f"{sp.replace('_', ' ')}: {txt}", 0.105, 1), 0.105, -FRAME[0] + 0.15, y_end - 0.06, W)
        groups.append((s_, tuple(speaker_colors.get(sp, WHITE))))
    more = len(lines) - len(shown)
    if more > 0:
        groups.append((text_strokes(f"... and {more} more lines in this beat", 0.105, -FRAME[0] + 0.15, y_end - 0.06, W)[0], GREY))
    return {"groups": [g for g in groups if g[0]], "figures": figures, "tags": tags,
            "lines_shown": len(shown), "more": more, "action": act, "place": beat["loc"]}


def board_ops(scene, speaker_colors: dict[str, Any], fps: int = 24) -> list[dict[str, Any]]:
    """gp.draw ops: one board per beat at its frame in the shot scene's
    Grease Pencil object (Stroke.<scene id>)."""
    ops = []
    for b in beats(scene):
        f = int(round((b["t0"] - scene.t0()) * fps)) + 1
        groups = board(scene, b, speaker_colors)["groups"]
        first = True
        for strokes, col in groups:
            if not strokes:
                continue
            ops.append({"op": "gp.draw", "args": {
                "object": f"Stroke.{scene.id}", "frame": f, "layer": "Lines",
                "color": [round(c, 3) for c in col], "clear_frame": first,
                "strokes": [[[round(p[0], 4), round(p[1], 4), 0.0] for p in st] for st in strokes]}})
            first = False
    return ops
