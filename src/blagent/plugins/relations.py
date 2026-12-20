"""RELATIONS: the typed placement vocabulary of the build protocol. Pure functions, no branching.

A model states HOW a part sits on its parent (one line, fixed grammar); the harness resolves the
line into the offset (dx dy dz) along the parent's own axes from the two sizes. The model never
does arithmetic. Boxes only: a parent frame is its centre, axes x right, y back, z up.

Grammar (one line):
    under P                          below the parent, touching, centred
    on P                             above the parent, touching, centred
    under P flush EDGE [inset N]     below, the child's outer face on EDGE of the parent (N mm inside)
    on P flush EDGE [inset N]
    beside P EDGE touching           next to the parent on EDGE, face to face, centred on the other axes
    beside P EDGE touching flush EDGE2
    in root on floor                 the base part: standing on the floor, centred on x 0 y 0
    in root height H                 the base part: its TOP at z H, centred on x 0 y 0
    in root at X Y Z                 explicit
Any line may end with 'gap N' (a clearance instead of contact along the placing axis).
EDGES: front (-y) back (+y) left (-x) right (+x).
"""
from __future__ import annotations

import re

NUM = r"-?\d+(?:\.\d+)?"
EDGES = {"front": (1, -1), "back": (1, 1), "left": (0, -1), "right": (0, 1)}   # axis index, sign
REL = re.compile(r"^(under|on|beside|in)\s+(\w+)(?:\s+(flush)\s+(front|back|left|right))?(?:\s+(?:inset)\s+(%s))?"
                 r"(?:\s+(touching))?(?:\s+(flush)\s+(front|back|left|right))?(?:\s+(on)\s+(floor)|\s+(height)\s+(%s)|\s+at\s+(%s)\s+(%s)\s+(%s))?"
                 r"(?:\s+gap\s+(%s))?\s*$" % (NUM, NUM, NUM, NUM, NUM, NUM))


class Unknown(Exception):
    pass


def parse(line: str) -> dict:
    m = REL.match(line.strip().lower())
    if not m:
        raise Unknown("not a relation line: %s" % line)
    g = m.groups()
    return {"verb": g[0], "parent": g[1], "flush": g[2] and g[3], "inset": float(g[4] or 0), "touching": bool(g[5]), "flush2": g[6] and g[7],
            "floor": g[8] == "on", "height": g[9], "at": (g[11], g[12], g[13]) if g[11] is not None else None, "gap": float(g[14] or 0)}


def resolve(rel: dict, parent_size: tuple[float, float, float] | None, child_size: tuple[float, float, float]) -> tuple[float, float, float]:
    """The child's centre offset in the parent's frame (or in root)."""
    cx, cy, cz = child_size
    half = (cx / 2, cy / 2, cz / 2)
    out = [0.0, 0.0, 0.0]
    match rel["verb"]:
        case "in":
            match (rel["floor"], rel["height"], rel["at"]):
                case (True, _, _):
                    return (0.0, 0.0, cz / 2)
                case (_, h, _) if h is not None:
                    return (0.0, 0.0, float(h) - cz / 2)
                case (_, _, at) if at is not None:
                    return tuple(float(v) for v in at)
                case _:
                    raise Unknown("in root needs: on floor | height H | at X Y Z")
        case "under" | "on" | "beside":
            if parent_size is None:
                raise Unknown("the parent's size is not known yet")
            px, py, pz = parent_size
            phalf = (px / 2, py / 2, pz / 2)
            sign = -1.0 if rel["verb"] == "under" else 1.0
            gap = rel["gap"]
            if rel["verb"] == "beside":
                ax, sg = EDGES[rel["flush"]] if rel["flush"] in EDGES else (1, -1)
                out[ax] = sg * (phalf[ax] + half[ax] + gap)
                if rel["flush2"] in EDGES:
                    ax2, sg2 = EDGES[rel["flush2"]]
                    out[ax2] = sg2 * (phalf[ax2] - half[ax2] - rel["inset"])
                return tuple(out)
            out[2] = sign * (phalf[2] + half[2] + gap)
            if rel["flush"] in EDGES:
                ax, sg = EDGES[rel["flush"]]
                out[ax] = sg * (phalf[ax] - half[ax] - rel["inset"])
            return tuple(out)
        case _:
            raise Unknown("unknown verb %s" % rel["verb"])


VOCAB = """RELATIONS (answer exactly one):
under P | on P | under P flush EDGE [inset N] | on P flush EDGE [inset N] | beside P EDGE touching | beside P EDGE touching flush EDGE2 | in root on floor | in root height H | in root at X Y Z   (optional suffix: gap N)
EDGE is front (-y) back (+y) left (-x) right (+x). A box's frame is its centre; its size must be answered first."""
