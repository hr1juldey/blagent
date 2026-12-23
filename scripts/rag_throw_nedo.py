"""
rag_throw_nedo.py  --  OWNER 23 Dec: plain cloth, thrown onto a bucket with NeDO (faster than Blender's cloth).
A rag is a flat quad sheet released ABOVE a cylinder collider (the bucket, an invisible shell in the room) over a
floor collider, tilted and off-centre so it lands unevenly and drapes over the rim.  Baked under gravity, the last
frame is frozen to a plain mesh and written to a library for the room.

Run:  cd ~/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run --no-project python scripts/cloth_drape_run.py --job=<job.json> --script=rag_throw_nedo.py
Job (~/.cache/cli-anything-blender/drape_job.json):
  {"out_dir": DIR, "name": "rag_pink_v1", "cell": 0.012, "frames": 50, "substeps": 6, "self_collision": true,
   "friction": 0.9, "seed": 3, "perturb": 0.004,
   "bucket": {"centre": [0, 0, 0.15], "radius": 0.19, "height": 0.30},          # the bucket proxy: a cylinder collider
   "bail": {"radius": 0.17, "wire": 0.0025, "axis_deg": 0},                     # the standing wire handle as a collider (its arc in the plane across `axis_deg`)
   "rag": {"width": 0.46, "depth": 0.36, "colour": [0.55, 0.27, 0.31], "tilt_deg": 28, "yaw_deg": 20, "drop": 0.32, "offset": [0.06, -0.04]}}
"""
import json
import math
import os
import random
import time

import bpy
import bmesh
from mathutils import Vector, Euler

JOB = json.load(open(os.path.expanduser("~/.cache/cli-anything-blender/drape_job.json")))
OUT = JOB["out_dir"]
os.makedirs(OUT, exist_ok=True)
NAME = JOB["name"]
CELL = JOB.get("cell", 0.012)
FRAMES = int(JOB.get("frames", 50))
BK = JOB["bucket"]
RG = JOB["rag"]
random.seed(JOB.get("seed", 3))
T0 = time.time()
LOG = open(os.path.join(OUT, NAME + "_log.txt"), "w")


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.write(s + "\n")
    LOG.flush()


try:
    bpy.ops.preferences.addon_enable(module="bl_ext.user_default.nedo_sim")
except Exception as e:
    log("addon_enable:", repr(e))
assert hasattr(bpy.types.Object, "nedo_obj"), "nedo_sim did not register"
from bl_ext.user_default.nedo_sim.bridge import get_session

for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.render.fps = 1, FRAMES, 24
ns = sc.nedo_scene
ns.bake_mode = "SHAPE_KEYS"
ns.substeps = int(JOB.get("substeps", 6))
ns.gravity = 9.81
ns.enable_self_collision = bool(JOB.get("self_collision", True))
ns.sync_timeline = True
ns.wind_strength = 0.0
session = get_session()
session.reset(sc, restore_meshes=False)

# ------------------------------------------------------------------ colliders: the bucket as a cylinder, the floor
R, H = float(BK["radius"]), float(BK["height"])
cx, cy, cz = BK["centre"]
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=R, radius2=R, depth=H)
for v in bm.verts:
    v.co.z += H / 2.0
me = bpy.data.meshes.new(NAME + "_bucket")
bm.to_mesh(me)
bm.free()
bucket = bpy.data.objects.new(NAME + "_bucket", me)
sc.collection.objects.link(bucket)
bucket.location = (cx, cy, cz - H / 2.0)
bucket.nedo_obj.role = "COLLIDER"
TOP = cz + H / 2.0
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, -0.05))
floor = bpy.context.active_object
floor.name = NAME + "_floor"
floor.scale = (3.0, 3.0, 0.1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
floor.nedo_obj.role = "COLLIDER"
# the bail: a wire handle standing on the rim (OWNER 23 Dec: the cloth must not pass through the handle)
BL = JOB.get("bail") or {}
if BL:
    bpy.ops.mesh.primitive_torus_add(major_radius=float(BL.get("radius", 0.17)), minor_radius=float(BL.get("wire", 0.0025)),
                                     major_segments=64, minor_segments=10, location=(cx, cy, TOP))
    bail = bpy.context.active_object
    bail.name = NAME + "_bail"
    bm = bmesh.new(); bm.from_mesh(bail.data)
    bmesh.ops.delete(bm, geom=[vtx for vtx in bm.verts if vtx.co.y < -1e-4], context="VERTS")   # half the RING (the +y half), never the tube's underside (OWNER 23 Dec: a half circle)
    bm.to_mesh(bail.data); bm.free()
    bail.rotation_euler = (math.radians(90.0), 0.0, math.radians(float(BL.get("axis_deg", 0.0))))   # +y half up to +z: ends on the rim at +-R, apex at TOP + R
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    bail.nedo_obj.role = "COLLIDER"
    log("bail collider r %.3f wire %.4f axis %.0f" % (float(BL.get("radius", 0.17)), float(BL.get("wire", 0.0025)), float(BL.get("axis_deg", 0.0))))

# ------------------------------------------------------------------ the rag: a plain quad sheet, released above and to one side
W, D = float(RG["width"]), float(RG["depth"])
bm = bmesh.new()
nx, ny = max(2, int(round(W / CELL))), max(2, int(round(D / CELL)))
bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=0.5)
for v in bm.verts:
    v.co.x *= W
    v.co.y *= D
