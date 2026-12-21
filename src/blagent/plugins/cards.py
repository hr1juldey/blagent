"""cards.py -- the asset phase: one card a turn, the gearbox's discipline (plan 00_PLAN, sections 7 and 8).

A card is one asset: a name (the naming law), a recipe, the slots the model fills with ONE typed line, an example line,
gates (numbers) and a fallback (the example). The harness walks the card list: CARD_LOAD, ASK, VALIDATE, BUILD, GATE,
SAVE, LEDGER, NEXT. The next card opens only on a verdict: PASS, PASS_WITH_NOTE (minor faults only), SPEC (the card's
defaults after refusals), FAIL. Gate faults are classed MAJOR (blocks) or MINOR (a note); the same fault twice in a row
stops patching and the BEST attempt is kept. The card's example line is built once as the REFERENCE mesh; every attempt is
compared to it (bounds overlap, sheet silhouette), so relative gates can never pass a wrong shape.
Usage layer over the frozen kernel: it writes packs, calls the cycle and reads the census; the kernel is untouched.
"""
from __future__ import annotations

import json
import re
import time
import shutil
from dataclasses import dataclass, asdict
from pathlib import Path

from . import agent
from .agent import chat, cycle_lines
from .design import Refused as DesignRefused, design

ROOT = agent.ROOT
SCRATCH = agent.SCRATCH
CARDS_DIR = ROOT / "src/blagent/isa/cards"
PACKS = ROOT / "src/blagent/isa/packs"
MAX_TRIES = 3
SOURCES = ("OWNER", "STANDARD", "DERIVED")


class Refused(Exception):
    def __init__(self, reason: str, major: bool = True):
        super().__init__(reason)
        self.reason, self.major = reason, major


@dataclass
class Card:
    id: str
    name: str
    cls: str
    recipe: str
    slots: str
    example: str
    gates: str
    fallback: str = ""

    @classmethod
    def parse(cls, text: str) -> "Card":
        d: dict = {}
        for ln in text.splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#") or ":" not in ln:
                continue
            k, v = ln.split(":", 1)
            d[k.strip()] = v.strip()
        for k in ("id", "name", "recipe", "slots", "example", "gates"):
            if k not in d:
                raise Refused("card lacks '%s'" % k)
        d.setdefault("cls", d["name"].split("_")[0])
        d.setdefault("fallback", d["example"])
        return cls(d["id"], d["name"], d["cls"], d["recipe"], d["slots"], d["example"], d["gates"], d["fallback"])

    def gate(self) -> dict:
        """'parts 1 | bounds 450 450 258 | faces 1000 1600' -> {'parts': [1], 'bounds': [450,450,258], 'faces': [1000,1600]}"""
        g: dict = {}
        for part in self.gates.split("|"):
            toks = part.split()
            if len(toks) >= 2:
                g[toks[0]] = [float(t) for t in toks[1:]]
        return g


def load_cards(ids: list[str] | None = None, cards_dir: Path = CARDS_DIR) -> list[Card]:
    cards = [Card.parse(p.read_text()) for p in sorted(cards_dir.glob("*.card"))]
    return [c for c in cards if not ids or c.id in ids]


# --------------------------------------------------------------------------- the typed line -> pack lines

_NUM = r"-?\d+(?:\.\d+)?"


def _source_ok(rest: str) -> bool:
    return any(re.search(r"\b%s\b" % s, rest) for s in SOURCES)


def _nums(rest: str) -> list[float]:
    """The leading numeric run only: the profile's numbers stop at the first word (wall 4, lip 8 ...)."""
    m = re.match(r"\s*((?:%s\s+)*%s)(?:\s|$)" % (_NUM, _NUM), rest)
    return [float(x) for x in m.group(1).split()] if m else []


def lines_revolve(card: Card, a: str) -> list[str]:
    m = re.match(r"\s*profile\s+(.+)$", a, re.I)
    if not m:
        raise Refused("the line must start with 'profile r z r z ...'")
    vals = _nums(m.group(1))
    if len(vals) < 6 or len(vals) % 2:
        raise Refused("profile needs an even count of numbers (r z pairs), at least 3 pairs; got %d" % len(vals))
    pairs = [(vals[i], vals[i + 1]) for i in range(0, len(vals), 2)]
    if abs(pairs[0][0]) > 1e-6 or abs(pairs[-1][0]) > 1e-6:
        raise Refused("the profile must start and end on the axis (r 0): it is a closed outline")
    if any(r < 0 for r, _ in pairs):
        raise Refused("a radius is negative")
    if abs(min(z for _, z in pairs)) > 1e-6:
        raise Refused("the lowest point of the profile must be z 0 (the foot ring stands on the floor; the centre may be recessed above it)")
    if not _source_ok(m.group(1)):
        raise Refused("every value carries its source: OWNER \"...\" | STANDARD | DERIVED")
    body = " ".join("%g" % v for v in vals)
    return ("%s = revolve" % card.cls, ["%s in root at 0 0 0 size profile %s OWNER \"card %s\"" % (card.cls, body, card.id)])


