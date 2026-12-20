"""THE COMPILER (S1c, pack-agnostic): ANY ISA pack that assembles -> a make program.

    uv run python -m blagent.isa.compile src/blagent/isa/packs/station_pack.isa \
        --out <corpus>/isa_station.py --pencil station_pencil.json

One opcode -> one verbs/part-helper call, driven by the pack MODEL (no per-pack tables):
`fr`/`lc` -> world Frame matrices (origin+normal+optional ROLL about the normal, degrees),
`rv` -> revolve(), `bx` -> a chamfered hull, `rg` -> the ring feature the pack names
(ears | heads), `gd` -> the pad screw grid, `hl` -> a bore cut at the joint frame (bore
radius = the pin radius it serves: contact by construction), `cp` -> the proto rebuilt
under the copy's name, `at` -> at(), `mt` -> material(), `jo` -> joint() (eager input
sockets), `ctc` -> declared contacts + synthesized pins, `fl` -> declared floats. The
PROXY table is computed from the parts' own dimensions (profile/size + feature extents),
not a fixed dict; the number set is the pack's own registers (no fixed _NUM_KEYS). The
telescope (`ctc ... tel` + L_min/L_max/rod_clear registers) drives a StretchLink rod.
The compiler also emits the PENCIL SCENE bounds and `check_containment`, the 3D-vs-3D gate.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from .notation import Scene, load_isa

DEFAULT_BORE_R = 0.02   # m, when the pack names no pin radius at all


# --------------------------------------------------------------------------
# frame algebra (nodekit.verbs.Frame conventions) with optional ROLL
# --------------------------------------------------------------------------


def _basis(normal):
    n = math.sqrt(sum(v * v for v in normal)) or 1.0
    z = tuple(v / n for v in normal)
    up = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 0.0, 1.0)
    d = sum(up[i] * z[i] for i in range(3))
    x = tuple(up[i] - d * z[i] for i in range(3))
    ln = math.sqrt(sum(v * v for v in x))
    x = tuple(v / ln for v in x)
    y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
    return x, y, z


def _mul(a, b):
    """4x4 matrix product a @ b (column-vector convention, rows are the matrix)."""
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)) for i in range(4))


def _trans(x, y, z):
    return ((1.0, 0.0, 0.0, x), (0.0, 1.0, 0.0, y), (0.0, 0.0, 1.0, z), (0.0, 0.0, 0.0, 1.0))


def _rotz(deg):
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return ((c, -s, 0.0, 0.0), (s, c, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))


_IDENTITY = _trans(0.0, 0.0, 0.0)


def world_frames(scene: Scene) -> dict[str, dict]:
    """Every frame's world 4x4 (basis columns + origin), roll applied about the frame normal."""
    out: dict[str, dict] = {}
    pending = {f.name: f for f in scene.frames}
    while pending:
        for name, f in list(pending.items()):
            roll = float(getattr(f, "roll", 0.0) or 0.0)
            if f.parent is None:
                x, y, z = _basis(f.normal)
                m = ((x[0], y[0], z[0], f.origin[0]), (x[1], y[1], z[1], f.origin[1]),
                     (x[2], y[2], z[2], f.origin[2]), (0.0, 0.0, 0.0, 1.0))
            elif f.parent in out:
                lx, ly, lz = f.local or (0.0, 0.0, 0.0)
                m = _mul(out[f.parent]["m"], _mul(_trans(lx, ly, lz), _rotz(roll)))
            elif f.parent not in pending:
                raise ValueError(f"frame {name}: unknown parent {f.parent}")
            else:
                continue
            out[name] = {"m": m, "roll": roll}
            pending.pop(name)
    return out


def _origin(m):
    return (m[0][3], m[1][3], m[2][3])


def _axis_world(m, axis):
    j = next(k for k, v in enumerate(axis) if v)
    s = 1.0 if axis[j] > 0 else -1.0
    return tuple(s * m[i][j] for i in range(3))


def _euler_of(m):
    """The frame matrix's rotation as XYZ Euler degrees (for emitted Transforms)."""
    d = lambda v: round(math.degrees(v), 6)
    sy = math.hypot(m[0][0], m[1][0])
    if sy >= 1e-9:
        return (d(math.atan2(m[2][1], m[2][2])), d(math.atan2(-m[2][0], sy)),
                d(math.atan2(m[1][0], m[0][0])))
    return (d(math.atan2(-m[1][2], m[1][1])), d(math.atan2(-m[2][0], sy)), 0.0)


def _registers(scene: Scene, text: str | None = None) -> dict[str, float]:
    regs = dict(getattr(scene, "registers", None) or {})
    if text is not None:
        for line in text.splitlines():
            line = line.split(";")[0].strip()
            if line.startswith("nm ") or line.startswith("src "):
                parts_ = line.split()
                if line.startswith("nm ") and len(parts_) >= 3:
                    try:
                        regs[parts_[1]] = float(parts_[2])
                    except ValueError:
                        pass
    return regs


def _len(regs, key, default=None):
    v = regs.get(key)
    return default if v is None else v / 1000.0


# --------------------------------------------------------------------------
# part geometry analysis (generic, from the pack's own dimensions)
# --------------------------------------------------------------------------


def _face_z(profile, r):
    """The part's own outline: the highest profile z reached at radius r (m in, m out)."""
    best = None
    n = len(profile)
    for k in range(n):
        r1, z1 = profile[k]
        r2, z2 = profile[(k + 1) % n]
        if abs(r2 - r1) < 1e-12:
            if abs(r - r1) < 1e-9:
                best = max(best, z1, z2) if best is not None else max(z1, z2)
            continue
        if min(r1, r2) - 1e-12 <= r <= max(r1, r2) + 1e-12:
            t = (r - r1) / (r2 - r1)
            best = max(best, z1 + t * (z2 - z1)) if best is not None else z1 + t * (z2 - z1)
    return best


def _axis_str(axis):
    names = ("X", "Y", "Z")
    i = next(k for k, v in enumerate(axis) if v)
    return ("+" if axis[i] > 0 else "-") + names[i]


def _local_dir(rot3, d):
    return tuple(sum(rot3[i][j] * d[j] for j in range(3)) for i in range(3))


