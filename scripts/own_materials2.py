"""Our materials v8 (28 Dec 2026): layered PBR per the Sanctus doctrine + the owner's list.
Fixes this pass: the 60 m 'ground' pad (intersected the terrain, black patches) hidden; roof control blocks hidden;
shingles read world position/per-instance tone; woods get per-part direction and species (posts/door vertical, deck/floor/ridge
along the board, windows warm); three metric scales + dirt rising by height + AO grime + Bevel edge wear + bump chains with real
distances; ground: puddles, stronger normals, more moss greens, patches; stone softer cells, damp, moss.
Run: PYTHONPATH=src .venv/bin/python scripts/own_materials2.py [--render]"""
import sys, pathlib, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
LAB = ROOT / 'out' / 'room' / 'lab'
from own_materials import NB, hexlin, new_mat        # noqa: E402


class NB2(NB):
    def wpos(self):
        g = self.node('ShaderNodeNewGeometry')
        return g.outputs['Position']

    def bevel(self, radius=0.02, samples=4):
        b = self.node('ShaderNodeBevel')
        b.inputs['Radius'].default_value = radius
        b.samples = samples
        return b.outputs['Normal']

    def ao(self, dist=0.5):
        a = self.node('ShaderNodeAmbientOcclusion')
        a.samples = 4
        a.inputs['Distance'].default_value = dist
        return a.outputs['AO']

    def sep(self, vec):
        s = self.node('ShaderNodeSeparateXYZ'); self.link(vec, s.inputs[0])
        return s.outputs[0], s.outputs[1], s.outputs[2]

    def comb(self, x=None, y=None, z=None):
        c = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                c.inputs[i].default_value = v
            elif v is not None:
                self.link(v, c.inputs[i])
        return c.outputs[0]

    def edge_wear(self, radius, sof=0.55, rvar=0.0, pos=None):
        """edge mask 0..1 from the bevel normal against the true normal (optionally noise-roughened)"""
        geo = self.node('ShaderNodeNewGeometry')
        d = self.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
        self.link(self.bevel(radius), d.inputs[0]); self.link(geo.outputs['Normal'], d.inputs[1])
        e = self.m('SUBTRACT', 1.0, d.outputs['Value'])
        if rvar and pos is not None:
            n = self.noise(pos, 1.0 / max(rvar, 1e-3), 3, 0.6)
            e = self.m('MULTIPLY', e, self.m('ADD', 0.6, self.m('MULTIPLY', n, 0.8)))
        return self.m('DIVIDE', e, sof, True)


