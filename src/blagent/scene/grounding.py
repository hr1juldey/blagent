"""Real-world grounding for wood: how a member is fixed, how it is used, how it weathers (the owner's word, 29 Dec 2026: the
wood is pristine, nothing is nailed, "they are just there in ideal world"; prove it on the stair first, generalize later).

Each function is a PROCESS: it reads the scene's conditions (sun, weather side, ground, hand reach, the fixing pattern) and
writes its evidence into geometry or the shader. The staircase is the proof case; the recipe compiler comes after.

Processes here:
  fix.nails      nail heads with crushed rims and rust stains where a tread meets its stringer
  fix.screws     screw pairs where a deck plank crosses a joist
  fix.bolts      a carriage bolt and washer where a beam meets a post
  sun.bleach     silver-grey on exposed up faces, dark in the grain valleys
  biota.algae    green film on up faces near the ground
  grain.checks   dark checks along the grain at the board ends
  damp.rising    dark and rotting within 0.3 m of the ground
  wear.contact   polish at hand height and on the nosings
"""
import math
import bpy
from mathutils import Vector

SUN_DIR = Vector((0.35, -0.55, 0.76)).normalized()      # the house's sun (visual_gate renders with it): from the south-west, 50 degrees up
GROUND_Z = 0.0                                           # the ground the stair stands on
HAND = (0.9, 1.25)                                       # where hands fall on a post or rail


def _cyl(verts, faces, c, r, h, n=12):
    b = len(verts)
    for i in range(n):
        a = 2 * math.pi * i / n; verts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2]))
    for i in range(n):
        a = 2 * math.pi * i / n; verts.append((c[0] + r * 0.85 * math.cos(a), c[1] + r * 0.85 * math.sin(a), c[2] + h))
    for i in range(n):
        j = (i + 1) % n; faces.append((b + i, b + j, b + n + j, b + n + i))
    faces.append(tuple(b + n + i for i in range(n)));


def _disc(verts, faces, c, r, n=16, z=0.0006, uvs=None):
    b = len(verts); verts.append((c[0], c[1], c[2] + z))
    if uvs is not None: uvs.append((0.5, 0.5))
    for i in range(n):
        a = 2 * math.pi * i / n; verts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + z))
        if uvs is not None: uvs.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
    for i in range(n):
        faces.append((b, b + 1 + i, b + 1 + (i + 1) % n))


def _mat_iron():
    m = bpy.data.materials.get('fix_iron') or bpy.data.materials.new('fix_iron'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.045, 0.040, 0.036, 1.0); b.inputs['Metallic'].default_value = 0.9; b.inputs['Roughness'].default_value = 0.55
    return m


def _mat_rust():
    """Rust stain: dark iron brown, a radial falloff from the disc's UV centre, broken by noise so the rim is not a circle."""
    m = bpy.data.materials.get('fix_rust') or bpy.data.materials.new('fix_rust'); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links; b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = 1.0; b.inputs['Base Color'].default_value = (0.11, 0.04, 0.014, 1.0)
    tc = n.new('ShaderNodeTexCoord'); d = n.new('ShaderNodeVectorMath'); d.operation = 'DISTANCE'; L.new(tc.outputs['UV'], d.inputs[0]); d.inputs[1].default_value = (0.5, 0.5, 0.0)
    mr = n.new('ShaderNodeMapRange'); L.new(d.outputs['Value'], mr.inputs['Value']); mr.inputs['From Min'].default_value = 0.05; mr.inputs['From Max'].default_value = 0.42; mr.inputs['To Min'].default_value = 0.85; mr.inputs['To Max'].default_value = 0.0
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6.0; nz.inputs['Detail'].default_value = 8.0; nz.inputs['Roughness'].default_value = 0.8; vs = n.new('ShaderNodeVectorMath'); vs.operation = 'MULTIPLY'; L.new(tc.outputs['UV'], vs.inputs[0]); vs.inputs[1].default_value = (1.0, 2.2, 1.0); L.new(vs.outputs['Vector'], nz.inputs['Vector'])
    mn = n.new('ShaderNodeMapRange'); mn.inputs['From Min'].default_value = 0.3; mn.inputs['From Max'].default_value = 0.7; L.new(nz.outputs['Fac'], mn.inputs['Value'])
    a = n.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; L.new(mr.outputs['Result'], a.inputs[0]); L.new(mn.outputs['Result'], a.inputs[1])
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); L.new(a.outputs['Value'], mx.inputs['Fac']); L.new(tr.outputs['BSDF'], mx.inputs[1]); L.new(b.outputs['BSDF'], mx.inputs[2])
    L.new(mx.outputs['Shader'], n['Material Output'].inputs['Surface'])
    return m


