"""BLAGENT BRIDGE v2 — single-file Blender 5.3 agent bridge.

Run: flatpak run org.blender.Blender --python blagent_bridge.py
  (detached: setsid nohup ... & disown, or terminal cleanup kills it)

CO-EXISTENCE (never freezes Blender):
- Socket work on a background thread (bpy never touched there).
- bpy.app.timers pump on the MAIN thread between UI events; timers do
  NOT swallow input: your mouse and keys keep working while the agent
  works in the same Blender.
- LONG PLANS ARE CHUNKED: the pump executes ops within a ~25 ms time
  budget per tick and continues next tick. A 500-op city builds over a
  few seconds with the UI fully live; the HUD shows progress.
- PARALLEL LANES SAFE: multiple clients may connect and submit plans
  concurrently; the pump applies plans ONE AT A TIME (the write lane
  is serialized, compute stays parallel on the host).

GEOMETRY NODES FIRST (owner ruling): gn.scatter_instances builds a
real parametric GN tree (points distributed on a surface, instances
with random scale) - non-destructive, tunable in the modifier panel.

NO SCRIPT FILES ON DISK (owner ruling): one-off code runs from
in-memory payloads only; the bridge never writes .py or temp files.
Disk writes happen only through allow_save (scene) and render outs.

Everything happens in the ONE open .blend file.
"""
import bpy
import mathutils
import json
import hashlib
import math
import os
import queue
import socketserver
import threading
import time
import traceback

PORT = int(os.environ.get("BLAGENT_PORT", "9841"))   # a worker pool runs one bridge per headless Blender, one port each
VALID_METHODS = ("act", "observe", "ping", "catalog", "api.map", "api.nodes")
TICK_TIME_BUDGET_S = 0.025  # max main-thread plan work per 50 ms tick
CENSUS_TIME_BUDGET_S = 0.025  # same law for the API census walk
MAX_OPS_PER_PLAN = 5000
JOB_TIMEOUT_S = 600
# flatpak /tmp is sandboxed: default the heartbeat under the script's
# own directory (Documents is bind-mounted, visible on BOTH sides).
HEARTBEAT_FILE = os.environ.get(
    "BLAGENT_HB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)),
                 ".hb", "bridge.log"))
HB = {"beats": 0, "jobs": 0}


def _hb(line):
    try:
        with open(HEARTBEAT_FILE, "a") as f:
            f.write("%.3f %s\n" % (time.time(), line))
    except Exception:
        pass

# ----------------------------------------------------------------------------
# Mini catalog
# ----------------------------------------------------------------------------
OPS = {
    "object.add_primitive": {
        "args": {
            "kind": ("enum", ("cube", "sphere", "cylinder", "plane",
                           "cone", "ico", "camera", "speaker",
                           "light"), True),
            "name": ("str", None, False),
            "size": ("float", (0.001, 1000.0), False),
            "scale": ("vec3", None, False),
            "location": ("vec3", None, False),
            "rotation": ("vec3", None, False),
        }
    },
    "transform.set_location": {"args": {"target": ("selector", None, True),
                                        "location": ("vec3", None, True)}},
    "transform.set_rotation_euler": {"args": {"target": ("selector", None, True),
                                              "rotation": ("vec3", None, True)}},
    "transform.set_scale": {"args": {"target": ("selector", None, True),
                                     "scale": ("vec3", None, True)}},
    "material.set_input": {
        "args": {"target": ("selector", None, True),
                 "input": ("enum", ("base_color", "metallic", "roughness", "alpha",
                                    "emission_color", "emission_strength"), True),
                 "value": ("float", (0.0, 100.0), True)}
    },
    "camera.add": {
        "args": {"name": ("str", None, False), "location": ("vec3", None, True),
                 "scene": ("str", None, False),
                 "target": ("vec3", None, True),
                 "focal_mm": ("float", (1.0, 1000.0), False),
                 "projection": ("enum", ("perspective", "orthographic"), False),
                 "ortho_scale": ("float", (0.001, 100000.0), False)}
    },
    "light.add": {
        "args": {"kind": ("enum", ("point", "sun", "spot", "area"), True),
                 "name": ("str", None, False), "location": ("vec3", None, True),
                 "target": ("vec3", None, False),
                 "energy": ("float", (0.0, 10000000.0), False)}
    },
    "gn.scatter_instances": {
        "args": {"ground": ("selector", None, True), "instance": ("selector", None, True),
                 "density": ("float", (0.0, 100000.0), False),
                 "scale_min": ("float", (0.001, 1000.0), False),
                 "scale_max": ("float", (0.001, 1000.0), False)}
    },
    "gp.trace_image": {
        "args": {"path": ("str", None, True), "name": ("str", None, False),
                 "threshold": ("float", (0.01, 0.99), False),
                 "turnpolicy": ("enum", ("BLACK", "WHITE", "LEFT", "RIGHT",
                                          "MINORITY", "MAJORITY", "RANDOM"),
                                False)}
    },
    "gp.read": {
        "args": {"target": ("selector", None, True)}, "reads": True
    },
    "ui.editor": {
        "args": {"type": ("enum", ("SEQUENCE_EDITOR", "DOPESHEET_EDITOR",
                                   "VIEW_3D", "IMAGE_EDITOR"), False)}
    },
    "scene.set_camera": {
        "args": {"name": ("str", None, True), "scene": ("str", None, False)}
    },
    "file.save_as": {
        "args": {"path": ("str", None, True)}
    },
    "solid.box": {
        "args": {"name": ("str", None, True),
                 "size": ("vec3", None, True),
                 "at": ("vec3", None, False),
                 "material": ("str", None, False)}
    },
    "solid.boolean": {
        "args": {"target": ("str", None, True),
                 "cutter": ("str", None, True),
                 "operation": ("enum", ["cut", "union", "intersect"],
                               True),
                 "keep_cutter": ("int", (0, 1), False)}
    },
    "mesh.verify": {
        "args": {"targets": ("list", None, False)}
    },
    "contact.check": {
        "args": {"pairs": ("list", None, True)}
    },
    "script.run": {
        "args": {"code": ("str", None, True),
                 "rollback": ("int", (0, 1), False)}
    },
    "review.frame": {
        "args": {"path": ("str", None, True),
                 "camera": ("str", None, False),
                 "engine": ("enum", ["workbench", "eevee"], False)}
    },
    "object.delete": {
        "args": {"targets": ("list", None, True),
                 "purge": ("float", (0.0, 1.0), False)}
    },
    "curve.new": {
        "args": {"name": ("str", None, False),
                 "points": ("list", None, True),
                 "mode": ("enum", ("open", "closed"), False)}
    },
    "material.apply": {
        "args": {"target": ("selector", None, True),
                 "spec_json": ("str", None, True)}
    },
    "material.read": {
        "args": {"target": ("str", None, True)}, "reads": True
    },
    "vse.add_image_strip": {
        "args": {"scene": ("str", None, False),
                 "path": ("str", None, True),
                 "name": ("str", None, False),
                 "channel": ("int", (1, 32), False),
                 "frame_start": ("int", None, False),
                 "frame_end": ("int", None, False)}
    },
    "audio.export_scene": {
        "args": {"scene": ("str", None, False),
                 "path": ("str", None, True)}, "reads": True
    },
    "render.passes": {
        "args": {"dir": ("str", None, True),
                 "frame_start": ("int", (1, 100000), False),
                 "frame_end": ("int", (1, 100000), False),
                 "passes": ("list", None, False)}
    },
    "vse.state": {
        "args": {"scene": ("str", None, False)}, "reads": True
    },
    "vse.clear": {
        "args": {"scene": ("str", None, False)}
    },
    "vse.add_scene_strip": {
        "args": {"scene": ("str", None, False), "source": ("str", None, True),
                 "name": ("str", None, False),
                 "channel": ("float", (1.0, 128.0), False),
                 "frame_start": ("float", (0.0, 100000.0), True),
                 "frame_end": ("float", (0.0, 100000.0), False)}
    },
    "vse.add_sound_strip": {
        "args": {"scene": ("str", None, False), "path": ("str", None, True),
                 "name": ("str", None, False),
                 "channel": ("float", (1.0, 128.0), False),
                 "frame_start": ("float", (0.0, 100000.0), True),
                 "pan": ("float", (-1.0, 1.0), False),
                 "volume_db": ("float", (-60.0, 12.0), False)}
    },
    "gp.draw": {
        "args": {"object": ("str", None, True), "frame": ("float", (0.0, 100000.0), False),
                 "layer": ("str", None, False), "material": ("str", None, False),
                 "color": ("vec3", None, False), "radius": ("float", (0.0, 1.0), False),
                 "strokes": ("list", None, True),
                 "curve": ("enum", ("POLY", "CATMULL_ROM"), False),
                 "clear_frame": ("bool", None, False)}
    },
    "vse.channel_name": {
        "args": {"scene": ("str", None, False), "channel": ("float", (1.0, 128.0), True),
                 "name": ("str", None, True), "mute": ("bool", None, False)}
    },
    "vse.add_color_strip": {
        "args": {"scene": ("str", None, False), "name": ("str", None, False),
                 "color": ("vec3", None, False),
                 "channel": ("float", (1.0, 128.0), False),
                 "frame_start": ("float", (0.0, 100000.0), True),
                 "frame_end": ("float", (0.0, 100000.0), True)}
    },
    "vse.add_text_strip": {
        "args": {"scene": ("str", None, False), "name": ("str", None, False),
                 "text": ("str", None, True),
                 "color": ("vec3", None, False),
                 "channel": ("float", (1.0, 128.0), False),
                 "frame_start": ("float", (0.0, 100000.0), True),
                 "frame_end": ("float", (0.0, 100000.0), True),
                 "font_size": ("float", (6.0, 400.0), False),
                 "location": ("list", None, False)}
    },
    "vse.add_marker": {
        "args": {"scene": ("str", None, False), "name": ("str", None, False),
                 "frame": ("float", (0.0, 100000.0), True)}
    },
    "object.add_grease_pencil": {
        "args": {"scene": ("str", None, False), "name": ("str", None, False)}
    },
    "scene.range": {
        "args": {"scene": ("str", None, False), "frame_start": ("float", (0.0, 100000.0), False),
                 "frame_end": ("float", (0.0, 100000.0), True), "fps": ("float", (1.0, 1000.0), False)}
    },
    "ui.scene": {
        "args": {"scene": ("str", None, True)}, "reads": True
    },
    "ui.view_all": {
        "args": {"type": ("enum", ("SEQUENCE_EDITOR", "VIEW_3D", "DOPESHEET_EDITOR"), True)}, "reads": True
    },
    "scene.ensure": {
        "args": {"name": ("str", None, True), "activate": ("bool", None, False)}
    },
    "scene.info": {
        "args": {"scene": ("str", None, True)}, "reads": True
    },
    "scene.new": {
        "args": {"name": ("str", None, True)}
    },
    "gn.new_group": {"args": {"name": ("str", None, True)}},
    "gn.add_node": {
        "args": {"group": ("selector", None, True), "type": ("str", None, True),
                 "name": ("str", None, False),
                 "x": ("float", (-100000.0, 100000.0), False),
                 "y": ("float", (-100000.0, 100000.0), False)}
    },
    "gn.set_param": {
        "args": {"group": ("selector", None, True), "node": ("str", None, True),
                 "input": ("str", None, True),
                 "value": ("float", (-1e9, 1e9), False),
                 "value_vec": ("vec3", None, False),
                 "value_obj": ("selector", None, False),
                 "value_mat": ("str", None, False),
                 "input_index": ("float", (0.0, 63.0), False)}
    },
    "gn.link": {
        "args": {"group": ("selector", None, True), "from_node": ("str", None, True),
                 "from_socket": ("str", None, True), "to_node": ("str", None, True),
                 "to_socket": ("str", None, True),
                 "from_index": ("float", (0.0, 63.0), False),
                 "to_index": ("float", (0.0, 63.0), False)}
    },
    "gn.expose_param": {
        "args": {"group": ("selector", None, True), "node": ("str", None, True),
                 "socket": ("str", None, True), "name": ("str", None, False),
                 "kind": ("enum", ("float", "int", "vector"), False)}
    },
    "gn.set_attr": {
        "args": {"group": ("selector", None, True), "node": ("str", None, True),
                 "attr": ("str", None, True), "value": ("str", None, True)}
    },
    "gn.attach": {"args": {"target": ("selector", None, True), "group": ("str", None, True)}},
    "gn.set_modifier_param": {
        "args": {"target": ("selector", None, True), "param": ("str", None, True),
                 "value": ("float", (-1e9, 1e9), False),
                 "value_vec": ("vec3", None, False)}
    },
    "gn.stats": {"args": {"target": ("selector", None, True)}, "reads": True},
    "scene.audit": {
        "args": {"floor_z": ("float", (-1e6, 1e6), False),
                 "max_objects": ("float", (1.0, 100000.0), False),
                 "max_pairs": ("float", (1.0, 1000000.0), False)},
        "reads": True,
    },
    "gn.fx": {
        "args": {"fx": ("str", None, True), "params": ("dict", None, False)}
    },
    "gn.pipe": {
        "args": {"target": ("selector", None, True), "name": ("str", None, False),
                 "chain": ("list", None, True)}
    },
    "gn.tune": {
        "args": {"target": ("selector", None, True), "fx": ("str", None, True),
                 "param": ("str", None, True),
                 "value": ("float", (-1e9, 1e9), False),
                 "value_vec": ("vec3", None, False)}
    },
    "observe.digest": {"args": {"level": ("enum", ("scene", "object"), False)}, "reads": True},
}

MAT_INPUT_MAP = {
    "base_color": "Base Color",
    "metallic": "Metallic",
    "roughness": "Roughness",
    "alpha": "Alpha",
    "emission_color": "Emission Color",
    "emission_strength": "Emission Strength",
}

PRIMITIVES = {
    "cube": bpy.ops.mesh.primitive_cube_add,
    "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
    "cylinder": bpy.ops.mesh.primitive_cylinder_add,
    "plane": bpy.ops.mesh.primitive_plane_add,
    "cone": bpy.ops.mesh.primitive_cone_add,
    "ico": bpy.ops.mesh.primitive_ico_sphere_add,
    # speaker only: camera/light have their own dedicated ops
    # (camera.add with look-at, light.add) — no duplicates in the
    # catalog (narrow-tools law).
    "speaker": bpy.ops.object.speaker_add,
}


class Refusal(Exception):
    def __init__(self, code, op=None, path=None, message="", fix=None):
        self.code, self.op, self.path, self.message, self.fix = code, op, path, message, fix
        super().__init__(message)


def did_you_mean(word, valid, n=5):
    import difflib
    close = difflib.get_close_matches(str(word), list(valid), n=n)
    if close:
        return f"did you mean '{close[0]}'? valid ({len(close)} of {len(valid)}): " + ", ".join(close)
    return f"valid names: {', '.join(list(valid)[:n])}"