def ground8(puddles=()):
    m = new_mat('own_ground'); b = NB2(m)
    P = b.wpos()
    macro = b.noise(P, 0.06, 4, 0.58)
    mid = b.noise(P, 0.45, 4, 0.6)
    fine = b.noise(P, 3.0, 5, 0.65)
    col = b.ramp(b.m('ADD', b.m('MULTIPLY', macro, 0.65), b.m('MULTIPLY', mid, 0.35)), [(0.32, '#3d3226'), (0.5, '#5d4b36'), (0.68, '#7a6449'), (0.84, '#8d7757')])
    col = b.mixc(b.m('MULTIPLY', fine, 0.35), col, '#8c7f66')
    rough = b.mixf(fine, 0.86, 0.96)
    h = b.m('ADD', b.m('MULTIPLY', b.noise(P, 8.0, 5, 0.65), 0.9), b.m('MULTIPLY', b.noise(P, 30.0, 4, 0.6), 0.35))
    mb = b.ss(b.attr('terrain_bedrock'), 0.22, 0.62)
    # bedding: deposited flat, then folded/tilted and cut: warp the coordinates by noise, dip the layering, no perfect rings
    nw = b.node('ShaderNodeTexNoise'); nw.inputs['Scale'].default_value = 0.22; nw.inputs['Detail'].default_value = 3.0
    b.link(P, nw.inputs['Vector'])
    wv = b.node('ShaderNodeVectorMath', operation='SUBTRACT'); b.link(nw.outputs['Color'], wv.inputs[0]); wv.inputs[1].default_value = (0.5, 0.5, 0.5)
    wv2 = b.node('ShaderNodeVectorMath', operation='MULTIPLY'); b.link(wv.outputs[0], wv2.inputs[0]); wv2.inputs[1].default_value = (6.0, 6.0, 9.0)
    wp = b.node('ShaderNodeVectorMath', operation='ADD'); b.link(P, wp.inputs[0]); b.link(wv2.outputs[0], wp.inputs[1])
    px_, py_, pz_ = b.sep(wp.outputs[0])
    ztilt = b.m('ADD', pz_, b.m('MULTIPLY', px_, 0.35))
    ph = b.m('MULTIPLY', b.noise(P, 0.12, 2, 0.5), 4.0)
    strata = b.wave(b.comb(None, None, b.m('ADD', b.m('MULTIPLY', ztilt, 2.2), ph)), 1.3, 'Z', 0.4, 3.0)
    rockc = b.ramp(strata, [(0.22, '#46413a'), (0.55, '#6c655a'), (0.85, '#8b8374')])
    col = b.mixc(mb, col, rockc); rough = b.mixf(mb, rough, b.mixf(strata, 0.6, 0.84))
    h = b.mixf(mb, h, b.m('ADD', b.m('MULTIPLY', strata, 4.0), b.m('MULTIPLY', fine, 0.7)))
    ms = b.ss(b.attr('terrain_sediment'), 0.20, 0.62)
    ripple = b.wave(wp.outputs[0], 12.0, 'Y', 0.8, 2.0)
    sandc = b.ramp(b.noise(P, 0.7, 3, 0.6), [(0.3, '#8a795f'), (0.7, '#b5a383')])
    col = b.mixc(ms, col, b.mixc(b.m('MULTIPLY', ripple, 0.3), sandc, '#6b5d48')); rough = b.mixf(ms, rough, 0.9)
    h = b.mixf(ms, h, b.m('MULTIPLY', ripple, 1.8))
    # wet channels (attribute tops at 0.26: gain 4)
    mw = b.ss(b.m('MULTIPLY', b.attr('terrain_wetness'), 4.0), 0.28, 0.75)
    col = b.mixc(mw, col, b.mixc(b.attr('terrain_wetness'), '#231e18', '#3a3026')); rough = b.mixf(mw, rough, 0.08)
    h = b.mixf(mw, h, 0.2)
    # puddles: flat spots (low slope) where a large noise says so; mirror-smooth water film with coat
    slope = b.attr('terrain_slope')
    flat = b.m('SUBTRACT', 1.0, b.ss(slope, 0.015, 0.055), True)
    pn = b.noise(P, 0.16, 3, 0.55)
    puddle = b.m('MULTIPLY', flat, b.ss(pn, 0.52, 0.6))
    col = b.mixc(puddle, col, '#191612')
    rough = b.mixf(puddle, rough, 0.03)
    h = b.mixf(puddle, h, 0.0)
    # moss: greens with straw and dark tones from sediment and gentle slope
    vegsrc = b.m('MULTIPLY', b.ss(b.attr('terrain_sediment'), 0.28, 0.58), b.m('SUBTRACT', 1.0, b.ss(slope, 0.05, 0.17), True))
    mv = b.ss(vegsrc, 0.38, 0.8)
    gn = b.noise(P, 6.0, 5, 0.7)
    mossc = b.ramp(gn, [(0.22, '#263217'), (0.42, '#3c4e21'), (0.6, '#59692f'), (0.76, '#7c8442'), (0.9, '#9a8f55')])
    col = b.mixc(mv, col, mossc); rough = b.mixf(mv, rough, 0.94)
    h = b.mixf(mv, h, b.m('MULTIPLY', b.noise(P, 42.0, 4, 0.65), 1.4))
    # cracks: voronoi edge net gated by noise + the joint mask, recessed hard
    vedge = b.voronoi(P, 2.4, 'DISTANCE_TO_EDGE')
    cg = b.ss(b.noise(P, 0.8, 3, 0.6), 0.42, 0.68)
    cracks = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.04, vedge.outputs['Distance']), 0.0, 0.014), cg)
    mj = b.m('MAXIMUM', b.m('MULTIPLY', b.ss(b.attr('terrain_joint'), 0.58, 0.9), 0.85), b.m('MULTIPLY', cracks, 0.6))
    col = b.mixc(mj, col, '#120f0c'); rough = b.mixf(mj, rough, 0.98)
    h = b.mixf(mj, h, b.m('SUBTRACT', 0.0, b.m('MULTIPLY', mj, 3.0)))
    # damp fringe around the puddle bodies (their centres and radii come from the terrain's own low spots)
    if puddles:
        g = b.node('ShaderNodeNewGeometry')
        damp = None
        for (cx, cy, r) in puddles:
            sv = b.node('ShaderNodeVectorMath', operation='SUBTRACT'); b.link(g.outputs['Position'], sv.inputs[0]); sv.inputs[1].default_value = (cx, cy, 0.0)
            ln = b.node('ShaderNodeVectorMath', operation='LENGTH'); b.link(sv.outputs[0], ln.inputs[0])
            d = b.ss(ln.outputs['Value'], r * 0.85, r + 0.55)
            inv = b.m('SUBTRACT', 1.0, d, True)
            damp = inv if damp is None else b.m('MAXIMUM', damp, inv)
        col = b.mixc(b.m('MULTIPLY', damp, 0.75), col, '#1e1a15')
        rough = b.mixf(damp, rough, 0.22)
        h = b.mixf(damp, h, 0.2)
    nrm = b.bump(h, 1.0, 0.09)
    p = b.bsdf(col, rough, nrm)
    b.link(b.m('MAXIMUM', b.m('MULTIPLY', mw, 0.85), b.m('MULTIPLY', puddle, 1.0)), p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value = 0.03
    b.link(b.m('MULTIPLY', mv, 0.5), p.inputs['Sheen Weight'])
    return m


def rock8():
    m = new_mat('own_rock'); b = NB2(m)
    P = b.wpos()
    oi = b.node('ShaderNodeObjectInfo'); rnd = oi.outputs['Random']
    n1 = b.noise(P, 11.0, 5, 0.65)
    v = b.voronoi(P, 26.0, 'F1')
    tone = b.ramp(b.m('ADD', b.m('MULTIPLY', rnd, 0.55), b.m('MULTIPLY', n1, 0.45)), [(0.15, '#3f3a34'), (0.45, '#6c6559'), (0.72, '#8f8778'), (0.92, '#a39a88')])
    moss = b.m('MULTIPLY', b.ss(b.noise(P, 6.0, 4, 0.6), 0.55, 0.8), rnd)
    tone = b.mixc(b.m('MULTIPLY', moss, 0.7), tone, b.ramp(b.noise(P, 20.0, 3, 0.6), [(0.3, '#36421f'), (0.7, '#66743a')]))
    rough = b.mixf(n1, 0.6, 0.92)
    h = b.m('ADD', b.m('MULTIPLY', v.outputs['Distance'], 1.6), b.m('MULTIPLY', b.noise(P, 45.0, 4, 0.6), 0.5))
    nrm = b.bump(h, 0.9, 0.03)
    b.bsdf(tone, rough, nrm)
    return m


def wood8(name, along, dark, mid, light, grey=0.55, grey_a='#8c887e', grey_b='#b6b0a2', rough0=0.62, dirt=0.5):
    """grain along `along` (X/Y/Z); weathered grey patches; dirt rising from the ground; edge wear; bump grain"""
    m = new_mat(name); b = NB2(m)
    P = b.wpos()
    x, y, z = b.sep(P)
    # anisotropic coordinates: 1 along the grain is rare (features stretch): scale by 0.12 along, 4 across
    sc = {'X': (0.12, 4.0, 4.0), 'Y': (4.0, 0.12, 4.0), 'Z': (4.0, 4.0, 0.12)}[along]
    G = b.node('ShaderNodeMapping'); G.inputs['Scale'].default_value = sc
    b.link(P, G.inputs['Vector'])
    w = b.wave(G.outputs[0], 1.1, 'X' if along != 'X' else 'Y', 2.5, 4.0)
    n = b.noise(G.outputs[0], 1.6, 5, 0.62)
    g = b.m('ADD', b.m('MULTIPLY', w, 0.6), b.m('MULTIPLY', n, 0.4))
    col = b.ramp(g, [(0.18, dark), (0.5, mid), (0.82, light)])
    # stained blotches + scratch-like fine noise
    blot = b.noise(b.comb(b.m('MULTIPLY', x, 3.0), b.m('MULTIPLY', y, 3.0), b.m('MULTIPLY', z, 0.4)), 1.0, 3, 0.55)
    col = b.mixc(b.m('MULTIPLY', b.ss(blot, 0.55, 0.75), 0.5), col, dark)
    # weathered silvering
    wx = b.noise(P, 1.6, 4, 0.55)
    gw = b.m('MULTIPLY', b.ss(wx, 0.5, 0.72), grey)
    gcol = b.ramp(g, [(0.2, grey_a), (0.8, grey_b)])
    col = b.mixc(gw, col, gcol)
    rough = b.mixf(gw, b.mixf(g, rough0 - 0.1, rough0 + 0.22), 0.88)
    # dirt rising from the ground: z below 0.7 m
    low = b.m('SUBTRACT', 1.0, b.ss(z, 0.0, 0.75), True)
    dn = b.noise(P, 3.0, 4, 0.6)
    dm = b.m('MULTIPLY', b.m('MULTIPLY', low, b.m('ADD', 0.55, b.m('MULTIPLY', dn, 0.45))), dirt)
    col = b.mixc(dm, col, '#3a352c')
    rough = b.mixf(dm, rough, 0.92)
    # edge wear: raw lighter wood on the bevels
    ew = b.edge_wear(0.018, 0.5)
    col = b.mixc(b.m('MULTIPLY', ew, 0.65), col, light)
    # bump chain: grain 4 mm + fibre 1 mm + cracks in the grain (wave gate)
    crk = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.05, b.ss(w, 0.0, 0.12)), 0.0, 0.03), b.ss(wx, 0.45, 0.62))
    h = b.m('ADD', b.m('MULTIPLY', g, 2.2), b.m('MULTIPLY', b.noise(G.outputs[0], 7.0, 3, 0.6), 0.5))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', crk, 1.6))
    nrm = b.bump(h, 0.9, 0.012, normal=b.bevel(0.01, 2))
    b.bsdf(col, rough, nrm)
    return m


