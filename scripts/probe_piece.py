"""Probe: why does an OBJ pattern piece explode (NaN) on the rope while grid cloths do not?
Runs inside Blender via cloth_drape_run.py (--script=probe_piece.py). Builds the folded front piece exactly as
cloth_drape_nedo_v11.build_piece does, then bakes short runs under several conditions and reports NaN / bounds."""
import json, math, sys, os, time, collections
import bpy, bmesh
from mathutils import Vector

JOB = json.load(open(os.path.expanduser("~/.cache/cli-anything-blender/drape_job.json")))
NAME = "probe_piece"
OBJ = JOB["cloths"][0]["obj"]
CELL = float(JOB.get("cell", 0.012))
OUT = JOB["out_dir"]
LOG = open(os.path.join(OUT, "probe_piece_log.txt"), "w")

def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.write(s + "\n")
    LOG.flush()

bpy.ops.preferences.addon_enable(module="bl_ext.user_default.nedo_sim")
assert hasattr(bpy.types.Object, "nedo_obj"), "nedo_sim did not register"
from bl_ext.user_default.nedo_sim.bridge import get_session
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end, sc.render.fps = 1, 30, 24
ns = sc.nedo_scene
ns.bake_mode = "SHAPE_KEYS"
ns.substeps = int(JOB.get("substeps", 4))
ns.gravity = 9.81
ns.sync_timeline = True
ns.wind_strength = 0.0
session = get_session()
session.reset(sc, restore_meshes=False)
RROPE = float(JOB["rope"].get("radius", 0.004))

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
    ob.nedo_obj.pin_group = ""
    ob.nedo_obj.pin_mode = "HARD"

def folded(subdiv, perturb, fold_clear, zr0=1.5):
    verts, faces = [], []
    for line in open(OBJ):
        if line.startswith("v "):
            _, x, y, _z = line.split()
            verts.append((float(x), float(y)))
        elif line.startswith("f "):
            faces.append(tuple(int(i) - 1 for i in line.split()[1:]))
    rt = RROPE + fold_clear
    xc, fold = -0.44, 0.0
    ys = [v[1] for v in verts]
    y_mid = (min(ys) + max(ys)) / 2.0
    out = []
    for (px, py) in verts:
        xw = xc + (py - y_mid)
        u = px - fold
        zr = zr0
        if abs(u) >= rt:
            co = Vector((xw, -rt if u > 0 else rt, zr - abs(u)))
        else:
            th = math.pi * (u + rt) / (2 * rt)
            co = Vector((xw, -rt * math.cos(th), zr + rt * math.sin(th)))
        if abs(u) > 2 * CELL and perturb:
            depth = min(1.0, abs(u) / 0.3)
            co.y += perturb * math.sin(py * 37.0 + 3) * (0.3 + 0.7 * depth) * (1 if u > 0 else -1)
            co.y += perturb * 0.5 * math.sin(co.z * 23.0 + xw * 11.0) * (1 if u > 0 else -1)
        out.append(tuple(co))
    me = bpy.data.meshes.new(NAME)
    me.from_pydata(out, [], faces)
    me.update()
    if subdiv:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=subdiv, use_grid_fill=True, smooth=0.0)
        bm.to_mesh(me)
        bm.free()
        me.update()
    ob = bpy.data.objects.new(NAME, me)
    sc.collection.objects.link(ob)
    return ob

def stats(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    bad = sum(1 for v in me.vertices if any(math.isnan(c) for c in v.co))
    r = "nan=%d x[%.2f %.2f] y[%.2f %.2f] z[%.2f %.2f]" % (bad, min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
    ob.evaluated_get(dg).to_mesh_clear()
    return r

ob0 = folded(1, 0.0, 0.004)
L = [(ob0.data.vertices[e.vertices[0]].co - ob0.data.vertices[e.vertices[1]].co).length for e in ob0.data.edges]
log("edges", len(L), "min %.4f max %.4f mean %.4f" % (min(L), max(L), sum(L) / len(L)))
cnt = collections.Counter(tuple(round(c, 5) for c in v.co) for v in ob0.data.vertices)
log("coincident verts", sum(1 for k, n in cnt.items() if n > 1), "verts", len(ob0.data.vertices), "faces", len(ob0.data.polygons))
bpy.data.objects.remove(ob0, do_unlink=True)

bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
floor = bpy.context.active_object
floor.nedo_obj.role = "COLLIDER"
bpy.ops.mesh.primitive_cylinder_add(radius=RROPE, depth=1.8, location=(0, 0, 1.5), rotation=(0, math.pi / 2, 0))
tube = bpy.context.active_object
tube.nedo_obj.role = "COLLIDER"

for label, subdiv, perturb, selfc, use_tube, frames in [
    ("A subdiv1 perturb0 selfoff tube", 1, 0.0, False, True, 30),
    ("B subdiv1 perturb.005 selfoff tube", 1, 0.005, False, True, 30),
    ("C subdiv0 perturb0 selfoff tube", 0, 0.0, False, True, 30),
    ("D subdiv1 perturb0 selfoff NOTUBE", 1, 0.0, False, False, 30),
    ("E subdiv1 perturb0 selfON tube", 1, 0.0, True, True, 30),
]:
    tube.hide_viewport = not use_tube
    tube.hide_render = not use_tube
    ns.enable_self_collision = selfc
    session.reset(sc, restore_meshes=False)
    ob = folded(subdiv, perturb, 0.004)
    set_cloth(ob, 60.0, 0.0015, 0.20, 0.9)
    log(label, "start", stats(ob))
    t = time.time()
    sc.frame_set(1)
    for f in range(2, frames + 1):
        sc.frame_set(f)
    log(label, "end %d frames %.1fs" % (frames, time.time() - t), stats(ob))
    bpy.data.objects.remove(ob, do_unlink=True)
log("DONE")
