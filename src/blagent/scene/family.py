"""The parametric asset family (sand3d, millimetres, Z up, origin at the base centre). One builder per asset KIND, each
taking a params dict of {value, source, confidence} entries: PRINTED (the measured overall, authority), TRACED (read
off a tile), PRIOR (a standard part or the photo). A rebuild or an edit is a number change in assets/<name>/params.json;
assets/<name>/program.py only calls the kind with its params. Kinds: revolved, lofted, slab, moulded, footwear, bundle, lump."""
import math
import sand3d as s3d


def _v(p, k, default=None):
    """The value of a parameter: params are {'value':..} dicts or plain numbers."""
    e = p.get(k, default)
    return e.get('value') if isinstance(e, dict) and 'value' in e else e


def _mat(ob, p, kind="plastic"):
    return s3d.material(ob, kind, color=_v(p, 'colour', '#DDDDDD'))


def revolve(p):
    """Turned and tapered solids: buckets, basins, drums, trays. profile = [(r, z), ...] mm from the base, the OUTER
    wall. With wall > 0 the vessel is hollow: ONE closed profile (outer up, over the rim, down the inside, across the
    floor to the axis, down the axis to the recessed underside and out under the base ring) turned about Z, closed
    without any boolean. Parts the owner's review asked for, each a parameter: lip = an extruded outer flange at the
    rim; rim_lip = a rolled rim; base_recess/ring_w = the recessed bottom ring; bail = the semicircular wire handle
    with hooked ends on two rim lugs; handles = two side handles; hoops = [(z, protrude, h)] rolling hoops."""
    g = lambda k, d=None: _v(p, k, d)
    outer = [(float(r), float(z)) for r, z in g('profile', [])]
    lip, rim_lip = g('lip', 0.0), g('rim_lip', 0.0)
    wall, floor = g('wall', 0.0), g('floor', 6.0)
    recess, ring_w = g('base_recess', 0.0), g('ring_w', 12.0)
    if lip:                                               # an extruded outer flange over the top `lip_t` of the wall
        r_top, z_top = outer[-1]; lt = g('lip_t', 14.0)
        i = max(0, len(outer) - 1)
        while i > 0 and outer[i][1] > z_top - lt:
            i -= 1
        outer = outer[:i + 1] + [(outer[i + 1][0] if i + 1 < len(outer) else r_top, z_top - lt), (r_top + lip, z_top - lt), (r_top + lip, z_top)]
    rim_r, rim_z = outer[-1]
    if wall:
        inner = [(max(r - wall, 1.0), z) for r, z in reversed(outer) if z >= floor]
        prof = outer + [(rim_r - wall / 2, rim_z)] + inner + [(0.0, floor), (0.0, recess)]
        r0 = outer[0][0]
        if recess and ring_w:
            prof += [(max(r0 - ring_w, 1.0), recess), (max(r0 - ring_w, 1.0), 0.0), (r0, 0.0)]
        else:
            prof += [(r0, 0.0)]
    else:
        prof = outer + [(0.0, rim_z), (0.0, 0.0)]
    ob = s3d.revolve(p['name'], s3d.poly(prof))
    ob = s3d.smooth(ob, g('smooth', 40))
    parts = [_mat(ob, p)]
    rim_r, rim_z = outer[-1]
    if rim_lip:                                           # a rolled rim: a torus seated on the rim line
        parts.append(_mat(s3d.at(s3d.torus(f"{p['name']}_rim", rim_r * 2 - rim_lip, rim_lip * 2), z=rim_z - rim_lip / 2), p))
    for i, (hz, hp, hh) in enumerate(g('hoops', [])):     # rolling hoops: rings pushed out of the wall
        rr = max(r for r, z in outer if z <= hz + 0.5)
        parts.append(_mat(s3d.at(s3d.torus(f"{p['name']}_hoop{i}", rr * 2 + hp, hh), z=hz), p))
    bail = g('bail')
    if isinstance(bail, dict) and bail.get('mode', 'none') != 'none':
        import math as _m
        wr = bail.get('r', 2.5); mode = bail.get('mode', 'up')
        if mode == 'up':
            R = rim_r + lip - wr - 2.0; rise = bail.get('rise', rim_r * 1.1); swing = 0.0
        else:                                               # at rest: swung about the lug axis (its diameter) onto the outer wall
            R = rim_r + lip - 1.0; rise = R; swing = bail.get('swing', 100.0)
        for sgn in (-1, 1):                                 # a rim lug each side: the bail hooks into them
            lug = s3d.extrude(f"{p['name']}_lug{sgn}", s3d.rect(g('lug_w', 14.0), g('lug_t', 6.0), r=2.0), h=g('lug_h', 18.0))
            parts.append(_mat(s3d.at(lug, x=sgn * (rim_r + lip - g('lug_w', 14.0) / 2 + 1.0), y=-g('lug_t', 6.0) / 2, z=rim_z - g('lug_h', 18.0) + 2.0), p))
        n = 20                                               # the arc is drawn about the lug axis (the X axis through the origin), then swung and raised
        pts = [(-R + 2 * R * (1 - _m.cos(_m.pi * i / n)) / 2, 0.0, rise * _m.sin(_m.pi * i / n)) for i in range(n + 1)]
        pts = [(pts[0][0], 0.0, -8.0)] + pts + [(pts[-1][0], 0.0, -8.0)]      # the ends drop into the lugs
        wire = s3d.wire(f"{p['name']}_bail", pts, wr * 2)
        parts.append(s3d.material(s3d.at(wire, rx=swing, x=0.0, y=0.0, z=rim_z - 4.0), 'brushed_steel', color='#8A8D90'))
    if g('handles'):
        hw, hd, ht = g('handle_w', 60.0), g('handle_d', 18.0), g('handle_t', 7.0)
        for sgn in (-1, 1):
            ring = s3d.poly([(-hw / 2, -hd / 2), (hw / 2, -hd / 2), (hw / 2, hd / 2), (-hw / 2, hd / 2)], fillet=6.0)
            hole = s3d.poly([(-hw / 2 + ht * 1.6, -hd / 2 + ht), (hw / 2 - ht * 1.6, -hd / 2 + ht), (hw / 2 - ht * 1.6, hd / 2 - ht), (-hw / 2 + ht * 1.6, hd / 2 - ht)], fillet=4.0)
            h = s3d.extrude(f"{p['name']}_handle{sgn}", ring, h=ht); h = s3d.cut(h, s3d.extrude(f"{p['name']}_hole{sgn}", hole, h=ht + 2.0))
            parts.append(_mat(s3d.at(s3d.at(h, rx=90.0), x=sgn * (rim_r + hw / 2 - 6.0), y=0.0, z=rim_z - hd / 2 + 2.0), p))
    return s3d.group(p['name'], *parts)


def lofted(p):
    """A body whose plan is one outline and whose width and depth change with height: sections scaled by w(z), d(z).
    plan = [(x, y), ...] mm centred; w_profile / d_profile = [(z, fraction of full), ...] from the traced views."""
    plan = _v(p, 'plan'); wp = _v(p, 'w_profile'); dp = _v(p, 'd_profile'); H = _v(p, 'H')
    def frac(profile, z):
        for (z0, f0), (z1, f1) in zip(profile, profile[1:]):
            if z0 <= z <= z1:
                return f0 + (f1 - f0) * ((z - z0) / (z1 - z0) if z1 > z0 else 0)
        return profile[-1][1] if z > profile[-1][0] else profile[0][1]
    levels = max(6, int(H / 8.0))
    secs = [s3d.at(s3d.poly([(x * frac(wp, z), y * frac(dp, z)) for x, y in plan]), z=z) for z in (i * H / levels for i in range(levels + 1))]
    ob = s3d.loft(p['name'], *secs)
    return s3d.group(p['name'], _mat(s3d.smooth(ob, _v(p, 'smooth', 45)), p))


def slab(p):
    """A board, a block, a tray: a box with optional rounded corners and a chamfer on top."""
    ob = s3d.extrude(p['name'], s3d.rect(_v(p, 'W'), _v(p, 'D'), r=_v(p, 'r', 0)), h=_v(p, 'H'))
    if _v(p, 'chamfer', 0):
        ob = s3d.chamfer(ob, _v(p, 'chamfer'), edges='top')
    dmg = _v(p, 'damage')
    if isinstance(dmg, dict) and dmg.get('chips'):
        import random
        rng = random.Random(dmg.get('seed', 1))
        Wd, Dd, Hd = _v(p, 'W'), _v(p, 'D'), _v(p, 'H')
        pts = []
        for _ in range(int(dmg['chips'])):                  # chips land on the edges and corners
            face = rng.choice(['x', 'y', 'z'])
            if face == 'z':
                pts.append((rng.choice([-1, 1]) * Wd / 2 + rng.uniform(-8, 8), rng.uniform(-Dd / 2, Dd / 2), rng.choice([0.0, Hd])))
            elif face == 'x':
                pts.append((rng.choice([-1, 1]) * Wd / 2, rng.uniform(-Dd / 2, Dd / 2), rng.choice([0.0, Hd]) + rng.uniform(-4, 4)))
            else:
                pts.append((rng.uniform(-Wd / 2, Wd / 2), rng.choice([-1, 1]) * Dd / 2, rng.choice([0.0, Hd]) + rng.uniform(-4, 4)))
        ob = s3d.displace(ob, dmg.get('warp_mm', 1.0), dmg.get('warp_scale', 40.0), seed=dmg.get('seed', 1))   # warp FIRST: dents then a warp tears the mesh open
        ob = s3d.dent(ob, pts, r=dmg.get('chip_mm', 5.0) * 2.2, depth=dmg.get('chip_mm', 5.0))
    return s3d.group(p['name'], _mat(ob, p, _v(p, 'material_kind', 'plastic')))