def daub8():
    m = new_mat('own_daub'); b = NB2(m)
    P = b.wpos(); x, y, z = b.sep(P)
    trowel = b.noise(P, 3.2, 5, 0.62, 0.5)
    col = b.ramp(trowel, [(0.25, '#736a5e'), (0.5, '#968b7c'), (0.8, '#b3a794')])
    macro = b.noise(P, 0.35, 3, 0.55)
    col = b.mixc(b.m('MULTIPLY', b.ss(macro, 0.5, 0.75), 0.5), col, '#6c6459')
    st = b.noise(b.comb(b.m('MULTIPLY', x, 3.0), b.m('MULTIPLY', y, 3.0), b.m('MULTIPLY', z, 0.25)), 1.0, 3, 0.6)
    col = b.mixc(b.m('MULTIPLY', b.ss(st, 0.56, 0.78), 0.55), col, '#565046')
    low = b.m('SUBTRACT', 1.0, b.ss(z, 0.0, 1.1), True)
    col = b.mixc(b.m('MULTIPLY', low, 0.72), col, '#453f36')
    ved = b.voronoi(P, 1.1, 'DISTANCE_TO_EDGE').outputs['Distance']
    cgate = b.ss(b.noise(P, 1.4, 3, 0.5), 0.42, 0.6)
    cracks = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.03, ved), 0.0, 0.011), cgate)
    col = b.mixc(cracks, col, '#463f36')
    # bevel edge wear to pale lime + AO grime
    ew = b.edge_wear(0.022, 0.45)
    col = b.mixc(b.m('MULTIPLY', ew, 0.45), col, '#c0b5a1')
    ao = b.ao(0.6)
    col = b.mixc(b.m('MULTIPLY', b.m('SUBTRACT', 1.0, ao, True), 0.5), col, '#4f483e')
    rough = b.mixf(trowel, 0.8, 0.96)
    rough = b.mixf(b.ss(st, 0.56, 0.78), rough, 0.72)
    h = b.m('ADD', b.m('MULTIPLY', trowel, 1.4), b.m('MULTIPLY', b.noise(P, 38.0, 4, 0.6), 0.45))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', cracks, 3.2))
    nrm = b.bump(h, 0.85, 0.022, normal=b.bevel(0.012, 2))
    b.bsdf(col, rough, nrm)
    return m