def _dir_euler(d):
    """XYZ Euler degrees that turn +Z into the unit direction d (for bore/pin cutters)."""
    h = math.hypot(d[0], d[1])
    b = math.acos(max(-1.0, min(1.0, d[2])))
    c = math.atan2(d[1], d[0]) if h > 1e-9 else 0.0
    return (0.0, round(math.degrees(b), 6), round(math.degrees(c), 6))


def _part_bounds(scene, regs, wf, rings_of, grids_of):
    """Per-part local bounds + feature specs, all derived from the pack's own numbers."""
    bore_r_of = _bore_radii(scene, regs)
    specs: dict[str, dict] = {}
    for p in scene.parts:
        if p.kind == "revolved":
            prof = [(r, z) for r, z in (p.profile or [])]
            rmax = max(r for r, _ in prof)
            zlo = min(z for _, z in prof)
            zhi = max(z for _, z in prof)
            spec = {"op": "rv", "name": p.name, "profile": prof,
                    "profile_mm": [[round(r * 1000.0, 6), round(z * 1000.0, 6)] for r, z in prof],
                    "xy": rmax, "z": [zlo, zhi], "rings": [], "grids": [], "bores": []}
        else:
            sx, sy, sz = p.size
            spec = {"op": "bx", "name": p.name, "size": [sx, sy, sz],
                    "xy": max(sx, sy) / 2.0, "z": [-sz / 2.0, sz / 2.0],
                    "rings": [], "grids": [], "bores": []}
        for rg in rings_of.get(p.name, []):
            fb = _face_z(p.profile, rg.r_m) if p.kind == "revolved" else spec["z"][1]
            base = fb if fb is not None else spec["z"][1]
            is_ear = ("lug" in rg.name or "ear" in rg.name)
            bore_r = bore_r_of.get(_bore_frame_of(scene, p.name, rg), DEFAULT_BORE_R)
            if is_ear:
                ear_t = _len(regs, "ear_t", 0.11)
                ear_w = _len(regs, "ear_w", 0.10)
                lug_h = _len(regs, "lug_h", 0.14)
                pin_z = _pin_z_local(scene, wf, p, rg)
                top = (pin_z if pin_z is not None else base + lug_h) + lug_h / 2.0
                spec["rings"].append({"name": rg.name, "n": rg.n, "r": rg.r_m,
                                      "start": rg.start_deg, "sweep": rg.sweep_deg,
                                      "style": "ears", "base": base, "top": top,
                                      "pin_z": pin_z,
                                      "dz": ((base + top) / 2.0 - pin_z) if pin_z is not None else 0.0,
                                      "size": [ear_t, ear_w, top - base],
                                      "gap": 0.0325 + ear_t / 2.0 + 0.005, "bore_r": bore_r})
                spec["xy"] = max(spec["xy"], rg.r_m + ear_t / 2.0 + 0.01 + ear_t / 2.0)
                spec["z"][1] = max(spec["z"][1], top)
            else:
                r_h = min(max(rg.r_m * 0.09, 0.012), 0.05)
                h = 0.04
                spec["rings"].append({"name": rg.name, "n": rg.n, "r": rg.r_m,
                                      "start": rg.start_deg, "sweep": rg.sweep_deg,
                                      "style": "heads", "base": base, "r_head": r_h, "h": h})
                spec["xy"] = max(spec["xy"], rg.r_m + r_h)
                spec["z"][1] = max(spec["z"][1], base + h)
        for gd in grids_of.get(p.name, []):
            spec["grids"].append({"name": gd.name, "nx": gd.nx, "ny": gd.ny,
                                  "px": gd.dx_m, "py": gd.dy_m})
            spec["z"][1] += 0.02
        specs[p.name] = spec
    return specs


def _bore_radii(scene, regs):
    out = {}
    for p in scene.parts:
        for bf in p.bores:
            r = regs.get(f"{bf}_pin_r")
            if r is None:
                r = regs.get("pin_r")
            out[bf] = (r if r is not None else DEFAULT_BORE_R * 1000.0) / 1000.0
    return out


def _bore_frame_of(scene, part, rg):
    """The bore frame at (approximately) the ring's radius, for the ear bore radius."""
    for p in scene.parts:
        if p.name != part:
            continue
        for bf in p.bores:
            f = next(q for q in scene.frames if q.name == bf)
            o = f.origin if f.parent is None else f.local
            r = math.hypot(o[0], o[1])
            if abs(r - rg.r_m) < 0.02:
                return bf
    return None


def _pin_z_local(scene, wf, part, rg):
    """The pin axis height (part-local z) of the bore frame nearest the ring radius."""
    bf = _bore_frame_of(scene, part, rg)
    if bf is None:
        return None
    pm = wf.get(part.frame, {}).get("m") if part.frame else None
    bm = wf[bf]["m"]
    o = _origin(bm)
    if pm is None:
        return o[2]
    r3 = ((pm[0][0], pm[0][1], pm[0][2]), (pm[1][0], pm[1][1], pm[1][2]),
          (pm[2][0], pm[2][1], pm[2][2]))
    po = _origin(pm)
    v = [o[k] - po[k] for k in range(3)]
    return sum(r3[k][j] * v[j] for j in range(3) for k in (k,) if False) if False else \
        tuple(sum(r3[i][j] * v[j] for j in range(3)) for i in range(3))[2]


# --------------------------------------------------------------------------
# pencil scene (proxies from the parts' own dimensions) + the containment gate
# --------------------------------------------------------------------------


def pencil_json(scene: Scene, specs: dict, wf: dict) -> dict:
    out = {}
    for p in scene.parts:
        if p.frame is None or p.frame not in wf:
            continue
        f = wf[p.frame]
        m = f["m"]
        spec = specs[p.name]
        # DEFECT 2 (ledger 21 Dec 2026): the proxy squared every box footprint (xy = max(sx, sy) / 2 on
        # both axes), so a 350 x 20 panel drew as a 350 x 350 block and the containment gate was loose.
        hx, hy = (spec["size"][0] / 2.0, spec["size"][1] / 2.0) if spec["op"] == "bx" else (spec["xy"], spec["xy"])
        z0, z1 = spec["z"]
        lo = [1e9] * 3
        hi = [-1e9] * 3
        for sx in (-hx, hx):
            for sy in (-hy, hy):
                for sz in (z0, z1):
                    for k in range(3):
                        w = _origin(m)[k] + sum(m[i][k] * c for i, c in enumerate((sx, sy, sz)))
                        lo[k] = min(lo[k], w)
                        hi[k] = max(hi[k], w)
        out[p.name] = {"frame": p.frame, "lo": [round(v, 4) for v in lo],
                       "hi": [round(v, 4) for v in hi],
                       "rv": spec["profile"] if spec["op"] == "rv" else None,
                       "rv_mm": spec.get("profile_mm")}
    return out


