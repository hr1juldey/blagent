"""Our verbs, written in sand3d's style and attached to the sand3d namespace. OWNER 23 Dec 21:25: their API is the one
thing they did well: never break it, extend it. Nothing here edits their package: `attach(s3d)` adds only names that do
not exist upstream and raises BEFORE touching anything when one would shadow (scripts/sand3d_sync.py says the same
against the checkout, so an upgrade is a report, not a surprise).

Import this module where sand3d runs and it attaches at once (the family dir of a generated program is on sys.path):
    import sand3d as s3d
    import sand3d_ext                       # blagent/src/blagent/scene/sand3d_ext.py
    hose = s3d.coil("hose", 18, 220, 480, 3.5, 22, tail=800, tail_r=520)
A program written against their API keeps running unchanged; `s3d.<our verb>` is simply there.
The verbs compose THEIR verbs (wire, at, cone) and are proven in sand3d's own venv (docs/scene/02-parametric-assets.md).
Each verb takes the module first; attach binds it, so a program never passes it."""
import functools
import math

ADDED = ("bail", "coil", "tangent_fit")


def bail(s3d, name, rim_d, rise, d, drop=8.0, swing=0.0, n=20):
    """A wire handle (a bucket's bail): ONE wire of diameter `d` over two rim lugs `rim_d` apart, its apex `rise` above
    the rim line, the ends dropping `drop` into the lugs. Drawn about the X axis through the origin (the lugs at
    -rim_d/2 and +rim_d/2 on y = 0, the rim at z = 0), so `swing` (an rx in degrees) lays it at rest onto the wall.
    23 Dec: the ends sit IN the lugs, never upright pegs on the end points. Millimetres; place it with `at`."""
    R = rim_d / 2.0
    pts = [(-R + 2.0 * R * (1.0 - math.cos(math.pi * i / n)) / 2.0, 0.0, rise * math.sin(math.pi * i / n)) for i in range(n + 1)]
    pts = [(pts[0][0], 0.0, -drop)] + pts + [(pts[-1][0], 0.0, -drop)]
    return s3d.at(s3d.wire(name, pts, d), rx=swing)


def coil(s3d, name, d, d0, d1, turns, rise, tail=0.0, tail_r=0.0):
    """A hose, a cable, a rope coiled by hand: ONE wire of diameter `d` along a conical spiral, `d0` the first turn's
    diameter growing to `d1` at the last, the stack rising `rise` over `turns` turns, lying on z = 0. Then a tail of
    length `tail` leaving the last turn tangentially on an arc of radius `tail_r` toward the outside of the coil,
    descending to the floor over its first third. 23 Dec: a curve from an equation, never a peg; the tail keeps the
    coil's pitch at the join. Millimetres."""
    Theta = 2.0 * math.pi * turns
    n = int(turns * 72)
    pts = []
    for k in range(n + 1):
        th = Theta * k / n
        r = (d0 / 2.0) * (d1 / d0) ** (th / Theta)
        pts.append((r * math.cos(th), r * math.sin(th), d / 2.0 + rise * th / Theta))
    if tail:
        ex, ey, ez = pts[-1]
        tx, ty = -math.sin(Theta), math.cos(Theta)              # anticlockwise tangent at the end
        side = 1.0 if (tx * ex + ty * ey) >= 0 else -1.0        # bend toward the outside of the coil
        m = 48
        for k in range(1, m + 1):
            s = k / m
            a = tail * s / tail_r
            px = ex + tail_r * (math.sin(a) * tx + (1.0 - math.cos(a)) * (-ty))
            py = ey + tail_r * (math.sin(a) * ty + (1.0 - math.cos(a)) * tx)
            pz = d / 2.0 + (ez - d / 2.0) * max(0.0, 1.0 - s / 0.35) ** 2
            pts.append((px, py, pz))
    return s3d.wire(name, pts, d, fillet=0.0)                    # a spline path already bends: a fillet is for point paths


def euler_z_to(t):
    """XYZ Euler angles in degrees (Blender's order, R = Rz Ry Rx) that carry +Z onto the direction `t`: what mathutils'
    Vector((0, 0, 1)).rotation_difference(t).to_euler() gives, in plain math so the verb runs anywhere."""
    n = math.sqrt(sum(c * c for c in t))
    x, y, z = (c / n for c in t)
    ax, ay, s = -y, x, math.hypot(x, y)                          # the axis is Z x t; its length is the sine of the angle
    if s < 1e-12:
        return (180.0, 0.0, 0.0) if z < 0 else (0.0, 0.0, 0.0)
    ang = math.acos(max(-1.0, min(1.0, z)))
    w, qx, qy, qz = math.cos(ang / 2.0), (ax / s) * math.sin(ang / 2.0), (ay / s) * math.sin(ang / 2.0), 0.0
    rx = math.atan2(2.0 * (w * qx + qy * qz), 1.0 - 2.0 * (qx * qx + qy * qy))
    ry = math.asin(max(-1.0, min(1.0, 2.0 * (w * qy - qz * qx))))
    rz = math.atan2(2.0 * (w * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz))
    return tuple(round(math.degrees(a), 9) for a in (rx, ry, rz))


def tangent_fit(s3d, ob, pts, end="last", offset=0.0):
    """Fit a part built along +Z from its base (a collar, a nozzle, a nut) ON a path's axis at one end, running outward
    along the tangent and starting `offset` along it. `pts`: the path's points; the tangent is taken over the last three
    points (end="last") or the first three (end="first"). 23 Dec: a fitting sits on the axis along the tangent, never a
    peg standing upright on the end point. Returns `ob` placed (`at`)."""
    p = pts[-1] if end == "last" else pts[0]
    q = pts[-3] if end == "last" else pts[2]
    t = [p[i] - q[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in t))
    t = [c / n for c in t]
    rx, ry, rz = euler_z_to(t)
    return s3d.at(ob, x=p[0] + t[0] * offset, y=p[1] + t[1] * offset, z=p[2] + t[2] * offset, rx=rx, ry=ry, rz=rz)


VERBS = {name: globals()[name] for name in ADDED}


def _bind(s3d, fn):
    @functools.wraps(fn)
    def verb(*args, **kwargs):
        return fn(s3d, *args, **kwargs)
    verb._sand3d_ext = s3d
    return verb


def attach(s3d):
    """Add ADDED to the module `s3d`, all or nothing. A name that already exists (any object but the verb we bound to this
    very module) is a shadow and raises before anything is set. Idempotent. Returns the names added, sorted."""
    present = {n: getattr(s3d, n) for n in ADDED if hasattr(s3d, n)}
    shadowed = sorted(n for n, v in present.items() if getattr(v, "_sand3d_ext", None) is not s3d)
    if shadowed:
        raise RuntimeError(f"sand3d_ext: would shadow upstream names {shadowed}: rename the extension "
                           f"(scripts/sand3d_sync.py --record only after an upstream upgrade is adopted)")
    for n in ADDED:
        if n not in present:
            setattr(s3d, n, _bind(s3d, VERBS[n]))
    return sorted(ADDED)


try:
    import sand3d as _sand3d                              # only where sand3d runs (its own venv, Python 3.13); never a hard need
except ImportError:                                       # blagent's venv (3.12) imports this module for ADDED and attach alone
    _sand3d = None
if _sand3d is not None:
    attach(_sand3d)
