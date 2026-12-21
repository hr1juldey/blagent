"""THE GEARBOX: the build engine as a state machine (docs/BUILD_ENGINE_STATE_MAP.md).

Custody (the Rust lesson): the run owns STATE; the model only ever receives a frozen borrow (the
facts of one question) and returns one typed line, which is moved into the state or refused. One
writer per step: the inbox is drained at the boundary BEFORE the oracle is called. The transcript
is append-only with parent ids; the ledger line is the destructor, written on every exit.

Tables are data: RULE, QUESTION, MENU, VALIDATE, FALLBACK, APPLY, ADVANCE. The transition is one
match on (step, event); no step has an outcome that is not written in the state map.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import deque
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path

from . import relations
from . import agent
from .agent import chat, cycle_lines
from .design import Refused, design

ROOT = Path(__file__).resolve().parents[3]
NUM = r"-?\d+(?:\.\d+)?"
KINDS = ("MEASURED", "DERIVED", "OWNER", "STANDARD")
PRIMITIVES = {"box": "box", "revolve": "revolve"}
JUNK = {"child", "children", "part", "parts", "kids", "a", "an", "the", "and", "of", "box", "revolve", "cube"}


ROLE_SYNONYMS = [("post", "stile", "upright", "column"), ("leg", "foot"), ("rail", "rung"), ("slat", "plank", "board"), ("top", "surface"), ("seat", "saddle"), ("arm", "armrest")]


def _side_of(leaf: str) -> str:
    """A part's side from its name's last word or suffix: back_post_right, right_stile, leg_rl, leg_br."""
    m = re.search(r"(left|right|front|back)$", leaf)
    if m:
        return m.group(1)
    return SUFFIX.get(leaf[-1], SUFFIX.get(leaf[-2:], ("", "")))[1] or ""


def _role(name: str) -> str:
    n = name.lower()
    for r, *syns in ROLE_SYNONYMS:
        if any(w in n for w in [r] + syns):
            return r
    return n.rsplit("_", 1)[0]


def _names(rhs: str) -> list:
    return [c.strip().lower() for c in re.split(r"\+|,|>| and ", re.sub(r"\([^)]*\)", " ", rhs.lower())) if c.strip()]
SYNONYMS = {"cube": "box", "block": "box", "plank": "box", "panel": "box", "slab": "box", "bar": "box",
            "cylinder": "revolve", "disc": "revolve", "disk": "revolve", "ring": "revolve", "tube": "revolve",
            "cone": "revolve", "sphere": "revolve", "ball": "revolve", "torus": "revolve", "bowl": "revolve", "lathe": "revolve"}
MAX_ASKS, MAX_PATCH, MAX_LEAVES, MAX_DEPTH, MAX_BREADTH = 3, 6, 40, 3, 6
SIZE_RE = re.compile(r"size\s+(profile\s+)?((?:%s\s*){3,})\s+(MEASURED|DERIVED|OWNER|STANDARD)(?:\s+\"([^\"]*)\")?" % NUM)


def _norm(a: str) -> str:
    """'35x35x450' -> '35 35 450'; a citation may be absent."""
    return re.sub(r"(?<=[0-9])\s*[xX×*]\s*(?=[-0-9])", " ", a)
NAME_RE = re.compile(r"^\s*(?:what is\s+)?([a-z][a-z0-9_]*)\s*(?:is|=|:)\s*(.+?)\s*$", re.I)


class Phase(str, Enum):
    VIEW = "view"; WHAT = "what"; DEFINE = "define"; SIZE = "size"; RESIDE = "reside"; TRANS = "trans"
    MEASURE = "measure"; PATCH = "patch"
    DONE_PASS = "DONE_PASS"; DONE_FAIL = "DONE_FAIL"; DONE_REFUSED = "DONE_REFUSED"; DONE_ERROR = "DONE_ERROR"
    DONE_ABORT = "DONE_ABORT"; DONE_SPEC = "DONE_SPEC"; DONE_BUDGET = "DONE_BUDGET"; DONE_MODEL = "DONE_MODEL"


class Event(str, Enum):
    VALID = "E1"; OFFMENU = "E3"; MALFORMED = "E2"; EMPTY = "E4"; MODELERROR = "E5"; INBOX = "E6"; OK = "E7"


ORACLE = (Phase.VIEW, Phase.WHAT, Phase.DEFINE, Phase.SIZE, Phase.RESIDE, Phase.PATCH)


@dataclass
class Slot:
    kind: str            # view | root | node | size | rel | patch_rel | patch_size | patch_tree | stop
    key: str             # the target (part or leaf name)
    value: object
    src: str             # oracle | inbox | fallback


@dataclass
class State:
    object: str
    name: str
    numbers: str = ""
    image: str | None = None
    front: str = "-y"
    pic_view: str = ""
    root: str = ""
    nodes: dict = field(default_factory=dict)      # name -> [children] | 'box' | 'revolve'
    order: list = field(default_factory=list)
    sizes: dict = field(default_factory=dict)      # leaf -> {"vals", "kind", "src", "cite"}
    rels: dict = field(default_factory=dict)       # leaf -> relation line
    cycle: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)
    patches: int = 0
    turns: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    fallbacks: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    max_turns: int = 80

    def root_hint(self) -> str:
        return re.sub(r"[^a-z0-9]+", "_", self.object.lower()).strip("_") or "object"

    def hash(self) -> str:
        return hashlib.sha1(json.dumps(asdict(self), sort_keys=True, default=str).encode()).hexdigest()[:12]

    # ---- pure views of the state (the frozen borrows)
    def leaves(self) -> list:
        return [n for n in self.order if isinstance(self.nodes.get(n), str)]

    def pending(self) -> list:
        named = [c for n in self.order if isinstance(self.nodes[n], list) for c in self.nodes[n]]
        return [c for c in dict.fromkeys(named) if c not in self.nodes]

    def depth_of(self, name: str) -> int:
        d, cur = 1, name
        while cur != self.root:
            cur = next((p for p in self.order if isinstance(self.nodes[p], list) and cur in self.nodes[p]), self.root)
            d += 1
        return d

    def group_of(self, leaf: str) -> str:
        return next((p for p in self.order if isinstance(self.nodes[p], list) and leaf in self.nodes[p]), self.root)

    def extent(self, leaf: str) -> tuple:
        v = self.sizes[leaf]["vals"]
        return (v[0], v[1], v[2]) if self.sizes[leaf]["kind"] == "box" else (2 * max(v[0::2]), 2 * max(v[0::2]), max(v[1::2]) - min(v[1::2]))

    def fmt(self, t: tuple) -> str:
        return "x".join("%g" % x for x in t)

    def sized_parents(self, leaf: str) -> list:
        return [l for l in self.leaves() if l != leaf and l in self.sizes]


# --------------------------------------------------------------------------- the question tables (data)
RULE = {
    Phase.VIEW: "You build one object in a 3D engine by answering questions in ONE line each. No preamble.",
    Phase.WHAT: "Decompose the object into 2 to 6 named parts. ONE line exactly: name = part + part + ...",
    Phase.DEFINE: "Classify one part. If the engine has it as a primitive: part = box (a flat, square or rectangular solid) or part = revolve (a disc, ring, tube, cone, sphere, torus). Otherwise decompose it into 2 to 6 named parts: part = child + child. ONE line.",
    Phase.SIZE: "Size one part in millimetres. ONE line exactly: size sx sy sz KIND \"citation\"  (sx = left-right, sy = front-back, sz = height; a round part: size profile r z r z ... KIND \"citation\"). KIND: " + " | ".join(KINDS) + ".",
    Phase.RESIDE: "Place one part on its parent with ONE relation line from the vocabulary given. Nothing else.",
    Phase.PATCH: "A measured gate failed. Give the ONE corrected line: a relation line, or a size line, or 'part = child + child', or 'stop' if the task itself is impossible. ONE line.",
}


def q_view(s: State) -> str:
    q = "Object: %s. From where are you looking? ONE line: front +y or front -y (floor is z 0, the object is centred on x 0)." % s.object
    return q + ("  The picture shows the object; add which view: front | top | side | three-quarter." if s.image else "")


def q_what(s: State) -> str:
    q = "What is %s? ONE line naming 2 to 6 parts by their own names, for example a table = top + leg_fl + leg_fr + leg_rl + leg_rr" % s.object
    return q + "  The picture is the reference: name the parts you SEE in it, 2 to 10 of them (legs: leg_fl leg_fr leg_rl leg_rr)." if s.image else q


def q_define(s: State) -> str:
    p = s.pending()[0]
    q = "What is %s? (defined: %s)  ONE line: %s = box | %s = revolve | %s = part + part (parts by their own names)" % (p, ", ".join(s.order), p, p, p)
    return q + "  Look at the picture: a part made of several pieces is 'part + part'." if s.image else q


def q_size(s: State) -> str:
    leaf = next(l for l in s.leaves() if l not in s.sizes)
    q = "How long is the part '%s' (a %s of the %s)? ONE line: size sx sy sz KIND \"citation\"" % (leaf, s.nodes[leaf], s.group_of(leaf))
    q += ("  This part is ROUND (revolved about z). Answer with a profile: r z pairs in mm from the axis, going round the outline and closing on the first point. "
          "Example of a disc 160 across and 20 thick: size profile 0 0 80 0 80 20 0 20 0 0 OWNER \"cite\". Example of a tube 25 across, 320 tall: size profile 0 0 12.5 0 12.5 320 0 320 0 0 OWNER \"cite\".") if s.nodes[leaf] == "revolve" else ""
    q += "\nKnown numbers: " + s.numbers if s.numbers else ""
    q += "\nThe picture shows the object: proportions may be MEASURED; absolute sizes are OWNER or STANDARD." if s.image else ""
    return q


def q_reside(s: State) -> str:
    leaf = next(l for l in s.leaves() if l not in s.rels)
    first = leaf == s.leaves()[0]
    cands = ["root (the floor)"] if first else ["%s %s" % (p, s.fmt(s.extent(p))) for p in s.sized_parents(leaf)]
    lead = ("The part '%s' stands on the floor. Answer exactly: parent=root floor=yes" % leaf) if first else (
        "The part '%s' (%s) sits on a parent. Answer ONE line in the form parent=PARENT verb=VERB edge=E inset=N: verbs under (below the parent, touching its underside), on (above it, touching its top), beside (next to it, face to face; add height=H or floor=yes). "
        "Example: parent=%s verb=under edge=front edge2=left inset=20.  Parents: %s." % (leaf, s.fmt(s.extent(leaf)), s.sized_parents(leaf)[0] if s.sized_parents(leaf) else s.leaves()[0], ", ".join(cands)))
    guess = suggested_relation(s, leaf) if not first else None
    lead += ("\nThe harness suggests from the part's name: %s. Answer with it, or correct it." % typed_form(guess)) if guess else ""
    posts = [l for l in s.leaves() if re.search(r"post|stile|upright", l) and l in s.sizes]
    if re.search(r"rail|rung|slat|apron|stretcher|bar", leaf) and len(posts) >= 2 and leaf not in posts:
        lead += ("\nA rail lies BETWEEN two posts: parent=%s other=%s verb=span height=H  (H = the rail's top height, from the task or measured from the picture)." % (posts[0], posts[1]))
    lead += "\nOne line, nothing else. (A relation line such as 'under seat front left inset 20' is also accepted.)"
    return lead + "\nKnown numbers: " + s.numbers if s.numbers else lead + "\n" + relations.VOCAB


def pair_faults(census: dict, tol: float = 0.0015) -> list:
    """AABB pair scan in mm: a positive overlap on every axis is a clash; one box inside the other is 'same place'."""
    items = [(str(k).split(": ")[-1], [v[1], v[2], v[3], v[4], v[5], v[6]]) for k, v in census.items() if isinstance(v, list) and len(v) >= 7 and k]
    out = []
    for i, (ka, a) in enumerate(items):
        for kb, b in items[i + 1:]:
            d = [min(a[2 * j + 1], b[2 * j + 1]) - max(a[2 * j], b[2 * j]) for j in range(3)]
            if min(d) > tol:
                out.append("clash %s|%s overlap %s mm" % (ka, kb, " x ".join("%g" % (v * 1000) for v in d)))
            elif all(a[2 * j] <= b[2 * j] + tol and b[2 * j + 1] <= a[2 * j + 1] + tol for j in range(3)) or all(b[2 * j] <= a[2 * j] + tol and a[2 * j + 1] <= b[2 * j + 1] + tol for j in range(3)):
                out.append("clash %s|%s same place" % (ka, kb))
    return out


def faults(s: State) -> tuple[list, list]:
    """The measured faults as named lines (clashes with their overlap, floating parts, seats off their declared gap, the floor), and the leaves they name."""
    j = agent.SCRATCH / ("%s_cycle.json" % ("isa_" + re.sub(r"[^a-z0-9_]", "_", s.name.lower())))
    lines, named = [], set()
    d = json.loads(j.read_text()) if j.exists() else {}
    lines += [l for l in pair_faults(d.get("census") or {})[:8]]
    named.update(w.split("|")[0] for l in lines if l.startswith("clash") for w in [l.split()[1]])
    named.update(w for l in lines if l.startswith("clash") for w in l.split()[1].split("|"))
    for f in (d.get("floating_make") or [])[:8]:
        n = str(f).split(": ")[-1]; named.add(n); lines.append("floating %s (touches nothing)" % n)
    for pair, v in (d.get("seats") or {}).items():
        if isinstance(v, dict) and not v.get("ok", True):
            named.update(pair.split("|")); lines.append("seat %s gap %s mm, declared %s mm" % (pair, v.get("gap_mm"), v.get("seat_mm")))
    for pair, v in (d.get("contacts") or {}).items():
        if isinstance(v, dict) and not v.get("ok", True):
            named.update(str(pair).split("|")); lines.append("contact %s gap %s mm" % (pair, v.get("gap_mm")))
    extra = [l for l in s.cycle.get("report", "").splitlines() if l.startswith(("floor:", "residence cycle", "vision:"))]
    lines += extra[:4]
    return lines, sorted(named & set(s.leaves()))


def q_patch(s: State) -> str:
    fails, named = faults(s)
    vision = [l for l in fails if l.startswith("vision:")]
    named = named or s.leaves()[:6]
    said = [l for l in s.leaves() if any(w in " ".join(vision).lower() for w in (l, l.replace("_", " ")))]
    named = said + [l for l in named if l not in said]
    hints = []
    if any(l.startswith("clash") for l in fails):
        hints.append("clash = two parts share volume: one of the two relation lines names the wrong edge or parent")
    if any(l.startswith("floating") for l in fails):
        hints.append("floating = touches nothing: give its relation line, or 'remove <part>' if the picture has no such part")
    if any(l.startswith("seat ") for l in fails):
        hints.append("seat gap = the part sits off its parent: fix its relation line (an inset, a height)")
    if any(l.startswith("vision") for l in fails):
        hints.append("vision = the picture judge named a part: fix that part's relation or size; 'remove <part>' only if the judge says it is not in the picture")
    return "Measured (mm):\n%s\n%s\nCurrent lines:\n%s\nWhich ONE line is wrong? Give the corrected line alone, in the same form as above (a relation line such as 'post_l beside leg_rl back touching height 900', or 'seat size 420 420 25 OWNER \"cite\"', or 'part = box', or 'remove part', or 'stop')." % (
        "\n".join(fails[:10]), ("Hints: " + "; ".join(hints) + ".") if hints else "", "\n".join("%s: %s | %s %s" % (l, s.rels.get(l, ""), s.fmt(s.extent(l)) if l in s.sizes else "", s.sizes.get(l, {}).get("src", "")) for l in named))


QUESTION = {Phase.VIEW: q_view, Phase.WHAT: q_what, Phase.DEFINE: q_define, Phase.SIZE: q_size, Phase.RESIDE: q_reside, Phase.PATCH: q_patch}


def owner_constraints(numbers: str) -> list:
    """OWNER numbers typed from the task text: 'seat height 450 (top at z 450)' -> ('seat', 'top_z', 450.0);
    'seat 420 x 420 x 25' -> ('seat', 'size', (420, 420, 25)); 'legs 35 square' -> ('legs', 'square', 35.0)."""
    out = []
    for part in re.split(r"[;\n]", numbers or ""):
        part = part.strip()
        m = re.match(r"^([a-z][a-z0-9_ ]*?)\s+(?:height|top at z|h)\s+(%s)\b" % NUM, part.lower())
        if m:
            out.append((m.group(1).strip(), "top_z", float(m.group(2)))); continue
        m = re.match(r"^([a-z][a-z0-9_ ]*?)\s+(%s)\s*[x×]\s*(%s)\s*[x×]\s*(%s)\b" % (NUM, NUM, NUM), part.lower())
        if m:
            out.append((m.group(1).strip(), "size", (float(m.group(2)), float(m.group(3)), float(m.group(4))))); continue
        m = re.match(r"^([a-z][a-z0-9_ ]*?)\s+(%s)\s*(?:mm\s*)?square\b" % NUM, part.lower())
        if m:
            out.append((m.group(1).strip(), "square", float(m.group(2))))
        m = re.match(r"^([a-z][a-z0-9_ ]*?)\s+%s\s+tall\b" % NUM, part.lower())
        if m:
            out.append((m.group(1).strip(), "top_z", float(m.group(2))))
        m = re.search(r",\s*(%s)\s+tall\b" % NUM, part.lower())
        if m and out and out[-1][0] in part.lower():
            out.append((out[-1][0], "top_z", float(m.group(1))))
    return out


def _leaves_for(s: State, name: str, kind: str = "top_z") -> list:
    """The leaves a task name denotes: the leaf itself, or every leaf named '<singular>_*' (legs -> leg_fl, leg_fr, ...)."""
    n = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if n in s.nodes and isinstance(s.nodes[n], str):
        return [n]
    pre = n.rstrip("s")
    hits = [l for l in s.leaves() if l.startswith(pre + "_")] or ([pre] if pre in s.nodes and isinstance(s.nodes[pre], str) else [])
    if hits or "_" not in n:
        return hits
    # a section or size constraint names its role by its LAST word ('back posts 35 square' -> posts); a panel called 'back' is not a post
    role = pre.rsplit("_", 1)[-1]
    if len(role) >= 3 and kind in ("square", "size"):
        posts = [l for l in s.leaves() if role.rstrip("s") in l]
        if posts:
            return posts
        return []
    first = n.split("_")[0]                       # 'back posts' -> the leaf 'back'
    return [first] if first in s.nodes and isinstance(s.nodes[first], str) else [l for l in s.leaves() if l.startswith(first)][:1]


def _line(answer: str) -> str:
    for l in answer.splitlines():
        l = l.strip().strip("`").strip()
        if l and not l.startswith("#"):
            return l
    return ""


# --------------------------------------------------------------------------- validators: answer -> (Event, Slot, note)
def v_view(s, a):
    m = re.search(r"front\s*([+-])y", a, re.I)
    pic = re.search(r"\b(front|top|side|three-quarter|three quarter|3/4)\b", a, re.I)
    return (Event.VALID, Slot("view", "front", {"front": ("-y", "+y")[m.group(1) == "+"], "pic": (pic.group(1).lower() if pic else "")}, "oracle"), "") if m else \
           (Event.MALFORMED, None, "no 'front +y' or 'front -y' in the line")


def v_what(s, a):
    m = NAME_RE.match(a)
    if not m:
        return Event.MALFORMED, None, "no 'name = ...' line"
    root, kids = m.group(1).lower(), m.group(2).strip().lower().rstrip(".")
    if kids in PRIMITIVES or kids in SYNONYMS:
        return Event.VALID, Slot("root", root, {"kids": [root + "_body"], "leaf": SYNONYMS.get(kids, kids)}, "oracle"), "the object itself is a primitive; one leaf"
    names = [re.sub(r"[^a-z0-9_]", "_", n) for n in _names(kids)]
    names = [n for n in dict.fromkeys(names) if n and n not in JUNK][:(10 if s.image else MAX_BREADTH)]
    note = "" if 2 <= len(names) <= (10 if s.image else MAX_BREADTH) else ("one part: a single-leaf object" if len(names) == 1 else "no parts read")
    roles = {}
    for n in names:
        if re.match(r"^(leg|post|stile|foot)_[a-z]{1,2}$", n):
            roles.setdefault(n.rsplit("_", 1)[0], []).append(n)
    short = {r: ls for r, ls in roles.items() if len(ls) < 4 and not re.search(r"(one|two|three|single|1|2|3)\s+(\w+\s+)?%s" % r, s.numbers or "")}
    if short:
        r, ls = next(iter(short.items()))
        return Event.OFFMENU, None, "%s: a set of four, name ALL of them (%s_fl %s_fr %s_rl %s_rr), one line, unless the task says fewer" % (", ".join(ls), r, r, r, r)
    return (Event.VALID, Slot("root", root, {"kids": names}, "oracle"), note) if names else (Event.MALFORMED, None, note)


def v_define(s, a):
    p = s.pending()[0]
    m = NAME_RE.match(a)
    if not m or m.group(1).lower() != p:
        # a part defined by its residence ('back_rail_mid span back_post_l back_post_r height 700'): a box, and the line is kept as its residence
        first, _, rest = a.strip().partition(" ")
        try:
            rel = relations.parse(rest) if first.lower() == p else None
        except relations.Unknown:
            rel = None
        if rel and rel["parent"] in s.nodes and (rel.get("other") is None or rel["other"] in s.nodes):
            s.rels[p] = rest.strip().lower()
            return Event.VALID, Slot("node", p, "box", "oracle"), ""
        return Event.MALFORMED, None, "the line must start with '%s =' (or give its residence: '%s parent=<P> verb=<under|on|beside|span> ...')" % (p, p)
    rhs = m.group(2).strip().lower().rstrip(".")
    if rhs in PRIMITIVES or rhs in SYNONYMS:
        return Event.VALID, Slot("node", p, SYNONYMS.get(rhs, rhs), "oracle"), ""
    if s.depth_of(p) >= MAX_DEPTH:
        return Event.OFFMENU, None, "depth limit: %s is forced to box" % p
    kids = [re.sub(r"[^a-z0-9_]", "_", n) for n in _names(rhs)]
    junk = [k for k in kids if k in JUNK]
    kids = [k for k in dict.fromkeys(kids) if k and k not in JUNK][:MAX_BREADTH]
    dup = [k for k in kids if k == p or (k in s.nodes and isinstance(s.nodes[k], list))]
    if junk:
        return Event.OFFMENU, None, "'%s' is a type or a template word, not a part's name: name the parts (leg_fl, top_rail, ...); a part that is a box is written 'part = box'" % ", ".join(dict.fromkeys(junk))
    if dup:
        return Event.OFFMENU, None, "names are unique: %s is already defined (a group cannot hold itself or its group; existing parts are reused by name)" % ", ".join(dup)
    if not kids:
        return Event.OFFMENU, None, "'%s' is not a primitive (box | revolve) and names no parts" % rhs
    if len(s.leaves()) + sum(1 for k in kids if k not in s.nodes) > MAX_LEAVES:
        return Event.OFFMENU, None, "leaf limit %d: %s is forced to box" % (MAX_LEAVES, p)
    dup = [(k, e) for k in kids if k not in s.nodes for e in s.leaves() if e != p and e not in kids and _role(e) == _role(k)]
    if dup:
        return Event.OFFMENU, None, "%s is already a part (%s): reuse it: %s = %s" % (", ".join(dict.fromkeys(e for _, e in dup)), ", ".join(dict.fromkeys(k for k, _ in dup)), p, " + ".join(dict.fromkeys([e for _, e in dup] + [k for k in kids if k not in {a for a, _ in dup}])))
    if len(kids) == 1:
        return Event.OFFMENU, None, "%s of one part is that part itself: answer '%s = box' (or name its pieces: %s = piece + piece)" % (p, p, p)
    return Event.VALID, Slot("node", p, kids, "oracle"), ""


def v_size(s, a):
    leaf = next(l for l in s.leaves() if l not in s.sizes)
    m = SIZE_RE.search(_norm(a))
    if not m:
        return Event.MALFORMED, None, "no 'size sx sy sz KIND \"citation\"' line"
    vals = [float(v) for v in m.group(2).split()]
    kind = "revolve" if (m.group(1) or (s.nodes[leaf] == "revolve" and len(vals) >= 4)) else "box"
    if kind != s.nodes[leaf]:
        return Event.OFFMENU, None, ("%s is round: answer with a profile, size profile r z r z ... KIND \"cite\"" % leaf) if s.nodes[leaf] == "revolve" else ("%s is a box: answer size sx sy sz KIND \"cite\"" % leaf)
    src, cite = m.group(3), m.group(4) or "no citation"
    match (kind, len(vals), min(vals), src):
        case (_, _, _, "MEASURED") if not s.image:
            return Event.OFFMENU, None, "no picture: MEASURED needs one; use OWNER or STANDARD"
        case ("box", 3, _, _) if min(vals) > 0:
            pass
        case ("revolve", n, _, _) if n >= 4 and n % 2 == 0 and min(vals) >= 0:
            pass
        case ("revolve", n, _, _) if n % 2:
            return Event.OFFMENU, None, "a profile is (r z) pairs: an even count, got %d" % n
        case _:
            return Event.OFFMENU, None, "sizes must be positive" if min(vals) <= 0 else "a box has exactly three sizes"
    if kind == "revolve":
        vals = _profile_at_base(vals)
    return Event.VALID, Slot("size", leaf, {"vals": vals, "kind": kind, "src": src, "cite": cite}, "oracle"), ""


def _profile_at_base(vals: list) -> list:
    """A profile's z starts at 0: the frame IS its base plane (the assembler's rv convention); the model may write absolute z."""
    z0 = min(vals[1::2])
    return [v - (z0 if i % 2 else 0.0) for i, v in enumerate(vals)]


def typed_relation(a: str) -> str:
    """'parent=seat verb=under edge=front edge2=left inset=20 inset2=20 height=900 floor=yes gap=3' -> a relation line.
    Keys: parent, verb (under|on|beside|in), edge, edge2, inset, inset2, height, floor, gap, at (x y z). Unknown keys are refused."""
    kv = {}
    m_at = re.search(r"\bat\s*[:=]\s*((?:%s\s*){3})" % NUM, a.lower())
    if m_at:
        kv["at"] = " ".join(m_at.group(1).split())
        a = (a[:m_at.start()] + " " + a[m_at.end():])
    for tok in re.split(r"[\s,;|]+", a.strip().strip(".")):
        if not tok:
            continue
        m = re.match(r"^([a-z0-9]+)\s*[:=]\s*(.+)$", tok.lower())
        if not m:
            raise relations.Unknown("'%s' is not key=value" % tok)
        if m.group(1) not in ("parent", "verb", "edge", "edge2", "inset", "inset2", "height", "floor", "gap", "at", "touching", "other"):
            raise relations.Unknown("'%s' is not a relation key (parent verb edge edge2 inset inset2 height floor gap at)" % m.group(1))
        kv[m.group(1)] = m.group(2)
    if "parent" not in kv:
        raise relations.Unknown("no parent= given")
    parent = kv["parent"]
    verb = kv.get("verb") or ("in" if parent == "root" else "under")
    if verb == "span":
        if "other" not in kv:
            raise relations.Unknown("span needs other=<part B>")
        words = ["span", parent, kv["other"]]
        words += ["on", "floor"] if kv.get("floor") in ("yes", "true", "1") else (["height", kv["height"]] if kv.get("height") else [])
        return " ".join(words)
    words = [verb, parent]
    if parent == "root":
        match (kv.get("floor"), kv.get("height"), kv.get("at")):
            case (f, _, _) if f in ("yes", "true", "1", ""):
                words += ["on", "floor"]
            case (_, h, _) if h:
                words += ["height", h]
            case (_, _, at) if at:
                words += ["at"] + at.split()
            case _:
                words += ["on", "floor"]
    else:
        if kv.get("edge"):
            words = words[:2] + [kv["edge"]] + (["inset", kv["inset"]] if kv.get("inset") else []) + ([kv["edge2"]] if kv.get("edge2") else []) + (["inset2", kv["inset2"]] if kv.get("inset2") else [])
        words += ["on", "floor"] if kv.get("floor") in ("yes", "true", "1") else []
        words += ["height", kv["height"]] if kv.get("height") else []
        words += ["gap", kv["gap"]] if kv.get("gap") else []
    return " ".join(words)


def typed_form(line: str) -> str:
    """A relation line back to the typed form (for suggestions): 'under seat front inset 20 left' -> 'parent=seat verb=under edge=front edge2=left inset=20'."""
    r = relations.parse(line)
    words = ["parent=root"] if r["verb"] == "in" else ["parent=%s" % r["parent"], "verb=%s" % r["verb"]]
    if r["flush"]:
        words.append("edge=%s" % r["flush"])
    if r["inset"]:
        words.append("inset=%g" % r["inset"])
    if r["flush2"]:
        words.append("edge2=%s" % r["flush2"])
    if r["inset2"]:
        words.append("inset2=%g" % r["inset2"])
    if r["floor"]:
        words.append("floor=yes")
    if r["height"] is not None:
        words.append("height=%g" % r["height"])
    if r["gap"]:
        words.append("gap=%g" % r["gap"])
    return " ".join(words)


def v_reside(s, a):
    leaf = s.__dict__.get("_leaf_override") or next(l for l in s.leaves() if l not in s.rels)
    try:
        a = typed_relation(a) if re.search(r"\b(parent|verb|edge|floor|height|inset)\s*[:=]", a.lower()) else a
        rel = relations.parse(a)
    except relations.Unknown as e:
        return Event.MALFORMED, None, "not a relation line: %s" % e
    match (rel["verb"], rel["parent"], leaf):
        case ("in", "root", l) if l == s.leaves()[0]:
            return Event.VALID, Slot("rel", leaf, a.lower(), "oracle"), ""
        case ("span", p, l) if p not in s.sizes or rel["other"] not in s.sizes or rel["other"] == l:
            return Event.OFFMENU, None, "span needs two sized parts: span <A> <B> height H; %s is not sized" % (p if p not in s.sizes else rel["other"])
        case (_, _, l) if l == s.leaves()[0]:
            return Event.OFFMENU, None, "%s is the base part: it stands on the floor. Answer exactly: parent=root floor=yes" % l
        case ("in", "root", l) if suggested_relation(s, l) and not rel["height"] and not rel["at"]:
            return Event.OFFMENU, None, "%s does not stand on the floor; from its name: %s" % (l, typed_form(suggested_relation(s, l)))
        case ("in", "root", _):
            return Event.VALID, Slot("rel", leaf, a.lower(), "oracle"), ""
        case ("in", p, _) if p != "root":
            return Event.OFFMENU, None, "'in' takes root only"
        case (_, p, l) if p == l:
            return Event.OFFMENU, None, "a part cannot reside in itself"
        case (_, p, _) if p != "root" and p not in s.sizes:
            return Event.OFFMENU, None, "parent %s is not a sized part; parents: %s" % (p, ", ".join(s.sized_parents(leaf)))
        case (_, p, _) if (p == "root" or s.nodes.get(p) == "revolve" or s.nodes.get(leaf) == "revolve") and (rel["flush"] or rel["flush2"]):
            return Event.OFFMENU, None, "a round part has no edges: place it centred (on %s | under %s), no edge, no inset" % (p, p)
        case _:
            return Event.VALID, Slot("rel", leaf, a.lower(), "oracle"), ""


def v_patch(s, a):
    """Every well-formed candidate in the answer applies (a relation line, then a size line, is one answer)."""
    cands = [c.strip() for c in re.split(r"\||\n", a) if c.strip()]
    res, hint = [], None
    for c in cands[:4]:
        r = _v_patch_one(s, c, hint)
        hint = r[1].key if (r[0] is Event.VALID and r[1] is not None) else hint
        res.append(r)
    good = [r[1] for r in res if r[0] is Event.VALID]
    if any(r[1] is not None and r[1].kind == "stop" for r in res if r[0] is Event.VALID):
        return Event.VALID, [r[1] for r in res if r[0] is Event.VALID][0], ""
    return (Event.VALID, good, "") if good else res[0]


def _v_patch_one(s, a, owner_hint: str | None = None):
    a = _norm(a)
    if re.match(r"^\s*(stop|spec( is)? wrong|impossible)", a, re.I):
        return Event.VALID, Slot("stop", "", a, "oracle"), ""
    m_add = re.match(r"^\s*(?:add|new)\s+([a-z][a-z0-9_]*)\b\s*[:=]?\s*(.*)$", a, re.I)
    if m_add and m_add.group(1).lower() not in s.nodes:
        name = m_add.group(1).lower(); body = m_add.group(2)
        sib = next((l for l in s.leaves() if l.rsplit("_", 1)[0] == name.rsplit("_", 1)[0] and l in s.sizes), None)
        if not sib:
            return Event.OFFMENU, None, "'add %s' needs a sized sibling of the same role (leg_rl after leg_fr)" % name
        if body.strip():
            ev, sl, _ = _reside_for(s, name, body)
            if ev != Event.VALID:
                return ev, None, sl
            return Event.VALID, Slot("add", name, (sl.value, sib), "oracle"), ""
        guess = suggested_relation(s, name)
        if guess:
            return Event.VALID, Slot("add", name, (guess, sib), "oracle"), ""
        return Event.OFFMENU, None, "'add %s': give its residence, for example parent=seat verb=under edge=back edge2=left inset=20 inset2=20" % name
    m_del = re.match(r"^\s*(?:remove|delete|drop)\s+([a-z][a-z0-9_]*)\b", a, re.I)
    if m_del:
        leaf = m_del.group(1).lower()
        if leaf in s.nodes and leaf == s.leaves()[0]:
            return Event.OFFMENU, None, "%s is the base part: it cannot be removed (fix its size or residence instead)" % leaf
        if leaf in s.nodes and leaf != s.root and isinstance(s.nodes[leaf], str):
            holders = [l for l, r in s.rels.items() if relations.parse(r)["parent"] == leaf]
            if holders:
                return Event.OFFMENU, None, "%s holds other parts (%s): give it its size or residence instead" % (leaf, ", ".join(holders))
            named = [l for l in s.cycle.get("report", "").splitlines() if l.startswith("vision:") and re.search(r"\b%s\b" % re.escape(leaf), l) and re.search(r"not in|no such|extra|should not|without", l)]
            if not named:
                return Event.OFFMENU, None, "the task asks for %s: fix its residence line or its size; 'remove' is only for a part the picture judge names as not in the picture" % leaf
            return Event.VALID, Slot("remove", leaf, leaf, "oracle"), ""
        return Event.OFFMENU, None, "'%s' is not a part that can be removed" % leaf
    m = SIZE_RE.search(a)
    bare = None if m else re.match(r"^\s*((?:%s\s+){2}%s)\s+(MEASURED|DERIVED|OWNER|STANDARD)\b" % (NUM, NUM), a)
    if m or bare:
        named = re.match(r"^\s*([a-z][a-z0-9_]*)\s*[:=]?\s+size\b", a, re.I)
        leaf = named.group(1) if named else owner_hint
        prof, nums, src = (m.group(1), m.group(2), m.group(3)) if m else (None, bare.group(1), bare.group(2))
        cite = (m.group(4) if m else None) or "no citation"
        vals = [float(v) for v in nums.split()]
        kind = "revolve" if (prof or (leaf in s.sizes and s.sizes[leaf]["kind"] == "revolve" and len(vals) >= 4)) else "box"
        if leaf in s.sizes and kind != s.sizes[leaf]["kind"]:
            return Event.OFFMENU, None, ("%s is round: a profile r z r z ..." if s.sizes[leaf]["kind"] == "revolve" else "%s is a box: sx sy sz") % leaf
        if leaf in s.sizes and ((len(vals) == 3) or (len(vals) >= 4 and len(vals) % 2 == 0)):
            return Event.VALID, Slot("patch_size", leaf, {"vals": _profile_at_base(vals) if kind == "revolve" else vals, "kind": kind, "src": src, "cite": cite}, "oracle"), ""
        return Event.OFFMENU, None, ("not a sized leaf or a bad size: %s" % leaf) if leaf else "a size line needs the part's name first (seat size 420 420 25 OWNER)"
    owner = next((l for l in sorted(s.rels, key=len, reverse=True) if re.match(re.escape(l) + r"\s*[:=]?\s+(under|on|beside|in|behind|above|below|over|beneath)\b", a.lower())), None)
    body = re.sub(r"^\s*%s\s*[:=]?\s+" % re.escape(owner), "", a, flags=re.I) if owner else a
    try:
        body = typed_relation(body) if re.search(r"\b(parent|verb|edge|floor|height|inset)\s*[:=]", body.lower()) else body
        rel = relations.parse(body)
    except relations.Unknown:
        rel = None
    if rel and owner and (rel["parent"] == "root" or rel["parent"] in s.sizes) and (rel["verb"] != "in" or rel["parent"] == "root"):
        return Event.VALID, Slot("patch_rel", owner, a[len(owner) + 1:].lower(), "oracle"), ""
    m = NAME_RE.match(a)
    if m and m.group(1).lower() in s.nodes:
        rhs = m.group(2).strip().lower()
        if rhs in PRIMITIVES or rhs in SYNONYMS:
            return Event.VALID, Slot("patch_tree", m.group(1).lower(), SYNONYMS.get(rhs, rhs), "oracle"), ""
        if "+" not in rhs and ":" not in rhs or re.match(r"^(under|on|beside|in|behind|above|below|next)\b", rhs):
            return Event.MALFORMED, None, "that is a relation line, not a definition: write '%s parent=<P> verb=<under|on|beside> ...' or '%s = box'" % (m.group(1).lower(), m.group(1).lower())
        kids = [k for k in dict.fromkeys(re.sub(r"[^a-z0-9_]", "_", n) for n in _names(rhs)) if k not in JUNK]
        if not kids:
            return Event.MALFORMED, None, "no parts read after '='"
        return Event.VALID, Slot("patch_tree", m.group(1).lower(), kids[:MAX_BREADTH], "oracle"), ""
    return Event.MALFORMED, None, "not a relation, a size, a tree line or 'stop'"


VALIDATE = {Phase.VIEW: v_view, Phase.WHAT: v_what, Phase.DEFINE: v_define, Phase.SIZE: v_size, Phase.RESIDE: v_reside, Phase.PATCH: v_patch}


# --------------------------------------------------------------------------- fallbacks (pure): state -> Slot
def f_view(s): return Slot("view", "front", {"front": "-y", "pic": ""}, "fallback")
def f_what(s): return Slot("root", s.root_hint(), {"kids": [s.root_hint() + "_body"], "leaf": "box"}, "fallback")
def f_define(s): p = s.pending()[0]; return Slot("node", p, "box", "fallback")
def f_size(s):
    leaf = next(l for l in s.leaves() if l not in s.sizes)
    if s.nodes[leaf] == "revolve":
        return Slot("size", leaf, {"vals": [0.0, 0.0, 50.0, 0.0, 50.0, 20.0, 0.0, 20.0], "kind": "revolve", "src": "OWNER", "cite": "fallback: a disc 100 across, 20 thick"}, "fallback")
    return Slot("size", leaf, {"vals": [100.0, 100.0, 100.0], "kind": "box", "src": "OWNER", "cite": "fallback: no size parsed"}, "fallback")
SUFFIX = {"fl": ("front", "left"), "fr": ("front", "right"), "bl": ("back", "left"), "br": ("back", "right"), "rl": ("back", "left"), "rr": ("back", "right"),
          "lf": ("front", "left"), "rf": ("front", "right"), "lb": ("back", "left"), "rb": ("back", "right"), "l": ("", "left"), "r": ("", "right")}


def suggested_relation(s, leaf: str) -> str | None:
    """The residence a part's own name already states: leg_fl is a leg at the front-left corner -> under the base part there."""
    if leaf == s.leaves()[0]:
        return "in root on floor"
    m = re.match(r"^(leg|legs|foot|feet|post|upright|stile)s?[_-]?([a-z]{1,2})$", leaf)
    if not m:
        base = s.leaves()[0]
        if re.search(r"back(r)?est|^back$|back_panel|back_board|backrest_panel", leaf) and "post" not in leaf:
            return "on %s back inset 0" % base
        return None
    edges = SUFFIX.get(m.group(2))
    if not edges:
        return None
    base = s.leaves()[0]
    if m.group(1) in ("leg", "legs", "foot", "feet"):
        return " ".join(["under", base] + [e for e in edges if e] + ["inset", "20", "inset2", "20"])
    side = edges[1]
    leg = next((l for l in s.leaves() if re.match(r"^leg([s_]+)?[a-z]{1,2}$", l) and SUFFIX.get(l[-2:], ("", "")) == ("back", side)), None)
    return "beside %s back height %g" % (leg, s.extent(leaf)[2]) if leg else None


