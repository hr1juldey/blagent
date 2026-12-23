"""Turn-taking for the owner's live Blender (OWNER 23 Dec: "this is why I told you to properly make sure
collaboration is possible"). One truth (his session), two writers, so the agent takes turns:

  HOLD   ~/.config/blagent/owner_hold, set by `blagent scene lane hold [reason]` (or by him). While it exists no
         write crosses; read-only probes still may.
  BUSY   before a write the lane probes his session twice (operators count, last operator, frame, camera, scene,
         mode, active object, selection, dirty flag). Anything moving between the two samples means he is working:
         the write waits (--wait seconds) for a quiet gap, or is refused.
  WRAP   every write runs between a snapshot and a restore of camera, window scenes, frame, active object, selection
         and mode, so his view is exactly as he left it (a script may declare `keeps` for what it means to change).
         One undo step is pushed before it, so one Ctrl+Z returns to before the agent.
  LOG    ~/.cache/blagent/lane_log.jsonl: time, label, what was reverted or kept, status, duration.
  MARKERS a script that binds a camera to a timeline marker is refused unless it declares keeps=("markers",).

Pure functions are tested with a fake lane; the only socket is the one the caller passes (default blender_lane.rt)."""
from __future__ import annotations

import json
import os
import time

from blagent.scene.blender_lane import alive, rt as _rt

HOLD_FILE = os.path.expanduser("~/.config/blagent/owner_hold")
LOG_FILE = os.path.expanduser("~/.cache/blagent/lane_log.jsonl")
VIEW_KEYS = ("camera", "frame", "scenes", "active", "selected", "mode", "viewport")


class HoldError(RuntimeError):
    pass


class BusyError(RuntimeError):
    pass


class Refused(RuntimeError):
    pass


# ---------------------------------------------------------------- hold
def hold(reason="owner working", now=None):
    os.makedirs(os.path.dirname(HOLD_FILE), exist_ok=True)
    state = {"reason": reason, "since": now or time.strftime("%Y-%m-%dT%H:%M:%S")}
    with open(HOLD_FILE, "w") as fh:
        json.dump(state, fh)
    return state


def release():
    if os.path.exists(HOLD_FILE):
        os.remove(HOLD_FILE)
        return True
    return False


def held():
    if not os.path.exists(HOLD_FILE):
        return None
    try:
        return json.load(open(HOLD_FILE))
    except ValueError:
        return {"reason": "unknown", "since": None}


# ---------------------------------------------------------------- probes (read-only inside Blender)
PROBE = r'''
import bpy, json
wm = bpy.context.window_manager
w = bpy.context.window
vl = bpy.context.view_layer
ops = list(getattr(wm, "operators", []))
snap = {"ops": len(ops), "last_op": (ops[-1].name if ops else None),
        "frame": bpy.context.scene.frame_current if bpy.context.scene else None,
        "camera": bpy.context.scene.camera.name if bpy.context.scene and bpy.context.scene.camera else None,
        "scenes": [win.scene.name for win in wm.windows],
        "mode": (bpy.context.object.mode if bpy.context.object else None),
        "active": (vl.objects.active.name if vl.objects and vl.objects.active else None),
        "selected": sorted(o.name for o in vl.objects if o.select_get()) if vl.objects else [],
        "dirty": bpy.data.is_dirty}
print("PROBE " + json.dumps(snap))
'''


def _probe(rt, port):
    r = rt(PROBE, port=port, timeout=20)
    for line in (r.get("stdout") or "").splitlines():
        if line.startswith("PROBE "):
            return json.loads(line[6:])
    raise RuntimeError("probe failed: " + str(r.get("stderr") or r.get("message"))[:200])


def activity(a: dict, b: dict) -> list:
    """Keys that moved between two probes = the owner is working (dirty flipping to False is a save, still him)."""
    return sorted(k for k in VIEW_KEYS + ("ops", "last_op") if a.get(k) != b.get(k))


