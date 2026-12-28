"""Our own materials (28 Dec 2026): full PBR node trees built here, no claim fixtures, and the GN instance
materials fixed inside the groups. Each material carries base colour variation, roughness variation, a bump
chain, coat / sheen where the surface asks for it, and reads the masks we generated (terrain masks by attribute,
wood grain attributes where the Wood stage made them).

  own_ground   terrain: soil / bedrock strata / sand / wet channels (coat) / moss (sheen) / cracks, from the C6
               attributes terrain_bedrock, terrain_sediment, terrain_wetness, terrain_veg, terrain_joint
  own_rock     the debris instances: per-instance tone, voronoi rock face, moss flecks
  own_timber   posts, steps, decks: grain (anisotropic wave + noise), weathered grey, roughness 0.6-0.85
  own_daub     walls and gables: trowel noise, stains, vertical rain streaks, hairline cracks, grime low
  own_shingle  roof: rows 0.142 m vertical with a shadow step, staggered tabs 0.33 m, per-tab tone, grain
  own_stone    footings: voronoi blocks 0.30 m, mortar recess, per-stone tone, grain
  own_deck     boards 0.172 m with gaps and grain along the board; own_pine floors; own_door vertical boards
Run: PYTHONPATH=src .venv/bin/python scripts/own_materials.py [--render]
"""
import sys, math, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'


def hexlin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c] + [1.0]