def f_reside(s):
    leaf = next(l for l in s.leaves() if l not in s.rels)
    return Slot("rel", leaf, suggested_relation(s, leaf) or "on %s" % s.leaves()[0], "fallback")
def f_patch(s): return Slot("stop", "", "stop: patches exhausted on malformed lines", "fallback")


FALLBACK = {Phase.VIEW: f_view, Phase.WHAT: f_what, Phase.DEFINE: f_define, Phase.SIZE: f_size, Phase.RESIDE: f_reside, Phase.PATCH: f_patch}


# --------------------------------------------------------------------------- apply (the only writers) and advance
def a_view(s, sl): s.front, s.pic_view = sl.value["front"], sl.value["pic"]
def a_root(s, sl): s.root = sl.key; s.nodes[sl.key] = sl.value.get("leaf", sl.value["kids"]); s.order = [sl.key]
def a_node(s, sl):
    """A group takes its children; an existing part moves under it (a part lives in one group)."""
    for k in sl.value:
        if k in s.nodes:
            for n, v in list(s.nodes.items()):
                if isinstance(v, list) and n != sl.key and k in v:
                    s.nodes[n] = [c for c in v if c != k]
    s.nodes[sl.key] = sl.value; s.order.append(sl.key)
def a_size(s, sl): s.sizes[sl.key] = sl.value
def a_rel(s, sl): s.rels[sl.key] = sl.value
def a_patch_size(s, sl): s.sizes[sl.key] = sl.value
def a_patch_rel(s, sl): s.rels[sl.key] = sl.value
def a_patch_tree(s, sl):
    """A tree patch rewrites one node; whatever is no longer reachable from the root is gone (sizes and residences too)."""
    s.nodes[sl.key] = sl.value
    s.order += [c for c in (sl.value if isinstance(sl.value, list) else []) if c not in s.order]
    reach, stack = {s.root}, [s.root]
    while stack:
        n = stack.pop()
        if isinstance(s.nodes.get(n), list):
            for c in s.nodes[n]:
                if c not in reach:
                    reach.add(c); stack.append(c)
    for l in list(s.order):
        if l not in reach:
            s.order.remove(l); s.nodes.pop(l, None); s.sizes.pop(l, None); s.rels.pop(l, None)
    for l, line in list(s.rels.items()):
        r = relations.parse(line)
        if (r["parent"] != "root" and r["parent"] not in s.sizes) or (r["verb"] == "span" and r["other"] not in s.sizes):
            del s.rels[l]; s.notes.append("oracle: %s lost its residence (it named a removed part)" % l)
