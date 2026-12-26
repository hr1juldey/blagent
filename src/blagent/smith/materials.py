"""Procedural materials. ALBEDO ONLY: no painted shadows, no height gradients, no AO.
Add your own: write  def mymat(s): ...  decorated with @material, or pass a .blend library whose
material names match (they replace ours; read the 'col'/'col2' attributes to stay tintable)."""
import bpy

REG = {}                               # name -> builder, in file order: the wall recipes and the part materials (PART)
PART = {'cement': 'SX_cement_v3'}      # a material a part assigns itself (the stairs graph's Set Material): registry name ->
                                        # Blender material name; never on the wall menu, never built by make_all
ITEM_ONLY = ('painted_wood',)          # materials only items use (a door's family): built by make_all, never a wall recipe


def material(fn):
    REG[fn.__name__] = fn
    return fn


def wall_menu():
    """the room card's wall recipes: every registered material except the part materials and the item-only families"""
    return [n for n in REG if n not in PART and n not in ITEM_ONLY]


class S:
    def __init__(s, name, tint=True):
        """tint: add the col / col2 attributes and the position node the wall recipes read (a part material brings its own)"""
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.t.nodes.clear()
        out = s.n('ShaderNodeOutputMaterial')
        s.b = s.n('ShaderNodeBsdfPrincipled')
        s.t.links.new(s.b.outputs[0], out.inputs['Surface'])
        if tint:
            s.col, s.col2 = (s.n('ShaderNodeAttribute', attribute_name=a).outputs['Color'] for a in ('col', 'col2'))
            s.pos = s.n('ShaderNodeNewGeometry').outputs['Position']

    def n(s, kind, inputs=None, **props):
        n = s.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            s.put(n.inputs[k], v)
        return n

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.t.links.new(v, sock)
        else:
            sock.default_value = v

    def noise(s, scale, stretch=(1, 1, 1), detail=5.0):
        vec = s.n('ShaderNodeVectorMath', {0: s.pos, 1: stretch}, operation='MULTIPLY').outputs[0]
        return s.n('ShaderNodeTexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail}).outputs['Fac']

    def mask(s, v, lo, hi, strength=1.0):
        return s.n('ShaderNodeMapRange', {'Value': v, 'From Min': lo, 'From Max': hi,
                                          'To Max': strength}).outputs['Result']

    def mix(s, f, a, b):
        n = s.n('ShaderNodeMix', data_type='RGBA')
        s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b)
        return n.outputs[2]

    def finish(s, color, rough, bump=None, strength=0.3, dist=0.01, metal=0.0):
        s.put(s.b.inputs['Base Color'], color)
        s.put(s.b.inputs['Roughness'], rough)
        s.put(s.b.inputs['Metallic'], metal)
        if bump is not None:
            s.put(s.b.inputs['Normal'], s.n('ShaderNodeBump', {'Height': bump, 'Strength': strength,
                                                              'Distance': dist}).outputs[0])


WEAR_MASK = 'SX_WEAR_MASK'   # the union of the three wear masks, named so a test can read its coverage
WEAR_MIN = 0.05              # m (wear.MIN_PATCH): a cell narrower or shorter than this is neither a streak nor a flake
WEAR_EDGE = 0.10             # m: the damp band's upper edge fades over this height (symmetric, so its area is unchanged)
WEAR_WOBBLE = 0.08           # m: the band's edge wanders +- this much around its height (a noise of zero mean)


