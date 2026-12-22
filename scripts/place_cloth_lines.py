"""Place the baked cloth lines (NeDO results) into the layout copy as static meshes and render the camera view.
Isolated Blender: blender -b --python place_cloth_lines.py -- [layout.blend] [out.blend] [out.png]
Pattern (the adopt_broom lesson): store plain vertex data BEFORE reopening another file; StructRNA dies with open_mainfile."""
import bpy, sys, os, math
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
P = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
SRC = args[0] if len(args) > 0 else P + "/scene/back_room_layout_r1.blend"
DST = args[1] if len(args) > 1 else P + "/scene/back_room_layout_r1_cloth.blend"
PNG = args[2] if len(args) > 2 else P + "/assets/drape_test/layout_cloth_r11.png"
T = P + "/assets/drape_test"

# line name, library, centre (x, y, z) in the room, z rotation (degrees): local rope axis is x, cloths hang in the x-z plane
LINES = [
    ("line3_v17", T + "/line3_v17.blend", (1.75, 2.20, 2.60), 90.0),     # red / white / yellowed across the room against the back wall, above the table
    ("garments_v3", T + "/garments_v3.blend", (0.42, 2.70, 1.85), 90.0),  # pink stole, orange wrap, black and olive tops on the left half, mid-room line
    ("kurta_line_v5", T + "/kurta_line_v5.blend", (0.42, 1.50, 2.03), 90.0),  # kurti folded mid and 30/70 hanging from the shelf's front edge (orthogonal line)
    ("tilt_line_v2", T + "/tilt_line_v2.blend", (0.20, 2.20, 2.25), 270.0),  # 3 maxi dresses 70/30 + dupatta on the tilted line (left 2.30 down to right 2.00), mid-room
    ("table_stack_v1", T + "/table_stack_v1.blend", (0.70, 2.65, 0.78), 0.0),  # navy and red cloths folded in half, resting on the wash table top (left of the drum)
    ("trousers_v1", T + "/trousers_v1.blend", (1.20, 3.05, 3.15), 0.0),  # dark trousers by the waistband on a short line in front of the landing door, under the beam
]
ROPE_Z = {"line3_v17": 1.5, "garments_v3": 1.3, "kurta_line_v5": 1.5, "tilt_line_v2": 1.55, "trousers_v1": 1.5, "table_stack_v1": 0.75}

def log(*a):
    print("=== CLOTH", *a)
    sys.stdout.flush()

store = []  # (line, objname, verts[Vector], faces, rgb, kind)
for line, path, centre, rot in LINES:
    bpy.ops.wm.open_mainfile(filepath=path)
    sc = bpy.context.scene
    sc.frame_set(sc.frame_end)
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for ob in list(bpy.data.objects):
        if ob.type != 'MESH' or not ob.name.startswith(line):
            continue
        ev = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        mw = ob.matrix_world.copy()
        verts = [mw @ v.co for v in me.vertices]
        faces = [tuple(p.vertices) for p in me.polygons]
        rgb = (0.7, 0.7, 0.7)
        if me.materials and me.materials[0]:
            rgb = tuple(me.materials[0].diffuse_color[:3])
        kind = "rope" if ("rope" in ob.name or "tube" in ob.name) else ("peg" if "peg" in ob.name else "cloth")
        if kind == "peg":
            continue  # the libraries' pegs are floor posts for the bake; in the room the lines hang from the walls
        store.append((line, ob.name, verts, faces, rgb, kind))
        n += 1
    log("stored", line, n, "objects at frame", sc.frame_end)

bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
old = bpy.data.collections.get("cloth_lines")  # an earlier cloth placement in the source: replace it, never duplicate
if old:
    for ob in list(old.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.collections.remove(old)
    log("removed previous cloth_lines")
col = bpy.data.collections.new("cloth_lines")
sc.collection.children.link(col)
counts = {}
for line, name, verts, faces, rgb, kind in store:
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    mat = bpy.data.materials.new(name + "_mat")
    mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if b:
        b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        b.inputs["Roughness"].default_value = 0.9
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    # the stored verts are in the library's world frame (rope along x centred on 0, pegs at +-span/2, rope height ~1.5)
    centre = [l[2] for l in LINES if l[0] == line][0]
    rot = [l[3] for l in LINES if l[0] == line][0]
    ob.rotation_euler = (0.0, 0.0, math.radians(rot))
    ob.location = Vector(centre)
    counts[line] = counts.get(line, 0) + 1
log("placed", counts)

# shift: the libraries were baked with the rope at ROPE_Z[line]; the centre given is where the rope should be
for line, path, centre, rot in LINES:
    rope_z = ROPE_Z[line]
    for ob in col.objects:
        if ob.name.startswith(line):
            ob.location = Vector((centre[0], centre[1], centre[2] - rope_z))

# sanity: world bounds of every line
bpy.context.view_layer.update()
for line, path, centre, rot in LINES:
    pts = [ob.matrix_world @ Vector(c) for ob in col.objects if ob.name.startswith(line) for c in ob.bound_box]
    log("bounds", line, "x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (
        min(p.x for p in pts), max(p.x for p in pts), min(p.y for p in pts), max(p.y for p in pts), min(p.z for p in pts), max(p.z for p in pts)))

bpy.ops.wm.save_as_mainfile(filepath=DST, compress=True)
log("saved", DST, os.path.getsize(DST))

cam = sc.camera
log("camera", cam.name if cam else None, cam.location[:] if cam else None, cam.data.lens if cam else None)
sc.render.filepath = PNG
sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
log("render", PNG, os.path.getsize(PNG) if os.path.exists(PNG) else "MISSING")