def lines_box(card: Card, a: str) -> list[str]:
    m = re.match(r"\s*size\s+(%s)\s+(%s)\s+(%s)\s*(.*)$" % (_NUM, _NUM, _NUM), a)
    if not m:
        raise Refused("the line must read 'size sx sy sz ...'")
    sx, sy, sz = (float(m.group(i)) for i in (1, 2, 3))
    if min(sx, sy, sz) <= 0:
        raise Refused("sizes are positive")
    if not _source_ok(a):
        raise Refused("every value carries its source: OWNER \"...\" | STANDARD | DERIVED")
    return ("%s = box" % card.cls, ["%s in root at 0 0 %g size %g %g %g OWNER \"card %s\"" % (card.cls, sz / 2.0, sx, sy, sz, card.id)])


def lines_table(card: Card, a: str) -> list[str]:
    m = re.match(r"\s*top\s+(%s)\s+(%s)\s+(%s)\s+leg\s+(%s)\s+(%s)\s+(%s)\s+inset\s+(%s)\s*(.*)$" % ((_NUM,) * 7), a)
    if not m:
        raise Refused("the line must read 'top sx sy sz leg lx ly lz inset n ...'")
    tx, ty, tz, lx, ly, lz, ins = (float(m.group(i)) for i in range(1, 8))
    if not _source_ok(a):
        raise Refused("every value carries its source: OWNER \"...\" | STANDARD | DERIVED")
    out = ["top in root at 0 0 %g size %g %g %g OWNER \"card %s\"" % (lz + tz / 2.0, tx, ty, tz, card.id)]
    for i, (ex, ey) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        out.append("leg_%d in root at %g %g %g size %g %g %g OWNER \"card %s\"" % (
            i + 1, ex * (tx / 2.0 - ins - lx / 2.0), ey * (ty / 2.0 - ins - ly / 2.0), lz / 2.0, lx, ly, lz, card.id))
    return ("%s = top + leg_1 + leg_2 + leg_3 + leg_4\ntop = box\nleg_1 = box\nleg_2 = box\nleg_3 = box\nleg_4 = box" % card.cls, out)


def lines_stair(card: Card, a: str) -> list[str]:
    keys = ["risers", "rise", "run", "width", "first_run", "waist"]
    vals: dict = {}
    rest = a
    for k in keys:
        m = re.search(r"\b%s\s+(%s)\b" % (k, _NUM), rest)
        if not m:
            raise Refused("the line needs '%s N'" % k)
        vals[k] = float(m.group(1))
    if not _source_ok(a):
        raise Refused("every value carries its source: OWNER \"...\" | STANDARD | DERIVED")
    n, rise, run, w, fr = int(vals["risers"]), vals["rise"], vals["run"], vals["width"], vals["first_run"]
    if not 2 <= n <= 30 or min(rise, run, w, fr) <= 0:
        raise Refused("risers 2 to 30, sizes positive")
    out = []
    for i in range(n):                        # a solid stepped mass: every step a box from the floor to its tread
        if i == 0:
            yc, depth = fr / 2.0, fr
        else:
            yc, depth = fr + run * (i - 0.5), run
        out.append("step_%d in root at 0 %g %g size %g %g %g OWNER \"card %s\"" % (
            i + 1, yc, rise * (i + 1) / 2.0, w, depth, rise * (i + 1), card.id))
    top = rise * n
    out.append("landing in root at 0 %g %g size %g 600 %g OWNER \"card %s\"" % (fr + run * n + 300, top / 2.0, w, top, card.id))
    names = ["step_%d" % (i + 1) for i in range(n)] + ["landing"]
    return ("%s = %s\n%s" % (card.cls, " + ".join(names), "\n".join("%s = box" % nm for nm in names)), out)


RECIPES = {"revolve": lines_revolve, "box": lines_box, "table": lines_table, "stair": lines_stair}