def wait_quiet(rt, port, wait, quiet=1.5, poll=0.5, sleep=time.sleep):
    """Probe until two samples `quiet` seconds apart show no activity. Returns (snapshot, waited) or raises BusyError."""
    t0 = time.time()
    prev = _probe(rt, port)
    while True:
        sleep(poll if poll > quiet else quiet)
        cur = _probe(rt, port)
        moved = activity(prev, cur)
        if not moved and (time.time() - t0) >= 0:
            return cur, round(time.time() - t0, 2)
        if time.time() - t0 > wait:
            raise BusyError("owner active: " + ", ".join(moved))
        prev = cur


# ---------------------------------------------------------------- the wrap
SNAPSHOT = r'''
import bpy, json
_turn = {"camera": bpy.context.scene.camera, "frame": bpy.context.scene.frame_current,
         "scenes": [(w, w.scene) for w in bpy.context.window_manager.windows],
         "active": bpy.context.view_layer.objects.active, "selected": [o for o in bpy.context.view_layer.objects if o.select_get()],
         "mode": bpy.context.object.mode if bpy.context.object else None,
         "_views": [(sp, sp.shading.type, sp.shading.color_type, sp.shading.light, sp.region_3d.view_perspective,
                     tuple(sp.region_3d.view_camera_offset), sp.region_3d.view_camera_zoom)       # 23 Dec: gui_show.py forced CAMERA on a
                    for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D"   # 150 px region and left NaN offsets in the file
                    for sp in [a.spaces.active]]}
bpy.ops.ed.undo_push(message="blagent: before %s")
'''


def wrap(code: str, label: str, keeps=(), lock=True) -> str:
    """The script the lane actually runs: snapshot, undo step, locks, the caller's code, lock check (rollback),
    restore, report."""
    keeps = tuple(keeps)
    reason = lint(code)
    if reason:
        raise Refused(reason)
    if "timeline_markers" in code and ".camera" in code and "markers" not in keeps:
        raise Refused("binds a camera to a timeline marker (it re-assigns scene.camera at every frame change); "
                      "declare keeps=('markers',) if that is truly meant")
    restore = []
    if "camera" not in keeps:
        restore.append('    if _turn["camera"] is not None and bpy.context.scene.camera != _turn["camera"]: bpy.context.scene.camera = _turn["camera"]')
    if "frame" not in keeps:
        restore.append('    if bpy.context.scene.frame_current != _turn["frame"]: bpy.context.scene.frame_set(_turn["frame"])')
    if "scenes" not in keeps:
        restore.append('    for _w, _s in _turn["scenes"]:\n        if _w.scene != _s: _w.scene = _s')
    if "active" not in keeps:
        restore.append('    if bpy.context.view_layer.objects.active != _turn["active"]:\n        try: bpy.context.view_layer.objects.active = _turn["active"]\n        except Exception: pass')
    if "selected" not in keeps:
        restore.append('    _sel = {o for o in bpy.context.view_layer.objects if o.select_get()}\n    if _sel != set(_turn["selected"]):\n        for _o in bpy.context.view_layer.objects: _o.select_set(_o in _turn["selected"])')
    if "mode" not in keeps:
        restore.append('    try:\n        if _turn["mode"] and bpy.context.object and bpy.context.object.mode != _turn["mode"]: bpy.ops.object.mode_set(mode=_turn["mode"])\n    except Exception: pass')
    if "viewport" not in keeps:
        restore.append('    for _sp, _sh, _ct, _li, _vp, _off, _zm in _turn["_views"]:\n'
                       '        if _sp.shading.type != _sh: _sp.shading.type = _sh\n'
                       '        if _sp.shading.color_type != _ct: _sp.shading.color_type = _ct\n'
                       '        if _sp.shading.light != _li: _sp.shading.light = _li\n'
                       '        _r = _sp.region_3d\n'
                       '        if _r.view_perspective != _vp: _r.view_perspective = _vp\n'
                       '        if tuple(_r.view_camera_offset) != _off: _r.view_camera_offset = _off\n'
                       '        if _r.view_camera_zoom != _zm: _r.view_camera_zoom = _zm\n'
                       '        if any(_v != _v for _v in _r.view_camera_offset) or _r.view_camera_zoom <= -28.0:\n'
                       '            _r.view_camera_offset = (0.0, 0.0); _r.view_camera_zoom = 0.0')
    parts = [SNAPSHOT.replace("%s", label), locks_code() if lock else "", code, lock_check_code() if lock else "",
             'print("TURN " + json.dumps({"label": %s, "reverted": %s, "kept": %s}))\n'
             % (json.dumps(label), json.dumps([k for k in VIEW_KEYS if k not in keeps]), json.dumps(list(keeps)))]
    if restore:
        parts.insert(4, "try:\n" + "\n".join(restore) + "\nexcept Exception as _e:\n    print('RESTORE-ERROR', _e)")
    return "\n".join(parts)


