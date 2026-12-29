"""Soil grain for own_ground (owner, 30 Dec, fourth item: "the soil's own speckle has to be done").

At 1.25 m the old speckle read as coarse blobs and angular cracks: the noise at 30 and 42 per m is too big and soft for soil.
This adds one framed block after the existing chain: fine grain 140 to 320 per m (colour 0.80 to 1.12, fine bump) and small
pebbles 8 to 20 mm (a Voronoi at 60 per m, its nearest-cell distance under 0.30, each pebble its own tone from the cell
colour), so the ground reads as grain and grit, not as flecks. Idempotent: a second run replaces the frame.
Usage: PYTHONPATH=src .venv/bin/python scripts/soil_grain.py <blend>
"""
import sys
import bpy


def soil_grain(mat_name='own_ground'):
    m = bpy.data.materials.get(mat_name)
    if m is None: print('SOIL no material', mat_name); return
    nt = m.node_tree; n, L = nt.nodes, nt.links
    b = n.get('Principled BSDF')
    for f in [x for x in n if x.type == 'FRAME' and x.label.startswith('soil: grain')]:
        for x in [y for y in n if y.parent == f]: n.remove(x)
        n.remove(f)
    made = []
    geo = n.new('ShaderNodeNewGeometry'); made.append(geo)
    # fine grain: colour factor and bump
    g = n.new('ShaderNodeTexNoise'); g.inputs['Scale'].default_value = 220.0; g.inputs['Detail'].default_value = 3.0; g.inputs['Roughness'].default_value = 0.65
    L.new(geo.outputs['Position'], g.inputs['Vector']); made.append(g)
    gm = n.new('ShaderNodeMapRange'); L.new(g.outputs['Fac'], gm.inputs['Value']); gm.inputs['From Min'].default_value = 0.35; gm.inputs['From Max'].default_value = 0.65
    gm.inputs['To Min'].default_value = 0.78; gm.inputs['To Max'].default_value = 1.14; made.append(gm)
    base = b.inputs['Base Color'].links[0].from_socket if b.inputs['Base Color'].links else None
    if base is not None:
        mul = n.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; L.new(gm.outputs['Result'], mul.inputs['Factor'])
        L.new(base, mul.inputs[6]); mul.inputs[7].default_value = (1.0, 1.0, 1.0, 1.0); made.append(mul); c = mul.outputs[2]
    else:
        c = None
    # pebbles: 8 to 20 mm cells, the nearest-cell distance under 0.30 is one stone; a cell random picks its tone (grey to tan)
    vor = n.new('ShaderNodeTexVoronoi'); vor.feature = 'F1'; vor.inputs['Scale'].default_value = 60.0; L.new(geo.outputs['Position'], vor.inputs['Vector']); made.append(vor)
    stone = n.new('ShaderNodeMapRange'); L.new(vor.outputs['Distance'], stone.inputs['Value']); stone.inputs['From Min'].default_value = 0.32; stone.inputs['From Max'].default_value = 0.22
    stone.inputs['To Min'].default_value = 0.0; stone.inputs['To Max'].default_value = 1.0; made.append(stone)
    sep = n.new('ShaderNodeSeparateColor'); L.new(vor.outputs['Color'], sep.inputs['Color']); made.append(sep)
    pr = n.new('ShaderNodeValToRGB'); L.new(sep.outputs[0], pr.inputs['Fac']); made.append(pr)
    cr = pr.color_ramp; cr.elements[0].position = 0.2; cr.elements[0].color = (0.10, 0.085, 0.065, 1.0); cr.elements[1].position = 0.85; cr.elements[1].color = (0.33, 0.28, 0.20, 1.0)
    if c is not None:
        pm = n.new('ShaderNodeMix'); pm.data_type = 'RGBA'; pm.blend_type = 'MIX'; L.new(stone.outputs['Result'], pm.inputs['Factor']); L.new(c, pm.inputs[6]); L.new(pr.outputs['Color'], pm.inputs[7]); made.append(pm)
        L.new(pm.outputs[2], b.inputs['Base Color'])
    # bump: the grain's height plus the pebbles standing proud
    h = n.new('ShaderNodeMath'); h.operation = 'MULTIPLY_ADD'; L.new(g.outputs['Fac'], h.inputs[0]); h.inputs[1].default_value = 0.6; L.new(stone.outputs['Result'], h.inputs[2]); made.append(h)
    bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; bp.inputs['Distance'].default_value = 0.002; L.new(h.outputs['Value'], bp.inputs['Height']); made.append(bp)
    L.new(bp.outputs['Normal'], b.inputs['Normal'])
    f = n.new('NodeFrame'); f.label = 'soil: grain 140 to 320 per m, pebbles 8 to 20 mm'
    for x in made: x.parent = f
    print('SOIL grain applied to', mat_name, len(made), 'nodes', flush=True)


if __name__ == '__main__':
    path = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[-1]
    bpy.ops.wm.open_mainfile(filepath=path)
    soil_grain()
    bpy.ops.wm.save_mainfile(filepath=path)
    print('SOIL saved', path, flush=True)