def pack_text(card: Card, a: str) -> str:
    """The typed line through the design writer: the same door the chair used. No ISA is written here."""
    fn = RECIPES.get(card.recipe)
    if not fn:
        raise Refused("no recipe '%s' in the harness yet" % card.recipe)
    tree, lines = fn(card, a)
    try:
        return design(card.name, tree, "\n".join(lines))["text"]
    except DesignRefused as e:
        raise Refused(str(e), True)


# --------------------------------------------------------------------------- the question

def question(card: Card, hint: str = "") -> str:
    form = {"revolve": "profile <r z r z ...> wall <n> lip <n>  (a closed outline: start on the axis at the recessed centre, out to the foot ring at z 0, up the outside, over the lip, down the inside, back to the axis)",
            "box": "size <sx sy sz>", "table": "top <sx sy sz> leg <lx ly lz> inset <n>",
            "stair": "risers <n> rise <n> run <n> width <n> first_run <n> waist <n>"}[card.recipe]
    q = ("You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER \"why\" | STANDARD | DERIVED.\n"
         "Asset: %s (a %s). Id %s.\nSlots: %s\nForm: %s\nExample: %s\n"
         "Bounds to meet: %s." % (card.name, card.cls, card.id, card.slots, form, card.example, card.gates))
    if hint:
        q += "\nYour last line was refused: %s\nAnswer again, ONE line." % hint
    return q


SYSTEM = "You fill one typed line for one 3D asset. No prose, no explanation, no code: the line only."


# --------------------------------------------------------------------------- measure and gates

def measure(pack: Path) -> dict:
    ok, text = cycle_lines(pack)
    m = re.search(r"isa_[A-Za-z0-9_]+", text)
    prog = m.group(0) if m else "isa_" + pack.stem.replace("_pack", "")
    j = SCRATCH / (prog + "_cycle.json")
    d = json.loads(j.read_text()) if j.exists() else {}
    # the census keys are '<Display name>: <part>'; the file is the program's own, so every key belongs to this build
    census = {k.split(": ", 1)[-1]: [round(float(x) * 1000.0, 1) for x in v[1:7]] for k, v in (d.get("census") or {}).items() if len(v) >= 7}
    faces = int(d.get("faces") or 0)
    bounds = None
    if census:
        xs = [v for v in census.values()]
        bounds = [min(v[0] for v in xs), max(v[1] for v in xs), min(v[2] for v in xs), max(v[3] for v in xs), min(v[4] for v in xs), max(v[5] for v in xs)]
    sheet = SCRATCH / (prog + "_sheet.png")
    return {"ok": ok, "text": text, "program": prog, "census": census, "parts": len(census), "faces": faces, "bounds": bounds, "sheet": sheet if sheet.exists() else None, "refused": (not census)}


def _iou(a: list, b: list) -> float:
    if not a or not b:
        return 0.0
    inter = [max(0.0, min(a[i + 1], b[i + 1]) - max(a[i], b[i])) for i in (0, 2, 4)]
    vol_i = inter[0] * inter[1] * inter[2]
    vol_a = (a[1] - a[0]) * (a[3] - a[2]) * (a[5] - a[4])
    vol_b = (b[1] - b[0]) * (b[3] - b[2]) * (b[5] - b[4])
    return vol_i / (vol_a + vol_b - vol_i) if (vol_a + vol_b - vol_i) > 0 else 0.0


def silhouette_iou(pa: Path, pb: Path) -> float | None:
    try:
        import numpy as np
        from PIL import Image
    except Exception:
        return None
    def mask(p: Path):
        im = np.asarray(Image.open(p).convert("RGB")).astype(int)
        bg = im[2, 2]
        return (np.abs(im - bg).sum(axis=2) > 40)
    try:
        ma, mb = mask(pa), mask(pb)
    except Exception:
        return None
    if ma.shape != mb.shape:
        return None
    u = (ma | mb).sum()
    return float((ma & mb).sum() / u) if u else 0.0


