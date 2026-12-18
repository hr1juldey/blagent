"""BLAGENT BRIDGE — single-file Blender 5.3 agent bridge.

Run: paste into Blender's Text editor and Run Script, or launch:
  flatpak run org.blender.Blender --python blagent_bridge.py

DESIGNED FOR CO-EXISTENCE (never freezes Blender):
- Socket work happens on a background thread (bpy never touched there).
- A bpy.app.timers pump drains a few jobs on the MAIN thread between
  UI events. Timers do NOT swallow input: your mouse and keys keep
  working while the agent works in the same Blender.
- Every applied op is visible: the viewport updates live, and a HUD
  in the 3D view shows port, queue depth, last op, and last result.

Everything happens in the ONE open .blend file. Nothing is saved to
disk unless a plan carries allow_save=true AND passed its checks.

Protocol: JSON lines over TCP :9841 (multi-client, server-push ready).
"""
import bpy  # Blender provides this
import json
import hashlib
import queue
import socketserver
import threading
import time
import traceback

PORT = 9841
VALID_METHODS = ("act", "observe", "ping", "catalog")

# ----------------------------------------------------------------------------
# Mini catalog: op specs (self-contained copy of the P0 contract rules)
# ----------------------------------------------------------------------------
OPS = {
    "object.add_primitive": {
        "args": {
            "kind": ("enum", ("cube", "sphere", "cylinder", "plane", "cone", "ico"), True),
            "name": ("str", None, False),
            "size": ("float", (0.001, 1000.0), False),
            "location": ("vec3", None, False),
        }
    },
    "transform.set_location": {
        "args": {"target": ("selector", None, True), "location": ("vec3", None, True)}
    },
    "transform.set_rotation_euler": {
        "args": {"target": ("selector", None, True), "rotation": ("vec3", None, True)}
    },
    "material.set_input": {
        "args": {
            "target": ("selector", None, True),
            "input": ("enum", ("base_color", "metallic", "roughness", "alpha", "emission_color"), True),
            "value": ("float", (0.0, 1.0), True),
        }
    },
    "observe.digest": {"args": {"level": ("enum", ("scene", "object"), False)}, "reads": True},
}

MAT_INPUT_MAP = {
    "base_color": "Base Color",
    "metallic": "Metallic",
    "roughness": "Roughness",
    "alpha": "Alpha",
    "emission_color": "Emission Color",
}

PRIMITIVES = {
    "cube": bpy.ops.mesh.primitive_cube_add,
    "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
    "cylinder": bpy.ops.mesh.primitive_cylinder_add,
    "plane": bpy.ops.mesh.plane_add,
    "cone": bpy.ops.mesh.primitive_cone_add,
    "ico": bpy.ops.mesh.primitive_ico_sphere_add,
}