def shingle8():
    """tiles are geometry instances now (TileSlope): per-instance random tone + grain + grey weathering + moss, world bump"""
    m = new_mat('own_shingle'); b = NB2(m)
    P = b.wpos(); x, y, z = b.sep(P)
    oi = b.node('ShaderNodeObjectInfo'); rnd = oi.outputs['Random']
    grain = b.noise(b.comb(b.m('MULTIPLY', x, 14.0), b.m('MULTIPLY', y, 14.0), b.m('MULTIPLY', z, 1.0)), 1.0, 4, 0.62)
    tone = b.ramp(b.m('ADD', b.m('MULTIPLY', rnd, 0.65), b.m('MULTIPLY', grain, 0.35)), [(0.12, '#4a4337'), (0.4, '#6a6050'), (0.65, '#857a67'), (0.88, '#9c917c')])
    weather = b.ss(b.noise(P, 0.9, 4, 0.55), 0.5, 0.72)
    tone = b.mixc(b.m('MULTIPLY', weather, 0.55), tone, b.ramp(rnd, [(0.2, '#8f8b80'), (0.8, '#b7b1a0')]))
    moss = b.m('MULTIPLY', b.ss(b.noise(P, 2.2, 4, 0.6), 0.6, 0.78), b.ss(b.noise(P, 0.5, 3, 0.5), 0.45, 0.65))
    tone = b.mixc(b.m('MULTIPLY', moss, 0.6), tone, b.ramp(grain, [(0.3, '#3d4a24'), (0.7, '#6d7a3c')]))
    rough = b.mixf(rnd, 0.72, 0.92)
    h = b.m('ADD', b.m('MULTIPLY', grain, 2.0), b.m('MULTIPLY', b.noise(P, 40.0, 4, 0.6), 0.5))
    nrm = b.bump(h, 0.8, 0.008)
    b.bsdf(tone, rough, nrm)
    return m