def run(code: str, label: str, keeps=(), wait=0.0, port=9877, rt=None, log_file=None, sleep=time.sleep, lock=True):
    """One agent turn in the live session. Returns the lane reply plus the TURN line and the log record."""
    rt = rt or _rt
    log_file = log_file or LOG_FILE
    h = held()
    if h:
        raise HoldError("held: " + json.dumps(h))
    reason = lint(code)
    if reason:
        raise Refused(reason)
    if not alive(port):
        raise RuntimeError("no live Blender on %d" % port)
    snap, waited = wait_quiet(rt, port, wait, sleep=sleep)
    t0 = time.time()
    r = rt(wrap(code, label, keeps, lock=lock), port=port)
    dur = round(time.time() - t0, 2)
    turn = None
    for line in (r.get("stdout") or "").splitlines():
        if line.startswith("TURN "):
            turn = json.loads(line[5:])
        elif line.startswith("LOCKED "):
            turn = (turn or {}) | {"locked_touched": json.loads(line[8:]), "rolled_back": True}
    rec = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "label": label, "waited": waited, "duration": dur,
           "status": r.get("status"), "turn": turn, "probe_before": {k: snap.get(k) for k in ("camera", "frame", "scenes", "mode", "active")},
           "stderr": (r.get("stderr") or "")[-300:]}
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    with open(log_file, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    return {"reply": r, "turn": turn, "log": rec}


def log_tail(n=20, log_file=None):
    log_file = log_file or LOG_FILE
    if not os.path.exists(log_file):
        return []
    with open(log_file) as fh:
        lines = fh.read().splitlines()
    return [json.loads(l) for l in lines[-n:]]


# ---------------------------------------------------------------- the agent's own surface (item 7)
AGENT_SCENE = "AGENT_VIEW"


def ensure_agent_scene_code(scene="ROOM", name=AGENT_SCENE, window=False) -> str:
    """Script that creates (or refreshes) a scene for the agent only: it links the owner's master collections
    (SET, DOP) so it shows the same objects, and owns a camera, a frame and view layers of its own. Selection and
    the active object are per view layer, so nothing the agent selects there selects in his view. With window=True
    a second Blender window is opened on that scene (he can park it on another monitor); nothing is written in
    his window, his camera or his frame."""
    return f'''
import bpy, json
_src = bpy.data.scenes.get({scene!r}) or bpy.context.scene
_ag = bpy.data.scenes.get({name!r})
if _ag is None:
    _ag = bpy.data.scenes.new({name!r})
for _c in list(_ag.collection.children):                      # refresh the links from his scene's masters
    _ag.collection.children.unlink(_c)
for _c in _src.collection.children:
    if _c.name not in _ag.collection.children:
        _ag.collection.children.link(_c)
_own = bpy.data.collections.get("AGENT") or bpy.data.collections.new("AGENT")
if _own.name not in _ag.collection.children:
    _ag.collection.children.link(_own)
if _own.name in _src.collection.children:                     # the agent's own collection never shows in his scene
    _src.collection.children.unlink(_own)
_cam = bpy.data.objects.get("CAM_agent")
if _cam is None or _cam.type != "CAMERA":
    _cam = bpy.data.objects.new("CAM_agent", bpy.data.cameras.new("CAM_agent"))
if _cam.name not in _own.objects:
    _own.objects.link(_cam)
if _cam.name in _src.collection.objects:
    _src.collection.objects.unlink(_cam)
_cam.location, _cam.rotation_euler = _src.camera.location, _src.camera.rotation_euler
_cam.data.lens = _src.camera.data.lens
_ag.camera = _cam
_ag.frame_start, _ag.frame_end, _ag.frame_current = _src.frame_start, _src.frame_end, _src.frame_current
_win = None
if {window!r}:
    _win = [w for w in bpy.context.window_manager.windows if w.scene == _ag]
    _win = _win[0] if _win else bpy.context.window_manager.window_new()
    _win.scene = _ag
print("AGENT " + json.dumps({{"scene": _ag.name, "camera": _cam.name, "collections": [c.name for c in _ag.collection.children],
                             "window": bool(_win), "owner_scene": bpy.context.window.scene.name, "owner_camera": bpy.context.scene.camera.name if bpy.context.scene.camera else None}}))
'''


# ---------------------------------------------------------------- locks (item 8) and refusals
def locks_code() -> str:
    """Guard lines: the objects he has selected or active are locked for this turn; if the script moves or
    changes one, the whole turn is rolled back with one undo and reported."""
    return '''
_locked = [(o, o.matrix_world.copy(), o.hide_viewport, o.hide_render) for o in bpy.context.view_layer.objects if o.select_get() or o == bpy.context.view_layer.objects.active]
'''


def lock_check_code() -> str:
    return '''
_touched = sorted({o.name for o, _m, _hv, _hr in _locked if any(abs(a - b) > 1e-6 for ra, rb in zip(o.matrix_world, _m) for a, b in zip(ra, rb)) or o.hide_viewport != _hv or o.hide_render != _hr})
if _touched:
    bpy.ops.ed.undo_push(message="blagent: locked objects touched")
    bpy.ops.ed.undo(message="blagent: rollback")
    print("LOCKED " + json.dumps(_touched))
    raise RuntimeError("agent turn rolled back: locked objects touched: " + ", ".join(_touched))
'''


FORBIDDEN = (("save_mainfile", "saves the owner's file"), ("save_as_mainfile", "saves the owner's file"), ("wm.save_mainfile", "saves the owner's file"),
             ("open_mainfile", "opens another file in his session"), ("wm.open_mainfile", "opens another file in his session"),
             ("wm.read_homefile", "resets his session"), ("wm.quit_blender", "quits his Blender"), ("wm.window_close", "closes his window"))


# ---------------------------------------------------------------- publish (item 10): stage -> his session, agent objects only
def publish_code(stage: str, names, scene="ROOM") -> str:
    """Replaces the named agent objects (ITEM_*, RAG_*, HANG_* only) in his scene with the versions from the stage
    file, keeping each one's place in its leaf collection. Anything he made is refused by name here, before anything
    is loaded. His file is never saved; the turn is one undo step."""
    bad = [n for n in names if not n.startswith(("ITEM_", "RAG_", "HANG_", "SHELL_", "FORCE_"))]
    if bad:
        raise Refused("not agent objects (a hand edit is sacred): " + ", ".join(bad))
    return '''
import bpy, json
_sc = bpy.data.scenes.get("__SCENE__") or bpy.context.scene
_names = __NAMES__
_old = {}
for _n in _names:
    _o = bpy.data.objects.get(_n)
    if _o is not None:
        _old[_n] = ([c.name for c in _o.users_collection], _o.matrix_world.copy())
        for _c in list(_o.children_recursive):
            bpy.data.objects.remove(_c, do_unlink=True)
        bpy.data.objects.remove(_o, do_unlink=True)
with bpy.data.libraries.load("__STAGE__", link=False) as (_src, _dst):
    _dst.objects = list(_names)
_new = [o for o in _dst.objects if o is not None]
_brought = []
for _o in _new:
    _leaf_names = (_old.get(_o.name) or (None,))[0] or []
    _target = None
    for _cn in _leaf_names:
        _target = bpy.data.collections.get(_cn)
        if _target is not None:
            break
    for _x in [_o] + list(_o.children_recursive):
        if _x.name not in _sc.objects:
            (_target or _sc.collection).objects.link(_x)
            _brought.append(_x.name)
print("PUBLISH " + json.dumps({"replaced": sorted(_old), "brought": _brought, "scene": _sc.name}))
'''.replace("__SCENE__", scene).replace("__NAMES__", repr(list(names))).replace("__STAGE__", stage)


def lint(code: str) -> str:
    """Returns a reason string when a script must not run in his session at all."""
    for token, why in FORBIDDEN:
        if token in code:
            return f"contains {token} ({why})"
    return ""
