"""Water v15: two-bump chain (ripples -> micro), wind ripples, dust and scum (28 Dec 2026).

The v14 water was clean and glassy: one weak 0.8 mm bump, absorption only, no diffusion. The consult's
two-tier rule is applied:
  Bump 1 (ripples): wind wave bands (Wave, distorted, stretched) + noise at 14/m -> ColorRamp 0.40..0.60 ->
                   Bump strength 0.35 distance 1.5 mm.
  Bump 2 (micro):  noise 140/m, detail 2 -> Bump strength 0.25 distance 0.4 mm, Normal chained from Bump 1.
Surface: Principled transmission 1.0, IOR 1.333, roughness 0.02 (ripple normal gives the sheen).
Dust:    floating scum/dust mask (noise 3.5 detail 6, narrow ramp 0.56..0.66) x 0.45 -> Diffuse BSDF
         (0.30, 0.24, 0.16, rough 0.95) mixed over the surface; a second sparse spec mask (noise 22, ramp
         0.63..0.66) x 0.5 -> pale dusty specks (0.45, 0.40, 0.30).
Volume:  Absorption density 34 colour (0.20, 0.145, 0.075) + Scatter density 2.5, anisotropy 0.45,
         colour (0.34, 0.27, 0.17): turbid, not clear.
Shadow:  Mix with Transparent (0.92, 0.90, 0.86) on Is Shadow Ray (kept from v14).
Run: PYTHONPATH=src .venv/bin/python scripts/water15.py  -> out/room/lab/materials_v15.blend
"""
import pathlib, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'


