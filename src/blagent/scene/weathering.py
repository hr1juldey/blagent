"""The weathering layers of the plinth (29 Dec 2026), from the owner's references seen in his Firefox: a 1775 limestone
cottage with lime pointing (random rubble, cream-grey stones, a few dark weathered ones, lichen spots, flush white joints),
a condensation-mould interior (black mould as DOT CLUSTERS, low in the corners), a sooty damp brick wall (broad dark staining
rising from the ground with an irregular tide mark, green algae at the base). Mortar: sand grains, lime coat, damp staining
with a tide mark, black mould as dot clusters in the shaded joints, algae at the base. Stones: lichen spots on the weather
side and mould on the shaded arrises. Every section is framed in the node graph (blagent.scene.nodes)."""
import bpy
from blagent.scene import nodes as gn


def math(n, L, op, a, b=None, c=None):
    m = n.new('ShaderNodeMath'); m.operation = op
    for i, x in enumerate((a, b, c)):
        if x is None: continue
        if isinstance(x, (int, float)): m.inputs[i].default_value = x
        else: L.new(x, m.inputs[i])
    return m.outputs[0]


def mapr(n, L, value, fmin, fmax, tmin=0.0, tmax=1.0):
    m = n.new('ShaderNodeMapRange'); m.clamp = True
    m.inputs['From Min'].default_value = fmin; m.inputs['From Max'].default_value = fmax
    m.inputs['To Min'].default_value = tmin; m.inputs['To Max'].default_value = tmax
    if isinstance(value, (int, float)): m.inputs['Value'].default_value = value
    else: L.new(value, m.inputs['Value'])
    return m.outputs['Result']


def noise(n, L, pos, scale, detail=3.0):
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = detail; L.new(pos, nz.inputs['Vector']); return nz


def voronoi(n, L, pos, scale):
    v = n.new('ShaderNodeTexVoronoi'); v.feature = 'F1'; v.inputs['Scale'].default_value = scale; L.new(pos, v.inputs['Vector']); return v


def mix(n, L, a, color_b, factor, blend='MIX'):
    """ colour a (socket or rgb tuple) toward colour b (socket or rgb tuple) by factor (socket or float)."""
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = blend
    if isinstance(a, tuple): mx.inputs['A'].default_value = (*a, 1.0)
    else: L.new(a, mx.inputs['A'])
    if isinstance(color_b, tuple): mx.inputs['B'].default_value = (*color_b, 1.0)
    else: L.new(color_b, mx.inputs['B'])
    if isinstance(factor, (int, float)): mx.inputs['Factor'].default_value = factor
    else: L.new(factor, mx.inputs['Factor'])
    return mx.outputs['Result']


def white_noise(n, L, x, y):
    v = n.new('ShaderNodeCombineXYZ'); L.new(x, v.inputs['X']); v.inputs['Y'].default_value = y
    w = n.new('ShaderNodeTexWhiteNoise'); w.noise_dimensions = '3D'; L.new(v.outputs['Vector'], w.inputs['Vector']); return w.outputs['Value']


def shade_of(n, L, distance=0.05):
    """1 where ambient occlusion at 5 cm says sheltered (a 15 mm joint, under a stone edge), 0 in the open."""
    ao = n.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = distance; ao.samples = 8
    return mapr(n, L, math(n, L, 'SUBTRACT', 1.0, ao.outputs['AO']), 0.05, 0.50)


def exposure(n, L, geo, splash):
    """Water: the splash zone, up-facing surfaces, the weather side (-Y); a floor of 0.3 so nothing is bone dry."""
    nr = n.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], nr.inputs[0])
    top = math(n, L, 'MAXIMUM', nr.outputs['Z'], 0.0)
    expo = mapr(n, L, nr.outputs['Y'], 1.0, -1.0)
    w1 = math(n, L, 'MAXIMUM', splash, top); w2 = math(n, L, 'MAXIMUM', w1, math(n, L, 'MULTIPLY', expo, 0.5))
    return math(n, L, 'MULTIPLY_ADD', w2, 0.7, 0.3)