def moulded(p):
    """The jerry-can family: straight walls, a shoulder chamfer, a swept handle on a skeleton, a turned cap stack,
    the emboss booleaned into a quad-subdivided face. Every number is a parameter (defaults = the traced can)."""
    g = lambda k, d: _v(p, k, d)
    W, D, H = g('W', 255.0), g('D', 200.0), g('H', 320.0)
    plan = lambda inset=1.0: s3d.rect(W * inset, D * inset, r=g('r_corner', 30.0) * inset)
    walls = s3d.extrude(f"{p['name']}_walls", plan(1.0), h=g('body_h', 240.0))
    shoulder = s3d.loft(f"{p['name']}_shoulder", s3d.at(plan(1.0), z=g('body_h', 240.0)), s3d.at(plan(g('shoulder_inset', 0.83)), z=g('shoulder_top', 288.0)))
    body = s3d.join(walls, shoulder)
    t, d = g('bar_t', 15.0), g('bar_d', 25.0); zt = H - t / 2; x0 = g('open_x0', -126.0); ow = g('open_w', 165.0)
    path = [(-W / 2 + 20, 0, g('body_h', 240.0) - 30), (-W / 2 + 20, 0, g('shoulder_top', 288.0) - 10), (-W / 2 + 30, 0, zt - 14), (-W / 2 + 60, 0, zt),
            (x0 + ow * 0.55, 0, zt), (x0 + ow + 20, 0, zt - 6), (x0 + ow + 35, 0, g('shoulder_top', 288.0) - 8), (x0 + ow + 40, 0, g('shoulder_top', 288.0) - 30)]
    handle = s3d.sweep(f"{p['name']}_handle", s3d.rect(t, d, r=5.0), path)
    body = s3d.join(body, handle)
    if g('emboss', True):
        import bpy, bmesh
        bm = bmesh.new(); bm.from_mesh(body.data)
        front = [f for f in bm.faces if f.normal.y < -0.95 and abs(f.calc_center_median().y + D / 2) < 2.0 and 10 < f.calc_center_median().z < g('body_h', 240.0) - 10]
        bmesh.ops.subdivide_edges(bm, edges=list({e for f in front for e in f.edges}), cuts=10, use_grid_fill=True)
        bm.to_mesh(body.data); bm.free()
        yf = -D / 2.0; ez, eh = g('emboss_z', 120.0), g('emboss_h', 3.0); tools = []
        for i, ang in enumerate((45.0, -45.0)):
            bar = s3d.extrude(f"{p['name']}_x{i}", s3d.rect(g('emboss_l', 200.0), g('emboss_w', 20.0), r=8.0), h=eh + 1.0)
            tools.append(s3d.at(s3d.at(bar, rx=90.0), ry=ang, x=0.0, y=yf + 1.0, z=ez))
        tools.append(s3d.at(s3d.cylinder(f"{p['name']}_circ", g('circle_d', 36.0), eh + 1.0), rx=90.0, x=0.0, y=yf + 1.0, z=ez))
        tw, th = g('tri_w', 40.0), g('tri_h', 28.0)
        tri = s3d.poly([(x, z) for x, z in ((-tw / 2, th / 2), (tw / 2, th / 2), (0.0, -th / 2))], fillet=4.0)
        tools.append(s3d.at(s3d.extrude(f"{p['name']}_tri", tri, h=eh + 1.0), rx=90.0, x=0.0, y=yf + 1.0, z=ez + 62.0))
        body = s3d.join(body, *tools)
    parts = [_mat(body, p)]
    if g('cap', True):
        cx, cy = g('cap_x', 90.0), g('cap_y', -6.0); st = g('shoulder_top', 288.0)
        boss = s3d.at(s3d.cylinder(f"{p['name']}_boss", g('boss_d', 72.0), g('boss_h', 8.0) + 2.0), x=cx, y=cy, z=st - 2.0)
        neck = s3d.at(s3d.cylinder(f"{p['name']}_neck", g('cap_d', 56.0) - 6.0, 6.0), x=cx, y=cy, z=st + g('boss_h', 8.0) - 1.0)
        cap = s3d.chamfer(s3d.knurl(f"{p['name']}_cap", g('cap_d', 56.0), g('cap_h', 24.0), pitch=4.0, straight=True), 4.0, edges='top')
        cap = s3d.at(cap, x=cx, y=cy, z=H - g('cap_h', 24.0))
        parts += [_mat(boss, p), s3d.material(neck, 'glossy_plastic', color=g('cap_colour', '#D2141C')), s3d.material(cap, 'glossy_plastic', color=g('cap_colour', '#D2141C'))]
    return s3d.group(p['name'], *parts)


def footwear(p):
    """A shoe on its three traced views: plan (y, half width), top profile (y, z), bottom profile (y, z) through
    body(); the raised strap as a swept arc from its traced extents; vent holes as through-cuts at the traced centres;
    the tread as a ring of lugs along the sole outline inset (the drawing shows a dashed rim band)."""
    L = _v(p, 'L', 270.0)
    plan = [(float(a), float(b)) for a, b in _v(p, 'plan', [])]
    top = [(float(a), float(b)) for a, b in _v(p, 'top', [])]
    bot = [(float(a), float(b)) for a, b in _v(p, 'bottom', [])]
    body = s3d.body(f"{p['name']}_body", plan, top, bot, n=_v(p, 'smooth', 2.4))
    parts = [body]
    # ---- vent holes: one tool of through-cylinders, one cut
    holes = _v(p, 'holes', []) or []
    if holes:
        hd = _v(p, 'hole_d', 7.0)
        tools = [s3d.at(s3d.cylinder(f"{p['name']}_hole{i}", h.get('d', hd), 400.0), x=float(h['x']), y=float(h['y']), z=-20.0) for i, h in enumerate(holes)]   # from below the sole to above the body: a through-cut
        body = s3d.cut(body, *tools)
        parts = [body]
    # ---- tread: lugs along the outline inset
    inset, pitch, lug_l, lug_w, proud = _v(p, 'tread_inset', 7.0), _v(p, 'tread_pitch', 14.0), _v(p, 'tread_lug_l', 9.0), _v(p, 'tread_lug_w', 4.0), _v(p, 'tread_proud', 2.5)
    if _v(p, 'tread', True) and len(plan) > 6:
        half = {y: w for y, w in plan}
        y0, y1 = plan[0][0] + inset, plan[-1][0] - inset
        pts = []                                     # the inset outline as a closed loop: right side out, left side back
        for y, w in plan:
            if y0 <= y <= y1:
                pts.append((w / 2.0 - inset, y))
        for y, w in reversed(plan):
            if y0 <= y <= y1:
                pts.append((-(w / 2.0 - inset), y))
        pts.append(pts[0])
        segs = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
        total = sum(segs); n_lugs = int(total // pitch)
        lugs = []
        for k in range(n_lugs):
            s = (k + 0.5) * total / n_lugs; acc = 0.0
            for i, sl in enumerate(segs):
                if acc + sl >= s:
                    t = (s - acc) / max(sl, 1e-6); x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t; y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t
                    ang = math.degrees(math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0]))
                    break
                acc += sl
            zb = _interp(bot, y)[1]
            lugs.append(s3d.at(s3d.box(f"{p['name']}_lug{k}", lug_l, lug_w, proud + 2.0), x=x, y=y, z=zb - proud + (proud + 2.0) / 2.0 - 1.0, rz=-ang + 90.0))
        print("TREAD lugs", n_lugs)
        body = s3d.merge(body, *lugs)
        parts = [body]
    # ---- the strap: a band over the heel's back from pivot to pivot, up to the traced top; rivets at the pivots
    if _v(p, 'strap', True):
        piv_y, piv_z = _v(p, 'pivot_y', 100.0), _v(p, 'pivot_drop', 4.0)
        wp = _interp(plan, piv_y)[1] / 2.0 - 2.0                      # the plan holds the FULL width
        zp = _interp(top, piv_y)[1] - piv_z
        top_z = _v(p, 'strap_top', 120.0)
        back_y = max(_v(p, 'strap_back_y', 20.0), plan[0][0] + 6.0)
        path = s3d.spline([(-wp, piv_y, zp), (-(wp + 6.0) * 0.45, back_y + 10.0, top_z - 4.0), (0.0, back_y, top_z), ((wp + 6.0) * 0.45, back_y + 10.0, top_z - 4.0), (wp, piv_y, zp)])
        strap = s3d.sweep(f"{p['name']}_strap", s3d.rect(_v(p, 'strap_w', 16.0), 5.0), path)
        s3d.material(strap, 'plastic', color=_v(p, 'strap_colour', '#D98CA6'))
        rivets = [s3d.at(s3d.cylinder(f"{p['name']}_rivet{s}", 11.0, 6.0), x=s * (_interp(plan, piv_y)[1] / 2.0 - 1.0), y=piv_y, z=zp, ry=90.0) for s in (-1, 1)]
        for r in rivets:
            s3d.material(r, 'plastic', color=_v(p, 'rivet_colour', '#3A3436'))
        parts += [strap] + rivets
    s3d.material(body, 'plastic', color=_v(p, 'colour', '#E8A0B4'))
    return s3d.group(p['name'], *parts)


