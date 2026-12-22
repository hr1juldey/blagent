"""cloth_drape.py: a DRAPE verb for the harness (runs inside Blender via the cli-anything backend).

One cloth: a grid pinned along its top edge (or at its top corners) to a line, simulated by stepping frames, the draped
mesh saved as an asset library and rendered in colour. Generic: every parameter comes from a JSON job file.

  job = {"out_dir": DIR, "name": "a070_cloth_red", "width": 0.70, "height": 1.10, "line_z": 1.50,
         "pin": "top_edge" | "top_corners", "colour": [0.75, 0.08, 0.10], "cell": 0.015, "frames": 90,
         "bending": 2.0, "mass": 0.25, "seed": 3, "tilt_deg": 0.0, "corner_pin_width": 0.06}
Writes: out_dir/name.blend (library: the draped mesh object + its material), name_front.png, name_side.png,
name_3q.png, name_3q_shaded.png, name.json (bounds, verts, fold metric, render checks). Prints one JSON line "=== DRAPE ...".
"""
import json
import math
import os
import random

import bpy
from mathutils import Vector

JOB = json.load(open(os.path.expanduser("~/.cache/cli-anything-blender/drape_job.json")))
OUT = JOB["out_dir"]
os.makedirs(OUT, exist_ok=True)
NAME = JOB["name"]
W, H, ZL = JOB["width"], JOB["height"], JOB["line_z"]
CELL = JOB.get("cell", 0.015)
COLOUR = JOB.get("colour", [0.7, 0.7, 0.7])
FRAMES = JOB.get("frames", 90)
random.seed(JOB.get("seed", 3))

# fresh scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.render.fps = 1, FRAMES, 24

# cloth grid in WORLD coordinates at unit scale (the sim runs at the wrong scale otherwise)
nx = max(6, int(round(W / CELL)))
ny = max(6, int(round(H / CELL)))
bpy.ops.mesh.primitive_grid_add(x_subdivisions=nx, y_subdivisions=ny, size=1.0, location=(0, 0, 0))
cloth = bpy.context.active_object
cloth.name = NAME
cloth.scale = (W, H, 1.0)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
# the grid lies in XY; stand it up: Y becomes Z, hanging from the line at ZL down to ZL-H
me = cloth.data
for v in me.vertices:
    x, y = v.co.x, v.co.y
    v.co = Vector((x, 0.0, ZL - (H / 2.0 - y)))
tilt = math.radians(JOB.get("tilt_deg", 0.0))
if tilt:
    for v in me.vertices:  # a slight tilt so the drape is not perfectly symmetric
        v.co.y = v.co.x * math.tan(tilt)
# pin group
vg = cloth.vertex_groups.new(name="pin")
pin = JOB.get("pin", "top_edge")
cw = JOB.get("corner_pin_width", 0.06)
idx = []
for v in me.vertices:
    top = abs(v.co.z - ZL) < 1e-4
    if pin == "top_edge":
        if top:
            idx.append(v.index)
    else:
        if top and (abs(v.co.x) > W / 2.0 - cw):
            idx.append(v.index)
vg.add(idx, 1.0, "REPLACE")
assert len(idx) >= 2, "pin group empty"

# line (collision) and floor
bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=W + 0.4, location=(0, 0, ZL), rotation=(0, math.pi / 2, 0))
line = bpy.context.active_object
line.name = NAME + "_line"
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
floor = bpy.context.active_object
floor.name = "floor"
for c in (line, floor):
    col = c.modifiers.new("Collision", "COLLISION")
    if hasattr(c, "collision"):
        if hasattr(c.collision, "thickness_outer"):
            c.collision.thickness_outer = 0.003

# cloth modifier
cm = cloth.modifiers.new("Cloth", "CLOTH")
cs = cm.settings
for k, val in (("quality", 15), ("mass", JOB.get("mass", 0.25)), ("air_damping", 2.0), ("time_scale", 1.0),
               ("vertex_group_mass", "pin"), ("pin_stiffness", 1.0), ("tension", 15), ("compression", 15),
               ("shear", 5), ("bending", JOB.get("bending", 2.0)), ("distance_min", 0.004), ("self_distance_min", 0.006),
               ("use_internal_springs", False), ("effector_weights_all", True)):
    if hasattr(cs, k):
        try:
            setattr(cs, k, val)
        except Exception as e:
            print("skip", k, repr(e))