def bump(n, L, dist, strength, height, prev=None):
    bp = n.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = dist
    if isinstance(strength, (int, float)): bp.inputs['Strength'].default_value = strength
    else: L.new(strength, bp.inputs['Strength'])
    L.new(height, bp.inputs['Height'])
    if prev is not None: L.new(prev.outputs['Normal'], bp.inputs['Normal'])
    return bp


def mortar_material():
    m = bpy.data.materials.new('mortar_lime_v44'); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links; b = n['Principled BSDF']; marks = []
    geo = n.new('ShaderNodeNewGeometry'); pos = geo.outputs['Position']
    xyz = n.new('ShaderNodeSeparateXYZ'); L.new(pos, xyz.inputs[0])
    gn.mark(marks, '1 sand grain colour', nt)
    grain = voronoi(n, L, pos, 420.0)                                                   # 2.4 mm grains
    sep = n.new('ShaderNodeSeparateColor'); L.new(grain.outputs['Color'], sep.inputs[0])
    ramp = n.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.40, 0.37, 0.31, 1.0)   # darker than the stones: the reference reads the joints as thin dark lines
    e = ramp.color_ramp.elements.new(0.72); e.color = (0.58, 0.54, 0.46, 1.0)
    e = ramp.color_ramp.elements.new(0.90); e.color = (0.20, 0.19, 0.17, 1.0)
    L.new(sep.outputs[0], ramp.inputs['Fac'])
    gn.mark(marks, '2 damp patches, base', nt)
    pm = mapr(n, L, noise(n, L, pos, 2.0).outputs['Fac'], 0.35, 0.65)
    dampc = mix(n, L, ramp.outputs['Color'], (0.78, 0.77, 0.76), pm, 'MULTIPLY')
    low = mapr(n, L, xyz.outputs['Z'], 0.9, 0.2)                                        # 1 at the base, 0 above 0.9 m
    base = mix(n, L, dampc, (0.70, 0.69, 0.66), math(n, L, 'MULTIPLY', low, 0.8), 'MULTIPLY')
    gn.mark(marks, '3 lime coat', nt)
    coat = mapr(n, L, noise(n, L, pos, 35.0, 2.0).outputs['Fac'], 0.40, 0.60)
    coated = mix(n, L, base, (0.60, 0.56, 0.48), math(n, L, 'MULTIPLY', coat, 0.6))
    gn.mark(marks, '4 damp staining, tide mark', nt)
    # the brick wall of the reference: sooty darkening rising from the ground, its upper edge wandering with a 70 cm noise
    tide = math(n, L, 'ADD', xyz.outputs['Z'], math(n, L, 'MULTIPLY', noise(n, L, pos, 1.5).outputs['Fac'], 0.5))
    tide_m = mapr(n, L, tide, 1.25, 0.55)                                               # 1 low, 0 above about 0.6-1.2 m
    stain = math(n, L, 'MULTIPLY', tide_m, mapr(n, L, noise(n, L, pos, 6.0).outputs['Fac'], 0.35, 0.60))
    stained = mix(n, L, coated, (0.20, 0.19, 0.17), math(n, L, 'MULTIPLY', stain, 0.85))
    gn.mark(marks, '5 black mould, dot clusters', nt)
    # the interior of the reference: black mould in DOT CLUSTERS, where there is shade and water; dots of 8 mm, clusters of 14 cm
    shade = shade_of(n, L); water = exposure(n, L, geo, low)
    clusters = mapr(n, L, noise(n, L, pos, 7.0).outputs['Fac'], 0.52, 0.60)
    dots = mapr(n, L, voronoi(n, L, pos, 120.0).outputs['Distance'], 0.35, 0.0)
    mould = math(n, L, 'MULTIPLY', math(n, L, 'MULTIPLY', shade, water), math(n, L, 'MULTIPLY', clusters, dots))
    mould = math(n, L, 'MAXIMUM', mould, math(n, L, 'MULTIPLY', math(n, L, 'MULTIPLY', low, shade), math(n, L, 'MULTIPLY', clusters, 0.8)))
    moulded = mix(n, L, stained, (0.04, 0.04, 0.035), mould)
    gn.mark(marks, '6 algae at the base', nt)
    algae = math(n, L, 'MULTIPLY', mapr(n, L, xyz.outputs['Z'], 0.5, 0.15), mapr(n, L, noise(n, L, pos, 9.0).outputs['Fac'], 0.40, 0.65))
    alg = mix(n, L, moulded, (0.24, 0.30, 0.12), math(n, L, 'MULTIPLY', algae, 0.8))
    L.new(alg, b.inputs['Base Color'])
    gn.mark(marks, '7 roughness', nt)
    rr = mapr(n, L, sep.outputs[0], 0.0, 1.0, 0.95, 0.60)                               # quartz grains glossier
    L.new(math(n, L, 'MAXIMUM', rr, mould), b.inputs['Roughness'])                      # mould matte
    gn.mark(marks, '8 height: trowel, lumps, grains', nt)
    b1 = bump(n, L, 0.004, 0.7, noise(n, L, pos, 12.0).outputs['Fac'])
    b2 = bump(n, L, 0.0025, 0.7, voronoi(n, L, pos, 80.0).outputs['Distance'], b1)
    b3 = bump(n, L, 0.0008, math(n, L, 'MULTIPLY_ADD', coat, -0.7, 1.0), grain.outputs['Distance'], b2)   # grains only where not coated
    b4 = bump(n, L, 0.0006, mould, noise(n, L, pos, 60.0).outputs['Fac'], b3)          # the clusters raised a little
    L.new(b4.outputs['Normal'], b.inputs['Normal'])
    gn.organize(nt, marks)
    return m