def bundle(p):
    """The photo's broom: ONE bunch of coconut stalks from the base to the tips. The lower `bound_len` is the
    HANDLE: the same stalks, straight and PACKED (a hexagonal packing at `pack` of the stalk width, so neighbours
    overlap and no gap shows), squeezed by the rubber band (no solid sleeve); above the band the stalks fan out.
    bundle_r = the bundle's radius at the binding (the band's diameter is derived from it); shape = 'cone' stalks
    or flat 'blade's; lean = the fan angle in degrees (6 to 15); bands = the wraps' heights."""
    L, br = _v(p, 'L', 560.0), _v(p, 'bundle_r', 29.25)
    bl, lean = _v(p, 'bound_len', 90.0), _v(p, 'lean', 10.0)
    sw, shape, pack = _v(p, 'strand_w', 4.0), _v(p, 'shape', 'cone'), _v(p, 'pack', 0.9)
    step = sw * pack                                       # hexagonal packing: rows offset by half a step
    sites = []
    rows = int(br / (step * 0.866)) + 1
    for j in range(-rows, rows + 1):
        y = j * step * 0.866
        for i in range(-rows * 2, rows * 2 + 1):
            x = (i + 0.5 * (j % 2)) * step
            if math.hypot(x, y) <= br:
                sites.append((x, y))
    n = len(sites)
    handle = s3d.tufts(f"{p['name']}_handle", [s3d.Frame(origin=(x, y, 0.0), normal=(0, 0, 1)) for x, y in sites], bl + 30.0, sw, blades=1, lean=0.5, shape=shape, seed=5)
    sl = _v(p, 'strand_len', 0.0) or (L - bl * 0.5) / math.cos(math.radians(lean))   # the tips reach the top despite the lean
    fan = s3d.tufts(f"{p['name']}_bristles", [s3d.Frame(origin=(x, y, bl * 0.5), normal=(0, 0, 1)) for x, y in sites], sl, sw, blades=1, lean=lean, shape=shape, seed=5)
    s3d.material(fan, 'fabric', color=_v(p, 'colour', '#C1935F'))
    s3d.material(handle, 'fabric', color=_v(p, 'handle_colour', '#B08A55'))
    bands = [s3d.at(s3d.torus(f"{p['name']}_band{i}", br * 2.0 + 6.0, 6.0), z=z) for i, z in enumerate(_v(p, 'bands', [24.0, 68.0]))]
    for b in bands:
        s3d.material(b, 'rubber', color='#2A2420')
    print("BUNDLE stalks", n)
    return s3d.group(p['name'], handle, fan, *bands)


def lump(p):
    """A stone: the convex hull of scattered points, roughened; d = the diameter."""
    d, seed = _v(p, 'd', 100.0), _v(p, 'seed', 1)
    pts = [(s3d.vary(0, d * 0.5, 1, seed=seed + i)[0], s3d.vary(0, d * 0.4, 1, seed=seed + 10 + i)[0], s3d.vary(d * 0.35, d * 0.3, 1, seed=seed + 20 + i)[0]) for i in range(14)]
    rock = s3d.displace(s3d.hull(p['name'], pts), d * 0.12, d * 0.5, seed=seed)
    return s3d.group(p['name'], s3d.material(s3d.smooth(rock, 40), 'ceramic', color=_v(p, 'colour', '#6E6A62')))



def _box(name, x0, x1, y0, y1, z0, z1):
    """An axis-aligned box by its extents (mm). box() sits on its base at z = 0 and is centred in x and y."""
    return s3d.at(s3d.box(name, x1 - x0, y1 - y0, z1 - z0), x=(x0 + x1) / 2.0, y=(y0 + y1) / 2.0, z=z0)


def stairs(p):
    """A FULL monolithic concrete flight: the sawtooth profile (n risers of `riser`, treads of `tread`) over a sloped
    waist of `waist`, extruded to the `width`, plus the landing slab at the top. Worn: the nosings are rounded,
    then a gentle warp, then chips on the noses and the side edges (the owner: old and used)."""
    r, t, n, w, waist = _v(p, 'riser', 180.0), _v(p, 'tread', 295.0), int(_v(p, 'n', 12)), _v(p, 'width', 510.0), _v(p, 'waist', 150.0)
    pts = [(0.0, 0.0)]
    for i in range(n):
        pts += [(i * t, (i + 1) * r), ((i + 1) * t, (i + 1) * r)]
    run, top = n * t, n * r
    if _v(p, 'solid', True):                               # OWNER: a solid mass, the underside filled to the floor as in the photo
        pts += [(run, 0.0)]
    else:                                                  # a sloped waist under the steps
        wv = waist / math.cos(math.atan2(r, t))
        pts += [(run, top - wv), (0.0, 0.0)]
    prof = s3d.poly(pts[:-1]) if pts[0] == pts[-1] else s3d.poly(pts)
    flight = s3d.extrude(f"{p['name']}_flight", prof, w, on=s3d.Frame(origin=(0.0, 0.0, 0.0), normal=(1, 0, 0), up=(0, 0, 1)))
    landing_d = _v(p, 'landing_depth', 1550.0)
    landing = _box(f"{p['name']}_landing", 0.0, w, run, run + landing_d, top - r, top)   # the flight occupies x 0..w, y 0..run in the world frame
    body = s3d.merge(flight, landing)
    dmg = _v(p, 'damage') or {}
    if dmg.get('chips'):
        body = s3d.displace(body, dmg.get('warp_mm', 1.5), dmg.get('warp_scale', 300.0), seed=dmg.get('seed', 11))   # warp FIRST, on the clean prism: a chamfered mesh tears
    body = s3d.chamfer(body, _v(p, 'nose_r', 7.0), angle=60.0)          # worn nosings: every sharp step edge rounded
    dmg = _v(p, 'damage') or {}
    if dmg.get('chips'):
        import random
        rng = random.Random(dmg.get('seed', 11))
        cpts = []
        for _ in range(int(dmg['chips'])):                               # chips on the noses and the two side edges
            i = rng.randrange(n); yy = i * t + rng.uniform(-6, 6); zz = (i + 1) * r + rng.uniform(-4, 4)
            xx = rng.uniform(-w / 2.0, w / 2.0) if rng.random() < 0.6 else rng.choice([-1, 1]) * w / 2.0
            cpts.append((xx + w / 2.0, yy, zz))                          # the flight's x runs 0..w
        body = s3d.dent(body, cpts, r=dmg.get('chip_mm', 6.0) * 2.2, depth=dmg.get('chip_mm', 6.0))
    return s3d.group(p['name'], _mat(body, p, 'plastic'))


def ibeam(name, L, h, bf, tw, tf, axis='x', at=(0.0, 0.0, 0.0)):
    """An I-beam of length L along `axis`: two flanges (bf x tf) and a web (tw), from three boxes."""
    if axis == 'x':
        top = _box(f"{name}_ft", -L / 2, L / 2, -bf / 2, bf / 2, h / 2 - tf, h / 2); bot = _box(f"{name}_fb", -L / 2, L / 2, -bf / 2, bf / 2, -h / 2, -h / 2 + tf); web = _box(f"{name}_w", -L / 2, L / 2, -tw / 2, tw / 2, -h / 2 + tf, h / 2 - tf)
    else:
        top = _box(f"{name}_ft", -bf / 2, bf / 2, -L / 2, L / 2, h / 2 - tf, h / 2); bot = _box(f"{name}_fb", -bf / 2, bf / 2, -L / 2, L / 2, -h / 2, -h / 2 + tf); web = _box(f"{name}_w", -tw / 2, tw / 2, -L / 2, L / 2, -h / 2 + tf, h / 2 - tf)
    return s3d.at(s3d.merge(top, bot, web), x=at[0], y=at[1], z=at[2])


def corrugated(name, L, W, pitch=76.0, depth=18.0, t=4.0, axis='x'):
    """A corrugated cement sheet: a sine-like wave profile (pitch, depth) extruded to the width; the wave runs across."""
    n = max(int(round(W / pitch)), 1); pts = []
    steps_per = 8
    for k in range(n * steps_per + 1):
        x = -W / 2.0 + W * k / (n * steps_per); pts.append((x, -depth / 2.0 * math.cos(2 * math.pi * k / steps_per)))
    pts += [(W / 2.0, -depth / 2.0 - t)] + [(x, z - t) for x, z in reversed(pts[:-1])] + [(-W / 2.0, -depth / 2.0 - t)]
    ob = s3d.extrude(name, s3d.poly(pts), L, both=True)
    return s3d.at(ob, rx=90.0)                                       # the wave across x, the sheet's length along y, centred


