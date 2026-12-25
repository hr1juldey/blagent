"""Run once in the GUI Blender (Text Editor > Run), work by hand for 2 minutes, send back the log."""
import bpy, time, json, tempfile, os
LOG = os.path.join(tempfile.gettempdir(), "blagent_probe.jsonl")
last = [None]

def w(**k):
    with open(LOG, "a") as f:
        f.write(json.dumps({"t": round(time.monotonic(), 3), **k}) + "\n")

@bpy.app.handlers.persistent
def dg(scene, deps):
    w(k="dg", u=[(u.id.name, u.is_updated_transform, u.is_updated_geometry) for u in deps.updates][:5])

@bpy.app.handlers.persistent
def undo(*a):
    w(k="undo_post")

def poll():
    wm = bpy.context.window_manager
    s = ([m.bl_idname for win in wm.windows for m in win.modal_operators],
         [wm.operators[-1].bl_idname, wm.operators[-1].as_pointer(), len(wm.operators)] if wm.operators else None)
    if s != last[0]:
        last[0] = s
        w(k="ops", modal=s[0], last=s[1])
    return 0.02

bpy.app.handlers.depsgraph_update_post.append(dg)
bpy.app.handlers.undo_post.append(undo)
bpy.app.timers.register(poll, persistent=True)
print("probe log:", LOG)