def check_containment(census: dict, pencil: dict, tol_mm: float = 2.0) -> list:
    """3D-vs-3D gate: every realized part box must lie within its proxy box (+-tol mm)."""
    bad = []
    for part, box in census.items():
        if part not in pencil or not isinstance(box, list) or len(box) < 7:
            continue
        lo = [box[1], box[3], box[5]]
        hi = [box[2], box[4], box[6]]
        p = pencil[part]
        for k, axis in enumerate("xyz"):
            if lo[k] < p["lo"][k] - tol_mm / 1000.0 or hi[k] > p["hi"][k] + tol_mm / 1000.0:
                bad.append({"part": part, "axis": axis, "realized": [round(lo[k], 4), round(hi[k], 4)],
                            "proxy": [p["lo"][k], p["hi"][k]]})
    return bad


# --------------------------------------------------------------------------
# the emitted make program (generic runtime: one helper per opcode)
# --------------------------------------------------------------------------

_PROGRAM = '''"""__PACKNAME__: GENERATED from __PACKFILE__ by blagent.isa.compile (pack-agnostic S1c).
One opcode -> one verbs/part-helper call: frames (origin+normal+roll) as world matrices, rv/bx
parts about their own origin, rg ring features the pack names, gd screw grids, hl bores at the
joint frames (bore r = the served pin r: contact by construction), synthesized pins at the `ctc
pin` frames, a StretchLink rod for the `ctc tel` child when the pack declares L_min/L_max.
Do not edit: regenerate from the pack."""
import math

import bpy

import nodekit.verbs as VB
from nodekit.graph import Graph
from nodekit.rig import StretchLink
from nodekit.verbs import (Frame, assembly, at, joint, local, material, proto, revolve, ring, use,
                           _transform)
from corpus.room_lived_in import (ASSEMBLIES, _Report, _mat, _place, _stamp, cone, join)

VIEWS = __VIEWS__

JOINT_DECLS = __JOINT_DECLS__
FRAME_SPECS = __FRAME_SPECS__      # (name, parent|None, offset(3), roll_deg)
PART_SPECS = __PART_SPECS__
PIN_SPECS = __PIN_SPECS__          # (name, frame, r, span, head_r, axis_euler_xyz_deg)
PENCIL = __PENCIL_JSON__
DECLARED_CONTACTS = __DECLARED_CONTACTS__
DECLARED_FLOATS = __DECLARED_FLOATS__
CHAIN_X_MAX = __CHAIN_X_MAX__      # the pack's own chain-axis x-span threshold (nm station_x_max), metres
CHAIN_GATE = __CHAIN_GATE__        # pack-declared chain gate: parts, thresholds; undeclared -> not applied
DECLARED_AXIS = __DECLARED_AXIS__      # part -> "+X" etc.; the make round measures it per state
BORE_FRAMES = __BORE_FRAMES__          # part -> its bore frames (pin-mediated pair classification)
PIN_FRAMES = __PIN_FRAMES__            # frames that carry a synthesized pin
PROFILE_GATE = __PROFILE_GATE__        # declared axial extents per radial band, from the profile
FACE_PROOFS = __FACE_PROOFS__          # .proof face PART R_LO R_HI AXIS SIDE: the make round measures the band's end
CONTACT_TOL = __CONTACT_TOL__          # the declared-pair tolerance (nm clr_tol), mm: a seat reads gap +- tol

_M = {}


def _mats():
    _M.update({"steel": _mat("GN Steel", (0.74, 0.74, 0.76), 0.3, metal=1.0),
               "sage": _mat("GN Sage", (0.55, 0.60, 0.45), 0.55),
               "silver": _mat("GN Silver", (0.86, 0.87, 0.89), 0.25, metal=1.0),
               "iron": _mat("GN Iron", (0.10, 0.10, 0.12), 0.5, metal=0.6)})


def _frames():
    F = {}
    for name, parent, off, roll in FRAME_SPECS:
        if parent is None:
            base = Frame(off, __ROOT_NORMALS__[name])
        else:
            base = local(F[parent], *off)
        if roll:
            t = math.radians(roll)
            c, s = math.cos(t), math.sin(t)
            rz = ((c, -s, 0.0, 0.0), (s, c, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))
            base = Frame.of(tuple(tuple(sum(base.m[i][k] * rz[k][j] for k in range(4))
                                        for j in range(4)) for i in range(4)))
        F[name] = base
    return F


def _rcyl(g, label, r, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, verts=24, fill="NGON"):
    from corpus.room_lived_in import sharp
    c = g.node("GeometryNodeMeshCylinder", label, props={"fill_type": fill}, Vertices=verts, Radius=r, Depth=depth)
    return _place(g, label, sharp(g, label, c["Mesh"]), loc, rot, mat)


def _diff(g, label, a, cuts, solver="EXACT"):
    extra = {"Self Intersection": True} if solver == "EXACT" else {}
    return g.node("GeometryNodeMeshBoolean", label, props={"operation": "DIFFERENCE", "solver": solver},
                  **{"Mesh 1": a, "Mesh 2": join(g, label + " cutters", cuts), **extra})["Mesh"]


def _chull(g, label, size, loc, mat, ch=0.0):
    """A box is its declared size, square edges. Until 21 Dec every bx carried a hidden 12 mm chamfer
    (three shrunken blanks hulled): a rail end 18 x 80 came out 2 x 56 and a declared 0 mm seat read 1.414.
    A chamfer is a number like any other: none unless a pack declares it."""
    blanks = []
    for i in range(3):
        s = [float(v) for v in size]
        for j in range(3):
            if j != i:
                s[j] = max(s[j] - 2.0 * ch, 0.002)
        b = g.node("GeometryNodeMeshCube", "%s blank %d" % (label, i), Size=tuple(s))["Mesh"]
        blanks.append(_place(g, "%s blank %d" % (label, i), b, loc))
    hull = g.node("GeometryNodeConvexHull", label + " chamfered", Geometry=join(g, label + " blanks", blanks))
    return _place(g, label, hull["Convex Hull"], mat=mat)


def _ring_feature(g, spec, mat):
    """rg -> the ring feature the pack names: bored ear pairs ('lug'/'ear'), else fastener heads."""
    name = spec["name"]
    if spec["style"] == "ears":
        t, w, h = spec["size"]
        dz = spec.get("dz", 0.0)
        ears = [_place(g, name, g.node("GeometryNodeMeshCube", "%s ear %s" % (name, s),
                                       Size=(t, w, h))["Mesh"], (sgn * spec["gap"], 0, dz))
                for sgn, s in ((1, "+"), (-1, "-"))]
        cut = _rcyl(g, name, spec["bore_r"], 0.6, rot=(0, 90, 0))
        geo = _diff(g, name, join(g, name, ears), [cut])
        pr = proto(geo, ((-spec["gap"] - t / 2, -w / 2, -h / 2),
                         (spec["gap"] + t / 2, w / 2, h / 2)), name)
        return at(pr, on=ring(spec["n"], spec["r"], start=spec["start"], angle=spec["sweep"]),
                  z=spec.get("pin_z") or (spec["base"] + spec["top"]) / 2.0)
    pr = proto(_rcyl(g, name, spec["r_head"], spec["h"], (0, 0, spec["h"] / 2), mat=mat, verts=6),
               ((-spec["r_head"], -spec["r_head"], 0.0), (spec["r_head"], spec["r_head"], spec["h"])), name)
    return at(pr, on=ring(spec["n"], spec["r"], start=spec["start"], angle=spec["sweep"]),
              z=spec["base"])


def _grid_feature(g, spec, bounds, mat):
    """gd -> the screw grid: one cone + shank per grid point on the part's top face."""
    pieces = []
    for ix in range(spec["nx"]):
        for iy in range(spec["ny"]):
            px = (ix - (spec["nx"] - 1) / 2.0) * spec["px"]
            py = (iy - (spec["ny"] - 1) / 2.0) * spec["py"]
            ztop = bounds[1][2]
            pieces.append(cone(g, spec["name"], 0.010, 0.017, 0.014, (px, py, ztop + 0.007), mat=mat, verts=16))
            pieces.append(_rcyl(g, spec["name"], 0.008, 0.05, (px, py, ztop - 0.018), mat=mat, verts=10))
    return pieces


def _build_part(g, spec):
    """rv/bx + rg + gd + hl, about the part's own origin; returns (geo, bounds)."""
    name = spec["name"]
    mat = _M.get("sage")
    rgb = spec.get("rgb")
    if rgb is not None:
        mat = _mat("%s mat" % name, tuple(rgb), 0.5)
    if spec["op"] == "rv":
        p = revolve(name, spec["profile_mm"], n=48)
        geo, bounds = p.geo, p.bounds
        geo = _place(g, name, geo, mat=mat)
    else:
        sx, sy, sz = spec["size"]
        geo = _chull(g, name, (sx, sy, sz), (0, 0, 0), mat, ch=0.0)
        bounds = ((-sx / 2, -sy / 2, -sz / 2), (sx / 2, sy / 2, sz / 2))
    for rs in spec["rings"]:
        geo = join(g, name, [geo, _ring_feature(g, rs, mat)])
    for gs in spec["grids"]:
        geo = join(g, name, [geo] + _grid_feature(g, gs, bounds, mat))
    for bf, br, depth, loc, euler in spec["bores"]:
        geo = _diff(g, name, geo, [_rcyl(g, name, br, depth, loc, rot=euler)])
    (x0, y0, z0), (x1, y1, z1) = bounds
    size = (x1 - x0, y1 - y0, z1 - z0)
    centre = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    geo = _stamp(g, name, geo, size, centre)
    return proto(geo, bounds, name)


def _build_tel(g, spec):
    """The `ctc tel` child: eye bored at its frame + a silver rod driven by the joint's input
    through StretchLink (the pack declares L_min/L_max and rod_clear)."""
    name = spec["name"]
    eye_r = spec["eye_r"]
    # one bored eye disk per declared bore frame (the near eye at z 0, the tip eye at the
    # pad-pitch pin: the pin passes through the rod's tip eye between the fork cheeks)
    eyes = [_rcyl(g, name, eye_r, 0.065, bf[3], rot=bf[4], mat=_M["sage"], verts=32)
            for bf in (spec.get("bores") or [])] or \
           [_rcyl(g, name, eye_r, 0.065, rot=(0, 90, 0), mat=_M["sage"], verts=32)]
    eye = join(g, name, eyes) if len(eyes) > 1 else eyes[0]
    stroke_v = VB.JOINTS[spec["joint"]]["input"]
    reach_v = g.vmath("ADD", g.combine(0.0, 0.0, spec["base"]),
                      g.combine(0.0, 0.0, stroke_v), label="rod reach")
    stretch = StretchLink(g, (0.0, 0.0, 0.0), reach_v["Vector"], spec["lmin"], spec["lmax"],
                          pole=(0.0, 1.0, 0.0), label="rod stretch")
    rod = _rcyl(g, name, spec["rod_r"], 1.0, (0, 0, 0.44), mat=_M["silver"])
    rod = _transform(rod, scale=(1.0, 1.0, stretch["actual"]), label="%s rod stretch" % name)
    geo = join(g, name, [eye, rod])
    for bf in spec.get("bores") or []:
        geo = _diff(g, name, geo, [_rcyl(g, name, bf[1], bf[2], bf[3], rot=bf[4])])
    geo = _stamp(g, name, geo, (2 * eye_r, 2 * eye_r, spec["lmax"]), (0, 0, spec["lmax"] / 2))
    return proto(geo, ((-eye_r, -eye_r, -0.065), (eye_r, eye_r, spec["lmax"])), name)


def _build_pin(g, spec):
    """A synthesized swing pin: r = the bore radius it serves, heads outside both parts."""
    name, r, span, head_r, rot = spec[0], spec[2], spec[3], spec[4], spec[5]
    axis = spec[6]
    if axis == 0:      # long axis X
        body_rot, offs = (0, 90, 0), (span / 2 + 0.01, 0, 0)
    elif axis == 1:    # Y
        body_rot, offs = (90, 0, 0), (0, span / 2 + 0.01, 0)
    else:              # Z
        body_rot, offs = (0, 0, 0), (0, 0, span / 2 + 0.01)
    pieces = [_rcyl(g, name, r, span, rot=body_rot, mat=_M["steel"]),
              _rcyl(g, name, head_r, 0.02, offs, rot=body_rot, mat=_M["steel"], verts=24),
              _rcyl(g, name, head_r, 0.02, tuple(-v for v in offs), rot=body_rot, mat=_M["steel"], verts=24)]
    b = span / 2 + 0.03
    ext = {0: (2 * b, 2 * head_r, 2 * head_r), 1: (2 * head_r, 2 * b, 2 * head_r),
           2: (2 * head_r, 2 * head_r, 2 * b)}[axis]
    geo = _stamp(g, name, join(g, name, pieces), ext, (0, 0, 0))
    lo = tuple(-v for v in ext)
    return proto(geo, (lo, ext), name)


def head():
    # joints registered EAGERLY (input sockets exist before part builders read them)
    for nm, kind, axis, rng, fol in JOINT_DECLS:
        sub = "ANGLE" if kind == "revolute" else "DISTANCE"
        VB.JOINTS[nm] = {"name": nm, "child": None, "frame": None, "kind": kind, "axis": axis,
                         "range": rng, "follows": fol,
                         "input": VB._G.input(nm, "FLOAT", default=0.0, min=rng[0], max=rng[1],
                                              subtype=sub, panel="Rig",
                                              desc="%s about its frame (%s)" % (kind, axis))}
    F = _frames()
    placed = []
    specs = dict((s["name"], s) for s in PART_SPECS)
    tel_specs = dict((s["name"], s) for s in __TEL_SPECS__)
    for spec in PART_SPECS:
        if spec["name"] in tel_specs:
            p = _build_tel(g_, tel_specs[spec["name"]])
        else:
            p = _build_part(g_, spec)
        placed.append((spec["name"], at(p, on=F[spec["frame"]])))
    for pspec in PIN_SPECS:
        placed.append((pspec[0], at(_build_pin(g_, pspec), on=F[pspec[1]])))
    geo_of = dict(placed)
    # a declared seat (fl) is a rigid attachment: the seated part rides the joint's child
    riders = {}
    for fa, fb, _g in DECLARED_FLOATS:          # `fl A B gap`: A is seated ON B (one direction); a clearance
        riders.setdefault(fb, []).append(fa)    # claim (shank|hole) must never pull the host into the rider's group
    jc = __JOINT_CHILD__
    joints = []
    seen_child = set()                           # one socket per part: several joints of one follows chain share a child
    joint_children = set(jc.values())
    grouped = set()                               # every part a joint group carries: it enters the assembly ONCE
    for nm, kind, axis, rng, fol, frame in __JOINT_CALLS__:
        child = jc[nm]
        # a rider with its own joint (the shank in bof/shB/nutf) has its own kinematic path: never glued into a host group
        grp = [child] + [r for r in riders.get(child, []) if r in geo_of and r not in grouped and r not in joint_children]
        grp = [n for n in grp if n == child or n not in grouped]
        grouped.update(grp)
        child_geo = join(g_, nm + " group", [geo_of[n] for n in grp]) if len(grp) > 1 else geo_of[child]
        j = joint(nm, child_geo, F[frame], kind, axis, tuple(rng), follows=fol)
        if id(child_geo) not in seen_child:      # assembly() wraps it by the chain of the DEEPEST joint that carries it
            seen_child.add(id(child_geo))
            joints.append(j)
    return [geo_of[n] for n, _ in placed if n not in grouped] + joints


def pencil():
    """The proxy from the SAME pack: one wireframe box (rv parts: a 12-gon lathe cage) per part."""
    g = Graph("pencil", modifier=True, description="pencil proxy of the pack: per-part bounds at the pack frames")
    use(g)
    pieces = []
    for name, pb in PENCIL.items():
        if pb["rv"]:
            cage = revolve(name + " cage", pb["rv_mm"], n=12)
            pieces.append(_transform(cage.geo, rot=__FRAME_EULER__[pb["frame"]],
                                     trans=__FRAME_ORIGIN__[pb["frame"]], label=name + " cage"))
        else:
            size = (pb["hi"][0] - pb["lo"][0], pb["hi"][1] - pb["lo"][1], max(pb["hi"][2] - pb["lo"][2], 0.02))
            centre = ((pb["lo"][0] + pb["hi"][0]) / 2, (pb["lo"][1] + pb["hi"][1]) / 2,
                      (pb["lo"][2] + pb["hi"][2]) / 2)
            box = g.node("GeometryNodeMeshCube", name + " proxy", Size=size)["Mesh"]
            pieces.append(_transform(box, trans=centre, label=name + " proxy"))
    jn = g.node("GeometryNodeJoinGeometry", "pencil join")
    for p in pieces:
        g.connect(p, jn.i("Geometry"))
    g.output("Geometry", "GEOMETRY", jn["Geometry"])
    tree = g.finish()
    old = bpy.data.objects.get("pencil")
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    ob = bpy.data.objects.new("pencil", bpy.data.meshes.new("pencil"))
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.new("pencil", "NODES").node_group = tree
    try:
        ob.display_type = "WIRE"
    except Exception:
        pass
    return tree.name


def build():
    import corpus.room_lived_in as RL
    ASSEMBLIES.clear()
    _mats()

    @RL.piece("__PACKNAME__")
    def unit():
        g = Graph("__PACKNAME__", modifier=True,
                  description="__PACKNAME__ compiled from __PACKFILE__ by the pack-agnostic compiler")
        use(g)
        globals()["g_"] = g
        top = head()
        g.output("Geometry", "GEOMETRY", assembly("__PACKNAME__", *top))
        return g.finish()

    tree = unit()
    pencil()
    from nodekit.assembly import merge_reports
    report = merge_reports(*[a.check() for a in ASSEMBLIES]) if ASSEMBLIES else \
        {"parts": 0, "overlaps": [], "floating": [], "bounds": None}
    index = {}
    for a in ASSEMBLIES:
        index.update(getattr(a, "part_index", {}))
    ASSEMBLIES.clear()
    return {"tree": tree, "mesh": None, "feed": None, "assembly": _Report(report, index),
            "declared_floats": DECLARED_FLOATS,
            "chain_x_max": CHAIN_X_MAX,
            "chain_gate": CHAIN_GATE,
            "declared_contacts": [set(pair) for pair in DECLARED_CONTACTS],
            "declared_axis": DECLARED_AXIS,
            "bore_frames": BORE_FRAMES,
            "pin_frames": PIN_FRAMES,
            "profile_gate": PROFILE_GATE,
            "face_proofs": FACE_PROOFS,
            "contact_tol_mm": CONTACT_TOL,
            "declared_floats_note": "contact-by-construction pairs are listed as sets"}
'''


