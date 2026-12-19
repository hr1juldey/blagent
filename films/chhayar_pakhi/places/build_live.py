"""Build the places in the owner's running Blender: wipe the placeholder house, make the scene "Places", build
every place from plan.py through the HouseGN program (one request per place), place a Speaker per speaking
character per scene with its line ids, the listener empty, ground, sun, camera; switch the window there.
Run from the blagent venv: uv run python films/chhayar_pakhi/places/build_live.py [--port 9841] [--keep-house]"""
import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))
import plan  # noqa: E402

from blagent.engine.lanes import SyncBridgeClient  # noqa: E402

SKILL = pathlib.Path.home() / ".agents/skills/procedural-blender-nodes"
SCENE = "Places"
PRE = f"""
import sys, bpy, json
sys.path.insert(0, {str(SKILL)!r}); sys.path.insert(0, {str(SKILL)!r} + "/templates")
from nodekit.graph import Graph
from nodekit import inspect
import corpus
"""


def line_ids():
    """scene -> character -> [line ids], from the script itself (the build fixture's rows)."""
    spec = importlib.util.spec_from_file_location("story_build", ROOT / "tests/fixtures/chhayar_pakhi_build_v2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows, starts, total = mod.build()
    out = {}
    for r in rows:
        if r["kind"] in ("D", "V", "DEC") and r["spk"]:
            out.setdefault(r["scene"], {}).setdefault(r["spk"], []).append(r["id"])
    return out, total


def script(c, code):
    r = c.request("act", {"ops": [{"op": "script.run", "args": {"code": PRE + code}}]})
    if not r.get("ok"):
        return {"refusal": r.get("refusal")}
    op = r["result"]["ops"][0]
    return op.get("result") if op.get("ok") else {"refusal": op}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9841)
    ap.add_argument("--keep-house", action="store_true")
    a = ap.parse_args()
    c = SyncBridgeClient(port=a.port, session="places", timeout=240)
    ids, total = line_ids()
    print(f"script: {sum(len(v) for s in ids.values() for v in s.values())} spoken lines, {total:.0f} s")

    if not a.keep_house:   # wipe the placeholder house: object, mesh, materials it made, the tree
        print("wipe:", script(c, """
for name in ("house_gn",):
    ob = bpy.data.objects.get(name)
    if ob is not None: bpy.data.objects.remove(ob, do_unlink=True)
me = bpy.data.meshes.get("HousePlan")
if me is not None: bpy.data.meshes.remove(me)
t = bpy.data.node_groups.get("HouseGN")
if t is not None: bpy.data.node_groups.remove(t)
result = "house wiped"
"""))
    print("scene:", script(c, f"""
scene = bpy.data.scenes.get({SCENE!r}) or bpy.data.scenes.new({SCENE!r})
for ob in list(scene.collection.objects): bpy.data.objects.remove(ob, do_unlink=True)
me = bpy.data.meshes.new("ground"); me.from_pydata([(-40, -40, 0), (80, -40, 0), (80, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new("ground", me); scene.collection.objects.link(g); g.location = (20, 0, -0.001)
mat = bpy.data.materials.new("ground grey"); mat.diffuse_color = (0.45, 0.45, 0.45, 1); me.materials.append(mat)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3.0; sun.rotation_euler = (0.9, 0.2, 0.6)
scene.collection.objects.link(sun)
cam = bpy.data.objects.new("places camera", bpy.data.cameras.new("places camera")); cam.location = (24, -30, 22); cam.rotation_euler = (1.0, 0, 0.65)
scene.collection.objects.link(cam); scene.camera = cam
scene.world = bpy.data.worlds.new("places world"); scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.65, 0.7, 1)
result = {{"scene": scene.name}}
"""))
    x = 0.0
    report = {}
    for p in plan.PLACES:
        w = p["footprint"][0]
        speakers = []
        for s in p["speakers"]:
            lines = [i for sc in s["scenes"] for i in ids.get(sc, {}).get(s["character"], [])] if s["character"] else []
            speakers.append({**s, "lines": lines})
        payload = json.dumps({"plan": {k: p[k] for k in ("name", "footprint", "wall_height", "wall_thickness", "ceiling", "materials", "walls", "openings", "rooms", "furniture")},
                              "x": x, "speakers": speakers, "listener": p["listener"], "scenes": p["scenes"], "cones": plan.CONES}, ensure_ascii=False)
        out = script(c, f"""
data = json.loads({json.dumps(payload)})
p = data["plan"]; CONES = data["cones"]
prog = corpus.build("house_gn", plan=p, wall_height=p["wall_height"], wall_thickness=p["wall_thickness"], ceiling=p["ceiling"])
tree, host = prog["tree"], prog["mesh"]
tree.name = "Place " + p["name"]; host.name = "Plan " + p["name"]
scene = bpy.data.scenes[{SCENE!r}]
ob = bpy.data.objects.new(p["name"], host); scene.collection.objects.link(ob); ob.location = (data["x"], 0.0, 0.0)
ob.modifiers.new("place", "NODES").node_group = tree
made = []
for s in data["speakers"]:
    nm = "SPK " + p["name"] + " " + s["name"]
    old = bpy.data.objects.get(nm)
    if old is not None: bpy.data.objects.remove(old, do_unlink=True)
    spk = bpy.data.speakers.new(nm)
    so = bpy.data.objects.new(nm, spk); scene.collection.objects.link(so)
    so.location = (data["x"] + s["at"][0], s["at"][1], s["at"][2])
    # direction: a Blender speaker sounds along its local -Z (a camera's axis); aim it at the point it faces
    from mathutils import Vector
    target = Vector((data["x"] + s["faces"][0], s["faces"][1], s["faces"][2]))
    so.rotation_euler = (target - so.location).to_track_quat('-Z', 'Y').to_euler()
    inner, outer, outside = CONES[s["kind"]]
    spk.cone_angle_inner = inner; spk.cone_angle_outer = outer; spk.cone_volume_outer = outside
    spk.distance_reference = 1.0; spk.attenuation = 1.0
    so["spk_character"] = s["character"]; so["spk_kind"] = s["kind"]; so["spk_scenes"] = ",".join(s["scenes"])
    so["spk_lines"] = ",".join(s["lines"]); so["spk_note"] = s.get("note", ""); so["spk_faces"] = s["faces"]; so["spk_place_x"] = data["x"]
    made.append(nm)
lx, ly, lz = data["listener"]
lis = bpy.data.objects.new("LISTEN " + p["name"], None); scene.collection.objects.link(lis)
lis.location = (data["x"] + lx, ly, lz); lis.empty_display_type = "SINGLE_ARROW"; lis.empty_display_size = 0.6
result = {{"place": p["name"], "nodes": len(tree.nodes), "speakers": made, "x": data["x"]}}
""")
        print(p["name"], "->", json.dumps(out, ensure_ascii=False)[:300])
        report[p["name"]] = out
        x += w + 4.0
    # voice over: an empty at the listener of every place, never a speaker in a room
    print("verify:", script(c, f"""
scene = bpy.data.scenes[{SCENE!r}]
bpy.context.window.scene = scene
bpy.context.scene.frame_set(1)
from mathutils import Vector
bpy.context.view_layer.update()
out = {{}}
for ob in scene.collection.objects:
    if ob.type == "MESH" and ob.modifiers:
        st = inspect.evaluated_stats(ob); out[ob.name] = (st["verts"], st.get("size"), st.get("scale"))
dirs = {{}}
for ob in scene.collection.objects:
    if ob.type == "SPEAKER":
        d = ob.matrix_world.to_3x3() @ Vector((0, 0, -1))
        # the plan's x is local to the place, the object x carries the place offset: compare in the place's frame
        want = Vector((ob["spk_faces"][0], ob["spk_faces"][1], ob["spk_faces"][2])) - Vector((ob.location.x - ob["spk_place_x"], ob.location.y, ob.location.z))
        dirs[ob.name] = (round(d.z, 2), round(max(-1.0, d.dot(want.normalized())), 3), ob.data.cone_angle_inner, ob.data.cone_angle_outer, ob.data.cone_volume_outer)
result = {{"window scene": bpy.context.window.scene.name, "places": out, "speakers": len(dirs), "pointing_down": sum(1 for v in dirs.values() if v[0] < -0.5), "aim_error_deg_max": round(__import__("math").degrees(max(__import__("math").acos(min(1.0, v[1])) for v in dirs.values() if v[2] < 360)), 1), "sample": dict(list(dirs.items())[:4])}}
"""))
    r = c.request("act", {"ops": [{"op": "ui.view_all", "args": {"type": "VIEW_3D"}}]})
    print("view_all:", "ok" if r.get("ok") else r.get("refusal"))


if __name__ == "__main__":
    main()
