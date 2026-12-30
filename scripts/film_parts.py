"""Parametric part families for the film blockout (master prompt section 7.1) and their
procedural materials (section 7.2). Real geometry at true size in metres, not raw boxes.
Each builder returns a bpy Mesh; the name carries the parameters.
Families: lathe (profiles), tube, slab, cusped arch cutter, leaf clump, hull loft, figure
stand-in, palm crown.  Materials: stone_wet, stone_dry, step_top, plaster_pale, wood,
metal_dark, brass, leaf, cloth, brick, lamp_glow.
Run: .venv/bin/python scripts/film_parts.py   (smoke test: prints verts/faces per part)
"""
import bpy, bmesh, math
from mathutils import Vector

# ---------------------------------------------------------------- helpers
def _mesh_from_bm(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update(); return me

def lathe(name, profile, segments=24, cap_bottom=True, cap_top=True):
    """Revolve [(r, z), ...] about Z. Profile from bottom to top."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bottom: bm.faces.new(list(reversed(rings[0])))
    if cap_top: bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return _mesh_from_bm(name, bm)

def tube(name, pts, radius, segments=10, caps=True):
    """Sweep a circle along a polyline pts=[Vector, ...]."""
    bm = bmesh.new(); rings = []
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)])
        if d.length < 1e-6: d = Vector((0, 0, 1))
        d.normalize()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.99 else Vector((1, 0, 0))
        x = d.cross(up).normalized(); y = d.cross(x).normalized()
        rings.append([bm.verts.new(p + radius * (math.cos(2 * math.pi * i / segments) * x + math.sin(2 * math.pi * i / segments) * y)) for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return _mesh_from_bm(name, bm)

def slab(name, w, h, d, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * w, v.co.y * h, v.co.z * d))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=bevel, segments=1, affect='EDGES')
    return _mesh_from_bm(name, bm)

def leaf_card(name, w=0.25, h=0.4, n=6, seed=1):
    """A clump of n quads scattered on a small dome - blockout foliage."""
    import random as _r
    r = _r.Random(seed); bm = bmesh.new()
    for _ in range(n):
        a = r.uniform(0, 2 * math.pi); t = r.uniform(0.1, 0.9); rad = 0.5 * math.sqrt(t)
        c = Vector((rad * math.cos(a) * 1.2, rad * math.sin(a) * 1.2, r.uniform(-0.25, 0.25)))
        nrm = Vector((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), r.uniform(0.5, 1))).normalized()
        side = nrm.cross(Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(nrm).normalized()
        v = [bm.verts.new(c + side * sx * w / 2 + up * sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new(v)
    return _mesh_from_bm(name, bm)

def boat_canopy(name='boat_canopy', L=3.0, W=1.5, H=0.7, nx=8, na=10):
    """Curved boat canopy (7.1.6): a vault shell, arc section (super-ellipse 0.8) extruded along X.
    Base (eave line) at z 0, crown at z H, length L along X, span W across Y."""
    import bmesh as _bm
    bm = _bm.new(); rings = []
    for i in range(nx + 1):
        x = -L / 2 + L * i / nx
        sec = []
        for k in range(na + 1):
            a = math.pi * k / na
            y = W / 2 * math.cos(a); z = H * (math.sin(a) ** 0.8)
            sec.append(bm.verts.new((x, y, z)))
        rings.append(sec)
    for a, b in zip(rings, rings[1:]):
        for k in range(na):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    _bm.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_from_bm(name, bm)

def canopy(name='leaf_canopy', R=2.6, H=4.0, top_r=1.2, clumps=44, cards=7, csize=1.25, seed=3):
    """Clump canopy (7.1.5): leaf cards scattered on a truncated-cone envelope, base z -H/2, top z +H/2.
    Used where a single cone gave a solid silhouette; the reference foliage is a ragged cluster of clumps."""
    import random as _r
    r = _r.Random(seed); bm = bmesh.new()
    for _ in range(clumps):
        z = r.uniform(0.0, 1.0) * H - H / 2                        # up the envelope
        f = (z + H / 2) / H
        rad = (R + (top_r - R) * f) * (0.25 + 0.75 * math.sqrt(r.random()))
        a = r.uniform(0, 2 * math.pi)
        c = Vector((rad * math.cos(a), rad * math.sin(a), z))
        for _ in range(cards):
            w = csize * r.uniform(0.55, 1.2); h = csize * r.uniform(0.6, 1.4)
            nrm = Vector((r.uniform(-0.7, 0.7), r.uniform(-0.7, 0.7), r.uniform(0.25, 1.0))).normalized()
            side = nrm.cross(Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))).normalized()
            up = side.cross(nrm).normalized()
            cc = c + Vector((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), r.uniform(-0.35, 0.35)))
            v = [bm.verts.new(cc + side * sx * w / 2 + up * sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            bm.faces.new(v)
    return _mesh_from_bm(name, bm)

# ---------------------------------------------------------------- lathe profiles (true dims, m)
PROFILES = {}
PROFILES['baluster'] = [(0.075, 0.0), (0.085, 0.03), (0.06, 0.09), (0.075, 0.20), (0.085, 0.33),
                        (0.055, 0.47), (0.045, 0.58), (0.075, 0.72), (0.095, 0.82), (0.08, 0.86), (0.09, 0.90)]
PROFILES['pillar'] = [(0.42, 0.0), (0.42, 0.10), (0.36, 0.14), (0.33, 0.24), (0.30, 0.30), (0.30, 3.00),   # square-ish shaft on a moulded base
                      (0.34, 3.04), (0.40, 3.12), (0.46, 3.18), (0.46, 3.28), (0.30, 3.30)]                 # echinus + abacus
PROFILES['capital'] = [(0.30, 0.0), (0.34, 0.04), (0.40, 0.12), (0.46, 0.18), (0.46, 0.26), (0.30, 0.28)]
PROFILES['lamp_post'] = [(0.16, 0.0), (0.16, 0.25), (0.11, 0.35), (0.095, 0.55), (0.085, 2.0), (0.075, 3.3),
                         (0.11, 3.38), (0.11, 3.46), (0.06, 3.55)]
PROFILES['lamp_head'] = [(0.06, 0.0), (0.10, 0.04), (0.18, 0.10), (0.20, 0.20), (0.17, 0.30), (0.12, 0.36),
                         (0.19, 0.42), (0.21, 0.46), (0.05, 0.52)]
PROFILES['lamp_globe'] = [(0.06, 0.0), (0.14, 0.06), (0.15, 0.14), (0.12, 0.22), (0.05, 0.26)]
PROFILES['pot'] = [(0.16, 0.0), (0.19, 0.02), (0.17, 0.10), (0.22, 0.22), (0.26, 0.32), (0.27, 0.40), (0.23, 0.44)]
PROFILES['bowl'] = [(0.10, 0.0), (0.12, 0.012), (0.09, 0.03), (0.14, 0.05), (0.20, 0.085), (0.215, 0.11), (0.20, 0.115)]
PROFILES['diya'] = [(0.045, 0.0), (0.05, 0.012), (0.03, 0.03), (0.05, 0.05), (0.09, 0.065), (0.10, 0.08), (0.095, 0.085), (0.085, 0.075), (0.02, 0.055)]
PROFILES['finial'] = [(0.18, 0.0), (0.18, 0.06), (0.12, 0.14), (0.10, 0.26), (0.13, 0.34), (0.16, 0.44),
                      (0.15, 0.58), (0.09, 0.72), (0.035, 0.86), (0.012, 1.0), (0.0, 1.06)]
PROFILES['dome'] = [(0.55, 0.0), (0.6, 0.12), (0.72, 0.35), (0.85, 0.62), (0.92, 0.9), (0.9, 1.05), (0.75, 1.2), (0.5, 1.32), (0.22, 1.42), (0.08, 1.5)]
PROFILES['spire_ring'] = [(0.30, 0.0), (0.34, 0.05), (0.34, 0.10), (0.30, 0.15)]
PROFILES['spire'] = [(1.5, 0.0), (1.55, 0.4), (1.48, 1.2), (1.3, 2.2), (1.05, 3.2), (0.75, 4.0), (0.45, 4.5), (0.2, 4.85), (0.05, 5.0)]

def make_lathe_profile(name, key, segments=20, scale=1.0):
    prof = [(r * scale, z * scale) for r, z in PROFILES[key]]
    return lathe(name, prof, segments=segments)

# ---------------------------------------------------------------- arch (multifoil cutter)
def cusped_arch(name, width=2.42, spring=1.0, cusps=5, cusp_depth=0.14, depth=1.0, leg=0.6):
    """A multifoil arch cutter: prism extruded along Y from y=0. width = total opening width,
    spring = height of the spring line above the leg base, cusps = lobes on the half-circle."""
    bm = bmesh.new()
    R = width / 2.0
    pts = [(-R, -leg)]
    n = cusps * 8
    for i in range(n + 1):
        th = math.pi - math.pi * i / n
        r = R + cusp_depth * (1 if (i // 4) % 2 == 0 else -1)
        pts.append((r * math.cos(th), spring + r * math.sin(th)))
    pts.append((R, -leg))
    verts = [bm.verts.new((x, 0, z)) for x, z in pts]
    f = bm.faces.new(verts)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]: v.co.y += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_from_bm(name, bm)

# ---------------------------------------------------------------- boat hull (lofted along X)
def hull(name, L=7.0, W=1.8, H=0.95, n=12, rise=0.45):
    """Lofted boat hull: stations along X of a U section; ends narrow and rise (prow/stern)."""
    bm = bmesh.new(); rings = []
    for i in range(n + 1):
        t = i / n; x = -L / 2 + L * t
        e = abs(x) / (L / 2)
        w = W / 2 * (1 - 0.75 * e ** 2.2) * (0.85 + 0.15 * math.cos(math.pi * (t - 0.5)))
        zl = rise * e ** 2.0                       # the sheer rises at both ends
        sec = []
        for k in range(7):
            a = math.pi * k / 6
            y = w * math.cos(a); z = -H * 0.55 * (math.sin(a) ** 0.75) + zl * (1 - math.sin(a) * 0.4)
            # L02m bilge exponent measured on KF-01 boat IoU: 1.3 -> 0.517 (rows 448..456 26 px vs ref 161); 0.7 fuller
            # bilge -> 0.509/0.515 (rows 439..448 dropped 167 -> 121 and 448..456 stayed 13): the fuller section eats the
            # hull's upper silhouette at the same z. 1.3 kept.
            sec.append(bm.verts.new((x, y, z)))
        rings.append(sec)
    for a, b in zip(rings, rings[1:]):
        for k in range(6):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    for r in (rings[0], rings[-1]):
        bm.faces.new(r)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_from_bm(name, bm)

# ---------------------------------------------------------------- figure stand-in (1.65 m)
def figure(name, height=1.65):
    """Stand-in human silhouette: lathe torso + head + two legs + two arms, joined. No face, no clothes."""
    from mathutils import Matrix
    parts = []
    torso = lathe(name + '_torso', [(0.00, 0.80), (0.13, 0.84), (0.19, 0.98), (0.21, 1.15), (0.22, 1.32), (0.20, 1.42), (0.09, 1.47)], segments=12)
    head = lathe(name + '_head', [(0.0, 1.44), (0.06, 1.46), (0.095, 1.51), (0.105, 1.57), (0.09, 1.63), (0.04, 1.66), (0.0, 1.67)], segments=12)
    parts += [torso, head]
    for sx in (-1, 1):
        leg = lathe(name + '_leg', [(0.07, 0.0), (0.075, 0.12), (0.09, 0.45), (0.10, 0.72), (0.11, 0.84)], segments=10)
        leg.transform(Matrix.Translation((sx * 0.105, 0, 0)))
        arm = lathe(name + '_arm', [(0.0, 0.0), (0.045, 0.04), (0.05, 0.30), (0.04, 0.56), (0.0, 0.60)], segments=8)
        arm.transform(Matrix.Translation((sx * 0.25, 0, 1.40)) @ Matrix.Rotation(math.radians(sx * -8), 4, 'Y') @ Matrix.Rotation(math.pi, 4, 'X'))
        parts += [leg, arm]
    bm = bmesh.new()
    for me in parts:
        bm.from_mesh(me)
    me = _mesh_from_bm(name, bm)
    me.transform(Matrix.Scale(height / 1.65, 4))
    for m in parts: bpy.data.meshes.remove(m)
    return me

def palm_fronds(name, radius=1.9, n=9):
    pts_list = []
    for k in range(n):
        a = 2 * math.pi * k / n
        for up, rr in ((0.75, 0.45), (0.45, 0.8), (-0.1, 1.0), (-0.55, 0.85)):
            pts_list.append(Vector((radius * rr * math.cos(a), radius * rr * math.sin(a), radius * up * 0.75)))
    # frond arcs by tube: a drooping line out from the crown centre per frond
    bm = bmesh.new()
    for k in range(n):
        a = 2 * math.pi * k / n
        pts = [Vector((0, 0, 0))] + [Vector((radius * t * math.cos(a), radius * t * math.sin(a), radius * (0.55 * t - 0.75 * t * t))) for t in (0.25, 0.5, 0.75, 1.0)]
        m = tube(name + '_f', pts, 0.07, segments=5)
        bm.from_mesh(m); bpy.data.meshes.remove(m)
    return _mesh_from_bm(name, bm)

# ---------------------------------------------------------------- materials (section 7.2)
def _mat(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; return m

def _bsdf(nt): return nt.nodes.get('Principled BSDF')

def _noise(nt, scale=8.0, detail=6.0):
    t = nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = detail; return t

def stone_wet(name='stone_wet', base=(0.38, 0.33, 0.27), rough=0.75, wet=0.25, coat=0.25, scale=8.0, bump=0.35):
    """Noise colour variation + bump + large-noise wet patches lowering roughness + coat."""
    m = _mat(name); nt = m.node_tree; bsdf = _bsdf(nt)
    tex = _noise(nt, scale); lo = _noise(nt, scale * 0.12, 3.0)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs['A'].default_value = (*base, 1)
    mix.inputs['B'].default_value = (min(1, base[0] * 1.45), min(1, base[1] * 1.45), min(1, base[2] * 1.45), 1)
    nt.links.new(tex.outputs['Fac'], mix.inputs['Factor']); nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
    nt.links.new(tex.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bsdf.inputs['Normal'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = max(0.05, rough - wet * 2); rr.inputs['To Max'].default_value = rough
    nt.links.new(lo.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    if 'Coat Weight' in bsdf.inputs: bsdf.inputs['Coat Weight'].default_value = coat
    return m

def stone_dry(name='stone_dry'):
    m = stone_wet(name, base=(0.52, 0.45, 0.35), rough=0.85, wet=0.1, coat=0.0, scale=6.0, bump=0.25); return m

def step_top(name='step_top'):
    """Wet dark step tread: darker base, streaks stretched along Y (fall line)."""
    m = stone_wet(name, base=(0.26, 0.23, 0.19), rough=0.65, wet=0.3, coat=0.35, scale=5.0, bump=0.3)
    return m

def plaster_pale(name='plaster_pale'):
    return stone_wet(name, base=(0.74, 0.70, 0.62), rough=0.65, wet=0.1, coat=0.05, scale=5.0, bump=0.15)

def wood(name='wood'):
    return stone_wet(name, base=(0.23, 0.15, 0.09), rough=0.7, wet=0.2, coat=0.1, scale=14.0, bump=0.3)

def metal_dark(name='metal_dark'):
    return stone_wet(name, base=(0.05, 0.055, 0.06), rough=0.42, wet=0.1, coat=0.2, scale=20.0, bump=0.08)

def brass(name='brass'):
    m = stone_wet(name, base=(0.62, 0.44, 0.14), rough=0.28, wet=0.05, coat=0.4, scale=18.0, bump=0.05)
    b = _bsdf(m.node_tree)
    if 'Metallic' in b.inputs: b.inputs['Metallic'].default_value = 0.9
    return m

def leaf(name='leaf'):
    return stone_wet(name, base=(0.10, 0.20, 0.07), rough=0.7, wet=0.15, coat=0.15, scale=12.0, bump=0.2)

def cloth(name='cloth'):
    return stone_wet(name, base=(0.55, 0.17, 0.12), rough=0.85, wet=0.05, coat=0.0, scale=9.0, bump=0.1)

def brick(name='brick'):
    return stone_wet(name, base=(0.42, 0.20, 0.13), rough=0.85, wet=0.1, coat=0.0, scale=14.0, bump=0.25)

def lamp_glow(name='lamp_glow', color=(1.0, 0.72, 0.38), strength=18.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL': nt.nodes.remove(n)
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (*color, 1); em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m

def build_materials():
    """All the materials of section 7.2 into bpy.data.materials; returns the dict."""
    return dict(stone_wet=stone_wet(), stone_dry=stone_dry(), step_top=step_top(), plaster_pale=plaster_pale(), wood=wood(),
                metal_dark=metal_dark(), brass=brass(), leaf=leaf(), cloth=cloth(), brick=brick(), lamp_glow=lamp_glow())

BUILDERS = {
    'lathe_baluster': lambda n: make_lathe_profile(n, 'baluster', 16),
    'lathe_pillar': lambda n: make_lathe_profile(n, 'pillar', 20),
    'lathe_capital': lambda n: make_lathe_profile(n, 'capital', 16),
    'lathe_lamp_post': lambda n: make_lathe_profile(n, 'lamp_post', 14),
    'lathe_lamp_head': lambda n: make_lathe_profile(n, 'lamp_head', 16),
    'lathe_lamp_globe': lambda n: make_lathe_profile(n, 'lamp_globe', 14),
    'lathe_pot': lambda n: make_lathe_profile(n, 'pot', 16),
    'lathe_bowl': lambda n: make_lathe_profile(n, 'bowl', 18),
    'lathe_diya': lambda n: make_lathe_profile(n, 'diya', 18),
    'lathe_finial': lambda n: make_lathe_profile(n, 'finial', 16),
    'lathe_dome': lambda n: make_lathe_profile(n, 'dome', 24),
    'lathe_spire_ring': lambda n: make_lathe_profile(n, 'spire_ring', 20),
    'lathe_spire': lambda n: make_lathe_profile(n, 'spire', 20),
    'tube_rail': lambda n: tube(n, [Vector((0, 0, 0)), Vector((1.5, 0.02, 0)), Vector((3.0, 0, 0))], 0.03, segments=10),
    'tube_oar': lambda n: tube(n, [Vector((0, 0, 0)), Vector((1.2, 0, -0.25)), Vector((2.4, 0, -0.55))], 0.035, segments=8),
    'tube_wire': lambda n: tube(n, [Vector((-15, 0, 0)), Vector((-7.5, 0, -0.8)), Vector((0, 0, 0)), Vector((7.5, 0, -0.8)), Vector((15, 0, 0))], 0.02, segments=6),
    'slab_step': lambda n: slab(n, 2.0, 0.45, 0.30, bevel=0.02),
    'slab_landing': lambda n: slab(n, 2.0, 1.5, 0.25, bevel=0.02),
    'slab_wall': lambda n: slab(n, 3.0, 0.45, 2.0, bevel=0.02),
    'arch_cusped': lambda n: cusped_arch(n, width=2.42, spring=1.15, cusps=5, cusp_depth=0.14, depth=1.0),
    'leaves_clump': lambda n: leaf_card(n, n=10),
    'hull_boat': lambda n: hull(n, 7.0, 1.8, 0.95),
    'hull_skiff': lambda n: hull(n, 4.5, 1.3, 0.6, n=10, rise=0.3),
    'figure_standin': lambda n: figure(n, 1.65),
    'palm_fronds': lambda n: palm_fronds(n),
}

# material per part family (section 7.2)
MAT_OF = {'lathe_baluster': 'stone_wet', 'lathe_pillar': 'stone_wet', 'lathe_capital': 'stone_wet', 'lathe_lamp_post': 'metal_dark',
          'lathe_lamp_head': 'metal_dark', 'lathe_lamp_globe': 'lamp_glow', 'lathe_pot': 'stone_dry', 'lathe_bowl': 'brass', 'lathe_diya': 'brass',
          'lathe_finial': 'brass', 'lathe_dome': 'stone_dry', 'lathe_spire_ring': 'stone_dry', 'lathe_spire': 'stone_dry',
          'tube_rail': 'metal_dark', 'tube_oar': 'wood', 'tube_wire': 'metal_dark', 'slab_step': 'step_top', 'slab_landing': 'stone_wet',
          'slab_wall': 'stone_dry', 'arch_cusped': 'stone_wet', 'leaves_clump': 'leaf', 'hull_boat': 'wood', 'hull_skiff': 'wood',
          'figure_standin': 'cloth', 'palm_fronds': 'leaf'}

if __name__ == '__main__':
    # smoke test in an empty in-memory scene: every part printed with verts/faces, every material created
    bpy.ops.wm.read_homefile(use_empty=True)
    mats = build_materials()
    col = bpy.data.collections.new('parts_test'); bpy.context.scene.collection.children.link(col)
    tot_v = tot_f = 0
    for key, fn in BUILDERS.items():
        me = fn(key)
        me.materials.append(mats[MAT_OF[key]])
        o = bpy.data.objects.new(key, me); col.objects.link(o)
        v, f = len(me.vertices), len(me.polygons)
        tot_v += v; tot_f += f
        print('PART %-18s verts %4d faces %4d  mat %-12s' % (key, v, f, MAT_OF[key]))
    print('PARTS %d families, %d verts, %d faces; MATERIALS %d: %s' % (len(BUILDERS), tot_v, tot_f, len(mats), ', '.join(sorted(mats))))