perturb = float(JOB.get("perturb", 0.004))
for v in bm.verts:
    v.co.z += perturb * math.sin(v.co.x * 31.0 + v.co.y * 17.0 + JOB.get("seed", 3))
rot = Euler((math.radians(RG.get("tilt_deg", 28.0)), math.radians(RG.get("roll_deg", -8.0)), math.radians(RG.get("yaw_deg", 20.0))), "XYZ").to_matrix()
ox, oy = RG.get("offset", [0.06, -0.04])
for v in bm.verts:
    p = rot @ v.co
    v.co = Vector((cx + ox + p.x, cy + oy + p.y, TOP + float(RG.get("drop", 0.32)) + p.z))
me = bpy.data.meshes.new(NAME + "_rag")
bm.to_mesh(me)
bm.free()
for poly in me.polygons:
    poly.use_smooth = True
rag = bpy.data.objects.new(NAME + "_rag", me)
sc.collection.objects.link(rag)
rag.nedo_obj.role = "CLOTH"
rag.nedo_obj.cloth_preset = "CUSTOM"
st = float(JOB.get("stretch", 60.0))
rag.nedo_obj.tri_ke = st
rag.nedo_obj.tri_ka = st * 2.0
rag.nedo_obj.edge_ke = float(JOB.get("bending", 0.0015))
rag.nedo_obj.density = 0.20
rag.nedo_obj.friction = float(JOB.get("friction", 0.9))
if hasattr(rag.nedo_obj, "cloth_friction"):
    rag.nedo_obj.cloth_friction = float(JOB.get("friction", 0.9))
mat = bpy.data.materials.new(NAME + "_rag_mat")
mat.use_nodes = True
col = RG.get("colour", [0.7, 0.7, 0.7])
mat.diffuse_color = (*col, 1.0)
if mat.node_tree and mat.node_tree.nodes.get("Principled BSDF"):
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = 0.95
me.materials.append(mat)
log("built rag verts %d cell %.3f released z %.3f" % (len(me.vertices), CELL, TOP + float(RG.get("drop", 0.32))))

# ------------------------------------------------------------------ bake
ns.bake_start, ns.bake_end = 1, FRAMES
frames, secs = session.bake_timeline(bpy.context, 1, FRAMES)
log("rag baked %d frames %.1fs" % (frames, secs))
sc.frame_set(FRAMES)
dg = bpy.context.evaluated_depsgraph_get()
m = bpy.data.meshes.new_from_object(rag.evaluated_get(dg))
rag.modifiers.clear()
rag.data = m
if rag.data.shape_keys:
    rag.shape_key_clear()
for poly in m.polygons:
    poly.use_smooth = True
rag.nedo_obj.role = "NONE"
pts = [rag.matrix_world @ v.co for v in m.vertices]
nan = sum(1 for q in pts if q.x != q.x or q.z != q.z)
zs = [q.z for q in pts]
inside = sum(1 for q in pts if math.hypot(q.x - cx, q.y - cy) < R - 0.004 and q.z < TOP - 0.004)   # vertices sunk into the bucket
bounds = {"x": [round(min(q.x for q in pts), 3), round(max(q.x for q in pts), 3)], "y": [round(min(q.y for q in pts), 3), round(max(q.y for q in pts), 3)],
          "z": [round(min(zs), 3), round(max(zs), 3)], "verts": len(pts), "nan": nan, "inside_bucket": inside, "floor_sink_mm": round(1000 * (0.0 - min(zs)), 1)}

# ------------------------------------------------------------------ library + one render
lib = os.path.join(OUT, NAME + ".blend")
if os.path.exists(lib):
    os.remove(lib)
bpy.data.libraries.write(lib, {rag, mat}, fake_user=True)
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "MATERIAL"
sh.show_shadows = True
sh.show_cavity = True
sc.display.render_aa = "8"
sc.render.resolution_x = sc.render.resolution_y = 560
cam_data = bpy.data.cameras.new("rag_cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("rag_cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
c = Vector((cx, cy, TOP * 0.6))
cam_data.ortho_scale = max(W, D) * 1.5
cam.location = c + Vector((0.7, -1, 0.5)).normalized() * 2.0
cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = os.path.join(OUT, NAME + "_3q.png")
bpy.ops.render.render(write_still=True)
res_all = {"name": NAME, "engine": "nedo", "verb": "rag_throw", "bucket": {"centre": BK["centre"], "radius": R, "height": H, "top": TOP},
           "rag": {"bounds": bounds, "object": rag.name, "material": mat.name}, "library": lib, "bake_seconds": round(secs, 1), "total_s": round(time.time() - T0, 1)}
json.dump(res_all, open(os.path.join(OUT, NAME + ".json"), "w"), indent=1)
log("=== RAG " + json.dumps(res_all))
print("=== RAG " + json.dumps(res_all))