def validate_args(op_name, raw):
    spec = OPS.get(op_name)
    if spec is None:
        raise Refusal(5, op=op_name, message=f"unknown op '{op_name}'",
                      fix=did_you_mean(op_name, OPS))
    valid_keys = list(spec["args"])
    for k in raw:
        if k not in valid_keys:
            raise Refusal(3, op=op_name, path=f"args.{k}", message=f"unknown argument '{k}'",
                          fix=did_you_mean(k, valid_keys))
    out = {}
    for name, (typ, lim, req) in spec["args"].items():
        if name not in raw:
            if req:
                raise Refusal(3, op=op_name, path=f"args.{name}",
                              message=f"missing required argument '{name}'")
            continue
        v = raw[name]
        if typ == "enum" and v not in lim:
            raise Refusal(3, op=op_name, path=f"args.{name}", message=f"invalid {name} '{v}'",
                          fix=did_you_mean(v, lim))
        if typ == "float":
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise Refusal(3, op=op_name, path=f"args.{name}",
                              message=f"{name} must be a number") from None
            if lim and not (lim[0] <= v <= lim[1]):
                raise Refusal(3, op=op_name, path=f"args.{name}",
                              message=f"{name}={v} out of range {list(lim)}",
                              fix=f"use [{lim[0]}, {lim[1]}]")
        if typ == "vec3" and not (isinstance(v, (list, tuple)) and len(v) == 3):
            raise Refusal(3, op=op_name, path=f"args.{name}", message=f"{name} must be [x, y, z]")
        if typ == "dict" and not isinstance(v, dict):
            raise Refusal(3, op=op_name, path=f"args.{name}", message=f"{name} must be an object")
        if typ == "list" and not isinstance(v, list):
            raise Refusal(3, op=op_name, path=f"args.{name}", message=f"{name} must be a list")
        out[name] = v
    return out


