import bpy, json
from mathutils import Vector
P = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
bpy.ops.wm.open_mainfile(filepath=P + "/scene/back_room_layout_r1.blend")
rep = {}
for ob in bpy.data.objects:
    n = ob.name.lower()
    if any(k in n for k in ("stair", "step", "a049", "landing", "tread", "riser")):
        if ob.type != "MESH":
            continue
        bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        mn = [round(min(v[i] for v in bb) * 1000) for i in range(3)]
        mx = [round(max(v[i] for v in bb) * 1000) for i in range(3)]
        rep[ob.name] = {"min": mn, "max": mx, "verts": len(ob.data.vertices), "hide_render": ob.hide_render,
                        "col": [c.name for c in ob.users_collection]}
print("=== STAIR PROBE count", len(rep))
for k, v in sorted(rep.items()):
    print("STAIROBJ", k, json.dumps(v))