def gate(card: Card, m: dict, ref: dict | None) -> list[tuple[str, bool]]:
    """Faults as (text, major). MAJOR blocks; MINOR is a note."""
    g = card.gate()
    faults: list[tuple[str, bool]] = []
    if m.get("refused") or not m.get("bounds"):
        return [("build refused or empty: %s" % (m.get("text") or "")[-160:].replace("\n", " | "), True)]
    b = m["bounds"]
    size = [b[1] - b[0], b[3] - b[2], b[5] - b[4]]
    if "parts" in g and m["parts"] != int(g["parts"][0]):
        faults.append(("parts %d, the card says %d" % (m["parts"], int(g["parts"][0])), True))
    if "bounds" in g:
        for i, axis in enumerate("xyz"):
            want = g["bounds"][i] if i < len(g["bounds"]) else None
            if want is None:
                continue
            off = abs(size[i] - want)
            if off > max(10.0, want * 0.10):
                faults.append(("bounds %s %g mm, the card says %g (off %g)" % (axis, size[i], want, off), True))
            elif off > 2.0:
                faults.append(("bounds %s %g mm, the card says %g (off %g)" % (axis, size[i], want, off), False))
    if abs(b[4]) > 5.0:
        faults.append(("lowest z %g mm, must be 0 (the base sits on the floor)" % b[4], True))
    elif abs(b[4]) > 1.0:
        faults.append(("lowest z %g mm, must be 0" % b[4], False))
    if ref and ref.get("bounds"):
        ov = _iou(b, ref["bounds"])
        if ov < 0.6:
            faults.append(("shape: bounds overlap with the reference %0.2f, must be 0.6 or better" % ov, True))
        if ref.get("faces") and m.get("faces"):
            r = m["faces"] / float(ref["faces"])
            if not 0.5 <= r <= 2.0:
                faults.append(("faces %d, the reference has %d" % (m["faces"], ref["faces"]), False))
        if ref.get("sheet") and m.get("sheet"):
            si = silhouette_iou(m["sheet"], ref["sheet"])
            if si is not None and si < 0.6:
                faults.append(("shape: sheet silhouette overlap with the reference %0.2f, must be 0.6 or better" % si, True))
    return faults


# --------------------------------------------------------------------------- the run