# ----------------------------------------------------------------------------
# Store: all bpy access happens on the main thread via the pump
# ----------------------------------------------------------------------------
class BridgeStore:
    def __init__(self):
        self.last_report = "bridge up"
        self.journal = []

    # -- world state ------------------------------------------------------
    def _objs(self):
        return {o.name: o for o in bpy.data.scenes[0].objects if o.type == "MESH"}

    def state_hash(self):
        h = hashlib.md5()
        for name in sorted(self._objs()):
            o = self._objs()[name]
            h.update(
                f"{name}|{tuple(round(c, 5) for c in o.location)}|"
                f"{tuple(round(c, 5) for c in o.rotation_euler)}".encode()
            )
        return h.hexdigest()[:12]

    def snapshot(self):
        snap = {}
        for name, o in self._objs().items():
            mat = o.active_material
            inputs = {}
            if mat and mat.use_nodes:
                for node in mat.node_tree.nodes:
                    if node.type == "BSDF_PRINCIPLED":
                        for key, bl in MAT_INPUT_MAP.items():
                            if bl in node.inputs:
                                try:
                                    v = node.inputs[bl].default_value
                                    inputs[key] = list(v) if hasattr(v, "__len__") else float(v)
                                except Exception:
                                    pass
                        break
            snap[name] = {
                "location": list(o.location),
                "rotation": list(o.rotation_euler),
                "mat_inputs": inputs,
            }
        return snap

    def rollback(self, snap):
        objs = self._objs()
        for name in list(objs):  # remove anything the plan added
            if name not in snap:
                bpy.data.objects.remove(objs[name], do_unlink=True)
        for name, rec in snap.items():  # restore everything else
            o = self._objs().get(name)
            if o is None:
                continue
            o.location = rec["location"]
            o.rotation_euler = rec["rotation"]
            mat = o.active_material
            if mat and mat.use_nodes and rec["mat_inputs"]:
                for node in mat.node_tree.nodes:
                    if node.type == "BSDF_PRINCIPLED":
                        for key, v in rec["mat_inputs"].items():
                            bl = MAT_INPUT_MAP.get(key)
                            if bl and bl in node.inputs:
                                try:
                                    node.inputs[bl].default_value = v
                                except Exception:
                                    pass
                        break
        self.last_report = "rolled back"

    # -- resolve / mutate ---------------------------------------------------
    def resolve(self, sel):
        if not isinstance(sel, dict):
            raise Refusal(5, path="target", message="selector must be an object")
        kind, value = sel.get("kind", "named"), sel.get("value")
        if kind == "named":
            hits = [n for n in self._objs() if n == value]
        elif kind == "kind":
            hits = [n for n, o in self._objs().items() if (value == "mesh")]
        else:
            raise Refusal(5, path="target.kind", message=f"unknown selector kind '{kind}'",
                          fix="valid: named, kind")
        if not hits:
            raise Refusal(5, path="target", message=f"selector resolved to nothing ('{value}')",
                          fix=f"objects in scene: {', '.join(list(self._objs())[:12])}")
        return hits

    def op_add_primitive(self, args):
        kind = args["kind"]
        fn = PRIMITIVES[kind]
        size = args.get("size", 1.0)
        fn(size=size, location=args.get("location", (0, 0, 0)))
        obj = bpy.context.active_object
        if args.get("name"):
            obj.name = args["name"]
        return {"changed": [obj.name]}

    def op_set_location(self, args):
        names = self.resolve(args["target"])
        for n in names:
            self._objs()[n].location = args["location"]
        return {"changed": names}

    def op_set_rotation(self, args):
        import math
        names = self.resolve(args["target"])
        deg = args["rotation"]
        for n in names:
            self._objs()[n].rotation_euler = [math.radians(d) for d in deg]
        return {"changed": names}

    def op_material_input(self, args):
        names = self.resolve(args["target"])
        bl_name = MAT_INPUT_MAP[args["input"]]
        for n in names:
            o = self._objs()[n]
            mat = o.active_material
            if mat is None:
                mat = bpy.data.materials.new(name=f"{n}_mat")
                mat.use_nodes = True
                o.data.materials.append(mat)
            if not mat.use_nodes:
                mat.use_nodes = True
            node = next((nd for nd in mat.node_tree.nodes
                         if nd.type == "BSDF_PRINCIPLED"), None)
            if node is None:
                node = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
            if bl_name not in node.inputs:
                raise Refusal(5, path="args.input",
                              message=f"input '{args['input']}' not on this Blender's Principled BSDF")
            v = args["value"]
            if args["input"] == "base_color":
                node.inputs[bl_name].default_value = (v, v, v, 1.0)
            else:
                node.inputs[bl_name].default_value = v
        return {"changed": names}

    def observe(self, args):
        objs = self._objs()
        return {
            "state_hash": self.state_hash(),
            "n_objects": len(objs),
            "objects": sorted(objs)[:24],
        }


# ----------------------------------------------------------------------------
# Plan execution (validate -> snapshot -> ops -> rollback-on-error)
# ----------------------------------------------------------------------------
class Refusal(Exception):
    def __init__(self, code, op=None, path=None, message="", fix=None):
        self.code, self.op, self.path, self.message, self.fix = (
            code, op, path, message, fix)
        super().__init__(message)