# ----------------------------------------------------------------------------
# Store (bpy access ONLY on the main thread)
# ----------------------------------------------------------------------------
class BridgeStore:
    def __init__(self):
        self.last_report = "bridge up"
        self.journal = []
        self._fx_n = 0

    def _objs(self):
        return {o.name: o for o in bpy.data.scenes[0].objects}

    def state_hash(self):
        h = hashlib.md5()
        for name in sorted(self._objs()):
            o = self._objs()[name]
            h.update(f"{name}|{tuple(round(c, 4) for c in o.location)}|"
                     f"{tuple(round(c, 4) for c in o.scale)}".encode())
        return h.hexdigest()[:12]

    def snapshot(self):
        snap = {"groups": {t.name for t in bpy.data.node_groups}, "objs": {},
                "scenes": {s.name for s in bpy.data.scenes}, "strips": {}}
        for name, o in self._objs().items():
            snap["objs"][name] = {"location": list(o.location),
                                  "rotation": list(o.rotation_euler),
                                  "scale": list(o.scale),
                                  "mods": [m.name for m in o.modifiers]}
        for sc in bpy.data.scenes:
            se = sc.sequence_editor
            if se is not None:
                snap["strips"][sc.name] = {(st.name, int(st.channel))
                                           for st in self._vse_strips(se)}
        return snap

    def rollback(self, snap):
        objs = self._objs()
        for name in list(objs):
            if name not in snap["objs"]:
                bpy.data.objects.remove(objs[name], do_unlink=True)
        for name, rec in snap["objs"].items():
            o = self._objs().get(name)
            if o is None:
                continue
            o.location, o.rotation_euler, o.scale = rec["location"], rec["rotation"], rec["scale"]
            for m in list(o.modifiers):  # remove modifiers the plan added
                if m.name not in rec["mods"]:
                    o.modifiers.remove(m)
        # remove strips the plan added (VSE lanes are transaction-covered)
        for sc in bpy.data.scenes:
            se = sc.sequence_editor
            if se is None:
                continue
            keep = snap["strips"].get(sc.name, set())
            for st in list(self._vse_strips(se)):
                if (st.name, int(st.channel)) not in keep:
                    try:
                        se.sequences.remove(st)
                    except Exception:
                        pass
        for sc in list(bpy.data.scenes):  # remove scenes the plan added
            if sc.name not in snap["scenes"] and len(bpy.data.scenes) > 1:
                try:
                    bpy.data.scenes.remove(sc)
                except Exception:
                    pass
        for grp in list(bpy.data.node_groups):  # remove groups the plan added
            if grp.name not in snap["groups"]:
                try:
                    if grp.users == 0:
                        bpy.data.node_groups.remove(grp)
                except Exception:
                    pass
        self.last_report = "rolled back"

    def resolve(self, sel):
        if not isinstance(sel, dict):
            raise Refusal(5, path="target", message="selector must be an object")
        kind, value = sel.get("kind", "named"), sel.get("value")
        if kind == "named":
            hits = [n for n in self._objs() if n == value]
        elif kind == "kind":
            hits = [n for n, o in self._objs().items() if o.type == "MESH"]
        else:
            raise Refusal(5, path="target.kind", message=f"unknown selector kind '{kind}'",
                          fix="valid: named, kind")
        if not hits:
            raise Refusal(5, path="target", message=f"selector resolved to nothing ('{value}')",
                          fix=f"objects: {', '.join(list(self._objs())[:12])}")
        return hits

    # -- op impls (each must be FAST; long plans are chunked across ticks) --
    MESH_KINDS = {"cube", "sphere", "cylinder", "plane", "cone", "ico"}

    def op_add_primitive(self, args):
        fn = PRIMITIVES[args["kind"]]
        kwargs = {"location": args.get("location", (0, 0, 0))}
        if args["kind"] in self.MESH_KINDS:
            kwargs["size"] = args.get("size", 1.0)
        if args.get("rotation"):
            kwargs["rotation"] = tuple(math.radians(d) for d in args["rotation"])
        fn(**kwargs)
        obj = bpy.context.active_object
        if args.get("scale"):
            obj.scale = args["scale"]
        if args.get("name"):
            obj.name = args["name"]
        return {"changed": [obj.name]}

    def op_set_location(self, args):
        names = self.resolve(args["target"])
        for n in names:
            self._objs()[n].location = args["location"]
        return {"changed": names}

    def op_set_rotation(self, args):
        names = self.resolve(args["target"])
        for n in names:
            self._objs()[n].rotation_euler = [math.radians(d) for d in args["rotation"]]
        return {"changed": names}

    def op_set_scale(self, args):
        names = self.resolve(args["target"])
        for n in names:
            self._objs()[n].scale = args["scale"]
        return {"changed": names}

    def _principled(self, obj_name):
        o = self._objs()[obj_name]
        mat = o.active_material
        if mat is None:
            mat = bpy.data.materials.new(name=f"{obj_name}_mat")
            mat.use_nodes = True
            o.data.materials.append(mat)
        if not mat.use_nodes:
            mat.use_nodes = True
        return next((nd for nd in mat.node_tree.nodes
                     if nd.type == "BSDF_PRINCIPLED"), None)

    def op_material_input(self, args):
        names = self.resolve(args["target"])
        bl_name = MAT_INPUT_MAP[args["input"]]
        v = args["value"]
        for n in names:
            node = self._principled(n)
            if node is None or bl_name not in node.inputs:
                raise Refusal(5, path="args.input",
                              message=f"input '{args['input']}' not available")
            if args["input"] in ("base_color", "emission_color"):
                node.inputs[bl_name].default_value = (v, v, v, 1.0)
            else:
                node.inputs[bl_name].default_value = v
        return {"changed": names}

    def op_camera_add(self, args):
        loc = args["location"]
        tgt = args.get("target", (0.0, 0.0, 0.0))
        direction = (tgt[0] - loc[0], tgt[1] - loc[1], tgt[2] - loc[2])
        rot = self._look_at_euler(direction)
        sc = None
        if args.get("scene"):
            sc = bpy.data.scenes.get(args["scene"])
            if sc is None:
                raise Refusal(5, path="args.scene", message=f"no scene '{args['scene']}'")
            self._activate_scene(sc)
        bpy.ops.object.camera_add(location=loc, rotation=rot)
        cam = bpy.context.active_object
        cam.data.lens = args.get("focal_mm", 50.0)
        if args.get("projection") == "orthographic":
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = args.get("ortho_scale", 2.0)
        if args.get("name"):
            cam.name = args["name"]
        if sc is not None:
            # the camera belongs to the named scene even without a window
            # context (headless), and becomes that scene's camera
            for coll in list(cam.users_collection):
                coll.objects.unlink(cam)
            sc.collection.objects.link(cam)
            sc.camera = cam
        return {"changed": [cam.name]}

    def op_light_add(self, args):
        loc = args["location"]
        rot = self._look_at_euler(args.get("target", (0.0, 0.0, -1.0))) \
            if args.get("target") else (0.0, 0.0, 0.0)
        bpy.ops.object.light_add(type=args["kind"].upper(), location=loc, rotation=rot)
        light = bpy.context.active_object
        light.data.energy = args.get("energy", 100.0 if args["kind"] != "sun" else 3.0)
        if args.get("name"):
            light.name = args["name"]
        return {"changed": [light.name]}

    @staticmethod
    def _look_at_euler(direction):
        from mathutils import Vector
        d = Vector(direction)
        if d.length == 0:
            return (0.0, 0.0, 0.0)
        q = d.to_track_quat("-Z", "Y")
        return tuple(q.to_euler())

    def op_gn_scatter(self, args):
        ground_name = self.resolve(args["ground"])[0]
        inst_name = self.resolve(args["instance"])[0]
        ground = self._objs()[ground_name]
        inst_obj = self._objs()[inst_name]
        tree = bpy.data.node_groups.new("blagent_scatter", "GeometryNodeTree")
        tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        pi_density = tree.interface.new_socket("Density", in_out="INPUT",
                                               socket_type="NodeSocketFloat")
        pi_smin = tree.interface.new_socket("Scale Min", in_out="INPUT",
                                            socket_type="NodeSocketFloat")
        pi_smax = tree.interface.new_socket("Scale Max", in_out="INPUT",
                                            socket_type="NodeSocketFloat")
        pi_density.default_value = args.get("density", 5.0)
        pi_smin.default_value = args.get("scale_min", 0.8)
        pi_smax.default_value = args.get("scale_max", 1.6)
        n_in = tree.nodes.new("NodeGroupInput")
        n_dist = tree.nodes.new("GeometryNodeDistributePointsOnFaces")
        n_rand = tree.nodes.new("FunctionNodeRandomValue")
        n_rand.data_type = "FLOAT_VECTOR"
        n_obj = tree.nodes.new("GeometryNodeObjectInfo")
        n_obj.inputs["Object"].default_value = inst_obj
        n_inst = tree.nodes.new("GeometryNodeInstanceOnPoints")
        n_out = tree.nodes.new("NodeGroupOutput")
        links = tree.links
        links.new(n_in.outputs["Geometry"], n_dist.inputs["Mesh"])
        links.new(n_in.outputs["Density"], n_dist.inputs["Density"])
        links.new(n_dist.outputs["Points"], n_inst.inputs["Points"])
        links.new(n_obj.outputs["Geometry"], n_inst.inputs["Instance"])
        links.new(n_rand.outputs["Value"], n_inst.inputs["Scale"])
        links.new(n_inst.outputs["Instances"], n_out.inputs["Geometry"])
        links.new(n_in.outputs["Scale Min"], n_rand.inputs["Min"])
        links.new(n_in.outputs["Scale Max"], n_rand.inputs["Max"])
        mod = ground.modifiers.new(name="blagent_scatter", type="NODES")
        mod.node_group = tree
        _tag_redraw_3d()
        return {"changed": [f"{ground_name}+gn_scatter({inst_name})"]}

    # ---------------- GEOMETRY NODES FX LAYER (SOLID surface) ---------------
    # Each fx = one responsibility, its own params, composable via the
    # modifier stack. The caller states intent + parameters; the bridge
    # wires nodes. Single responsibility / interface segregation: only the
    # fx's own knobs are exposed. Dependency inversion: the caller depends
    # on the fx contract, never on Blender node internals.
    def _fx_tree(self, base_name):
        name = f"fx_{base_name}_{self._fx_n}"
        self._fx_n += 1
        tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
        tree.interface.new_socket("Geometry", in_out="INPUT",
                                  socket_type="NodeSocketGeometry")
        tree.interface.new_socket("Geometry", in_out="OUTPUT",
                                  socket_type="NodeSocketGeometry")
        n_in = tree.nodes.new("NodeGroupInput")
        n_in.location = (-400, 0)
        n_out = tree.nodes.new("NodeGroupOutput")
        n_out.location = (400, 0)
        return tree, n_in, n_out, name

    def op_gn_fx(self, args):
        fx = args["fx"]
        spec = FX_SPECS.get(fx)
        if spec is None:
            raise Refusal(5, op="gn.fx",
                          message=f"unknown fx '{fx}'",
                          fix=did_you_mean(fx, FX_SPECS))
        params = _validate_fx_params(fx, args.get("params", {}), self)
        tree, n_in, n_out, name = self._fx_tree(fx)
        spec["build"](tree, n_in, n_out, params)
        return {"changed": [name], "fx": fx}

    def op_gn_pipe(self, args):
        target_name = self.resolve(args["target"])[0]
        chain = args.get("chain", [])
        if not (1 <= len(chain) <= 30):
            raise Refusal(3, op="gn.pipe",
                          message=f"chain needs 1..30 steps, got {len(chain)}")
        obj = self._objs()[target_name]
        built = []
        for step in chain:
            if not isinstance(step, dict) or "fx" not in step:
                raise Refusal(3, op="gn.pipe",
                              message="every chain step needs an 'fx' name")
            fx = step["fx"]
            spec = FX_SPECS.get(fx)
            if spec is None:
                raise Refusal(5, op="gn.pipe",
                              message=f"unknown fx '{fx}'",
                              fix=did_you_mean(fx, FX_SPECS))
            params = _validate_fx_params(fx, step.get("params", {}), self)
            tree, n_in, n_out, name = self._fx_tree(fx)
            spec["build"](tree, n_in, n_out, params)
            mod = obj.modifiers.new(name=name, type="NODES")
            mod.node_group = tree
            built.append(name)
        _tag_redraw_3d()
        return {"changed": [target_name], "chain": built}

    def op_gn_tune(self, args):
        target_name = self.resolve(args["target"])[0]
        fx_name, param = args["fx"], args["param"]
        obj = self._objs()[target_name]
        mods = [m for m in obj.modifiers
                if m.type == "NODES" and m.node_group and m.node_group.name == fx_name]
        if not mods:
            all_mods = [m.name for m in obj.modifiers] or ["(none)"]
            raise Refusal(5, op="gn.tune", path="args.fx",
                          message=f"no GN modifier '{fx_name}' on '{target_name}'",
                          fix=f"modifiers: {', '.join(all_mods)}")
        mod = mods[0]
        tree = mod.node_group
        iface = [s for s in tree.interface.items_tree
                 if s.in_out == "INPUT" and s.item_type == "SOCKET"]
        names = [s.name for s in iface]
        if param not in names:
            raise Refusal(5, op="gn.tune", path="args.param",
                          message=f"param '{param}' not on fx '{fx_name}'",
                          fix=did_you_mean(param, names))
        socket = iface[names.index(param)]
        vec = args.get("value_vec")
        value = tuple(vec) if vec else args["value"]
        if socket.socket_type == "NodeSocketInt":
            value = int(value)
        _set_modifier_input(mod, socket, value)
        return {"changed": [f"{target_name}.{fx_name}.{param}"]}

    def op_gn_stats(self, args):
        target_name = self.resolve(args["target"])[0]
        obj = self._objs()[target_name]
        n_mods = len(obj.modifiers)
        deps = bpy.context.evaluated_depsgraph_get()
        ob_eval = obj.evaluated_get(deps)
        me = ob_eval.to_mesh()
        try:
            stats = {"vertices": len(me.vertices), "polygons": len(me.polygons)}
        finally:
            ob_eval.to_mesh_clear()
        return {"target": target_name, "n_modifiers": n_mods, **stats}

    # ---------------- raw node primitives (guide-tier / internal) ----------
    def _gn_tree(self, group_sel):
        name = group_sel.get("value") if isinstance(group_sel, dict) else group_sel
        tree = bpy.data.node_groups.get(name) if name else None
        if tree is None or tree.type != "GEOMETRY":
            known = [t.name for t in bpy.data.node_groups if t.type == "GEOMETRY"][:12]
            raise Refusal(5, path="args.group", message=f"no geometry node group '{name}'",
                          fix=f"groups: {', '.join(known) or '(none)'}")
        return tree

    def op_gn_new_group(self, args):
        name = args["name"]
        if name in bpy.data.node_groups:
            raise Refusal(5, path="args.name", message=f"group '{name}' already exists")
        tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
        tree.interface.new_socket("Geometry", in_out="INPUT",
                                  socket_type="NodeSocketGeometry")
        tree.interface.new_socket("Geometry", in_out="OUTPUT",
                                  socket_type="NodeSocketGeometry")
        return {"changed": [name]}

    def op_gn_add_node(self, args):
        tree = self._gn_tree(args["group"])
        ntype = args["type"]
        cls = getattr(bpy.types, ntype, None)
        if cls is None or not issubclass(cls, bpy.types.Node):
            known = _node_type_names()[:8] + ["GeometryNodeMeshGrid",
                                              "GeometryNodeTransform"]
            raise Refusal(5, path="args.type", message=f"unknown node type '{ntype}'",
                          fix=did_you_mean(ntype, known))
        node = tree.nodes.new(ntype)
        if args.get("name"):
            node.name = args["name"]
        node.location = (args.get("x", 0.0), args.get("y", 0.0))
        return {"changed": [f"{tree.name}.{node.name}"]}

    def op_gn_set_param(self, args):
        tree = self._gn_tree(args["group"])
        node = tree.nodes.get(args["node"])
        if node is None:
            raise Refusal(5, path="args.node", message=f"no node '{args['node']}'",
                          fix=did_you_mean(args["node"], tree.nodes.keys()))
        socket = self._sock(node.inputs, args["input"], args.get("input_index"))
        if socket is None:
            raise Refusal(5, path="args.input", message=f"no input '{args['input']}'",
                          fix=did_you_mean(args["input"], node.inputs.keys()))
        given = [k for k in ("value", "value_vec", "value_obj",
                             "value_mat")
                 if args.get(k) is not None]
        if len(given) != 1:
            raise Refusal(3, path="args",
                          message="exactly one of value / value_vec / "
                                  "value_obj / value_mat")
        if given[0] == "value":
            val = args["value"]
            if getattr(socket, "type", "") == "INT":
                val = int(val)
            socket.default_value = val
        elif given[0] == "value_vec":
            socket.default_value = tuple(args["value_vec"])
        elif given[0] == "value_mat":
            mat = bpy.data.materials.get(args["value_mat"])
            if mat is None:
                raise Refusal(5, path="args.value_mat",
                              message=f"no material '{args['value_mat']}'",
                              fix=f"materials: {', '.join(
                                  list(bpy.data.materials.keys())[:12])}")
            socket.default_value = mat
        else:
            obj_name = self.resolve(args["value_obj"])[0]
            socket.default_value = self._objs()[obj_name]
        return {"changed": [f"{tree.name}.{node.name}.{args['input']}"]}

    def op_gn_link(self, args):
        tree = self._gn_tree(args["group"])
        a = tree.nodes.get(args["from_node"])
        b = tree.nodes.get(args["to_node"])
        for n, key in ((a, "from_node"), (b, "to_node")):
            if n is None:
                raise Refusal(5, path=f"args.{key}", message=f"no node '{args[key]}'",
                              fix=did_you_mean(args[key], tree.nodes.keys()))
        so = self._sock(a.outputs, args["from_socket"], args.get("from_index"))
        si = self._sock(b.inputs, args["to_socket"], args.get("to_index"))
        for sock, key in ((so, "from_socket"), (si, "to_socket")):
            if sock is None:
                raise Refusal(5, path=f"args.{key}", message=f"no socket '{args[key]}'",
                              fix=None)
        tree.links.new(so, si)
        return {"changed": [f"{tree.name}: {args['from_node']}.{args['from_socket']}"
                            f" -> {args['to_node']}.{args['to_socket']}"]}

    @staticmethod
    def _sock(coll, name, index):
        """Socket by name, or by INDEX when names are ambiguous (Math
        nodes have two inputs both called 'Value' — the second is
        unreachable by name). Generic primitive completeness."""
        if index is not None and int(index) >= 0:
            return coll[int(index)]
        return coll.get(name)

    def op_gn_expose_param(self, args):
        tree = self._gn_tree(args["group"])
        node = tree.nodes.get(args["node"])
        if node is None:
            raise Refusal(5, path="args.node", message=f"no node '{args['node']}'",
                          fix=did_you_mean(args["node"], tree.nodes.keys()))
        socket = node.inputs.get(args["socket"])
        if socket is None:
            raise Refusal(5, path="args.socket", message=f"no input '{args['socket']}'",
                          fix=did_you_mean(args["socket"], node.inputs.keys()))
        name = args.get("name") or args["socket"]
        kind = args.get("kind", "float")
        stype = {"float": "NodeSocketFloat", "int": "NodeSocketInt",
                 "vector": "NodeSocketVector"}[kind]
        tree.interface.new_socket(name, in_out="INPUT", socket_type=stype)
        g_in = next((n for n in tree.nodes if n.bl_idname == "NodeGroupInput"), None)
        if g_in is None:
            g_in = tree.nodes.new("NodeGroupInput")
            g_in.location = (-400, 0)
        tree.links.new(g_in.outputs.get(name), socket)
        return {"changed": [f"{tree.name}.{name}"]}

    def op_gn_set_attr(self, args):
        """Raw-primitive node attribute (operation/data_type/input_type).
        Needed so derived dimensions (Length/2, A-2*t) can be built as
        math chains — the core of semantic decomposition."""
        allowed = ("operation", "data_type", "input_type")
        attr = args["attr"]
        if attr not in allowed:
            raise Refusal(3, path="args.attr",
                          message=f"attr must be one of {allowed}")
        tree = self._gn_tree(args["group"])
        node = tree.nodes.get(args["node"])
        if node is None:
            raise Refusal(5, path="args.node", message=f"no node '{args['node']}'",
                          fix=did_you_mean(args["node"], tree.nodes.keys()))
        setattr(node, attr, args["value"])
        return {"changed": [f"{tree.name}.{args['node']}.{attr}={args['value']}"]}

    def op_gn_attach(self, args):
        target_name = self.resolve(args["target"])[0]
        obj = self._objs()[target_name]
        tree = self._gn_tree(args["group"])
        mod = obj.modifiers.new(name=tree.name, type="NODES")
        mod.node_group = tree
        return {"changed": [f"{target_name}+{tree.name}"]}

    def op_gn_set_modifier_param(self, args):
        return self.op_gn_tune({"target": args["target"], "fx": args["group"],
                                "param": args["param"],
                                "value": args.get("value"),
                                "value_vec": args.get("value_vec")})

    @staticmethod
    def _vse_strips(se):
        """All strips of a sequence editor, tolerant of the 5.x VSE API
        rework ('sequences_all' is gone; strips may live elsewhere)."""
        for attr in ("sequences_all", "strips", "sequences"):
            coll = getattr(se, attr, None)
            if coll is not None and hasattr(coll, "__iter__"):
                return coll
        return []

    @staticmethod
    def _vse_new(se):
        """The collection that CREATES strips (new_scene/new_sound/...)."""
        for attr in ("sequences", "strips"):
            coll = getattr(se, attr, None)
            if coll is not None and hasattr(coll, "new_scene"):
                return coll
        raise Refusal(5, path="args",
                      message="no strip-creation API on this Blender build")

    def _vse(self, scene_name):
        """Sequence editor of a scene (default scene when unnamed),
        created on demand. VSE ops are scene-scoped: multiple 3D scenes
        can each carry their own editor; the timeline scene is the one
        whose strips play the film (owner: full Blender capacity)."""
        sc = bpy.data.scenes[scene_name] if scene_name \
            else bpy.data.scenes[bpy.context.scene.name]
        if sc.sequence_editor is None:
            sc.sequence_editor_create()
        return sc, sc.sequence_editor

    def op_scene_new(self, args):
        bpy.ops.scene.new(type="EMPTY")
        sc = bpy.context.scene
        if sc is None:
            raise Refusal(5, path="args", message="scene.new: no active scene")
        sc.name = args["name"]
        return {"changed": [sc.name]}

    def op_vse_add_scene_strip(self, args):
        """A whole 3D scene as a film strip (owner ruling: the new VSE
        takes multiple 3D scenes as strips; compositor latches later)."""
        _, se = self._vse(args.get("scene"))
        src = bpy.data.scenes.get(args["source"])
        if src is None:
            raise Refusal(5, path="args.source",
                          message=f"no scene '{args['source']}'",
                          fix=f"scenes: {', '.join(bpy.data.scenes.keys())[:12]}")
        channel = int(args.get("channel", 1.0))
        start = int(args["frame_start"])
        try:
            strip = self._vse_new(se).new_scene(args.get("name") or args["source"],
                                           src, channel, start)
        except (RuntimeError, TypeError) as e:
            raise Refusal(5, path="args",
                          message=f"scene strip failed: {e}")
        if args.get("frame_end"):
            strip.frame_final_end = int(args["frame_end"])
        return {"changed": [f"{se.id_data.name}:{strip.name}"]}

    def op_vse_add_sound_strip(self, args):
        _, se = self._vse(args.get("scene"))
        path = args["path"]
        if not os.path.isfile(path):
            raise Refusal(5, path="args.path", message=f"no audio file '{path}'")
        channel = int(args.get("channel", 2.0))
        strip = self._vse_new(se).new_sound(args.get("name") or
                                       os.path.basename(path), path,
                                       channel, int(args["frame_start"]))
        if args.get("pan") is not None:
            # directionality in the stereo field: -1 full left .. 1 full right
            strip.pan = float(args["pan"])
        if args.get("volume_db") is not None:
            # 5.3: strip.volume is a linear factor (hard range 0..100)
            strip.volume = 10.0 ** (float(args["volume_db"]) / 20.0)
        return {"changed": [f"{se.id_data.name}:{strip.name}"]}

    def op_gp_draw(self, args):
        """Draw strokes into a Grease Pencil object at a frame (the
        storyboard's native surface, Blender 4.4+ drawing API).
        strokes = [[(x, y, z), ...], ...] in the object's local space; a
        drawing holds until the layer's next keyframe, so one frame per
        beat is a board. `color` (RGB) picks or makes a stroke material
        of that colour on the object; without it slot 0 is used."""
        ob = bpy.data.objects.get(args["object"])
        if ob is None or ob.type != "GREASEPENCIL":
            raise Refusal(4, path="args.object", message=f"no Grease Pencil object named {args['object']!r}")
        gpd = ob.data
        lname = args.get("layer") or (gpd.layers[0].name if len(gpd.layers) else "Lines")
        layer = next((l for l in gpd.layers if l.name == lname), None)
        if layer is None:
            layer = gpd.layers.new(lname)
        fno = int(args.get("frame") or 1)
        fr = next((f for f in layer.frames if f.frame_number == fno), None)
        if fr is None:
            fr = layer.frames.new(fno)
        dr = fr.drawing
        if args.get("clear_frame"):
            dr.remove_strokes()
        strokes = [st for st in args["strokes"] if st and len(st) >= 2]
        if not strokes:
            return {"changed": [f"{ob.name}@{fno}: cleared"]}
        # material: by name, by colour (made once per object), else slot 0
        mi = 0
        if args.get("color"):
            rgb = tuple(float(x) for x in args["color"])
            name = args.get("material") or "Board #%02x%02x%02x" % tuple(int(round(255 * min(1.0, max(0.0, c)))) for c in rgb)
            mat = bpy.data.materials.get(name)
            if mat is None:
                base = bpy.data.materials.get("Solid Stroke")
                mat = base.copy() if base else bpy.data.materials.new(name)
                mat.name = name
                mat.grease_pencil.color = (*rgb, 1.0)
            slots = [m.name if m else None for m in gpd.materials]
            if name not in slots:
                gpd.materials.append(mat)
                slots.append(name)
            mi = slots.index(name)
        elif args.get("material"):
            slots = [m.name if m else None for m in gpd.materials]
            if args["material"] not in slots:
                mat = bpy.data.materials.get(args["material"])
                if mat is None:
                    raise Refusal(4, path="args.material", message=f"no material named {args['material']!r}")
                gpd.materials.append(mat)
                slots.append(args["material"])
            mi = slots.index(args["material"])
        elif len(gpd.materials) == 0:
            base = bpy.data.materials.get("Solid Stroke")
            if base is None:
                raise Refusal(4, path="args.material", message="the object has no material and 'Solid Stroke' is not in the file")
            gpd.materials.append(base)
        n0 = len(dr.attributes["position"].data)
        c0 = len(dr.curve_offsets) - 1
        dr.add_strokes([len(st) for st in strokes])
        pos = dr.attributes["position"]
        radius = dr.attributes.get("radius") or dr.attributes.new("radius", "FLOAT", "POINT")
        i = n0
        for st in strokes:
            for pt in st:
                pos.data[i].vector = (float(pt[0]), float(pt[1]), float(pt[2]))
                radius.data[i].value = float(args.get("radius") or 0.012)
                i += 1
        if "material_index" not in dr.attributes:
            dr.attributes.new("material_index", "INT", "CURVE")
        midx = dr.attributes["material_index"]
        for ci in range(c0, len(dr.curve_offsets) - 1):
            midx.data[ci].value = mi
        dr.set_types(type=args.get("curve") or "POLY", indices=list(range(c0, len(dr.curve_offsets) - 1)))
        dr.tag_positions_changed()
        return {"changed": [f"{ob.name}@{fno}: {len(strokes)} strokes, {i - n0} points, material slot {mi}"]}

    def op_vse_channel_name(self, args):
        """Name a sequencer channel (5.x: SequenceEditor.channels, a named,
        mutable collection). Every channel names what it holds and why it
        exists (owner, 19 Dec); 'Channel 3' says nothing."""
        _, se = self._vse(args.get("scene"))
        n = int(args["channel"])
        if not (1 <= n < len(se.channels)):
            raise Refusal(5, path="args.channel", message=f"channel {n} outside 1..{len(se.channels) - 1}")
        ch = se.channels[n]                # 5.3 measured: the row of strip channel c IS channels[c]
        # channel names are unique per scene: a stale copy of this name on
        # another row (an earlier off-by-one run) goes back to its default
        for i, other in enumerate(se.channels):
            if i != n and other.name == args["name"]:
                other.name = f"Channel {i}"
        old = ch.name
        ch.name = args["name"]
        if args.get("mute") is not None:
            ch.mute = bool(args["mute"])
        return {"changed": [f"{se.id_data.name}: channel {n} '{old}' -> '{ch.name}'"]}

    def op_vse_add_color_strip(self, args):
        _, se = self._vse(args.get("scene"))
        channel = int(args.get("channel", 1.0))
        start = int(args["frame_start"])
        length = max(1, int(args["frame_end"]) - start)
        try:
            # Blender 5.3: new_effect(name, type, channel, frame_start,
            # length=...) — 'frame_end' kwarg is gone
            strip = self._vse_new(se).new_effect(
                args.get("name") or "card", "COLOR", channel, start,
                length=length)
        except (RuntimeError, TypeError) as e:
            raise Refusal(5, path="args", message=f"color strip failed: {e}")
        if args.get("color"):
            strip.color = tuple(args["color"])
        return {"changed": [f"{se.id_data.name}:{strip.name}"]}

    def op_vse_add_text_strip(self, args):
        """A TEXT effect strip (subtitles, review cards). Needs its own
        Text datablock; the strip owns it."""
        _, se = self._vse(args.get("scene"))
        channel = int(args.get("channel", 6.0))
        start = int(args["frame_start"])
        length = max(1, int(args["frame_end"]) - start)
        try:
            strip = self._vse_new(se).new_effect(
                args.get("name") or "text", "TEXT", channel, start, length=length)
            # Blender 4.2+/5.x: the body is a plain string on the strip
            strip.text = str(args["text"])
        except (RuntimeError, TypeError) as e:
            raise Refusal(5, path="args", message=f"text strip failed: {e}")
        if args.get("color"):
            # a text strip's colour is RGBA
            strip.color = (*tuple(args["color"])[:3], 1.0)
        if args.get("font_size"):
            strip.font_size = float(args["font_size"])
        if args.get("location"):
            strip.location = (float(args["location"][0]), float(args["location"][1]))
        # 5.x names (probed): alignment_x / anchor_x / anchor_y; a dark box keeps
        # Bengali glyphs readable over any footage. Best effort: layout never refuses.
        for attr, val in (("anchor_x", "CENTER"), ("anchor_y", "BOTTOM"),
                          ("alignment_x", "CENTER")):
            try:
                setattr(strip, attr, val)
            except (TypeError, ValueError, AttributeError):
                pass
        try:
            strip.use_box = True
            strip.box_color = (0.0, 0.0, 0.0, 0.6)
        except (TypeError, AttributeError):
            pass
        return {"changed": [f"{se.id_data.name}:{strip.name}"]}

    def op_vse_add_marker(self, args):
        """A timeline marker (scene and song titles the owner reads)."""
        sc, _ = self._vse(args.get("scene"))
        m = sc.timeline_markers.new(
            args.get("name") or "mark", frame=int(round(args["frame"])))
        return {"changed": [f"{sc.name}:{m.name}@{m.frame}"]}

    def op_object_add_grease_pencil(self, args):
        """A Grease Pencil object with one layer and a first frame —
        the storyboard's drawing surface (the Storyboarding template's
        'Stroke' object). Linked into the named scene; no context relied on."""
        sc = bpy.data.scenes[args.get("scene") or bpy.context.scene.name] \
            if args.get("scene") else bpy.context.scene
        name = args.get("name") or "Stroke"
        gpd = bpy.data.grease_pencils.new(name)   # 5.x: GreasePencil (v3) data
        ob = bpy.data.objects.new(name, gpd)
        sc.collection.objects.link(ob)
        try:
            # the template's stroke objects: a Lines layer and a Fills layer, frame 1
            gpd.layers.new("Lines").frames.new(1)
            gpd.layers.new("Fills").frames.new(1)
        except (RuntimeError, TypeError, AttributeError):
            pass
        return {"changed": [f"{sc.name}:{ob.name}"]}

    def op_scene_range(self, args):
        """Frame range (and fps) of a scene — a shot's length in the cut."""
        sc = bpy.data.scenes[args.get("scene") or bpy.context.scene.name]
        if args.get("frame_start") is not None:
            sc.frame_start = int(round(args["frame_start"]))
        sc.frame_end = int(round(args["frame_end"]))
        if args.get("fps"):
            sc.render.fps = int(round(args["fps"]))
        return {"changed": [f"{sc.name}:{sc.frame_start}-{sc.frame_end}"]}

    def op_ui_scene(self, args):
        """Make every window show a scene (the Edit scene, so an unpinned
        sequencer shows the cut). GUI only."""
        if bpy.app.background:
            raise Refusal(5, path="type", message="ui.scene is GUI-only")
        sc = bpy.data.scenes.get(args["scene"])
        if sc is None:
            raise Refusal(5, path="args.scene", message=f"no scene '{args['scene']}'")
        for w in bpy.context.window_manager.windows:
            w.scene = sc
        return {"scene": sc.name, "windows": len(bpy.context.window_manager.windows)}

    def op_ui_view_all(self, args):
        """Frame everything in the editor of a type — the sequencer shows
        the whole cut at a glance instead of its first seconds. GUI only."""
        if bpy.app.background:
            raise Refusal(5, path="type", message="ui.view_all is GUI-only")
        t = args["type"]
        # the LARGEST area of that type: a layout can hold a thin header
        # strip of the same editor type (measured: a 26 px one in the
        # Storyboarding template) and framing that one frames nothing
        win = area = None
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == t and (area is None or a.width * a.height > area.width * area.height):
                    win, area = w, a
        if area is None:
            raise Refusal(5, path="args", message=f"no {t} area on screen")
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        op = {"SEQUENCE_EDITOR": bpy.ops.sequencer.view_all,
              "VIEW_3D": bpy.ops.view3d.view_all,
              "DOPESHEET_EDITOR": bpy.ops.action.view_all}[t]
        with bpy.context.temp_override(window=win, screen=win.screen, area=area,
                                       region=region, scene=win.scene):
            ret = op()
        return {"changed": [f"view_all {t} {area.width}x{area.height}"], "op": str(ret)}

    def _activate_scene(self, sc):
        if not bpy.app.background:
            for w in bpy.context.window_manager.windows:
                w.scene = sc

    def op_scene_ensure(self, args):
        """A scene by name, created (EMPTY) only if missing — re-syncs never
        make 'S3.001'. Optionally made active so following ops land in it."""
        name = args["name"]
        sc = bpy.data.scenes.get(name)
        created = False
        if sc is None:
            bpy.ops.scene.new(type="EMPTY")
            sc = bpy.context.scene
            sc.name = name
            created = True
        if args.get("activate"):
            self._activate_scene(sc)
        return {"scene": sc.name, "created": created}

    def op_scene_info(self, args):
        """What a scene holds: its camera, its Grease Pencil objects, its
        range. The storyboard builder asks before it creates."""
        sc = bpy.data.scenes.get(args["scene"])
        if sc is None:
            # a read answers; it never refuses the batch it travels in
            return {"scene": args["scene"], "missing": True}
        return {"scene": sc.name, "camera": sc.camera.name if sc.camera else None,
                "grease_pencil": [o.name for o in sc.objects if o.type == "GREASEPENCIL"],
                "objects": [o.name for o in sc.objects],
                "frame_start": sc.frame_start, "frame_end": sc.frame_end, "fps": sc.render.fps}

    def _strip_remove(self, se, st) -> bool:
        """Remove one strip, VERIFIED — a 5.3 collection may accept the
        call without removing. Try each owning collection until the
        strip is really gone from the listing."""
        for coll_name in ("sequences", "strips", "sequences_all"):
            coll = getattr(se, coll_name, None)
            if coll is None or not hasattr(coll, "remove"):
                continue
            try:
                coll.remove(st)
            except (RuntimeError, TypeError):
                continue
            if st not in list(self._vse_strips(se)):
                return True
        return False

    def op_gp_trace_image(self, args):
        """Image (or video frame sequence) -> Grease Pencil strokes via
        Blender's NATIVE potrace-style tracer. The annotation channel:
        reference images become strokes; later, hand-drawn annotations
        are read back with gp.read (owner ruling: GP = primary way of
        annotating and talking about things)."""
        path = args["path"]
        if not os.path.isfile(path):
            raise Refusal(5, path="args.path", message=f"no image '{path}'")
        before = {o.name for o in self._objs().values()
                  if o.type == "GREASEPENCIL"}
        img = bpy.data.images.load(path)
        bpy.ops.object.empty_add(type="IMAGE", location=(0.0, 0.0, 0.0))
        empty = bpy.context.active_object
        if empty is None:
            raise Refusal(5, path="args", message="image empty not created")
        if hasattr(empty, "image"):
            empty.image = img
        else:
            empty.data = img
        if args.get("name"):
            empty.name = args["name"]
        kw = {"target": "NEW"}
        if args.get("threshold") is not None:
            kw["threshold"] = float(args["threshold"])
        if args.get("turnpolicy"):
            kw["turnpolicy"] = args["turnpolicy"]
        op = getattr(bpy.ops.grease_pencil, "trace_image", None)
        if op is None:
            raise Refusal(5, path="args",
                          message="no trace_image operator on this build")
        for o in self._objs().values():
            o.select_set(o == empty)
        bpy.context.view_layer.objects.active = empty
        try:
            op(**kw)
        except (RuntimeError, TypeError) as e:
            raise Refusal(5, path="args", message=f"trace_image failed: {e}")
        new = [o for n, o in self._objs().items()
               if o.type == "GREASEPENCIL" and n not in before]
        if not new:
            raise Refusal(5, path="args",
                          message="tracer ran but created no GP object")
        gp_obj = new[0]
        if args.get("name"):
            gp_obj.name = args["name"]
        return {"changed": [gp_obj.name],
                "strokes_read_back_with": "gp.read"}

    def op_gp_read(self, args):
        """Grease Pencil -> STRUCTURED annotation data (agents consume
        annotations as data, never pixels). Tolerant of the 5.3 GP v3
        API rework: each access is guarded, every layer/frame/stroke
        contributes what it can. Points are flat coords in GP space."""
        name = self.resolve(args["target"])[0]
        obj = self._objs()[name]
        if obj.type != "GREASEPENCIL":
            raise Refusal(5, path="args.target",
                          message=f"'{name}' is {obj.type}, not GREASEPENCIL")
        data = obj.data
        layers = getattr(data, "layers", None)
        if layers is None:
            raise Refusal(5, path="args.target",
                          message="no layers on this GP object")
        out = []
        n_strokes_total = 0
        for layer in layers:
            lrec = {"name": layer.name, "frames": []}
            frames = getattr(layer, "frames", None)
            if frames is None:
                out.append(lrec)
                continue
            for frame in frames:
                frec = self._gp_frame_record(frame)
                n_strokes_total += len(frec["strokes"])
                lrec["frames"].append(frec)
            out.append(lrec)
        return {"object": name, "layers": out,
                "n_layers": len(out), "n_strokes": n_strokes_total}

    @staticmethod
    def _gp_frame_record(frame) -> dict:
        fn = getattr(frame, "frame_number", None)
        strokes = getattr(frame, "strokes", None)
        if strokes is None:  # GP v3: drawing may be nested
            drawing = getattr(frame, "drawing", None)
            strokes = getattr(drawing, "strokes", None) if drawing else None
        srecs = []
        if strokes is not None:
            for stroke in list(strokes)[:500]:
                pts = getattr(stroke, "points", None)
                coords = []
                if pts is not None:
                    for p in list(pts)[:5000]:
                        co = getattr(p, "co", None) or getattr(p, "position",
                                                                None)
                        if co is not None:
                            coords.append((round(co[0], 3), round(co[1], 3)))
                srec = {"n_points": len(coords)}
                if coords:
                    xs = [c[0] for c in coords]
                    ys = [c[1] for c in coords]
                    srec["bbox"] = [round(min(xs), 3), round(min(ys), 3),
                                    round(max(xs), 3), round(max(ys), 3)]
                    srec["sample"] = coords[:8]
                srecs.append(srec)
        return {"frame": fn, "strokes": srecs}

    def op_vse_clear(self, args):
        """Remove ALL strips from a scene's timeline (re-cut primitive:
        the vault compiler clears then re-adds on every recompile)."""
        name = args.get("scene")
        if name and name not in bpy.data.scenes:
            # the re-cut primitive on a fresh file: the timeline scene is
            # created, named, and made active so the owner sees it
            bpy.ops.scene.new(type="EMPTY")
            bpy.context.scene.name = name
        _, se = self._vse(name)
        removed = 0
        for st in list(self._vse_strips(se)):
            if self._strip_remove(se, st):
                removed += 1
        sc = se.id_data
        marks = 0
        for m in list(sc.timeline_markers):   # markers are part of the EDL
            sc.timeline_markers.remove(m)
            marks += 1
        return {"changed": [f"{se.id_data.name}: cleared {removed} strips, {marks} markers"]}

    def op_ui_editor(self, args):
        """Switch a screen area to an editor type (GUI only; a generic
        viewport primitive like the redraw helpers — lets the director
        put the VSE on screen while the owner watches)."""
        if bpy.app.background:
            raise Refusal(5, path="type",
                          message="ui.editor is GUI-only (headless has no areas)")
        want = args.get("type", "SEQUENCE_EDITOR")
        areas = _screen_areas()
        if not areas:
            raise Refusal(5, path="type", message="no screen areas")
        # prefer the timeline area, then any non-primary area
        pri = {"VIEW_3D", "OUTLINER", "PROPERTIES", "FILE_BROWSER"}
        pick = None
        for a in areas:
            if a.type == "DOPESHEET_EDITOR":
                pick = a
                break
        if pick is None:
            for a in areas:
                if a.type not in pri:
                    pick = a
                    break
        if pick is None:
            pick = areas[-1]
        pick.type = want
        _tag_redraw_3d()
        return {"changed": [f"area -> {want}"]}

    def op_scene_set_camera(self, args):
        """Make a camera the scene's active camera (the audio
        listener — the camera IS the microphone)."""
        scene_name = args.get("scene")
        sc = bpy.data.scenes[scene_name] if scene_name \
            else bpy.context.scene
        cam = self._objs().get(args["name"])
        if cam is None or cam.type != "CAMERA":
            raise Refusal(5, path="args.name",
                          message=f"no camera '{args['name']}'",
                          fix=f"cameras: {', '.join(
                              o.name for o in sc.objects
                              if o.type == 'CAMERA') or 'none'}")
        sc.camera = cam
        return {"changed": [f"{sc.name}.camera={cam.name}"]}

    def op_file_save_as(self, args):
        """Save the whole .blend to an absolute path (the one .blend
        law). Protects long builds against relaunches."""
        path = args["path"]
        if not path.endswith(".blend"):
            raise Refusal(3, path="args.path",
                          message="path must end in .blend")
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        return {"changed": [path]}

    def op_object_delete(self, args):
        """Delete objects by name. purge=1 also clears orphan data
        blocks left behind (materials, meshes)."""
        names = args["targets"]
        if not names:
            raise Refusal(3, path="args.targets",
                          message="empty delete list")
        deleted = []
        for nm in names:
            if nm not in self._objs():
                continue  # membership check first: 5.x collections lie
            obj = self._objs()[nm]
            bpy.data.objects.remove(obj, do_unlink=True)
            deleted.append(nm)
        if args.get("purge"):
            try:
                bpy.ops.outliner.orphans_purge(
                    do_local_ids=True, do_recursive=True)
            except Exception:
                pass
        _tag_redraw_3d()
        return {"changed": [f"-{n}" for n in deleted],
                "deleted": deleted}

    def op_curve_new(self, args):
        """A POLY spline in world space: the floor-plan input for GN
        sweeps (straight segments, exact vertices). mode: open |
        closed (cyclic)."""
        name = args.get("name") or "Plan"
        if name in bpy.data.objects:
            raise Refusal(5, path="args.name",
                          message=f"object '{name}' already exists")
        pts = args["points"]
        if not (2 <= len(pts) <= 200):
            raise Refusal(3, path="args.points",
                          message="2..200 points needed")
        for p in pts:
            if not (isinstance(p, (list, tuple)) and len(p) == 3):
                raise Refusal(3, path="args.points",
                              message="each point must be [x, y, z]")
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        # Z_UP: the sweep profile's up axis follows world Z — walls
        # stay vertical (default twist skews the profile per segment;
        # owner caught it in the viewport)
        cu.twist_mode = "Z_UP"
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for bp, p in zip(sp.points, pts):
            bp.co = (float(p[0]), float(p[1]), float(p[2]), 1.0)  # 4D
        sp.use_cyclic_u = args.get("mode", "open") == "closed"
        obj = bpy.data.objects.new(name, cu)
        bpy.context.scene.collection.objects.link(obj)
        _tag_redraw_3d()
        return {"changed": [name], "n_points": len(pts),
                "cyclic": sp.use_cyclic_u}

    def op_audio_export_scene(self, args):
        """Export the Blender scene for the audio render engines
        (OUTSIDE the repo: Steam Audio via ctypes in blvoice,
        pyroomacoustics, the numpy CI kernel): depsgraph meshes as
        world-space verts+tris, per-material Steam Audio 3-band
        absorption read from the SAME 'blagent.material' custom
        property (one material, both shaders — the coupling law),
        speakers as sources, camera as listener. Emits PLAIN JSON:
        Blender's python has no pydantic; the typed AudioScene
        contract validates on the consumer side. The 8->3 band map
        mirrors contract/material.steam_audio_material (frozen
        kernel is self-contained by design). Unbound materials get
        uniform 0.1 and are FLAGGED, never silent."""
        import json as _json

        def m3_from_spec(raw):
            spec = _json.loads(raw)
            a = spec.get("acoustic", {}).get(
                "absorption_8band", [0.1] * 8)
            if len(a) != 8:
                return None
            sc = float(spec.get("acoustic", {}).get(
                "scattering", 0.1))
            low = (a[0] + a[1] + a[2]) / 3.0
            mid = (a[3] + a[4] + a[5]) / 3.0
            high = (a[6] + a[7]) / 2.0
            return {"name": spec.get("name", "material"),
                    "absorption": [round(x, 6) for x in
                                   (low, mid, high)],
                    "scattering": [round(sc, 6)] * 3,
                    "transmission": [0.0, 0.0, 0.0]}

        scene_name = args.get("scene")
        sc = bpy.data.scenes[scene_name] if scene_name \
            else bpy.context.scene
        if sc is None:
            raise Refusal(5, path="args.scene",
                          message=f"no scene '{scene_name}'",
                          fix=f"scenes: {', '.join(bpy.data.scenes.keys())}")
        deps = bpy.context.evaluated_depsgraph_get()
        meshes = []
        unbound = []
        mat_cache = {}
        GEO_TYPES = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
        for obj in sc.objects:
            if obj.type not in GEO_TYPES:
                continue
            eo = obj.evaluated_get(deps)
            me = eo.to_mesh()
            if me is None or len(me.polygons) == 0:
                continue
            mw = eo.matrix_world
            verts = [[(mw @ v.co).x, (mw @ v.co).y, (mw @ v.co).z]
                     for v in me.vertices]
            tris = []
            mname = None
            for poly in me.polygons:
                idx = list(poly.vertices)
                for k in range(1, len(idx) - 1):
                    tris.append([idx[0], idx[k], idx[k + 1]])
                if mname is None and me.materials:
                    mi = poly.material_index
                    if mi < len(me.materials):
                        mname = me.materials[mi].name
                    elif me.materials:
                        mname = me.materials[0].name
            mat3 = None
            if mname and mname in mat_cache:
                mat3 = mat_cache[mname]
            elif mname:
                bm = bpy.data.materials.get(mname)
                raw = bm.get("blagent.material") if bm else None
                if raw:
                    mat3 = m3_from_spec(raw)
                if mat3 is None:
                    unbound.append(mname)
            if mat3 is None:
                mat3 = {"name": mname or "default",
                        "absorption": [0.1, 0.1, 0.1],
                        "scattering": [0.1, 0.1, 0.1],
                        "transmission": [0.0, 0.0, 0.0]}
            if mname:
                mat_cache[mname] = mat3
            eo.to_mesh_clear()
            meshes.append({"name": obj.name, "vertices": verts,
                           "triangles": tris, "material": mat3})
        sources = []
        for obj in sc.objects:
            if obj.type == "SPEAKER":
                w = obj.matrix_world.translation
                sources.append({"name": obj.name,
                                "position": [w.x, w.y, w.z]})
        cam = sc.camera
        if cam is None:
            raise Refusal(5, path="args.scene",
                          message="scene has no camera (the camera is "
                                  "the microphone)")
        import mathutils
        pos = cam.matrix_world.translation
        fwd = (cam.matrix_world.to_3x3() @
               mathutils.Vector((0, 0, -1))).normalized()
        upv = (cam.matrix_world.to_3x3() @
               mathutils.Vector((0, 1, 0))).normalized()
        payload = {
            "meshes": meshes, "sources": sources,
            "listener": {
                "position": [round(pos.x, 6), round(pos.y, 6),
                             round(pos.z, 6)],
                "forward": [round(c, 6) for c in fwd],
                "up": [round(c, 6) for c in upv]},
            "fps": float(sc.render.fps),
            "frame": int(sc.frame_current)}
        with open(args["path"], "w") as f:
            _json.dump(payload, f)
        return {"meshes": len(meshes),
                "triangles": sum(len(m["triangles"]) for m in meshes),
                "sources": [s["name"] for s in sources],
                "listener": cam.name,
                "unbound_materials": sorted(set(unbound))}

    def op_render_passes(self, args):
        """THE ROUND-TRIP, export half: render the scene's CONTROL
        PASSES (multi-layer EXR: combined, Z, Normal, Mist, AO,
        Cryptomatte, Object Index) to a directory — full render-pass
        control, never flat viewport dumps (owner's explicit law).
        The generation tier consumes these; vse.add_image_strip
        re-injects the result."""
        out = args["dir"]
        os.makedirs(out, exist_ok=True)
        sc = bpy.context.scene
        vl = bpy.context.view_layer
        want = args.get("passes") or ["combined", "z", "normal", "mist",
                                      "ao", "cryptomatte", "object_index"]
        toggles = {"z": "use_pass_z", "normal": "use_pass_normal",
                   "mist": "use_pass_mist", "ao": "use_pass_ambient_occlusion",
                   "cryptomatte": "use_pass_cryptomatte",
                   "object_index": "use_pass_object_index"}
        set_flags = []
        for short, attr in toggles.items():
            if short in want and hasattr(vl, attr):
                setattr(vl, attr, True)
                set_flags.append(short)
        old_path = sc.render.filepath
        old_fmt = sc.render.image_settings.file_format
        old_engine = sc.render.engine
        try:
            sc.render.engine = "BLENDER_EEVEE"  # 5.3: no _NEXT suffix
            # 5.3: OPEN_EXR_MULTILAYER enum gone; multilayer is a flag
            sc.render.image_settings.file_format = "OPEN_EXR"
            if hasattr(sc.render, "use_multilayer"):
                sc.render.use_multilayer = True
            sc.render.image_settings.color_mode = "RGBA"
            sc.render.filepath = os.path.join(out, "pass_")
            f0 = int(args.get("frame_start", sc.frame_start))
            f1 = int(args.get("frame_end", sc.frame_end))
            sc.frame_start, sc.frame_end = f0, f1
            bpy.ops.render.render(animation=True)
        finally:
            sc.render.filepath = old_path
            sc.render.image_settings.file_format = old_fmt
            sc.render.engine = old_engine
        files = sorted(f for f in os.listdir(out) if f.endswith(".exr"))
        return {"changed": [f"rendered {len(files)} frames -> {out}"],
                "passes": set_flags, "files": files[:8]}

    def op_vse_add_image_strip(self, args):
        """THE ROUND-TRIP, re-inject half: AI-generated frames come
        back from the generation tier as an image sequence strip on
        the timeline — the preview loop closes inside Blender."""
        se = self._vse(args.get("scene"))[1]
        path = args["path"]
        if not os.path.exists(path):
            raise Refusal(5, path="args.path",
                          message=f"no image file '{path}'")
        name = args.get("name", os.path.basename(path))
        ch = int(args.get("channel", 1))
        f0 = int(args.get("frame_start", 1))
        creator = getattr(se, "sequences", None) or self._vse_new(se)
        try:
            strip = creator.new_image(name, path, ch, f0)
        except AttributeError:
            strips = getattr(se, "strips", None)
            strip = strips.new_image(name, path, ch, f0)
        if args.get("frame_end"):
            strip.frame_final_end = int(args["frame_end"])
        return {"changed": [f"{se.id_data.name}:{strip.name}"]}

    def op_material_apply(self, args):
        """Bind a MaterialSpec (JSON) onto an object: creates/uses the
        Blender material, sets Principled BSDF from the VISUAL half,
        stores the full spec (visual+acoustic+semantic) as ONE custom
        property on the material — the binding law: one material,
        three consumers (render / ray-traced audio / generation)."""
        import json as _json
        name = self.resolve(args["target"])[0]
        obj = self._objs()[name]
        try:
            spec = _json.loads(args["spec_json"])
        except ValueError as e:
            raise Refusal(5, path="args.spec_json",
                          message=f"spec_json not JSON: {e}")
        mname = spec.get("name", "BlagentMaterial")
        mat = bpy.data.materials.get(mname)
        if mat is None:
            mat = bpy.data.materials.new(mname)
        if not mat.use_nodes:
            mat.use_nodes = True
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bsdf = n
                break
        if bsdf is not None:
            vis = spec.get("visual", {})
            try:
                if "base_color" in vis:
                    bsdf.inputs["Base Color"].default_value = (
                        list(vis["base_color"]) + [1.0])
                for key, sock in (("roughness", "Roughness"),
                                  ("metallic", "Metallic"),
                                  ("specular", "Specular IOR Level")):
                    if key in vis and sock in bsdf.inputs:
                        bsdf.inputs[sock].default_value = float(vis[key])
            except (KeyError, TypeError) as e:
                raise Refusal(5, path="args.spec_json",
                              message=f"visual half rejected: {e}")
        mat["blagent.material"] = args["spec_json"]
        if obj.data is not None and hasattr(obj.data, "materials"):
            if mname not in {m.name for m in obj.data.materials}:
                obj.data.materials.append(mat)
        return {"changed": [f"{obj.name}:{mname}"],
                "bound_key": "blagent.material"}

    def op_material_read(self, args):
        """Read the MaterialSpec back OFF a Blender material as JSON
        (the audio lane and the generation tier both consume this)."""
        mat = bpy.data.materials.get(args["target"])
        if mat is None:
            raise Refusal(5, path="args.target",
                          message=f"no material '{args['target']}'")
        raw = mat.get("blagent.material")
        if raw is None:
            raise Refusal(5, path="args.target",
                          message=f"'{args['target']}' is not blagent-bound")
        return {"material": args["target"], "spec_json": raw}

    def op_vse_state(self, args):
        sc, se = self._vse(args.get("scene"))
        strips = [{"name": st.name, "type": st.type, "channel": int(st.channel),
                   "frame_start": int(st.frame_start),
                   "frame_end": int(st.frame_final_end),
                   "pan": (round(float(st.pan), 3) if st.type == "SOUND" else None),
                   "sound": (os.path.basename(st.sound.filepath) if st.type == "SOUND" and st.sound else None)}
                  for st in sorted(self._vse_strips(se), key=lambda s: (s.channel,
                                                                    s.frame_start))]
        used = sorted({s["channel"] for s in strips})
        names = {n: se.channels[n].name for n in used if n < len(se.channels)}
        return {"scene": sc.name, "n_strips": len(strips), "strips": strips,
                "channel_names": names}

    def op_solid_box(self, args):
        """A CLOSED solid: bmesh cube scaled to size, centered at
        'at'. The substrate of the native CSG layer (defeat-sculta
        law: solids + strict gate + contact critique, all in Blender)."""
        import bmesh
        import mathutils
        name = args["name"]
        size = args["size"]
        at = args.get("at", (0.0, 0.0, 0.0))
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=mathutils.Vector(size),
                        verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        ob.location = at
        bpy.context.scene.collection.objects.link(ob)
        mat = args.get("material")
        if mat and mat in bpy.data.materials:
            me.materials.append(bpy.data.materials[mat])
        return {"changed": [name], "solid": True}

    def op_solid_boolean(self, args):
        """Exact-solver boolean (cut/union/intersect), applied, cutter
        consumed. Closure-preserving on manifold inputs."""
        target = self._objs()[args["target"]]
        cutter = self._objs()[args["cutter"]]
        opmap = {"cut": "DIFFERENCE", "union": "UNION",
                 "intersect": "INTERSECT"}
        mod = target.modifiers.new("blagent_bool", "BOOLEAN")
        mod.operation = opmap[args["operation"]]
        mod.solver = "EXACT"
        mod.object = cutter
        with bpy.context.temp_override(
                active_object=target, object=target,
                selected_objects=[target],
                selected_editable_objects=[target]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        changed = [target.name]
        if not args.get("keep_cutter"):
            bpy.data.objects.remove(cutter, do_unlink=True)
        return {"changed": changed}

    def op_mesh_verify(self, args):
        """THE STRICT GATE: every mesh part must be closed (0 boundary
        edges), manifold (0 non-manifold edges), positive volume.
        Refuses with the per-part numbers otherwise — the native
        equivalent of sculta --strict."""
        import bmesh
        names = args.get("targets") or [
            n for n, o in self._objs().items() if o.type == "MESH"]
        report, ok = {}, True
        for n in names:
            ob = self._objs().get(n)
            if ob is None or ob.type != "MESH":
                continue
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            boundary = sum(1 for e in bm.edges
                           if len(e.link_faces) < 2)
            nonman = sum(1 for e in bm.edges if not e.is_manifold)
            vol = bm.calc_volume(signed=True)
            bm.free()
            part_ok = boundary == 0 and nonman == 0 and vol > 0
            report[n] = {"boundary_edges": boundary,
                         "non_manifold_edges": nonman,
                         "volume": round(vol, 6),
                         "watertight": part_ok}
            ok = ok and part_ok
        if not ok:
            bad = {n: r for n, r in report.items()
                   if not r["watertight"]}
            raise Refusal(6, op="mesh.verify",
                          message="non-watertight parts: "
                                  + json.dumps(bad, default=str)[:400],
                          fix="close the mesh (boolean the parts; "
                              "no surface pieces)")
        return {"verified": report}

    def op_contact_check(self, args):
        """THE CONTACT CRITIQUE: pairs -> Intersecting / FlushContact
        / Gap(min_distance), via BVH overlap + nearest sampling.
        Native equivalent of sculta --critique contacts."""
        import mathutils
        from mathutils.bvhtree import BVHTree
        deps = bpy.context.evaluated_depsgraph_get()
        out = []
        for pair in args["pairs"]:
            a, b = pair
            oa, ob_ = self._objs()[a], self._objs()[b]
            ta = BVHTree.FromObject(oa, deps)
            tb = BVHTree.FromObject(ob_, deps)
            ov = ta.overlap(tb)
            dmin = None
            if not ov:
                mw = oa.matrix_world
                step = max(1, len(oa.data.vertices) // 200)
                for i in range(0, len(oa.data.vertices), step):
                    p = mw @ oa.data.vertices[i].co
                    hit = tb.find_nearest(p)
                    if hit[0] is not None:
                        d = hit[3]
                        dmin = d if dmin is None else min(dmin, d)
            if ov:
                # overlap() counts coplanar face-touch too; a REAL
                # penetration has vertices of A strictly inside B.
                inside = 0
                mw = oa.matrix_world
                verts = oa.data.vertices
                step = max(1, len(verts) // 200)
                origin = mathutils.Vector((0, 0, 0))
                d = mathutils.Vector((1, 0, 0))
                for i in range(0, len(verts), step):
                    p = mw @ verts[i].co
                    crossings, t = 0, 0.0
                    q = p + d * 1e-5
                    for _ in range(64):
                        hit = tb.ray_cast(q, d)
                        if hit[0] is None:
                            break
                        crossings += 1
                        q = hit[0] + d * 1e-5
                    if crossings % 2 == 1:
                        inside += 1
                kind = ("Intersecting" if inside
                        else "FlushContact")
            elif dmin is not None and dmin < 1e-4:
                kind = "FlushContact"
            else:
                kind = "Gap"
            out.append({"a": a, "b": b, "kind": kind,
                        "min_distance": (None if dmin is None
                                         else round(dmin, 6))})
        return {"contacts": out}

    def op_script_run(self, args):
        """Baku's core, ported: run arbitrary bpy Python against the
        LIVE scene. Rollback (default ON): on exception the scene is
        restored from a pre-run snapshot, so failure never leaves
        garbage (the cage-bar lesson). Returns the script's returned
        value (must be JSON-serializable)."""
        code = args["code"]
        rollback = args.get("rollback", 1)
        snap = None
        if rollback:
            import tempfile
            fd, snap = tempfile.mkstemp(suffix=".blend")
            import os
            os.close(fd)
            bpy.ops.wm.save_as_mainfile(filepath=snap, copy=True)
        ns = {"bpy": bpy, "mathutils": mathutils,
              "result": None, "__name__": "blagent_script"}
        try:
            exec(compile(code, "<script.run>", "exec"), ns)
            out = ns.get("result")
            return {"changed": ["script"], "result": out}
        except Exception as e:
            if rollback and snap:
                bpy.ops.wm.open_mainfile(filepath=snap)
            raise Refusal(6, op="script.run",
                          message=f"script failed, rolled back: "
                                  f"{type(e).__name__}: {e}"[:400],
                          fix="fix the script; the scene is restored")

    def op_review_frame(self, args):
        """Baku's review, ported: render a still with the stats gate.
        Blank/black frames (mean luma < 8/255) REFUSE — a black frame
        means no light, never 'done' (embodiment law)."""
        import os
        import numpy as _np
        path = args["path"]
        scene = bpy.data.scenes[0]
        cam_name = args.get("camera")
        prev_cam = scene.camera
        if cam_name and cam_name in bpy.data.objects:
            scene.camera = bpy.data.objects[cam_name]
        prev_engine = scene.render.engine
        prev_res = (scene.render.resolution_x,
                    scene.render.resolution_y,
                    scene.render.resolution_percentage)
        scene.render.engine = ("BLENDER_WORKBENCH"
                               if args.get("engine", "workbench")
                               == "workbench" else "BLENDER_EEVEE")
        scene.render.resolution_x, scene.render.resolution_y = 640, 360
        scene.render.resolution_percentage = 100
        scene.render.filepath = path
        scene.render.image_settings.file_format = "PNG"
        try:
            bpy.ops.render.render(write_still=True)
        finally:
            scene.camera = prev_cam
            scene.render.engine = prev_engine
            (scene.render.resolution_x,
             scene.render.resolution_y,
             scene.render.resolution_percentage) = prev_res
        img = bpy.data.images.load(path)
        px = _np.array(img.pixels[:], dtype=_np.float32)
        lum = px.reshape(-1, 4)[:, :3].mean()
        bpy.data.images.remove(img)
        if lum < 8 / 255:
            raise Refusal(6, op="review.frame",
                          message=f"frame is blank/black (mean luma "
                                  f"{lum:.3f}) — lighting bug",
                          fix="add key + practicals (embodiment law)")
        return {"changed": [path], "path": path,
                "stats": {"mean_luma": round(float(lum), 4),
                          "bytes": os.path.getsize(path)}}

    def op_scene_audit(self, args):
        """Tier-1 eyes: deterministic numbers, no pixels, no model.

        SPACE DISCIPLINE (owner ruling, 18 Dec): every field carries its
        coordinate space. All bounds/positions are WORLD space on the
        EVALUATED object (post-modifier), computed as
        matrix_world @ bound_box_corner — never raw o.location (that is
        parent space). Vertex counts are post-modifier (evaluated mesh).
        Armature/pose spaces come later with the rig census.
        """
        floor_z = args.get("floor_z", 0.0)
        max_objects = int(args.get("max_objects", 200))
        max_pairs = int(args.get("max_pairs", 2000))
        from mathutils import Vector
        deps = bpy.context.evaluated_depsgraph_get()
        GEO_TYPES = {"MESH", "CURVE", "SURFACE", "FONT", "META"}
        objs = [o for o in bpy.data.scenes[0].objects
                if o.type in GEO_TYPES]
        entries = []
        for o in objs[:max_objects]:
            ev = o.evaluated_get(deps)
            corners = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
            xs = [c.x for c in corners]
            ys = [c.y for c in corners]
            zs = [c.z for c in corners]
            world_box = [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)]
            me = ev.to_mesh()
            try:
                n_verts = len(me.vertices)
            finally:
                ev.to_mesh_clear()
            entries.append({
                "name": o.name,
                "world_bounds": [round(v, 4) for v in world_box],
                "world_location": [round(v, 4) for v in ev.matrix_world.translation],
                "evaluated_vertices": n_verts,
                "below_floor": round(world_box[2], 4) < floor_z - 1e-4,
            })
        issues = []
        for e in entries:
            if e["below_floor"]:
                issues.append({"object": e["name"], "kind": "below_floor",
                               "world_zmin": e["world_bounds"][2],
                               "floor_z": floor_z})
        overlaps = []
        n = len(entries)
        pairs = 0
        for i in range(n):
            if pairs >= max_pairs:
                break
            bi = entries[i]["world_bounds"]
            for j in range(i + 1, n):
                if pairs >= max_pairs:
                    break
                bj = entries[j]["world_bounds"]
                if (bi[0] < bj[3] and bj[0] < bi[3]
                        and bi[1] < bj[4] and bj[1] < bi[4]
                        and bi[2] < bj[5] and bj[2] < bi[5]):
                    overlaps.append([entries[i]["name"], entries[j]["name"]])
                pairs += 1
        for a, b in overlaps[:50]:
            issues.append({"objects": [a, b], "kind": "bbox_overlap"})
        return {
            "n_objects": len(objs), "n_audited": len(entries),
            "truncated": len(objs) > max_objects,
            "floor_z": floor_z,
            "entries": entries,
            "n_bbox_overlaps": len(overlaps),
            "issues": issues,
        }

    def observe(self, args):
        objs = self._objs()
        meshes = [n for n, o in objs.items() if o.type == "MESH"]
        scene = bpy.data.scenes[0]
        return {"state_hash": self.state_hash(), "n_objects": len(objs),
                "n_meshes": len(meshes), "objects": sorted(objs)[:24],
                "render_engine": scene.render.engine,
                "audio_reflex": self._audio_reflex(scene)}

    _cast_sig = None
    _cast = {"speakers": [], "cameras": [], "lights": [], "geo": False}

    def _audio_cast(self, scene):
        """The perception cast, CACHED (owner: a huge depsgraph must
        not be walked per beat). Rescan only when the object-count
        signature changes; transform edits reuse the cached lists
        (matrix_world reads are per-object, not O(world))."""
        sig = (len(scene.objects),
               scene.camera.name if scene.camera else None)
        if sig != BridgeStore._cast_sig:
            spk, cams, lights, geo = [], [], [], False
            for o in scene.objects:
                t = o.type
                if t == "SPEAKER":
                    spk.append(o)
                elif t == "CAMERA":
                    cams.append(o)
                elif t == "LIGHT":
                    lights.append(o)
                elif t in ("MESH", "CURVE", "SURFACE", "FONT",
                           "CURVES"):
                    geo = True
            BridgeStore._cast = {"speakers": spk, "cameras": cams,
                                 "lights": lights, "geo": geo}
            BridgeStore._cast_sig = sig
        return BridgeStore._cast

    def _audio_reflex(self, scene):
        """Audio-stage reflexes on the LIVE graph (mirrors
        engine/tier1.run_tier1_audio — the bridge is self-contained:
        Blender's python has no pydantic). Speaker emission is local
        -Z; camera looks along local -Z. Pure geometry, no vision,
        cast-cached so world scale cannot slow the beat."""
        import mathutils
        fails = []
        cast = self._audio_cast(scene)
        cam = scene.camera
        lights = cast["lights"]
        if cast["geo"] and not lights:
            fails.append({"gate": "lights_present",
                          "detail": "geometry but zero lights — black "
                                    "render; add key + practicals"})
        for o in cast["speakers"]:
            if cam is None:
                continue
            axis = (o.matrix_world.to_3x3() @
                    mathutils.Vector((0, 0, -1))).normalized()
            d = (cam.matrix_world.translation -
                 o.matrix_world.translation).normalized()
            dot = sum(axis[i] * d[i] for i in range(3))
            if dot < 0.5:
                how = ("down" if axis.z < -0.5 else
                       "away" if dot < -0.2 else "sideways")
                fails.append({
                    "gate": "speaker_aim", "object": o.name,
                    "detail": f"emission {how} (dot={dot:.2f} to "
                              f"{cam.name})"})
        if cam is not None and cast["speakers"]:
            fwd = (cam.matrix_world.to_3x3() @
                   mathutils.Vector((0, 0, -1))).normalized()
            spk = cast["speakers"][0]
            d = (spk.matrix_world.translation -
                 cam.matrix_world.translation).normalized()
            dot = sum(fwd[i] * d[i] for i in range(3))
            if dot < 0.2:
                fails.append({
                    "gate": "camera_aim",
                    "detail": f"camera {cam.name} faces away "
                              f"from {spk.name} (dot={dot:.2f})"})
        return {"ok": not fails, "failures": fails}


IMPLS = {
    "object.add_primitive": BridgeStore.op_add_primitive,
    "transform.set_location": BridgeStore.op_set_location,
    "transform.set_rotation_euler": BridgeStore.op_set_rotation,
    "transform.set_scale": BridgeStore.op_set_scale,
    "material.set_input": BridgeStore.op_material_input,
    "camera.add": BridgeStore.op_camera_add,
    "light.add": BridgeStore.op_light_add,
    "gn.scatter_instances": BridgeStore.op_gn_scatter,
    "gn.new_group": BridgeStore.op_gn_new_group,
    "vse.state": BridgeStore.op_vse_state,
    "material.apply": BridgeStore.op_material_apply,
    "material.read": BridgeStore.op_material_read,
    "scene.set_camera": BridgeStore.op_scene_set_camera,
    "file.save_as": BridgeStore.op_file_save_as,
    "solid.box": BridgeStore.op_solid_box,
    "solid.boolean": BridgeStore.op_solid_boolean,
    "mesh.verify": BridgeStore.op_mesh_verify,
    "contact.check": BridgeStore.op_contact_check,
    "script.run": BridgeStore.op_script_run,
    "review.frame": BridgeStore.op_review_frame,
    "object.delete": BridgeStore.op_object_delete,
    "curve.new": BridgeStore.op_curve_new,
    "audio.export_scene": BridgeStore.op_audio_export_scene,
    "render.passes": BridgeStore.op_render_passes,
    "vse.add_image_strip": BridgeStore.op_vse_add_image_strip,
    "ui.editor": BridgeStore.op_ui_editor,
    "gp.trace_image": BridgeStore.op_gp_trace_image,
    "gp.read": BridgeStore.op_gp_read,
    "vse.clear": BridgeStore.op_vse_clear,
    "vse.add_scene_strip": BridgeStore.op_vse_add_scene_strip,
    "vse.add_sound_strip": BridgeStore.op_vse_add_sound_strip,
    "vse.add_color_strip": BridgeStore.op_vse_add_color_strip,
    "vse.add_text_strip": BridgeStore.op_vse_add_text_strip,
    "vse.add_marker": BridgeStore.op_vse_add_marker,
    "vse.channel_name": BridgeStore.op_vse_channel_name,
    "gp.draw": BridgeStore.op_gp_draw,
    "object.add_grease_pencil": BridgeStore.op_object_add_grease_pencil,
    "scene.range": BridgeStore.op_scene_range,
    "ui.scene": BridgeStore.op_ui_scene,
    "ui.view_all": BridgeStore.op_ui_view_all,
    "scene.ensure": BridgeStore.op_scene_ensure,
    "scene.info": BridgeStore.op_scene_info,
    "scene.new": BridgeStore.op_scene_new,
    "gn.add_node": BridgeStore.op_gn_add_node,
    "gn.set_param": BridgeStore.op_gn_set_param,
    "gn.link": BridgeStore.op_gn_link,
    "gn.expose_param": BridgeStore.op_gn_expose_param,
    "gn.set_attr": BridgeStore.op_gn_set_attr,
    "gn.attach": BridgeStore.op_gn_attach,
    "gn.set_modifier_param": BridgeStore.op_gn_set_modifier_param,
    "gn.stats": BridgeStore.op_gn_stats,
    "gn.fx": BridgeStore.op_gn_fx,
    "gn.pipe": BridgeStore.op_gn_pipe,
    "gn.tune": BridgeStore.op_gn_tune,
    "scene.audit": BridgeStore.op_scene_audit,
}

# ----------------------------------------------------------------------------
# FX REGISTRY — the composable Geometry-Nodes function library. The agent
# calls these like objects with parameters; node wiring never leaks out.
# Chaining = the modifier stack (call order = chain order). Every knob is
# an exposed modifier parameter: re-tunable live, non-destructive.
# ----------------------------------------------------------------------------
def _node_type_names():
    return [n for n in dir(bpy.types)
            if n.startswith(("GeometryNode", "FunctionNode", "NodeGroup"))]


def _expose(tree, n_in, name, kind, default, target_socket, x, y):
    stype = {"float": "NodeSocketFloat", "int": "NodeSocketInt",
             "vector": "NodeSocketVector"}[kind]
    s = tree.interface.new_socket(name, in_out="INPUT", socket_type=stype)
    try:
        s.default_value = default
    except Exception:
        pass
    out = n_in.outputs.get(name)
    if out is not None and target_socket is not None:
        tree.links.new(out, target_socket)
    return s


def _new(tree, *candidates):
    """Create a node, tolerating type renames across Blender versions
    (e.g. FunctionNodeMath in 4.x). First candidate that registers wins;
    otherwise the plan refuses and rolls back — never a hard crash."""
    for cand in candidates:
        try:
            return tree.nodes.new(cand)
        except RuntimeError:
            continue
    raise Refusal(5, message=f"node type unavailable: {'/'.join(candidates)}")


def _screen_areas():
    screen = getattr(bpy.context, "screen", None)
    return screen.areas if screen else []


def _tag_redraw_3d():
    for area in _screen_areas():
        if area.type == "VIEW_3D":
            area.tag_redraw()


def _out(node, *names):
    """Fetch an output socket tolerating socket renames across versions
    (mesh primitives output 'Mesh' in 5.x, not 'Geometry')."""
    for name in names:
        sock = node.outputs.get(name)
        if sock is not None:
            return sock
    raise Refusal(5, message=f"no output {'/'.join(names)} on {node.bl_idname}")


def _build_scatter(tree, n_in, n_out, p):
    dist = _new(tree, "GeometryNodeDistributePointsOnFaces")
    dist.location = (-100, 100)
    rand = _new(tree, "FunctionNodeRandomValue")
    rand.data_type = "FLOAT_VECTOR"
    rand.location = (-350, -200)
    oinfo = _new(tree, "GeometryNodeObjectInfo")
    oinfo.location = (-350, 100)
    oinfo.inputs["Object"].default_value = p["instance"]
    inst = _new(tree, "GeometryNodeInstanceOnPoints")
    inst.location = (150, 50)
    smin = p["scale_min"]
    smax = p["scale_max"]
    rand.inputs["Min"].default_value = (smin, smin, smin)
    rand.inputs["Max"].default_value = (smax, smax, smax)
    _expose(tree, n_in, "Density", "float", p["density"], dist.inputs["Density"], -350, 250)
    tree.links.new(n_in.outputs["Geometry"], dist.inputs["Mesh"])
    tree.links.new(dist.outputs["Points"], inst.inputs["Points"])
    tree.links.new(oinfo.outputs["Geometry"], inst.inputs["Instance"])
    tree.links.new(rand.outputs["Value"], inst.inputs["Scale"])
    tree.links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])