class CardRun:
    def __init__(self, card: Card, project: Path, model_url: str, model: str, dry: bool = False,
                 thinking: str = "budget", thinking_budget: int = 4096, api_key_env: str | None = None, max_tokens: int = 1200):
        self.c, self.project, self.model_url, self.model, self.dry = card, project, model_url, model, dry
        self.thinking, self.thinking_budget, self.api_key_env, self.max_tokens = thinking, thinking_budget, api_key_env, max_tokens
        self.dir = project / "cards" / card.id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.turn = 0
        self.tries = 0
        self.refusals = 0
        self.fault_log: list = []
        self.best: dict | None = None
        self.prompt_tokens = self.completion_tokens = 0
        self.t0 = time.time()

    def log(self, event: str, **kw) -> None:
        row = {"t": time.strftime("%H:%M:%S"), "id": self.c.id, "card": self.c.name, "turn": self.turn, "event": event, "seconds": round(time.time() - self.t0, 1),
               "prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens}
        row.update(kw)
        with (self.project / "progress.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        with (self.dir / "events.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        print("%s %s %s %s %s" % (row["t"], self.c.id, self.c.name[:28], event, " ".join("%s=%s" % (k, str(v)[:80]) for k, v in kw.items())), flush=True)

    def ask(self, hint: str = "") -> str:
        q = question(self.c, hint)
        self.turn += 1
        with (self.dir / "questions.md").open("a") as f:
            f.write("## turn %d\nQ: %s\n" % (self.turn, q))
        t = time.time()
        if self.dry:
            a = self.c.example
        else:
            msg, usage = chat(self.model_url, self.model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}], None,
                              self.max_tokens, None, self.thinking_budget, self.api_key_env, self.thinking)
            self.prompt_tokens += int(usage.get("prompt_tokens") or 0)
            self.completion_tokens += int(usage.get("completion_tokens") or 0)
            a = (msg.get("content") or "").strip()
        a = a.splitlines()[0].strip() if a.strip() else ""
        with (self.dir / "questions.md").open("a") as f:
            f.write("A: %s\n" % a)
        self.log("ASK", answer=a[:120], seconds=round(time.time() - t, 1))
        return a

    def build(self, text: str) -> dict:
        pack = PACKS / ("%s_pack.isa" % self.c.name)
        pack.write_text(text)
        t = time.time()
        m = measure(pack)
        self.log("BUILD", seconds=round(time.time() - t, 1), parts=m.get("parts"), faces=m.get("faces"), bounds=m.get("bounds"), sheet=bool(m.get("sheet")))
        return m

    def save(self, m: dict, verdict: str, faults: list) -> None:
        """The asset .blend under its name with its properties; the sheet copied; the ledger line."""
        assets = self.project / "assets"
        (assets / "sheets").mkdir(parents=True, exist_ok=True)
        blend = assets / ("%s.blend" % self.c.name)
        try:
            from .make import _client, _run_script
            from .cycle import WORKER_PORT
            _run_script(WORKER_PORT, "import bpy\nob = bpy.data.objects.get(%r)\nresult = {'renamed': False}\n"
                        "if ob is not None:\n    ob.name = %r\n    ob['id'] = %r\n    ob['card'] = %r\n    ob['verdict'] = %r\n    ob['bounds_mm'] = %r\n    ob['faces'] = %r\n    result = {'renamed': True}\n"
                        % (m.get("program"), self.c.name, self.c.id, self.c.name, verdict, m.get("bounds"), m.get("faces")))
            c = _client(WORKER_PORT)
            c.request("act", {"ops": [{"op": "file.save_as", "args": {"path": str(blend)}}]})
            c.close()
        except Exception as e:
            self.log("SAVE", error=repr(e)[:160])
        if m.get("sheet") and m["sheet"].exists():
            shutil.copy(m["sheet"], assets / "sheets" / ("%s.png" % self.c.name))
        row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "id": self.c.id, "card": self.c.name, "recipe": self.c.recipe, "verdict": verdict,
               "turns": self.turn, "tries": self.tries, "refusals": self.refusals, "faults": faults, "parts": m.get("parts"), "faces": m.get("faces"),
               "bounds_mm": m.get("bounds"), "seconds": round(time.time() - self.t0, 1), "prompt_tokens": self.prompt_tokens,
               "completion_tokens": self.completion_tokens, "blend": str(blend), "model": "dry" if self.dry else self.model}
        with (self.project / "ledger.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        self.log("VERDICT", verdict=verdict, faults=len(faults))

    def drive(self, ref: dict | None) -> dict:
        self.log("CARD_LOAD", recipe=self.c.recipe)
        hint = ""
        last_faults: list = []
        while self.tries < MAX_TRIES:
            a = self.ask(hint)
            try:
                text = pack_text(self.c, a)
            except Refused as e:
                self.refusals += 1
                self.log("REFUSED", reason=e.reason[:120])
                with (self.dir / "questions.md").open("a") as f:
                    f.write("refused: %s\n" % e.reason)
                if self.refusals >= 2:
                    break
                hint = e.reason
                continue
            self.tries += 1
            m = self.build(text)
            faults = gate(self.c, m, ref)
            majors = [f for f, maj in faults if maj]
            minors = [f for f, maj in faults if not maj]
            self.log("GATE", major=len(majors), minor=len(minors), faults="; ".join(f[:70] for f, _ in faults)[:200])
            score = (len(majors), len(minors), -_iou(m.get("bounds"), ref.get("bounds")) if ref and ref.get("bounds") else 0.0)
            if self.best is None or score < self.best[0]:
                self.best = (score, m, [f for f, _ in faults])
            if not faults:
                self.save(m, "PASS", [])
                return {"verdict": "PASS", "faults": []}
            if not majors:
                self.save(m, "PASS_WITH_NOTE", minors)
                return {"verdict": "PASS_WITH_NOTE", "faults": [f for f, _ in minors]}
            if [f for f, _ in faults] == last_faults:
                self.log("LOOP", note="the same fault twice: patching stops, the best attempt is kept")
                break
            last_faults = [f for f, _ in faults]
            hint = "the built mesh failed: " + "; ".join(f for f, _ in faults)[:300]
        # the best attempt or the card's defaults
        if self.best is not None and self.best[0][0] == 0:
            self.save(self.best[1], "PASS_WITH_NOTE", self.best[2])
            return {"verdict": "PASS_WITH_NOTE", "faults": self.best[2]}
        m = self.build(pack_text(self.c, self.c.fallback))
        faults = gate(self.c, m, ref)
        if faults and any(maj for _, maj in faults):
            self.log("VERDICT", verdict="FAIL", faults=len(faults))
            with (self.project / "ledger.jsonl").open("a") as f:
                f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "id": self.c.id, "card": self.c.name, "verdict": "FAIL", "faults": [f for f, _ in faults], "model": "dry" if self.dry else self.model}) + "\n")
            return {"verdict": "FAIL", "faults": [f for f, _ in faults]}
        self.save(m, "SPEC", [f for f, _ in faults])
        return {"verdict": "SPEC", "faults": [f for f, _ in faults]}