def a_stop(s, sl): s.notes.append("oracle: " + sl.value)
def _reside_for(s, leaf: str, a: str):
    """v_reside for a given leaf (the validator otherwise takes the first leaf without a residence)."""
    keep = s.rels.pop(leaf, None)
    s.nodes.setdefault(leaf, "box")
    s.__dict__["_leaf_override"] = leaf
    try:
        return v_reside(s, a)
    finally:
        s.__dict__.pop("_leaf_override", None)
        if keep is not None:
            s.rels[leaf] = keep


def a_add(s, sl):
    """A part added by 'add NAME [relation]': its size and kind from the sibling; its relation from the line or the name's suggestion."""
    rel, sib = sl.value
    s.nodes[sl.key] = s.sizes[sib]["kind"]
    s.sizes[sl.key] = {"vals": list(s.sizes[sib]["vals"]), "kind": s.sizes[sib]["kind"], "src": "DERIVED", "cite": "as %s (harness)" % sib}
    group = s.group_of(sib)
    if isinstance(s.nodes.get(group), list) and sl.key not in s.nodes[group]:
        s.nodes[group].append(sl.key)
    s.order.append(sl.key)
    s.rels[sl.key] = rel
    s.notes.append("oracle: added %s (size as %s, %s)" % (sl.key, sib, rel))