def _build_displace_noise(tree, n_in, n_out, p):
    noise = _new(tree, "ShaderNodeTexNoise", "FunctionNodeTexNoise")
    noise.location = (-400, -100)
    # measured on Blender 5.3.0: Math is ShaderNodeMath (FunctionNodeMath is gone)
    sub = _new(tree, "ShaderNodeMath", "FunctionNodeMath", "FunctionNodeFloatMath")
    sub.operation = "SUBTRACT"
    sub.inputs[1].default_value = 0.5
    sub.location = (-200, -100)
    amp = _new(tree, "ShaderNodeMath", "FunctionNodeMath", "FunctionNodeFloatMath")
    amp.operation = "MULTIPLY"
    amp.location = (-50, -100)
    vm = _new(tree, "ShaderNodeVectorMath", "FunctionNodeVectorMath")
    vm.operation = "SCALE"
    vm.location = (50, -100)
    normal = _new(tree, "GeometryNodeInputNormal")
    normal.location = (-50, -250)
    setpos = _new(tree, "GeometryNodeSetPosition")
    setpos.location = (150, 50)
    _expose(tree, n_in, "Amplitude", "float", p["amplitude"], amp.inputs[1], -200, 250)
    _expose(tree, n_in, "Noise Scale", "float", p["noise_scale"], noise.inputs["Scale"], -400, 250)
    _expose(tree, n_in, "Detail", "float", p["detail"], noise.inputs["Detail"], -300, 150)
    tree.links.new(noise.outputs["Fac"], sub.inputs[0])
    tree.links.new(sub.outputs[0], amp.inputs[0])
    tree.links.new(amp.outputs[0], vm.inputs["Scale"])
    tree.links.new(normal.outputs["Normal"], vm.inputs["Vector"])
    tree.links.new(vm.outputs["Vector"], setpos.inputs["Offset"])
    tree.links.new(n_in.outputs["Geometry"], setpos.inputs["Geometry"])
    tree.links.new(setpos.outputs["Geometry"], n_out.inputs["Geometry"])