class NB:
    """node builder: every helper returns an output socket"""
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()

    def node(self, t, **kw):
        n = self.nt.nodes.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    # --- inputs
    def coord(self, scale=(1, 1, 1), rot=(0, 0, 0)):
        tc = self.node('ShaderNodeTexCoord')
        mp = self.node('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = scale
        mp.inputs['Rotation'].default_value = rot
        self.link(tc.outputs['Object'], mp.inputs['Vector'])
        return mp.outputs['Vector']

    def attr(self, name):
        a = self.node('ShaderNodeAttribute')
        a.attribute_name = name
        return a.outputs['Fac']

    # --- textures
    def noise(self, vec, scale=1.0, detail=3.0, rough=0.5, distortion=0.0):
        n = self.node('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        self.link(vec, n.inputs['Vector'])
        return n.outputs['Fac']

    def voronoi(self, vec, scale=1.0, feature='F1', randomness=1.0):
        v = self.node('ShaderNodeTexVoronoi')
        v.feature = feature
        v.inputs['Scale'].default_value = scale
        v.inputs['Randomness'].default_value = randomness
        self.link(vec, v.inputs['Vector'])
        return v

    def wave(self, vec, scale=1.0, direction='Z', distortion=0.0, detail=2.0):
        w = self.node('ShaderNodeTexWave')
        w.wave_type = 'BANDS'
        w.bands_direction = direction
        w.inputs['Scale'].default_value = scale
        w.inputs['Distortion'].default_value = distortion
        w.inputs['Detail'].default_value = detail
        self.link(vec, w.inputs['Vector'])
        return w.outputs['Fac']

    # --- math / colour
    def m(self, op, a=None, b=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op)
        n.use_clamp = clamp
        for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
            if val is None:
                continue
            if isinstance(val, (int, float)):
                sock.default_value = val
            else:
                self.link(val, sock)
        return n.outputs[0]


    def ss(self, x, lo, hi):
        """smoothstep clamp of x between lo (0) and hi (1)"""
        n = self.node('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        if isinstance(x, (int, float)):
            n.inputs['Value'].default_value = x
        else:
            self.link(x, n.inputs['Value'])
        n.inputs['From Min'].default_value = lo
        n.inputs['From Max'].default_value = hi
        n.inputs['To Min'].default_value = 0.0
        n.inputs['To Max'].default_value = 1.0
        return n.outputs['Result']

    def ramp(self, fac, stops):
        r = self.node('ShaderNodeValToRGB')
        cr = r.color_ramp
        cr.elements[0].position, cr.elements[0].color = stops[0][0], hexlin(stops[0][1])
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], hexlin(stops[-1][1])
        for pos, col in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = hexlin(col)
        self.link(fac, r.inputs['Fac'])
        return r.outputs['Color']

    def mixc(self, fac, c1, c2, blend='MIX'):
        n = self.node('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        # Factor: 0; A RGBA: 6; B RGBA: 7 ; out RGBA: 2
        n.inputs[0].default_value = 0.0 if isinstance(fac, (int, float)) else 0.0
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = fac
        else:
            self.link(fac, n.inputs[0])
        for sock, c in ((n.inputs[6], c1), (n.inputs[7], c2)):
            if isinstance(c, str):
                sock.default_value = hexlin(c)
            elif isinstance(c, (list, tuple)):
                sock.default_value = c
            else:
                self.link(c, sock)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='FLOAT')
        if isinstance(fac, (int, float)):
            n.inputs[0].default_value = fac
        else:
            self.link(fac, n.inputs[0])
        for sock, v in ((n.inputs[2], a), (n.inputs[3], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                self.link(v, sock)
        return n.outputs[0]

    def bump(self, height, strength=0.6, distance=0.02, normal=None):
        b = self.node('ShaderNodeBump')
        b.inputs['Strength'].default_value = strength
        b.inputs['Distance'].default_value = distance
        self.link(height, b.inputs['Height'])
        if normal is not None:
            self.link(normal, b.inputs['Normal'])
        return b.outputs['Normal']

    def bsdf(self, col, rough, normal, metal=0.0, spec=0.5, coat=0.0, coat_rough=0.05, sheen=0.0, sheen_tint=None):
        p = self.node('ShaderNodeBsdfPrincipled')
        self.link(col, p.inputs['Base Color']) if not isinstance(col, str) else None
        if isinstance(col, str):
            p.inputs['Base Color'].default_value = hexlin(col)
        self.link(rough, p.inputs['Roughness']) if not isinstance(rough, float) else None
        if isinstance(rough, float):
            p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        p.inputs['Specular IOR Level'].default_value = spec if 'Specular IOR Level' in p.inputs else spec
        self.link(normal, p.inputs['Normal'])
        if coat > 0:
            p.inputs['Coat Weight'].default_value = coat
            p.inputs['Coat Roughness'].default_value = coat_rough
        if sheen > 0:
            p.inputs['Sheen Weight'].default_value = sheen
        out = self.node('ShaderNodeOutputMaterial')
        self.link(p.outputs[0], out.inputs['Surface'])
        return p


def new_mat(name):
    import bpy
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def own_ground():
    """the terrain: five materials in one shader from the C6 attributes, each with its own roughness and bump"""
    m = new_mat('own_ground'); b = NB(m)
    P = b.coord()
    # soil base
    macro = b.noise(P, 0.08, 3, 0.55)
    fine = b.noise(P, 2.2, 4, 0.6)
    col = b.ramp(macro, [(0.35, '#3e3327'), (0.5, '#5e4d38'), (0.68, '#77624a')])
    col = b.mixc(b.m('MULTIPLY', b.m('SUBTRACT', fine, 0.5), 0.5, True), col, '#8a7a60')
    rough = b.mixf(fine, 0.88, 0.96)
    h = b.m('ADD', b.m('MULTIPLY', b.noise(P, 6.0, 5, 0.7), 0.6), b.m('MULTIPLY', b.noise(P, 26.0, 3, 0.5), 0.25))
    # bedrock (terrain_bedrock): strata bands + rock noise
    mb = b.ss(b.attr('terrain_bedrock'), 0.25, 0.55)
    strata = b.wave(b.coord((1, 1, 2.4)), 1.6, 'Z', 1.5, 3.0)
    rockc = b.ramp(strata, [(0.25, '#4b463f'), (0.6, '#736c60'), (0.85, '#8a8375')])
    col = b.mixc(mb, col, rockc)
    rough = b.mixf(mb, rough, b.mixf(strata, 0.62, 0.82))
    h = b.mixf(mb, h, b.m('ADD', b.m('MULTIPLY', strata, 3.0), b.m('MULTIPLY', fine, 0.6)))
    # sand (terrain_sediment): ripples
    ms = b.ss(b.attr('terrain_sediment'), 0.2, 0.5)
    ripple = b.wave(b.coord((1, 1, 1)), 14.0, 'Y', 2.0, 2.0)
    sandc = b.ramp(b.noise(P, 0.6, 3, 0.6), [(0.3, '#8d7c62'), (0.7, '#b3a183')])
    sandc = b.mixc(b.m('MULTIPLY', ripple, 0.3), sandc, '#6d5f4a')
    col = b.mixc(ms, col, sandc)
    rough = b.mixf(ms, rough, 0.9)
    h = b.mixf(ms, h, b.m('MULTIPLY', ripple, 1.4))
    # wet channels (terrain_wetness): dark, rough 0.08, coat 0.7
    mw = b.ss(b.m('MULTIPLY', b.attr('terrain_wetness'), 4.0), 0.3, 0.8)   # the attribute tops out at 0.26: gain 4
    wetc = b.mixc(b.attr('terrain_wetness'), '#2a241d', '#3a3025')
    col = b.mixc(mw, col, wetc)
    rough = b.mixf(mw, rough, 0.08)
    # moss (terrain_veg): green, matte, fuzzy
    # no terrain_veg on this mesh (the rebuild predates it): moss where the ground is gentle and sedimented
    vegsrc = b.m('MULTIPLY', b.ss(b.attr('terrain_sediment'), 0.3, 0.6), b.m('SUBTRACT', 1.0, b.ss(b.attr('terrain_slope'), 0.04, 0.16), True))
    mv = b.ss(vegsrc, 0.4, 0.8)
    mossc = b.ramp(b.noise(P, 5.0, 5, 0.7), [(0.3, '#38451f'), (0.55, '#4e5f2b'), (0.8, '#6a7d3c')])
    col = b.mixc(mv, col, mossc)
    rough = b.mixf(mv, rough, 0.95)
    h = b.mixf(mv, h, b.m('MULTIPLY', b.noise(P, 40.0, 4, 0.6), 1.2))
    # cracks (terrain_joint + a fine voronoi edge net)
    vedge = b.voronoi(P, 2.6, 'DISTANCE_TO_EDGE')
    crackgate = b.ss(b.noise(P, 0.9, 3, 0.6), 0.45, 0.7)
    cracks = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.035, vedge.outputs['Distance']), 0.0, 0.012), crackgate)
    mj = b.m('MAXIMUM', b.m('MULTIPLY', b.ss(b.attr('terrain_joint'), 0.6, 0.9), 0.8), b.m('MULTIPLY', cracks, 0.55))
    col = b.mixc(mj, col, '#14110e')
    rough = b.mixf(mj, rough, 0.98)
    h = b.mixf(mj, h, b.m('SUBTRACT', 0.0, b.m('MULTIPLY', mj, 2.0)))
    nrm = b.bump(h, 1.0, 0.06)
    p = b.bsdf(col, rough, nrm, coat=0.0, sheen=0.0)
    # coat/specular driven through masks: coat weight = wet mask * 0.75; sheen weight = veg * 0.4
    b.link(b.m('MULTIPLY', mw, 0.8), p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value = 0.04
    b.link(b.m('MULTIPLY', mv, 0.5), p.inputs['Sheen Weight'])
    m.diffuse_color = (*hexlin('#5a4d3c')[:3], 1.0)
    return m


def own_rock():
    m = new_mat('own_rock'); b = NB(m)
    P = b.coord()
    oi = b.node('ShaderNodeObjectInfo')
    rnd = oi.outputs['Random']
    n1 = b.noise(P, 9.0, 5, 0.65)
    v = b.voronoi(P, 22.0, 'F1')
    tone = b.ramp(b.m('ADD', b.m('MULTIPLY', rnd, 0.6), b.m('MULTIPLY', n1, 0.4)), [(0.2, '#4e4841'), (0.55, '#7d7568'), (0.85, '#9a9182')])
    moss = b.ss(b.noise(P, 5.0, 4, 0.6), 0.62, 0.85)
    tone = b.mixc(b.m('MULTIPLY', moss, 0.6), tone, '#4a5a2c')
    rough = b.mixf(n1, 0.62, 0.9)
    h = b.m('ADD', b.m('MULTIPLY', v.outputs['Distance'], 1.5), b.m('MULTIPLY', b.noise(P, 40.0, 4, 0.6), 0.4))
    nrm = b.bump(h, 0.8, 0.02)
    b.bsdf(tone, rough, nrm)
    return m


def grain_common(b, P, along, scale_long=0.15, tone_dark='#3b3026', tone_mid='#6d543a', tone_light='#8f7050'):
    """anisotropic grain: bands across the member, stretched long along `along` ('X'|'Y'|'Z')"""
    w = b.wave(P, 2.2, along, 2.5, 4.0)
    n = b.noise(b.coord((6, 6, 6)), 1.0, 4, 0.6)
    g = b.m('ADD', b.m('MULTIPLY', w, 0.7), b.m('MULTIPLY', n, 0.3))
    col = b.ramp(g, [(0.2, tone_dark), (0.55, tone_mid), (0.85, tone_light)])
    return g, col


def own_timber():
    m = new_mat('own_timber'); b = NB(m)
    P = b.coord((1.0, 1.0, 0.22))            # stretch along z: grain runs the member
    w = b.wave(P, 2.0, 'X', 3.0, 4.0)
    n = b.noise(b.coord((3, 3, 0.6)), 1.0, 5, 0.6)
    g = b.m('ADD', b.m('MULTIPLY', w, 0.65), b.m('MULTIPLY', n, 0.35))
    col = b.ramp(g, [(0.2, '#3a2f24'), (0.5, '#6b5238'), (0.8, '#93704c')])
    weather = b.ss(b.noise(b.coord((0.8, 0.8, 0.3)), 1.0, 3, 0.55), 0.5, 0.75)
    col = b.mixc(b.m('MULTIPLY', weather, 0.7), col, b.ramp(g, [(0.3, '#7a7468'), (0.7, '#a59c8b')]))
    rough = b.mixf(weather, b.mixf(g, 0.58, 0.82), 0.88)
    h = b.m('ADD', b.m('MULTIPLY', w, 1.6), b.m('MULTIPLY', b.noise(b.coord((30, 30, 8)), 1.0, 3, 0.6), 0.35))
    nrm = b.bump(h, 0.9, 0.015)
    b.bsdf(col, rough, nrm)
    return m


def own_daub():
    m = new_mat('own_daub'); b = NB(m)
    P = b.coord()
    tc = b.node('ShaderNodeTexCoord')
    sep = b.node('ShaderNodeSeparateXYZ'); b.link(tc.outputs['Object'], sep.inputs[0])
    trowel = b.noise(P, 4.0, 5, 0.62, 0.6)
    col = b.ramp(trowel, [(0.3, '#8b8074'), (0.55, '#aa9e8e'), (0.8, '#c0b4a1')])
    # stains: big soft damp patches
    stain = b.ss(b.noise(P, 0.35, 3, 0.55), 0.55, 0.75)
    col = b.mixc(b.m('MULTIPLY', stain, 0.55), col, '#6e665b')
    # rain streaks: vertical stretched noise
    st = b.noise(b.coord((3.0, 3.0, 0.25)), 1.0, 3, 0.6)
    streaks = b.ss(st, 0.6, 0.8)
    col = b.mixc(b.m('MULTIPLY', streaks, 0.45), col, '#574f45')
    # grime low: object z 0..1.2 m
    low = b.m('SUBTRACT', 1.0, b.m('DIVIDE', b.m('ADD', sep.outputs[2], 0.6), 1.4), True)
    col = b.mixc(b.m('MULTIPLY', low, 0.6), col, '#4c463c')
    # hairline cracks (voronoi edges, sparse by a noise gate)
    ved = b.voronoi(P, 0.9, 'DISTANCE_TO_EDGE').outputs['Distance']
    cracks = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.035, ved), 0.0, 0.01), b.ss(b.noise(P, 1.3, 3, 0.5), 0.45, 0.6))
    col = b.mixc(cracks, col, '#4a433a')
    rough = b.mixf(trowel, 0.82, 0.95)
    rough = b.mixf(stain, rough, 0.75)
    h = b.m('ADD', b.m('MULTIPLY', trowel, 1.0), b.m('MULTIPLY', b.noise(P, 35.0, 4, 0.6), 0.3))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', cracks, 3.0))
    nrm = b.bump(h, 0.7, 0.025)
    b.bsdf(col, rough, nrm)
    return m