def macro_pass(n, L, color, pos):
    """Metres-scale variation (the owner's word, 29 Dec: from far the wall is uniform, the roof is not): regional stone
    families by a 3 m noise (ochre here, grey there), a tone drift along the courses (stone from different beds), broad damp
    and soot patches of 2.5 m. Returns the colour."""
    m1 = mapr(n, L, noise(n, L, pos, 0.3, 2.0).outputs['Fac'], 0.35, 0.65)
    c = mix(n, L, color, (0.50, 0.40, 0.26), math(n, L, 'MULTIPLY', m1, 0.35))              # the ochre end of the wall
    off = n.new('ShaderNodeVectorMath'); off.operation = 'ADD'; L.new(pos, off.inputs[0]); off.inputs[1].default_value = (11.3, 4.7, 0.0)
    m2 = mapr(n, L, noise(n, L, off.outputs['Vector'], 0.25, 2.0).outputs['Fac'], 0.40, 0.70)
    c = mix(n, L, c, (0.40, 0.42, 0.44), math(n, L, 'MULTIPLY', m2, 0.30))                   # the grey end
    sv = n.new('ShaderNodeVectorMath'); sv.operation = 'MULTIPLY'; L.new(pos, sv.inputs[0]); sv.inputs[1].default_value = (2.0, 2.0, 6.0)
    cd = mapr(n, L, noise(n, L, sv.outputs['Vector'], 1.0, 1.0).outputs['Fac'], 0.30, 0.70, 0.86, 1.10)
    cc = n.new('ShaderNodeCombineXYZ'); L.new(cd, cc.inputs['X']); L.new(cd, cc.inputs['Y']); L.new(cd, cc.inputs['Z'])
    c = mix(n, L, c, cc.outputs['Vector'], 1.0, 'MULTIPLY')                                    # courses differ a little in tone
    dp = mapr(n, L, noise(n, L, pos, 0.4, 2.0).outputs['Fac'], 0.55, 0.75)
    return mix(n, L, c, (0.28, 0.27, 0.25), math(n, L, 'MULTIPLY', dp, 0.30))               # broad damp and soot patches