def _build_transform(tree, n_in, n_out, p):
    tr = tree.nodes.new("GeometryNodeTransform")
    tr.location = (0, 0)
    tr.inputs["Translation"].default_value = tuple(p["translate"])
    tr.inputs["Rotation"].default_value = tuple(p["rotate"])
    tr.inputs["Scale"].default_value = tuple(p["scale"])
    _expose(tree, n_in, "Translation", "vector", tuple(p["translate"]),
            tr.inputs["Translation"], -300, 200)
    tree.links.new(n_in.outputs["Geometry"], tr.inputs["Geometry"])
    tree.links.new(tr.outputs["Geometry"], n_out.inputs["Geometry"])


def _build_wall_sweep(tree, n_in, n_out, p):
    """Continuous wall: the incoming CURVE (the plan) swept through a
    rectangle profile (thickness x height), base at z=0. One mesh, no
    bars, no booleans (owner: 'one continuous wall would have done
    the job')."""
    rect = tree.nodes.new("GeometryNodeCurvePrimitiveQuadrilateral")
    rect.location = (-300, -200)
    # 5.3: rectangle is the Quadrilateral node's RECTANGLE mode —
    # property on some builds, enum socket on others; try both
    try:
        rect.quadrilateral_type = "RECTANGLE"
    except Exception:
        try:
            rect.inputs["Shape"].default_value = "RECTANGLE"
        except Exception:
            pass
    rect.inputs["Width"].default_value = float(p["thickness"])
    rect.inputs["Height"].default_value = float(p["height"])
    # rectangle is centered: lift by height/2 so the base sits on z=0
    lift = tree.nodes.new("GeometryNodeTransform")
    lift.location = (-140, -200)
    lift.inputs["Translation"].default_value = (0.0, 0.0,
                                                float(p["height"]) / 2)
    tree.links.new(rect.outputs["Curve"], lift.inputs["Geometry"])
    c2m = tree.nodes.new("GeometryNodeCurveToMesh")
    c2m.location = (60, 0)
    tree.links.new(n_in.outputs["Geometry"], c2m.inputs["Curve"])
    tree.links.new(lift.outputs["Geometry"], c2m.inputs["Profile Curve"])
    c2m.inputs["Fill Caps"].default_value = True
    tree.links.new(c2m.outputs["Mesh"], n_out.inputs["Geometry"])
    _expose(tree, n_in, "Thickness", "float", float(p["thickness"]),
            rect.inputs["Width"], -300, 100)
    _expose(tree, n_in, "Height", "float", float(p["height"]),
            rect.inputs["Height"], -300, 160)
    tree.links.new(n_in.outputs["Thickness"], rect.inputs["Width"])
    tree.links.new(n_in.outputs["Height"], rect.inputs["Height"])


