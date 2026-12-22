"""align_build.py - Stage 2 Part B: build P/scene/align_room.blend.

Reads P/align/params.json (absolute path - NEVER the shared drape_job cache).
Builds shell + stair + door + niche + shelf + tilted panel; imports pre-exported
P/assets/glb/*.glb files (the only material-preserving import on Blender 5.3);
re-links scattered materials; places assets per the sheet views; sets the
solved camera; Workbench-renders 675x899 to a fresh PNG; dumps reports.
"""
import json, math, os
import bpy
from mathutils import Vector, Euler

P_ROOT = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
P_SCENE = os.path.join(P_ROOT, "scene", "align_room.blend")
P_OUT = os.path.join(P_ROOT, "align")
ASSETS = os.path.join(P_ROOT, "assets")
GLB_DIR = os.path.join(ASSETS, "glb")
RENDER = os.path.join(P_OUT, "render_v0.png")

params = json.load(open(os.path.join(P_OUT, "params.json")))
print("PARAMS:", json.dumps(params))
W, D = params["W"], params["D"]
Hf, Hr = params["Hf"], params["Hr"]
n, r, t, Ld = params["n"], params["r"], params["t"], params["Ld"]
Sw, Dw, Dh, Dd = params["Sw"], params["Dw"], params["Dh"], params["Dd"]
e = D - ((n - 1) * t + Ld)
H_land = n * r
xl = W - Sw
TH = 0.12
roof_drop = Hr - Hf
H_DRUM_TOP = 0.90
COUNTER_D = 0.40
print("derived: e=%.3f H_land=%.3f xl=%.3f vol=%.2f" % (e, H_land, xl, W * D * (Hf + Hr) / 2))

# ------------------------------------------------------------ clean slate
for o in list(bpy.data.objects):
    try:
        bpy.data.objects.remove(o, do_unlink=True)
    except (ValueError, RuntimeError):
        pass
for m in list(bpy.data.meshes):
    if m.users == 0:
        bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    if m.users == 0:
        bpy.data.materials.remove(m)

def mat(name, col):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1.0)
    return m

MAT_FLOOR = mat("M_floor", (0.45, 0.55, 0.50))
MAT_WALL = mat("M_wall", (0.75, 0.83, 0.78))
MAT_ROOF = mat("M_roof", (0.40, 0.36, 0.32))
MAT_STAIR = mat("M_stair", (0.42, 0.40, 0.38))
MAT_DOOR = mat("M_door", (0.62, 0.45, 0.28))
MAT_NICHE = mat("M_niche", (0.55, 0.50, 0.45))
MAT_SHELF = mat("M_shelf", (0.40, 0.30, 0.18))
MAT_PANEL = mat("M_panel", (0.55, 0.30, 0.20))
MAT_BEAM = mat("M_beam", (0.30, 0.22, 0.15))

def box(name, p0, p1, material):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    o.name = name
    o.scale = (abs(p1[0] - p0[0]) or 0.001, abs(p1[1] - p0[1]) or 0.001, abs(p1[2] - p0[2]) or 0.001)
    o.location = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, (p0[2] + p1[2]) / 2)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.clear()
    o.data.materials.append(material)
    return o

# ------------------------------------------------------------ shell
box("shell_floor", (-0.05, -0.05, -0.05), (W + 0.05, D + 0.05, 0.0), MAT_FLOOR)
box("shell_wall_left", (-TH, 0, 0), (0.0, D, Hf + 0.4), MAT_WALL)
box("shell_wall_right", (W, 0, 0), (W + TH, D, Hf + 0.4), MAT_WALL)
box("shell_wall_rear", (0, D, 0), (W, D + TH, Hr + 0.2), MAT_WALL)

nic_w, nic_h = 0.8, 0.6
nic_x0 = max(0.05, xl - nic_w / 2)
box("niche_back", (nic_x0, D - 0.06, 0.0), (nic_x0 + nic_w, D + TH, nic_h), MAT_NICHE)

bpy.ops.mesh.primitive_cube_add(size=1)
roof = bpy.context.active_object
roof.name = "shell_roof_sloped"
roof.scale = (W, D, 0.16)
bpy.ops.object.transform_apply(scale=True)
roof.data.materials.append(MAT_ROOF)
rot = math.atan2(roof_drop, D)
roof.rotation_euler = Euler((-rot, 0, 0), "XYZ")
roof.location = (W / 2, D / 2, Hf + roof_drop / 2 + 0.12)