def daub_macro(n, L, bsdf):
    """The daub walls from far: a regional tint (warm here, cool there) over 3 m, damp rising from the sill beam, soot and
    rain streaks under the eave. Rewires the BSDF's Base Color; the link it finds is the compiled material's."""
    dg = n.new('ShaderNodeNewGeometry'); pos = dg.outputs['Position']
    src = bsdf.inputs['Base Color'].links[0].from_socket if bsdf.inputs['Base Color'].links else None
    m1 = mapr(n, L, noise(n, L, pos, 0.35, 2.0).outputs['Fac'], 0.35, 0.65)
    c = mix(n, L, src, (0.60, 0.52, 0.38), math(n, L, 'MULTIPLY', m1, 0.40)) if src is not None else None
    if c is None:
        c = bsdf.inputs['Base Color'].default_value = (0.60, 0.52, 0.38, 1.0)
    off = n.new('ShaderNodeVectorMath'); off.operation = 'ADD'; L.new(pos, off.inputs[0]); off.inputs[1].default_value = (7.7, 2.1, 0.0)
    m2 = mapr(n, L, noise(n, L, off.outputs['Vector'], 0.22, 2.0).outputs['Fac'], 0.40, 0.70)
    c = mix(n, L, c, (0.72, 0.70, 0.64), math(n, L, 'MULTIPLY', m2, 0.35))
    dz = n.new('ShaderNodeSeparateXYZ'); L.new(pos, dz.inputs[0])
    damp = mapr(n, L, dz.outputs['Z'], 2.4, 1.5)                                               # the daub starts at the sill beam (z 1.4): damp rises to a metre
    c = mix(n, L, c, (0.45, 0.42, 0.36), math(n, L, 'MULTIPLY', damp, 0.40))
    eave = mapr(n, L, dz.outputs['Z'], 3.45, 3.95)
    sv = n.new('ShaderNodeVectorMath'); sv.operation = 'MULTIPLY'; L.new(pos, sv.inputs[0]); sv.inputs[1].default_value = (4.0, 4.0, 0.25)
    streak = mapr(n, L, noise(n, L, sv.outputs['Vector'], 1.0, 2.0).outputs['Fac'], 0.45, 0.70)
    c = mix(n, L, c, (0.40, 0.38, 0.34), math(n, L, 'MULTIPLY', eave, math(n, L, 'MULTIPLY_ADD', streak, 0.5, 0.4)))
    L.new(c, bsdf.inputs['Base Color'])
    return c


def stone_lichen(n, L, color, pos, rand, edge, splash, marks=None):
    """On the stones (the cottage wall of the reference): lichen spots of 3 cm, orange or pale green, on about a fifth of the
    stones, on the weather side and the up-facing faces; black mould on the shaded arrises near the joints. Returns the colour."""
    geo = n.new('ShaderNodeNewGeometry')
    if marks is not None: gn.mark(marks, '6 lichen and mould', nt := n.id_data)
    shade = shade_of(n, L); water = exposure(n, L, geo, splash)
    per_stone = mapr(n, L, white_noise(n, L, rand, 0.53), 0.80, 0.86)                   # about a fifth of the stones
    cluster = mapr(n, L, noise(n, L, pos, 5.0).outputs['Fac'], 0.45, 0.62)
    spots = mapr(n, L, voronoi(n, L, pos, 33.0).outputs['Distance'], 0.25, 0.0)          # 3 cm dots
    lich = math(n, L, 'MULTIPLY', math(n, L, 'MULTIPLY', spots, per_stone), math(n, L, 'MULTIPLY', cluster, water))
    lich_col = mix(n, L, (0.55, 0.35, 0.12), (0.55, 0.60, 0.40), white_noise(n, L, rand, 0.91))
    lichened = mix(n, L, color, lich_col, math(n, L, 'MULTIPLY', lich, 0.85))
    sm = math(n, L, 'MULTIPLY', math(n, L, 'MULTIPLY', edge, shade), math(n, L, 'MULTIPLY', splash, 0.8))
    return mix(n, L, lichened, (0.06, 0.06, 0.05), sm)
