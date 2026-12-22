"""Archetype (unit-of) reading: a part is a member of a geometry family.
The family is keyed on the signature (counts + rounded aspect + modifiers + material),
which is what Blender already computes. The largest family names the archetype.
A rename leaves the family; a move leaves it; only a real geometry edit (counts/aspect)
moves a part between families, which is when the re-evaluation re-reads it.
This is the 'what is this unit in real life' read, stable to the owner's naming choices."""
from __future__ import annotations

import hashlib, json
from collections import defaultdict

def signature(p: dict) -> str:
    """p: {'nv','ne','nf','asp':[a,b,c],'modifiers':[..],'material':str}"""
    return json.dumps({
        "nv": p.get("nv", 0), "ne": p.get("ne", 0), "nf": p.get("nf", 0),
        "asp": [round(x, 2) for x in p.get("asp", [0.0] * 3)],
        "mk": sorted(p.get("modifiers", [])),
        "mat": p.get("material", ""),
    }, sort_keys=True)

def archetype_of(sig: str) -> str:
    """Name the family from its signature's aspect and face count. The words are chosen
    to mean the real-machine thing, per the owner's vocabulary law: fin, frame, post,
    cylinder, plate, body, block, bolt, part. nf comes from the signature so a
    300-face sculpted body is not misread as a 4-face block."""
    k = json.loads(sig)
    asp = k.get("asp", [0.0] * 3)
    a, b, c = [float(x) for x in asp]
    nf = int(k.get("nf", 0))
    m = max(a, b, c) or 1e-6
    # tiny parts are fasteners, whatever their aspect
    if m < 0.06:
        return "bolt"
    # a dense sculpted or organic shape (many faces, irregular) -> body,
    # checked before the shape rules because face density overrides aspect
    if nf > 200:
        return "body"
    # thin in the vertical axis, wide in both horizontals:
    # a 4-face sheet is a plate; a shaped one (nf >= 8) is a fin / vane / blade
    if c < 0.08 * m:
        return "plate" if nf < 8 else "fin"
    # thin in the depth axis, wide horizontally -> a flat part, could be a frame
    # thin in x or y but tall in z -> a frame (the scissor-lift X pattern)
    if c > 0.5 * m and (a < 0.15 * m or b < 0.15 * m):
        return "frame"
    # tall and thin -> a post / strut / column
    if c > 3 * max(a, b):
        return "post"
    # round (a ~= b) and roughly cubic or tall -> cylinder / hub
    if abs(a - b) < 0.2 * m:
        return "cylinder"
    # flat wide (one axis much smaller than the other two) -> plate / seat / flange
    if c < 0.15 * m:
        return "plate"
    if a < 0.15 * m:
        return "plate"
    if b < 0.15 * m:
        return "plate"
    return "block"

def families(parts: list[dict]) -> list[dict]:
    """parts: each {'name','signature-or-fields','fid',...}. Returns the family list,
    largest first, each with its archetype word, member count, and the member names."""
    by_sig: dict[str, list] = defaultdict(list)
    for p in parts:
        sig = p.get("sig") or (signature(p) if any(k in p for k in ("nv","nf","asp")) else signature(p))
        by_sig[sig].append(p)
    out = []
    for sig, members in by_sig.items():
        arch = archetype_of(sig)
        out.append({"arch": arch, "n": len(members), "sig": sig,
                    "fid": hashlib.sha1(sig.encode()).hexdigest()[:12],
                    "members": [m.get("name","?") for m in members]})
    out.sort(key=lambda f: -f["n"])
    return out

def reading(parts: list[dict], top: int = 16) -> str:
    lines = [f"archetypes: {len(families(parts))} families"]
    for f in families(parts)[:top]:
        lines.append(f"unit-of {f['arch']}  ({f['n']} in scene)  fid={f['fid']}")
        for nm in f["members"][:3]:
            lines.append(f"    {nm}")
    return "\n".join(lines)