def did_you_mean(word, valid, n=5):
    import difflib
    close = difflib.get_close_matches(str(word), list(valid), n=n)
    if close:
        return (f"did you mean '{close[0]}'? valid ({len(close)} of {len(valid)}): "
                + ", ".join(close))
    return f"valid names: {', '.join(list(valid)[:n])}"


def validate_args(op_name, raw):
    spec = OPS.get(op_name)
    if spec is None:
        raise Refusal(5, op=op_name, message=f"unknown op '{op_name}'",
                      fix=did_you_mean(op_name, OPS))
    valid_keys = list(spec["args"])
    for k in raw:
        if k not in valid_keys:
            raise Refusal(3, op=op_name, path=f"args.{k}",
                          message=f"unknown argument '{k}'", fix=did_you_mean(k, valid_keys))
    out = {}
    for name, (typ, lim, req) in spec["args"].items():
        if name not in raw:
            if req:
                raise Refusal(3, op=op_name, path=f"args.{name}",
                              message=f"missing required argument '{name}'")
            continue
        v = raw[name]
        if typ == "enum" and v not in lim:
            raise Refusal(3, op=op_name, path=f"args.{name}",
                          message=f"invalid {name} '{v}'", fix=did_you_mean(v, lim))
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
            raise Refusal(3, op=op_name, path=f"args.{name}",
                          message=f"{name} must be [x, y, z]")
        out[name] = v
    return out


IMPLS = {
    "object.add_primitive": BridgeStore.op_add_primitive,
    "transform.set_location": BridgeStore.op_set_location,
    "transform.set_rotation_euler": BridgeStore.op_set_rotation,
    "material.set_input": BridgeStore.op_material_input,
}


def execute_plan(store, payload):
    if not isinstance(payload, dict):
        raise Refusal(3, message="plan payload must be an object")
    intent = str(payload.get("intent", "untitled"))[:60]
    ops = payload.get("ops", [])
    if not (1 <= len(ops) <= 30):
        raise Refusal(3, message=f"plan needs 1..30 ops, got {len(ops)}")
    for o in ops:
        if not isinstance(o, dict) or "op" not in o:
            raise Refusal(3, message="every op needs an 'op' name")
        validate_args(o["op"], o.get("args", {}))

    snap = store.snapshot()
    applied = []
    for i, o in enumerate(ops):
        name = o["op"]
        args = validate_args(name, o.get("args", {}))
        try:
            if name == "observe.digest":
                res = store.observe(args)
            else:
                res = IMPLS[name](store, args)
            applied.append({"op": name, "ok": True, "changed": res.get("changed", [])})
            store.last_report = f"{name} ok"
        except Refusal as e:
            store.rollback(snap)
            store.journal.append({"intent": intent, "status": "refused", "failed_at": i})
            return {"status": "refused", "exit_code": e.code, "ops": applied,
                    "refusal": {"code": e.code, "op": e.op, "path": e.path,
                                "message": e.message, "fix": e.fix}}
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()
    saved = False
    if payload.get("allow_save") is True:
        bpy.ops.wm.save_as_mainfile(filepath=str(payload.get("save_path", "")))
        saved = True
    store.journal.append({"intent": intent, "status": "passed", "ops": len(applied)})
    return {"status": "passed", "exit_code": 0, "ops": applied, "saved": saved,
            "state_hash": store.state_hash()}


# ----------------------------------------------------------------------------
# Wire: socket thread + main-thread timer pump (co-existence core)
# ----------------------------------------------------------------------------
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
            job.done.wait(timeout=60)
            reply = job.reply or json.dumps({
                "ok": False, "exit_code": 6,
                "refusal": {"code": 6, "message": "bridge timeout (main thread busy)"}
            }).encode()
            self.wfile.write(reply + b"\n")


class BridgeServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port=PORT):
        self.jobs = queue.Queue()
        super().__init__(("127.0.0.1", port), Handler)


