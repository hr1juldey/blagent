"""align_probe_assets.py - inspect why some GLB exports are 132 bytes (empty).
For each problem blend, report scene collections and their objects.
"""
import json, os, bpy

P_ROOT = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
ASSETS = os.path.join(P_ROOT, "assets")

CHECK = [
    os.path.join(ASSETS, "drape_test", "table_stack_v2.blend"),
    os.path.join(ASSETS, "drape_test", "line3_v17.blend"),
    os.path.join(ASSETS, "table_stack_v2.blend"),
    os.path.join(ASSETS, "drape_test", "table_stack_v2.blend"),
]
# dedupe
seen = set()
for blend in [c for c in CHECK if c not in seen and (seen.add(c), True)][1:]:
    try:
        bpy.ops.wm.open_mainfile(filepath=blend)
    except Exception as ex:
        print(blend, "open fail", ex)
        continue
    info = {"blend": blend, "collections": [], "n_mesh_objects": 0}
    for c in bpy.data.collections:
        names = [o.name for o in c.objects if o.type == "MESH"]
        info["collections"].append({"name": c.name, "meshes": names, "children": [ch.name for ch in c.children]})
    info["n_mesh_objects"] = sum(1 for o in bpy.data.objects if o.type == "MESH")
    print(json.dumps(info, indent=1))
