import bpy, json, os
from mathutils import Vector, Matrix
import os
_HERE = globals().get('__file__')            # absent when a snippet is exec'd (lane.py, the tests): the repo root is the cwd then
_ROOT = os.environ.get('HITCH_ROOT') or (_HERE and os.path.join(os.path.dirname(os.path.abspath(_HERE)), '..', '..', '..', '..')) or os.getcwd()
ROOM = os.path.join(_ROOT, 'out', 'room')

def _axes(kind, normal, along):
    """x across (w), y depth (d, along the normal), z height (h): a face's u, normal and v; an edge's or a vertex's world axes"""
    if kind == 'face':
        x = Vector(along).normalized(); y = Vector(normal).normalized(); z = x.cross(y).normalized() * -1.0
        return x, y, z
    return Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

def _box(name, size, axes, centre, color, props):
    w, h, d = size; me = bpy.data.meshes.new(name)
    x, y, z = w / 2, d / 2, h / 2
    verts = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(verts, [], faces); me.update()
    col = color or '#888888'; rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    mat = bpy.data.materials.get('Room_' + col) or bpy.data.materials.new('Room_' + col); mat.diffuse_color = (*rgb, 1.0); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.data.scenes['Room'].collection.objects.link(ob)
    ax, ay, az = axes
    ob.matrix_world = Matrix(((ax.x, ay.x, az.x, centre[0]), (ax.y, ay.y, az.y, centre[1]), (ax.z, ay.z, az.z, centre[2]), (0, 0, 0, 1)))
    for k, v in props.items(): ob[k] = v
    return ob

def apply_placements(placements):
    """placements: [{id, kind, on, asset, position, normal, along, size [w, h, d], color}] -> a box per placement at real
    dimensions. A face's point is the part's CENTRE on the face (u, v), its depth going out along the normal; an edge's or a
    vertex's point is its foot. Every part carries 'on' (its element) and 'asset' (its kind), so organize() can file it."""
    made = []
    for p in placements:
        name = 'P_' + p['id']
        old = bpy.data.objects.get(name)
        if old: bpy.data.objects.remove(old, do_unlink=True)
        kind = p.get('kind', 'face'); ax, ay, az = _axes(kind, p.get('normal') or [0, 0, 1], p.get('along') or [1, 0, 0])
        if kind == 'face': centre = Vector(p['position']) + ay * (p['size'][2] / 2)
        else: centre = Vector(p['position']) + Vector((0, 0, p['size'][2] / 2))
        _box(name, p['size'], (ax, ay, az), centre, p.get('color'), props=dict(on=p.get('on', ''), asset=p.get('asset') or p['id'].split('_')[0], kind=kind))
        made.append(name)
    return made
