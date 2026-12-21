"""RELATIONS: the typed placement vocabulary of the build protocol. Pure functions, a tokenizer, a match.

A model states HOW a part sits on its parent (one line, fixed grammar); the harness resolves the
line into the offset (dx dy dz) along the parent's own axes from the two sizes. The model never
does arithmetic. Boxes only: a parent frame is its centre, axes x right, y back, z up.

Grammar (one line, keywords in this order; the bracketed parts are optional):
    under P [EDGE1 [inset N]] [EDGE2 [inset2 M]] [gap N]
    on P    [EDGE1 [inset N]] [EDGE2 [inset2 M]] [gap N]
    beside P EDGE [inset N] touching [EDGE2 [inset2 M]] [on floor | height H] [gap N]
    The word 'flush' may be dropped before an edge; two edges place a corner.
    in root on floor | in root height H | in root at X Y Z
EDGES: front (-y) back (+y) left (-x) right (+x).
"""
from __future__ import annotations

import re

NUM = r"-?\d+(?:\.\d+)?"
EDGES = {"front": (1, -1), "back": (1, 1), "left": (0, -1), "right": (0, 1)}   # axis index, sign


class Unknown(Exception):
    pass


def _num(tok: str) -> float:
    if not re.fullmatch(NUM, tok):
        raise Unknown("'%s' is not a plain number" % tok)
    return float(tok)


EDGE_SYNONYMS = {"rear": "back", "rearside": "back", "frontside": "front", "leftside": "left", "rightside": "right", "backside": "back"}


def _edge(tok: str) -> str:
    tok = EDGE_SYNONYMS.get(tok, tok)
    if tok not in EDGES:
        raise Unknown("'%s' is not an edge (front | back | left | right)" % tok)
    return tok


def parse(line: str) -> dict:
    t = line.strip().lower().strip(".,").split()
    t = [x for x in t if x not in ("the", "of", "its", "centred", "centered", "center", "centre", "exactly")]
    rel = {"verb": "", "parent": "", "other": "", "flush": None, "inset": 0.0, "touching": False, "flush2": None, "inset2": 0.0, "floor": False, "height": None, "at": None, "gap": 0.0}
    VERB_SYNONYMS = {"behind": ("beside", "back"), "above": ("on", None), "below": ("under", None), "over": ("on", None), "beneath": ("under", None)}
    if t and t[0] in VERB_SYNONYMS:
        v, edge = VERB_SYNONYMS[t[0]]
        t = [v, t[1]] + ([edge] if edge and (len(t) < 3 or t[2] not in EDGES and t[2] not in EDGE_SYNONYMS) else []) + t[2:] if len(t) > 1 else [v]
    if len(t) >= 3 and t[0] == "span" and t[2] != "root":
        rel.update(verb="span", parent=t[1], other=t[2])
        t = ["span", t[1]] + t[3:]
    match t[:2]:
        case [verb, parent] if verb in ("under", "on", "beside", "span") and parent != "root":
            rel.update(verb=verb, parent=parent)
        case ["in", "root"]:
            rel.update(verb="in", parent="root")
        case _:
            raise Unknown("a relation starts with: under P | on P | beside P EDGE | in root")
    i = 2
    while i < len(t):
        match t[i]:
            case tok if rel["flush"] is None and (tok in EDGES or tok in EDGE_SYNONYMS):
                rel["flush"] = EDGE_SYNONYMS.get(tok, tok); i += 1
            case tok if rel["flush2"] is None and (tok in EDGES or tok in EDGE_SYNONYMS):
                rel["flush2"] = EDGE_SYNONYMS.get(tok, tok); i += 1
            case "flush" if rel["flush"] is None:
                rel["flush"] = _edge(t[i + 1]); i += 2
            case "flush":
                rel["flush2"] = _edge(t[i + 1]); i += 2
            case "inset":
                n = _num(t[i + 1])
                match (rel["flush2"] is not None, rel["inset"]):
                    case (True, 0.0):
                        rel["inset"] = rel["inset2"] = n      # one inset after two edges: both edges
                    case (True, _):
                        rel["inset2"] = n
                    case _:
                        rel["inset"] = n
                i += 2
            case "inset2":
                rel["inset2"] = _num(t[i + 1]); i += 2
            case "touching":
                rel["touching"] = True; i += 1
            case "gap":
                rel["gap"] = _num(t[i + 1]); i += 2
            case "on" if i + 1 < len(t) and t[i + 1] == "floor":
                rel["floor"] = True; i += 2
            case "height":
                rel["height"] = _num(t[i + 1]); i += 2
            case "at":
                rel["at"] = (_num(t[i + 1]), _num(t[i + 2]), _num(t[i + 3])); i += 4
            case tok:
                raise Unknown("cannot read '%s' in the relation" % tok)
    match rel["verb"]:
        case "span" if not (rel["floor"] or rel["height"] is not None or rel["at"]):
            raise Unknown("span needs a height: span A B height H (the part's top at z H) or span A B on floor")
        case "beside" if rel["flush"] is None:
            raise Unknown("beside needs an edge: beside P front|back|left|right")
        case "beside":
            rel["touching"] = rel["touching"] or rel["gap"] == 0.0
        case "in" if not (rel["floor"] or rel["height"] is not None or rel["at"]):
            raise Unknown("in root needs: on floor | height H | at X Y Z")
        case ("under" | "on") if rel["floor"] or rel["height"] is not None:
            raise Unknown("'on floor' and 'height H' go with 'in root' or 'beside', not with under/on")
        case _:
            pass
    return rel


