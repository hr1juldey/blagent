"""align_export_glbs.py - pre-export the needed asset blends to .glb files.
Writes to P/assets/glb/*.glb. Runs as a separate runner job.
"""
import json, os, bpy

P_ROOT = "/home/riju279/.hermes/cache/scratch/room_scene_plan/project_opus"
ASSETS = os.path.join(P_ROOT, "assets")
GLB_DIR = os.path.join(ASSETS, "glb")
os.makedirs(GLB_DIR, exist_ok=True)

OVERRIDES = {
    "table_stack_v2": os.path.join(ASSETS, "drape_test", "table_stack_v2.blend"),
    "line3_v17": os.path.join(ASSETS, "drape_test", "line3_v17.blend"),
    "back_line_v1": os.path.join(ASSETS, "drape_test", "back_line_v1.blend"),
    "garments_v3": os.path.join(ASSETS, "drape_test", "garments_v3.blend"),
    "kurta_line_v5": os.path.join(ASSETS, "drape_test", "kurta_line_v5.blend"),
    "tilt_line_v2": os.path.join(ASSETS, "drape_test", "tilt_line_v2.blend"),
}
NAMES = list(OVERRIDES.keys()) + [
    "drum_ribbed_plastic_blue_880",
    "basin_enamel_darkred_360",
    "bucket_tapered_plastic_paleblue_plain",
    "bucket_tapered_plastic_pink_lid",
    "paint_bucket_steel_rust_crust",
    "broom_bamboo_fan_bound",
    "shoes_huddle_7pairs",
]
results = {}
for name in NAMES:
    blend = OVERRIDES.get(name, os.path.join(ASSETS, name + ".blend"))
    glb = os.path.join(GLB_DIR, name + ".glb")
    if not os.path.exists(blend):
        results[name] = "MISSING " + blend
        print("EXPORT %s -> %s" % (name, results[name]))
        continue
    try:
        bpy.ops.wm.open_mainfile(filepath=blend)
        for o in bpy.data.objects:
            o.hide_viewport = False
            o.hide_render = False
            try:
                o.hide_set(False)
            except (TypeError, RuntimeError, AttributeError):
                pass
        # these asset blends store their objects OUTSIDE any scene/collection
        # (scene "Empty" with 0 objects); link all mesh objects into the active
        # scene before export, select, export.
        scene = bpy.context.scene
        for o in bpy.data.objects:
            if o.type == "MESH" and all(c is not scene.collection for c in o.users_collection):
                scene.collection.objects.link(o)
        for o in bpy.data.objects:
            o.select_set(o.type == "MESH")
        bpy.context.view_layer.update()
        bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_materials="EXPORT",
                                  export_yup=True, use_selection=True, export_apply=True)
        sz = os.path.getsize(glb)
        results[name] = "OK %d" % sz
    except Exception as ex:
        results[name] = "FAIL " + str(ex)
    print("EXPORT %s -> %s" % (name, results[name]))

json.dump(results, open(os.path.join(GLB_DIR, "export_report.json"), "w"), indent=1)
print("GLB_EXPORT_DONE")