def wear(s, base):
    """R7 (owner 26 Dec 2026, fault 7: the grime and the damage on both side walls were missing): the wear a side wall's
    recipe spends, read off the photo once per build (smith.wear) and carried by the OBJECT as sx_wear_* properties
    (build.full_build -> wear.props): vertical streaks (Voronoi cells as wide as sx_wear_w and as long as sx_wear_len;
    a cell is a streak when its random tone is under sx_wear_streak), flakes where no streak is (cells of sx_wear_size;
    under sx_wear_patch; they show sx_wear_under, the plaster under the paint), and a damp band from the floor up to
    sx_wear_band_h, fading over WEAR_EDGE with an edge that wanders WEAR_WOBBLE; streaks and band are sx_wear_dark.
    Their union covers sx_wear of the wall. An object without the properties (the back wall, an item) reads zeros and
    gets `base` unchanged. Returns the coloured socket; the union is the node WEAR_MASK."""
    def fac(name):
        return s.n('ShaderNodeAttribute', attribute_name=name, attribute_type='OBJECT').outputs['Fac']

    def col(name):
        return s.n('ShaderNodeAttribute', attribute_name=name, attribute_type='OBJECT').outputs['Color']

    def mth(op, a, b):
        return s.n('ShaderNodeMath', {0: a, 1: b}, operation=op).outputs[0]

    on = mth('GREATER_THAN', fac('sx_wear'), 0.0)          # no reading on this object: every mask is 0

    def cells(width, length):                              # Voronoi cells width x length metres, a random tone per cell
        inv = lambda v: mth('DIVIDE', 1.0, mth('MAXIMUM', v, WEAR_MIN))
        xyz = s.n('ShaderNodeCombineXYZ', {0: inv(width), 1: inv(width), 2: inv(length)}).outputs[0]
        vec = s.n('ShaderNodeVectorMath', {0: s.pos, 1: xyz}, operation='MULTIPLY').outputs[0]
        vor = s.n('ShaderNodeTexVoronoi', {'Vector': vec, 'Scale': 1.0, 'Randomness': 1.0})
        return s.n('ShaderNodeSeparateColor', {'Color': vor.outputs['Color']}).outputs['Red']

    streak = mth('MULTIPLY', mth('LESS_THAN', cells(fac('sx_wear_w'), fac('sx_wear_len')), fac('sx_wear_streak')), on)
    flake = mth('MULTIPLY', mth('MULTIPLY', mth('LESS_THAN', cells(fac('sx_wear_size'), fac('sx_wear_size')),
                                                 fac('sx_wear_patch')), mth('SUBTRACT', 1.0, streak)), on)
    z = s.n('ShaderNodeSeparateXYZ', {'Vector': s.pos}).outputs['Z']
    edge = mth('ADD', z, mth('MULTIPLY', mth('SUBTRACT', s.noise(4.0, detail=3), 0.5), WEAR_WOBBLE))
    h = fac('sx_wear_band_h')
    band = mth('MULTIPLY', s.n('ShaderNodeMapRange', {'Value': edge, 'From Min': mth('ADD', h, WEAR_EDGE / 2),
                                                       'From Max': mth('SUBTRACT', h, WEAR_EDGE / 2)}).outputs['Result'], on)
    dark = s.n('ShaderNodeMath', {0: band, 1: streak}, operation='MAXIMUM')
    s.n('ShaderNodeMath', {0: dark.outputs[0], 1: flake}, operation='MAXIMUM', name=WEAR_MASK)
    return s.mix(flake, s.mix(dark.outputs[0], base, col('sx_wear_dark')), col('sx_wear_under'))


@material
def plaster(s):
    peel = s.mask(s.noise(2.5, detail=8), 0.52, 0.64, 0.6)
    s.finish(wear(s, s.mix(peel, s.col, s.col2)), 0.88, s.noise(30), 0.4)


@material
def concrete(s):
    c = s.mix(s.mask(s.noise(6, detail=8), 0.45, 0.62, 0.7), s.col, s.col2)
    s.finish(wear(s, c), 0.85, s.noise(45), 0.5, 0.012)


@material
def plastic(s):
    s.finish(s.mix(s.mask(s.noise(8), 0.6, 0.72), s.col, s.col2), 0.38)


@material
def metal(s):
    rust = s.mask(s.noise(1, (6, 1.6, 6), 7), 0.50, 0.66)
    s.finish(s.mix(rust, s.col, s.col2), 0.55, s.noise(60), 0.2, 0.008, 0.3)


@material
def wood(s):
    g = s.noise(1, (28, 4, 28))
    s.finish(wear(s, s.mix(s.mask(g, 0.4, 0.62), s.col, s.col2)), 0.62, g, 0.2)


@material
def painted_wood(s):
    """a door's family (owner 26 Dec 2026: the landing door is painted wood, beige, plain): flat paint in the
    object's colours, a faint orange-peel, sparse soft patches where the paint thins; no grain shows through"""
    thin = s.mask(s.noise(0.6, detail=4), 0.60, 0.68, 0.35)
    s.finish(s.mix(thin, s.col, s.col2), 0.5, s.noise(90), 0.08, 0.004)