def stone8():
    m = new_mat('own_stone'); b = NB2(m)
    P = b.wpos(); x, y, z = b.sep(P)
    v = b.voronoi(P, 4.2, 'F1')
    tone = b.ramp(v.outputs['Color'], [(0.12, '#55504a'), (0.5, '#767062'), (0.9, '#948c7a')])
    ed = b.voronoi(P, 4.2, 'DISTANCE_TO_EDGE').outputs['Distance']
    mortar = b.ss(b.m('SUBTRACT', 0.085, ed), 0.0, 0.04)
    n = b.noise(P, 16.0, 5, 0.65)
    tone = b.mixc(b.m('MULTIPLY', n, 0.4), tone, '#4b463f')
    col = b.mixc(mortar, tone, '#35322c')
    # damp near the ground + moss patches
    damp = b.m('SUBTRACT', 1.0, b.ss(z, 0.0, 0.55), True)
    col = b.mixc(b.m('MULTIPLY', damp, 0.55), col, '#332f2a')
    mn = b.noise(P, 2.6, 4, 0.62)
    moss = b.m('MULTIPLY', b.ss(mn, 0.58, 0.78), b.m('ADD', 0.4, damp))
    col = b.mixc(b.m('MULTIPLY', moss, 0.7), col, b.ramp(mn, [(0.3, '#2f3d1c'), (0.6, '#52622c'), (0.85, '#7a8146')]))
    rough = b.mixf(mortar, b.mixf(n, 0.66, 0.88), 0.95)
    rough = b.mixf(moss, rough, 0.93)
    dome = b.m('SUBTRACT', 1.0, ed, True)
    h = b.m('ADD', b.m('MULTIPLY', b.m('MULTIPLY', dome, b.m('SUBTRACT', 1.0, mortar, True)), 3.0), b.m('MULTIPLY', b.noise(P, 44.0, 4, 0.6), 0.55))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', mortar, 3.0))
    nrm = b.bump(h, 1.0, 0.035, normal=b.bevel(0.02, 3))
    ew = b.edge_wear(0.02, 0.4)
    col = b.mixc(b.m('MULTIPLY', ew, 0.5), col, '#aba393')
    b.bsdf(col, rough, nrm)
    return m