if hasattr(cm, "collision_settings") and hasattr(cm.collision_settings, "use_collision"):
    cm.collision_settings.use_collision = True
    cm.collision_settings.distance_min = 0.004
    cm.collision_settings.use_self_collision = True
    cm.collision_settings.self_distance_min = 0.006

# simulate by stepping frames
dg = bpy.context.evaluated_depsgraph_get()
trace = []
for f in range(1, FRAMES + 1):
    sc.frame_set(f)
    if f % 15 == 0 or f == 1:
        ev = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = ev.to_mesh()
        zs = [cloth.matrix_world @ v.co for v in m.vertices]
        trace.append([f, round(min(p.z for p in zs), 3), round(max(p.z for p in zs), 3), round(min(p.y for p in zs), 3), round(max(p.y for p in zs), 3)])
        ev.to_mesh_clear()
sc.frame_set(FRAMES)
ev = cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
draped = bpy.data.meshes.new_from_object(ev)
pts = [v.co.copy() for v in draped.vertices]
b = {"x": [round(min(p.x for p in pts), 3), round(max(p.x for p in pts), 3)], "y": [round(min(p.y for p in pts), 3), round(max(p.y for p in pts), 3)],
     "z": [round(min(p.z for p in pts), 3), round(max(p.z for p in pts), 3)], "verts": len(pts)}
ys = [p.y for p in pts]
mean_y = sum(ys) / len(ys)
b["fold_amp_mm"] = round(1000 * (max(ys) - min(ys)) / 2, 1)
b["y_std_mm"] = round(1000 * math.sqrt(sum((y - mean_y) ** 2 for y in ys) / len(ys)), 1)

# the draped object: mesh replaced, no modifiers, smooth, coloured
cloth.modifiers.clear()
old = cloth.data
cloth.data = draped
for p in draped.polygons:
    p.use_smooth = True
mat = bpy.data.materials.new(NAME + "_mat")
mat.use_nodes = True
mat.diffuse_color = (COLOUR[0], COLOUR[1], COLOUR[2], 1.0)
if mat.node_tree:
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (COLOUR[0], COLOUR[1], COLOUR[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
draped.materials.clear()
draped.materials.append(mat)
bpy.data.meshes.remove(old)

# save the library (object + material only; the line and floor are not part of the asset)
for c in (line, floor):
    bpy.data.objects.remove(c, do_unlink=True)
lib = os.path.join(OUT, NAME + ".blend")
if os.path.exists(lib):
    os.remove(lib)
bpy.data.libraries.write(lib, {cloth, mat}, fake_user=True)

# renders in colour (Workbench, material colour)
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "MATERIAL"
sh.show_shadows = True
sh.show_cavity = True
sc.display.render_aa = "8"
sc.render.resolution_x = sc.render.resolution_y = 480
sc.world = sc.world or bpy.data.worlds.new("W")
sc.world.color = (0.02, 0.02, 0.02)
cam_data = bpy.data.cameras.new("drape_cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("drape_cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
c = Vector(((b["x"][0] + b["x"][1]) / 2, mean_y, (b["z"][0] + b["z"][1]) / 2))
size = Vector((b["x"][1] - b["x"][0], b["y"][1] - b["y"][0], b["z"][1] - b["z"][0]))
md = max(size)
cam_data.ortho_scale = md * 1.25
checks = {}
views = {"front": Vector((0, -1, 0.05)), "side": Vector((1, -0.05, 0.05)), "3q": Vector((0.7, -1, 0.3)), "3q_shaded": Vector((0.7, -1, 0.3))}
for vname, d in views.items():
    d = d.normalized()
    cam.location = c + d * (md * 3 + 0.5)
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    path = os.path.join(OUT, "%s_%s.png" % (NAME, vname))
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = list(img.pixels)
    n = len(px) // 4
    # object pixels = brighter than the dark background
    bright = sum(1 for i in range(0, len(px), 4 * 7) if px[i] + px[i + 1] + px[i + 2] > 0.25)
    checks[vname] = round(bright / (n / 7), 3)
    bpy.data.images.remove(img)
res = {"name": NAME, "bounds": b, "pin": pin, "pinned_verts": len(idx), "trace": trace, "render_obj_fraction": checks, "library": lib}
json.dump(res, open(os.path.join(OUT, NAME + ".json"), "w"), indent=1)
print("=== DRAPE " + json.dumps(res))