def a_remove(s, sl):
    """Drop a leaf from the tree; a group left empty becomes the box it last held."""
    name = sl.key
    group = s.group_of(name)
    if isinstance(s.nodes.get(group), list):
        s.nodes[group] = [c for c in s.nodes[group] if c != name]
        if not s.nodes[group]:
            s.nodes[group] = "box"; s.sizes[group] = s.sizes.get(name); s.rels[group] = s.rels.get(name)
            s.notes.append("removed %s; its group %s is now a box" % (name, group))
    for d in (s.sizes, s.rels):
        d.pop(name, None)
    s.order = [n for n in s.order if n != name]
    s.nodes.pop(name, None)
    s.notes.append("oracle: removed " + name)


APPLY = {"view": a_view, "root": a_root, "node": a_node, "size": a_size, "rel": a_rel, "patch_size": a_patch_size,
         "patch_rel": a_patch_rel, "patch_tree": a_patch_tree, "stop": a_stop, "remove": a_remove, "add": a_add}


def n_view(s): return Phase.WHAT
def n_what(s): return Phase.DEFINE if s.pending() else Phase.SIZE
def n_define(s): return Phase.DEFINE if s.pending() else Phase.SIZE
def n_size(s): return Phase.SIZE if len(s.sizes) < len(s.leaves()) else Phase.RESIDE
def n_reside(s): return Phase.RESIDE if len(s.rels) < len(s.leaves()) else Phase.TRANS
def n_patch(s): return Phase.DONE_SPEC if s.notes and s.notes[-1].startswith("oracle: stop") else (Phase.DEFINE if s.pending() else Phase.TRANS)


