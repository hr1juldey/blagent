"""Agent lane panel (blagent, 23 Dec 2026). The owner's side of turn-taking: shows whether the agent is held,
lets him hold or release it with one click, lists the last agent turns, and opens the agent's own view only when
he asks. Self-contained: reads the two lane files, never touches the scene, never runs anything.
Enable in Preferences, Add-ons: "Agent Lane". The panel sits in the 3D viewport sidebar (N), tab "Agent"."""
bl_info = {"name": "Agent Lane", "author": "blagent", "version": (0, 1), "blender": (5, 0, 0), "category": "View"}
import bpy
import json
import os
import time

HOLD_FILE = os.path.expanduser("~/.config/blagent/owner_hold")
LOG_FILE = os.path.expanduser("~/.cache/blagent/lane_log.jsonl")
AGENT_SCENE = "AGENT_VIEW"


def _hold():
    try:
        return json.load(open(HOLD_FILE)) if os.path.exists(HOLD_FILE) else None
    except ValueError:
        return {"reason": "?", "since": None}


def _tail(n=5):
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE) as fh:
            lines = fh.read().splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return list(reversed(out))


class AGENTLANE_OT_hold(bpy.types.Operator):
    """Hold the agent: no agent write may cross until you release"""
    bl_idname = "agentlane.hold"
    bl_label = "Hold the agent"

    def execute(self, context):
        os.makedirs(os.path.dirname(HOLD_FILE), exist_ok=True)
        with open(HOLD_FILE, "w") as fh:
            json.dump({"reason": "held from the Agent panel", "since": time.strftime("%Y-%m-%dT%H:%M:%S")}, fh)
        return {"FINISHED"}


class AGENTLANE_OT_release(bpy.types.Operator):
    """Release the agent (writes wait for a quiet gap in your input anyway)"""
    bl_idname = "agentlane.release"
    bl_label = "Release the agent"

    def execute(self, context):
        if os.path.exists(HOLD_FILE):
            os.remove(HOLD_FILE)
        return {"FINISHED"}


class AGENTLANE_OT_show_agent(bpy.types.Operator):
    """Show the agent's own scene in THIS viewport (your scene and camera are untouched; press again to return)"""
    bl_idname = "agentlane.show_agent"
    bl_label = "Toggle the agent view"

    def execute(self, context):
        ag = bpy.data.scenes.get(AGENT_SCENE)
        if ag is None:
            self.report({"WARNING"}, "no agent scene yet (blagent scene lane agent)")
            return {"CANCELLED"}
        sp = context.space_data
        if sp.type != "VIEW_3D":
            return {"CANCELLED"}
        if getattr(context.window, "scene", None) == ag:
            back = context.scene.get("agentlane_owner_scene")
            target = bpy.data.scenes.get(back) if back else None
            if target is None:
                return {"CANCELLED"}
            context.window.scene = target
        else:
            ag["agentlane_owner_scene"] = context.window.scene.name
            context.window.scene = ag
        return {"FINISHED"}


class AGENTLANE_PT_panel(bpy.types.Panel):
    bl_label = "Agent lane"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Agent"

    def draw(self, context):
        col = self.layout.column(align=True)
        h = _hold()
        if h:
            col.label(text="HELD  " + str(h.get("since") or ""), icon="PAUSE")
            col.operator("agentlane.release", text="Release the agent", icon="PLAY")
        else:
            col.label(text="agent may write between your inputs", icon="INFO")
            col.operator("agentlane.hold", text="Hold the agent", icon="PAUSE")
        col.separator()
        ag = bpy.data.scenes.get(AGENT_SCENE)
        row = col.row()
        row.enabled = ag is not None
        row.operator("agentlane.show_agent", text="Show the agent view" if context.window.scene != ag else "Back to my scene", icon="SCENE_DATA")
        col.separator()
        col.label(text="last agent turns")
        rows = _tail(5)
        if not rows:
            col.label(text="none yet")
        for r in rows:
            t = r.get("turn") or {}
            what = (r.get("label") or "?")[:28]
            flag = "ROLLBACK" if t.get("rolled_back") else (r.get("status") or "?")
            col.label(text="%s  %s  %ss" % (what, flag, r.get("duration", "?")))


_timer = {"on": False}


def _refresh():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()
    return 1.0


classes = (AGENTLANE_OT_hold, AGENTLANE_OT_release, AGENTLANE_OT_show_agent, AGENTLANE_PT_panel)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.timers.is_registered(_refresh):
        bpy.app.timers.register(_refresh, first_interval=1.0, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_refresh):
        bpy.app.timers.unregister(_refresh)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