def _build_subdivide(tree, n_in, n_out, p):
    sd = tree.nodes.new("GeometryNodeSubdivisionSurface")
    sd.location = (0, 0)
    sd.inputs["Level"].default_value = p["level"]
    _expose(tree, n_in, "Level", "int", p["level"], sd.inputs["Level"], -300, 100)
    tree.links.new(n_in.outputs["Geometry"], sd.inputs["Geometry"])
    tree.links.new(sd.outputs["Geometry"], n_out.inputs["Geometry"])


def _build_realize(tree, n_in, n_out, p):
    rz = tree.nodes.new("GeometryNodeRealizeInstances")
    rz.location = (0, 0)
    tree.links.new(n_in.outputs["Geometry"], rz.inputs["Geometry"])
    tree.links.new(rz.outputs["Geometry"], n_out.inputs["Geometry"])


def _build_array_grid(tree, n_in, n_out, p):
    grid = tree.nodes.new("GeometryNodeMeshGrid")
    grid.location = (-250, 100)
    grid.inputs["Size X"].default_value = p["size_x"]
    grid.inputs["Size Y"].default_value = p["size_y"]
    grid.inputs["Vertices X"].default_value = p["count_x"]
    grid.inputs["Vertices Y"].default_value = p["count_y"]
    inst = tree.nodes.new("GeometryNodeInstanceOnPoints")
    inst.location = (150, 50)
    _expose(tree, n_in, "Count X", "int", p["count_x"], grid.inputs["Vertices X"], -400, 250)
    _expose(tree, n_in, "Count Y", "int", p["count_y"], grid.inputs["Vertices Y"], -400, 150)
    _expose(tree, n_in, "Size X", "float", p["size_x"], grid.inputs["Size X"], -500, 50)
    _expose(tree, n_in, "Size Y", "float", p["size_y"], grid.inputs["Size Y"], -500, -50)
    tree.links.new(_out(grid, "Mesh", "Geometry"), inst.inputs["Points"])
    tree.links.new(n_in.outputs["Geometry"], inst.inputs["Instance"])
    tree.links.new(inst.outputs["Instances"], n_out.inputs["Geometry"])