def own_shingle():
    """rows 0.142 m vertical (z), tabs 0.33 m staggered 0.165 per row: tab tone, joint lines, course shadow step, grain"""
    m = new_mat('own_shingle'); b = NB(m)
    tc = b.node('ShaderNodeTexCoord')
    sep = b.node('ShaderNodeSeparateXYZ'); b.link(tc.outputs['Object'], sep.inputs[0])
    x, z = sep.outputs[0], sep.outputs[2]
    row = b.m('DIVIDE', z, 0.142)
    rowi = b.m('FLOOR', row)
    rowf = b.m('FRACT', row)
    u = b.m('DIVIDE', b.m('ADD', x, b.m('MULTIPLY', rowi, 0.165)), 0.33)
    ui = b.m('FLOOR', u)
    uf = b.m('FRACT', u)
    # per-tab and per-row random tone
    wn1 = b.node('ShaderNodeTexWhiteNoise', noise_dimensions='2D')
    b.link(u, wn1.inputs['Vector']) if False else None
    comb = b.node('ShaderNodeCombineXYZ')
    b.link(ui, comb.inputs[0]); b.link(rowi, comb.inputs[1])
    b.link(comb.outputs[0], wn1.inputs['Vector'])
    tabr = wn1.outputs['Value']
    tone = b.ramp(tabr, [(0.2, '#665d4e'), (0.5, '#7f7663'), (0.8, '#978b74')])
    grain = b.noise(b.coord((18.0, 18.0, 1.2)), 1.0, 4, 0.6)
    tone = b.mixc(b.m('MULTIPLY', grain, 0.45), tone, '#3c362c')
    # joint lines: horizontal seam at row bottom (rowf < 0.07), vertical joint between tabs (uf < 0.03)
    seam = b.ss(rowf, 0.02, 0.08)
    joint = b.ss(uf, 0.01, 0.035)
    lines = b.m('MULTIPLY', b.m('SUBTRACT', 1.0, seam, True), b.m('SUBTRACT', 1.0, joint, True))
    col = b.mixc(lines, tone, '#191511')
    rough = b.mixf(tabr, 0.78, 0.94)
    rough = b.mixf(lines, rough, 0.95)
    # bump: the course step (each row rides over the one below: height grows up the row) + lines + grain
    step = b.m('MULTIPLY', rowf, 2.2)
    h = b.m('ADD', step, b.m('MULTIPLY', grain, 0.5))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', b.m('SUBTRACT', 1.0, lines, True), 1.6))
    nrm = b.bump(h, 1.0, 0.02)
    b.bsdf(col, rough, nrm)
    return m