def room(p):
    """The stairwell shell from the scene document (metres on entry, mm in the program): the floor slab, the left wall
    (from left_wall_start), the right wall with its louvred window and the lower-landing door, the back wall with the
    niche and the landing doorway (the yellow door), the roof as a corrugated sheet on two I-beams, the stair flight
    with its landing, the wall shelf, the bulb on its catenary."""
    R = _v(p, 'doc', {})
    M = 1000.0
    xl, xr = R.get('x_left', -1.28) * M, R.get('x_right', 0.93) * M
    y0, y_end = 0.0, R.get('depth_end', 6.3) * M
    H, Hr, wt = R.get('height', 3.05) * M, R.get('right_wall_height', 3.9) * M, R.get('wall_t', 0.12) * M
    lws, rx1 = R.get('left_wall_start', 1.2) * M, R.get('rear_wall_x1', 0.42) * M
    parts = []
    floor = _box(f"{p['name']}_floor", xl - wt, xr + wt, -wt, y_end + wt, -wt, 0.0)
    parts.append(s3d.material(floor, 'plastic', color=_v(p, 'floor_colour', '#4A453C')))
    if _v(p, 'tiled_floor', True):
        parts.append(tiled_floor(f"{p['name']}_tiles", xl, xr, 0.0, y_end, tile=_v(p, 'tile', 300.0), seed=_v(p, 'tile_seed', 3)))
    left = _box(f"{p['name']}_left_wall", xl - wt, xl, -wt, y_end + wt, 0.0, H)       # OWNER 23 Dec: the left wall covers the whole place
    parts.append(s3d.material(left, 'plastic', color=_v(p, 'left_colour', '#BDB8AC')))
    beam = _v(p, 'beam', {'y': 2714.0, 'w': 322.0, 'x0': -1286.0, 'x1': -1076.0, 'top': 1746.0})   # OWNER 23 Dec, placed BY HAND in Blender: read back from the scene, never moved by the script
    column = _box(f"{p['name']}_beam", beam['x0'], beam['x1'], beam['y'] - beam['w'] / 2.0, beam['y'] + beam['w'] / 2.0, -beam.get('below', 0.0), beam['top'])
    parts.append(s3d.material(column, 'plastic', color=_v(p, 'beam_colour', '#8F8A7E')))
    ext0, ext1 = _v(p, 'right_wall_extend', (-600.0, 1200.0))   # OWNER 23 Dec: the right wall is a SHARED wall, not a free one: it runs past both ends
    right = _box(f"{p['name']}_right_wall", xr, xr + wt, -wt + ext0, y_end + wt + ext1, 0.0, Hr)
    win = _v(p, 'window', {'y': 3300.0, 'z': 2200.0, 'w': 600.0, 'h': 450.0})
    right = s3d.cut(right, _box(f"{p['name']}_win_cut", xr - wt, xr + 2 * wt, win['y'] - win['w'] / 2, win['y'] + win['w'] / 2, win['z'] - win['h'] / 2, win['z'] + win['h'] / 2))
    ld = _v(p, 'lower_door', {'y': 1650.0, 'w': 800.0, 'h': 2000.0})
    right = s3d.cut(right, _box(f"{p['name']}_ldoor_cut", xr - wt, xr + 2 * wt, ld['y'] - ld['w'] / 2, ld['y'] + ld['w'] / 2, 0.0, ld['h']))
    parts.append(s3d.material(right, 'plastic', color=_v(p, 'right_colour', '#62A5A6')))
    landing_z0 = R.get('landing_z', 2.17) * M
    back = _box(f"{p['name']}_back_wall", xl - wt, xr + wt, y_end, y_end + wt, 0.0, landing_z0)   # full width up to the landing level
    back = s3d.merge(back, _box(f"{p['name']}_back_wall_up", xl - wt, rx1, y_end, y_end + wt, landing_z0, Hr))   # above it: only up to the landing doorway
    niche = _v(p, 'niche', {'x': -400.0, 'z': 1550.0, 'w': 900.0, 'h': 1100.0})
    skin = _v(p, 'niche_skin', 20.0)                                 # OWNER: a RECESS (a dirty cabinet space behind the drum), never a through hole
    back = s3d.cut(back, _box(f"{p['name']}_niche_cut", niche['x'] - niche['w'] / 2, niche['x'] + niche['w'] / 2, y_end - wt, y_end + wt - skin, niche['z'] - niche['h'] / 2, niche['z'] + niche['h'] / 2))
    parts.append(s3d.material(back, 'plastic', color=_v(p, 'back_colour', '#7F9C8C')))
    tiles = _box(f"{p['name']}_niche_tiles", niche['x'] - niche['w'] / 2, niche['x'] + niche['w'] / 2, y_end + wt - skin - 3.0, y_end + wt - skin, niche['z'] - niche['h'] / 2, niche['z'] + niche['h'] / 2)
    parts.append(s3d.material(tiles, 'plastic', color=_v(p, 'niche_tile_colour', '#6B4A3A')))
    nframe = s3d.cut(_box(f"{p['name']}_niche_frame", niche['x'] - niche['w'] / 2 - 40.0, niche['x'] + niche['w'] / 2 + 40.0, y_end - 30.0, y_end + 2.0, niche['z'] - niche['h'] / 2 - 40.0, niche['z'] + niche['h'] / 2 + 40.0),
                     _box(f"{p['name']}_nf_cut", niche['x'] - niche['w'] / 2, niche['x'] + niche['w'] / 2, y_end - wt, y_end + wt, niche['z'] - niche['h'] / 2, niche['z'] + niche['h'] / 2))
    parts.append(s3d.material(nframe, 'plastic', color='#5A3E2A'))
    for k, rz in enumerate((niche['z'] - niche['h'] / 2 + 380.0, niche['z'] - niche['h'] / 2 + 720.0)):   # the racks the plastics stand on
        rack = _box(f"{p['name']}_rack{k}", niche['x'] - niche['w'] / 2 + 10.0, niche['x'] + niche['w'] / 2 - 10.0, y_end + wt - skin - 200.0, y_end + wt - skin - 3.0, rz, rz + 20.0)
        parts.append(s3d.material(rack, 'plastic', color='#3A2A1A'))
    ledge = _box(f"{p['name']}_niche_ledge", niche['x'] - niche['w'] / 2 - 20.0, niche['x'] + niche['w'] / 2 + 20.0, y_end - _v(p, 'niche_ledge_d', 70.0), y_end, niche['z'] - niche['h'] / 2 - 30.0, niche['z'] - niche['h'] / 2)
    parts.append(s3d.material(ledge, 'plastic', color=_v(p, 'niche_colour', '#6B6257')))
    # the landing doorway: a yellow door in a frame where the back wall stops (x from rx1 to the right wall), at the landing level
    landing_z = R.get('landing_z', 2.17) * M
    dw = _v(p, 'upper_door', {'w': 860.0, 'h': 1700.0})
    door = s3d.at(_box(f"{p['name']}_yellow_door", -dw['w'] / 2, dw['w'] / 2, -30.0, 30.0, 0.0, dw['h']), x=(rx1 + xr) / 2.0, y=y_end + wt / 2.0, z=landing_z)
    parts.append(s3d.material(door, 'plastic', color=_v(p, 'door_colour', '#D9B24A')))
    frame = s3d.cut(_box(f"{p['name']}_door_frame", rx1, xr, y_end - 20.0, y_end + wt + 20.0, landing_z, landing_z + dw['h'] + 60.0), _box(f"{p['name']}_df_cut", rx1 + 30.0, xr - 30.0, y_end - wt, y_end + 2 * wt, landing_z, landing_z + dw['h']))
    parts.append(s3d.material(frame, 'plastic', color='#C8C2B4'))
    # the lower-landing door on the right wall (open leaf, dark wood) and the louvred window panel (tilted)
    leaf = s3d.at(_box(f"{p['name']}_lower_door", -ld['w'], 0.0, -20.0, 20.0, 0.0, ld['h']), x=xr - wt, y=ld['y'] - ld['w'] / 2.0, rz=-25.0)
    parts.append(s3d.material(leaf, 'plastic', color=_v(p, 'lower_door_colour', '#584E49')))
    n_slats = int(_v(p, 'window_slats', 5))
    gap = win['h'] / n_slats
    for k in range(n_slats):                                           # louvre slats in the wall's plane: width along y, height along z, thin in x
        sl = _box(f"{p['name']}_slat{k}", -4.0, 4.0, -win['w'] / 2, win['w'] / 2, -gap * 0.62, gap * 0.62)
        sl = s3d.at(sl, x=xr + wt / 2.0, y=win['y'], z=win['z'] - win['h'] / 2 + gap * (k + 0.5), ry=_v(p, 'slat_angle', 30.0))
        parts.append(s3d.material(sl, 'plastic', color=_v(p, 'window_colour', '#8A7A5C'), opacity=0.5))
    wframe = s3d.cut(_box(f"{p['name']}_window_frame", xr - 6.0, xr + wt + 6.0, win['y'] - win['w'] / 2 - 30.0, win['y'] + win['w'] / 2 + 30.0, win['z'] - win['h'] / 2 - 30.0, win['z'] + win['h'] / 2 + 30.0),
                     _box(f"{p['name']}_wf_cut", xr - wt, xr + 2 * wt, win['y'] - win['w'] / 2, win['y'] + win['w'] / 2, win['z'] - win['h'] / 2, win['z'] + win['h'] / 2))
    parts.append(s3d.material(wframe, 'plastic', color='#6E6A60'))
    # the roof: a corrugated sheet sloping from the left wall (H) to the right wall (Hr), on two I-beams across
    span = xr - xl; slope = math.degrees(math.atan2(Hr - H, span))
    lap, sheet_t = _v(p, 'roof_lap', 0.15), _v(p, 'corr_t', 4.0)   # OWNER 23 Dec: not monolithic: at least 4 sheets lapped 10 to 20 percent both ways
    nx_s, ny_s = int(_v(p, 'roof_sheets_x', 2)), int(_v(p, 'roof_sheets_y', 2))
    Lx, Ly = span + 2 * wt, y_end + 2 * wt
    sx_, sy_ = Lx / nx_s * (1.0 + lap), Ly / ny_s * (1.0 + lap)
    for ix in range(nx_s):
        for iy in range(ny_s):
            cx_ = xl - wt + Lx / nx_s * (ix + 0.5); cy_ = -wt + Ly / ny_s * (iy + 0.5)
            sh = corrugated(f"{p['name']}_roof_sheet_{ix}_{iy}", sy_, sx_, pitch=_v(p, 'corr_pitch', 76.0), depth=_v(p, 'corr_depth', 18.0), t=sheet_t)
            zc = (H + Hr) / 2.0 + 120.0 + (cx_ - (xl + xr) / 2.0) * math.tan(math.radians(slope)) + sheet_t * (ix + iy)   # each later sheet rides a thickness higher at the laps
            sh = s3d.at(sh, x=cx_, y=cy_, z=zc, ry=-slope)
            parts.append(s3d.material(sh, 'plastic', color=_v(p, 'roof_colour', '#8C8A84') if (ix + iy) % 2 == 0 else _v(p, 'roof_colour_2', '#827F78')))
    zc = (H + Hr) / 2.0 + 120.0                                  # the sheet's mid-height at the room's centre; it rests ON the beams
    bh, gap = _v(p, 'beam_h', 160.0), _v(p, 'sheet_gap', 10.0)
    for k, by in enumerate(_v(p, 'beams_y', [2100.0, 4200.0])):
        beam = ibeam(f"{p['name']}_ibeam{k}", span + wt, bh, 80.0, 8.0, 12.0, axis='x', at=((xl + xr) / 2.0, by, zc - gap - bh / 2.0))
        beam = s3d.at(beam, ry=-slope)                                # the beam follows the roof slope: its top flange parallel to the sheet
        parts.append(s3d.material(beam, 'plastic', color='#4A4A4A', metallic=0.6))
        for cx_ in (-span * 0.4, -span * 0.15, span * 0.15, span * 0.4):   # cleats: the support between the flange and the sheet
            cz = zc + cx_ * math.tan(math.radians(slope)) - gap / 2.0
            parts.append(s3d.material(_box(f"{p['name']}_cleat{k}_{int(cx_)}", (xl + xr) / 2.0 + cx_ - 30.0, (xl + xr) / 2.0 + cx_ + 30.0, by - 30.0, by + 30.0, cz - gap / 2.0, cz + gap / 2.0), 'plastic', color='#4A4A4A', metallic=0.6))
    # the stairs: the flight along the right wall, its landing reaching the back wall
    sp = {'name': f"{p['name']}_stairs", 'riser': R.get('riser', 0.18) * M, 'tread': R.get('tread', 0.295) * M, 'width': R.get('stairs_width', 0.51) * M,
          'n': int(round(landing_z / (R.get('riser', 0.18) * M))), 'waist': 150.0, 'landing_depth': y_end - (y_end - int(round(landing_z / (R.get('riser', 0.18) * M))) * R.get('tread', 0.295) * M), 'damage': _v(p, 'stairs_damage', {'chips': 14, 'chip_mm': 6.0, 'warp_mm': 1.5, 'warp_scale': 300.0, 'seed': 11})}
    sp['landing_depth'] = y_end - (sp['n'] * sp['tread'])
    st = stairs(sp)
    start_y = _v(p, 'stairs_start', (R.get('depth_rear', 4.75) * M) - sp['n'] * sp['tread'])   # OWNER: the flight starts at the lower landing
    st = s3d.at(st, x=xr - sp['width'], y=start_y, z=0.0)                  # the flight hugs the right wall: x from xr - width to xr
    parts += [st]
    # the shelf on the left wall and the bulb on its catenary
    sh = _v(p, 'shelf', {'y': 2400.0, 'len': 1200.0, 'z': 1900.0, 'd': 250.0, 't': 40.0})
    shelf = _box(f"{p['name']}_shelf", xl, xl + sh['d'], sh['y'], sh['y'] + sh['len'], sh['z'], sh['z'] + sh['t'])
    parts.append(s3d.material(shelf, 'plastic', color='#322115'))
    return s3d.group(p['name'], *parts)


