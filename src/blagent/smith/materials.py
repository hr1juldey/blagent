"""Procedural materials. ALBEDO ONLY: no painted shadows, no height gradients, no AO.
Add your own: write  def mymat(s): ...  decorated with @material, or pass a .blend library whose
material names match (they replace ours; read the 'col'/'col2' attributes to stay tintable)."""
import bpy

REG = {}


def material(fn):
    REG[fn.__name__] = fn
    return fn


class S:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.t.nodes.clear()
        out = s.n('ShaderNodeOutputMaterial')
        s.b = s.n('ShaderNodeBsdfPrincipled')
        s.t.links.new(s.b.outputs[0], out.inputs['Surface'])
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


@material
def plaster(s):
    peel = s.mask(s.noise(2.5, detail=8), 0.52, 0.64, 0.6)
    s.finish(s.mix(peel, s.col, s.col2), 0.88, s.noise(30), 0.4)


@material
def concrete(s):
    c = s.mix(s.mask(s.noise(6, detail=8), 0.45, 0.62, 0.7), s.col, s.col2)
    s.finish(c, 0.85, s.noise(45), 0.5, 0.012)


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
    s.finish(s.mix(s.mask(g, 0.4, 0.62), s.col, s.col2), 0.62, g, 0.2)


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
    s.finish(s.mix(ring, s.col, s.col2), 0.85)


def make_all(library=None):
    out = {}
    if library:
        with bpy.data.libraries.load(library) as (src, dst):
            dst.materials = [n for n in src.materials if n in REG]
        out = {m.name: m for m in dst.materials if m}
    for name, fn in REG.items():
        if name not in out:
            s = S(name)
            fn(s)
            out[name] = s.m
    return out