def own_stone():
    m = new_mat('own_stone'); b = NB(m)
    P = b.coord()
    v = b.voronoi(P, 3.3, 'F1')
    tone = b.ramp(v.outputs['Color'] if 'Color' in v.outputs else v.outputs['Color'], [(0.1, '#5e594f'), (0.5, '#7c7669'), (0.9, '#98917f')]) if False else None
    vcol = v.outputs['Color']
    # use the voronoi colour's luminance as the per-stone tone
    sep = b.node('ShaderNodeSeparateRGB') if 'ShaderNodeSeparateRGB' in dir(__import__('bpy').types) else None
    tone = b.ramp(vcol, [(0.1, '#585349'), (0.5, '#7b7568'), (0.9, '#9a9280')]) if True else None
    ed = b.voronoi(P, 3.3, 'DISTANCE_TO_EDGE').outputs['Distance']
    mortar = b.ss(b.m('SUBTRACT', 0.045, ed), 0.0, 0.02)
    n = b.noise(P, 14.0, 5, 0.65)
    tone = b.mixc(b.m('MULTIPLY', n, 0.35), tone, '#4a463e')
    col = b.mixc(mortar, tone, '#3d3932')
    moss = b.ss(b.noise(P, 2.5, 4, 0.6), 0.62, 0.8)
    col = b.mixc(b.m('MULTIPLY', moss, 0.5), col, '#465428')
    rough = b.mixf(mortar, b.mixf(n, 0.68, 0.86), 0.95)
    dome = b.m('SUBTRACT', 1.0, ed, True)
    h = b.m('ADD', b.m('MULTIPLY', b.m('MULTIPLY', dome, b.m('SUBTRACT', 1.0, mortar, True)), 2.5), b.m('MULTIPLY', b.noise(P, 40.0, 4, 0.6), 0.5))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', mortar, 2.2))
    nrm = b.bump(h, 1.0, 0.03)
    b.bsdf(col, rough, nrm)
    return m