def _build_merge(tree, n_in, n_out, p):
    join = tree.nodes.new("GeometryNodeJoinGeometry")
    join.location = (100, 0)
    oinfo = tree.nodes.new("GeometryNodeObjectInfo")
    oinfo.location = (-250, -150)
    oinfo.inputs["Object"].default_value = p["source"]
    tree.links.new(n_in.outputs["Geometry"], join.inputs["Geometry"])
    tree.links.new(oinfo.outputs["Geometry"], join.inputs["Geometry"])
    tree.links.new(join.outputs["Geometry"], n_out.inputs["Geometry"])


FX_SPECS = {
    "scatter": {
        "params": {"instance": ("object", None), "density": ("float", 5.0),
                   "scale_min": ("float", 0.8), "scale_max": ("float", 1.6)},
        "build": _build_scatter,
        "doc": "scatter instances of an object over the incoming surface",
    },
    "displace_noise": {
        "params": {"amplitude": ("float", 1.0), "noise_scale": ("float", 4.0),
                   "detail": ("float", 4.0)},
        "build": _build_displace_noise,
        "doc": "displace the incoming mesh along normals with noise (terrain)",
    },
    "transform": {
        "params": {"translate": ("vec3", [0.0, 0.0, 0.0]),
                   "rotate": ("vec3", [0.0, 0.0, 0.0]),
                   "scale": ("vec3", [1.0, 1.0, 1.0])},
        "build": _build_transform,
        "doc": "translate / rotate / scale the incoming geometry",
    },
    "wall_sweep": {
        "params": {"thickness": ("float", 0.1), "height": ("float", 3.0)},
        "build": _build_wall_sweep,
        "doc": "continuous wall: plan curve swept through a rectangle "
               "profile (thickness x height), base at z=0",
    },
    "subdivide": {
        "params": {"level": ("int", 2)},
        "build": _build_subdivide,
        "doc": "subdivide the incoming mesh",
    },
    "realize": {
        "params": {},
        "build": _build_realize,
        "doc": "realize instances into real mesh (chain terminator)",
    },
    "array_grid": {
        "params": {"count_x": ("int", 4), "count_y": ("int", 4),
                   "size_x": ("float", 10.0), "size_y": ("float", 10.0)},
        "build": _build_array_grid,
        "doc": "instance the incoming geometry on a grid of points",
    },
    "merge": {
        "params": {"source": ("object", None)},
        "build": _build_merge,
        "doc": "join another object's geometry with the incoming geometry",
    },
}


def _reject_unknown_params(fx, raw, spec):
    for k in raw:
        if k not in spec["params"]:
            raise Refusal(3, op=f"gn.fx({fx})", path=f"params.{k}",
                          message=f"unknown param '{k}'",
                          fix=did_you_mean(k, spec["params"]))


def _coerce_object_param(fx, name, value, store):
    value = value.get("value") if isinstance(value, dict) else value
    obj = store._objs().get(value)
    if obj is None:
        raise Refusal(5, op=f"gn.fx({fx})", path=f"params.{name}",
                      message=f"no object '{value}'",
                      fix=did_you_mean(value, store._objs()))
    return obj


def _coerce_param(fx, name, kind, value, store):
    if kind == "object":
        if value is None:
            raise Refusal(3, op=f"gn.fx({fx})", path=f"params.{name}",
                          message=f"param '{name}' (an object) is required",
                          fix=f"objects: {', '.join(list(store._objs())[:10])}")
        return _coerce_object_param(fx, name, value, store)
    if kind == "float":
        return float(value)
    if kind == "int":
        return int(value)
    if kind == "vec3":
        if not (isinstance(value, (list, tuple)) and len(value) == 3):
            raise Refusal(3, op=f"gn.fx({fx})", path=f"params.{name}",
                          message=f"param '{name}' must be [x, y, z]")
        return list(value)
    raise Refusal(3, op=f"gn.fx({fx})", path=f"params.{name}",
                  message=f"unknown param kind '{kind}'")


def _validate_fx_params(fx, raw, store):
    spec = FX_SPECS[fx]
    _reject_unknown_params(fx, raw, spec)
    return {name: _coerce_param(fx, name, kind, raw.get(name, default), store)
            for name, (kind, default) in spec["params"].items()}


def _set_modifier_input(mod, socket, value):
    """Blender 5.3 (RNA properties, change 1561c1ea4a from 5.2 LTS):
    mod.properties.inputs.<identifier>.value. Legacy 4.x IDProperties
    as fallback, tree interface default as last resort."""
    try:
        inp = getattr(mod.properties.inputs, socket.identifier)
        inp.value = value
        return
    except (AttributeError, TypeError):
        pass
    try:
        mod[socket.identifier] = value  # Blender 4.x path
        return
    except TypeError:
        pass
    socket.default_value = value


def _fx_catalog():
    return {fx: {"params": {k: v[0] for k, v in s["params"].items()},
                 "doc": s["doc"]} for fx, s in FX_SPECS.items()}

# ----------------------------------------------------------------------------
# CHUNKED plan execution: validate -> snapshot -> ops (time-budgeted) ->
# rollback on error. Long plans span many ticks; the UI never blocks.
# Parallel lanes are serialized here: one plan at a time on the write lane.
# ----------------------------------------------------------------------------
STORE = BridgeStore()
SERVER = None
HUD = {"last": "up", "queue": 0, "port": PORT, "progress": ""}
RUNNING = {"job": None, "run": None}


class Job:
    __slots__ = ("raw", "reply", "done")

    def __init__(self, raw):
        self.raw, self.reply, self.done = raw, None, threading.Event()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        server = self.server
        for line in self.rfile:
            if not line.strip():
                continue
            _hb("handler: line %db" % len(line))
            job = Job(line)
            server.jobs.put(job)
            job.done.wait(timeout=JOB_TIMEOUT_S)
            reply = job.reply or json.dumps({
                "ok": False, "exit_code": 6,
                "refusal": {"code": 6, "message": "bridge timeout"}
            }).encode()
            self.wfile.write(reply + b"\n")


class BridgeServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port=PORT):
        self.jobs = queue.Queue()
        super().__init__(("127.0.0.1", port), Handler)