def table(p):
    """A wooden table: a top slab on four square legs inset from the edges, two rungs along the length (the scene doc's verb line)."""
    W, D, T, h = _v(p, 'W', 720.0), _v(p, 'D', 420.0), _v(p, 'top_t', 20.0), _v(p, 'body_h', 580.0)
    lw, span_w = _v(p, 'leg_w', 35.0), _v(p, 'leg_span_w', 620.0)
    top = s3d.at(_box(f"{p['name']}_top", -W / 2, W / 2, -D / 2, D / 2, h - T, h), x=0.0)
    top = s3d.chamfer(top, 4.0, edges='top')
    ix, iy = (W - span_w) / 2.0 + lw / 2.0, D / 2.0 - 40.0 - lw / 2.0
    legs = [s3d.at(s3d.box(f"{p['name']}_leg{i}", lw, lw, h - T), x=sx * (span_w / 2.0 - lw / 2.0), y=sy * iy, z=0.0) for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)])]
    rungs = [s3d.at(_box(f"{p['name']}_rung{i}", -span_w / 2.0 + lw, span_w / 2.0 - lw, -15.0, 15.0, -15.0, 15.0), y=sy * iy, z=z) for i, (sy, z) in enumerate([(-1, 180.0), (1, 180.0), (-1, 380.0), (1, 380.0)])]
    body = s3d.merge(top, *legs, *rungs)
    return s3d.group(p['name'], _mat(body, p, _v(p, 'material_kind', 'oak')))


def pipe(p):
    """A pipe run along a path of points with rounded elbows, with wall brackets."""
    pts = [tuple(q) for q in _v(p, 'path', [(0, 0, 0), (0, 0, 2000), (0, 300, 2000)])]
    path = s3d.spline(pts)
    run = s3d.wire(f"{p['name']}_run", path, _v(p, 'd', 27.0))       # the spline already bends; a fillet is for point paths
    br = []
    for i, q in enumerate(_v(p, 'brackets', [])):
        br.append(s3d.at(s3d.torus(f"{p['name']}_bracket{i}", _v(p, 'd', 27.0) + 8.0, 4.0), x=q[0], y=q[1], z=q[2], rx=90.0 if q[3] == 'z' else 0.0))
    ob = s3d.join(run, *br) if br else run
    return s3d.group(p['name'], s3d.material(ob, 'plastic', color=_v(p, 'colour', '#B8B4AC'), metallic=0.3))


def jar(p):
    """A slightly tall soft-rectangular plastic jar (a superellipse lofted with a small taper) with a lid, hollow."""
    w, d, h, n = _v(p, 'W', 90.0), _v(p, 'D', 70.0), _v(p, 'H', 150.0), _v(p, 'n', 4.0)
    body = s3d.extrude(f"{p['name']}_body", s3d.superellipse(w, d, n=n), h, taper=_v(p, 'taper', -1.5))
    body = s3d.fillet(body, _v(p, 'r', 8.0)) if _v(p, 'r', 8.0) else body
    lid = s3d.at(s3d.extrude(f"{p['name']}_lid", s3d.superellipse(w + 6.0, d + 6.0, n=n), _v(p, 'lid_h', 12.0)), z=h)
    lid = s3d.chamfer(lid, 2.0, edges='top')
    body = s3d.shell(body, _v(p, 'wall', 2.0))                 # a closed hollow: the lid is its own part
    ob = s3d.group(p['name'], s3d.material(body, 'plastic', color=_v(p, 'colour', '#D8D2C0'), opacity=0.7), s3d.material(lid, 'plastic', color=_v(p, 'lid_colour', '#3C6E9F')))
    return ob