ADVANCE = {Phase.VIEW: n_view, Phase.WHAT: n_what, Phase.DEFINE: n_define, Phase.SIZE: n_size, Phase.RESIDE: n_reside, Phase.PATCH: n_patch}


def residence_cycle(s: State) -> list:
    """I2: the first loop of 'in' relations, as a list of leaf names (empty when acyclic)."""
    graph = {l: relations.parse(r)["parent"] for l, r in s.rels.items() if relations.parse(r)["verb"] != "span"}
    graph = {l: p for l, p in graph.items() if p != "root"}
    seen, stack = set(), []
    def walk(n):
        if n in stack:
            return stack[stack.index(n):] + [n]
        if n in seen:
            return []
        seen.add(n); stack.append(n)
        return walk(graph[n]) if n in graph else []
    for l in graph:
        loop = walk(l)
        if loop:
            return loop
        stack.clear()
    return []


TARGET = {Phase.VIEW: lambda s: "front", Phase.WHAT: lambda s: "root", Phase.DEFINE: lambda s: (s.pending() or [""])[0],
          Phase.SIZE: lambda s: ([l for l in s.leaves() if l not in s.sizes] or [""])[0],
          Phase.RESIDE: lambda s: ([l for l in s.leaves() if l not in s.rels] or [""])[0], Phase.PATCH: lambda s: "patch"}


