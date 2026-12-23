"""World bounds of a placed scene, dumped for `blagent scene check`. READ-ONLY: nothing is moved, nothing is saved.

Run it INSIDE Blender, either through the Blender Lab lane (9877) from the blagent venv:
    env -u VIRTUAL_ENV -u CONDA_PREFIX uv run python -c "from blagent.scene.blender_lane import rt; r = rt(\"exec(open('/home/riju279/Documents/code/blagent/scripts/scene_dump_bounds.py').read())\"); print(r['stdout'], r['stderr'])"
or headless on a COPY of the file (never the owner's open file) in a venv that has bpy:
    blender -b <copy.blend> --python scripts/scene_dump_bounds.py

Every ITEM_<name> root: the union of its mesh children's world bounds (c.matrix_world @ Vector(v) for v in c.bound_box).
Every mesh whose name starts with a BOUNDS_PREFIX (the shell): its own bounds. Writes <project>/<out> (metres):
    {"bounds", "items", "supports", "corridor", "ignore_prefixes", "missing_supports", "file"}
= the report `blagent scene check` reads. DEFAULTS is the worked example (the stairwell); override any key with a JSON
file of the same shape in SCENE_DUMP_CONFIG (set os.environ before the exec, or export it for the headless run).
"""
import json
import os

import bpy
from mathutils import Vector

DEFAULTS = {
    "project": "/home/riju279/Documents/code/sketch-bpy",
    "scene": "ROOM",                                   # None: the active scene
    "item_prefix": "ITEM_",
    "skip_items": ["room"],                            # the shell supports itself: never a support-gap candidate
    "bounds_prefixes": ["room_"],                      # shell meshes, by name prefix
    "supports": ["bricks", "table", "room_stairs_flight", "room_floor"],   # ITEM names, or object names
    "corridor": [0.0, 0.95, 0.0, 1.2],                 # x0, x1, y0, y1 in metres: the route from the entrance to the first step
    "ignore_prefixes": ["room_"],                      # the shell is not an intersection (things stand ON it)
    "out": "out/scene_check.json",                     # relative to the project
}


def world_bounds(objs):
    """[[x0, y0, z0], [x1, y1, z1]] in metres over the bound_box corners of the mesh objects, or None."""
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        return None
    return [[round(min(p[i] for p in pts), 4) for i in range(3)], [round(max(p[i] for p in pts), 4) for i in range(3)]]


def meshes_under(root):
    return ([root] if root.type == "MESH" else []) + [c for c in root.children_recursive if c.type == "MESH"]


def dump(cfg):
    sc = bpy.data.scenes.get(cfg["scene"]) if cfg.get("scene") else bpy.context.scene
    for vl in sc.view_layers:                            # the scene's OWN layers: bpy.context.view_layer may belong to
        vl.update()                                      # another scene (the owner's window), and then every child reads at the origin
    pre = cfg["item_prefix"]
    items, bounds = {}, {}
    for root in sorted(sc.objects, key=lambda o: o.name):
        if not root.name.startswith(pre):
            continue
        name = root.name[len(pre):]
        if name in cfg["skip_items"]:
            continue
        b = world_bounds(meshes_under(root))
        if b:
            items[name] = bounds[name] = b
    for o in sorted(sc.objects, key=lambda o: o.name):
        if o.type == "MESH" and any(o.name.startswith(p) for p in cfg["bounds_prefixes"]):
            b = world_bounds([o])
            if b:
                bounds[o.name] = b
    supports, missing = {}, []
    for name in cfg["supports"]:
        if name in items:
            supports[name] = items[name]
            continue
        ob = sc.objects.get(name) or sc.objects.get(pre + name)
        b = world_bounds(meshes_under(ob)) if ob is not None else None
        if b:
            supports[name] = b
        else:
            missing.append(name)
    rep = {"bounds": bounds, "items": items, "supports": supports, "corridor": cfg["corridor"],
           "ignore_prefixes": cfg["ignore_prefixes"], "missing_supports": missing, "file": bpy.data.filepath}
    path = os.path.join(cfg["project"], cfg["out"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(rep, fh, indent=1)
    print("SCENE_CHECK " + json.dumps({"path": path, "items": sorted(items), "shell_meshes": len(bounds) - len(items),
                                       "supports": sorted(supports), "missing_supports": missing}))


CFG = dict(DEFAULTS)
if os.environ.get("SCENE_DUMP_CONFIG"):
    with open(os.environ["SCENE_DUMP_CONFIG"]) as _fh:
        CFG.update(json.load(_fh))

dump(CFG)                                              # a script, never a module: it runs when exec'd or when Blender loads it
