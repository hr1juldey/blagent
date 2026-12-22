import bpy, os, json
from mathutils import Vector
P = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
OUT = P + "/assets/drape_test/door_probe.png"
bpy.ops.wm.open_mainfile(filepath=P + "/scene/back_room_layout_r1.blend")
sc = bpy.context.scene
rep = {}
for ob in bpy.data.objects:
    n = ob.name.lower()
    if "door" in n or "a081" in n or "landing" in n or "back_wall" in n or "wall_back" in n:
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box] if ob.type == "MESH" else []
        mn = [round(min(v[i] for v in bb) * 1000) for i in range(3)] if bb else None
        mx = [round(max(v[i] for v in bb) * 1000) for i in range(3)] if bb else None
        cols = [c.name for c in ob.users_collection]
        mats = [m.name for m in ob.data.materials] if ob.type == "MESH" else []
        rep[ob.name] = {"type": ob.type, "min_mm": mn, "max_mm": mx, "hide_render": ob.hide_render, "hide_vp": ob.hide_viewport,
                        "collections": cols, "mats": mats,
                        "visible": ob.visible_get() if hasattr(ob, "visible_get") else None}
print("=== DOOR PROBE", json.dumps(rep))
# back wall objects: anything whose bbox spans the full width at y ~ 3500
for ob in bpy.data.objects:
    if ob.type != "MESH":
        continue
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = [min(v[i] for v in bb) * 1000 for i in range(3)]
    mx = [max(v[i] for v in bb) * 1000 for i in range(3)]
    if mn[1] > 3000 and (mx[0] - mn[0]) > 1500:
        print("WALL-LIKE", ob.name, [round(x) for x in mn], [round(x) for x in mx], ob.hide_render, [c.name for c in ob.users_collection])
# hide the cloth, the roof and the stair for a clean look at the back wall
for col in bpy.data.collections:
    if col.name in ("cloth_lines",):
        col.hide_render = True
        print("hidden collection", col.name)
cam = bpy.data.objects.get("cam_ref") or sc.camera
sc.camera = cam
sc.render.resolution_x = 675
sc.render.resolution_y = 899
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("=== DOOR PROBE render", OUT, os.path.getsize(OUT) if os.path.exists(OUT) else "missing")