def boards8(name, board_w, along, dark, mid, light, dirt=0.4):
    """boards advancing along the axis across `along`; grain along the board; gaps; wear; dirt"""
    m = new_mat(name); b = NB2(m)
    P = b.wpos(); x, y, z = b.sep(P)
    across = y if along == 'X' else x
    alongc = x if along == 'X' else y
    bi = b.m('FLOOR', b.m('DIVIDE', across, board_w))
    bf = b.m('FRACT', b.m('DIVIDE', across, board_w))
    wn = b.node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); b.link(b.comb(bi, 0, 0), wn.inputs['Vector'])
    tone = b.ramp(wn.outputs['Value'], [(0.12, dark), (0.5, mid), (0.86, light)])
    sc = (0.12, 4.0, 4.0) if along == 'X' else (4.0, 0.12, 4.0)
    G = b.node('ShaderNodeMapping'); G.inputs['Scale'].default_value = sc; b.link(P, G.inputs['Vector'])
    w = b.wave(G.outputs[0], 1.0, 'Y' if along == 'X' else 'X', 2.5, 4.0)
    n = b.noise(G.outputs[0], 1.7, 5, 0.62)
    g = b.m('ADD', b.m('MULTIPLY', w, 0.55), b.m('MULTIPLY', n, 0.45))
    tone = b.mixc(b.m('MULTIPLY', g, 0.45), tone, dark)
    short = b.ss(b.noise(P, 0.8, 4, 0.55), 0.52, 0.72)
    tone = b.mixc(b.m('MULTIPLY', short, 0.4), tone, light)
    gap = b.ss(bf, 0.012, 0.045)
    col = b.mixc(gap, tone, '#13100c')
    low = b.m('SUBTRACT', 1.0, b.ss(z, 0.0, 0.5), True)
    col = b.mixc(b.m('MULTIPLY', low, dirt), col, '#332e26')
    rough = b.mixf(wn.outputs['Value'], 0.6, 0.86)
    rough = b.mixf(gap, rough, 0.96)
    h = b.m('ADD', b.m('MULTIPLY', g, 1.8), b.m('MULTIPLY', bf, 1.0))
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', b.m('SUBTRACT', 1.0, gap, True), 2.8))
    nrm = b.bump(h, 0.95, 0.01, normal=b.bevel(0.01, 2))
    b.bsdf(col, rough, nrm)
    return m


