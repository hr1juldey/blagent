"""Swap one object's mesh in place from a .blend built by the background worker."""
import bpy

def load_mesh(path, name):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.meshes = [name]
    return dst.meshes[0]

def check(obj, mesh):
    """Return what a swap would lose. Empty list = safe."""
    lost = []
    if obj.data.shape_keys and not mesh.shape_keys:
        lost.append("shape_keys")
    probe = bpy.data.objects.new("_probe", mesh)
    have = {g.name for g in probe.vertex_groups} | {a.name for a in mesh.attributes}
    bpy.data.objects.remove(probe)
    lost += [f"vertex_group:{g.name}" for g in obj.vertex_groups if g.name not in have]
    return lost

def swap(obj, mesh):
    old = obj.data
    mats = [(s.link, s.material) for s in obj.material_slots]
    obj.data = mesh
    for i, (link, mat) in enumerate(mats):
        if link == "DATA" and mat:
            while len(mesh.materials) <= i:
                mesh.materials.append(None)
            mesh.materials[i] = mat
    name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
        mesh.name = name