def compile_pack(text_or_scene: str | Scene, pack_text: str | None = None) -> tuple[str, dict]:
    scene = load_isa(text_or_scene) if isinstance(text_or_scene, str) else text_or_scene
    regs = _registers(scene, pack_text)
    wf = world_frames(scene)

    # THE CHAIN-AXIS GATE (owner 20:49 rule): the joint chain must rise RADIALLY
    # (the chain frame normal perpendicular to the declared hub lathe axis). A pack
    # whose chain runs along the hub axis (a chimney on the hub face) is refused.
    chain_f = wf.get("f_pin")
    hub_ax = next(iter(getattr(scene, "axes", []) or []), None)
    if chain_f is not None and hub_ax is not None:
        m = chain_f["m"]
        cn = (m[0][2], m[1][2], m[2][2])
        hn = tuple(hub_ax.axis)
        dot = abs(sum(cn[i] * hn[i] for i in range(3)))
        if dot > 0.999:
            raise ValueError(
                "CHAIN AXIS VIOLATION: the chain frame 'f_pin' normal %s is parallel to "
                "the declared hub axis %s - the chain must rise radially (+Z in the "
                "station frame), perpendicular to the wheel axle, eyes straddling along X"
                % (tuple(round(v, 3) for v in cn), hn))

    rings_of: dict[str, list] = {}
    grids_of: dict[str, list] = {}
    for r in getattr(scene, "rings", []) or []:
        rings_of.setdefault(r.part, []).append(r)
    for gd in getattr(scene, "grids", []) or []:
        grids_of.setdefault(gd.part, []).append(gd)
    specs = _part_bounds(scene, regs, wf, rings_of, grids_of)

    # bores in part-local space (cut before placement): (frame, r, depth, loc, euler)
    joint_at = {j.frame: j for j in scene.joints}
    bore_r = _bore_radii(scene, regs)
    for p in scene.parts:
        if p.frame is None or p.frame not in wf:
            continue
        pm = wf[p.frame]["m"]
        pr3 = ((pm[0][0], pm[0][1], pm[0][2]), (pm[1][0], pm[1][1], pm[1][2]),
               (pm[2][0], pm[2][1], pm[2][2]))
        po = _origin(pm)
        spec = specs[p.name]
        det = (pr3[0][0] * (pr3[1][1] * pr3[2][2] - pr3[1][2] * pr3[2][1])
               - pr3[0][1] * (pr3[1][0] * pr3[2][2] - pr3[1][2] * pr3[2][0])
               + pr3[0][2] * (pr3[1][0] * pr3[2][1] - pr3[1][1] * pr3[2][0]))
        sgn = 1.0 if det >= 0 else -1.0
        inv = [[pr3[j][i] * sgn for j in range(3)] for i in range(3)]
        span = max(sum(spec["size"]) if spec["op"] == "bx" else 4.0 * spec["xy"], 0.3)
        depth = max(span * 1.4, 0.5)
        for bf in p.bores:
            bm = wf[bf]["m"]
            o = _origin(bm)
            v = [o[k] - po[k] for k in range(3)]
            loc = [sum(inv[i][j] * v[j] for j in range(3)) for i in range(3)]
            j = joint_at.get(bf)
            # a bore's direction: the joint's axis when the frame carries one, else the HOST PART'S OWN AXIS
            # (a revolved part's lathe axis): the 20 Dec 2026 defect cut the flange's EN 18 holes with world Z,
            # i.e. vertically through the disc rim, and the bolts passed through solid material.
            if j is not None:
                d_world = _axis_world(bm, j.axis)
            else:
                pm = wf[p.frame]["m"]
                d_world = tuple(pm[i][2] for i in range(3))
            d_loc = _local_dir(inv, d_world)
            br = bore_r.get(bf, DEFAULT_BORE_R)
            # A cutter whose disc covers the part's whole radial extent annihilates it (the 20 Dec 2026 defect: with no
            # nm <frame>_pin_r declared, every hl of the flange pack cut with the r 20 default and the r 13.86 heads,
            # r 8 shanks and r 13.86 nuts evaluated to EMPTY geometry - no vertices, no census row). Refuse at compile.
            xy = float(spec.get("xy") or 0.0)
            if spec["op"] != "bx" and br >= xy > 0.0 and math.hypot(loc[0], loc[1]) <= br - xy + 1e-9:
                raise ValueError(
                    "BORE SWALLOWS PART: hl %s %s cuts with r %.1f mm at the part's own axis, but %s is only r %.2f mm: "
                    "the EXACT difference leaves nothing. Declare the cutter radius (nm %s_pin_r VAL ...) or nm pin_r"
                    % (p.name, bf, br * 1000.0, p.name, xy * 1000.0, bf))
            spec["bores"].append([bf, br, round(depth, 4),
                                  [round(c, 6) for c in loc], [round(a, 6) for a in _dir_euler(d_loc)]])

    # copies (cp) already arrive as their own Part entries with duplicated geometry;
    # materials dress the prototype once
    mats = {m.part: tuple(m.rgb) for m in scene.materials}
    ordered = [specs[p.name] for p in scene.parts]
    for s in ordered:
        if s["name"] in mats:
            s["rgb"] = [round(c, 4) for c in mats[s["name"]]]

    # placement frames in pack order
    for s in ordered:
        part = next(p for p in scene.parts if p.name == s["name"])
        s["frame"] = part.frame

    # joints -> decls + calls; the child part of each joint is the side-b part
    decls, calls, child_of = [], [], {}
    for j in scene.joints:
        rng = (round(j.range[0], 6), round(j.range[1], 6))
        decls.append((j.name, j.kind, _axis_str(j.axis), rng, j.follows))
        calls.append((j.name, j.kind, _axis_str(j.axis), rng, j.follows, j.frame))
        child_of[j.name] = j.part_b

    # pins from the `ctc pin` claims: r = the bore radius, span over both parts' extents
    pins = []
    pin_contacts = []
    contacts = []
    for c in scene.contacts:
        parts2 = [c.reads[0].split(".")[0], c.reads[1].split(".")[0]]
        if c.type == "telescopes":
            contacts.append(parts2)
        if c.type != "pin_through_bore":
            continue
        f = wf[c.frame]["m"]
        br = bore_r.get(c.frame, DEFAULT_BORE_R)
        j = joint_at.get(c.frame)
        ax = j.axis if j is not None else (1, 0, 0)
        ai = next(k for k, v in enumerate(ax) if v)
        # the pin spans BOTH served bore frames (eye to eye): the reach between them + margin
        rf = [r.split(".")[-1] for r in c.reads]
        reach = math.dist(_origin(wf[rf[0]]["m"]), _origin(wf[rf[1]]["m"])) if \
            all(r in wf for r in rf) else 0.0
        # reach past every served bore's offset from the pin frame (the pad-pitch pin
        # must reach the block lugs bored behind the fork plane)
        max_loc = 0.0
        for p in scene.parts:
            for bf in p.bores:
                if bf == c.frame and p.frame in wf:
                    bm = wf[bf]["m"]
                    om = wf[p.frame]["m"]
                    v = [_origin(bm)[k] - _origin(om)[k] for k in range(3)]
                    max_loc = max(max_loc, math.sqrt(sum(x * x for x in v)))
        span = round(max(reach, max_loc) + 0.31, 4)
        head_r = round(max(br * 1.5, 0.03), 4)
        ax_index = ai
        rot = _euler_of(f)
        pins.append(("pin_" + c.name, c.frame, br, span, head_r, rot, ax_index))
        for pn in parts2:
            pin_contacts.append(["pin_" + c.name, pn])

    # pin-mediated pairs: frames that carry a synthesized pin
    pin_frames = {c.frame for c in scene.contacts if c.type == "pin_through_bore"}
    bore_frames = {p.name: list(p.bores) for p in scene.parts}
    # declared contacts: every pair of parts bored at the same frame + tel pairs + pins
    at_frame: dict[str, set] = {}
    for p in scene.parts:
        for bf in p.bores:
            at_frame.setdefault(bf, set()).add(p.name)
    declared = set()
    for fr, ps in at_frame.items():
        ps = sorted(ps)
        for i in range(len(ps)):
            for k in range(i + 1, len(ps)):
                declared.add((ps[i], ps[k]))
    for pair in contacts:
        declared.add((pair[0], pair[1]))
    for pair in pin_contacts:
        declared.add((pair[0], pair[1]))

    # telescope: ctc tel child + the pack's own L_min/L_max/rod_clear registers
    tel_specs = []
    if "L_min" in regs and "L_max" in regs:
        for c in scene.contacts:
            if c.type != "telescopes":
                continue
            child = c.reads[1].split(".")[0]
            spec = specs.get(child)
            if spec is None or child in {t["name"] for t in tel_specs}:
                continue
            j = (next((x for x in scene.joints if x.name == c.name), None)
                 or next((x for x in scene.joints if x.frame == c.frame), None))
            nxt = None
            if j is not None:
                chain = {x.follows: x for x in scene.joints if x.follows}
                nxt = chain.get(j.name)
            if nxt is not None:
                a = _origin(wf[c.frame]["m"])
                b = _origin(wf[nxt.frame]["m"])
                base = math.dist(a, b)
            else:
                base = spec["z"][1] - spec["z"][0]
            base -= _len(regs, "rod_clear", 0.10)
            r_max = spec["xy"] if spec["op"] == "rv" else min(spec["size"]) / 2.0
            tel_specs.append({"name": child, "joint": j.name if j else c.name,
                              "frame": c.frame, "eye_r": round(max(r_max, 0.065), 4),
                              "rod_r": round(r_max, 4), "bore_r": bore_r.get(c.frame, DEFAULT_BORE_R),
                              "bores": specs.get(child, {}).get("bores", []),
                              "base": round(base, 4), "lmin": _len(regs, "L_min"),
                              "lmax": _len(regs, "L_max")})

    # frames for the emitted program
    fspecs, roots = [], {}
    for f in scene.frames:
        if f.parent is None:
            roots[f.name] = tuple(round(v, 6) for v in f.normal)
        fspecs.append((f.name, f.parent,
                       [round(v, 6) for v in (f.origin if f.parent is None else f.local)],
                       round(float(getattr(f, "roll", 0.0) or 0.0), 6)))

    pencil = pencil_json(scene, specs, wf)
    # the AXIS GATE (S1c, owner 19:58): a declared lathe axis (`ax`) must equal the part's own
    # revolve axis in world (its placement frame's normal/z column) - anything else is refused.
    declared_axis = {}
    for a in scene.axes:
        part = next(p for p in scene.parts if p.name == a.part)
        if part.frame is None or part.frame not in wf:
            raise ValueError(f"ax {a.part}: the part is not placed; no world axis to declare")
        m = wf[part.frame]["m"]
        lathe_world = (round(m[0][2], 6), round(m[1][2], 6), round(m[2][2], 6))
        decl = tuple(float(v) for v in a.axis)
        if decl != lathe_world:
            raise ValueError(
                f"AXIS VIOLATION: `ax {a.part} {' '.join(str(int(v)) for v in decl)}` but the "
                f"part's own revolve axis in world is {lathe_world} (its rv lathe runs about "
                f"the placement frame's +Z). Fix: declare the true axis or re-frame the part "
                f"(a hub declared about the wrong axis builds a wheel pointing the wrong way).")
        names = ("X", "Y", "Z")
        i = next(k for k, v in enumerate(decl) if v)
        declared_axis[a.part] = ("+" if decl[i] > 0 else "-") + names[i]
    # the PROFILE GATE (S1c, owner 19:58 side elevation): per axis-declared rv part, the
    # realized axial extent at probe radii must match the pack's own profile crossings (2 mm).
    probe_radii = [0.10, 0.20, 0.32, 0.40, 0.50, 0.56]
    profile_gate = {}
    for a in scene.axes:
        part = next(p for p in scene.parts if p.name == a.part)
        spec = specs[a.part]
        if spec["op"] != "rv":
            continue
        m = wf[part.frame]["m"]
        bands = []
        for r in probe_radii:
            zs = []
            prof = spec["profile"]
            for k in range(len(prof)):
                r1, z1 = prof[k]
                r2, z2 = prof[(k + 1) % len(prof)]
                if min(r1, r2) - 1e-12 <= r <= max(r1, r2) + 1e-12:
                    t = 0.0 if abs(r2 - r1) < 1e-12 else (r - r1) / (r2 - r1)
                    zs.append(z1 + t * (z2 - z1))
            if zs:
                zs = sorted(round(z * 1000.0, 1) for z in zs)
                dedup = []
                for z in zs:
                    if not dedup or abs(z - dedup[-1]) > 2.0:
                        dedup.append(z)
                bands.append({"r_mm": round(r * 1000.0, 1), "declared_ax_mm": dedup})
        o = _origin(m)
        profile_gate[a.part] = {"axis": declared_axis[a.part], "p0": [round(v, 4) for v in o],
                                "bands": bands}
    lo_all = [min(p["lo"][k] for p in pencil.values()) for k in range(3)]
    hi_all = [max(p["hi"][k] for p in pencil.values()) for k in range(3)]
    centre = [(lo_all[k] + hi_all[k]) / 2 for k in range(3)]
    diag = max(hi_all[k] - lo_all[k] for k in range(3)) or 1.0
    views = {"unit": ([round(centre[0] + diag * 0.9, 3), round(centre[1] - diag * 1.1, 3),
                       round(centre[2] + diag * 0.7, 3)], [round(v, 3) for v in centre], 32)}
    for j in scene.joints:
        o = _origin(wf[j.frame]["m"])
        views[j.name] = ([round(o[0] + 0.8, 3), round(o[1] + 0.9, 3), round(o[2] + 0.55, 3)],
                         [round(v, 3) for v in o], 50)
    frame_euler = {name: _euler_of(wf[name]["m"]) for name in wf}
    frame_origin = {name: [round(v, 4) for v in _origin(wf[name]["m"])] for name in wf}
    floats = [[fl.part_a, fl.part_b, fl.gap_mm] for fl in scene.floats]
    # THE FACE-SIDE PROOF (owner 23:3x): `.proof face PART R_LO R_HI AXIS SIDE` declares that a feature
    # band (a raised face) sits at ONE end of a revolved part. The make round measures the realized band
    # against the part's own extent; here the declaration is only typed and checked against the part.
    face_proofs = {}
    for fp in getattr(scene, "faces", []) or []:
        part = next((p for p in scene.parts if p.name == fp.part), None)
        if part is None or part.frame is None or part.kind != "revolved":
            raise ValueError(f"face {fp.part}: the face proof belongs on a placed revolved part")
        if fp.axis not in ("X", "Y", "Z") or fp.side not in ("+", "-") or not fp.r_lo_mm < fp.r_hi_mm:
            raise ValueError(f"face {fp.part}: malformed declaration {fp}")
        face_proofs[fp.part] = {"r_lo_mm": fp.r_lo_mm, "r_hi_mm": fp.r_hi_mm, "axis": fp.axis, "side": fp.side}
    contact_tol_mm = float(regs.get("clr_tol", 0.1))

    src = _PROGRAM
    for key, val in (("__PACKNAME__", scene.name or "pack"), ("__PACKFILE__", "the pack"),
                     ("__VIEWS__", json.dumps(views)),
                     ("__JOINT_DECLS__", repr(decls)), ("__JOINT_CALLS__", repr(calls)),
                     ("__JOINT_CHILD__", repr(child_of)),
                     ("__FRAME_SPECS__", repr(fspecs)),
                     ("__ROOT_NORMALS__", repr(roots)),
                     ("__PART_SPECS__", json.dumps(ordered)),
                     ("__TEL_SPECS__", json.dumps(tel_specs)),
                     ("__PIN_SPECS__", repr(pins)),
                     ("__PENCIL_JSON__", json.dumps(pencil)),
                     ("__FRAME_EULER__", json.dumps(frame_euler)),
                     ("__FRAME_ORIGIN__", json.dumps(frame_origin)),
                     ("__DECLARED_CONTACTS__", repr(sorted(declared))),
                     ("__DECLARED_FLOATS__", repr(floats)),
                     ("__DECLARED_AXIS__", repr(declared_axis)),
                     ("__BORE_FRAMES__", repr(bore_frames)),
                     ("__PIN_FRAMES__", repr(sorted(pin_frames))),
                     ("__PROFILE_GATE__", json.dumps(profile_gate)),
                     ("__FACE_PROOFS__", repr(face_proofs)),
                     ("__CONTACT_TOL__", repr(contact_tol_mm))):
        src = src.replace(key, val)
    src = src.replace("__CHAIN_X_MAX__",
                      repr(round(_len(regs, "station_x_max") or 0.9, 4)))
    # the chain gate is DECLARED by the pack: its own thresholds (nm station_x_max, nm chain_top_min)
    # and its own part list (every part a `jo` names); a pack without the numbers has no chain gate
    chain_gate = {"declared": False, "parts": [], "x_max_m": None, "top_min_m": None}
    if _len(regs, "station_x_max") is not None and _len(regs, "chain_top_min") is not None:
        chain_gate = {"declared": True,
                      # the chain's parts: every part a `jo` names PLUS the parts seated on them (`fl A B`: A rides B),
                      # so the pad (seated on the block, not jointed) is measured as the chain's top, as the owner saw it
                      "parts": sorted({p for j in scene.joints for p in (j.part_a, j.part_b)}
                                      | {f.part_a for f in scene.floats if f.part_b in {p for j in scene.joints for p in (j.part_a, j.part_b)}}),
                      "x_max_m": round(_len(regs, "station_x_max"), 6),
                      "top_min_m": round(_len(regs, "chain_top_min"), 6)}
    src = src.replace("__CHAIN_GATE__", repr(chain_gate))
    # json.dumps emits JSON literals; the program is Python: fix the nulls (pencil "rv": null)
    src = src.replace(": null", ": None").replace("[null", "[None")
    return src, pencil


def main() -> int:
    ap = argparse.ArgumentParser(description="compile any ISA pack into a make program + pencil JSON")
    ap.add_argument("pack")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pencil", required=True)
    a = ap.parse_args()
    text = Path(a.pack).read_text()
    scene = load_isa(text)
    src, pencil = compile_pack(scene, pack_text=text)
    Path(a.out).write_text(src)
    Path(a.pencil).write_text(json.dumps(pencil, indent=1))
    print(f"compiled {a.pack} -> {a.out} ({len(src.splitlines())} lines); pencil -> {a.pencil} "
          f"({len(pencil)} proxies)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