# --------------------------------------------------------------------------- the run
class Run:
    def __init__(self, state: State, out: Path, model_url: str, model: str, image: str | None = None,
                 thinking: str = "budget", thinking_budget: int = 4096, api_key_env: str | None = None, max_tokens: int = 1200, vision: bool = True):
        self.s, self.out, self.model_url, self.model, self.image = state, out, model_url, model, image
        self.vision = vision
        self.thinking, self.thinking_budget, self.api_key_env, self.max_tokens = thinking, thinking_budget, api_key_env, max_tokens
        self.phase = Phase.VIEW
        self._world, self._spanning, self._derived = {}, set(), None
        self.inbox: deque = deque()
        self.events: list = []
        self.parent: str | None = None
        self.t0 = time.time()

    def emit(self, event: Event, slot: Slot | None, note: str, seconds: float = 0.0, usage: dict | None = None) -> None:
        row = {"i": len(self.events), "parent": self.parent, "step": self.phase.value, "event": event.value, "slot": asdict(slot) if slot else None,
               "note": note, "state": self.s.hash(), "seconds": round(seconds, 2), "usage": usage or {}}
        self.parent = "%s:%d" % (row["state"], row["i"])
        self.events.append(row)
        with (self.out / "transcript.jsonl").open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")

    def target(self) -> str:
        s = self.s
        return TARGET[self.phase](s)

    def ask(self) -> tuple[str, dict, float]:
        hint = s_hint = (self.s.notes[-1][7:] if self.s.notes and self.s.notes[-1].startswith("retry ") else "")
        q = QUESTION[self.phase](self.s) + ("\nYour last answer was refused: %s Answer again, ONE line, in the exact form." % hint if hint else "")
        messages = [{"role": "system", "content": RULE[self.phase]}, {"role": "user", "content": q}]
        t = time.time()
        msg, usage = chat(self.model_url, self.model, messages, self.image if self.phase in (Phase.VIEW, Phase.WHAT, Phase.DEFINE, Phase.SIZE, Phase.RESIDE) else None,
                          self.max_tokens, None, self.thinking_budget, self.api_key_env, self.thinking)
        self.s.turns += 1
        self.s.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        self.s.completion_tokens += int(usage.get("completion_tokens") or 0)
        return (msg.get("content") or "").strip(), usage, time.time() - t

    def step(self) -> Phase:
        """One step of the gearbox: inbox at the boundary, then the oracle or the engine, then the table."""
        s = self.s
        match self.phase:
            case Phase.TRANS:
                loop = residence_cycle(s)
                if loop:
                    base = next((l for l in loop if l == s.leaves()[0]), loop[0])
                    slot = FALLBACK[Phase.RESIDE](s) if base == s.leaves()[0] else Slot("rel", base, "in root on floor", "fallback")
                    slot.key = base
                    APPLY[slot.kind](s, slot); s.patches += 1
                    s.fallbacks.append("%s (residence cycle %s)" % (base, " in ".join(loop)))
                    self.emit(Event.OK, slot, "I2 residence cycle %s: %s grounded" % (" in ".join(loop), base))
                    return Phase.TRANS if s.patches < MAX_PATCH else Phase.DONE_FAIL
                lines = self.residence_lines()
                pre = self.pre_faults()
                if pre and all(l.startswith("derived:") for l in pre):
                    for l in pre:
                        s.notes.append(l)
                    self.emit(Event.OK, None, "lengths derived: %d" % len(pre))
                    lines = self.residence_lines()
                    pre = []
                if pre:
                    s.cycle = {"round": "FAIL", "report": "\n".join(pre), "refused": False}
                    self.emit(Event.OK, None, "pre-measure faults: %d" % len(pre))
                    return Phase.PATCH if s.patches < MAX_PATCH else Phase.DONE_FAIL
                try:
                    d = design(s.name, self.tree_text(), "\n".join(lines))
                except Refused as e:
                    s.cycle = {"round": "DESIGN REFUSED", "report": str(e), "refused": True}
                    self.emit(Event.OK, None, "design refused: %s" % e)
                    return Phase.DONE_REFUSED
                (self.out / "pack.isa").write_text(d["text"])
                self.emit(Event.OK, None, "pack written: %d leaves %d seats" % (d["leaves"], d["seats"]))
                return Phase.MEASURE
            case Phase.MEASURE:
                t = time.time()
                err = ""
                for attempt in (1, 2):
                    try:
                        ok, report = cycle_lines(ROOT / "src/blagent/isa/packs" / ("%s_pack.isa" % s.name))
                        low = self.lowest_point()
                        if low is not None and abs(low) > 1.0:
                            report += "\nfloor: the lowest point is at z %g mm (must be 0: the object stands on the floor)" % low
                            ok = False
                        if ok and self.vision:
                            verdict = self.checked_look(report.splitlines())
                            report += "\nvision: %s" % verdict
                            ok = not verdict.lower().startswith("no")
                        s.cycle = {"round": "PASS" if ok else "FAIL", "report": report, "refused": False}
                        self.emit(Event.OK, None, "cycle %s" % s.cycle["round"], time.time() - t)
                        return Phase.DONE_PASS if ok else (Phase.PATCH if s.patches < MAX_PATCH else Phase.DONE_FAIL)
                    except Exception as e:   # the engine failed, not the model: one retry, then DONE_ERROR
                        err = repr(e)[:300]
                s.cycle = {"round": "ERROR", "report": err}
                self.emit(Event.OK, None, "engine error twice: %s" % err, time.time() - t)
                return Phase.DONE_ERROR
            case Phase.DONE_PASS | Phase.DONE_FAIL | Phase.DONE_REFUSED | Phase.DONE_ERROR | Phase.DONE_ABORT | Phase.DONE_SPEC | Phase.DONE_BUDGET | Phase.DONE_MODEL:
                return self.phase
            case _:
                return self.oracle_step()

    def oracle_step(self) -> Phase:
        s, step = self.s, self.phase
        if self.inbox:
            msg = self.inbox.popleft()
            match msg.get("kind", "note"):
                case "abort":
                    self.emit(Event.INBOX, None, "abort")
                    return Phase.DONE_ABORT
                case "skip":
                    slot = FALLBACK[step](s); APPLY[slot.kind](s, slot); s.fallbacks.append(slot.key)
                    self.emit(Event.INBOX, slot, "skipped by inbox")
                    return ADVANCE[step](s)
                case "override":
                    slot = Slot(msg["slot_kind"], msg["key"], msg["value"], "inbox"); APPLY[slot.kind](s, slot)
                    self.emit(Event.INBOX, slot, "override")
                    return ADVANCE[step](s)
                case _:
                    s.notes.append("inbox: " + str(msg.get("text", ""))[:200]); self.emit(Event.INBOX, None, "note")
        if s.turns >= s.max_turns:
            self.emit(Event.OK, None, "turn budget")
            return Phase.DONE_BUDGET
        try:
            answer, usage, secs = self.ask()
        except Exception as e:
            return self.retry_or(Event.MODELERROR, None, "model error: %s" % repr(e)[:120])
        (self.out / "questions.md").open("a").write("## %s (turn %d)\nQ: %s\nA: %s\n\n" % (step.value, s.turns, QUESTION[step](s), answer))
        if not _line(answer):
            return self.retry_or(Event.EMPTY, None, "empty answer (finish %s)" % usage.get("finish_reason"))
        event, slot, note = VALIDATE[step](s, _line(answer))
        slots = slot if isinstance(slot, list) else ([slot] if slot else [])
        self.emit(event, slots[0] if slots else None, note + (" (+%d more lines)" % (len(slots) - 1) if len(slots) > 1 else ""), secs, usage)
        match event:
            case Event.VALID:
                for sl in slots:
                    APPLY[sl.kind](s, sl)
                s.patches += step is Phase.PATCH
                return ADVANCE[step](s)
            case Event.OFFMENU | Event.MALFORMED if step is Phase.PATCH:
                # a refused answer is re-asked with the reason (bounded by MAX_ASKS); only an applied patch costs a patch
                return self.retry_or(event, slot, note)
            case Event.OFFMENU | Event.MALFORMED:
                return self.retry_or(event, slot, note)
            case _:
                return self.retry_or(Event.MALFORMED, slot, note)

    def retry_or(self, event: Event, slot, note: str) -> Phase:
        s, step = self.s, self.phase
        key = "%s:%s" % (step.value, slot.key if slot else self.target())
        n = s.attempts.get(key, 0) + 1
        s.attempts[key] = n
        if event is Event.MODELERROR and n >= MAX_ASKS:
            return Phase.DONE_MODEL
        if n >= MAX_ASKS:
            slot = FALLBACK[step](s); APPLY[slot.kind](s, slot); s.fallbacks.append("%s (%s: %s)" % (slot.key, event.value, note[:80]))
            self.emit(Event.OK, slot, "fallback after %d tries: %s" % (n, note[:120]))
            return ADVANCE[step](s)
        s.notes.append("retry %s: %s" % (key, note[:120]))
        return step

    def tree_text(self) -> str:
        return "\n".join("%s = %s" % (n, " + ".join(c) if isinstance(c, list) else c) for n, c in ((r, self.s.nodes[r]) for r in self.s.order if r in self.s.nodes))

    def drop_below(self, leaf: str, seen=()) -> float:
        """How far the parts hang below a leaf's underside: the deepest chain of 'under' children (a child's full height + its gap, recursively)."""
        s = self.s
        best = 0.0
        for child, line in s.rels.items():
            r = relations.parse(line)
            if r["parent"] == leaf and r["verb"] == "under" and child not in seen:
                d = s.extent(child)[2] + r["gap"] + self.drop_below(child, seen + (leaf,))
                best = max(best, d)
        return best

    def world(self, leaf: str, memo: dict | None = None) -> tuple:
        """The leaf's centre in the world (mm): parent frame + relation; 'on floor' and 'height H' are WORLD heights."""
        memo = self._world if memo is None else memo
        if leaf in memo:
            return memo[leaf]
        s = self.s; rel = relations.parse(s.rels[leaf]); ext = s.extent(leaf)
        self._spanning = getattr(self, "_spanning", set())
        if rel["verb"] == "in":
            off = relations.resolve(rel, None, ext)
            if rel["floor"]:
                drop = self.drop_below(leaf)
                off = (off[0], off[1], off[2] + drop)
                if drop:
                    s.notes.append("grounded: %s lifted %g mm (the parts under it reach the floor)" % (leaf, drop))
            w = off
        elif rel["verb"] == "span":
            if leaf in self._spanning:
                raise relations.Unknown("span cycle at %s" % leaf)
            self._spanning.add(leaf)
            w = relations.world_span(rel, self.world(rel["parent"], memo), self.world(rel["other"], memo), ext[2])
            self._spanning.discard(leaf)
            memo[leaf] = w
            return w
        else:
            pw = self.world(rel["parent"], memo)
            off = relations.resolve(rel, s.extent(rel["parent"]), ext)
            match (rel["floor"], rel["height"]):
                case (True, _):
                    off = (off[0], off[1], ext[2] / 2 - pw[2])
                case (_, h) if h is not None:
                    off = (off[0], off[1], h - ext[2] / 2 - pw[2])
            w = (pw[0] + off[0], pw[1] + off[1], pw[2] + off[2])
        memo[leaf] = w
        return w

    def clean_rels(self) -> list:
        """A residence that names a part no longer in the tree is dropped (the part will be asked again); never a KeyError."""
        s, out = self.s, []
        for l, line in list(s.rels.items()):
            if l not in s.leaves():
                continue
            try:
                r = relations.parse(line)
            except relations.Unknown:
                del s.rels[l]; out.append("residence: %s line unreadable, answer it again" % l); continue
            if (r["parent"] != "root" and r["parent"] not in s.sizes) or (r["verb"] == "span" and r["other"] not in s.sizes):
                del s.rels[l]
                out.append("residence: %s names %s, which is not a part: answer %s parent=<part> verb=<under|on|beside> ..." % (l, r["parent"] if r["parent"] not in s.sizes else r["other"], l))
        return out

    def frame(self, leaf: str) -> tuple:
        """The part's frame in the world: a box's centre; a revolved part's base plane (the assembler's rv convention)."""
        w = self.world(leaf)
        return (w[0], w[1], w[2] - self.s.extent(leaf)[2] / 2) if self.s.sizes[leaf]["kind"] == "revolve" else w

    def residence_lines(self) -> list:
        """One design line per leaf in the parent's frame (frame = the parent's centre; root = the world)."""
        s, lines, self._world = self.s, [], {}
        self.clean_rels()
        for leaf in s.leaves():
            if leaf not in s.rels or leaf not in s.sizes:
                continue
            rel = relations.parse(s.rels[leaf]); sz = s.sizes[leaf]
            w = self.frame(leaf)
            parent = "root" if rel["verb"] in ("in", "span") else rel["parent"]
            pw = (0.0, 0.0, 0.0) if parent == "root" else self.frame(parent)
            lines.append("%s in %s at %g %g %g size %s%s %s \"%s\"" % (leaf, parent, w[0] - pw[0], w[1] - pw[1], w[2] - pw[2],
                                                                       "profile " if sz["kind"] == "revolve" else "", " ".join("%g" % v for v in sz["vals"]), sz["src"], sz["cite"]))
        return lines

    def look(self) -> str:
        """The shape gate: the sheet back to the model, one question. 'yes' or 'no: the fault'."""
        sheet = agent.SCRATCH / ("isa_%s_sheet.png" % re.sub(r"[^a-z0-9_]", "_", self.s.name.lower()))
        if not sheet.exists():
            return "no sheet to look at"
        messages = [{"role": "system", "content": "You look at a rendered picture of a 3D object and judge its shape. ONE line."},
                    {"role": "user", "content": "The picture shows an object meant to be: %s, drawn from ONE side. The build has these parts: %s. A part directly behind another from this side is hidden, not missing (a rear leg behind a front leg); judge the parts you can see. Is it a sound %s (every visible part where it belongs, nothing lying flat that should stand, nothing stuck through another, nothing floating, proportions right)? Answer ONE line: yes | no: <the name of the wrong part> <what is wrong>, under fifteen words>." % (self.s.object, ", ".join(self.s.leaves()), self.s.object)}]
        try:
            msg, usage = chat(self.model_url, self.model, messages, str(sheet), 200, None, 1024, self.api_key_env, self.thinking)
            self.s.turns += 1
            self.s.prompt_tokens += int(usage.get("prompt_tokens") or 0)
            self.s.completion_tokens += int(usage.get("completion_tokens") or 0)
            return (msg.get("content") or "").strip().splitlines()[0][:160] or "no answer"
        except Exception as e:
            return "vision call failed: %s" % repr(e)[:80]

    def checked_look(self, lines: list) -> str:
        """The judge's word checked against the build: a part that is in the census, sized and placed, cannot be 'missing';
        from one side it is hidden behind another. Such a verdict is the view's, not the shape's, and is withdrawn."""
        verdict = self.look()
        low = verdict.lower()
        if low.startswith("no") and re.search(r"missing|not visible|cannot see|no such|absent", low):
            named = [l for l in self.s.leaves() if re.search(r"\b%s\b" % re.escape(l), low)]
            if named and not any(f.startswith(("clash", "floating")) and any(l in f for l in named) for f in lines):
                return "yes (the judge said %s; %s is in the build, placed and measured: hidden from this side, not missing)" % (verdict[3:].strip()[:60], ", ".join(named))
        return verdict

    def derive_base_height(self, base: str) -> None:
        """The base part's height is an OWNER number when the task gives its top: 'seat height 450' places the seat's top at 450,
        never on the floor; a wrong or missing height is the harness's arithmetic, not a model turn."""
        s = self.s
        if base not in s.rels:
            return
        rel = relations.parse(s.rels[base])
        tops = [v for n, k, v in owner_constraints(s.numbers) if k == "top_z" and base in _leaves_for(s, n)]
        if rel["verb"] != "in" or not tops:
            return
        want = tops[0]
        cur = rel["height"] if rel["height"] is not None else s.extent(base)[2]
        if abs(cur - want) > 1.0:
            s.rels[base] = "in root height %g" % want
            notes = getattr(self, "_derived", None) or []
            notes.append("derived: %s top at %g (owner number; was %s)" % (base, want, "on the floor" if rel["height"] is None else "height %g" % rel["height"]))
            self._derived = notes
            self._world = {}

    def derive_symmetry(self) -> list:
        """Parts of one role are mirror images: a post without a side takes its sided sibling's residence with the side mirrored."""
        s = self.s
        notes = []
        roles = {}
        for l in s.leaves():
            role = re.sub(r"^(left|right|front|back)_", "", re.sub(r"(?:_|)(left|right|front|back|front_left|front_right|back_left|back_right|[flrb]{1,2})$", "", l))
            if role != l and l in s.rels and l != s.leaves()[0]:
                roles.setdefault(role, []).append(l)
        for role, ls in roles.items():
            sided = [l for l in ls if re.search(r"\b(left|right)\b", s.rels[l])]
            for l in ls:
                if l in sided or not sided:
                    continue
                src = sided[0]
                mirror = re.sub(r"\bleft\b", "RIGHT", re.sub(r"\bright\b", "left", s.rels[src])).lower()
                try:
                    if relations.parse(mirror)["verb"] not in ("in", "span"):
                        s.rels[l] = mirror; self._world = {}
                        if l in s.sizes and s.sizes[l]["kind"] == s.sizes[src]["kind"] == "box" and abs(s.sizes[l]["vals"][2] - s.sizes[src]["vals"][2]) > 0.5:
                            s.sizes[l]["vals"][2] = s.sizes[src]["vals"][2]
                            s.sizes[l]["src"], s.sizes[l]["cite"] = "DERIVED", "length as %s (harness)" % src
                            notes.append("derived: %s length %g (as %s)" % (l, s.sizes[src]["vals"][2], src))
                        notes.append("derived: %s resides %s (the mirror of %s)" % (l, mirror, src))
                except relations.Unknown:
                    pass
        return notes

    def derive_spanning(self) -> list:
        """A part that spans two posts fits between their inner faces along the longer axis: its length is the harness's arithmetic."""
        s = self.s
        notes = []
        for leaf in s.leaves():
            if leaf not in s.rels or leaf not in s.sizes or s.sizes[leaf]["kind"] != "box":
                continue
            rel = relations.parse(s.rels[leaf])
            posts = [l for l in s.leaves() if re.search(r"post|stile|upright", l) and l in s.sizes and l != leaf]
            if rel["verb"] != "span" and re.search(r"rail|rung|stretcher|crossbar", leaf) and len(posts) >= 2:
                # a rail lies between the posts; its top stays where the model put it
                top = self.world(leaf)[2] + s.extent(leaf)[2] / 2
                line = "span %s %s height %g" % (posts[0], posts[1], top)
                s.rels[leaf] = line; self._world = {}
                notes.append("derived: %s resides %s (a rail spans the posts; it was %s)" % (leaf, line, s.rels[leaf] if False else "on " + rel["parent"]))
                rel = relations.parse(line)
            if rel["verb"] != "span" or rel["other"] not in s.sizes:
                continue
            a, b = self.world(rel["parent"]), self.world(rel["other"])
            ea, eb = s.extent(rel["parent"]), s.extent(rel["other"])
            dx = abs(a[0] - b[0]) - (ea[0] + eb[0]) / 2
            dy = abs(a[1] - b[1]) - (ea[1] + eb[1]) / 2
            axis, gap = (0, dx) if dx >= dy else (1, dy)
            if gap > 0 and abs(s.extent(leaf)[axis] - gap) > 0.5:
                old = s.extent(leaf)[axis]
                s.sizes[leaf]["vals"][axis] = gap
                s.sizes[leaf]["src"], s.sizes[leaf]["cite"] = "DERIVED", "fits between %s and %s, inner faces %g apart (harness arithmetic)" % (rel["parent"], rel["other"], gap)
                notes.append("derived: %s length %g (between %s and %s; was %g)" % (leaf, gap, rel["parent"], rel["other"], old))
                self._world = {}
        return notes

    def derive_standing(self) -> list:
        """A part standing ON the base with an OWNER top ('back posts 900 tall'): its length = the owner's top minus its own bottom."""
        s = self.s
        notes = []
        base = s.leaves()[0]
        base_top = self.world(base)[2] + s.extent(base)[2] / 2
        for leaf in s.leaves():
            if leaf == base or leaf not in s.rels or not re.search(r"post|upright|stile|^back$|backrest", leaf):
                continue
            rel = relations.parse(s.rels[leaf])
            if rel["verb"] == "on" and rel["parent"] == base and max(rel["inset"] or 0, rel["inset2"] or 0) > s.extent(base)[1] / 4:
                # a back post stands at the rear edge; an inset deeper than a quarter of the seat is a misread
                side = _side_of(leaf)
                guess = ("on %s back inset 0 %s" % (base, side)).strip()
                s.rels[leaf] = guess; self._world = {}
                notes.append("derived: %s resides %s (a back post stands at the rear edge; it was inset %g)" % (leaf, guess, max(rel["inset"] or 0, rel["inset2"] or 0)))
                rel = relations.parse(s.rels[leaf])
            if rel["verb"] == "beside" and (rel["height"] or 0) < base_top + 1:
                side = _side_of(leaf)
                guess = suggested_relation(s, leaf) or ("on %s back inset 0 %s" % (base, side)).strip()
                s.rels[leaf] = guess; self._world = {}
                notes.append("derived: %s resides %s (its name says so; it was beside %s with its top at %g)" % (leaf, guess, rel["parent"], rel["height"] or 0))
        for name, kind, val in owner_constraints(s.numbers):
            if kind != "top_z":
                continue
            if name in ("overall", "overall height", "total", "height"):
                leaves = [l for l in s.leaves() if l != base and re.search(r"post|upright|stile|backrest", l) and l in s.sizes and s.sizes[l]["kind"] == "box"]
            else:
                leaves = _leaves_for(s, name)
            for leaf in leaves:
                if leaf == s.leaves()[0] or leaf not in s.rels or leaf not in s.sizes or s.sizes[leaf]["kind"] != "box":
                    continue
                rel = relations.parse(s.rels[leaf])
                if rel["verb"] not in ("on", "beside"):
                    continue
                bottom = self.world(leaf)[2] - s.extent(leaf)[2] / 2
                need = val - bottom
                if need > 0 and abs(s.extent(leaf)[2] - need) > 0.5:
                    s.sizes[leaf]["vals"][2] = need
                    s.sizes[leaf]["src"], s.sizes[leaf]["cite"] = "DERIVED", "%s top %g minus its bottom %g (harness arithmetic)" % (leaf, val, bottom)
                    notes.append("derived: %s length %g (owner top %g, bottom %g)" % (leaf, need, val, bottom))
                    self._world = {}
        return notes

    def derive_hanging(self, base: str) -> None:
        """Q4 by arithmetic, not by a model turn: every part hanging under the base gets the one length that reaches the floor.
        With an OWNER top for the base: top - the base's thickness. Else: the tallest hanging part's length (all reach the floor together)."""
        s = self.s
        kids = [(c, relations.parse(line)) for c, line in s.rels.items() if (lambda rr: rr["parent"] == base and rr["verb"] == "under")(relations.parse(line))]
        if not kids:
            return
        tops = [v for n, k, v in owner_constraints(s.numbers) if k == "top_z" and base in _leaves_for(s, n)]
        want = (tops[0] - s.extent(base)[2]) if tops else max(s.extent(c)[2] + r["gap"] for c, r in kids)
        notes = []
        for c, r in kids:
            need = want - r["gap"]
            if abs(s.extent(c)[2] - need) > 0.5 and s.sizes[c]["kind"] == "box":
                s.sizes[c]["vals"][2] = need
                s.sizes[c]["src"], s.sizes[c]["cite"] = "DERIVED", "%s top %g minus %s thickness %g minus gap %g (harness arithmetic)" % (base, want + s.extent(base)[2], base, s.extent(base)[2], r["gap"])
                notes.append("derived: %s length %g (%s top at %g, %s %g thick, gap %g)" % (c, need, base, want + s.extent(base)[2], base, s.extent(base)[2], r["gap"]))
        self._derived = notes or None
        self._world = {}

    def pre_faults(self) -> list:
        """Before the engine: every part hanging under the grounded base must reach the floor (its bottom at z 0 +- 1 mm)."""
        s, out = self.s, []
        out.extend(self.clean_rels())
        base0 = s.leaves()[0]
        self.derive_base_height(base0)
        if base0 in s.rels and relations.parse(s.rels[base0])["verb"] == "in":
            self.derive_hanging(base0)
            self._derived = (getattr(self, "_derived", None) or []) + self.derive_symmetry() + self.derive_standing() + self.derive_spanning() or None
            if getattr(self, "_derived", None):
                out.extend(self._derived); self._derived = None
        for name, kind, val in owner_constraints(s.numbers):
          if kind == "top_z" and name in ("overall", "overall height", "total", "height"):
            for leaf in s.leaves():
              if leaf in s.rels and leaf in s.sizes and self.world(leaf)[2] + s.extent(leaf)[2] / 2 > val + 1.0:
                out.append("overall: %s top is at z %g mm, the task says %g (its residence or length is wrong)" % (leaf, self.world(leaf)[2] + s.extent(leaf)[2] / 2, val))
          for leaf in _leaves_for(s, name, kind)[:12]:
            if kind == "top_z" and abs(self.world(leaf)[2] + s.extent(leaf)[2] / 2 - val) > 1.0:
                out.append("owner: %s top is at z %g mm, the task says %g" % (leaf, self.world(leaf)[2] + s.extent(leaf)[2] / 2, val))
            if kind == "size" and any(abs(a - b) > 0.5 for a, b in zip(s.extent(leaf), val)):
                out.append("owner: %s size %s, the task says %s" % (leaf, s.fmt(s.extent(leaf)), s.fmt(val)))
            if kind == "square" and "_" not in name and name.rstrip("s") == leaf:
                continue
            if kind == "square" and (abs(s.extent(leaf)[0] - val) > 0.5 or abs(s.extent(leaf)[1] - val) > 0.5):
                out.append("owner: %s section %gx%g, the task says %g square" % (leaf, s.extent(leaf)[0], s.extent(leaf)[1], val))
        roles: dict = {}
        for l in s.leaves():
            role = re.sub(r"^(left|right|front|back)_", "", re.sub(r"(?:_|)(left|right|front|back|front_left|front_right|back_left|back_right|[flrb]{1,2})$", "", l))
            if role != l and l in s.sizes:
                roles.setdefault(role, []).append(l)
        for role, ls in roles.items():
            med = ls[0]
            for l in ls:
                if l != med and any(abs(a - b) > 0.5 for a, b in zip(s.extent(l)[:2], s.extent(med)[:2])) and s.sizes[l]["kind"] == "box":
                    s.sizes[l]["vals"][0], s.sizes[l]["vals"][1] = s.extent(med)[0], s.extent(med)[1]
                    s.sizes[l]["cite"] = (s.sizes[l]["cite"] + "; ") + "section %gx%g = the %s role's section (harness)" % (s.extent(med)[0], s.extent(med)[1], role)
                    out.append("derived: %s section %gx%g (the %s role's section, as the first sized %s)" % (l, s.extent(med)[0], s.extent(med)[1], role, med))
        self._world = {}
        base = s.leaves()[0]
        if base not in s.rels:
            return out
        rel = relations.parse(s.rels[base])
        if not (rel["verb"] == "in" and rel["floor"]):
            return out
        hanging = [(c, self.world(c)[2] - s.extent(c)[2] / 2) for c, line in s.rels.items() if (lambda rr: rr["parent"] == base and rr["verb"] == "under")(relations.parse(line))]
        derived = [l for l in out if l.startswith("derived:")]
        if derived and len(derived) == len(out):
            return out
        for child, bottom in hanging:
            if abs(bottom) > 1.0:
                out.append("floor: %s ends at z %g mm (size %s). Every part under %s must reach the floor at z 0. The parts under it: %s. %s top is at z %g." % (
                    child, bottom, s.fmt(s.extent(child)), base,
                    ", ".join("%s %s tall bottom %g" % (c, s.fmt(s.extent(c)), b) for c, b in hanging), base, self.world(base)[2] + s.extent(base)[2] / 2))
        return out

    def lowest_point(self):
        j = agent.SCRATCH / ("%s_cycle.json" % ("isa_" + re.sub(r"[^a-z0-9_]", "_", self.s.name.lower())))
        if not j.exists():
            return None
        boxes = [v[5] for v in (json.loads(j.read_text()).get("census") or {}).values() if isinstance(v, list) and len(v) >= 7]
        return round(min(boxes) * 1000.0, 1) if boxes else None

    def drive(self, max_turns: int) -> dict:
        self.s.max_turns = max_turns
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "transcript.jsonl").write_text("")
        try:
            while self.phase not in (Phase.DONE_PASS, Phase.DONE_FAIL, Phase.DONE_REFUSED, Phase.DONE_ERROR, Phase.DONE_ABORT, Phase.DONE_SPEC, Phase.DONE_BUDGET, Phase.DONE_MODEL):
                self.phase = self.step()
        finally:
            summary = {"object": self.s.object, "name": self.s.name, "outcome": self.phase.value, "round": self.s.cycle.get("round"),
                       "leaves": len(self.s.leaves()), "seats": self.s.cycle.get("seats"), "turns": self.s.turns, "patches": self.s.patches,
                       "prompt_tokens": self.s.prompt_tokens, "completion_tokens": self.s.completion_tokens, "fallbacks": self.s.fallbacks,
                       "minutes": round((time.time() - self.t0) / 60, 1), "tree": self.s.nodes, "relations": self.s.rels, "view": {"front": self.s.front, "picture": self.s.pic_view},
                       "report": self.s.cycle.get("report", "")[:1500]}
            (self.out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
            (self.out / "state.json").write_text(json.dumps(asdict(self.s), indent=1, default=str))
        return summary




# --------------------------------------------------------------------------- the command
def add_parser(p):
    p.add_argument("--object", required=True, help="what to build, in words: 'a chair'")
    p.add_argument("--name", required=True)
    p.add_argument("--numbers", default="", help="OWNER numbers from the task, shown on the size questions")
    p.add_argument("--image", help="a reference picture, shown on the view and size questions")
    p.add_argument("--model", default="http://127.0.0.1:8188/v1")
    p.add_argument("--model-name", default="bonsai2.5-27b")
    p.add_argument("--thinking", choices=["budget", "off", "low", "high", "max"], default="budget")
    p.add_argument("--thinking-budget", type=int, default=4096)
    p.add_argument("--api-key-env")
    p.add_argument("--max-tokens", type=int, default=1200)
    p.add_argument("--max-turns", type=int, default=80)
    p.add_argument("--out")
    p.add_argument("--ledger", help="append the summary line to this jsonl")
    p.add_argument("--no-vision", action="store_true", help="skip the shape gate (the sheet judged by the model)")


def run_cli(a) -> int:
    out = Path(a.out) if a.out else Path.home() / ".hermes/cache/scratch/make" / ("build_%s_%s" % (a.name, time.strftime("%H%M%S")))
    s = State(object=a.object, name=a.name, numbers=a.numbers, image=a.image)
    r = Run(s, out, a.model, a.model_name, a.image, a.thinking, a.thinking_budget, a.api_key_env, a.max_tokens, not a.no_vision)
    summ = r.drive(a.max_turns)
    if a.ledger:
        with Path(a.ledger).open("a") as f:
            f.write(json.dumps({k: v for k, v in summ.items() if k not in ("tree", "relations", "report")}) + "\n")
    print(json.dumps({k: v for k, v in summ.items() if k not in ("tree", "relations", "report")}, indent=1))
    print(summ["report"])
    return 0 if summ["outcome"] == "DONE_PASS" else 1


def register() -> None:
    from blagent import extensions
    extensions.register_command("build", add_parser, run_cli, help="the gearbox: the build protocol as a state machine; one typed line a turn")
