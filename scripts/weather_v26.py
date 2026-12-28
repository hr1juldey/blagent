"""Weathering pass v26: the old house is not clean (28 Dec 2026, owner: 'everything is clean as hell,
mechanical damage, wear and tear, weathering, variation; it is an old house').

Two mechanisms, both from the defect-story-chemistry story:
1. Daub wall claim v26: base palette darkened x0.84; two story layers added on top of the anatomy:
   L6 algae and damp rising from the plinth (low 1.40..2.30 m band, patches), L7 rain streaks and soot
   under the eave (vertical stretched noise, placement z 2.45..3.70 m). matclaim layer cap 5 -> 8.
2. WeatherWood / WeatherShingle shader groups wrapped round every wood and shingle material:
   world-z damp band, patchy wet-dark, green algae and moss low, dark vertical streaks, silver-grey
   weathering patches, pale worn edges (Bevel-normal dot), crevice dirt (AO), overall value x0.86;
   roof: per-tile tone, damp stains, moss patches, lichen. Roughness moves with every mask.

Builds out/room/lab/materials_v26.blend from v25.
Run: PYTHONPATH=src .venv/bin/python scripts/weather_v26.py
"""
import pathlib, sys, time, json, copy
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'


def col(hexc, f=0.84):
    return matclaim._hex(matclaim._hexlin(hexc) * f)


def daub_v26():
    c = matclaim.load(str(CLAIMS / 'daub_wall_v24.json'))
    c['name'] = 'daub_wall_v26'
    for l in c['layers']:
        for cc in l['color']:
            cc['v'] = col(cc['v'], 0.84)
    S = 'weather v26 (owner: old house, damp, algae, streaks)'
    C = lambda v, src=S, tag='assumed': {'v': v, 'tag': tag, 'src': src}
    c['layers'] += [
        dict(name='L6 algae and damp rising from the plinth', color=[C('#3d4431'), C('#585a43')],
             field=dict(kind='noise', size=C(0.5), detail=C(2), stretch=[C(1.0), C(1.0), C(1.0)]),
             rough=C(0.90), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10),
             coverage=C(0.45), soft=C(0.22), relief=C(0.4),
             cause='low', cause_lo=C(1.40), cause_hi=C(2.30), bias=C(1.0)),
        dict(name='L7 rain streaks and soot under the eave', color=[C('#544e43'), C('#77705f')],
             field=dict(kind='noise', size=C(0.10), detail=C(1), stretch=[C(1.0), C(1.0), C(10.0)]),
             rough=C(0.82), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.08),
             coverage=C(0.35), soft=C(0.18), relief=C(-0.4),
             placement={'axis': 'z', 'lo': C(2.45), 'hi': C(3.70)}),
    ]
    return c


# ---------------------------------------------------------------- shader groups

def _nn(t, kind, x=0, y=0):
    n = t.nodes.new(kind); n.location = (x, y); return n


def _math(t, op, a, b=None, x=0, y=0):
    n = _nn(t, 'ShaderNodeMath', x, y); n.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, bpy.types.NodeSocket): t.links.new(v, n.inputs[i])
        else: n.inputs[i].default_value = v
    return n.outputs[0]


def _map(t, v, lo, hi, x=0, y=0):
    n = _nn(t, 'ShaderNodeMapRange', x, y); n.interpolation_type = 'SMOOTHSTEP'
    t.links.new(v, n.inputs['Value']); n.inputs['From Min'].default_value = lo; n.inputs['From Max'].default_value = hi
    return n.outputs[0]


def _mixc(t, fac, a, b, x=0, y=0):
    n = _nn(t, 'ShaderNodeMix', x, y); n.data_type = 'RGBA'
    for ident, v in (('Factor_Float', fac), ('A_Color', a), ('B_Color', b)):
        s = next(s for s in n.inputs if s.identifier == ident)
        if isinstance(v, bpy.types.NodeSocket): t.links.new(v, s)
        else: s.default_value = v if isinstance(v, (tuple, list)) else (v, v, v, 1.0)
    return next(s for s in n.outputs if s.identifier == 'Result_Color')


