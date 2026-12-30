"""Diagnostic normal + edge material for the blockout (owner order, 30 Dec 2026):
"colour your models using normals and edges" so the geometry's form and edges are visible in the blockout itself.
Mode 'build': adds material 'diag_normal_edge' (bevel-normal RGB colour + dark edge lines where the bevel normal
differs from the face normal) and a view layer 'DIAG' with material override in each place scene; saves the blend.
Mode 'render <cam_obj> <out.png>': renders that camera with the DIAG view layer (Cycles CPU, 8 threads).
Usage: .venv/bin/python scripts/film_diag.py build
       .venv/bin/python scripts/film_diag.py render Munshi_Ghat_cam out/film/diag/Munshi_Ghat_diag.png [spp] [WxH]
"""
import bpy, sys, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')


def make_mat():
    m = bpy.data.materials.get('diag_normal_edge') or bpy.data.materials.new('diag_normal_edge')
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    N = nt.nodes; L = nt.links
    geo = N.new('ShaderNodeNewGeometry')
    bev = N.new('ShaderNodeBevel'); bev.samples = 8; bev.inputs['Radius'].default_value = 0.06
    # clip ao distance handled below
    half = N.new('ShaderNodeVectorMath'); half.operation = 'MULTIPLY'; half.inputs[1].default_value = (0.5, 0.5, 0.5)
    add = N.new('ShaderNodeVectorMath'); add.operation = 'ADD'; add.inputs[1].default_value = (0.5, 0.5, 0.5)
    L.new(bev.outputs['Normal'], half.inputs[0]); L.new(half.outputs['Vector'], add.inputs[0])
    dot = N.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    L.new(geo.outputs['Normal'], dot.inputs[0]); L.new(bev.outputs['Normal'], dot.inputs[1])
    mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.80; mr.inputs['From Max'].default_value = 0.995
    mr.inputs['To Min'].default_value = 0.0; mr.inputs['To Max'].default_value = 1.0
    L.new(dot.outputs['Value'], mr.inputs['Value'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MIX'
    mix.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)          # A = edge black
    L.new(mr.outputs['Result'], mix.inputs[0])                  # Factor: 0 = black edge, 1 = normal colour
    L.new(add.outputs['Vector'], mix.inputs[7])                 # B = normal rgb
    ao = N.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 2.5; ao.samples = 8
    aomr = N.new('ShaderNodeMapRange'); aomr.inputs['From Min'].default_value = 0.0; aomr.inputs['From Max'].default_value = 1.0
    aomr.inputs['To Min'].default_value = 0.30; aomr.inputs['To Max'].default_value = 1.0
    L.new(ao.outputs['AO'], aomr.inputs['Value'])
    mix2 = N.new('ShaderNodeMix'); mix2.data_type = 'RGBA'; mix2.blend_type = 'MULTIPLY'; mix2.inputs[0].default_value = 1.0
    L.new(mix.outputs[2], mix2.inputs[6])
    comb = N.new('ShaderNodeCombineColor')
    L.new(aomr.outputs['Result'], comb.inputs[0]); L.new(aomr.outputs['Result'], comb.inputs[1]); L.new(aomr.outputs['Result'], comb.inputs[2])
    L.new(comb.outputs['Color'], mix2.inputs[7])
    em = N.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.0
    L.new(mix2.outputs[2], em.inputs['Color'])
    out = N.new('ShaderNodeOutputMaterial'); L.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def build():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    mat = make_mat()
    n = 0
    for sc in bpy.data.scenes:
        if sc.name not in ('Munshi_Ghat', 'Millennium_Park', 'MASTER'):
            continue
        vl = sc.view_layers.get('DIAG') or sc.view_layers.new('DIAG')
        vl.use = True
        vl.material_override = mat
        n += 1
    bpy.ops.wm.save_mainfile()
    print('DIAG built: material diag_normal_edge, view layer DIAG with override in', n, 'scenes')


def render(cam, out, spp=8, size=(960, 540)):
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc = next(s for s in bpy.data.scenes if cam in s.objects)
    co = sc.objects[cam]
    sc.camera = co
    lc = bpy.context.view_layer
    lc.name = lc.name
    vl = sc.view_layers['DIAG']
    for v in sc.view_layers:
        v.use = (v == vl)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = spp
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.filepath = out
    sc.render.image_settings.file_format = 'PNG'
    sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    sc.world = sc.world or bpy.data.worlds.get('World')
    bpy.context.window.scene = sc
    bpy.ops.render.render(write_still=True, scene=sc.name)
    print('DIAG render', cam, out, size, spp, 'spp')


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build()
    else:
        spp = int(sys.argv[4]) if len(sys.argv) > 4 else 8
        sz = tuple(int(v) for v in sys.argv[5].split('x')) if len(sys.argv) > 5 else (960, 540)
        render(sys.argv[2], sys.argv[3], spp, sz)