def own_boards(name, board_w, along, tone_dark, tone_mid, tone_light, rough0=0.72):
    """planks: boards of width board_w across `along` ('X' or 'Y'), gaps, grain along the board"""
    m = new_mat(name); b = NB(m)
    tc = b.node('ShaderNodeTexCoord')
    sep = b.node('ShaderNodeSeparateXYZ'); b.link(tc.outputs['Object'], sep.inputs[0])
    across = sep.outputs[0] if along == 'Y' else sep.outputs[1]     # boards advance along y: board = floor(y/w)
    bi = b.m('FLOOR', b.m('DIVIDE', across, board_w))
    bf = b.m('FRACT', b.m('DIVIDE', across, board_w))
    comb = b.node('ShaderNodeCombineXYZ'); b.link(bi, comb.inputs[0])
    wn = b.node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); b.link(comb.outputs[0], wn.inputs['Vector'])
    tone = b.ramp(wn.outputs['Value'], [(0.15, tone_dark), (0.5, tone_mid), (0.85, tone_light)])
    gco = b.coord((0.35, 0.35, 0.35)) if along == 'Y' else b.coord((0.35, 0.35, 0.35))
    P2 = b.coord((0.5, 2.2, 0.5)) if along == 'Y' else b.coord((2.2, 0.5, 0.5))
    w = b.wave(P2, 2.4, 'X' if along == 'Y' else 'Y', 2.5, 4.0)
    n = b.noise(b.coord((2, 2, 2)), 1.5, 4, 0.6)
    gg = b.m('ADD', b.m('MULTIPLY', w, 0.6), b.m('MULTIPLY', n, 0.4))
    tone = b.mixc(b.m('MULTIPLY', gg, 0.4), tone, '#30261c')
    gap = b.ss(bf, 0.015, 0.045)
    col = b.mixc(gap, tone, '#14110d')
    rough = b.mixf(wn.outputs['Value'], rough0 - 0.08, rough0 + 0.15)
    rough = b.mixf(gap, rough, 0.95)
    h = b.m('ADD', b.m('MULTIPLY', gg, 1.2), b.m('MULTIPLY', bf, 0.8))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', b.m('SUBTRACT', 1.0, gap, True), 2.2))
    nrm = b.bump(h, 0.9, 0.015)
    b.bsdf(col, rough, nrm)
    return m