def clip(p):
    """A wooden clothespin: two slats pivoting at a steel spring (two coils and two legs)."""
    L, w, t = _v(p, 'L', 70.0), _v(p, 'w', 10.0), _v(p, 't', 5.0)
    piv = _v(p, 'pivot', 30.0)
    halves = []
    for s in (-1, 1):
        sl = _box(f"{p['name']}_half{s}", -L / 2.0, L / 2.0, -w / 2.0, w / 2.0, 0.0, t)
        sl = s3d.chamfer(sl, 2.0, edges='top')
        sl = s3d.at(sl, x=-piv, z=s * (t / 2.0 + 0.4))
        sl = s3d.at(sl, x=piv, ry=s * _v(p, 'gap_deg', 3.0))            # the jaw opens by a few degrees about the pivot
        halves.append(sl)
    coils = [s3d.at(s3d.torus(f"{p['name']}_coil{i}", 9.0, 1.2), y=sy * (w / 2.0 + 1.0), rx=90.0) for i, sy in enumerate((-1, 1))]
    legs = [s3d.wire(f"{p['name']}_leg{i}", s3d.spline([(0.0, sy * (w / 2.0 + 1.0), 0.0), (0.0, sy * (w / 2.0 + 1.0), -s * 6.0), (-12.0, sy * (w / 2.0 + 1.0), -s * 9.0)]), 1.2) for i, (sy, s) in enumerate([(-1, 1), (1, 1), (-1, -1), (1, -1)])]
    wood = s3d.material(s3d.join(*halves), 'oak')
    steel = s3d.material(s3d.join(*coils, *legs), 'plastic', color='#8A8D90', metallic=0.8)
    return s3d.group(p['name'], wood, steel)


def pan(p):
    """A hand-held plastic dustpan as the Sketchfab reference reads (FrancescoMilanese, viewed 23 Dec): a rounded-square
    scoop with a thin straight front lip, low sides rising to a tall rounded back, one rib down the floor, and a flat
    bar handle rising from the back centre at an angle with a round hanging hole near its rounded tip, on a gusset.
    Built as the outer lofted body with the inner cavity cut out (rising past the rim: open, closed solid)."""
    W, L = _v(p, 'W', 260.0), _v(p, 'L', 250.0)
    hf, hb, wall = _v(p, 'h_front', 30.0), _v(p, 'h_back', 115.0), _v(p, 'wall', 2.5)
    plan = [(0.0, W), (0.15 * L, W), (0.6 * L, 0.95 * W), (0.88 * L, 0.88 * W), (L, 0.84 * W)]      # FULL widths: nearly square, the back a little narrower
    top = [(0.0, _v(p, 'lip_t', 5.0)), (0.08 * L, hf), (0.55 * L, 0.55 * hb), (0.88 * L, 0.9 * hb), (L, hb)]
    bot = [(y, 0.0) for y, _ in plan]
    n = [(0.0, 4.0), (0.5 * L, 3.2), (L, 2.2)]                                                       # square sections at the lip, rounder at the back
    body = s3d.body(f"{p['name']}_scoop", plan, top, bot, n=n)
    iplan = [(plan[0][0] + wall, plan[0][1] - 2 * wall)] + [(y, w - 2 * wall) for y, w in plan[1:-1]] + [(plan[-1][0] - wall, plan[-1][1] - 2 * wall)]
    itop = [(plan[0][0] + wall, top[0][1] + wall)] + [(y, z + 80.0) for y, z in top[1:-1]] + [(plan[-1][0] - wall, top[-1][1] + 80.0)]
    ibot = [(plan[0][0] + wall, wall)] + [(y, wall) for y, _ in bot[1:-1]] + [(plan[-1][0] - wall, wall)]
    inner = s3d.body(f"{p['name']}_inner", iplan, itop, ibot, n=n)
    body = s3d.cut(body, inner)
    rib = _box(f"{p['name']}_rib", -_v(p, 'rib_w', 20.0) / 2.0, _v(p, 'rib_w', 20.0) / 2.0, 0.18 * L, 0.86 * L, wall, wall + _v(p, 'rib_h', 3.0))
    body = s3d.merge(body, rib)
    body = s3d.chamfer(body, 3.0, angle=70.0)
    # the handle: a flat bar with rounded ends, a round hanging hole near the tip, rising from the back on a gusset
    hl, hw, ht, ang = _v(p, 'handle_L', 235.0), _v(p, 'handle_w', 56.0), _v(p, 'handle_t', 9.0), _v(p, 'handle_angle', 32.0)
    bar = s3d.extrude(f"{p['name']}_handle", s3d.slot(hw, hl), ht, both=True)
    bar = s3d.cut(bar, s3d.at(s3d.cylinder(f"{p['name']}_hole", _v(p, 'hole_d', 18.0), 40.0), x=0.0, y=hl / 2.0 - hw * 0.75, z=-20.0))
    bar = s3d.at(bar, y=hl / 2.0 + hw / 2.0 - 2.0, z=0.0)                      # its root at the origin, the bar running +y
    bar = s3d.at(bar, y=L - 6.0, z=hb - 10.0, rx=ang)                            # rising from the back centre
    gusset = s3d.extrude(f"{p['name']}_gusset", s3d.poly([(0.0, 0.0), (0.0, -42.0), (70.0, 0.0)]), 44.0, both=True)
    gusset = s3d.at(gusset, y=L - 2.0, z=hb - 14.0)
    body = s3d.merge(body, bar, gusset)
    return s3d.group(p['name'], s3d.material(body, 'plastic', color=_v(p, 'colour', '#C8322B')))


def catenary(p):
    """A hanging line as a catenary between two hooks (span, sag) with a bulb on a short flex at the lowest point (or a bare line)."""
    span, sag, d = _v(p, 'span', 2200.0), _v(p, 'sag', 250.0), _v(p, 'd', 3.0)
    a = (span ** 2) / (8.0 * sag)                                   # catenary parameter from the sag at mid-span
    pts = [(-span / 2.0 + span * k / 40.0, 0.0, a * (math.cosh((-span / 2.0 + span * k / 40.0) / a) - 1.0) - (a * (math.cosh((span / 2.0) / a) - 1.0))) for k in range(41)]
    line = s3d.wire(f"{p['name']}_line", s3d.spline(pts), d)
    parts = [s3d.material(line, 'plastic', color=_v(p, 'line_colour', '#2A2420'))]
    if _v(p, 'bulb', True):
        flex = s3d.wire(f"{p['name']}_flex", s3d.spline([(0.0, 0.0, 0.0), (0.0, 0.0, -_v(p, 'flex_L', 150.0))]), d)
        socket = s3d.at(s3d.cylinder(f"{p['name']}_socket", 36.0, 55.0), z=-_v(p, 'flex_L', 150.0) - 55.0)
        bulb = s3d.at(s3d.sphere(f"{p['name']}_bulb", _v(p, 'bulb_d', 60.0)), z=-_v(p, 'flex_L', 150.0) - 55.0 - 25.0)
        parts += [s3d.material(flex, 'plastic', color='#2A2420'), s3d.material(socket, 'plastic', color='#8A7A5C', metallic=0.5), s3d.material(bulb, 'plastic', color='#E9E4C8', opacity=0.6)]
    return s3d.group(p['name'], *parts)



