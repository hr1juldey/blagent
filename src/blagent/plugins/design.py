"""THE DESIGN TOOL (docs/BUILD_PROTOCOL.md): the worker answers the questions, the tool writes the program.

Q2  tree        'name = child + child' lines (a group) or a bare 'name' / 'name = box' / 'name = revolve' (a leaf)
Q3  residence   'LEAF in PARENT at DX DY DZ ...'   PARENT is a leaf or root; the offset runs along the parent's own axes
Q4  size        '... size SX SY SZ KIND "cite"' (a box, frame = its centre)
                 '... size profile R Z R Z ... KIND "cite"' (a revolved profile, frame = its base plane)
                 optional 'gap N' before KIND: a clearance instead of a seat
The tool refuses an incomplete design naming the leaf and the missing question, else writes the pack (Q5).
Nothing here touches the kernel: the output is an ordinary pack the frozen cycle assembles.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PACKS = ROOT / "src/blagent/isa/packs"
KINDS = ("MEASURED", "DERIVED", "OWNER", "STANDARD")
NUM = r"-?\d+(?:\.\d+)?"
NAME = r"[a-z][a-z0-9_]{0,39}"


class Refused(Exception):
    pass


def _tokens(line: str) -> list[str]:
    out, i = [], 0
    while i < len(line):
        c = line[i]
        if c.isspace():
            i += 1
        elif c == '"':
            j = line.index('"', i + 1)
            out.append(line[i:j + 1])
            i = j + 1
        else:
            j = i
            while j < len(line) and not line[j].isspace() and line[j] != '"':
                j += 1
            out.append(line[i:j])
            i = j
    return out


def parse_tree(text: str) -> tuple[dict, dict, str]:
    groups: dict[str, list[str]] = {}
    leaves: dict[str, str] = {}
    order: list[str] = []
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line:
            continue
        if "=" in line:
            lhs, rhs = (s.strip() for s in line.split("=", 1))
            if not re.fullmatch(NAME, lhs):
                raise Refused("Q2: '%s' is not a part name (lowercase letters, digits, underscore)" % lhs)
            if rhs.lower() in ("box", "revolve", "rev", "lathe", "profile"):
                leaves[lhs] = "revolve" if rhs.lower() != "box" else "box"
            else:
                kids = [k.strip() for k in re.split(r"\+|,", rhs) if k.strip()]
                bad = [k for k in kids if not re.fullmatch(NAME, k)]
                if not kids or bad:
                    raise Refused("Q2: '%s = %s' is neither a decomposition (name + name + ...) nor a primitive (box | revolve)" % (lhs, rhs))
                groups[lhs] = kids
            order.append(lhs)
        elif re.fullmatch(NAME, line):
            leaves[line] = "box"
            order.append(line)
        else:
            raise Refused("Q2: cannot read the line '%s' (expected 'name = child + child' or a leaf 'name = box')" % line)
    if not order:
        raise Refused("Q2: the tree is empty")
    root = order[0]
    seen: set[str] = set()

    def walk(n: str, path: str) -> None:
        if n in seen:
            raise Refused("Q2: '%s' appears twice (cycle or duplicate) under %s" % (n, path or root))
        seen.add(n)
        if n in groups:
            for k in groups[n]:
                if k not in groups and k not in leaves:
                    raise Refused("Q2: '%s' names the part '%s' which is never defined (define it as a group or a leaf = box | revolve)" % (n, k))
                walk(k, n)
        elif n not in leaves:
            raise Refused("Q2: the part '%s' is never defined" % n)

    walk(root, "")
    orphans = [n for n in order if n not in seen]
    if orphans:
        raise Refused("Q2: %s is defined but hangs nowhere in the tree (every part is reached from '%s')" % (", ".join(orphans), root))
    return groups, leaves, root


def _strip_comment(line: str) -> str:
    """Cut at the first ';' that is outside the citation quotes (a citation may hold ';' and formulas)."""
    q = False
    for i, c in enumerate(line):
        if c == '"':
            q = not q
        elif c == ";" and not q:
            return line[:i]
    return line


def _num(tok: str, where: str) -> float:
    if not re.fullmatch(NUM, tok):
        raise Refused("Q3/Q4: '%s' is not a plain number (%s); write the value, the formula goes in the citation" % (tok, where))
    return float(tok)


def parse_residences(text: str, leaves: dict) -> dict:
    res: dict[str, dict] = {}
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line:
            continue
        t = _tokens(line)
        try:
            leaf, kw_in, parent, kw_at = t[0], t[1], t[2], t[3]
            dx, dy, dz = (_num(x, line) for x in t[4:7])
            tilt = (0.0, 0.0, 1.0)
            i = 7
            if t[i] == "tilt":   # optional: the leaf's own axis (a stick along any direction), unit length
                tx, ty, tz = (_num(x, line) for x in t[i + 1:i + 4])
                n = (tx * tx + ty * ty + tz * tz) ** 0.5
                assert n > 0
                tilt = (tx / n, ty / n, tz / n)
                i += 4
            assert t[i] == "size"
        except (AssertionError, IndexError, ValueError):
            raise Refused("Q3: cannot read '%s' (expected: LEAF in PARENT at DX DY DZ size ... KIND \"cite\")" % line)
        if kw_in != "in" or kw_at != "at":
            raise Refused("Q3: '%s' must read 'LEAF in PARENT at DX DY DZ'" % line)
        if leaf not in leaves:
            raise Refused("Q3: '%s' is not a leaf; residences are answered per leaf (the primitives)" % leaf)
        if leaf in res:
            raise Refused("Q3: '%s' has two residence lines; keep one" % leaf)
        if parent != "root" and parent not in leaves:
            raise Refused("Q3: '%s' resides in '%s', which is a group or unknown; a group has no frame: name the LEAF it sits on (or root)" % (leaf, parent))
        if parent == leaf:
            raise Refused("Q3: '%s' cannot reside in itself" % leaf)
        i = i + 1
        kind = "box"
        if i < len(t) and t[i] == "profile":
            kind, i = "revolve", i + 1
        vals = []
        while i < len(t) and re.fullmatch(NUM, t[i]):
            vals.append(_num(t[i], line))
            i += 1
        if kind == "box" and len(vals) != 3:
            raise Refused("Q4: '%s': a box has exactly three sizes SX SY SZ (got %d numbers); a round part starts with the word 'profile'" % (leaf, len(vals)))
        if kind == "revolve" and (len(vals) < 4 or len(vals) % 2):
            raise Refused("Q4: '%s': a profile is (radius height) pairs, at least two pairs, an even count (got %d numbers)" % (leaf, len(vals)))
        gap = 0.0
        if i < len(t) and t[i] == "gap":
            gap, i = _num(t[i + 1], line), i + 2
        if i >= len(t) or t[i] not in KINDS:
            raise Refused("Q4: '%s': the size line ends with its SOURCE KIND (MEASURED | DERIVED | OWNER | STANDARD) and a quoted citation" % leaf)
        src = t[i]
        i += 1
        if i >= len(t) or not (t[i].startswith('"') and t[i].endswith('"')):
            raise Refused("Q4: '%s': the citation is a quoted string after the kind" % leaf)
        res[leaf] = {"parent": parent, "at": (dx, dy, dz), "tilt": tilt, "kind": kind, "vals": vals, "gap": gap, "src": src, "cite": t[i][1:-1]}
    missing = [l for l in leaves if l not in res]
    if missing:
        raise Refused("Q3/Q4: no residence and size for %s (every leaf answers: in which parent, at which offset, which size, which source)" % ", ".join(missing))
    return res


def _reg(name: str, v: float, src: str, cite: str, used: dict, lines: list[str]) -> str:
    if v == 0:
        return "zero"
    if name in used:
        return name
    used[name] = v
    lines.append('nm %s %s %s "%s"' % (name, ("%g" % v), src, cite.replace('"', "'")))
    return name


def design(name: str, tree: str, residences: str) -> dict:
    """Returns {'leaves', 'seats', 'text', 'tree'} or raises Refused with the question to re-answer."""
    if not re.fullmatch(NAME, name):
        raise Refused("the pack name must be lowercase letters, digits, underscore (1-40)")
    groups, leaves, root = parse_tree(tree)
    res = parse_residences(residences, leaves)
    used: dict[str, float] = {}
    nums: list[str] = []
    frames: list[str] = []
    parts: list[str] = []
    places: list[str] = []
    seats: list[str] = []
    frames.append("fr f_root zero zero zero 0 0 1")
    for leaf, r in res.items():
        src, cite = r["src"], r["cite"]
        dx, dy, dz = (_reg("%s_%s" % (leaf, ax), v, src, cite, used, nums) for ax, v in zip(("dx", "dy", "dz"), r["at"]))
        if r["parent"] == "root":
            frames.append("fr f_%s %s %s %s %s %s %s" % ((leaf, dx, dy, dz) + tuple("%g" % v for v in r["tilt"])))
        else:
            frames.append("lc f_%s f_%s %s %s %s" % (leaf, r["parent"], dx, dy, dz))
            g = "zero" if r["gap"] == 0 else _reg("%s_gap" % leaf, r["gap"], src, cite, used, nums)
            seats.append("fl %s %s %s" % (leaf, r["parent"], g))
        if r["kind"] == "box":
            sx, sy, sz = (_reg("%s_s%s" % (leaf, ax), v, src, cite, used, nums) for ax, v in zip(("x", "y", "z"), r["vals"]))
            parts.append("bx %s 1 %s %s %s" % (leaf, sx, sy, sz))
        else:
            regs = [_reg("%s_p%d%s" % (leaf, k // 2 + 1, "r" if k % 2 == 0 else "z"), v, src, cite, used, nums) for k, v in enumerate(r["vals"])]
            parts.append("rv %s 1 %d %s" % (leaf, len(regs) // 2, " ".join(regs)))
        places.append("at %s f_%s" % (leaf, leaf))
    title = root.capitalize()
    head = ["; %s -- written by the design tool from the BUILD PROTOCOL answers (docs/BUILD_PROTOCOL.md)." % title,
            "; Q2 the tree:"] + [";   %s = %s" % (g, " + ".join(kids)) for g, kids in groups.items()] + \
           [";   %s = %s" % (l, k) for l, k in leaves.items()] + \
           ["; Q3/Q4 residences:"] + [";   %s in %s at %s  (%s, %s)" % (l, r["parent"], " ".join("%g" % v for v in r["at"]), r["kind"], r["src"]) for l, r in res.items()] + \
           [".pack %s" % title, ".units mm deg",
            ".type nm NAME VALRAW SRCKIND STRING", ".type fr NAME NUM NUM NUM DIR DIR DIR", ".type lc NAME FRAME NUM NUM NUM",
            ".type bx NAME COUNT NUM NUM NUM", ".type rv NAME COUNT COUNT PAIRS", ".type at PART FRAME", ".type fl PART PART NUM",
            ".type mt PART COLOR COLOR COLOR", 'nm zero 0 DERIVED "a face seat"']
    text = "\n".join(head + nums + [".frame"] + frames + [".part"] + parts + places + [".joint", ".proof"] + seats + [".end"]) + "\n"
    p = PACKS / ("%s_pack.isa" % name)
    p.write_text(text)
    return {"leaves": len(leaves), "seats": len(seats), "text": text, "pack": str(p.relative_to(ROOT)), "tree": {"groups": groups, "leaves": leaves, "root": root}}