def build_all():
    import bpy
    mats = dict(ground=own_ground(), rock=own_rock(), timber=own_timber(), daub=own_daub(), shingle=own_shingle(),
                stone=own_stone(),
                deck=own_boards('own_deck', 0.172, 'Y', '#7a6c54', '#9a8a6e', '#b3a385'),
                pine=own_boards('own_pine', 0.16, 'Y', '#6b5438', '#8a6f4a', '#a5835a'),
                door=own_boards('own_door', 0.15, 'X', '#3e2f20', '#5a452e', '#73593a'))
    for k, m in mats.items():
        m.use_fake_user = True
    return mats


def put(o, m):
    if o is None or m is None:
        return
    if o.data.materials:
        while len(o.data.materials) > 1:
            o.data.materials.pop()
        o.data.materials[0] = m
    else:
        o.data.materials.append(m)


def group_output_set_material(mod, mat):
    """insert Set Material just before the group output (for the objects whose GN group makes the render geometry)"""
    import bpy
    g = mod.node_group
    nt = g
    out = next((n for n in nt.nodes if n.bl_idname == 'NodeGroupOutput'), None)
    if out is None:
        return False
    sock = next((i for i in out.inputs if i.type == 'GEOMETRY' and i.is_linked), None)
    if sock is None:
        return False
    src = sock.links[0].from_socket
    # already a SetMaterial with the same material?
    if src.node.bl_idname == 'GeometryNodeSetMaterial' and src.node.inputs['Material'].default_value == mat:
        return True
    sm = nt.nodes.new('GeometryNodeSetMaterial')
    sm.inputs['Material'].default_value = mat
    nt.links.new(src, sm.inputs['Geometry'])
    nt.links.new(sm.outputs['Geometry'], sock)
    return True