for i, fy in enumerate([0.35, 0.55 * D, 0.85 * D]):
    zc = Hf + roof_drop * (fy / D)
    box("beam_%d" % i, (-0.02, fy - 0.06, zc - 0.05), (W + 0.02, fy + 0.06, zc + 0.15), MAT_BEAM)

# ------------------------------------------------------------ stair
for i in range(n):
    y0s = e + i * t
    z_top = (i + 1) * r
    box("stair_tread_%d" % i, (xl, y0s, 0.0), (W, y0s + t, z_top), MAT_STAIR)
    box("stair_side_%d" % i, (xl - 0.10, y0s, 0.0), (xl, y0s + t, z_top), MAT_WALL)
box("stair_landing", (xl, e + (n - 1) * t, 0.0), (W, e + (n - 1) * t + Ld, H_land), MAT_STAIR)
box("stair_landing_side", (xl - 0.10, e + (n - 1) * t, 0.0), (xl, e + (n - 1) * t + Ld, H_land), MAT_WALL)

# ------------------------------------------------------------ door
dw0 = 0.55 * Sw
box("door_slab", (dw0, D - 0.03, H_land), (dw0 + Dw, D + 0.03, H_land + Dh), MAT_DOOR)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.03)
knob = bpy.context.active_object
knob.name = "door_knob"
knob.location = (dw0 + Dw * 0.8, D - 0.06, H_land + Dh * 0.5)
knob.data.materials.append(MAT_DOOR)

# ------------------------------------------------------------ left shelf (top-left, on the left wall)
sy = 0.18 * D
box("shelf_board", (0.0, sy - 0.10, 1.40), (0.25, sy + 0.10, 1.50), MAT_SHELF)
box("shelf_bracket_l", (0.0, sy - 0.08, 1.30), (0.03, sy - 0.04, 1.40), MAT_SHELF)
box("shelf_bracket_r", (0.0, sy + 0.04, 1.30), (0.03, sy + 0.08, 1.40), MAT_SHELF)

# ------------------------------------------------------------ tilted panel on the right wall
bpy.ops.mesh.primitive_cube_add(size=1)
panel = bpy.context.active_object
panel.name = "panel_tilted_right"
panel.scale = (0.03, 0.45, 0.30)
bpy.ops.object.transform_apply(scale=True)
panel.rotation_euler = Euler((0.7, 0.0, 0.25), "XYZ")
panel.location = (W - 0.06, D * 0.6, 1.6)
panel.data.materials.append(MAT_PANEL)

# ------------------------------------------------------------ assets via GLB
report = {"objs": {}, "missing": []}

