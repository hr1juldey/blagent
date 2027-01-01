"""The wood family. Every process here was proven on the staircase (29 and 30 Dec 2026) before it was moved into the family.
Evidence and numbers: docs/references/wood_weathering_rules_2026-12-29.md, docs/references/wood_material_research_2026-12-30.md.
"""
from hitch.scene.processes import process


@process('grain.rings')
def grain_rings(ctx, c, latewood=(0.08, 0.05, 0.025), earlywood=(0.24, 0.17, 0.10), across=22.0, scale=14.0):
    """The base: stretched noise in object space through a two-stop ramp, latewood dark, earlywood pale (photo-calibrated
    oak; the poles far apart or the board flattens into one tone). No Distortion on a stretched lookup: it smears 3 mm lines
    into 3 cm blobs."""
    gn = ctx.noise(scale, 7.0, 0.65, ctx.grain_space(across).outputs['Vector']); gn.inputs['Distortion'].default_value = 0.0
    ramp = ctx.new('ShaderNodeValToRGB'); ctx.L.new(gn.outputs['Fac'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].position = 0.36; ramp.color_ramp.elements[0].color = (*latewood, 1.0)
    ramp.color_ramp.elements[1].position = 0.66; ramp.color_ramp.elements[1].color = (*earlywood, 1.0)
    ctx.masks['rings'] = gn.outputs['Fac']
    return ramp.outputs['Color']


@process('grain.fibres')
def grain_fibres(ctx, c, across=70.0, strength=0.6):
    """A finer pass multiplied on top: dark streaks along the fibre (1 mm)."""
    fn = ctx.noise(14.0, 8.0, 0.7, ctx.grain_space(across).outputs['Vector']); fr = ctx.mapr(fn.outputs['Fac'], 0.35, 0.65, 0.72, 1.0)
    fcol = ctx.new('ShaderNodeCombineColor'); ctx.L.new(fr, fcol.inputs[0]); ctx.L.new(fr, fcol.inputs[1]); ctx.L.new(fr, fcol.inputs[2])
    fmix = ctx.new('ShaderNodeMix'); fmix.data_type = 'RGBA'; fmix.blend_type = 'MULTIPLY'; ctx.L.new(c, fmix.inputs[6]); ctx.L.new(fcol.outputs['Color'], fmix.inputs[7]); fmix.inputs['Factor'].default_value = strength
    return fmix.outputs[2]


@process('sun.bleach')
def sun_bleach(ctx, c, strength=None, colour=(0.27, 0.26, 0.245), patch_per_m=2.5, edge=(0.45, 0.55)):
    """The weathering layer, a MASK with one knob: silver-grey sits over the grain where a broad noise (one or two patches a
    board) plus the up-facing normal say so. Under it the grain's contrast falls, as on real weathered oak. A soft mask at
    0.75 everywhere made every up face one flat grey; hard edges read as whitewash. Leaves ctx.masks['silver']."""
    up = ctx.mapr(ctx.nrm.outputs['Z'], -0.2, 0.9, 0.4, 1.0); ctx.masks['up'] = up
    mpw = ctx.new('ShaderNodeMapping'); ctx.L.new(ctx.wpos(), mpw.inputs['Vector']); mpw.inputs['Scale'].default_value = (patch_per_m,) * 3   # world space: one patch a board whatever the object's scale
    wn = ctx.noise(1.0, 3.0, 0.5, mpw.outputs['Vector']); wx = ctx.stretch(wn.outputs['Fac'], *edge)
    sm = ctx.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; ctx.L.new(wx, sm.inputs[0]); ctx.L.new(up, sm.inputs[1])
    k = ctx.cond['silver'] if strength is None else strength
    silv = ctx.mul(sm.outputs['Value'], k); ctx.masks['silver'] = silv
    return ctx.mix(c, colour, silv)


@process('wear.torn')
def wear_torn(ctx, c, strength=0.85, colour=(0.46, 0.30, 0.16)):
    """The inner surfaces a tear-out exposes are fresh wood: pale, the grain showing. BL_WoodWear stores the attribute
    `torn` (1 on its SDF caps and fibres, 0 on the body). Leaves ctx.masks['torn']."""
    at = ctx.new('ShaderNodeAttribute'); at.attribute_name = 'torn'; ctx.masks['torn'] = at.outputs['Fac']
    return ctx.mix(c, colour, ctx.mul(at.outputs['Fac'], strength))


@process('biota.algae')
def algae(ctx, c, strength=None, colour=(0.28, 0.33, 0.20), reach=0.6):
    """A thin green film, in sparse patches on the up faces within `reach` of the ground. A 50 percent film on every up
    face buried the grain of the treads under blue-green blobs."""
    an = ctx.noise(9.0, 6.0, 0.7); am = ctx.mapr(an.outputs['Fac'], 0.60, 0.74, 0.0, 1.0)
    gz = ctx.cond['ground_z']
    low = ctx.mapr(ctx.pos.outputs['Z'], gz + reach, gz + 0.05, 0.0, 1.0)
    up = ctx.masks.get('up') or ctx.mapr(ctx.nrm.outputs['Z'], -0.2, 0.9, 0.4, 1.0); ctx.masks['up'] = up
    af = ctx.new('ShaderNodeMath'); af.operation = 'MULTIPLY'; ctx.L.new(am, af.inputs[0]); ctx.L.new(up, af.inputs[1])
    alg = ctx.new('ShaderNodeMath'); alg.operation = 'MULTIPLY'; ctx.L.new(af.outputs['Value'], alg.inputs[0]); ctx.L.new(low, alg.inputs[1])
    k = ctx.cond['algae'] * 0.45 if strength is None else strength
    return ctx.mix(c, colour, ctx.mul(alg.outputs['Value'], k))


@process('grain.checks')
def checks(ctx, c, strength=0.45, colour=(0.06, 0.05, 0.04)):
    """Dark lines along the grain in world space, sparse; strongest in the lowest treads and at the ends (ends dry first)."""
    sv = ctx.new('ShaderNodeVectorMath'); sv.operation = 'MULTIPLY'; ctx.L.new(ctx.geo_pos(), sv.inputs[0])
    sv.inputs[1].default_value = (40.0, 40.0, 2.0) if ctx.grain_axis == 'z' else (2.0, 40.0, 40.0)
    ck = ctx.noise(1.0, 2.0, 0.5, sv.outputs['Vector']); cm = ctx.mapr(ck.outputs['Fac'], 0.72, 0.80, 0.0, 1.0)   # sparse thin lines: at 0.62, then 0.66, a dark speckle peppered every tread (renders, 30 Dec)
    return ctx.mix(c, colour, ctx.mul(cm, strength))


@process('damp.rising')
def damp(ctx, c, strength=None, colour=(0.16, 0.13, 0.10), reach=0.32):
    """Dark and rotting within `reach` of the ground. Leaves ctx.masks['damp']."""
    gz = ctx.cond['ground_z']
    d = ctx.mapr(ctx.pos.outputs['Z'], gz + reach, gz - 0.05, 0.0, 1.0); ctx.masks['damp'] = d
    return ctx.mix(c, colour, d)


@process('wear.contact')
def contact(ctx, c, strength=0.35, colour=(0.30, 0.22, 0.14)):
    """Hand polish at hand height: darker, the wax of hands. Leaves ctx.masks['polish']."""
    h = ctx.cond['hand']
    h1 = ctx.mapr(ctx.pos.outputs['Z'], h[0] - 0.1, h[0] + 0.08, 0.0, 1.0); h2 = ctx.mapr(ctx.pos.outputs['Z'], h[1] + 0.1, h[1] - 0.05, 0.0, 1.0)
    hf = ctx.new('ShaderNodeMath'); hf.operation = 'MULTIPLY'; ctx.L.new(h1, hf.inputs[0]); ctx.L.new(h2, hf.inputs[1]); ctx.masks['polish'] = hf.outputs['Value']
    return ctx.mix(c, colour, ctx.mul(hf.outputs['Value'], strength))


@process('surface.roughness')
def roughness(ctx, c, bare=0.78, silver=0.14, torn=-0.08, damp=-0.3, polish=-0.18, coat=0.12, grime=0.1, dust=0.14, rot=-0.1, slime=-0.35, moss=0.17, lichen=0.12):
    """One mask drives three inputs. Weathered wood is matte: a base roughness of 0.55 mirrored the sky on every up face and
    washed the grain out (the treads read as cream, the posts, facing the dark ground, read as perfect). Wet layers (rot,
    slime, damp) are smoother; dust, grime, moss and lichen are rougher."""
    r = bare
    for key, k in (('silver', silver), ('torn', torn), ('damp', damp), ('polish', polish), ('grime', grime), ('dust', dust), ('rot', rot), ('slime', slime), ('moss', moss), ('lichen', lichen)):
        if key in ctx.masks: r = ctx.madd(ctx.masks[key], k, r)
    ctx.L.new(r, ctx.b.inputs['Roughness'])
    if ctx.b.inputs.get('Coat Weight') and 'polish' in ctx.masks:
        ctx.L.new(ctx.mul(ctx.masks['polish'], coat), ctx.b.inputs['Coat Weight'])
    return c


@process('grime.crevices')
def grime(ctx, c, strength=0.5, colour=(0.10, 0.085, 0.07)):
    """Dirt and grime in the recesses: the Ambient Occlusion node inverted (recesses read white) times a noise stretched along
    the grain, so the wear looks chipped, never a clean outline (research: edge wear and cavity grime). Leaves ctx.masks['grime']."""
    ao = ctx.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.06; ao.samples = 8
    inv = ctx.mapr(ao.outputs['AO'], 0.55, 0.95, 1.0, 0.0)           # the recess only: a looser band greyed every whole riser face (mask sheet, 30 Dec)
    fn = ctx.noise(14.0, 6.0, 0.6, ctx.grain_space(12.0).outputs['Vector']); brk = ctx.mapr(fn.outputs['Fac'], 0.35, 0.65, 0.1, 1.0)
    g = ctx.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; ctx.L.new(inv, g.inputs[0]); ctx.L.new(brk, g.inputs[1])
    gm = ctx.mul(g.outputs['Value'], strength); ctx.masks['grime'] = gm
    return ctx.mix(c, colour, gm)


@process('dust.settle')
def dust(ctx, c, strength=0.22, colour=(0.42, 0.40, 0.36)):
    """Dust on the up faces only, broken at the border by a fine noise; rain washes the open, so it holds under the shelter (the
    conditions' eave). An up mask from 0.4 let every vertical face through and paled the whole stair (mask sheet, 30 Dec).
    Leaves ctx.masks['dust']."""
    up = ctx.masks.get('up_strict') or ctx.mapr(ctx.nrm.outputs['Z'], 0.5, 0.95, 0.0, 1.0); ctx.masks['up_strict'] = up
    fine = ctx.noise(25.0, 4.0, 0.6); edge = ctx.mapr(fine.outputs['Fac'], 0.4, 0.6, 0.3, 1.0)
    d = ctx.new('ShaderNodeMath'); d.operation = 'MULTIPLY'; ctx.L.new(up, d.inputs[0]); ctx.L.new(edge, d.inputs[1])
    sh = ctx.cond.get('shelter') or {}; eave = sh.get('eave_z', 3.7)
    under = ctx.mapr(ctx.pos.outputs['Z'], eave - 0.3, eave + 0.3, 0.45, 1.0)          # more under the roof, less in the rain
    d2 = ctx.new('ShaderNodeMath'); d2.operation = 'MULTIPLY'; ctx.L.new(d.outputs['Value'], d2.inputs[0]); ctx.L.new(under, d2.inputs[1])
    dm = ctx.mul(d2.outputs['Value'], strength); ctx.masks['dust'] = dm
    return ctx.mix(c, colour, dm)


@process('damp.rot')
def rot(ctx, c, strength=0.9, colour=(0.07, 0.055, 0.04), reach=0.35):
    """Rot at the ground line: very dark, soft, fibrous, within `reach` of the ground, a little stronger on the weather side.
    Stronger than damp.rising and below it. Not scaled by the damp knob: at the ground line rot is a fact, not a climate
    (the knob and the weather-side factor together made it invisible: mask sheet, 30 Dec). Leaves ctx.masks['rot']."""
    gz = ctx.cond['ground_z']
    low = ctx.mapr(ctx.pos.outputs['Z'], gz + reach, gz - 0.02, 0.0, 1.0)
    fib = ctx.noise(14.0, 6.0, 0.7, ctx.grain_space(30.0).outputs['Vector']); fm = ctx.mapr(fib.outputs['Fac'], 0.35, 0.65, 0.7, 1.0)
    side = ctx.cond.get('weather_side', '-y'); ax = {'x': 0, 'y': 1, 'z': 2}[str(side)[-1]]; sign = -1.0 if str(side).startswith('-') else 1.0
    facing = ctx.mapr(ctx.nrm.outputs[ax], -0.2 * sign, 0.8 * sign, 0.7, 1.0)   # the faces that look into the weather rot a little more
    r1 = ctx.new('ShaderNodeMath'); r1.operation = 'MULTIPLY'; ctx.L.new(low, r1.inputs[0]); ctx.L.new(fm, r1.inputs[1])
    r2 = ctx.new('ShaderNodeMath'); r2.operation = 'MULTIPLY'; ctx.L.new(r1.outputs['Value'], r2.inputs[0]); ctx.L.new(facing, r2.inputs[1])
    rm = ctx.mul(r2.outputs['Value'], strength); ctx.masks['rot'] = rm
    # three rot kinds inside the region (owner, 30 Dec: "multiple variations of rotten wood"): a slow noise picks brown rot
    # (dark, cubical, warm), white rot (pale, fibrous) or soft black rot; one ColorRamp, three stops
    kinds = ctx.mapr(ctx.noise(1.4, 2.0, 0.5).outputs['Fac'], 0.42, 0.60, 0.0, 1.0)
    rk = ctx.new('ShaderNodeValToRGB'); ctx.L.new(kinds, rk.inputs['Fac'])
    rk.color_ramp.elements[0].position = 0.25; rk.color_ramp.elements[0].color = (*colour, 1.0)
    rk.color_ramp.elements[1].position = 0.80; rk.color_ramp.elements[1].color = (0.055, 0.045, 0.035, 1.0)
    ek = rk.color_ramp.elements.new(0.50); ek.color = (0.50, 0.44, 0.31, 1.0)                   # white rot
    return ctx.mix(c, rk.outputs['Color'], rm)


@process('biota.slime')
def slime(ctx, c, strength=None, colour=(0.045, 0.085, 0.028), reach=0.55):   # wet dark green, not a pale film (owner, 30 Dec: slime still very light)
    """The wet green slime where shade and damp meet: on up faces within `reach` of the ground where the ambient occlusion is
    high (under the stair, at the stringer's foot). Wet: it lowers roughness. Leaves ctx.masks['slime']."""
    ao = ctx.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.25; ao.samples = 8
    shaded = ctx.mapr(ao.outputs['AO'], 0.4, 0.9, 0.0, 1.0)
    up = ctx.masks.get('up') or ctx.mapr(ctx.nrm.outputs['Z'], -0.2, 0.9, 0.4, 1.0); ctx.masks['up'] = up
    gz = ctx.cond['ground_z']; low = ctx.mapr(ctx.pos.outputs['Z'], gz + reach, gz + 0.02, 0.0, 1.0)
    n = ctx.noise(7.0, 5.0, 0.6); patch = ctx.mapr(n.outputs['Fac'], 0.5, 0.62, 0.0, 1.0)
    s1 = ctx.new('ShaderNodeMath'); s1.operation = 'MULTIPLY'; ctx.L.new(shaded, s1.inputs[0]); ctx.L.new(up, s1.inputs[1])
    s2 = ctx.new('ShaderNodeMath'); s2.operation = 'MULTIPLY'; ctx.L.new(s1.outputs['Value'], s2.inputs[0]); ctx.L.new(low, s2.inputs[1])
    s3 = ctx.new('ShaderNodeMath'); s3.operation = 'MULTIPLY'; ctx.L.new(s2.outputs['Value'], s3.inputs[0]); ctx.L.new(patch, s3.inputs[1])
    k = ctx.cond.get('algae', 0.5) * 2.2 if strength is None else strength
    sm = ctx.mul(s3.outputs['Value'], k); ctx.masks['slime'] = sm
    return ctx.mix(c, colour, sm)


@process('tone.member')
def tone_member(ctx, c, hue=0.05, sat=0.3, val=0.35):
    """Variations of colour board to board: the Object Info's Random gives every member (or instance) its own value and the
    whole wood tone shifts in hue, saturation and value. The older wood8 gave each board its own dark/mid/light tone; this is
    that, on the family's chain. Leaves ctx.masks['member']."""
    oi = ctx.new('ShaderNodeObjectInfo'); rv = oi.outputs['Random']
    # one network builds all the stair's members into one object, so the Object Info Random is the same on every tread: the
    # network's own ring_phase (a per-member value) turns it per member; members without it keep the object's value
    rp = ctx.new('ShaderNodeAttribute'); rp.attribute_name = 'ring_phase'
    ra = ctx.new('ShaderNodeMath'); ra.operation = 'ADD'; ctx.L.new(rv, ra.inputs[0]); ctx.L.new(rp.outputs['Fac'], ra.inputs[1])
    rf = ctx.new('ShaderNodeMath'); rf.operation = 'FRACT'; ctx.L.new(ra.outputs['Value'], rf.inputs[0])
    r = rf.outputs['Value']; ctx.masks['member'] = r
    hs = ctx.new('ShaderNodeHueSaturation')
    ctx.L.new(c, hs.inputs['Color'])
    h = ctx.new('ShaderNodeMath'); h.operation = 'MULTIPLY_ADD'; ctx.L.new(r, h.inputs[0]); h.inputs[1].default_value = hue; h.inputs[2].default_value = 0.5 - hue * 0.5; ctx.L.new(h.outputs['Value'], hs.inputs['Hue'])
    s = ctx.new('ShaderNodeMath'); s.operation = 'MULTIPLY_ADD'; ctx.L.new(r, s.inputs[0]); s.inputs[1].default_value = sat; s.inputs[2].default_value = 1.0 - sat * 0.5; ctx.L.new(s.outputs['Value'], hs.inputs['Saturation'])
    v = ctx.new('ShaderNodeMath'); v.operation = 'MULTIPLY_ADD'; ctx.L.new(r, v.inputs[0]); v.inputs[1].default_value = val; v.inputs[2].default_value = 1.0 - val * 0.5; ctx.L.new(v.outputs['Value'], hs.inputs['Value'])
    return hs.outputs['Color']


@process('water.runoff')
def runoff(ctx, c, strength=0.4, colour=(0.20, 0.16, 0.11)):
    """Drip stains: dark streaks running DOWN the vertical faces (posts, stringers, risers), noise in world space stretched
    vertically (3.5, 3.5, 0.35) as WeatherWood did (v26); heavier under the weather side. Leaves ctx.masks['runoff']."""
    mp = ctx.new('ShaderNodeMapping'); ctx.L.new(ctx.wpos(), mp.inputs['Vector']); mp.inputs['Scale'].default_value = (3.5, 3.5, 0.35)
    n = ctx.noise(1.0, 2.0, 0.5, mp.outputs['Vector']); m = ctx.mapr(n.outputs['Fac'], 0.56, 0.70, 0.0, 1.0)
    vert = ctx.mapr(ctx.nrm.outputs['Z'], 0.5, -0.2, 0.0, 1.0)
    side = ctx.cond.get('weather_side', '-y'); ax = {'x': 0, 'y': 1, 'z': 2}[str(side)[-1]]; sign = -1.0 if str(side).startswith('-') else 1.0
    facing = ctx.mapr(ctx.nrm.outputs[ax], -0.2 * sign, 0.8 * sign, 0.7, 1.0)
    a = ctx.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; ctx.L.new(m, a.inputs[0]); ctx.L.new(vert, a.inputs[1])
    b = ctx.new('ShaderNodeMath'); b.operation = 'MULTIPLY'; ctx.L.new(a.outputs['Value'], b.inputs[0]); ctx.L.new(facing, b.inputs[1])
    rm = ctx.mul(b.outputs['Value'], strength); ctx.masks['runoff'] = rm
    return ctx.mix(c, colour, rm)


@process('biota.moss')
def moss(ctx, c, strength=None, colour=(0.09, 0.14, 0.06), colour2=(0.15, 0.20, 0.09), reach=0.55):
    """Moss: green fuzzy cushions low on the members and in the joints, up faces and the sheltered side; a patch noise picks
    where, a fine noise breaks its edge, a ramp goes dark green to yellow-green. (WeatherWood's moss near the ground, v26;
    the layer notes: moss in the gaps and along the lower courses.) Leaves ctx.masks['moss']."""
    gz = ctx.cond['ground_z']; low = ctx.mapr(ctx.pos.outputs['Z'], gz + reach, gz + 0.05, 0.0, 1.0)
    ao = ctx.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.15; ao.samples = 8
    shelter = ctx.mapr(ao.outputs['AO'], 0.45, 0.9, 0.15, 1.0)          # in joints and under the stair it holds, on the open faces almost not: moss lives in the joints, not as blotches (render 30 Dec)
    n = ctx.noise(2.2, 3.0, 0.55); patch = ctx.mapr(n.outputs['Fac'], 0.50, 0.58, 0.0, 1.0)
    fine = ctx.noise(30.0, 3.0, 0.6); edge = ctx.mapr(fine.outputs['Fac'], 0.35, 0.6, 0.25, 1.0)
    tuft = ctx.noise(22.0, 2.0, 0.5); tufts = ctx.mapr(tuft.outputs['Fac'], 0.55, 0.59, 0.0, 1.0)   # cushions of small tufts, not a wash (foot view, 30 Dec)
    _p = ctx.new('ShaderNodeMath'); _p.operation = 'MULTIPLY'; ctx.L.new(patch, _p.inputs[0]); ctx.L.new(tufts, _p.inputs[1]); patch = _p.outputs['Value']
    a = ctx.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; ctx.L.new(patch, a.inputs[0]); ctx.L.new(low, a.inputs[1])
    b = ctx.new('ShaderNodeMath'); b.operation = 'MULTIPLY'; ctx.L.new(a.outputs['Value'], b.inputs[0]); ctx.L.new(shelter, b.inputs[1])
    d = ctx.new('ShaderNodeMath'); d.operation = 'MULTIPLY'; ctx.L.new(b.outputs['Value'], d.inputs[0]); ctx.L.new(edge, d.inputs[1])
    k = ctx.cond.get('algae', 0.5) * 1.6 if strength is None else strength
    mm = ctx.mul(d.outputs['Value'], k); ctx.masks['moss'] = mm
    c = ctx.mix(c, colour, mm)
    # the cushions' own colour range: dark green to yellow-green by the fine noise (the older moss ramp, v26)
    imm = ctx.new('ShaderNodeMath'); imm.operation = 'MULTIPLY'; ctx.L.new(mm, imm.inputs[0]); ctx.L.new(ctx.mapr(fine.outputs['Fac'], 0.3, 0.7, 0.0, 1.0), imm.inputs[1])
    return ctx.mix(c, colour2, imm.outputs['Value'])


@process('biota.lichen')
def lichen(ctx, c, strength=0.35, colour=(0.55, 0.52, 0.44), spots=22.0):
    """Lichen: pale crusty spots 3 to 6 cm, on the up faces and the weather side, dry (above 0.4 m), clustered; the older
    shingle lichen (#a19a82). Leaves ctx.masks['lichen']."""
    n = ctx.noise(spots, 2.0, 0.5); spot = ctx.mapr(n.outputs['Fac'], 0.58, 0.62, 0.0, 1.0)
    cl = ctx.noise(3.0, 2.0, 0.5); clus = ctx.mapr(cl.outputs['Fac'], 0.48, 0.62, 0.0, 1.0)
    up = ctx.masks.get('up') or ctx.mapr(ctx.nrm.outputs['Z'], -0.2, 0.9, 0.4, 1.0); ctx.masks['up'] = up
    gz = ctx.cond['ground_z']; dry = ctx.mapr(ctx.pos.outputs['Z'], gz + 0.3, gz + 0.7, 0.0, 1.0)
    a = ctx.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; ctx.L.new(spot, a.inputs[0]); ctx.L.new(clus, a.inputs[1])
    b = ctx.new('ShaderNodeMath'); b.operation = 'MULTIPLY'; ctx.L.new(a.outputs['Value'], b.inputs[0]); ctx.L.new(up, b.inputs[1])
    d = ctx.new('ShaderNodeMath'); d.operation = 'MULTIPLY'; ctx.L.new(b.outputs['Value'], d.inputs[0]); ctx.L.new(dry, d.inputs[1])
    lm = ctx.mul(d.outputs['Value'], strength); ctx.masks['lichen'] = lm
    return ctx.mix(c, colour, lm)


@process('wear.edge')
def wear_edge(ctx, c, strength=0.55, colour=(0.55, 0.47, 0.36), radius=0.035):
    """Worn arrises: a Bevel node's normal against the true normal marks the edge; the light bare wood shows there, broken by
    the grain noise so the edge wear never draws a clean outline (the v26 WeatherWood edge #b39c79, back; the owner: "your
    edges are lighter than the other parts"). Leaves ctx.masks['edge']."""
    bv = ctx.new('ShaderNodeBevel'); bv.samples = 3; bv.inputs['Radius'].default_value = radius
    dot = ctx.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; ctx.L.new(ctx.nrm_vec(), dot.inputs[0]); ctx.L.new(bv.outputs['Normal'], dot.inputs[1])
    edge = ctx.mapr(dot.outputs['Value'], 0.72, 0.96, 1.0, 0.0)
    fn = ctx.noise(14.0, 6.0, 0.6, ctx.grain_space(14.0).outputs['Vector']); brk = ctx.mapr(fn.outputs['Fac'], 0.35, 0.65, 0.35, 1.0)
    e = ctx.new('ShaderNodeMath'); e.operation = 'MULTIPLY'; ctx.L.new(edge, e.inputs[0]); ctx.L.new(brk, e.inputs[1])
    em = ctx.mul(e.outputs['Value'], strength); ctx.masks['edge'] = em
    return ctx.mix(c, colour, em)


@process('surface.bump')
def bump(ctx, c, grain_mm=0.25, moss_mm=1.4, moss_strength=0.8, distance_mm=2.0):
    """Relief: the grain's fine noise plus the moss cushions' fuzz feed one Bump node into the Principled Normal. A green
    colour without a normal is not moss (owner, 30 Dec): the cushions stand 1 to 2 mm proud and catch the light. Leaves no mask."""
    fn = ctx.noise(110.0, 4.0, 0.6, ctx.grain_space(40.0).outputs['Vector']); h = ctx.mul(fn.outputs['Fac'], grain_mm / 1000.0)
    if 'moss' in ctx.masks:
        fz = ctx.noise(160.0, 3.0, 0.6); fv = ctx.mapr(fz.outputs['Fac'], 0.3, 0.7, 0.5, 1.5)
        mh = ctx.new('ShaderNodeMath'); mh.operation = 'MULTIPLY'; ctx.L.new(ctx.masks['moss'], mh.inputs[0]); ctx.L.new(fv, mh.inputs[1])
        m2 = ctx.new('ShaderNodeMath'); m2.operation = 'MULTIPLY_ADD'; ctx.L.new(mh.outputs['Value'], m2.inputs[0]); m2.inputs[1].default_value = moss_mm / 1000.0; ctx.L.new(h, m2.inputs[2])
        h = m2.outputs['Value']
    bp = ctx.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = moss_strength; bp.inputs['Distance'].default_value = distance_mm / 1000.0
    ctx.L.new(h, bp.inputs['Height'])
    ctx.L.new(bp.outputs['Normal'], ctx.b.inputs['Normal'])
    return c