def wire_reply(rid, session, ok, exit_code, result=None, refusal=None):
    return json.dumps({
        "v": 1, "id": "x", "ts": time.time(), "type": "response",
        "in_reply_to": rid, "session": session, "ok": ok,
        "exit_code": exit_code, "result": result, "refusal": refusal,
    }, separators=(",", ":")).encode()


def handle_instant(store, raw):
    """Non-plan methods. Returns None for 'act' (chunked path handles it)."""
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return wire_reply(None, "default", False, 3,
                          refusal={"code": 3, "message": "malformed JSON frame"})
    rid, session = obj.get("id"), obj.get("session", "default")
    method = obj.get("method", "")
    if method not in VALID_METHODS:
        return wire_reply(rid, session, False, 3,
                          refusal={"code": 3, "op": method,
                                   "message": f"unknown method '{method}'",
                                   "fix": did_you_mean(method, VALID_METHODS)})
    if method == "ping":
        return wire_reply(rid, session, True, 0,
                          {"pong": True, "blender": bpy.app.version_string,
                           "state_hash": store.state_hash(),
                           "busy": RUNNING["run"] is not None})
    if method == "catalog":
        return wire_reply(rid, session, True, 0,
                          {"ops": sorted(OPS), "fx": _fx_catalog()})
    if method == "api.nodes":
        try:
            payload = obj.get("payload", {})
            filt = str(payload.get("filter", "")).lower()
            names = [n for n in dir(bpy.types)
                     if n.startswith(("GeometryNode", "FunctionNode", "ShaderNode",
                                      "NodeGroup")) and filt in n.lower()]
            tree = bpy.data.node_groups.new("__blagent_probe__", "GeometryNodeTree")
            ok_types = []
            for n in names:
                try:
                    tree.nodes.new(n)
                    ok_types.append(n)
                except RuntimeError:
                    continue
            bpy.data.node_groups.remove(tree)
            return wire_reply(rid, session, True, 0,
                              {"filter": filt, "n_types": len(ok_types),
                               "types": ok_types})
        except Exception as e:
            return wire_reply(rid, session, False, 6,
                              refusal={"code": 6, "message": f"node probe: {e}"})
    if method == "observe":
        return wire_reply(rid, session, True, 0, store.observe(obj.get("payload", {})))
    return None  # "act" and "api.map" take the chunked path


# ----------------------------------------------------------------------------
# API CENSUS: walks the ENTIRE live bpy.ops surface (every category, every
# operator, every parameter, enum item counts), chunked across ticks so
# Blender NEVER freezes while it runs. The result is the durable map the
# catalog generator consumes — measured, not remembered.
# ----------------------------------------------------------------------------
CENSUS = {"job": None, "walk": None, "rows": None, "done": 0, "total": 0}


def _census_walk():
    """Generator: advances the bpy surface walk by one operator per yield."""
    rows: dict[str, list] = CENSUS["rows"]
    CENSUS["total"] = 0
    for mod_name in dir(bpy.ops):
        if mod_name.startswith("_"):
            continue
        try:
            mod = getattr(bpy.ops, mod_name)
            op_names = [n for n in dir(mod) if not n.startswith("_")]
        except Exception:
            continue
        cat = rows.setdefault(mod_name, [])
        for op_name in op_names:
            try:
                op = getattr(mod, op_name)
                rn = op.get_rna_type()
                params, enum_items = [], 0
                for p in rn.properties:
                    ident = p.identifier
                    if ident == "rna_type" or ident.startswith("rna"):
                        continue
                    params.append(ident)
                    try:
                        if p.type == "ENUM":
                            enum_items += len(p.enum_items)
                    except Exception:
                        pass
                cat.append({"op": f"{mod_name}.{op_name}", "params": params,
                            "enum_items": enum_items})
            except Exception:
                continue
            CENSUS["total"] += 1
            yield


def start_census(job):
    CENSUS["job"] = job
    CENSUS["rows"] = {}
    CENSUS["done"] = 0
    CENSUS["walk"] = _census_walk()
    HUD["progress"] = "api.map: walking bpy surface"


def continue_census():
    t0 = time.time()
    try:
        while (time.time() - t0) < CENSUS_TIME_BUDGET_S:
            next(CENSUS["walk"])
            CENSUS["done"] += 1
    except StopIteration:
        rows = CENSUS["rows"]
        n_ops = CENSUS["total"]
        n_params = sum(len(r["params"]) for cat in rows.values() for r in cat)
        n_enums = sum(r["enum_items"] for cat in rows.values() for r in cat)
        job = CENSUS["job"]
        HUD["progress"] = ""
        CENSUS["job"] = CENSUS["walk"] = None
        obj = json.loads(job.raw.decode("utf-8", errors="replace"))
        job.reply = wire_reply(obj.get("id"), obj.get("session", "default"), True, 0,
                               {"blender": bpy.app.version_string,
                                "n_categories": len(rows), "n_operators": n_ops,
                                "n_parameters": n_params, "n_enum_items": n_enums,
                                "categories": rows})
        job.done.set()
        return
    HUD["progress"] = f"api.map: {CENSUS['done']}/{CENSUS['total']} ops mapped"


def start_plan(job):
    try:
        obj = json.loads(job.raw.decode("utf-8", errors="replace"))
    except Exception:
        job.reply = wire_reply(None, "default", False, 3,
                               refusal={"code": 3, "message": "malformed JSON frame"})
        job.done.set()
        return
    rid, session = obj.get("id"), obj.get("session", "default")
    payload = obj.get("payload", {})
    try:
        if not isinstance(payload, dict):
            raise Refusal(3, message="plan payload must be an object")
        ops = payload.get("ops", [])
        if not (1 <= len(ops) <= MAX_OPS_PER_PLAN):
            raise Refusal(3, message=f"plan needs 1..{MAX_OPS_PER_PLAN} ops, got {len(ops)}")
        for o in ops:
            if not isinstance(o, dict) or "op" not in o:
                raise Refusal(3, message="every op needs an 'op' name")
            validate_args(o["op"], o.get("args", {}))
    except Refusal as e:
        job.reply = wire_reply(rid, session, False, e.code,
                               refusal={"code": e.code, "op": e.op, "path": e.path,
                                        "message": e.message, "fix": e.fix})
        job.done.set()
        return
    RUNNING["job"] = job
    RUNNING["run"] = {
        "rid": rid, "session": session,
        "intent": str(payload.get("intent", "untitled"))[:60],
        "ops": ops, "index": 0,
        "snap": STORE.snapshot(), "applied": [],
        "allow_save": payload.get("allow_save") is True,
        "started": time.time(),
    }


def continue_plan():
    """Run ops until the tick budget is spent. Sets the job reply when done."""
    run, job = RUNNING["run"], RUNNING["job"]
    t0 = time.time()
    while run["index"] < len(run["ops"]) and (time.time() - t0) < TICK_TIME_BUDGET_S:
        o = run["ops"][run["index"]]
        name = o["op"]
        args = validate_args(name, o.get("args", {}))
        try:
            res = IMPLS[name](STORE, args)
            rec = {"op": name, "ok": True}
            rec.update(res)
            run["applied"].append(rec)
            STORE.last_report = f"{name} ok"
        except Refusal as e:
            STORE.rollback(run["snap"])
            STORE.journal.append({"intent": run["intent"], "status": "refused",
                                  "failed_at": run["index"]})
            HUD["progress"] = ""
            job.reply = wire_reply(run["rid"], run["session"], False, e.code,
                                   {"status": "refused", "exit_code": e.code,
                                    "ops": run["applied"],
                                    "refusal": {"code": e.code, "op": e.op, "path": e.path,
                                                "message": e.message, "fix": e.fix}})
            job.done.set()
            RUNNING["job"] = RUNNING["run"] = None
            return
        run["index"] += 1
    _tag_redraw_3d()
    HUD["progress"] = f"{run['intent']}: {run['index']}/{len(run['ops'])} ops"
    if run["index"] < len(run["ops"]):
        return  # not done: continue next tick
    HUD["progress"] = ""
    saved = False
    if run["allow_save"]:
        bpy.ops.wm.save_as_mainfile()
        saved = True
    STORE.journal.append({"intent": run["intent"], "status": "passed",
                          "ops": len(run["applied"])})
    job.reply = wire_reply(run["rid"], run["session"], True, 0,
                           {"status": "passed", "exit_code": 0, "ops": run["applied"],
                            "saved": saved, "n_ops": len(run["applied"]),
                            "ms": int((time.time() - run["started"]) * 1000),
                            "state_hash": STORE.state_hash()})
    job.done.set()
    RUNNING["job"] = RUNNING["run"] = None


def _next_job():
    if SERVER is None:
        return None
    try:
        return SERVER.jobs.get_nowait()
    except queue.Empty:
        return None


def _finish(job, reply):
    job.reply = reply
    job.done.set()


def _request_method(job):
    try:
        return json.loads(job.raw.decode("utf-8", "replace")).get("method", "act")
    except Exception:
        return "act"


def _drain_instant_jobs():
    """Take queued jobs; instant ones get answered, the first chunked one
    (act / api.map) claims the write lane and the drain stops."""
    if RUNNING["run"] is not None or CENSUS["job"] is not None:
        return
    for _ in range(8):
        job = _next_job()
        if job is None:
            return
        reply = handle_instant(STORE, job.raw)
        if reply is not None:
            _finish(job, reply)
            continue
        if _request_method(job) == "api.map":
            start_census(job)
        else:
            start_plan(job)
        return


def _advance_chunked_work():
    if CENSUS["job"] is not None:
        continue_census()
        return
    if RUNNING["run"] is not None:
        continue_plan()


def _fail_safe():
    """ARMOR: the timer NEVER dies. Any unexpected error becomes a code-6
    refusal to the waiting client and the lanes are cleared."""
    traceback.print_exc()
    job = RUNNING.get("job") or CENSUS.get("job")
    run = RUNNING.get("run") or {}
    if job is not None:
        _finish(job, wire_reply(
            run.get("rid"), run.get("session"), False, 6,
            {"status": "error", "exit_code": 6,
             "refusal": {"code": 6, "message": traceback.format_exc(limit=4)}}))
    RUNNING["job"] = RUNNING["run"] = None
    CENSUS["job"] = CENSUS["walk"] = None
    HUD["progress"] = ""


def _pump_rearm(name=None):
    """load_post: after ANY file reload (e.g. a script.run rollback), re-arm the pump
    timer if the reload unregistered it, so the bridge never hangs on its own port."""
    try:
        if not bpy.app.timers.is_registered(pump):
            bpy.app.timers.register(pump, first_interval=0.25, persistent=True)
    except Exception:
        pass


def pump():  # MAIN thread, between UI events — flat by design
    HUD["queue"] = SERVER.jobs.qsize() if SERVER else 0
    try:
        before = SERVER.jobs.qsize() if SERVER else 0
        _drain_instant_jobs()
        _advance_chunked_work()
        HB["jobs"] += before - (SERVER.jobs.qsize() if SERVER else 0)
    except Exception:
        _fail_safe()
    HUD["last"] = STORE.last_report
    HB["beats"] += 1
    if HB["beats"] % 100 == 1:  # ~every 5s at 0.05s cadence
        _hb("pump: beat=%d jobs_done=%d queue=%d running=%s" % (
            HB["beats"], HB["jobs"], HUD["queue"],
            RUNNING["run"] is not None))
    return 0.05


def hud_draw_callback():
    try:
        import blf
        blf.size(0, 14.0)
        busy = HUD["progress"] if HUD["progress"] else (
            f"journal: {len(STORE.journal)} plans | no files on disk")
        lines = [
            f"blagent v2  |  127.0.0.1:{HUD['port']}  |  queue {HUD['queue']}",
            f"last: {HUD['last']}  |  hash {STORE.state_hash()}",
            busy,
        ]
        y = 20
        for line in lines:
            blf.position(0, 20, y, 0)
            blf.draw(0, line)
            y += 18
    except Exception:
        pass


def _enable_realtime_viewport():
    """EEVEE + RENDERED viewport shading (GUI only; no windows in
    headless mode)."""
    if not bpy.context.window_manager.windows:
        return
    scene = bpy.data.scenes[0]
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            break
        except (TypeError, KeyError):
            continue
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                for space in area.spaces:
                    if space.type == "VIEW_3D":
                        space.shading.type = "RENDERED"


def _serve_forever_healed():
    """ARMOR: the accept loop never stays dead. A crash restarts it
    with the traceback in the heartbeat log (bl36 died silently:
    connect OK, no reply, no traceback — this makes that state
    observable and self-healing)."""
    while True:
        _hb("server: serve_forever (re)start")
        try:
            SERVER.serve_forever(poll_interval=0.5)
            _hb("server: serve_forever returned cleanly")
            return
        except Exception:
            _hb("server: DIED " + traceback.format_exc(limit=4))
            time.sleep(1.0)


def start():
    global SERVER, _hud_handle
    if SERVER is not None:
        print("blagent: already running")
        return
    SERVER = BridgeServer(PORT)
    threading.Thread(target=_serve_forever_healed, daemon=True).start()
    if bpy.app.background:
        # HEADLESS WORKER: no timers in -b mode, so the pump runs on the main thread in a plain loop (same flat
        # design as the GUI: every job executes between beats, never inside the server thread). The loop also keeps
        # Blender alive. The pool manager kills and respawns a worker that stops answering (hard timeout, memory cap).
        _hb("worker: background pump on the main thread, port %d" % PORT)
        print("blagent worker: 127.0.0.1:%d" % PORT, flush=True)
        while True:
            pump()
            time.sleep(0.05)
    if not bpy.app.background:  # GUI mode: timer pump + HUD + EEVEE
        # PERSISTENT PUMP (S1d owner item): a script.run rollback reloads the file
        # (wm.open_mainfile) and that UNREGISTERS the pump timer - the port keeps
        # listening and every later request hangs. Register the timer persistent
        # AND re-arm it from a persistent load_post handler, so a refused script
        # costs one refused request and the next request succeeds.
        bpy.app.timers.register(pump, first_interval=0.25, persistent=True)
        if _pump_rearm not in bpy.app.handlers.load_post:
            _pump_rearm.__persistent__ = True
            bpy.app.handlers.load_post.append(_pump_rearm)
        _hud_handle = bpy.types.SpaceView3D.draw_handler_add(
            hud_draw_callback, (), "WINDOW", "POST_PIXEL")
        _enable_realtime_viewport()
        print(f"blagent bridge v2: 127.0.0.1:{PORT} | chunked plans | GN ops | "
              f"serialized write lane for parallel clients | UI stays interactive")
        return
    # HEADLESS mode (owner-ordered option): same kernel, same socket, no
    # UI. A plain poll loop drives the pump (timers hold no meaning when
    # Blender would otherwise exit).
    print(f"blagent bridge v2 HEADLESS: 127.0.0.1:{PORT} | same ops, no UI")
    while True:
        try:
            pump()
        except Exception:
            _fail_safe()
        time.sleep(0.05)


def stop():
    global SERVER, _hud_handle
    if SERVER:
        SERVER.shutdown()
        SERVER = None
    try:
        bpy.app.timers.unregister(pump)
    except Exception:
        pass
    try:
        bpy.types.SpaceView3D.draw_handler_remove(_hud_handle, "WINDOW")
    except Exception:
        pass
    print("blagent bridge: stopped")


start()
