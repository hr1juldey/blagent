"""align_probe2.py - dump collection/visibility structure of the empty-export blends."""
import json, os, bpy

P_ROOT = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
ASSETS = os.path.join(P_ROOT, "assets")
CHECK = [
    os.path.join(ASSETS, "drape_test", "table_stack_v2.blend"),
    os.path.join(ASSETS, "drape_test", "line3_v17.blend"),
]
for blend in CHECK:
    try:
        bpy.ops.wm.open_mainfile(filepath=blend)
    except Exception as ex:
        print(blend, "open fail", ex)
        continue
    out = {"blend": blend}
    out["objects"] = [{"name": o.name, "type": o.type,
                       "colls": [c.name for c in o.users_collection],
                       "hide_vp": o.hide_viewport, "hide_render": o.hide_render}
                      for o in bpy.data.objects]
    out["scenes"] = [{"name": s.name, "n_objects": len(s.objects),
                       "colls": [c.name for c in s.collection.children]}
                      for s in bpy.data.scenes]
    out["all_collections"] = [c.name for c in bpy.data.collections]
    print(json.dumps(out, indent=1, default=str))
    print("PROBE_SEP")