def main():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v7.blend'))
    room = bpy.data.scenes['Room']
    mats = dict(ground=ground8(), rock=rock8(), daub=daub8(), shingle=shingle8(), stone=stone8(),
                wood_v=wood8('own_wood_v', 'Z', '#2c241c', '#5c4832', '#8b6a48', grey=0.55, dirt=0.65),
                wood_x=wood8('own_wood_x', 'X', '#3a2f24', '#6b543a', '#96724c', grey=0.5, dirt=0.35),
                wood_y=wood8('own_wood_y', 'Y', '#3a2f24', '#6b543a', '#96724c', grey=0.5, dirt=0.35),
                wood_win=wood8('own_wood_win', 'Z', '#3a2318', '#7a4a2c', '#a26a40', grey=0.3, dirt=0.2, rough0=0.55),
                wood_door=wood8('own_wood_door', 'Z', '#2a1c12', '#4a3320', '#6b4a2c', grey=0.25, dirt=0.5),
                deck_grey=boards8('own_deck_grey', 0.172, 'X', '#57534a', '#7d7768', '#a59e8b', dirt=0.25),
                floor_pine=boards8('own_floor_pine', 0.17, 'X', '#5c4630', '#8a6c48', '#b08a5c', dirt=0.15),
                door_dark=boards8('own_door_dark', 0.15, 'X', '#2d2117', '#4a3524', '#6a4d33', dirt=0.45))
    for k, mm in mats.items():
        mm.use_fake_user = True
    # hide the control grounds/roof solids from render and viewport (they exist only for the GN to read)
    for nm in ('ground', 'long_roof', 'tall_roof'):
        o = bpy.data.objects.get(nm)
        if o:
            o.hide_render = True; o.hide_viewport = True; o.hide_set(True) if False else None
    def put(o, mm):
        if o and mm:
            if o.data.materials:
                while len(o.data.materials) > 1:
                    o.data.materials.pop()
                o.data.materials[0] = mm
            else:
                o.data.materials.append(mm)
    for o in room.objects:
        if o.type != 'MESH':
            continue
        n = o.name
        if n == 'P_terrain_ground':
            put(o, mats['ground']); continue
        if n.startswith('P_shingle'):
            put(o, mats['shingle'])
        elif n.startswith('P_ridge'):
            put(o, mats['wood_x'])
        elif n.startswith('P_plank_porch_deck') or n.startswith('P_plank_side_deck'):
            put(o, mats['deck_grey'])
        elif n.startswith('P_plank_floor'):
            put(o, mats['floor_pine'])
        elif n.startswith('P_door'):
            put(o, mats['wood_door'])
        elif n.startswith('P_window'):
            put(o, mats['wood_win'])
        elif n.startswith('footing') or n == 'long_base' or n.startswith('side_footing'):
            put(o, mats['stone'])
        elif 'wall' in n or 'gable' in n:
            put(o, mats['daub'])
        elif n in ('post1', 'post2', 'post3', 'steps'):
            put(o, mats['wood_v'])
        elif n in ('porch_deck', 'side_deck'):
            put(o, mats['wood_x'])
        elif n.startswith('floor_'):
            put(o, mats['floor_pine'])
    # the instance prototypes: update the Set Material nodes inside the groups
    want = {'terrain': ('rock', mats['rock']), 'P_shingle': ('shingle', mats['shingle']), 'P_plank_porch': ('deck', mats['deck_grey']),
            'P_plank_side': ('deck', mats['deck_grey']), 'P_plank_floor': ('pine', mats['floor_pine']), 'P_door': ('door', mats['wood_door']),
            'P_window': ('win', mats['wood_win'])}
    done = {}
    for o in room.objects:
        if o.type != 'MESH':
            continue
        mm = None
        for pref, (_, mb) in want.items():
            if (pref == 'terrain' and 'terrain' in o.name) or (pref != 'terrain' and o.name.startswith(pref)):
                mm = mb; break
        if not mm:
            continue
        for mod in o.modifiers:
            if mod.type != 'NODES' or not mod.node_group:
                continue
            for nd in mod.node_group.nodes:
                if nd.bl_idname == 'GeometryNodeSetMaterial':
                    nd.inputs['Material'].default_value = mm
                    done[mod.node_group.name] = done.get(mod.node_group.name, 0) + 1
    print('group material nodes updated', done)
    room.view_settings.exposure = -0.6
    for o in room.objects:
        if o.type == 'LIGHT' and o.name == 'lab_sun': o.data.energy = 2.4
        if o.type == 'LIGHT' and o.name == 'lab_fill': o.data.energy = 110.0
    room.frame_set(60)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v8.blend'), compress=True)
    print('saved', LAB / 'materials_v8.blend')
    if '--render' in sys.argv:
        sc = room; bpy.context.window.scene = sc
        from mathutils import Vector
        cam = sc.camera
        outs = []
        for nm, loc, tgt, lens in (('front', (-1.0, -11.0, 2.2), (10.5, 12.5, 3.8), 26.0), ('close', (2.0, 3.0, 2.3), (9.5, 13.5, 3.2), 30.0)):
            cam.location = loc; cam.data.lens = lens
            d = Vector(tgt) - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = str(LAB / 'renders' / f'own_v8_{nm}.png')
            t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); outs.append((nm, round(time.time() - t0, 1)))
        print('renders', outs)
        bpy.ops.wm.save_mainfile()


if __name__ == '__main__':
    main()