@material
def fabric(s):
    s.finish(s.mix(s.mask(s.noise(9), 0.45, 0.68), s.col, s.col2), 0.92, s.noise(230), 0.25, 0.003)


@material
def fabric_print(s):
    v = s.n('ShaderNodeTexVoronoi', {'Vector': s.pos, 'Scale': 22.0}).outputs['Distance']
    s.finish(s.mix(s.mask(v, 0.30, 0.34), s.col2, s.col), 0.9)


@material
def wallpaper(s):
    xz = s.n('ShaderNodeVectorMath', {0: s.pos, 1: (1, 0, 1)}, operation='MULTIPLY').outputs[0]
    v = s.n('ShaderNodeTexVoronoi', {'Vector': xz, 'Scale': 11.0, 'Randomness': 0.0}).outputs['Distance']
    ring = s.n('ShaderNodeMath', {0: v, 1: 0.38, 2: 0.09}, operation='COMPARE').outputs[0]
    s.finish(wear(s, s.mix(ring, s.col, s.col2)), 0.85)


@material
def cement(s):
    """SX_cement_v3, the stair's ONE material (the owner, 25 Dec: the seen flank must carry the content): reads the graph's
    sx_part (0 plaster skin, 1 slab, 2 brick), sx_dtype (6 fall rim, 1 chip, 2 spall, 4 crack, 3 abrasion, 5 stones) and
    sx_depth through Attribute nodes. The node lines are sketch-bpy's stairs_bricks_gn.py unchanged; build it through
    stairs_graph.cement_material (S(PART['cement'], tint=False)), which the graph's Set Material assigns (E1)."""
    m, nt, bsdf = s.m, s.t, s.b
    def MN(kind, loc, **kw):
        n = nt.nodes.new(kind); n.location = loc
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def ML(a, b): nt.links.new(a, b)
    def mixc(fac, a, b, loc):                                                         # colour mix: fac 0 = a, 1 = b
        n = MN("ShaderNodeMix", loc, data_type="RGBA"); ML(fac, n.inputs[0])
        for slot, v in ((6, a), (7, b)):
            if isinstance(v, tuple): n.inputs[slot].default_value = v
            else: ML(v, n.inputs[slot])
        return n.outputs[2]
    def mixf(fac, a, b, loc):
        n = MN("ShaderNodeMix", loc, data_type="FLOAT"); ML(fac, n.inputs[0])
        for slot, v in ((2, a), (3, b)):
            if isinstance(v, (int, float)): n.inputs[slot].default_value = v
            else: ML(v, n.inputs[slot])
        return n.outputs[0]
    def A(nm, loc): n = MN("ShaderNodeAttribute", loc, attribute_name=nm); return n.outputs["Fac"]
    def mth(op, a, b, loc):
        n = MN("ShaderNodeMath", loc, operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: ML(v, n.inputs[i])
        return n.outputs[0]
    posn = MN("ShaderNodeNewGeometry", (-2400, 0)).outputs["Position"]
    def noise(scale, loc, detail=2.0):
        n = MN("ShaderNodeTexNoise", loc); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; ML(posn, n.inputs["Vector"]); return n.outputs["Fac"]
    blotch = noise(2.6, (-2200, 300), 3.0); grain = noise(260.0, (-2200, -300), 2.0); brickvar = noise(5.5, (-2200, 500), 1.0)
    vor = MN("ShaderNodeTexVoronoi", (-2200, -600), feature="F1"); vor.inputs["Scale"].default_value = 125.0; ML(posn, vor.inputs["Vector"]); agg = vor.outputs["Distance"]
    part = A("sx_part", (-2200, 900)); dtype = A("sx_dtype", (-2200, 1100)); depth = A("sx_depth", (-2200, 1300))
    # base: plaster, blotched toward a dirt tone
    plaster = mixc(blotch, (0.29, 0.27, 0.24, 1), (0.21, 0.19, 0.165, 1), (-1900, 300))
    slab = mixc(grain, (0.26, 0.255, 0.25, 1), (0.2, 0.195, 0.19, 1), (-1900, 100))
    brick = mixc(brickvar, (0.33, 0.16, 0.10, 1), (0.24, 0.12, 0.085, 1), (-1900, -100))
    is_slab = mth("GREATER_THAN", part, 0.5, (-2000, 800)); is_brick = mth("GREATER_THAN", part, 1.5, (-2000, 700))
    col = mixc(is_slab, plaster, slab, (-1700, 300)); col = mixc(is_brick, col, brick, (-1500, 300))
    rough = mixf(is_slab, 0.86, 0.88, (-1700, -200)); rough = mixf(is_brick, rough, 0.93, (-1500, -200))
    bumpf = grain
    # damage types, in order: 6 fall rim (raw plaster), 1 chip (aggregate), 2 spall (mortar tone), 4 crack (dark), 3 abrasion (worn, lighter, smooth), 5 stones (grey grit)
    def type_mask(t, loc):
        n = MN("ShaderNodeMath", loc, operation="COMPARE"); ML(dtype, n.inputs[0]); n.inputs[1].default_value = t; n.inputs[2].default_value = 0.3; return n.outputs[0]
    t6, t1, t2, t4, t3, t5 = type_mask(6, (-2000, 600)), type_mask(1, (-2000, 500)), type_mask(2, (-2000, 400)), type_mask(4, (-2000, 300)), type_mask(3, (-2000, 200)), type_mask(5, (-2000, 100))
    col = mixc(t6, col, (0.34, 0.315, 0.28, 1), (-1300, 300))
    aggregate = mixc(mth("GREATER_THAN", agg, 0.22, (-1900, -600)), (0.17, 0.165, 0.16, 1), (0.3, 0.28, 0.25, 1), (-1700, -600))
    col = mixc(t1, col, aggregate, (-1100, 300)); rough = mixf(t1, rough, 0.92, (-1300, -200)); bumpf = mixf(t1, bumpf, mixf(mth("GREATER_THAN", agg, 0.22, (-1700, -800)), 0.0, 1.0, (-1500, -800)), (-1100, -600))
    col = mixc(t2, col, mixc(grain, (0.25, 0.2, 0.16, 1), (0.2, 0.16, 0.13, 1), (-1500, -900)), (-900, 300)); rough = mixf(t2, rough, 0.94, (-1100, -200))
    col = mixc(t4, col, (0.055, 0.05, 0.045, 1), (-700, 300)); rough = mixf(t4, rough, 0.95, (-900, -200))
    col = mixc(t3, col, mixc(grain, (0.3, 0.285, 0.26, 1), (0.27, 0.255, 0.23, 1), (-1500, -1000)), (-500, 300)); rough = mixf(t3, rough, 0.7, (-700, -200))
    col = mixc(t5, col, mixc(grain, (0.2, 0.19, 0.18, 1), (0.31, 0.295, 0.27, 1), (-1500, -1100)), (-300, 300)); rough = mixf(t5, rough, 0.55, (-500, -200))
    # a fresh cut is a touch darker at its floor (depth reads how far in we are)
    col = mixc(mth("MULTIPLY", mth("MINIMUM", mth("MULTIPLY", depth, 25.0, (-1900, -1200)), 1.0, (-1800, -1200)), mth("GREATER_THAN", dtype, 0.5, (-1800, -1300)), (-1700, -1250)), col, (0.19, 0.18, 0.16, 1), (-100, 300))
    ML(col, bsdf.inputs["Base Color"]); ML(rough, bsdf.inputs["Roughness"]); bsdf.inputs["Specular IOR Level"].default_value = 0.35
    bmp = MN("ShaderNodeBump", (-100, -300)); bmp.inputs["Strength"].default_value = 0.25; bmp.inputs["Distance"].default_value = 0.0015; ML(bumpf, bmp.inputs["Height"]); ML(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def make_all(library=None):
    """the wall recipes (REG minus PART: a part builds its own material), from the library when it has them"""
    out = {}
    wall = wall_menu()
    if library:
        with bpy.data.libraries.load(library) as (src, dst):
            dst.materials = [n for n in src.materials if n in wall]
        out = {m.name: m for m in dst.materials if m}
    for name in wall_menu() + [n for n in ITEM_ONLY if n in REG]:
        if name not in out:
            s = S(name)
            REG[name](s)
            out[name] = s.m
    return out