def wire_reply(req_id, session, ok, exit_code, result=None, refusal=None):
    return json.dumps({
        "v": 1, "id": req_id[:12] if req_id else "x", "ts": time.time(),
        "type": "response", "in_reply_to": req_id, "session": session,
        "ok": ok, "exit_code": exit_code, "result": result, "refusal": refusal,
    }, separators=(",", ":")).encode()


def handle_frame(store, raw):
    try:
        obj = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception:
        return wire_reply(None, "default", False, 3,
                          refusal={"code": 3, "message": "malformed JSON frame"})
    rid, session = obj.get("id"), obj.get("session", "default")
    method = obj.get("method", "")
    try:
        if method not in VALID_METHODS:
            return wire_reply(rid, session, False, 3,
                              refusal={"code": 3, "op": method,
                                       "message": f"unknown method '{method}'",
                                       "fix": did_you_mean(method, VALID_METHODS)})
        if method == "ping":
            return wire_reply(rid, session, True, 0,
                              {"pong": True, "blender": bpy.app.version_string,
                               "state_hash": store.state_hash()})
        if method == "catalog":
            return wire_reply(rid, session, True, 0, {"ops": sorted(OPS)})
        if method == "observe":
            return wire_reply(rid, session, True, 0, store.observe(obj.get("payload", {})))
        if method == "act":
            out = execute_plan(store, obj.get("payload", {}))
            ok = out.get("exit_code", 0) == 0
            return wire_reply(rid, session, ok, out.get("exit_code", 0), out)
        return wire_reply(rid, session, False, 3, refusal={"code": 3, "message": "unreachable"})
    except Refusal as e:
        return wire_reply(rid, session, False, e.code,
                          refusal={"code": e.code, "op": e.op, "path": e.path,
                                   "message": e.message, "fix": e.fix})
    except Exception:
        return wire_reply(rid, session, False, 6,
                          refusal={"code": 6, "message": traceback.format_exc(limit=3)})


STORE = BridgeStore()
SERVER = None
HUD = {"last": "starting", "queue": 0, "port": PORT}


def pump():  # runs on the MAIN thread between UI events; never blocks
    global HUD
    HUD["queue"] = SERVER.jobs.qsize() if SERVER else 0
    n = 0
    while SERVER and n < 4:  # small batches: your input stays live
        try:
            job = SERVER.jobs.get_nowait()
        except queue.Empty:
            break
        job.reply = handle_frame(STORE, job.raw)
        job.done.set()
        n += 1
    HUD["last"] = STORE.last_report
    return 0.05  # next tick in 50 ms; return None to stop


def hud_draw_callback():
    try:
        import bpy
        font_id = 0
        lines = [
            f"blagent  |  127.0.0.1:{HUD['port']}  |  queue {HUD['queue']}",
            f"last: {HUD['last']}  |  hash {STORE.state_hash()}",
            f"journal: {len(STORE.journal)} plans  |  nothing saved without allow_save",
        ]
        y = 20
        import gpu
        import blf
        blf.size(font_id, 14.0)
        blf.position(font_id, 20, y, 0)
        blf.draw(font_id, lines[0])
        blf.position(font_id, 20, y + 18, 0)
        blf.draw(font_id, lines[1])
        blf.position(font_id, 20, y + 36, 0)
        blf.draw(font_id, lines[2])
    except Exception:
        pass


def start():
    global SERVER, _hud_handle
    if SERVER is not None:
        print("blagent: already running")
        return
    SERVER = BridgeServer(PORT)
    threading.Thread(target=SERVER.serve_forever, daemon=True).start()
    bpy.app.timers.register(pump, first_interval=0.25)
    import gpu
    _hud_handle = bpy.types.SpaceView3D.draw_handler_add(
        hud_draw_callback, (), "WINDOW", "POST_PIXEL")
    print(f"blagent bridge: listening on 127.0.0.1:{PORT} (timer pump, "
          f"UI stays interactive)")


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


start()  # auto-start when run as a script