def _stain_material_run(name, c1, c2):
    """A soft ring stain: dark iron-oxide water ran from the head; alpha falls to 0 at the rim, broken by noise."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; n, L = nt.nodes, nt.links; b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.95; b.inputs['Base Color'].default_value = (*c1, 1.0)
    tc = n.new('ShaderNodeTexCoord'); g = n.new('ShaderNodeTexGradient'); g.gradient_type = 'SPHERICAL'; L.new(tc.outputs['Object'], g.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 0.62; mr.inputs['To Min'].default_value = 1.0; mr.inputs['To Max'].default_value = 0.0
    L.new(g.outputs['Fac'], mr.inputs['Value'])
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 18.0; nz.inputs['Detail'].default_value = 8.0; nz.inputs['Roughness'].default_value = 0.7; L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mn = n.new('ShaderNodeMapRange'); mn.inputs['From Min'].default_value = 0.35; mn.inputs['From Max'].default_value = 0.65; L.new(nz.outputs['Fac'], mn.inputs['Value'])
    a = n.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; L.new(mr.outputs['Result'], a.inputs[0]); L.new(mn.outputs['Result'], a.inputs[1])
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); L.new(a.outputs['Value'], mx.inputs['Fac']); L.new(tr.outputs['BSDF'], mx.inputs[1]); L.new(b.outputs['BSDF'], mx.inputs[2])
    L.new(mx.outputs['Shader'], n['Material Output'].inputs['Surface']); m.blend_method = 'BLEND'; m.shadow_method = 'NONE'
    return m


def _bvh(scene, obj):
    """A BVH of the object's evaluated mesh in WORLD space (BVHTree.FromObject is local), so a surface under a roof can be
    asked of this object alone."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); ev = obj.evaluated_get(dg); me = ev.to_mesh()
    t = BVHTree.FromPolygons([ev.matrix_world @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
    ev.to_mesh_clear(); return t


def top_surface(bvh, x, y, z_from=20.0):
    """The z of the surface under (x, y) in this object alone, or None."""
    loc, nor, idx, dist = bvh.ray_cast(Vector((x, y, z_from)), Vector((0, 0, -1)))
    return loc.z if loc is not None else None


def fix_nails_stair(scene, obj_name='steps', step=0.005, tol=0.006, min_run=0.15):
    """fix.nails: two nails a tread end over each stringer, 4 cm in from the tread's side edges (the stringers run along
    x under the two y edges). The treads are read from the surface itself: a run of equal z along the flight's mid line.
    Each nail: an iron head sunk 1 mm, a rust stain that ran a few cm down the grain."""
    obj = scene.objects[obj_name]
    from mathutils import Vector as V
    bb = [obj.matrix_world @ V(c) for c in obj.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb) + 2.0; y0, y1 = min(p.y for p in bb), max(p.y for p in bb); ym = (y0 + y1) / 2
    bvh = _bvh(scene, obj); heads, stains = [], []; treads = 0
    def band(z, zs): return zs is not None and abs(zs - z) < tol
    runs, cur = [], None
    x = x0 + 0.01
    while x < x1:
        zs = top_surface(bvh, x, ym)
        if zs is not None and (cur is None or abs(zs - cur[2]) < tol):
            cur = [x, x, zs] if cur is None else [cur[0], x, cur[2]]
        else:
            if cur and cur[1] - cur[0] >= min_run: runs.append(cur)
            cur = [x, x, zs] if zs is not None else None
        x += step
    for xf, xb, z in runs:
        xm = (xf + xb) / 2; ys = ym
        while ys > y0 and band(z, top_surface(bvh, xm, ys - step)): ys -= step
        yn = ys + step; ys = ym
        while ys < y1 and band(z, top_surface(bvh, xm, ys + step)): ys += step
        yf = ys - step
        if yf - yn < 0.3: continue
        treads += 1
        for y in (yn + 0.04, yf - 0.04):
            for xx in (xf + 0.06, xb - 0.05):
                px, py, pz = xx + (0.01 if y < ym else -0.008), y + (0.012 if xx < xm else -0.009), z   # never a perfect line
                heads.append((px, py, pz - 0.001)); stains.append((px, py, pz, 0.022))
    verts, faces = [], []
    for h in heads: _cyl(verts, faces, h, 0.0045, 0.0035)
    me = bpy.data.meshes.new('nails_steps'); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new('nails_steps', me); scene.collection.objects.link(ob); ob.data.materials.append(_mat_iron())
    sv, sf, uv = [], [], []
    for s in stains:
        _disc(sv, sf, s[:3], s[3], 20, uvs=uv)
    sv = [(v[0], v[1], (top_surface(bvh, v[0], v[1]) or v[2]) + 0.0015) for v in sv]          # the tread is displaced +-1 cm: the stain lies on the surface
    me2 = bpy.data.meshes.new('nails_steps_stain'); me2.from_pydata(sv, [], sf); me2.update(); uvl = me2.uv_layers.new(name='UVMap')
    for li, l in enumerate(me2.loops): uvl.data[li].uv = uv[l.vertex_index]
    ob2 = bpy.data.objects.new('nails_steps_stain', me2); scene.collection.objects.link(ob2); ob2.data.materials.append(_mat_rust())
    print('GROUNDING nails_steps', treads, 'treads', len(heads), 'heads', flush=True)
    return ob


def fix_screws_deck(scene, obj_name, pitch=0.6, edge=0.03, gap=0.006, min_w=0.08, step=0.005):
    """fix.screws: a pair of screws 3 cm inside each plank's long edges at every joist (0.6 m along the run). The planks
    are read from the object's own surface: a plank is a run across y of equal z; a gap is a drop or a miss."""
    obj = scene.objects[obj_name]
    from mathutils import Vector as V
    bb = [obj.matrix_world @ V(c) for c in obj.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb); y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    bvh = _bvh(scene, obj); heads = []; planks = 0
    for x in [x0 + 0.3 + i * pitch for i in range(int((x1 - x0 - 0.3) / pitch) + 1)]:
        runs, cur = [], None; y = y0 + step
        while y < y1:
            zs = top_surface(bvh, x, y)
            if zs is not None and (cur is None or abs(zs - cur[2]) < gap):
                cur = [y, y, zs] if cur is None else [cur[0], y, cur[2]]
            else:
                if cur and cur[1] - cur[0] >= min_w: runs.append(cur)
                cur = [y, y, zs] if zs is not None else None
            y += step
        for ya, yb, zt in runs:
            planks += 1
            for yy in (ya + edge, yb - edge):
                heads.append((x + (0.01 if yy < (ya + yb) / 2 else -0.008), yy, zt - 0.0015))
    verts, faces = [], []
    for h in heads: _cyl(verts, faces, h, 0.0035, 0.0015, 10)
    me = bpy.data.meshes.new('screws_' + obj_name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new('screws_' + obj_name, me); scene.collection.objects.link(ob); ob.data.materials.append(_mat_iron())
    print('GROUNDING screws', obj_name, planks, 'plank crossings', len(heads), 'heads', flush=True)
    return ob


def fix_bolt_post(scene, post_name, face_normal, z, r_washer=0.022):
    """fix.bolts: a carriage bolt with a square head and a round washer where the deck beam meets a post, on the face that
    shows."""
    p = scene.objects[post_name]
    from mathutils import Vector as V
    nrm = V(face_normal).normalized(); c = sum((p.matrix_world @ V(b) for b in p.bound_box), V()) / 8
    c = V((c.x, c.y, z)) + nrm * 0.0
    # the face plane: push the centre to the face along the normal by the half extent
    ext = max(abs((p.matrix_world @ V(b)).dot(nrm) for b in p.bound_box) - c.dot(nrm) for _ in [0]) if False else None
    bb = [p.matrix_world @ V(b) for b in p.bound_box]; proj = [q.dot(nrm) for q in bb]; face = max(proj) if nrm.dot(V((c.x, c.y, z))) < sum(proj) / len(proj) else max(proj)
    face = max(proj)
    centre = V((c.x, c.y, z)); centre = centre + nrm * (face - centre.dot(nrm))
    verts, faces = [], []; _cyl(verts, faces, centre, r_washer, 0.003, 20); _cyl(verts, faces, centre + nrm * 0.003, 0.009, 0.006, 8)
    me = bpy.data.meshes.new('bolt_' + post_name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new('bolt_' + post_name, me); scene.collection.objects.link(ob); ob.data.materials.append(_mat_iron())
    sv, sf = [], []; _disc(sv, sf, centre, 0.09, 20, z=0.0008)
    # the stain disc lies on the vertical face: rotate it from +z to the normal
    q = V((0, 0, 1)).rotation_difference(nrm)
    sv = [tuple(q @ V(v) + centre - nrm * 0.0) for v in sv]
    me2 = bpy.data.meshes.new('bolt_stain_' + post_name); me2.from_pydata(sv, [], sf); me2.update()
    ob2 = bpy.data.objects.new('bolt_stain_' + post_name, me2); scene.collection.objects.link(ob2); ob2.data.materials.append(_mat_rust())
    print('GROUNDING bolt', post_name, tuple(round(v, 2) for v in centre), flush=True)
    return ob


def wood_weathering(mat_name, grain_axis='z', ground_z=0.0, hand=HAND, algae=0.8, silver=0.75):
    """sun.bleach + biota.algae + grain.checks + damp.rising + wear.contact on an existing wood material, as framed node
    groups added after its Base Color chain. Reads world position and normal only, so it follows the instance."""
    m = bpy.data.materials[mat_name]; nt = m.node_tree; n, L = nt.nodes, nt.links
    b = n['Principled BSDF']
    for f in [x for x in n if x.type == 'FRAME' and x.label.startswith('grounding')]:          # idempotent: a second pass replaces the first
        old = b.inputs['Base Color'].links[0].from_node if b.inputs['Base Color'].links else None
        if old is not None and old.parent == f and old.inputs[6].links:
            L.new(old.inputs[6].links[0].from_socket, b.inputs['Base Color'])
        for x in [y for y in n if y.parent == f]: n.remove(x)
        n.remove(f)
    src = b.inputs['Base Color'].links[0].from_socket if b.inputs['Base Color'].links else None
    geo = n.new('ShaderNodeNewGeometry'); sep = n.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], sep.inputs[0])
    nrm = n.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], nrm.inputs[0])
    def frame(label, nodes):
        f = n.new('NodeFrame'); f.label = label; f.use_custom_color = True
        for x in nodes: x.parent = f
        return f
    made = []
    def noise(scale, detail=4.0, rough=0.6, vec=None):
        x = n.new('ShaderNodeTexNoise'); x.inputs['Scale'].default_value = scale; x.inputs['Detail'].default_value = detail; x.inputs['Roughness'].default_value = rough
        if vec is not None: L.new(vec, x.inputs['Vector'])
        else: L.new(geo.outputs['Position'], x.inputs['Vector'])
        made.append(x); return x
    def mapr(v, a, b_, c=0.0, d=1.0):
        x = n.new('ShaderNodeMapRange'); L.new(v, x.inputs['Value']); x.inputs['From Min'].default_value = a; x.inputs['From Max'].default_value = b_; x.inputs['To Min'].default_value = c; x.inputs['To Max'].default_value = d; made.append(x); return x.outputs['Result']
    def mul(a, k, add=0.0):
        x = n.new('ShaderNodeMath'); x.operation = 'MULTIPLY_ADD'; L.new(a, x.inputs[0]); x.inputs[1].default_value = k; x.inputs[2].default_value = add; made.append(x); return x.outputs['Value']
    def mix(col, other, fac, blend='MIX'):
        x = n.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend; L.new(fac, x.inputs['Factor'])
        if isinstance(col, tuple): x.inputs[6].default_value = (*col, 1.0) if len(col) == 3 else col
        else: L.new(col, x.inputs[6])
        if isinstance(other, tuple): x.inputs[7].default_value = (*other, 1.0) if len(other) == 3 else other
        else: L.new(other, x.inputs[7])
        made.append(x); return x.outputs[2]
    # --- the configuration (research, 30 Dec 2026; the owner: "the masks are correct, what is behind them is not") ---
    # A noise Fac lives in a narrow band about 0.5: every mask stretches it to the full range or its stops are never reached.
    # Three frequencies, in OBJECT coordinates so the bands follow each member's own axis and scale: broad tone (the
    # weathering patches), rings (3 mm), fibres (1 mm). The grain is stretched noise, never a Wave (machined lines).
    def stretch(fac, lo=0.44, hi=0.56):
        x = mapr(fac, lo, hi, 0.0, 1.0); made.append(x.node); return x
    tc = n.new('ShaderNodeTexCoord'); made.append(tc)
    gi = {'x': 0, 'y': 1, 'z': 2}[grain_axis]; across = [i for i in range(3) if i != gi]
    def mapping(across_scale, vec=None):
        mp = n.new('ShaderNodeMapping'); L.new(vec if vec is not None else wcoord.outputs['Vector'], mp.inputs['Vector']); sc = [1.0, 1.0, 1.0]; sc[gi] = 0.06
        for i in across: sc[i] = across_scale
        mp.inputs['Scale'].default_value = sc; made.append(mp); return mp
    # a little wander of the lines themselves: 4 mm of low-frequency noise added to the coordinates before the stretch
    wcoord = n.new('ShaderNodeVectorMath'); wcoord.operation = 'ADD'; made.append(wcoord)
    wn2 = noise(6.0, 2.0, 0.5, tc.outputs['Object']); ws = n.new('ShaderNodeVectorMath'); ws.operation = 'SCALE'; L.new(wn2.outputs['Color'], ws.inputs[0]); ws.inputs['Scale'].default_value = 0.004; made.append(ws)
    L.new(tc.outputs['Object'], wcoord.inputs[0]); L.new(ws.outputs['Vector'], wcoord.inputs[1])
    # rings: latewood dark, earlywood pale (the two poles of fresh oak, photo-calibrated, the pale pole lifted for sun)
    gn = noise(14.0, 7.0, 0.65, mapping(22.0).outputs['Vector']); gn.inputs['Distortion'].default_value = 0.0   # a Distortion on a heavily stretched lookup smears the 3 mm bands into 3 cm blobs (probe, 30 Dec): clean lines instead, the warp comes from the geometry
    gramp = n.new('ShaderNodeValToRGB'); L.new(gn.outputs['Fac'], gramp.inputs['Fac']); made.append(gramp)
    gramp.color_ramp.elements[0].position = 0.36; gramp.color_ramp.elements[0].color = (0.085, 0.042, 0.019, 1.0)
    gramp.color_ramp.elements[1].position = 0.66; gramp.color_ramp.elements[1].color = (0.30, 0.19, 0.11, 1.0)
    c = gramp.outputs['Color']
    # fibres: a finer pass multiplied on top (dark streaks along the grain)
    fn = noise(14.0, 8.0, 0.7, mapping(70.0).outputs['Vector']); fr = mapr(fn.outputs['Fac'], 0.35, 0.65, 0.72, 1.0)
    fcol = n.new('ShaderNodeCombineColor'); L.new(fr, fcol.inputs[0]); L.new(fr, fcol.inputs[1]); L.new(fr, fcol.inputs[2]); made.append(fcol)
    fmix = n.new('ShaderNodeMix'); fmix.data_type = 'RGBA'; fmix.blend_type = 'MULTIPLY'; L.new(c, fmix.inputs[6]); L.new(fcol.outputs['Color'], fmix.inputs[7]); fmix.inputs['Factor'].default_value = 0.6; made.append(fmix); c = fmix.outputs[2]
    # the weathering layer is a MASK with one knob: silver-grey sits over the grain where a broad noise (one or two patches a
    # board) plus the up-facing normal say so; under it the grain's contrast falls, as it does on real weathered oak
    up = mapr(nrm.outputs['Z'], -0.2, 0.9, 0.4, 1.0)
    mpw = n.new('ShaderNodeMapping'); L.new(tc.outputs['Object'], mpw.inputs['Vector']); mpw.inputs['Scale'].default_value = (2.5, 2.5, 2.5); made.append(mpw)
    wn = noise(1.0, 3.0, 0.5, mpw.outputs['Vector']); wx = stretch(wn.outputs['Fac'], 0.47, 0.53)   # a hard-ish edge: bare patches where the grain shows in full, silver patches where it does not (a soft mask at 0.75 everywhere made every up face one flat grey)
    sm = n.new('ShaderNodeMath'); sm.operation = 'MULTIPLY'; L.new(wx, sm.inputs[0]); L.new(up, sm.inputs[1]); made.append(sm)
    silv = mul(sm.outputs['Value'], silver)
    c = mix(c, (0.36, 0.345, 0.32), silv)
    # torn: the inner surfaces the SDF cut expose (attribute 'torn' from BL_WoodWear) are fresh wood, pale, with the grain
    at = n.new('ShaderNodeAttribute'); at.attribute_name = 'torn'; made.append(at)
    c = mix(c, (0.46, 0.30, 0.16), mul(at.outputs['Fac'], 0.85))
    # the grain valleys, in world space as before: dark latewood lines
    sv = n.new('ShaderNodeVectorMath'); sv.operation = 'MULTIPLY'; L.new(geo.outputs['Position'], sv.inputs[0]); sv.inputs[1].default_value = (40.0, 40.0, 2.0) if grain_axis == 'z' else (2.0, 40.0, 40.0); made.append(sv)
    # biota.algae: a thin green film, in sparse patches on the up faces within 0.6 m of the ground (a 50 percent film everywhere
    # on every up face buried the grain of the treads under blue-green blobs: probe, 30 Dec)
    an = noise(9.0, 6.0, 0.7); am = mapr(an.outputs['Fac'], 0.60, 0.74, 0.0, 1.0)
    low = mapr(sep.outputs['Z'], ground_z + 0.6, ground_z + 0.05, 0.0, 1.0)
    af = n.new('ShaderNodeMath'); af.operation = 'MULTIPLY'; L.new(am, af.inputs[0]); L.new(up, af.inputs[1]); made.append(af)
    alg = n.new('ShaderNodeMath'); alg.operation = 'MULTIPLY'; L.new(af.outputs['Value'], alg.inputs[0]); L.new(low, alg.inputs[1]); made.append(alg)
    c = mix(c, (0.28, 0.33, 0.20), mul(alg.outputs['Value'], algae * 0.45))
    # grain.checks: dark lines along the grain, strongest at the ends (ends are where a board dries first)
    ck = noise(1.0, 2.0, 0.5, sv.outputs['Vector']); cm = mapr(ck.outputs['Fac'], 0.62, 0.70, 0.0, 1.0)
    c = mix(c, (0.06, 0.05, 0.04), mul(cm, 0.8))
    # damp.rising: dark and rotting within 0.3 m of the ground
    d = mapr(sep.outputs['Z'], ground_z + 0.32, ground_z - 0.05, 0.0, 1.0)
    c = mix(c, (0.16, 0.13, 0.10), d)
    # wear.contact: polish at hand height (darker, the wax of hands)
    h1 = mapr(sep.outputs['Z'], hand[0] - 0.1, hand[0] + 0.08, 0.0, 1.0); h2 = mapr(sep.outputs['Z'], hand[1] + 0.1, hand[1] - 0.05, 0.0, 1.0)
    hf = n.new('ShaderNodeMath'); hf.operation = 'MULTIPLY'; L.new(h1, hf.inputs[0]); L.new(h2, hf.inputs[1]); made.append(hf)
    c = mix(c, (0.30, 0.22, 0.14), mul(hf.outputs['Value'], 0.35))
    L.new(c, b.inputs['Base Color'])
    # one mask drives three inputs: roughness (bare grain 0.55, weathered 0.9, torn and polished smoother, damp darker and wetter)
    def madd(v, k, base):
        x = n.new('ShaderNodeMath'); x.operation = 'MULTIPLY_ADD'; L.new(v, x.inputs[0]); x.inputs[1].default_value = k
        if hasattr(base, 'links'): L.new(base, x.inputs[2])
        else: x.inputs[2].default_value = base
        made.append(x); return x.outputs['Value']
    rough = madd(silv, 0.35, 0.55); rough = madd(at.outputs['Fac'], -0.12, rough); rough = madd(d, -0.4, rough); rough = madd(hf.outputs['Value'], -0.08, rough)
    L.new(rough, b.inputs['Roughness'])
    if b.inputs.get('Coat Weight'):
        baret = n.new('ShaderNodeMath'); baret.operation = 'SUBTRACT'; baret.inputs[0].default_value = 1.0; L.new(silv, baret.inputs[1]); made.append(baret)
        coat = madd(hf.outputs['Value'], 0.15, mul(baret.outputs['Value'], 0.0))
        coat2 = n.new('ShaderNodeMath'); coat2.operation = 'MULTIPLY'; L.new(coat, coat2.inputs[0]); L.new(baret.outputs['Value'], coat2.inputs[1]); made.append(coat2)
        L.new(coat2.outputs['Value'], b.inputs['Coat Weight'])

    frame('grounding: grain (rings, fibres), silver layer, torn, algae, checks, damp, polish, roughness, coat', [geo, sep, nrm] + made)
    print('GROUNDING wood_weathering', mat_name, len(made), 'nodes', flush=True)
    return m