def _mixf(t, fac, a, b, x=0, y=0):
    n = _nn(t, 'ShaderNodeMix', x, y); n.data_type = 'FLOAT'
    for ident, v in (('Factor_Float', fac), ('A_Float', a), ('B_Float', b)):
        s = next(s for s in n.inputs if s.identifier == ident)
        if isinstance(v, bpy.types.NodeSocket): t.links.new(v, s)
        else: s.default_value = v
    return next(s for s in n.outputs if s.identifier == 'Result_Float')


def _noise(t, vec, scale, detail, rough=0.55, x=0, y=0):
    n = _nn(t, 'ShaderNodeTexNoise', x, y)
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
    t.links.new(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def _hexcol(h):
    l = matclaim._hexlin(h); return (float(l[0]), float(l[1]), float(l[2]), 1.0)


def _group(name, outs, ins):
    g = bpy.data.node_groups.get(name)
    if g: bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    for nm, sk in ins: g.interface.new_socket(nm, in_out='INPUT', socket_type=sk)
    for nm, sk in outs: g.interface.new_socket(nm, in_out='OUTPUT', socket_type=sk)
    return g


def weather_wood():
    g = _group('WeatherWood', [('Color', 'NodeSocketColor'), ('Rough', 'NodeSocketFloat')],
               [('Color', 'NodeSocketColor'), ('Rough', 'NodeSocketFloat')])
    t = g
    gin = _nn(t, 'NodeGroupInput', -1600, 0); gout = _nn(t, 'NodeGroupOutput', 1200, 0)
    geo = _nn(t, 'ShaderNodeNewGeometry', -1400, -300)
    sep = _nn(t, 'ShaderNodeSeparateXYZ', -1200, -300); t.links.new(geo.outputs['Position'], sep.inputs[0])
    low = _math(t, 'SUBTRACT', 1.0, _map(t, sep.outputs[2], 0.05, 2.30, -1000, -300), -800, -300)
    n1 = _noise(t, geo.outputs['Position'], 0.75, 3, 0.6, -1000, 200)
    n2 = _noise(t, geo.outputs['Position'], 2.2, 2, 0.55, -1000, 0)
    comb = _nn(t, 'ShaderNodeCombineXYZ', -1000, -500)
    t.links.new(_math(t, 'MULTIPLY', sep.outputs[0], 3.5, -1150, -450), comb.inputs[0])
    t.links.new(_math(t, 'MULTIPLY', sep.outputs[1], 3.5, -1150, -520), comb.inputs[1])
    t.links.new(_math(t, 'MULTIPLY', sep.outputs[2], 0.35, -1150, -590), comb.inputs[2])
    ns = _noise(t, comb.outputs[0], 1.0, 2, 0.5, -800, -500)
    # damp = low * (0.5 + n1) ; algae = low * (0.3 + n2) ; moss = low * n2*1.4
    damp = _map(t, _math(t, 'MULTIPLY', low, _math(t, 'ADD', n1, 0.5), -650, -250), 0.35, 0.70, -500, -250)
    algae = _math(t, 'MULTIPLY', _map(t, _math(t, 'MULTIPLY', low, _math(t, 'ADD', n2, 0.3), -650, -120), 0.35, 0.72, -500, -120), 0.8, -300, -120)
    moss = _map(t, _math(t, 'MULTIPLY', low, _math(t, 'MULTIPLY', n2, 1.4), -650, 40), 0.55, 0.80, -500, 40)
    streak = _map(t, ns, 0.58, 0.72, -500, 160)
    silver = _math(t, 'MULTIPLY', _map(t, n1, 0.45, 0.68, -500, 280), 0.45, -300, 280)
    bv = _nn(t, 'ShaderNodeBevel', -1000, 520); bv.samples = 3; bv.inputs['Radius'].default_value = 0.035
    dot = _nn(t, 'ShaderNodeVectorMath', -800, 520); dot.operation = 'DOT_PRODUCT'
    t.links.new(geo.outputs['Normal'], dot.inputs[0]); t.links.new(bv.outputs['Normal'], dot.inputs[1])
    edge = _math(t, 'MULTIPLY', _map(t, dot.outputs['Value'], 0.72, 0.96, -650, 560), 1.0, -650, 560)
    edge = _map(t, _math(t, 'SUBTRACT', 1.0, edge, -500, 560), 0.25, 0.6, -400, 560)
    ao = _nn(t, 'ShaderNodeAmbientOcclusion', -1000, 760); ao.inputs['Distance'].default_value = 0.12; ao.samples = 4
    crev = _map(t, _math(t, 'SUBTRACT', 1.0, ao.outputs['AO'], -650, 760), 0.45, 0.80, -500, 760)
    # checks: Voronoi edge lines in the member's own grain coordinates (long splits along the fibres)
    tco = _nn(t, 'ShaderNodeTexCoord', -1000, 900)
    gcg = _nn(t, 'ShaderNodeGroup', -800, 900); gcg.node_tree = bpy.data.node_groups['GrainCoord']
    t.links.new(tco.outputs['Object'], gcg.inputs['P'])
    cc = _nn(t, 'ShaderNodeCombineXYZ', -600, 900)
    t.links.new(_math(t, 'MULTIPLY', gcg.outputs['U'], 7.0, -700, 950), cc.inputs[0])
    t.links.new(_math(t, 'MULTIPLY', gcg.outputs['V'], 7.0, -700, 880), cc.inputs[1])
    t.links.new(_math(t, 'MULTIPLY', gcg.outputs['W'], 1.1, -700, 810), cc.inputs[2])
    vor = _nn(t, 'ShaderNodeTexVoronoi', -400, 900); vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 1.0; t.links.new(cc.outputs[0], vor.inputs['Vector'])
    vline = _nn(t, 'ShaderNodeMapRange', -220, 900); vline.clamp = True
    t.links.new(vor.outputs['Distance'], vline.inputs['Value'])
    vline.inputs['From Min'].default_value = 0.0; vline.inputs['From Max'].default_value = 0.035
    vline.inputs['To Min'].default_value = 1.0; vline.inputs['To Max'].default_value = 0.0
    checks = _math(t, 'MULTIPLY', vline.outputs[0], _map(t, n2, 0.30, 0.62, -220, 760), -60, 860)

    c = gin.outputs['Color']
    c = _mixc(t, _mixed(t, damp, 0.55), c, _hexcol('#2b261f'), -200, 0)
    c = _mixc(t, algae, c, _hexcol('#4a5334'), 0, 0)
    c = _mixc(t, moss, c, _hexcol('#2f3d22'), 200, 0)
    c = _mixc(t, _mixed(t, checks, 0.85), c, _hexcol('#1a150f'), 300, 940)
    c = _mixc(t, streak, c, _hexcol('#32291d'), 400, 0)
    c = _mixc(t, silver, c, _hexcol('#7e786c'), 600, 0)
    c = _mixc(t, edge, c, _hexcol('#b39c79'), 800, 0)
    c = _mixc(t, crev, c, _hexcol('#241f18'), 1000, 0)
    mul = _nn(t, 'ShaderNodeMix', 1100, -140); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    next(s for s in mul.inputs if s.identifier == 'Factor_Float').default_value = 1.0
    t.links.new(c, next(s for s in mul.inputs if s.identifier == 'A_Color'))
    next(s for s in mul.inputs if s.identifier == 'B_Color').default_value = (0.86, 0.86, 0.86, 1.0)
    cout = next(s for s in mul.outputs if s.identifier == 'Result_Color')
    t.links.new(cout, gout.inputs['Color'])
    r = gin.outputs['Rough']
    r = _mixf(t, _mixed(t, damp, 0.5), r, 0.85, 0, -300)
    r = _mixf(t, moss, r, 0.95, 200, -300)
    r = _mixf(t, edge, r, 0.58, 400, -300)
    r = _mixf(t, silver, r, 0.80, 600, -300)
    t.links.new(r, gout.inputs['Rough'])
    return g


def _mixed(t, s, k):
    return _math(t, 'MULTIPLY', s, k)


def weather_shingle():
    g = _group('WeatherShingle', [('Color', 'NodeSocketColor'), ('Rough', 'NodeSocketFloat')],
               [('Color', 'NodeSocketColor'), ('Rough', 'NodeSocketFloat')])
    t = g
    gin = _nn(t, 'NodeGroupInput', -1400, 0); gout = _nn(t, 'NodeGroupOutput', 900, 0)
    geo = _nn(t, 'ShaderNodeNewGeometry', -1200, -200)
    n1 = _noise(t, geo.outputs['Position'], 0.9, 3, 0.6, -1000, 200)
    n2 = _noise(t, geo.outputs['Position'], 3.0, 2, 0.55, -1000, 60)
    ncell = _noise(t, geo.outputs['Position'], 7.0, 1, 0.5, -1000, -80)
    moss = _map(t, n1, 0.52, 0.66, -700, 200)
    lichen = _map(t, n2, 0.62, 0.72, -700, 60)
    damp = _map(t, _math(t, 'MULTIPLY', _math(t, 'SUBTRACT', 1.0, n1, -850, -200), n2, -700, -200), 0.25, 0.55, -550, -200)
    tone = _map(t, ncell, 0.42, 0.64, -700, -340)
    c = gin.outputs['Color']
    c = _mixc(t, tone, c, _hexcol('#5f5646'), -300, 0)
    c = _mixc(t, damp, c, _hexcol('#332f27'), -100, 0)
    c = _mixc(t, moss, c, _hexcol('#45502c'), 100, 0)
    c = _mixc(t, lichen, c, _hexcol('#a19a82'), 300, 0)
    mul = _nn(t, 'ShaderNodeMix', 500, 0); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    next(s for s in mul.inputs if s.identifier == 'Factor_Float').default_value = 1.0
    t.links.new(c, next(s for s in mul.inputs if s.identifier == 'A_Color'))
    next(s for s in mul.inputs if s.identifier == 'B_Color').default_value = (0.86, 0.86, 0.86, 1.0)
    t.links.new(next(s for s in mul.outputs if s.identifier == 'Result_Color'), gout.inputs['Color'])
    r = gin.outputs['Rough']
    r = _mixf(t, damp, r, 0.86, -100, -300)
    r = _mixf(t, moss, r, 0.93, 100, -300)
    r = _mixf(t, lichen, r, 0.9, 300, -300)
    t.links.new(r, gout.inputs['Rough'])
    return g


def wrap(mat, gtree):
    t = mat.node_tree
    bs = next((n for n in t.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
    if bs is None:
        return False
    if any(n.bl_idname == 'ShaderNodeGroup' and n.node_tree == gtree for n in t.nodes):
        return False
    grp = _nn(t, 'ShaderNodeGroup', bs.location.x - 260, bs.location.y)
    grp.node_tree = gtree
    for gname, sock in (('Color', 'Base Color'), ('Rough', 'Roughness')):
        dst = bs.inputs[sock]
        if dst.is_linked:
            src = dst.links[0].from_socket
            for l in list(dst.links): t.links.remove(l)
            t.links.new(src, grp.inputs[gname])
        else:
            v = dst.default_value
            grp.inputs[gname].default_value = tuple(v) if hasattr(v, '__len__') else float(v)
        t.links.new(grp.outputs[gname], dst)
    return True


def main():
    t0 = time.time()
    cl = daub_v26()
    errs = matclaim.validate(cl); a = matclaim.audit(cl)
    print('daub_wall_v26 validate', errs[:3] or 'OK', '| cost', matclaim.cost(cl), '| audit', a['ok'])
    assert not errs and a['ok']
    matclaim.save(cl, str(CLAIMS / 'daub_wall_v26.json'))
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v25.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v26.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    print('WallPanel panel+cut ->', md.name)

    ww, ws = weather_wood(), weather_shingle()
    for mn in ('own_timber', 'own_wood_win', 'own_wood_door', 'own_floor_pine', 'own_deck_grey',
               'own_wood_v', 'own_wood_x', 'own_wood_y'):
        m = bpy.data.materials.get(mn)
        if m and wrap(m, ww): print('wood weather ->', mn)
    m = bpy.data.materials.get('own_shingle')
    if m and wrap(m, ws): print('shingle weather ->', m.name)
    old = bpy.data.materials.get('daub_wall_v24')
    if old and old.users == 0: bpy.data.materials.remove(old)
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v26.blend'), compress=True)
    print('saved materials_v26.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
