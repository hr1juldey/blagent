"""Parametric part families for the film blockout - real geometry, not boxes.
Each part gets its parameters in the object name, like the reference blend:
  ('lathe', profile_id, height, radius) etc. Run: .venv/bin/python scripts/film_parts.py (smoke test)."""
import bpy, bmesh, math
from mathutils import Vector

def _mesh_from_bm(name, bm):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.update(); return me

def lathe(name, profile, segments=24, cap_bottom=True, cap_top=True):
    """Revolve [(r, z), ...] about Z. profile from bottom to top."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bottom: bm.faces.new(list(reversed(rings[0])))
    if cap_top: bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return _mesh_from_bm(name, bm)

def tube(name, pts, radius, segments=10, caps=True):
    """Sweep a circle along a polyline pts=[Vector,...]."""
    bm = bmesh.new(); rings = []
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)])
        if d.length < 1e-6: d = Vector((0, 0, 1))
        d.normalize()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.99 else Vector((1, 0, 0))
        x = d.cross(up).normalized(); y = d.cross(x).normalized()
        rings.append([bm.verts.new(p + radius * (math.cos(2 * math.pi * i / segments) * x + math.sin(2 * math.pi * i / segments) * y)) for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return _mesh_from_bm(name, bm)

def slab(name, w, h, d, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * w, v.co.y * h, v.co.z * d))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=bevel, segments=1, affect='EDGES')
    return _mesh_from_bm(name, bm)

def leaf_card(name, w=0.25, h=0.4, n=6, seed=1):
    """A clump of n quads scattered on a small dome - blockout foliage."""
    import random as _r
    r = _r.Random(seed); bm = bmesh.new()
    for _ in range(n):
        a = r.uniform(0, 2 * math.pi); t = r.uniform(0.1, 0.9); rad = 0.5 * math.sqrt(t)
        c = Vector((rad * math.cos(a) * 1.2, rad * math.sin(a) * 1.2, r.uniform(-0.25, 0.25)))
        nrm = Vector((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), r.uniform(0.5, 1))).normalized()
        side = nrm.cross(Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))).normalized()
        up = side.cross(nrm).normalized()
        v = [bm.verts.new(c + side * sx * w / 2 + up * sy * h / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new(v)
    return _mesh_from_bm(name, bm)

def stone_material(name, base=(0.38, 0.33, 0.27), rough=0.75, wet=0.25, scale=8.0):
    """Procedural stone: noise colour variation + bump + wet patches lowering roughness."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    tex = nt.nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = scale; tex.inputs['Detail'].default_value = 6.0
    ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.inputs['To Min'].default_value = 0.6; ramp.inputs['To Max'].default_value = 1.15
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.inputs['A'].default_value = (*base, 1)
    nt.links.new(tex.outputs['Fac'], ramp.inputs['Value']); nt.links.new(tex.outputs['Fac'], mix.inputs['Factor'])
    mix.inputs['B'].default_value = (min(1, base[0] * 1.5), min(1, base[1] * 1.5), min(1, base[2] * 1.5), 1)
    nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.35
    nt.links.new(tex.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = max(0.05, rough - wet); rr.inputs['To Max'].default_value = rough
    nt.links.new(tex.outputs['Fac'], rr.inputs['Value']); nt.links.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    return m

if __name__ == '__main__':
    prof = [(0.16, 0.0), (0.20, 0.05), (0.12, 0.12), (0.10, 0.5), (0.16, 0.62), (0.11, 0.7), (0.13, 1.0)]
    m1 = lathe('baluster', prof); m2 = tube('rail', [Vector((0, 0, 0)), Vector((1.5, 0, 0.02)), Vector((3, 0, 0))], 0.03, segments=12)
    m3 = slab('step', 2.0, 0.5, 0.3, bevel=0.02); m4 = leaf_card('clump')
    mat = stone_material('stone_test')
    for me in (m1, m2, m3, m4):
        me.materials.append(mat)
        print('PART %-10s verts %4d faces %4d' % (me.name, len(me.vertices), len(me.polygons)))
