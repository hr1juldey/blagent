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


def wood_weathering(mat_name, grain_axis='z', ground_z=0.0, hand=HAND, algae=0.8, silver=0.75, recipe='oak_weathered'):
    """The family's way in (30 Dec 2026): a recipe and the house's conditions compile to the framed node graph. The hand-built
    chain of 29 and 30 Dec (sun.bleach, valleys, algae, checks, damp, polish, then the research rebuild) now lives as processes
    in hitch/scene/processes/wood.py, in the same order with the same numbers: pixel parity is the acceptance test."""
    from hitch.scene.compile_material import compile as compile_material
    r = compile_material(mat_name, recipe=recipe, cond='house', grain_axis=grain_axis, ground_z=ground_z, hand=tuple(hand), algae=algae, silver=silver)
    print('WEATHERING', r['material'], '<-', r['recipe'], '|', ' '.join(r['processes']), '|', r['nodes'], 'nodes', flush=True)
    return bpy.data.materials[mat_name]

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