def tiled_floor(name, x0, x1, y0, y1, z=0.0, tile=300.0, gap=4.0, t=8.0, palette=('#6E8C6A', '#C9A24A', '#D8D0B8', '#5F8C8A'),
                missing=0.18, cracked=0.25, broken=0.15, seed=3, rubble=True):
    """A worn tile floor as the photo shows it (OWNER 23 Dec: broken tiles with holes and broken pieces): a grid of
    thin tile plates over a dark cement base; a fraction missing (the base shows as a hole), a fraction cracked (a
    dent), a fraction as a broken corner piece; rubble lumps where tiles are missing. One merged mesh per colour."""
    import random
    rng = random.Random(seed)
    nx, ny = int((x1 - x0) // tile), int((y1 - y0) // tile)
    by_colour = {c: [] for c in palette}
    stones = []
    for i in range(nx):
        for j in range(ny):
            cx0, cy0 = x0 + i * tile + gap / 2.0, y0 + j * tile + gap / 2.0
            s = tile - gap
            r = rng.random()
            if r < missing:
                if rubble and rng.random() < 0.6:
                    stones.append((cx0 + s / 2.0 + rng.uniform(-60, 60), cy0 + s / 2.0 + rng.uniform(-60, 60), rng.uniform(15, 45)))
                continue
            col = palette[rng.randrange(len(palette))]
            if r < missing + broken:                               # a broken piece: a jagged polygon over part of the cell
                k = rng.uniform(0.35, 0.65)
                pts = [(cx0, cy0), (cx0 + s, cy0), (cx0 + s, cy0 + s * k), (cx0 + s * (k + 0.15), cy0 + s * (k - 0.1)), (cx0 + s * k, cy0 + s * (k + 0.05)), (cx0 + s * (k + 0.1), cy0 + s * (k + 0.2)), (cx0, cy0 + s * (k + 0.15))]
                pl = s3d.extrude(f"tile_{i}_{j}", s3d.poly(pts), t)
                by_colour[col].append(pl)
                continue
            pl = s3d.at(s3d.box(f"tile_{i}_{j}", s, s, t), x=cx0 + s / 2.0, y=cy0 + s / 2.0, z=z)
            if r < missing + broken + cracked:
                pl = s3d.displace(pl, 1.2, 60.0, seed=seed * 1000 + i * 50 + j)
                pts = [(cx0 + s * rng.random(), cy0 + s * rng.random(), z + t) for _ in range(2)]
                pl = s3d.dent(pl, pts, r=14.0, depth=4.0)
            by_colour[col].append(pl)
    parts = []
    for c, obs in by_colour.items():
        if obs:
            parts.append(s3d.material(s3d.merge(*obs), 'plastic', color=c, roughness=0.8))
    if stones:
        lumps = [s3d.at(s3d.lump(f"rubble_{k}", d), x=x, y=y, z=0.0) if hasattr(s3d, 'lump') else s3d.at(s3d.sphere(f"rubble_{k}", d), x=x, y=y, z=d * 0.3) for k, (x, y, d) in enumerate(stones)]
        parts.append(s3d.material(s3d.merge(*lumps) if len(lumps) > 1 else lumps[0], 'plastic', color='#4A453C'))
    return s3d.group(name, *parts)


def junk(p):
    """The room's clutter, one builder with a `junk` switch (OWNER 23 Dec: more buckets, PVC pipes and other things
    filling the space): bucket (a revolved pail with a bail), sticks (a bundle of pipes leaning), crate, sack, rags,
    rubble, bricks, hose, bottle, stool, papers, paint_can."""
    kind = _v(p, 'junk', 'bucket')
    name = p['name']
    if kind in ('bucket', 'paint_can'):
        q = dict(p); q['name'] = name; q['kind'] = 'revolved'
        q['profile'] = _v(p, 'profile', [(0.0, 0), (120.0, 0), (130.0, 10), (150.0, 300), (155.0, 330)] if kind == 'bucket' else [(0.0, 0), (85.0, 0), (90.0, 5), (90.0, 180), (94.0, 185)])
        for k in ('wall', 'floor', 'lip', 'lip_t', 'base_recess', 'ring_w', 'bail'):
            q[k] = p.get(k, P_bucket_default(k))
        return revolve(q)
    if kind == 'thick_pipe':
        d, L, lean = _v(p, 'd', 75.0), _v(p, 'L', 2600.0), _v(p, 'lean', 10.0)
        pipe = s3d.at(s3d.cylinder(f"{name}_pipe", d, L), ry=-lean)                 # the top leans toward -x: against a wall on the left
        parts = [s3d.material(pipe, 'plastic', color=_v(p, 'colour', '#D8D4CC'))]
        for k in range(int(L // 1500.0) + 1):                                        # a socket joint every 1.5 m, as PVC has
            parts.append(s3d.material(s3d.at(s3d.cylinder(f"{name}_socket{k}", d + 8.0, 60.0), z=1500.0 * (k + 1) - 30.0, ry=0.0), 'plastic', color=_v(p, 'colour', '#D8D4CC')))
        return s3d.group(name, *parts)
    if kind == 'sticks':
        parts = []
        for k, (d, L, lean, dx) in enumerate(_v(p, 'sticks', [(27.0, 2000.0, 12.0, 0.0), (40.0, 1800.0, 9.0, 60.0), (50.0, 1500.0, 14.0, -50.0)])):
            st = s3d.at(s3d.cylinder(f"{name}_stick{k}", d, L), z=0.0)
            st = s3d.at(st, x=dx, rx=-lean)                                  # leaning back against the wall
            parts.append(s3d.material(st, 'plastic', color=_v(p, 'colour', '#B8B4AC')))
        return s3d.group(name, *parts)
    if kind == 'crate':
        W, D, H, t = _v(p, 'W', 420.0), _v(p, 'D', 300.0), _v(p, 'H', 220.0), _v(p, 't', 4.0)
        ob = _box(f"{name}_crate", -W / 2, W / 2, -D / 2, D / 2, 0.0, H)
        ob = s3d.cut(ob, _box(f"{name}_in", -W / 2 + t, W / 2 - t, -D / 2 + t, D / 2 - t, t, H + 10.0))     # open top
        for k in range(3):                                                   # hand holes and side slots
            ob = s3d.cut(ob, _box(f"{name}_slot{k}", -W / 2 - 1, W / 2 + 1, -D / 2 + 40.0 + k * 70.0, -D / 2 + 90.0 + k * 70.0, 40.0, 160.0))
            ob = s3d.cut(ob, _box(f"{name}_hslot{k}", -W / 2 + 40.0 + k * 110.0, -W / 2 + 100.0 + k * 110.0, -D / 2 - 1, D / 2 + 1, 40.0, 160.0))
        return s3d.group(name, s3d.material(s3d.chamfer(ob, 3.0, angle=70.0), 'plastic', color=_v(p, 'colour', '#3A6EA5')))
    if kind in ('sack', 'rags', 'rubble'):
        parts = []
        if kind == 'sack':
            # OWNER 23 Dec: a sack is a tube with a capsule-type top whose upper hemisphere is cut off: a straight
            # tube, rounded shoulders of the tube's own radius, a flat top. The shoulders are the sphere band between
            # the tube's top and the cut; both cuts are boxes, so every part stays a closed solid.
            R = _v(p, 'W', 340.0) / 2.0; H = _v(p, 'H', 390.0); c = _v(p, 'cap', 0.75) * R; Ht = H - c   # H: the printed total
            tube = s3d.cylinder(f"{name}_tube", 2.0 * R, Ht)
            cap = s3d.at(s3d.sphere(f"{name}_cap", 2.0 * R), z=Ht - R)          # a solid's origin is its base: the centre goes to the tube's top
            cap = s3d.cut(cap, _box(f"{name}_above", -R - 5, R + 5, -R - 5, R + 5, Ht + c, Ht + R + 10),   # both tools overlap: a cut that
                                _box(f"{name}_below", -R - 5, R + 5, -R - 5, R + 5, Ht - R - 10, Ht))     # only touches is refused whole
            body = s3d.at(s3d.merge(tube, cap), scale=(1.0, min(1.0, _v(p, 'D', 300.0) / (2.0 * R)), 1.0))   # a filled sack slumps: D as printed
            parts = [s3d.material(body, 'fabric', color=_v(p, 'colour', '#B9A98A'))]
        elif kind == 'rags':
            parts = [s3d.material(s3d.displace(s3d.at(s3d.sphere(f"{name}_rag{k}", _v(p, 'W', 260.0) - k * 30.0), x=k * 90.0 - 90.0, y=k * 40.0 - 40.0, z=60.0), 20.0, 70.0, seed=7 + k), 'fabric', color=c) for k, c in enumerate(_v(p, 'colours', ['#B05A6A', '#D8D2C0', '#5F7F9A']))]
        else:
            parts = [s3d.material(s3d.displace(s3d.at(s3d.sphere(f"{name}_st{k}", d), x=x, y=y, z=d * 0.35), 6.0, 30.0, seed=20 + k), 'plastic', color=_v(p, 'colour', '#6E6A62')) for k, (x, y, d) in enumerate(_v(p, 'stones', [(0, 0, 60), (90, 30, 45), (-70, 60, 50), (40, -80, 35), (-40, -50, 30)]))]
        return s3d.group(name, *parts)
    if kind == 'bricks':
        n = int(_v(p, 'n', 4)); W, D, H = _v(p, 'W', 230.0), _v(p, 'D', 110.0), _v(p, 'H', 75.0)
        parts = []
        for k in range(n):
            b = _box(f"{name}_brick{k}", -W / 2, W / 2, -D / 2, D / 2, 0.0, H)
            b = s3d.at(b, x=(k % 2) * 60.0 - 30.0 + (k // 2) * 20.0, y=(k % 2) * 25.0, z=(k // 2) * H)
            b = s3d.displace(b, 1.5, 60.0, seed=40 + k)
            pts = [(rng.uniform(-W / 2, W / 2), rng.choice([-D / 2, D / 2]), rng.choice([0.0, H])) for rng in [__import__('random').Random(50 + k)] for _ in range(2)]
            b = s3d.dent(b, pts, r=12.0, depth=4.0)
            parts.append(s3d.material(b, 'plastic', color='#9A5B3C'))
        return s3d.group(name, *parts)
    if kind == 'hose':
        # OWNER 23 Dec: a real hose is a curve. A loose conical coil from an equation (each turn wider and a little
        # higher, as a hand-coiled hose stacks), then the tail leaving tangentially and bending outwards on an arc.
        d = _v(p, 'd', 18.0); turns = _v(p, 'turns', 3.5); r0 = _v(p, 'd0', 220.0) / 2.0; r1 = _v(p, 'd1', 480.0) / 2.0
        rise = _v(p, 'rise', 22.0); tail_len = _v(p, 'tail', 800.0); tail_r = _v(p, 'tail_radius', 520.0)
        Theta = 2.0 * math.pi * turns
        pts = []
        n = int(turns * 72)
        for k in range(n + 1):
            th = Theta * k / n
            r = r0 * (r1 / r0) ** (th / Theta)
            pts.append((r * math.cos(th), r * math.sin(th), d / 2.0 + rise * th / Theta))
        # the tail: tangent at the end, then an arc bending outwards, descending to lie on the floor
        ex, ey, ez = pts[-1]
        th_e = Theta
        tx, ty = -math.sin(th_e), math.cos(th_e)                       # anticlockwise tangent
        side = 1.0 if (tx * ex + ty * ey) >= 0 else -1.0               # bend toward the outside of the coil
        nx, ny = -ty * side, tx * side                                  # the outward normal of the tail's arc
        m = 48
        for k in range(1, m + 1):
            s = k / m
            a = tail_len * s / tail_r                                   # arc angle
            px = ex + tail_r * (math.sin(a) * tx + side * (1 - math.cos(a)) * (-ty) * side)   # arc from the end along the tangent
            py = ey + tail_r * (math.sin(a) * ty + side * (1 - math.cos(a)) * (tx) * side)
            pz = d / 2.0 + (ez - d / 2.0) * max(0.0, 1.0 - s / 0.35) ** 2
            pts.append((px, py, pz))
        hose = s3d.wire(f"{name}_hose", pts, d, fillet=0.0)
        # the ends sit ON the hose axis, continuing out of the tube along its tangent (OWNER 23 Dec: never a peg
        # standing on the end point): the tail gets a nozzle (a collar, then a flared head), the coil's start a tap connector
        from mathutils import Vector as _V
        def _along(obj, p, t, offset):
            """place obj (built along +Z from 0) so its axis runs from p along t, starting offset along t."""
            t = _V(t).normalized(); eu = _V((0.0, 0.0, 1.0)).rotation_difference(t).to_euler()
            return s3d.at(obj, x=p[0] + t.x * offset, y=p[1] + t.y * offset, z=p[2] + t.z * offset,
                          rx=math.degrees(eu.x), ry=math.degrees(eu.y), rz=math.degrees(eu.z))
        t_end = (pts[-1][0] - pts[-3][0], pts[-1][1] - pts[-3][1], pts[-1][2] - pts[-3][2])
        t_start = (pts[0][0] - pts[2][0], pts[0][1] - pts[2][1], pts[0][2] - pts[2][2])
        pe, ps = pts[-1], pts[0]
        collar = _along(s3d.cylinder(f"{name}_nozzle_collar", d + 8.0, 28.0), pe, t_end, 0.0)
        head = _along(s3d.cone(f"{name}_nozzle_head", d + 4.0, 46.0, d + 11.0), pe, t_end, 28.0)      # base, height, top: a head that flares outward
        tip = _along(s3d.cylinder(f"{name}_nozzle_tip", d + 3.0, 12.0), pe, t_end, 74.0)
        nut = _along(s3d.cylinder(f"{name}_tap_nut", d + 12.0, 24.0), ps, t_start, 0.0)
        stub = _along(s3d.cylinder(f"{name}_tap_stub", d + 4.0, 40.0), ps, t_start, 24.0)
        fittings = s3d.merge(collar, head, tip, nut, stub)
        return s3d.group(name, s3d.material(hose, 'rubber', color=_v(p, 'colour', '#4A5A3A')), s3d.material(fittings, 'plastic', color=_v(p, 'fitting_colour', '#B8B090')))
    if kind == 'bottle':
        q = dict(p); q['name'] = name; q['kind'] = 'moulded'
        return moulded(q) if 'profile' in p else s3d.group(name, s3d.material(s3d.at(s3d.cylinder(f"{name}_body", 65.0, 200.0), z=0.0), 'plastic', color=_v(p, 'colour', '#6A8F5A'), opacity=0.7), s3d.material(s3d.at(s3d.cylinder(f"{name}_neck", 28.0, 60.0), z=200.0), 'plastic', color='#6A8F5A', opacity=0.7))
    if kind == 'stool':
        q = dict(p); q['name'] = name; q['kind'] = 'table'; q['W'] = 340.0; q['D'] = 300.0; q['body_h'] = 450.0; q['leg_w'] = 30.0; q['leg_span_w'] = 280.0; q['material_kind'] = 'oak' 
        return table(q)
    if kind == 'papers':
        ob = _box(f"{name}_stack", -150.0, 150.0, -210.0, 210.0, 0.0, _v(p, 'H', 60.0))
        ob = s3d.displace(ob, 6.0, 80.0, seed=9)
        return s3d.group(name, s3d.material(ob, 'plastic', color='#CFC8B0'))
    return s3d.group(name, _box(f"{name}_box", -50, 50, -50, 50, 0, 100))


def P_bucket_default(k):
    d = {'wall': 3.0, 'floor': 6.0, 'lip': 6.0, 'lip_t': 14.0, 'base_recess': 6.0, 'ring_w': 12.0, 'bail': {'mode': 'up', 'r': 2.5, 'rise': 170.0}}
    return d.get(k)

KINDS = {'revolved': revolve, 'lofted': lofted, 'slab': slab, 'moulded': moulded, 'footwear': footwear, 'bundle': bundle, 'lump': lump, 'stairs': stairs, 'room': room, 'table': table, 'pipe': pipe, 'jar': jar, 'clip': clip, 'pan': pan, 'catenary': catenary, 'junk': junk, 'tiled_floor': lambda p: tiled_floor(p['name'], _v(p, 'x0'), _v(p, 'x1'), _v(p, 'y0'), _v(p, 'y1'), tile=_v(p, 'tile', 300.0), seed=_v(p, 'seed', 3))}
# the capability registry: each kind's representation and its OWN topology contract (never one closed gate for all)
CONTRACTS = {
    'revolved':  {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'buckets, basins, drums, trays, jars'},
    'lofted':    {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'bodies whose plan and width change with height'},
    'slab':      {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'boards, blocks, trays'},
    'moulded':   {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume', 'no_floating'],  'fits': 'jerry cans, bottles, moulded housings'},
    'footwear':  {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'clogs, shoes, slippers from their side profile and plan'},
    'bundle':    {'representation': 'curve_skeleton + instances', 'validation': ['stick_manifold', 'bristles_valid_transforms', 'bound_manifold'], 'fits': 'brooms, brushes, bunches'},
    'stairs':    {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'monolithic flights with a waist and a landing'},
    'room':      {'representation': 'assembly',       'validation': ['each_part_manifold', 'openings_present'],                                 'fits': 'the stairwell shell, its openings, roof and beams'},
    'table':     {'representation': 'closed_solid',  'validation': ['manifold', 'watertight'],                                         'fits': 'tables, trestles'},
    'pipe':      {'representation': 'swept_solid',   'validation': ['manifold', 'watertight'],                                         'fits': 'pipe runs with elbows'},
    'jar':       {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'soft-rectangular jars, lids'},
    'clip':      {'representation': 'assembly',       'validation': ['each_part_manifold'],                                           'fits': 'clothespins, pegs'},
    'pan':       {'representation': 'closed_solid',  'validation': ['manifold', 'watertight', 'positive_volume'],                 'fits': 'dustpans, scoops'},
    'catenary':  {'representation': 'swept_solid',   'validation': ['manifold', 'watertight'],                                         'fits': 'hanging lines, bulbs on wires'},
    'junk':      {'representation': 'assembly',       'validation': ['each_part_manifold'],                                           'fits': 'the room clutter: buckets, pipes, crates, sacks, rags, rubble, bricks, hoses, bottles, stools, papers'},
    'tiled_floor': {'representation': 'merged_plates',  'validation': ['each_part_manifold'],                                         'fits': 'worn tile floors with missing and broken tiles'},
    'lump':      {'representation': 'implicit_volume', 'validation': ['manifold', 'watertight', 'positive_volume'],               'fits': 'stones, lumps, irregular masses'},
}


def contract(kind):
    return CONTRACTS[kind]


def build(p):
    return KINDS[p['kind']](p)


UNITS = {'program': 'mm', 'export': 'm', 'params': 'mm', 'scene_doc': 'm -> x1000 on entry'}


def _interp(profile, y):
    """z at y on a (y, z) profile, linear between stations."""
    ys = [a for a, _ in profile]
    if y <= ys[0]:
        return profile[0]
    if y >= ys[-1]:
        return profile[-1]
    for (a, za), (b, zb) in zip(profile, profile[1:]):
        if a <= y <= b:
            t = (y - a) / max(b - a, 1e-6)
            return (y, za + (zb - za) * t)
    return profile[-1]


SHEET_PARTS = ('bristles', 'handle', 'strand')   # open sheets by representation: their boundary edges are EXPECTED (the bundle contract)


def measure(root):
    """Per mesh: open or non-manifold edges, volume in cm3, bounds in mm. A part named in SHEET_PARTS reports its
    boundary edges as 'boundary_expected' instead of a fault: the contract is per representation, never one closed gate."""
    import bpy, bmesh, json
    rows = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH':
            continue
        bm = bmesh.new(); bm.from_mesh(ob.data)
        use = {}
        for e in bm.edges:
            use[e] = len(e.link_faces)
        vol = bm.calc_volume(signed=True)
        xs = [ob.matrix_world @ v.co for v in ob.data.vertices]
        sheet = any(k in ob.name for k in SHEET_PARTS)
        rows.append({"name": ob.name, "verts": len(bm.verts), "faces": len(bm.faces), "open_or_nonmanifold_edges": 0 if sheet else sum(1 for v in use.values() if v != 2),
                     "boundary_edges_expected" if sheet else "boundary_edges": sum(1 for v in use.values() if v == 1),
                     "volume_cm3": round(vol / 1000.0, 1), "bbox_mm": [round(min(q[i] for q in xs), 1) for i in range(3)] + [round(max(q[i] for q in xs), 1) for i in range(3)]})
        bm.free()
    for r in rows:                                       # a sheet's signed volume means nothing: only the solids' count
        if any(k in r["name"] for k in SHEET_PARTS):
            r["volume_cm3"] = 0.0
    return rows