def glb_import(glb_name, place, z_off=0.0, scale=1.0):
    glb = os.path.join(GLB_DIR, glb_name + ".glb")
    if not os.path.exists(glb):
        report["missing"].append(glb)
        print("MISSING GLB", glb)
        return []
    before = set(o.name for o in bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    added = [o for o in bpy.data.objects if o.name not in before]
    # re-link scattered materials: re-set Base Color AND diffuse_color on every node
    for o in added:
        for slot in o.material_slots:
            m = slot.material
            if m is None or not m.use_nodes:
                continue
            for node in m.node_tree.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    try:
                        bc = tuple(node.inputs["Base Color"].default_value)
                        if "diffuse_color" in node.inputs:
                            node.inputs["diffuse_color"].default_value = bc
                    except Exception:
                        pass
    # place the group so its CENTROID lands on `place` (the glb footprints have
# arbitrary local offsets from the per-asset bake; centering is the robust rule)
    if added:
        cx = sum(o.location.x for o in added) / len(added)
        cy = sum(o.location.y for o in added) / len(added)
        dx = place[0] - cx
        dy = place[1] - cy
        for o in added:
            o.location.x += dx
            o.location.y += dy
            o.location.z += z_off
            if scale != 1.0:
                o.scale = o.scale * scale
    for o in added:
        report["objs"][o.name] = {"lib": glb_name,
                                   "loc": [round(v, 3) for v in o.location]}
    print("IMPORT %s -> %d objects" % (glb_name, len(added)))
    return added

# Assets placed to match the SOLVED world points (align_solve.world_points),
# so the render reflects the solve rather than hand-guessed positions.
e = D - ((n - 1) * t + Ld)
H_land = n * r
xl = W - Sw
drum_c = (xl - Dd / 2 - 0.15, e + 0.15)          # drum centre, at the stair foot
counter_c = (0.05 + COUNTER_D / 2, max(0.1, e - 0.35))   # 0.6x0.4 counter against the left wall
bucket_blue_c = (0.22, 0.25)                    # front-left corner, on the floor
bucket_pink_c = (0.42, 0.38)

glb_import("drum_ribbed_plastic_blue_880", drum_c)
glb_import("basin_enamel_darkred_360", (drum_c[0], drum_c[1]), z_off=H_DRUM_TOP - 0.35)
# counter (table_stack_v2: cloth + folds + stack) left of the drum, against the left wall
glb_import("table_stack_v2", counter_c)
# buckets at the front-left corner
glb_import("bucket_tapered_plastic_paleblue_plain", bucket_blue_c)
glb_import("bucket_tapered_plastic_pink_lid", bucket_pink_c)
# broom bucket + broom at the stair foot, right side
glb_import("paint_bucket_steel_rust_crust", (W - 0.32, e + 0.10))
glb_import("broom_bamboo_fan_bound", (W - 0.30, e + 0.12))
# shoes on the floor centre
glb_import("shoes_huddle_7pairs", (W / 2 - 0.5, D / 2 - 0.4))
# bulb under the first beam
glb_import("bulb_glass_clear_off", (W / 2, 0.35), z_off=Hf + roof_drop * 0.35 / D - 0.30)
# laundry lines from the beams (baked cloth libraries) - hang from the BEAMS
# (roof height at that y), shrunk and raised so they read as mid-room clotheslines
# in the UPPER third of the frame, not a wall of cloth blocking the floor.
beam_z = lambda fy: Hf + roof_drop * (fy / D)
glb_import("line3_v17", (W * 0.30, 0.45), z_off=beam_z(0.45) - 0.35, scale=0.28)
glb_import("garments_v3", (W * 0.62, 0.55), z_off=beam_z(0.55) - 0.25, scale=0.28)

# ------------------------------------------------------------ camera from the solve
cam_data = bpy.data.cameras.new("cam_align")
cam_data.lens = params["lens"]
cam_data.sensor_width = 36.0
cam_obj = bpy.data.objects.new("cam_align", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
# The photo is shot from INSIDE the room at the front (entrance), looking toward
# the rear wall / stairs / door. The solver's camera frame is: forward =
# (sin yaw, cos yaw, 0) pitched by `pitch` (yaw 0 = look +y = toward rear).
# Blender camera looks along -Z; with default orientation it faces -Y (into the
# entrance). So rotation = Euler((90 - pitch, 0, -yaw)) gives forward (+y rear).
cx = min(max(params["cam_x"], 0.15), W - 0.15)
cy = min(max(params["cam_y"], 0.05), D * 0.35)   # front third of the room
cz = min(max(params["cam_z"], 0.9), 1.8)
cam_obj.location = (cx, cy, cz)
yaw_r = math.radians(params["yaw"])
pitch_r = math.radians(params["pitch"])
cam_obj.rotation_euler = Euler((math.radians(90) - pitch_r, 0.0, -yaw_r), "XYZ")
bpy.context.scene.camera = cam_obj
print("CAM clamped to", (round(cx, 2), round(cy, 2), round(cz, 2)),
      "rot", [round(math.degrees(v), 1) for v in cam_obj.rotation_euler])

# ------------------------------------------------------------ Workbench render
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
try:
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.studio_light = "studio.sl"
    scene.view_settings.view_transform = "Standard"
except Exception as exx:
    print("display cfg warn:", exx)
scene.render.resolution_x = 675
scene.render.resolution_y = 899
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = RENDER
bpy.ops.render.render(write_still=True)
print("RENDERED", RENDER, os.path.getsize(RENDER))

# ------------------------------------------------------------ save ONLY align_room.blend
bpy.ops.wm.save_as_mainfile(filepath=P_SCENE)
print("SAVED", P_SCENE, os.path.getsize(P_SCENE))

json.dump(report, open(os.path.join(P_OUT, "place_report.json"), "w"), indent=2)
json.dump(params, open(os.path.join(P_OUT, "params_build.json"), "w"), indent=1)
print("PLACED %d asset objects, missing %d" % (len(report["objs"]), len(report["missing"])))
print("ALIGN_BUILD_DONE")