def ground_stair(scene):
    """The proof: the stair gets its nails; the decks their screws; the posts their bolts; the wood its weather."""
    fix_nails_stair(scene)
    fix_screws_deck(scene, 'P_plank_porch_deck_f5'); fix_screws_deck(scene, 'P_plank_side_deck_f5')
    for p in ('post1', 'post2', 'post3'):
        fix_bolt_post(scene, p, (0, -1, 0), 1.51 - 0.12)
    wood_weathering('own_wood_v', grain_axis='z', ground_z=0.0)
    wood_weathering('own_wood_x', grain_axis='x', ground_z=1.25)
    wood_weathering('own_deck_grey', grain_axis='x', ground_z=1.25, algae=0.6)
    # the treads' grain runs along x: the stair gets its own copy of the wood material
    st = scene.objects['steps']; m2 = bpy.data.materials.get('own_wood_v_steps') or bpy.data.materials['own_wood_v'].copy(); m2.name = 'own_wood_v_steps'; st.data.materials.clear(); st.data.materials.append(m2)
    wood_weathering('own_wood_v_steps', grain_axis='x', ground_z=0.0, algae=0.5)
    # the same network sets 'own_timber' on the rail, the balusters and the stringers: the same weathering, the grain along z (the balusters)
    if bpy.data.materials.get('own_timber'): wood_weathering('own_timber', grain_axis='z', ground_z=0.0, algae=0.5)