def build_water15():
    import bpy
    m = bpy.data.materials.new('own_water')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new

    out = N('ShaderNodeOutputMaterial')
    tc = N('ShaderNodeTexCoord')

    # ---- ripples (Bump 1)
    mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 2.4, 1.0)
    L(tc.outputs['Object'], mp.inputs['Vector'])
    wv = N('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
    wv.inputs['Scale'].default_value = 1.1; wv.inputs['Distortion'].default_value = 5.0
    wv.inputs['Detail'].default_value = 2.0; wv.inputs['Detail Scale'].default_value = 0.5
    L(mp.outputs['Vector'], wv.inputs['Vector'])
    n1 = N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 9.0
    n1.inputs['Detail'].default_value = 4.0; n1.inputs['Roughness'].default_value = 0.6
    n1.inputs['Distortion'].default_value = 0.8
    L(mp.outputs['Vector'], n1.inputs['Vector'])
    mxr = N('ShaderNodeMath'); mxr.operation = 'MULTIPLY_ADD'  # wave bands broken by noise
    mxr.inputs[1].default_value = 0.65
    L(wv.outputs['Fac'], mxr.inputs[0]); L(n1.outputs['Fac'], mxr.inputs[2])
    rp = N('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].position = 0.38; rp.color_ramp.elements[1].position = 0.62
    L(mxr.outputs[0], rp.inputs['Fac'])
    b1 = N('ShaderNodeBump'); b1.inputs['Strength'].default_value = 0.5
    b1.inputs['Distance'].default_value = 0.004
    L(rp.outputs['Color'], b1.inputs['Height'])

    # ---- micro (Bump 2) chained
    n2 = N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 90.0
    n2.inputs['Detail'].default_value = 2.0; n2.inputs['Roughness'].default_value = 0.5
    L(tc.outputs['Object'], n2.inputs['Vector'])
    b2 = N('ShaderNodeBump'); b2.inputs['Strength'].default_value = 0.35
    b2.inputs['Distance'].default_value = 0.0009
    L(n2.outputs['Fac'], b2.inputs['Height']); L(b1.outputs['Normal'], b2.inputs['Normal'])

    # ---- water surface
    pb = N('ShaderNodeBsdfPrincipled')
    pb.inputs['Base Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    pb.inputs['Roughness'].default_value = 0.02
    pb.inputs['IOR'].default_value = 1.333
    pb.inputs['Transmission Weight'].default_value = 1.0
    L(b2.outputs['Normal'], pb.inputs['Normal'])
    L(b2.outputs['Normal'], pb.inputs['Coat Normal'])

    # ---- dust / scum film mixed over the surface
    nd = N('ShaderNodeTexNoise'); nd.inputs['Scale'].default_value = 2.2
    nd.inputs['Detail'].default_value = 6.0; nd.inputs['Roughness'].default_value = 0.6
    L(tc.outputs['Object'], nd.inputs['Vector'])
    rd = N('ShaderNodeValToRGB'); rd.color_ramp.elements[0].position = 0.52; rd.color_ramp.elements[1].position = 0.62
    L(nd.outputs['Fac'], rd.inputs['Fac'])
    md = N('ShaderNodeMath'); md.operation = 'MULTIPLY'; md.inputs[1].default_value = 0.6
    L(rd.outputs['Color'], md.inputs[0])
    df = N('ShaderNodeBsdfDiffuse'); df.inputs['Color'].default_value = (0.30, 0.24, 0.16, 1.0)
    df.inputs['Roughness'].default_value = 0.95
    L(b2.outputs['Normal'], df.inputs['Normal'])
    mds = N('ShaderNodeMixShader')
    L(md.outputs[0], mds.inputs['Fac']); L(pb.outputs[0], mds.inputs[1]); L(df.outputs[0], mds.inputs[2])

    # sparse pale specks on the film
    ns = N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 22.0
    ns.inputs['Detail'].default_value = 4.0
    L(tc.outputs['Object'], ns.inputs['Vector'])
    rs = N('ShaderNodeValToRGB'); rs.color_ramp.elements[0].position = 0.63; rs.color_ramp.elements[1].position = 0.66
    L(ns.outputs['Fac'], rs.inputs['Fac'])
    ms = N('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 0.5
    L(rs.outputs['Color'], ms.inputs[0])
    d2 = N('ShaderNodeBsdfDiffuse'); d2.inputs['Color'].default_value = (0.45, 0.40, 0.30, 1.0)
    d2.inputs['Roughness'].default_value = 0.9
    mds2 = N('ShaderNodeMixShader')
    L(ms.outputs[0], mds2.inputs['Fac']); L(mds.outputs[0], mds2.inputs[1]); L(d2.outputs[0], mds2.inputs[2])

    # ---- transparent on shadow rays + surface out
    tr = N('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.92, 0.90, 0.86, 1.0)
    lp = N('ShaderNodeLightPath'); mxs = N('ShaderNodeMixShader')
    L(lp.outputs['Is Shadow Ray'], mxs.inputs['Fac']); L(mds2.outputs[0], mxs.inputs[1]); L(tr.outputs[0], mxs.inputs[2])
    L(mxs.outputs[0], out.inputs['Surface'])

    # ---- volume: turbid
    va = N('ShaderNodeVolumeAbsorption'); va.inputs['Color'].default_value = (0.20, 0.145, 0.075, 1.0)
    va.inputs['Density'].default_value = 34.0
    vs = N('ShaderNodeVolumeScatter'); vs.inputs['Color'].default_value = (0.34, 0.27, 0.17, 1.0)
    vs.inputs['Density'].default_value = 2.5; vs.inputs['Anisotropy'].default_value = 0.45
    av = N('ShaderNodeAddShader')
    L(va.outputs[0], av.inputs[0]); L(vs.outputs[0], av.inputs[1])
    L(av.outputs[0], out.inputs['Volume'])
    return m


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
    import bpy
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v14.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    old = bpy.data.materials.get('own_water')
    ob = bpy.data.objects['water']
    ob.data.materials.clear()
    if old: bpy.data.materials.remove(old)
    m = build_water15()
    ob.data.materials.append(m)
    m['own_version'] = 'water15'
    # the residual murk of the shallows: bed wet-band on the ground (darken + rough 0.18) is a terrain mask,
    # not done here (plan step T2).
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v15.blend'), compress=True)
    print('water15 saved materials_v15.blend %.1fs' % (time.time() - t0))
