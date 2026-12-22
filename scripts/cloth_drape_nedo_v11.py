"""cloth_drape_nedo.py: a DRAPE verb for the harness using the installed NeDO Neural Physics addon (fast, stable).

Runs inside Blender (cli-anything backend, user config, background). One ROPE per call, several cloths on it, parameters
from a JSON job (~/.cache/cli-anything-blender/drape_job.json):
  {"out_dir": DIR, "name": "a070_line", "cell": 0.012, "frames": 60, "passes": 2, "perturb": 0.005, "seed": 3,
   "stretch": 60.0, "bending": 0.0015, "friction": 0.9,
   "rope": {"span": 1.80, "z1": 1.50, "z2": 1.55, "frames": 40, "radius": 0.004},
   "cloths": [{"name": "cloth_red", "x": -0.5, "width": 0.70, "height": 1.10, "colour": [r,g,b], "fullness": 0.15}, ...]}

PHYSICS (owner, binding): "clothes hang OVER the rope like something thrown around a shoulder, a U shape around the
catenary, held by friction; not attached to the edge like a clip. When multiple clothes hang from a catenary there are
multiple points where the force is applied; those forces also apply an equal and opposite force to the cloth and to the
catenary itself, so the cloth slides along the rope and folds and creates creases."
  PASS 1  ROPE: a strip pinned at its two end pegs, with a heavy patch where each cloth will hang (the cloth's weight as a
          point load), baked under gravity -> a catenary with a dip at every cloth.
          CLOTHS: every cloth is a single-folded sheet bent over the rope's simulated curve (U around the tube), NO pins,
          held by friction; all cloths bake together, so each one slides, folds and creases on the loaded rope.
  PASS 2  the rope is re-loaded where the cloths ended up (they slid) and baked again; the cloths bake again on the new
          curve. That is the equal and opposite force both ways.
Writes out_dir/name.blend (library: draped cloths + rope tube + two pegs + materials), <name>_<view>.png per view,
<name>_<cloth>_*.png per cloth, name.json; prints "=== DRAPE {...}".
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
FRAMES = int(JOB.get("frames", 60))
PASSES = int(JOB.get("passes", 2))
ROPE = JOB.get("rope") or {}
CLOTHS = JOB.get("cloths") or []
assert ROPE.get("span", 0) > 0 and CLOTHS, "a job needs a rope span and at least one cloth"
SPAN, Z1, Z2 = float(ROPE["span"]), float(ROPE.get("z1", 1.5)), float(ROPE.get("z2", ROPE.get("z1", 1.5)))
RROPE = float(ROPE.get("radius", 0.004))
ROPE_FRAMES = int(ROPE.get("frames", 40))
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
ns.substeps = int(JOB.get("substeps", 4))
ns.gravity = 9.81
ns.enable_self_collision = bool(JOB.get("self_collision", False))  # off for cloths folded over a rope: the rope separates the layers, and it halves the bake
ns.sync_timeline = True
ns.wind_strength = 0.0
session = get_session()
session.reset(sc, restore_meshes=False)


def set_cloth(ob, stretch, bending, density, friction, pin_group="", pin_mode="HARD", attach=None):
    ob.nedo_obj.role = "CLOTH"
    ob.nedo_obj.cloth_preset = "CUSTOM"
    ob.nedo_obj.tri_ke = float(stretch)
    ob.nedo_obj.tri_ka = float(stretch) * 2.0
    ob.nedo_obj.edge_ke = float(bending)
    ob.nedo_obj.density = float(density)
    ob.nedo_obj.friction = float(friction)
    if hasattr(ob.nedo_obj, "cloth_friction"):
        ob.nedo_obj.cloth_friction = float(friction)
    ob.nedo_obj.pin_group = pin_group
    ob.nedo_obj.pin_mode = pin_mode
    if attach is not None and hasattr(ob.nedo_obj, "attachment_stiffness"):
        ob.nedo_obj.attachment_stiffness = float(attach)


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


# ------------------------------------------------------------------ rope: pinned at its pegs, point-loaded where the cloths hang
def bake_rope(load_xs):
    """A strip pinned at both ends; a wide heavy patch at every load point (the cloth's weight), baked under gravity.
    Returns the centreline as [(x, z)] sorted by x."""
    ncols = max(12, int(round(SPAN / 0.02)))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=ncols, y_subdivisions=1, size=1.0, location=(0, 0, 0))
    rope = bpy.context.active_object
    rope.name = NAME + "_rope_sim"
    rope.scale = (SPAN, 1.0, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    patch_half = 0.03
    loaded_idx = []
    for v in rope.data.vertices:
        t = v.co.x / SPAN + 0.5
        v.co.z = Z1 + (Z2 - Z1) * t
        side = 1.0 if v.co.y > 0 else -1.0
        loaded = any(abs(v.co.x - x) < patch_half for x in load_xs)
        v.co.y = side * (0.15 if loaded else 0.025)  # a 5 cm ribbon (faces big enough to carry stiffness), a 0.30 m flap per cloth
        if loaded:
            loaded_idx.append(v.index)
    vg = rope.vertex_groups.new(name="pin")
    vg.add([v.index for v in rope.data.vertices if abs(abs(v.co.x) - SPAN / 2.0) < 1e-4], 1.0, "REPLACE")
    # mass: the flaps carry a cloth's weight (0.30 x 0.06 m at 8 kg/m2 = 144 g), the rope body only ~30 g over the span
    dg = rope.vertex_groups.new(name="dens")
    loaded_set = set(loaded_idx)
    dg.add([v.index for v in rope.data.vertices if v.index not in loaded_set], 0.03, "REPLACE")
    dg.add(loaded_idx, 1.0, "REPLACE")
    set_cloth(rope, 5000.0, 0.0002, 8.0, 0.8, "pin")  # measured: three cloths on 1.8 m give 13 to 21 cm dips, 1 s a bake
    rope.nedo_obj.density_group = "dens"
    ns.bake_start, ns.bake_end = 1, ROPE_FRAMES
    t = time.time()
    frames, secs = session.bake_timeline(bpy.context, 1, ROPE_FRAMES)
    m, mw = evaluated_mesh(rope, ROPE_FRAMES)
    cols = {}
    for v in m.vertices:
        p = mw @ v.co
        cols.setdefault(round(p.x, 4), []).append(p.z)
    centre = [(x, sum(cols[x]) / len(cols[x])) for x in sorted(cols)]
    bpy.data.objects.remove(rope, do_unlink=True)
    session.reset(sc, restore_meshes=False)
    log("rope baked %.1fs  loads %s  sag %.0f mm" % (time.time() - t, [round(x, 2) for x in load_xs], 1000 * (min(Z1, Z2) - min(z for _, z in centre))))
    return centre, secs


def curve_fn(centre):
    def z_at(x):
        if x <= centre[0][0]:
            return centre[0][1]
        for (x0, z0), (x1, z1) in zip(centre, centre[1:]):
            if x <= x1:
                return z0 + (z1 - z0) * (x - x0) / max(x1 - x0, 1e-9)
        return centre[-1][1]
    return z_at


def rope_tube(centre):
    pts = [Vector((x, 0.0, z)) for x, z in centre[::2]]  # every 4 cm: fewer collider faces keeps the cloth bake fast
    for _ in range(int(JOB.get("rope_smooth", 4))):  # owner: the fold over the rope is a smooth curve; the kink under a cloth's load point is smoothed, the valley stays
        zs = [p.z for p in pts]
        for i in range(1, len(pts) - 1):
            pts[i].z = (zs[i - 1] + 2.0 * zs[i] + zs[i + 1]) / 4.0
    if (len(centre) - 1) % 2:
        pts.append(Vector((centre[-1][0], 0.0, centre[-1][1])))
    verts, faces = [], []
    ring = 8
    for i, p in enumerate(pts):
        tan = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n1 = tan.cross(Vector((0, 0, 1))).normalized()
        n2 = n1.cross(tan).normalized()
        for k in range(ring):
            a = 2 * math.pi * k / ring
            verts.append(p + (n1 * math.cos(a) + n2 * math.sin(a)) * RROPE)
    for i in range(len(pts) - 1):
        for k in range(ring):
            a, b_ = i * ring + k, i * ring + (k + 1) % ring
            c_, d_ = (i + 1) * ring + (k + 1) % ring, (i + 1) * ring + k
            faces.append((a, b_, c_, d_))
    tm = bpy.data.meshes.new(NAME + "_rope")
    tm.from_pydata([tuple(v) for v in verts], [], faces)
    tm.update()
    # faces must point OUTWARD: with inverted normals NeDO's collider pushes the cloth off the rope (and the bake slows 8x)
    fixed = []
    for poly in tm.polygons:
        c = poly.center
        axis = min(pts, key=lambda q: (q - c).length)
        vs = list(poly.vertices)
        fixed.append(tuple(reversed(vs)) if poly.normal.dot(c - axis) < 0 else tuple(vs))
    tm2 = bpy.data.meshes.new(NAME + "_rope")
    tm2.from_pydata([tuple(v) for v in verts], [], fixed)
    tm2.update()
    bpy.data.meshes.remove(tm)
    tm = tm2
    for p in tm.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(NAME + "_rope", tm)
    sc.collection.objects.link(ob)
    ob.nedo_obj.role = "COLLIDER"
    if hasattr(ob.nedo_obj, "friction"):
        ob.nedo_obj.friction = 1.0
    return ob


def build_piece(c, z_at):
    """A cut pattern piece (OBJ, metres, pattern space: x across with the fold at fold_x, y down the piece) folded over the
    rope: the piece's length (y) lies ALONG the rope, its width (x - fold_x) hangs down, one layer in front, one behind.
    Owner: "cut that mesh, fold it from the middle or from the thirty-seventy edge and hang it". Ported from cloth_drape_nedo.py."""
    verts, faces = [], []
    for line in open(c["obj"]):
        if line.startswith("v "):
            _, x, y, _z = line.split()
            verts.append((float(x), float(y)))
        elif line.startswith("f "):
            faces.append(tuple(int(i) - 1 for i in line.split()[1:]))
    rt = RROPE + float(JOB.get("fold_clear", 0.004))
    xc = float(c.get("x", 0.0))
    fold = float(c.get("fold_x", 0.0))
    ys = [v[1] for v in verts]
    y_mid = (min(ys) + max(ys)) / 2.0
    perturb = float(JOB.get("perturb", 0.005))
    out = []
    for (px, py) in verts:
        if c.get("fold_axis", "x") == "y":
            xw = xc + (px - fold)
            u = py - float(c.get("fold_y", 0.0))
        else:
            xw = xc + (py - y_mid)
            u = px - fold
        zr = z_at(xw)
        if abs(u) >= rt:
            co = Vector((xw, -rt if u > 0 else rt, zr - abs(u)))
        else:
            th = math.pi * (u + rt) / (2 * rt)
            co = Vector((xw, -rt * math.cos(th), zr + rt * math.sin(th)))
        if abs(u) > 2 * CELL:
            depth = min(1.0, abs(u) / max(0.3, 1e-6))
            co.y += perturb * math.sin(py * 37.0 + JOB.get("seed", 3) + c.get("_phase", 0.0)) * (0.3 + 0.7 * depth) * (1 if (JOB.get("perturb_inphase") or u > 0) else -1)
            co.y += perturb * 0.5 * math.sin(co.z * 23.0 + xw * 11.0) * (1 if (JOB.get("perturb_inphase") or u > 0) else -1)
        out.append(tuple(co))
    me = bpy.data.meshes.new("%s_%s" % (NAME, c["name"]))
    me.from_pydata(out, [], faces)
    me.update()
    cuts = int(c.get("subdiv", JOB.get("piece_subdiv", 1)))  # a 20 mm pattern grid is too coarse for the fold: 1 cut = 10 mm quads, 2 to 3 verts on the fold arc
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    # pattern pieces carry coincident vertices where a curve clamps onto the grid (the neckline): zero-length edges make NeDO go NaN
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True, smooth=0.0)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new("%s_%s" % (NAME, c["name"]), me)
    sc.collection.objects.link(ob)
    clips = c.get("clip")  # fractions along the rope where a clip holds the fold, e.g. [0.25, 0.75]; owner: clips on the catenary, the cloth must not slide down a slope
    pin_group, pin_mode, attach = "", "HARD", None
    if clips:
        xs = [v.co.x for v in me.vertices]
        x0, x1 = min(xs), max(xs)
        vg = ob.vertex_groups.new(name="clip")
        n = 0
        for v in me.vertices:
            if abs(v.co.y) < 0.9 * rt and v.co.z > z_at(v.co.x) + 0.5 * rt:
                for fr in clips:
                    if abs(v.co.x - (x0 + float(fr) * (x1 - x0))) <= 1.6 * CELL:
                        vg.add([v.index], 1.0, "REPLACE")
                        n += 1
                        break
        log("clips", c["name"], clips, "verts", n)
        pin_group, pin_mode, attach = "clip", "ATTACH", float(JOB.get("clip_stiffness", 300.0))
    set_cloth(ob, JOB.get("stretch", 60.0), JOB.get("bending", 0.0015), 0.20, float(JOB.get("friction", 0.9)), pin_group, pin_mode, attach)
    mat = make_material(ob.name + "_mat", c.get("colour", [0.7, 0.7, 0.7]))
    me.materials.append(mat)
    return ob, mat


def build_cloth(c, z_at):
    """A single-folded sheet bent over the rope along its curve: one layer in front, one behind, a U around the tube, no pins."""
    if c.get("obj"):
        return build_piece(c, z_at)
    W, H = float(c["width"]), float(c["height"])
    FULL = float(c.get("fullness", 0.15))
    xc = float(c.get("x", 0.0))
    rt = RROPE + 0.004  # clearance of the fold over the rope: too tight and a few fold vertices spike
    arc = math.pi * rt
    L = 2 * H + arc
    nx = max(6, int(round((W + FULL) / CELL)))
    ns_ = max(12, int(round(L / CELL)))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=nx, y_subdivisions=ns_, size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = "%s_%s" % (NAME, c["name"])
    ob.scale = ((W + FULL), 1.0, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    perturb = float(JOB.get("perturb", 0.005))
    for v in ob.data.vertices:
        x = v.co.x + xc
        s = (v.co.y + 0.5) * L  # 0 = front hem, L = back hem
        zr = z_at(x)
        if s < H:
            v.co = Vector((x, -rt, zr - (H - s)))
        elif s <= H + arc:
            th = (s - H) / rt
            v.co = Vector((x, -rt * math.cos(th), zr + rt * math.sin(th)))
        else:
            v.co = Vector((x, rt, zr - (s - H - arc)))
        if 2 * CELL < s < L - 2 * CELL and not (H - CELL < s < H + arc + CELL):
            depth = min(1.0, abs(H - s) / max(H, 1e-6), abs(s - H - arc) / max(H, 1e-6))
            v.co.y += perturb * math.sin(x * 37.0 + JOB.get("seed", 3) + c.get("_phase", 0.0)) * (0.3 + 0.7 * depth)
            v.co.y += perturb * 0.5 * math.sin(v.co.z * 23.0 + x * 11.0)
    set_cloth(ob, JOB.get("stretch", 60.0), JOB.get("bending", 0.0015), 0.20, float(JOB.get("friction", 0.9)))
    mat = make_material(ob.name + "_mat", c.get("colour", [0.7, 0.7, 0.7]))
    ob.data.materials.append(mat)
    return ob, mat


bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
floor = bpy.context.active_object
floor.name = "floor"
floor.nedo_obj.role = "COLLIDER"

load_xs = [float(c.get("x", 0.0)) for c in CLOTHS]
centre, rope_secs = bake_rope(load_xs)
final = None
secs = 0.0
for p in range(PASSES):
    if p > 0:
        centre, s2 = bake_rope(load_xs)
        rope_secs += s2
    tube = rope_tube(centre)
    z_at = curve_fn(centre)
    cloths = []
    for i, c in enumerate(CLOTHS):
        c["_phase"] = i * 1.7
        ob, mat = build_cloth(c, z_at)
        cloths.append((c, ob, mat))
    ns.bake_start, ns.bake_end = 1, FRAMES
    t = time.time()
    frames, secs = session.bake_timeline(bpy.context, 1, FRAMES)
    log("cloth pass %d: %d cloths baked %.1fs" % (p + 1, len(cloths), secs))
    final = []
    load_xs = []
    for c, ob, mat in cloths:
        m, mw = evaluated_mesh(ob, FRAMES)
        pts = [mw @ v.co for v in m.vertices]
        cx = sum(q.x for q in pts) / len(pts)
        load_xs.append(cx)
        final.append((c, ob, mat, m, mw, pts))
    if p < PASSES - 1:
        for c, ob, mat in cloths:
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.objects.remove(tube, do_unlink=True)
        session.reset(sc, restore_meshes=False)

# ------------------------------------------------------------------ finish: draped meshes, library, renders
rope_mat = make_material(NAME + "_rope_mat", (0.55, 0.45, 0.30))
tube.data.materials.append(rope_mat)
tube.nedo_obj.role = "NONE"
peg_mat = make_material(NAME + "_peg_mat", (0.35, 0.28, 0.20))
pegs = []
for i, (x, z) in enumerate(((-SPAN / 2.0, Z1), (SPAN / 2.0, Z2))):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.006, depth=0.05, location=(x, 0.025, z), rotation=(math.pi / 2, 0, 0))
    peg = bpy.context.active_object
    peg.name = "%s_pegrope_%d" % (NAME, i)
    peg.data.materials.append(peg_mat)
    pegs.append(peg)
def smooth_mesh(mesh, z_at, iters=1, lam=0.2, spike=0.02):
    """Manage the contact jaggedness (owner: "jagged edges at the contact with the catenary and where self collision
    happens have to be smoothed out or managed"): spike removal, gentle Laplacian smoothing, then every vertex near the
    rope is pushed back out of the tube so the fold keeps sitting ON the rope instead of snagging on its facets."""
    n = len(mesh.vertices)
    neigh = [set() for _ in range(n)]
    for e in mesh.edges:
        a, b = e.vertices
        neigh[a].add(b)
        neigh[b].add(a)
    co = [v.co.copy() for v in mesh.vertices]
    for _ in range(iters):
        new = []
        for i in range(n):
            nb = neigh[i]
            if not nb:
                new.append(co[i])
                continue
            mean = Vector((0, 0, 0))
            for j in nb:
                mean += co[j]
            mean /= len(nb)
            d = (mean - co[i]).length
            if d > spike:          # a spike at a contact: pull it all the way to its neighbours' mean
                new.append(mean)
            else:
                new.append(co[i] + (mean - co[i]) * lam)
        co = new
    r_min = RROPE + 0.0025
    pushed = 0
    for i in range(n):
        p = co[i]
        zr = z_at(p.x)
        if abs(p.y) < 0.05 and abs(p.z - zr) < 0.05:
            dy, dz = p.y, p.z - zr
            dist = math.sqrt(dy * dy + dz * dz)
            if dist < r_min:
                s = r_min / max(dist, 1e-6)
                co[i] = Vector((p.x, dy * s, zr + dz * s))
                pushed += 1
    for i in range(n):
        mesh.vertices[i].co = co[i]
    mesh.update()
    return {"smoothed_iters": iters, "pushed_out_of_rope": pushed}

results = []
for c, ob, mat, m, mw, pts in final:
    ob.modifiers.clear()
    ob.data = m
    if ob.data.shape_keys:
        ob.shape_key_clear()
    sm = smooth_mesh(m, z_at)
    for poly in m.polygons:
        poly.use_smooth = True
    ob.nedo_obj.role = "NONE"
    b = {"x": [round(min(q.x for q in pts), 3), round(max(q.x for q in pts), 3)], "y": [round(min(q.y for q in pts), 3), round(max(q.y for q in pts), 3)],
         "z": [round(min(q.z for q in pts), 3), round(max(q.z for q in pts), 3)], "verts": len(pts)}
    ys = [q.y for q in pts]
    mean_y = sum(ys) / len(ys)
    b["fold_amp_mm"] = round(1000 * (max(ys) - min(ys)) / 2, 1)
    b["y_std_mm"] = round(1000 * math.sqrt(sum((y - mean_y) ** 2 for y in ys) / len(ys)), 1)
    cx = sum(q.x for q in pts) / len(pts)
    b["centre_x"] = round(cx, 3)
    b["slide_mm"] = round(1000 * (cx - float(c.get("x", 0.0))), 1)
    results.append({"cloth": c["name"], "object": ob.name, "bounds": b})
bpy.data.objects.remove(floor, do_unlink=True)
lib = os.path.join(OUT, NAME + ".blend")
if os.path.exists(lib):
    os.remove(lib)
keep = set(r[1] for r in final) | set(pegs) | {tube, rope_mat, peg_mat} | set(r[2] for r in final)
bpy.data.libraries.write(lib, keep, fake_user=True)

sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "STUDIO"
sh.color_type = "MATERIAL"
sh.show_shadows = True
sh.show_cavity = True
sc.display.render_aa = "8"
sc.render.resolution_x = sc.render.resolution_y = 560
cam_data = bpy.data.cameras.new("drape_cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("drape_cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
views = {"front": Vector((0, -1, 0.05)), "side": Vector((1, -0.05, 0.05)), "3q": Vector((0.7, -1, 0.3)), "3q_shaded": Vector((0.7, -1, 0.3))}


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


objs = [r[1] for r in final] + [tube] + pegs
checks = render_set(NAME, objs)
for r, res in zip(final, results):
    res["render_obj_fraction"] = render_set("%s_%s" % (NAME, r[0]["name"]), [r[1], tube])
res_all = {"name": NAME, "engine": "nedo", "passes": PASSES,
           "rope": {"span": SPAN, "z1": Z1, "z2": Z2, "sag_mm": round(1000 * (min(Z1, Z2) - min(z for _, z in centre)), 1), "loads_x": [round(x, 3) for x in load_xs]},
           "cloths": results, "render_obj_fraction": checks, "library": lib, "bake_seconds": round(rope_secs + secs, 1), "total_s": round(time.time() - T0, 1)}
json.dump(res_all, open(os.path.join(OUT, NAME + ".json"), "w"), indent=1)
log("=== DRAPE " + json.dumps(res_all))
print("=== DRAPE " + json.dumps(res_all))
