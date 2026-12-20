"""ISA notation v0 (20 Dec 2026): an assembler-style, token-efficient text form
of the mechanical model (BPY_ISA_SPEC Appendix A), taking TOON's schema-header
idea. Hand-written tokenizer + recursive descent; NO regular expressions.

One instruction per line: OPCODE operands... (operands typed BY POSITION,
destination register first). Numbers carry their source: either a declared
number register (nm) or VALUE@source. Unknown opcode, wrong operand count or
type, missing register, joint whose surfaces do not satisfy the attachment
rule, number without a source: each is an assembler error with the exact line,
the expected format and the nearest valid form.

Directives: .pack .units .type .frame .part .joint .proof .end
Comments run from ';' to end of line.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict, fields as dc_fields
from typing import Any, Optional


# --------------------------------------------------------------------------
# Model: plain dataclasses mirroring the Pydantic mechanical schemas.
# Lengths in metres, angles in degrees (converted at load from the pack's mm/deg).
# --------------------------------------------------------------------------

@dataclass
class Frame:
    name: str
    origin: tuple[float, float, float]
    normal: tuple[float, float, float]
    parent: Optional[str] = None
    local: Optional[tuple[float, float, float]] = None
    roll: float = 0.0             # rotation about the frame normal, degrees (optional operand)


@dataclass
class Part:
    name: str
    kind: str                    # 'revolved' | 'boxed'
    frame: Optional[str] = None  # set by `at`; None until placed
    faces_bound: int = 0
    profile: Optional[list[tuple[float, float]]] = None
    size: Optional[tuple[float, float, float]] = None
    bores: list[str] = field(default_factory=list)
    mirrored: bool = False
    mirror_frame: Optional[str] = None


@dataclass
class Ring:
    name: str
    part: str
    n: int
    r_m: float
    start_deg: float
    sweep_deg: float


@dataclass
class Grid:
    name: str
    part: str
    nx: int
    ny: int
    dx_m: float
    dy_m: float


@dataclass
class Wire:
    name: str
    part: str
    frame: str
    r_m: float
    length_m: float


@dataclass
class Material:
    part: str
    rgb: tuple[float, float, float]


@dataclass
class Joint:
    name: str
    kind: str                    # 'revolute' | 'prismatic' | 'ball'
    frame: str
    part_a: str
    bore_a: str
    part_b: str
    pin_b: str
    axis: tuple[float, float, float]
    range: tuple[float, float]
    follows: Optional[str] = None


@dataclass
class Contact:
    name: str
    type: str                    # 'pin_through_bore' | 'telescopes' | 'bolted_flange'
    frame: str
    reads: tuple[str, str]


@dataclass
class Bound:
    name: str
    value_m: float
    tol_mm: float


@dataclass
class DeclaredFloat:
    part_a: str
    part_b: str
    gap_mm: float


@dataclass
class AxisDecl:
    part: str                     # a revolved part: its declared lathe axis (world, at the pack's rest)
    axis: tuple[float, float, float]


@dataclass
class FaceProof:
    part: str                     # a revolved part: a declared feature band sits at ONE end of it
    r_lo_mm: float                # the band's radial extent about the part's lathe axis, mm
    r_hi_mm: float
    axis: str                     # 'X' | 'Y' | 'Z' (world, at the pack's rest): the band's extent is read along it
    side: str                     # '+' | '-': the end of the part the band must sit at


@dataclass
class Source:
    name: str
    kind: str                    # 'MEASURED' | 'DERIVED' | 'OWNER'
    cite: str


@dataclass
class Scene:
    name: str
    frames: list[Frame] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)
    rings: list[Ring] = field(default_factory=list)
    grids: list[Grid] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    materials: list[Material] = field(default_factory=list)
    joints: list[Joint] = field(default_factory=list)
    contacts: list[Contact] = field(default_factory=list)
    bounds: list[Bound] = field(default_factory=list)
    floats: list[DeclaredFloat] = field(default_factory=list)
    axes: list["AxisDecl"] = field(default_factory=list)
    faces: list[FaceProof] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------

class IsaError(Exception):
    """An assembler error. Carries the exact 1-based line number."""

    def __init__(self, line: int, message: str):
        self.line = line
        self.message = message
        super().__init__(f"line {line}: {message}")


# --------------------------------------------------------------------------
# Tokenizer (hand-written character scanner; no regex)
# --------------------------------------------------------------------------

_NUM_CHARS = set("0123456789+-.eE")


@dataclass
class Token:
    kind: str                    # 'word' | 'num' | 'str'
    text: str
    value: Optional[float] = None
    src: Optional[str] = None    # the @source suffix of a number, if any


def _is_ident_start(c: str) -> bool:
    return c.isalpha() or c == "_"


def _is_ident_char(c: str) -> bool:
    return c.isalnum() or c == "_" or c == "."


def tokenize_line(text: str, line: int) -> list[Token]:
    toks: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == ";":
            break
        if c in " \t":
            i += 1
            continue
        if c == '"':
            j = i + 1
            buf = []
            while j < n and text[j] != '"':
                buf.append(text[j])
                j += 1
            if j >= n:
                raise IsaError(line, "unterminated string literal (missing closing '\"')")
            toks.append(Token("str", "".join(buf)))
            i = j + 1
            continue
        if c == "." and i + 1 < n and _is_ident_start(text[i + 1]):
            j = i + 1
            while j < n and _is_ident_char(text[j]):
                j += 1
            toks.append(Token("word", text[i:j]))
            i = j
            continue
        if c in _NUM_CHARS and not c.isalpha() and not (c in "+-" and i + 1 < n and text[i + 1] == '"'):
            # number, possibly with @source suffix (never starts with a letter: an ident may begin
            # with 'e' - the old scan swallowed it as an exponent and died on "eye_r")
            j = i
            at_src = False
            while j < n and (text[j] in _NUM_CHARS or text[j] == "@"
                             or (at_src and _is_ident_char(text[j]))):
                if text[j] == "@":
                    at_src = True
                j += 1
            raw = text[i:j]
            if "@" in raw:
                val, src = raw.split("@", 1)
                if not src:
                    raise IsaError(line, f"number '{raw}' has an empty @source: "
                                         f"write {raw}name after declaring `src name KIND \"cite\"`")
            else:
                val, src = raw, None
            try:
                num = float(val)
            except ValueError:
                if raw in ("+", "-"):          # a bare sign is a WORD (the SIDE operand of `face`: + or -)
                    toks.append(Token("word", raw))
                    i = j
                    continue
                raise IsaError(line, f"'{raw}' is not a number")
            toks.append(Token("num", raw, num, src))
            i = j
            continue
        if _is_ident_start(c):
            j = i
            while j < n and _is_ident_char(text[j]):
                j += 1
            toks.append(Token("word", text[i:j]))
            i = j
            continue
        raise IsaError(line, f"unexpected character '{c}'; operands are whitespace-separated "
                             f"words, numbers (optionally value@source) or \"quoted strings\"")
    return toks


# --------------------------------------------------------------------------
# Instruction signature table (the fixed format: one row per opcode)
# --------------------------------------------------------------------------

NAME, PART, FRAME, NUM, VALRAW = "NAME", "PART", "FRAME", "NUM", "VALRAW"
COUNT, AXIS, COLOR, KIND, KTYPE = "COUNT", "AXIS", "COLOR", "KIND", "KTYPE"
SRCKIND, STRING, DREF, DIR = "SRCKIND", "STRING", "DREF", "DIR"
AXNAME, SIDE = "AXNAME", "SIDE"
TAIL_NUMPAIRS, TAIL_OPTIDENT, TAIL_OPTNUM = "NUMPAIRS", "OPTIDENT", "OPTNUM"

# opcode -> (long name, section, fixed signature, tail signature or None)
OPCODES: dict[str, tuple[str, str, list[str], Optional[str]]] = {
    "fr":  ("frame",    ".frame", [NAME, NUM, NUM, NUM, DIR, DIR, DIR], TAIL_OPTNUM),
    "lc":  ("local",    ".frame", [NAME, FRAME, NUM, NUM, NUM], TAIL_OPTNUM),
    "rv":  ("revolve",  ".part",  [NAME, COUNT, COUNT], TAIL_NUMPAIRS),
    "bx":  ("box",      ".part",  [NAME, COUNT, NUM, NUM, NUM], None),
    "rg":  ("ring",     ".part",  [NAME, PART, COUNT, NUM, NUM, NUM], None),
    "gd":  ("grid",     ".part",  [NAME, PART, COUNT, COUNT, NUM, NUM], None),
    "hl":  ("hole",     ".part",  [PART, FRAME], None),
    "wl":  ("wire",     ".part",  [NAME, PART, FRAME, NUM, NUM], None),
    "mt":  ("material", ".part",  [PART, COLOR, COLOR, COLOR], None),
    "cp":  ("copy",     ".part",  [NAME, PART], None),
    "mr":  ("mirror",   ".part",  [NAME, PART, FRAME], None),
    "at":  ("at",       ".part",  [PART, FRAME], None),
    "jo":  ("joint",    ".joint", [NAME, KIND, FRAME, PART, FRAME, PART, FRAME,
                                  AXIS, AXIS, AXIS, NUM, NUM], TAIL_OPTIDENT),
    "ctc": ("contact",  ".proof", [NAME, KTYPE, FRAME, DREF, DREF], None),
    "bd":  ("bound",    ".proof", [NAME, NUM, NUM], None),
    "ax":  ("axis",     ".proof", [PART, AXIS, AXIS, AXIS], None),
    "fl":  ("float",    ".proof", [PART, PART, NUM], None),
    "face": ("face",     ".proof", [PART, NUM, NUM, AXNAME, SIDE], None),
    "src": ("source",   "*",      [NAME, SRCKIND, STRING], None),
    "nm":  ("number",   "*",      [NAME, VALRAW, SRCKIND, STRING], None),
}

JOINT_KINDS = {"rev": "revolute", "pri": "prismatic", "bal": "ball"}
CONTACT_TYPES = {"pin": "pin_through_bore", "tel": "telescopes", "flg": "bolted_flange"}
SOURCE_KINDS = {"MEASURED", "DERIVED", "OWNER", "STANDARD"}   # STANDARD: a published table (EN, DIN, furniture dimension tables); owner law 20 Dec names four kinds
SECTIONS = {".frame", ".part", ".joint", ".proof"}

_TYPE_SPEC = {
    NAME: "name", PART: "part register", FRAME: "frame register",
    NUM: "number with a source (123@src or a nm register)",
    VALRAW: "number (declares its own source)", COUNT: "count (integer)",
    AXIS: "axis direction (-1, 0 or 1)", COLOR: "colour 0..1",
    KIND: "joint kind: rev | pri | bal", KTYPE: "contact type: pin | tel | flg",
    AXNAME: "axis letter: X | Y | Z (world, at the pack's rest)", SIDE: "end of the part along the axis: + or -",
    SRCKIND: "source kind: MEASURED | DERIVED | OWNER | STANDARD",
    STRING: '"quoted string"', DREF: "part.bore reference", DIR: "direction -1..1",
}


def _levenshtein(a: str, b: str) -> int:
    # plain DP, no regex
    prev = list(range(len(b) + 1))
    for ia, ca in enumerate(a, 1):
        cur = [ia]
        for ib, cb in enumerate(b, 1):
            cur.append(min(prev[ib] + 1, cur[ib - 1] + 1, prev[ib - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _nearest_opcode(word: str) -> str:
    best, best_d = None, 10**9
    for op in OPCODES:
        d = _levenshtein(word, op)
        if d < best_d:
            best, best_d = op, d
    return best


def _format_of(op: str) -> str:
    _, _, sig, tail = OPCODES[op]
    parts = list(sig)
    if tail == TAIL_NUMPAIRS:
        parts.append("X1 Y1 ... Xn Yn")
    elif tail == TAIL_OPTIDENT:
        parts.append("[FOLLOWS]")
    return op + " " + " ".join(parts)


# --------------------------------------------------------------------------
# Parser (recursive descent over one instruction per line)
# --------------------------------------------------------------------------

class _Asm:
    def __init__(self) -> None:
        self.scene = Scene(name="")
        self.frames: dict[str, Frame] = {}
        self.parts: dict[str, Part] = {}
        self.numbers: dict[str, float] = {}      # nm registers
        self.sources: dict[str, Source] = {}     # declared srcs
        self.consumed: dict[str, int] = {}       # part -> line placed with `at`
        self.joint_names: dict[str, int] = {}
        self.mm_origins: dict[str, tuple[float, float, float]] = {}  # for error distances
        self.declared_ops: set[str] = set()
        self.section: Optional[str] = None
        self.seen_pack = False
        self.seen_units = False
        self.seen_end = False
        self.after_end: Optional[int] = None
        self.lineno = 0

    # ---- error helpers -------------------------------------------------
    def err(self, msg: str) -> IsaError:
        return IsaError(self.lineno, msg)

    def world_mm(self, fname: str) -> tuple[float, float, float]:
        f = self.frames[fname]
        x, y, z = self.mm_origins[fname]
        if f.parent and f.local:
            px, py, pz = self.world_mm(f.parent)
            lx, ly, lz = f.local
            return (px + lx * 1000.0, py + ly * 1000.0, pz + lz * 1000.0)
        return (x, y, z)

    # ---- operand checking ----------------------------------------------
    def _need(self, toks: list[Token], k: int) -> Token:
        if k >= len(toks):
            raise self.err(f"missing operand {k + 1}")
        return toks[k]

    def _num(self, t: Token, op: str, idx: int, typed: str) -> float:
        if t.kind == "word":
            if t.text in self.numbers:
                return self.numbers[t.text]
            near = self._nearest_number(t.text)
            if near is None:
                hint = "nm " + t.text + " <value> MEASURED \"cite\""
            else:
                hint = "did you mean number register '" + near + "'?"
            raise self.err(f"operand {idx + 1} of `{op}` is '{t.text}': not a declared number "
                           f"register; expected {typed}. nearest valid: {hint}")
        if t.kind == "num":
            if t.src is None:
                raise self.err(f"operand {idx + 1} of `{op}` is the bare number {t.text}: "
                               f"a number without a source is an assembler error; write "
                               f"{t.text}@name (after `src name MEASURED \"cite\"`) or declare "
                               f"`nm name {t.text} MEASURED \"cite\"`. expected: {typed}")
            if t.src not in self.sources:
                raise self.err(f"operand {idx + 1} of `{op}` cites unknown source "
                               f"'{t.src}'; declare it first: src {t.src} MEASURED \"cite\"")
            return t.value
        raise self.err(f"operand {idx + 1} of `{op}` must be a number ({typed})")

    def _nearest_number(self, word: str) -> Optional[str]:
        best, best_d = None, 10**9
        for w in self.numbers:
            d = _levenshtein(word, w)
            if d < best_d:
                best, best_d = w, d
        return best if best_d <= 2 else None

    def _count(self, t: Token, op: str, idx: int) -> int:
        if t.kind == "num" and t.value == int(t.value) and t.value >= 0:
            return int(t.value)
        if t.kind == "word" and t.text in self.numbers and \
                self.numbers[t.text] == int(self.numbers[t.text]):
            return int(self.numbers[t.text])
        raise self.err(f"operand {idx + 1} of `{op}` must be a non-negative integer count, "
                       f"got '{t.text}'")

    def _reg(self, t: Token, op: str, idx: int, table: dict, what: str) -> str:
        if t.kind != "word" or t.text not in table:
            near = _nearest_opcode(t.text) if t.kind == "word" else None
            hint = f" nearest defined {what}: {near}" if near else ""
            names = sorted(table)[:6]
            raise self.err(f"operand {idx + 1} of `{op}` is '{t.text}': no such {what} "
                           f"register.{hint} defined {what}s so far: {names}... "
                           f"expected {what} NAME declared earlier")
        return t.text

    def _dref(self, t: Token, op: str, idx: int) -> tuple[str, str]:
        if t.kind != "word" or "." not in t.text:
            raise self.err(f"operand {idx + 1} of `{op}` must be part.bore (e.g. "
                           f"hub.f_pin), got '{t.text}'")
        pname, fname = t.text.split(".", 1)
        if pname not in self.parts:
            raise self.err(f"operand {idx + 1} of `{op}`: no such part '{pname}'")
        if fname not in self.parts[pname].bores:
            raise self.err(f"operand {idx + 1} of `{op}`: part '{pname}' has no bore cut at "
                           f"'{fname}'; nearest valid: add `hl {pname} {fname}` in .part")
        return pname, fname

    # ---- instruction dispatch ------------------------------------------
    def instruction(self, toks: list[Token]) -> None:
        head = toks[0]
        if head.kind != "word":
            raise self.err("an instruction starts with an opcode word")
        op = head.text
        if op.startswith("."):
            self.directive(op, toks)
            return
        if self.seen_end:
            self.after_end = self.lineno
            raise self.err(f"instruction after .end: `{op} ...` (pack closed)")
        if op not in OPCODES:
            near = _nearest_opcode(op)
            raise self.err(f"unknown opcode '{op}'. nearest valid opcode: '{near}' "
                           f"({_format_of(near)}). full table: "
                           f"{', '.join(sorted(OPCODES))}")
        if op not in self.declared_ops:
            raise self.err(f"opcode '{op}' used but not declared in the pack header; "
                           f"add the format line: .type {op} "
                           f"{_format_of(op).split(' ', 1)[1]}")
        longname, section, sig, tail = OPCODES[op]
        if section != "*" and self.section != section:
            raise self.err(f"`{op}` ({longname}) belongs in the {section} section, "
                           f"found in {self.section or 'the header'}; nearest valid: move "
                           f"the line under the {section} directive")
        body = toks[1:]
        nfix = len(sig)
        if tail is None:
            if len(body) != nfix:
                example = self._example(op)
                raise self.err(f"`{op}` expects {nfix} operands ({' '.join(sig)}), got "
                               f"{len(body)}. expected format: {_format_of(op)}. "
                               f"nearest valid: `{example}`")
        else:
            if len(body) < nfix or (tail in (TAIL_OPTIDENT, TAIL_OPTNUM) and len(body) > nfix + 1):
                raise self.err(f"`{op}` expects {nfix}"
                               f"{'+1 (FOLLOWS)' if tail == TAIL_OPTIDENT else '+1 (roll deg)' if tail == TAIL_OPTNUM else '+2n (pairs)'} "
                               f"operands, got {len(body)}. expected format: {_format_of(op)}")
            if tail == TAIL_NUMPAIRS and (len(body) - nfix) % 2 != 0:
                raise self.err(f"`{op}` pairs incomplete: {len(body) - nfix} numbers after "
                               f"the header (need an even count of X Y pairs). "
                               f"expected format: {_format_of(op)}")
        handler = getattr(self, "_op_" + op)
        handler(body, sig, tail)

    def _example(self, op: str) -> str:
        _, _, sig, tail = OPCODES[op]
        fill = {NAME: "name", PART: "part", FRAME: "f_here", NUM: "42@src",
                VALRAW: "42", COUNT: "2", AXIS: "1", COLOR: "0.5", KIND: "rev",
                KTYPE: "pin", SRCKIND: "MEASURED", STRING: '"cite"', DREF: "part.f_here",
                DIR: "0", AXNAME: "X", SIDE: "+"}
        words = [op] + [fill[t] for t in sig]
        if tail == TAIL_NUMPAIRS:
            words += ["0@src", "100@src", "0@src", "200@src"]
        if tail == TAIL_OPTIDENT:
            words += ["swing_a"]
        return " ".join(words)

    # ---- directives ------------------------------------------------------
    def directive(self, op: str, toks: list[Token]) -> None:
        if op == ".pack":
            if self.seen_pack or self.section or self.declared_ops:
                raise self.err(".pack must be the first directive of the pack")
            if len(toks) != 2 or toks[1].kind != "word":
                raise self.err(".pack expects exactly one name: .pack Station")
            self.scene.name = toks[1].text
            self.seen_pack = True
            return
        if not self.seen_pack:
            raise self.err(f"the pack must start with .pack <name> before `{op}`")
        if op == ".units":
            if self.seen_units:
                raise self.err(".units declared twice")
            if len(toks) != 3 or toks[1].text != "mm" or toks[2].text != "deg":
                raise self.err(f".units declares the length and angle units; the ISA "
                               f"supports exactly `.units mm deg` (mm default, deg for "
                               f"angles), got {' '.join(t.text for t in toks[1:])}")
            self.seen_units = True
            return
        if op == ".type":
            if len(toks) < 2 or toks[1].kind != "word":
                raise self.err(".type expects: .type OPCODE TYPE... (the format declaration)")
            decl = toks[1].text
            if decl not in OPCODES:
                near = _nearest_opcode(decl)
                raise self.err(f".type declares unknown opcode '{decl}'. nearest valid "
                               f"opcode: '{near}'")
            want = OPCODES[decl][2]
            tail = OPCODES[decl][3]
            full = list(want) + (["FOLLOWS"] if tail == TAIL_OPTIDENT
                                 else ["PAIRS"] if tail == TAIL_NUMPAIRS else [])
            got = [t.text for t in toks[2:]]
            if got != full:
                raise self.err(f".type {decl} declares {' '.join(got) or 'nothing'} but the "
                               f"ISA fixes {_format_of(decl)}; a pack may not redefine a "
                               f"format, only declare it")
            self.declared_ops.add(decl)
            return
        if op in SECTIONS:
            if not self.declared_ops and op != ".frame":
                raise self.err(f"declare the instruction formats with .type lines before "
                               f"entering section {op}")
            self.section = op
            return
        if op == ".end":
            self.seen_end = True
            return
        near = _nearest_opcode(op)
        raise self.err(f"unknown directive '{op}'. nearest valid: '{near}'; directives are "
                       f".pack .units .type .frame .part .joint .proof .end")

    # ---- opcode handlers -------------------------------------------------
    def _take(self, body: list[Token], sig: list[str]) -> list[Token]:
        return body

    def _op_src(self, body: list[Token], sig, tail) -> None:
        name, kind, cite = body
        if name.text in self.sources:
            raise self.err(f"source '{name.text}' declared twice")
        if kind.text not in SOURCE_KINDS:
            raise self.err(f"source kind '{kind.text}' is not one of "
                           f"{sorted(SOURCE_KINDS)}; nearest valid: MEASURED")
        s = Source(name.text, kind.text, cite.text)
        self.sources[name.text] = s
        self.scene.sources.append(s)

    def _op_nm(self, body: list[Token], sig, tail) -> None:
        name, val, kind, cite = body
        if name.text in self.numbers or name.text in self.sources:
            raise self.err(f"number register '{name.text}' declared twice")
        if name.text in self.frames or name.text in self.parts:
            raise self.err(f"'{name.text}' is already a frame or part register; "
                           f"number registers need a fresh name")
        if val.kind != "num" or val.src is not None:
            raise self.err(f"nm {name.text}: the value is a bare number (the instruction "
                           f"itself carries the source), not 42@x; expected format: "
                           f"nm NAME VALRAW SRCKIND STRING")
        if kind.text not in SOURCE_KINDS:
            raise self.err(f"source kind '{kind.text}' is not one of {sorted(SOURCE_KINDS)}")
        self.numbers[name.text] = val.value
        self.sources[name.text] = Source(name.text, kind.text, cite.text)
        self.scene.sources.append(self.sources[name.text])

    def _op_fr(self, body: list[Token], sig, tail) -> None:
        name = body[0]
        if name.text in self.frames or name.text in self.parts:
            raise self.err(f"register '{name.text}' already defined; frame names must be "
                           f"unique")
        x = self._num(body[1], "fr", 1, _TYPE_SPEC[NUM])
        y = self._num(body[2], "fr", 2, _TYPE_SPEC[NUM])
        z = self._num(body[3], "fr", 3, _TYPE_SPEC[NUM])
        normal = tuple(self._dirval(body[k], "fr", k) for k in (4, 5, 6))
        roll = 0.0
        if len(body) > 7:
            roll = self._num(body[7], "fr", 7, _TYPE_SPEC[NUM])       # degrees, kept
        f = Frame(name.text, (x / 1000.0, y / 1000.0, z / 1000.0), normal, roll=roll)
        self.frames[name.text] = f
        self.mm_origins[name.text] = (x, y, z)
        self.scene.frames.append(f)

    def _dirval(self, t: Token, op: str, idx: int) -> float:
        if t.kind == "num" and -1.0 <= t.value <= 1.0:
            return t.value
        raise self.err(f"operand {idx + 1} of `{op}` (a normal component) must be a "
                       f"direction in -1..1, got '{t.text}'")

    def _op_lc(self, body: list[Token], sig, tail) -> None:
        name, parent = body[0], body[1]
        if name.text in self.frames or name.text in self.parts:
            raise self.err(f"register '{name.text}' already defined")
        pname = self._reg(parent, "lc", 1, self.frames, "frame")
        lx = self._num(body[2], "lc", 2, _TYPE_SPEC[NUM])
        ly = self._num(body[3], "lc", 3, _TYPE_SPEC[NUM])
        lz = self._num(body[4], "lc", 4, _TYPE_SPEC[NUM])
        pf = self.frames[pname]
        roll = 0.0
        if len(body) > 5:
            roll = self._num(body[5], "lc", 5, _TYPE_SPEC[NUM])       # degrees, kept
        f = Frame(name.text, (0.0, 0.0, 0.0), pf.normal, parent=pname,
                  local=(lx / 1000.0, ly / 1000.0, lz / 1000.0), roll=roll)
        self.frames[name.text] = f
        self.mm_origins[name.text] = (lx, ly, lz)
        self.scene.frames.append(f)

    def _op_rv(self, body: list[Token], sig, tail) -> None:
        name, faces, npairs = body[0], body[1], body[2]
        if name.text in self.parts or name.text in self.frames:
            raise self.err(f"register '{name.text}' already defined")
        fb = self._count(faces, "rv", 1)
        npr = self._count(npairs, "rv", 2)
        rest = body[3:]
        if len(rest) != 2 * npr:
            raise self.err(f"`rv` header says {npr} profile pairs but {len(rest)} numbers "
                           f"follow; expected format: {_format_of('rv')}")
        pts: list[tuple[float, float]] = []
        for k in range(npr):
            px = self._num(rest[2 * k], "rv", 3 + 2 * k, _TYPE_SPEC[NUM])
            py = self._num(rest[2 * k + 1], "rv", 4 + 2 * k, _TYPE_SPEC[NUM])
            pts.append((px / 1000.0, py / 1000.0))
        p = Part(name=name.text, kind="revolved", faces_bound=fb, profile=pts)
        self.parts[name.text] = p
        self.scene.parts.append(p)

    def _op_bx(self, body: list[Token], sig, tail) -> None:
        name, faces = body[0], body[1]
        if name.text in self.parts or name.text in self.frames:
            raise self.err(f"register '{name.text}' already defined")
        fb = self._count(faces, "bx", 1)
        size = tuple(self._num(body[k], "bx", k, _TYPE_SPEC[NUM]) / 1000.0
                     for k in (2, 3, 4))
        p = Part(name=name.text, kind="boxed", faces_bound=fb, size=size)
        self.parts[name.text] = p
        self.scene.parts.append(p)

    def _op_rg(self, body: list[Token], sig, tail) -> None:
        name, part = body[0], body[1]
        p = self.parts[self._reg(part, "rg", 1, self.parts, "part")]
        n = self._count(body[2], "rg", 2)
        r = self._num(body[3], "rg", 3, _TYPE_SPEC[NUM])
        start = self._num(body[4], "rg", 4, _TYPE_SPEC[NUM])
        sweep = self._num(body[5], "rg", 5, _TYPE_SPEC[NUM])
        self.scene.rings.append(Ring(name.text, p.name, n, r / 1000.0, start, sweep))

    def _op_gd(self, body: list[Token], sig, tail) -> None:
        name, part = body[0], body[1]
        p = self.parts[self._reg(part, "gd", 1, self.parts, "part")]
        nx = self._count(body[2], "gd", 2)
        ny = self._count(body[3], "gd", 3)
        dx = self._num(body[4], "gd", 4, _TYPE_SPEC[NUM])
        dy = self._num(body[5], "gd", 5, _TYPE_SPEC[NUM])
        self.scene.grids.append(Grid(name.text, p.name, nx, ny, dx / 1000.0, dy / 1000.0))

    def _op_hl(self, body: list[Token], sig, tail) -> None:
        pname = self._reg(body[0], "hl", 0, self.parts, "part")
        fname = self._reg(body[1], "hl", 1, self.frames, "frame")
        if fname in self.parts[pname].bores:
            raise self.err(f"part '{pname}' already has a bore cut at '{fname}'")
        self.parts[pname].bores.append(fname)

    def _op_wl(self, body: list[Token], sig, tail) -> None:
        name, part, frame = body[0], body[1], body[2]
        pname = self._reg(part, "wl", 1, self.parts, "part")
        fname = self._reg(frame, "wl", 2, self.frames, "frame")
        r = self._num(body[3], "wl", 3, _TYPE_SPEC[NUM])
        ln = self._num(body[4], "wl", 4, _TYPE_SPEC[NUM])
        self.scene.wires.append(Wire(name.text, pname, fname, r / 1000.0, ln / 1000.0))

    def _op_mt(self, body: list[Token], sig, tail) -> None:
        pname = self._reg(body[0], "mt", 0, self.parts, "part")
        rgb = []
        for k in (1, 2, 3):
            t = body[k]
            v = t.value if t.kind == "num" else None
            if v is None or not (0.0 <= v <= 1.0):
                raise self.err(f"operand {k + 1} of `mt` must be a colour 0..1 "
                               f"(unitless, no @source needed), got '{t.text}'")
            rgb.append(v)
        self.scene.materials.append(Material(pname, tuple(rgb)))

    def _op_cp(self, body: list[Token], sig, tail) -> None:
        name, srcp = body[0], body[1]
        if name.text in self.parts or name.text in self.frames:
            raise self.err(f"register '{name.text}' already defined")
        sname = self._reg(srcp, "cp", 1, self.parts, "part")
        if sname in self.consumed:
            raise self.err(f"part '{sname}' was placed with `at` on line "
                           f"{self.consumed[sname]} and is consumed (move semantics); "
                           f"nearest valid: `cp` BEFORE `at`")
        s = self.parts[sname]
        c = Part(name=name.text, kind=s.kind, faces_bound=s.faces_bound,
                 profile=list(s.profile) if s.profile else None,
                 size=s.size, bores=list(s.bores))
        self.parts[name.text] = c
        self.scene.parts.append(c)

    def _op_mr(self, body: list[Token], sig, tail) -> None:
        name, srcp, frame = body[0], body[1], body[2]
        if name.text in self.parts or name.text in self.frames:
            raise self.err(f"register '{name.text}' already defined")
        sname = self._reg(srcp, "mr", 1, self.parts, "part")
        if sname in self.consumed:
            raise self.err(f"part '{sname}' was placed with `at` on line "
                           f"{self.consumed[sname]} and is consumed; `mr` before `at`")
        fname = self._reg(frame, "mr", 2, self.frames, "frame")
        s = self.parts[sname]
        c = Part(name=name.text, kind=s.kind, faces_bound=s.faces_bound,
                 profile=list(s.profile) if s.profile else None,
                 size=s.size, bores=list(s.bores), mirrored=True, mirror_frame=fname)
        self.parts[name.text] = c
        self.scene.parts.append(c)

    def _op_at(self, body: list[Token], sig, tail) -> None:
        pname = self._reg(body[0], "at", 0, self.parts, "part")
        fname = self._reg(body[1], "at", 1, self.frames, "frame")
        p = self.parts[pname]
        if pname in self.consumed:
            raise self.err(f"part '{pname}' was already placed at "
                           f"'{p.frame}' on line {self.consumed[pname]} (move semantics: "
                           f"each part is placed exactly once; reuse is `cp`)")
        p.frame = fname
        self.consumed[pname] = self.lineno

    def _op_jo(self, body: list[Token], sig, tail) -> None:
        name = body[0]
        if name.text in self.joint_names:
            raise self.err(f"joint '{name.text}' declared twice")
        kt = body[1]
        if kt.kind != "word" or kt.text not in JOINT_KINDS:
            near = min(JOINT_KINDS, key=lambda k: _levenshtein(kt.text, k)) \
                if kt.kind == "word" else "rev"
            raise self.err(f"operand 2 of `jo` (joint kind) is '{kt.text}'; expected "
                           f"rev | pri | bal. nearest valid: {near}")
        kind = JOINT_KINDS[kt.text]
        frame = self._reg(body[2], "jo", 2, self.frames, "frame")
        pa = self._reg(body[3], "jo", 3, self.parts, "part")
        bore_a = self._reg(body[4], "jo", 4, self.frames, "frame")
        pb = self._reg(body[5], "jo", 5, self.parts, "part")
        pin_b = self._reg(body[6], "jo", 6, self.frames, "frame")
        axis = []
        for k in (7, 8, 9):
            t = body[k]
            if t.kind == "num" and t.value in (-1.0, 0.0, 1.0):
                axis.append(t.value)
            else:
                raise self.err(f"operand {k + 1} of `jo` (axis direction) must be -1, 0 "
                               f"or 1 (unitless), got '{t.text}'")
        rmin = self._num(body[10], "jo", 10, _TYPE_SPEC[NUM])
        rmax = self._num(body[11], "jo", 11, _TYPE_SPEC[NUM])
        if rmin >= rmax:
            raise self.err(f"joint '{name.text}' has an empty range [{rmin}, {rmax}] "
                           f"(deg or mm): a Joint is a pin through a bore, not a gap; "
                           f"nearest valid: give rmin < rmax")
        # attachment rule: ONE frame read on BOTH parts; the bore must be cut
        # at exactly that frame on each side.
        for side, part_name, surf in (("a", pa, bore_a), ("b", pb, pin_b)):
            bores = self.parts[part_name].bores
            if surf not in bores:
                msg = (f"joint '{name.text}' (side {side}) reads '{surf}' on part "
                       f"'{part_name}', but that part has no bore cut there; "
                       f"attachment type pin_through_bore needs one frame cut on BOTH "
                       f"parts")
                if bores:
                    other = bores[0]
                    d = self._gap_mm(surf, other)
                    msg += (f". nearest valid form: cut it with `hl {part_name} {surf}`; "
                            f"the part's bore at '{other}' is {d:.3f} mm away - if that "
                            f"offset is intended, it is a clearance, and a clearance does "
                            f"not typecheck: move the frame, not the parts")
                else:
                    msg += (f". nearest valid form: add `hl {part_name} {surf}` in the "
                            f".part section")
                raise self.err(msg)
        if bore_a != frame or pin_b != frame:
            wrong = bore_a if bore_a != frame else pin_b
            d = self._gap_mm(frame, wrong)
            raise self.err(f"joint '{name.text}' reads frame '{frame}' but a surface is "
                           f"cut at '{wrong}' ({d:.3f} mm away): one frame must be read "
                           f"on BOTH parts; nearest valid: jo {name.text} {kt.text} "
                           f"{frame} {pa} {frame} {pb} {frame} ...")
        follows = None
        if len(body) > 12:
            if body[12].kind != "word" or body[12].text not in self.joint_names:
                raise self.err(f"operand 13 of `jo` (FOLLOWS) is '{body[12].text}': no "
                               f"such joint declared earlier (follows chains reference "
                               f"joints already defined)")
            follows = body[12].text
        lo, hi = ((rmin, rmax) if kind == "revolute"
                  else (rmin / 1000.0, rmax / 1000.0))
        j = Joint(name.text, kind, frame, pa, bore_a, pb, pin_b, tuple(axis),
                  (lo, hi), follows)
        self.joint_names[name.text] = self.lineno
        self.scene.joints.append(j)

    def _gap_mm(self, a: str, b: str) -> float:
        wa, wb = self.world_mm(a), self.world_mm(b)
        return (sum((wa[k] - wb[k]) ** 2 for k in range(3))) ** 0.5

    def _op_ctc(self, body: list[Token], sig, tail) -> None:
        name, kt, frame = body[0], body[1], body[2]
        if kt.kind != "word" or kt.text not in CONTACT_TYPES:
            raise self.err(f"operand 2 of `ctc` (contact type) is '{kt.text}'; expected "
                           f"pin | tel | flg. nearest valid: pin")
        fname = self._reg(frame, "ctc", 2, self.frames, "frame")
        ra, rb = self._dref(body[3], "ctc", 3), self._dref(body[4], "ctc", 4)
        for pname, fname2 in (ra, rb):
            if fname2 != fname:
                d = self._gap_mm(fname, fname2)
                raise self.err(f"contact '{name.text}' reads '{fname}' but "
                               f"{pname}.{fname2} is cut there instead ({d:.3f} mm "
                               f"away): contact is ONE frame on both sides; nearest "
                               f"valid: cut {pname}'s bore at {fname}")
        self.scene.contacts.append(
            Contact(name.text, CONTACT_TYPES[kt.text], fname,
                    (f"{ra[0]}.{ra[1]}", f"{rb[0]}.{rb[1]}")))

    def _op_bd(self, body: list[Token], sig, tail) -> None:
        name = body[0]
        v = self._num(body[1], "bd", 1, _TYPE_SPEC[NUM])
        tol = self._num(body[2], "bd", 2, _TYPE_SPEC[NUM])
        self.scene.bounds.append(Bound(name.text, v / 1000.0, tol))

    def _op_ax(self, body: list[Token], sig, tail) -> None:
        pname = self._reg(body[0], "ax", 0, self.parts, "part")
        p = self.parts[pname]
        axis = []
        for k in (1, 2, 3):
            tk = body[k]
            if tk.kind == "num" and tk.value in (-1.0, 0.0, 1.0):
                axis.append(tk.value)
            else:
                raise self.err(f"operand {k + 1} of `ax` (declared lathe axis) must be "
                               f"-1, 0 or 1 (unitless), got '{tk.text}'")
        if sum(1 for v in axis if v) != 1:
            raise self.err(f"`ax {pname}`: exactly one axis component must be nonzero, "
                           f"got {' '.join(str(int(v)) for v in axis)}; nearest valid: "
                           f"ax {pname} 1 0 0")
        if p.kind != "revolved":
            raise self.err(f"`ax {pname}`: the declared lathe axis belongs on a revolved "
                           f"part; '{pname}' is boxed (nearest valid: move the line or drop it)")
        for a in self.scene.axes:
            if a.part == pname:
                raise self.err(f"part '{pname}' has its axis declared twice")
        self.scene.axes.append(AxisDecl(pname, tuple(axis)))

    def _op_fl(self, body: list[Token], sig, tail) -> None:
        pa = self._reg(body[0], "fl", 0, self.parts, "part")
        pb = self._reg(body[1], "fl", 1, self.parts, "part")
        gap = self._num(body[2], "fl", 2, _TYPE_SPEC[NUM])
        self.scene.floats.append(DeclaredFloat(pa, pb, gap))

    def _op_face(self, body: list[Token], sig, tail) -> None:
        pname = self._reg(body[0], "face", 0, self.parts, "part")
        r_lo = self._num(body[1], "face", 1, _TYPE_SPEC[NUM])
        r_hi = self._num(body[2], "face", 2, _TYPE_SPEC[NUM])
        if not r_lo < r_hi:
            raise self.err(f"`face {pname}`: the band r {r_lo}..{r_hi} is empty; nearest valid: "
                           f"R_LO < R_HI (the band's inner and outer radius)")
        ax = body[3]
        if ax.kind != "word" or ax.text.upper() not in ("X", "Y", "Z"):
            raise self.err(f"operand 4 of `face` (the axis letter) is '{ax.text}'; expected X | Y | Z")
        side = body[4]
        if side.kind != "word" or side.text not in ("+", "-"):
            raise self.err(f"operand 5 of `face` (the end of the part) is '{side.text}'; expected + or -")
        for f in self.scene.faces:
            if f.part == pname:
                raise self.err(f"part '{pname}' has its face side declared twice")
        self.scene.faces.append(FaceProof(pname, r_lo, r_hi, ax.text.upper(), side.text))

    # ---- finalize --------------------------------------------------------
    def finalize(self) -> Scene:
        if not self.seen_pack:
            raise IsaError(1, "the pack has no .pack directive")
        if not self.seen_end:
            raise IsaError(self.lineno, "the pack has no .end directive")
        if self.after_end is not None:
            raise IsaError(self.after_end, "instructions after .end")
        for p in self.scene.parts:
            if p.frame is None:
                raise IsaError(self.lineno,
                               f"part '{p.name}' is never placed: add `at {p.name} "
                               f"<frame>` (each part is placed exactly once)")
        for j in self.scene.joints:
            if j.follows is not None and j.follows not in self.joint_names:
                raise IsaError(self.lineno,
                               f"joint {j.name} follows unknown joint {j.follows}")
        return self.scene


def tail_kind(got: list[str]) -> Optional[str]:
    if got and got[-1] == "FOLLOWS":
        return TAIL_OPTIDENT
    if got and got[-1] == "PAIRS":
        return TAIL_NUMPAIRS
    return None


def parse(text: str) -> Scene:
    """Assemble ISA notation text into a Scene. Raises IsaError on any malformed
    program: unknown opcode, wrong operand count/type, missing register, joint
    whose surfaces do not satisfy the attachment rule, number without a source."""
    asm = _Asm()
    for raw in text.splitlines():
        asm.lineno += 1
        stripped = raw.strip()
        if not stripped:
            continue
        toks = tokenize_line(stripped, asm.lineno)
        if not toks:
            continue
        asm.instruction(toks)
    return asm.finalize()


# --------------------------------------------------------------------------
# Model <-> plain dict (the Pydantic mechanical shape) and the three loaders
# --------------------------------------------------------------------------

def encode_dict(scene: Scene) -> dict[str, Any]:
    """Scene -> JSON-safe dict (lists, not tuples; metres/degrees)."""
    d = asdict(scene)
    return d


def _tup3(v) -> tuple[float, float, float]:
    return (float(v[0]), float(v[1]), float(v[2]))


def decode_dict(d: dict[str, Any]) -> Scene:
    frames = [Frame(f["name"], _tup3(f["origin"]), _tup3(f["normal"]),
                    f.get("parent"), tuple(map(float, f["local"])) if f.get("local") else None,
                    float(f.get("roll", 0.0)))
              for f in d["frames"]]
    axes = [AxisDecl(a["part"], _tup3(a["axis"])) for a in d.get("axes", [])]
    parts = []
    for p in d["parts"]:
        parts.append(Part(
            p["name"], p["kind"], p.get("frame"), int(p["faces_bound"]),
            [(float(a), float(b)) for a, b in p["profile"]] if p.get("profile") else None,
            _tup3(p["size"]) if p.get("size") else None,
            list(p.get("bores", [])), bool(p.get("mirrored", False)),
            p.get("mirror_frame")))
    rings = [Ring(r["name"], r["part"], int(r["n"]), float(r["r_m"]),
                  float(r["start_deg"]), float(r["sweep_deg"])) for r in d.get("rings", [])]
    grids = [Grid(g["name"], g["part"], int(g["nx"]), int(g["ny"]),
                  float(g["dx_m"]), float(g["dy_m"])) for g in d.get("grids", [])]
    wires = [Wire(w["name"], w["part"], w["frame"], float(w["r_m"]), float(w["length_m"]))
             for w in d.get("wires", [])]
    mats = [Material(m["part"], _tup3(m["rgb"])) for m in d.get("materials", [])]
    joints = [Joint(j["name"], j["kind"], j["frame"], j["part_a"], j["bore_a"],
                    j["part_b"], j["pin_b"], _tup3(j["axis"]),
                    (float(j["range"][0]), float(j["range"][1])), j.get("follows"))
              for j in d.get("joints", [])]
    contacts = [Contact(c["name"], c["type"], c["frame"], (c["reads"][0], c["reads"][1]))
                for c in d.get("contacts", [])]
    bounds = [Bound(b["name"], float(b["value_m"]), float(b["tol_mm"]))
              for b in d.get("bounds", [])]
    floats = [DeclaredFloat(f["part_a"], f["part_b"], float(f["gap_mm"]))
              for f in d.get("floats", [])]
    sources = [Source(s["name"], s["kind"], s["cite"]) for s in d.get("sources", [])]
    faces = [FaceProof(f["part"], float(f["r_lo_mm"]), float(f["r_hi_mm"]), f["axis"], f["side"])
             for f in d.get("faces", []) or []]
    return Scene(d["name"], frames, parts, rings, grids, wires, mats, joints,
                 contacts, bounds, floats, axes, faces, sources)


def load_isa(text: str) -> Scene:
    return parse(text)


def load_json(text: str) -> Scene:
    return decode_dict(json.loads(text))


def load_toon(text: str) -> Scene:
    from toon import decode as _toon_decode  # python-toon, the official-format reader
    return decode_dict(_toon_decode(text))


def to_json(scene: Scene) -> str:
    return json.dumps(encode_dict(scene), indent=1, sort_keys=False)


def to_toon(scene: Scene) -> str:
    from toon import encode as _toon_encode
    return _toon_encode(encode_dict(scene))