def fix_instance_groups(room, mats):
    """the geometry nodes that make instances carry their prototype's material = NONE: the terrain's debris and the
    shingle tile groups get a Set Material on the prototype path; the plank/window/door groups like their outputs"""
    import bpy
    done = {}
    for o in room.objects:
        if o.type != 'MESH':
            continue
        n = o.name
        want = None
        if 'terrain' in n:
            want = mats['rock']
        elif n.startswith('P_shingle'):
            want = mats['shingle']
        elif n.startswith('P_plank_porch_deck') or n.startswith('P_plank_side_deck'):
            want = mats['deck']
        elif n.startswith('P_plank_floor'):
            want = mats['pine']
        elif n.startswith('P_door'):
            want = mats['door']
        elif n.startswith('P_window'):
            want = mats['timber']
        if not want:
            continue
        for mod in o.modifiers:
            if mod.type != 'NODES' or not mod.node_group:
                continue
            g = mod.node_group.name
            if n.startswith('P_shingle') or 'terrain' in n:
                # instances: set material on the Instance input of every Instance on Points node
                cnt = 0
                for nd in list(mod.node_group.nodes):
                    if nd.bl_idname == 'GeometryNodeInstanceOnPoints':
                        inp = nd.inputs['Instance']
                        if inp.is_linked:
                            s = inp.links[0].from_socket
                            if s.node.bl_idname == 'GeometryNodeSetMaterial' and s.node.inputs['Material'].default_value == want:
                                continue
                            sm = mod.node_group.nodes.new('GeometryNodeSetMaterial')
                            sm.inputs['Material'].default_value = want
                            mod.node_group.links.new(s, sm.inputs['Geometry'])
                            mod.node_group.links.new(sm.outputs['Geometry'], inp)
                            cnt += 1
                done.setdefault(g, 0)
                done[g] += cnt
            else:
                ok = group_output_set_material(mod, want)
                done[g] = done.get(g, 0) + int(ok)
    return done


def main():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v6.blend'))
    room = bpy.data.scenes['Room']
    mats = build_all()
    print('built', list(mats))
    # object materials (data slot + the modifier-level Set Material for the render geometry)
    fam = (('P_shingle', 'shingle'), ('P_ridge', 'timber'), ('P_plank_porch_deck', 'deck'), ('P_plank_side_deck', 'deck'),
           ('P_plank_floor', 'pine'), ('P_door', 'door'), ('P_window', 'timber'), ('footing', 'stone'), ('long_base', 'stone'),
           ('long_wall', 'daub'), ('tall_wall', 'daub'), ('long_roof_gable', 'daub'), ('tall_roof_gable', 'daub'),
           ('long_roof', 'shingle'), ('tall_roof', 'shingle'), ('post', 'timber'), ('steps', 'timber'), ('porch_deck', 'timber'),
           ('side_deck', 'timber'), ('floor_', 'deck'), ('ground', 'daub'), ('side_footing', 'stone'))
    for o in room.objects:
        if o.type != 'MESH':
            continue
        if 'terrain' in o.name:
            put(o, mats['ground']); continue
        for pref, k in fam:
            if o.name.startswith(pref):
                put(o, mats[k]); break
    for o in room.objects:
        if o.type == 'LIGHT':
            if o.name == 'lab_sun': o.data.energy = 2.4
            elif o.name == 'lab_fill': o.data.energy = 90.0
    room.view_settings.exposure = -0.6
    try:
        room.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.32
    except Exception as e:
        print('world', e)
    done = fix_instance_groups(room, mats)
    print('groups fixed', done)
    print('materials', [m.name for m in bpy.data.materials if m.name.startswith('own_')])
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v7.blend'), compress=True)
    print('saved', LAB / 'materials_v7.blend')
    if '--render' in sys.argv:
        sc = room; bpy.context.window.scene = sc
        sc.frame_set(60)
        sc.render.filepath = str(LAB / 'renders' / 'own_v7_room.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); print('render', round(time.time() - t0, 1), 's')


if __name__ == '__main__':
    main()
