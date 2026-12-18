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
import json
import hashlib
import math
import queue
import socketserver
import threading
import time
import traceback

PORT = 9841
VALID_METHODS = ("act", "observe", "ping", "catalog", "api.map")
TICK_TIME_BUDGET_S = 0.025  # max main-thread plan work per 50 ms tick
CENSUS_TIME_BUDGET_S = 0.025  # same law for the API census walk
MAX_OPS_PER_PLAN = 5000
JOB_TIMEOUT_S = 600

# ----------------------------------------------------------------------------
# Mini catalog
# ----------------------------------------------------------------------------
OPS = {
    "object.add_primitive": {
        "args": {
            "kind": ("enum", ("cube", "sphere", "cylinder", "plane", "cone", "ico"), True),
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
                 "target": ("vec3", None, True),
                 "focal_mm": ("float", (1.0, 1000.0), False)}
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
        out[name] = v
    return out


# ----------------------------------------------------------------------------
# Store (bpy access ONLY on the main thread)
# ----------------------------------------------------------------------------
class BridgeStore:
    def __init__(self):
        self.last_report = "bridge up"
        self.journal = []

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
        snap = {}
        for name, o in self._objs().items():
            snap[name] = {"location": list(o.location), "rotation": list(o.rotation_euler),
                          "scale": list(o.scale)}
        return snap

    def rollback(self, snap):
        objs = self._objs()
        for name in list(objs):
            if name not in snap:
                bpy.data.objects.remove(objs[name], do_unlink=True)
        for name, rec in snap.items():
            o = self._objs().get(name)
            if o is None:
                continue
            o.location, o.rotation_euler, o.scale = rec["location"], rec["rotation"], rec["scale"]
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
    def op_add_primitive(self, args):
        fn = PRIMITIVES[args["kind"]]
        kwargs = {"size": args.get("size", 1.0), "location": args.get("location", (0, 0, 0))}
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
        bpy.ops.object.camera_add(location=loc, rotation=rot)
        cam = bpy.context.active_object
        cam.data.lens = args.get("focal_mm", 50.0)
        if args.get("name"):
            cam.name = args["name"]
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
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()
        return {"changed": [f"{ground_name}+gn_scatter({inst_name})"]}

    def observe(self, args):
        objs = self._objs()
        meshes = [n for n, o in objs.items() if o.type == "MESH"]
        scene = bpy.data.scenes[0]
        return {"state_hash": self.state_hash(), "n_objects": len(objs),
                "n_meshes": len(meshes), "objects": sorted(objs)[:24],
                "render_engine": scene.render.engine}


IMPLS = {
    "object.add_primitive": BridgeStore.op_add_primitive,
    "transform.set_location": BridgeStore.op_set_location,
    "transform.set_rotation_euler": BridgeStore.op_set_rotation,
    "transform.set_scale": BridgeStore.op_set_scale,
    "material.set_input": BridgeStore.op_material_input,
    "camera.add": BridgeStore.op_camera_add,
    "light.add": BridgeStore.op_light_add,
    "gn.scatter_instances": BridgeStore.op_gn_scatter,
}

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
        return wire_reply(rid, session, True, 0, {"ops": sorted(OPS)})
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
            run["applied"].append({"op": name, "ok": True, "changed": res.get("changed", [])})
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
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.tag_redraw()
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


def pump():  # MAIN thread, between UI events
    HUD["queue"] = SERVER.jobs.qsize() if SERVER else 0
    if RUNNING["run"] is None and CENSUS["job"] is None:
        n = 0
        while SERVER and n < 8:
            try:
                job = SERVER.jobs.get_nowait()
            except queue.Empty:
                break
            reply = handle_instant(STORE, job.raw)
            if reply is None:  # chunked path: 'act' or 'api.map'
                method = ""
                try:
                    method = json.loads(job.raw.decode("utf-8", "replace")).get("method", "act")
                except Exception:
                    pass
                if method == "api.map":
                    start_census(job)
                else:
                    start_plan(job)
                break
            job.reply = reply
            job.done.set()
            n += 1
    if CENSUS["job"] is not None:
        continue_census()
    elif RUNNING["run"] is not None:
        continue_plan()
    HUD["last"] = STORE.last_report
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
    """EEVEE + RENDERED viewport shading: every agent change lands in a
    real-time render, checkable live (project lead ruling)."""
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


def start():
    global SERVER, _hud_handle
    if SERVER is not None:
        print("blagent: already running")
        return
    SERVER = BridgeServer(PORT)
    threading.Thread(target=SERVER.serve_forever, daemon=True).start()
    bpy.app.timers.register(pump, first_interval=0.25)
    _hud_handle = bpy.types.SpaceView3D.draw_handler_add(
        hud_draw_callback, (), "WINDOW", "POST_PIXEL")
    _enable_realtime_viewport()
    print(f"blagent bridge v2: 127.0.0.1:{PORT} | chunked plans | GN ops | "
          f"serialized write lane for parallel clients | UI stays interactive")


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
