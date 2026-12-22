"""cloth_stack_nedo.py: a FOLD-AND-REST verb with NeDO: cloth pieces folded flat (two layers joined by a rounded fold edge),
laid on a box support (a table top) and baked under gravity so the stack settles, sags over an edge and creases.

Job (~/.cache/cli-anything-blender/drape_job.json):
  {"out_dir": DIR, "name": "table_stack_v1", "cell": 0.012, "frames": 40, "self_collision": true, "friction": 0.9,
   "stretch": 60.0, "bending": 0.0015, "perturb": 0.002, "seed": 3,
   "support": {"centre": [0, 0, 0.375], "size": [0.5, 0.7, 0.75]},          # the table as a box collider; the cloth rests on its top
   "cloths": [{"name": "navy", "obj": DIR/pieces/rect_045x070.obj, "x": 0.0, "y": 0.0, "fold_axis": "x", "fold": 0.225,
               "gap": 0.004, "lift": 0.0, "colour": [0.10, 0.12, 0.25]}, ...]}
Each piece is a flat rectangle pattern; it is folded at pattern coordinate `fold` along `fold_axis`: the half beyond the fold is
mirrored back over the fold and stacked above the other half (two layers `2*gap` apart, joined by a rounded fold edge), the
whole piece lying on the support top + gap + lift.  Owner (binding): folded cloth, quad geometry, simulated, never sculpted.
Writes out_dir/name.blend (draped cloths + materials), <name>_<view>.png, name.json; prints "=== STACK {...}".
"""
import json
import math
import os
import random
import time

import bpy
from mathutils import Vector

JOB = json.load(open(os.path.expanduser("~/.cache/cli-anything-blender/drape_job.json")))
OUT = JOB["out_dir"]
os.makedirs(OUT, exist_ok=True)
NAME = JOB["name"]
CELL = JOB.get("cell", 0.012)
FRAMES = int(JOB.get("frames", 40))
SUP = JOB.get("support") or {}
CLOTHS = JOB.get("cloths") or []
assert SUP.get("size") and CLOTHS, "a job needs a support box and at least one cloth"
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
assert hasattr(bpy.types.Object, "nedo_obj"), "nedo_sim did not register (not installed for this Blender?)"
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


def set_cloth(ob, stretch, bending, density, friction):
    ob.nedo_obj.role = "CLOTH"
    ob.nedo_obj.cloth_preset = "CUSTOM"
    ob.nedo_obj.tri_ke = float(stretch)
    ob.nedo_obj.tri_ka = float(stretch) * 2.0
    ob.nedo_obj.edge_ke = float(bending)
    ob.nedo_obj.density = float(density)
    ob.nedo_obj.friction = float(friction)
    if hasattr(ob.nedo_obj, "cloth_friction"):
        ob.nedo_obj.cloth_friction = float(friction)


def evaluated_mesh(ob, frame):
    sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    return bpy.data.meshes.new_from_object(ev), ob.matrix_world.copy()


def make_material(name, rgb, rough=0.9):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
            bsdf.inputs["Roughness"].default_value = rough
    return mat


# ------------------------------------------------------------------ support box + floor
bpy.ops.mesh.primitive_cube_add(size=1.0, location=tuple(SUP["centre"]))
box = bpy.context.active_object
box.name = NAME + "_support"
box.scale = (SUP["size"][0], SUP["size"][1], SUP["size"][2])
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
box.nedo_obj.role = "COLLIDER"
TOP = float(SUP["centre"][2]) + float(SUP["size"][2]) / 2.0
log("support top z %.3f" % TOP)

# ------------------------------------------------------------------ flat-folded pieces on the support
RT = 0.006  # fold edge radius