def resolve(rel: dict, parent_size, child_size) -> tuple[float, float, float]:
    """The child's centre offset in the parent's frame (or in root). Boxes only."""
    cx, cy, cz = child_size
    half = (cx / 2, cy / 2, cz / 2)
    match rel["verb"]:
        case "in":
            match (rel["floor"], rel["height"], rel["at"]):
                case (True, _, _):
                    return (0.0, 0.0, cz / 2)
                case (_, h, _) if h is not None:
                    return (0.0, 0.0, h - cz / 2)
                case (_, _, at) if at is not None:
                    return (float(at[0]), float(at[1]), float(at[2]))
                case _:
                    raise Unknown("in root needs: on floor | height H | at X Y Z")
        case "span":
            raise Unknown("span is resolved by the harness from both parts' world positions (relations.world_span)")
        case "under" | "on" | "beside":
            if parent_size is None:
                raise Unknown("the parent's size is not known yet")
            px, py, pz = parent_size
            phalf = (px / 2, py / 2, pz / 2)
            out = [0.0, 0.0, 0.0]
            if rel["verb"] == "beside":
                ax, sg = EDGES[rel["flush"]]
                out[ax] = sg * (phalf[ax] + half[ax] + rel["gap"])
                if rel["flush2"] in EDGES:
                    ax2, sg2 = EDGES[rel["flush2"]]
                    out[ax2] = sg2 * (phalf[ax2] - half[ax2] - rel["inset2"])
                match (rel["floor"], rel["height"]):
                    case (True, _):
                        out[2] = cz / 2
                    case (_, h) if h is not None:
                        out[2] = h - cz / 2
                    case _:
                        out[2] = 0.0
                return (out[0], out[1], out[2])
            sign = -1.0 if rel["verb"] == "under" else 1.0
            out[2] = sign * (phalf[2] + half[2] + rel["gap"])
            for edge, inset in ((rel["flush"], rel["inset"]), (rel["flush2"], rel["inset2"])):
                if edge in EDGES:
                    ax, sg = EDGES[edge]
                    out[ax] = sg * (phalf[ax] - half[ax] - inset)
            return (out[0], out[1], out[2])
        case _:
            raise Unknown("unknown verb %s" % rel["verb"])


def world_span(rel: dict, a: tuple, b: tuple, cz: float) -> tuple:
    """The centre between two parts' world centres (x, y), z by the height (top at H) or the floor."""
    x, y = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
    z = cz / 2 if rel["floor"] else (rel["height"] - cz / 2 if rel["height"] is not None else 0.0)
    return (x, y, z)


VOCAB = ("RELATIONS, answer exactly one:\n"
         "under P  |  on P  |  under P EDGE1 [inset N] EDGE2 [inset2 M]  |  on P EDGE1 [inset N] EDGE2 [inset2 M]  |  "
         "beside P EDGE touching [on floor | height H]  |  beside P EDGE touching EDGE2  |  in root on floor  |  in root height H  |  in root at X Y Z\n"
         "span A B height H  (the part lies between A and B: the harness centres it; its top at z H)\n"
         "(optional at the end: gap N). EDGE is front back left right (front is -y, the user's side). "
         "A box's frame is its centre; under = below the parent touching it; an edge after the parent = the child's outer face level with that edge "
         "of the parent (two edges place a corner: 'under seat front left inset 20'); inset N = that face N mm inside; height H = the part's top at z H; "
         "on floor = the part stands on the floor. beside P EDGE touching = next to P, face to face; give it on floor or height H.")