def reference(card: Card, project: Path) -> dict | None:
    """The card's example line built once (dry, no model) and kept: the reference mesh every attempt is compared to."""
    j = project / "ref" / ("%s.json" % card.id)
    if j.exists():
        return json.loads(j.read_text())
    try:
        text = pack_text(card, card.example)
    except Refused:
        return None
    r = CardRun(card, project, "", "", dry=True)
    m = r.build(text)
    d = {"bounds": m.get("bounds"), "faces": m.get("faces"), "parts": m.get("parts"), "sheet": str(m["sheet"]) if m.get("sheet") else None}
    j.parent.mkdir(parents=True, exist_ok=True)
    j.write_text(json.dumps(d))
    if m.get("sheet") and m["sheet"].exists():
        shutil.copy(m["sheet"], j.parent / ("%s.png" % card.id))
        d["sheet"] = str(j.parent / ("%s.png" % card.id))
        j.write_text(json.dumps(d))
    return d


def run_cards(project: Path, ids: list[str] | None = None, model_url: str = "http://127.0.0.1:8188/v1", model: str = "bonsai2.5-27b",
              dry: bool = False, thinking: str = "budget", thinking_budget: int = 4096, api_key_env: str | None = None) -> dict:
    project.mkdir(parents=True, exist_ok=True)
    cards = load_cards(ids)
    out = {"cards": len(cards), "PASS": 0, "PASS_WITH_NOTE": 0, "SPEC": 0, "FAIL": 0, "results": []}
    for c in cards:
        ref = reference(c, project)
        r = CardRun(c, project, model_url, model, dry, thinking, thinking_budget, api_key_env)
        res = r.drive(ref)
        out[res["verdict"]] += 1
        out["results"].append({"id": c.id, "card": c.name, **res})
        if res["verdict"] == "FAIL":
            out["stopped_at"] = c.id
            break
    return out


def status(project: Path) -> str:
    rows = [json.loads(l) for l in (project / "ledger.jsonl").read_text().splitlines() if l.strip()] if (project / "ledger.jsonl").exists() else []
    prog = [json.loads(l) for l in (project / "progress.jsonl").read_text().splitlines() if l.strip()] if (project / "progress.jsonl").exists() else []
    done = {}
    for r in rows:
        done[r["id"]] = r["verdict"]
    counts = {v: list(done.values()).count(v) for v in ("PASS", "PASS_WITH_NOTE", "SPEC", "FAIL")}
    cur = prog[-1] if prog else {}
    return "cards %d | PASS %d | NOTE %d | SPEC %d | FAIL %d | last: %s %s %s %s" % (
        len(done), counts["PASS"], counts["PASS_WITH_NOTE"], counts["SPEC"], counts["FAIL"], cur.get("t", "-"), cur.get("id", "-"), cur.get("event", "-"), cur.get("verdict", ""))


# --------------------------------------------------------------------------- cli

def add_parser(p):
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--project", required=True, help="the user's project folder (assets, ledger, progress)")
    r.add_argument("--ids", help="comma separated card ids; default every card in the harness")
    r.add_argument("--model", default="http://127.0.0.1:8188/v1")
    r.add_argument("--model-name", default="bonsai2.5-27b")
    r.add_argument("--thinking", choices=["budget", "off", "low", "high", "max"], default="budget")
    r.add_argument("--thinking-budget", type=int, default=4096)
    r.add_argument("--api-key-env")
    r.add_argument("--dry", action="store_true", help="the harness answers with the card's example (no model)")
    s = sub.add_parser("status")
    s.add_argument("--project", required=True)


def run_cli(a) -> int:
    project = Path(a.project).expanduser().resolve()
    if a.cmd == "status":
        print(status(project))
        return 0
    ids = [x.strip() for x in a.ids.split(",")] if a.ids else None
    out = run_cards(project, ids, a.model, a.model_name, a.dry, a.thinking, a.thinking_budget, a.api_key_env)
    print(json.dumps({k: v for k, v in out.items() if k != "results"}, default=str))
    for r in out["results"]:
        print("%s %s %s %s" % (r["id"], r["card"], r["verdict"], "; ".join(r["faults"])[:160]))
    return 0 if not out["FAIL"] else 1


def register() -> None:
    from blagent import extensions
    extensions.register_command("cards", add_parser, run_cli, help="the asset phase: one card a turn, gates a verdict, the next card")