def build_folded(c):
    import bmesh
    me = bpy.data.meshes.new(NAME + "_" + c["name"])
    # load the pattern OBJ
    verts, faces = [], []
    for line in open(c["obj"]):
        if line.startswith("v "):
            _, x, y, _ = line.split()[:4]
            verts.append((float(x), float(y)))
        elif line.startswith("f "):
            faces.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    me.from_pydata([(x, y, 0.0) for x, y in verts], [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
    cuts = int(c.get("subdiv", JOB.get("piece_subdiv", 1)))
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    axis = c.get("fold_axis", "x")
    fold = c.get("fold")  # None = a flat sheet (a tablecloth): no fold, laid over the support so the overhang falls down its sides
    if fold is not None:
        fold = float(fold)
    gap = float(c.get("gap", 0.004))
    lift = float(c.get("lift", 0.0))
    xc, yc = float(c.get("x", 0.0)), float(c.get("y", 0.0))
    perturb = float(JOB.get("perturb", 0.002))
    for v in bm.verts:
        if fold is None:
            co = (xc + v.co.x, yc + v.co.y, TOP + gap + lift + perturb * math.sin(v.co.x * 31.0 + v.co.y * 17.0 + JOB.get("seed", 3)))
            v.co = Vector(co)
            continue
        u = (v.co.x - fold) if axis == "x" else (v.co.y - fold)
        au = abs(u)
        if au > RT:
            layer = 0 if u < 0 else 1
            if axis == "x":
                px = v.co.x if layer == 0 else 2.0 * fold - v.co.x
                co = (xc + px, yc + v.co.y, TOP + gap + layer * 2.0 * gap + lift)
            else:
                py = v.co.y if layer == 0 else 2.0 * fold - v.co.y
                co = (xc + v.co.x, yc + py, TOP + gap + layer * 2.0 * gap + lift)
            co = (co[0], co[1], co[2] + perturb * math.sin(co[0] * 31.0 + co[1] * 17.0 + JOB.get("seed", 3)))
        else:
            # the rounded fold edge bulging past the fold line
            t = (u + RT) / (2.0 * RT)
            bulge = math.sqrt(max(RT * RT - u * u, 0.0))
            if axis == "x":
                co = (xc + fold + bulge, yc + v.co.y, TOP + gap + t * 2.0 * gap + lift)
            else:
                co = (xc + v.co.x, yc + fold + bulge, TOP + gap + t * 2.0 * gap + lift)
        v.co = Vector(co)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new("%s_%s" % (NAME, c["name"]), me)
    sc.collection.objects.link(ob)
    set_cloth(ob, JOB.get("stretch", 60.0), JOB.get("bending", 0.0015), 0.20, float(JOB.get("friction", 0.9)))
    mat = make_material(ob.name + "_mat", c.get("colour", [0.7, 0.7, 0.7]))
    me.materials.append(mat)
    return ob, mat


cloths = []
for i, c in enumerate(CLOTHS):
    ob, mat = build_folded(c)
    cloths.append((c, ob, mat))
    log("built", c["name"], "verts", len(ob.data.vertices), "top layer z %.3f" % (TOP + 3 * float(c.get("gap", 0.004)) + float(c.get("lift", 0.0))))

ns.bake_start, ns.bake_end = 1, FRAMES
t = time.time()
frames, secs = session.bake_timeline(bpy.context, 1, FRAMES)
log("stack baked %d cloths %.1fs" % (len(cloths), secs))
final = []
for c, ob, mat in cloths:
    m, mw = evaluated_mesh(ob, FRAMES)
    final.append((c, ob, mat, m, mw, [mw @ v.co for v in m.vertices]))

# ------------------------------------------------------------------ finish: plain meshes, library, renders
results = []
for c, ob, mat, m, mw, pts in final:
    ob.modifiers.clear()
    ob.data = m
    if ob.data.shape_keys:
        ob.shape_key_clear()
    for poly in m.polygons:
        poly.use_smooth = True
    ob.nedo_obj.role = "NONE"
    zs = [q.z for q in pts]
    nan = sum(1 for q in pts if q.x != q.x or q.z != q.z)
    b = {"x": [round(min(q.x for q in pts), 3), round(max(q.x for q in pts), 3)], "y": [round(min(q.y for q in pts), 3), round(max(q.y for q in pts), 3)],
         "z": [round(min(zs), 3), round(max(zs), 3)], "verts": len(pts), "nan": nan,
         "thickness_mm": round(1000 * (max(zs) - min(zs)), 1), "sink_mm": round(1000 * (TOP - min(zs)), 1)}
    results.append({"cloth": c["name"], "object": ob.name, "bounds": b})
box.nedo_obj.role = "NONE"  # kept for the renders, removed before the library write
lib = os.path.join(OUT, NAME + ".blend")
if os.path.exists(lib):
    os.remove(lib)
keep = set(r[1] for r in final) | set(r[2] for r in final)
bpy.data.libraries.write(lib, keep, fake_user=True)

sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "MATERIAL"
sh.show_shadows = True
sh.show_cavity = True
sc.display.render_aa = "8"
sc.render.resolution_x = sc.render.resolution_y = 560
cam_data = bpy.data.cameras.new("stack_cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("stack_cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
views = {"front": Vector((0, -1, 0.25)), "side": Vector((1, -0.05, 0.25)), "3q": Vector((0.7, -1, 0.5)), "3q_shaded": Vector((0.7, -1, 0.5)), "top": Vector((0.05, -0.05, 1))}


def render_set(tag, objs):
    allpts = []
    for o in objs:
        allpts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector((min(p.x for p in allpts), min(p.y for p in allpts), min(p.z for p in allpts)))
    mx = Vector((max(p.x for p in allpts), max(p.y for p in allpts), max(p.z for p in allpts)))
    c = (mn + mx) / 2
    md = max(mx - mn)
    cam_data.ortho_scale = md * 1.15
    checks = {}
    for vname, d in views.items():
        d = d.normalized()
        cam.location = c + d * (md * 3 + 0.5)
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(OUT, "%s_%s.png" % (tag, vname))
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path)
        px = img.pixels[:]
        bg = (px[0], px[1], px[2])
        n = objn = 0
        for i in range(0, len(px), 4 * 5):
            n += 1
            if abs(px[i] - bg[0]) + abs(px[i + 1] - bg[1]) + abs(px[i + 2] - bg[2]) > 0.08:
                objn += 1
        checks[vname] = round(objn / max(n, 1), 3)
        bpy.data.images.remove(img)
    return checks


objs = [r[1] for r in final] + [box]
checks = render_set(NAME, objs)
bpy.data.objects.remove(box, do_unlink=True)
bpy.data.libraries.write(lib, set(r[1] for r in final) | set(r[2] for r in final), fake_user=True)
res_all = {"name": NAME, "engine": "nedo", "verb": "fold_and_rest", "support": {"centre": SUP["centre"], "size": SUP["size"], "top": TOP},
           "cloths": results, "render_obj_fraction": checks, "library": lib, "bake_seconds": round(secs, 1), "total_s": round(time.time() - T0, 1)}
json.dump(res_all, open(os.path.join(OUT, NAME + ".json"), "w"), indent=1)
log("=== STACK " + json.dumps(res_all))
print("=== STACK " + json.dumps(res_all))
