"""Pure: digest diff and gesture commit. No bpy import."""
NAV = ("VIEW3D_OT_rotate", "VIEW3D_OT_move", "VIEW3D_OT_zoom", "VIEW3D_OT_dolly",
       "VIEW3D_OT_view", "BLAGENT_OT_")

def diff(old, new):
    """old/new: {uid: {"name","m","sel","data"}} -> list of changes."""
    out = [{"k": "added", "uid": u, "name": new[u]["name"]} for u in new.keys() - old.keys()]
    out += [{"k": "removed", "uid": u, "name": old[u]["name"]} for u in old.keys() - new.keys()]
    for u in old.keys() & new.keys():
        a, b = old[u], new[u]
        for field, kind in (("name", "renamed"), ("m", "moved"), ("sel", "selected"), ("data", "data")):
            if a[field] != b[field]:
                out.append({"k": kind, "uid": u, "name": b["name"], "from": a[field], "to": b[field]})
    return out

def locked(modals, mode):
    """True while the agent must not write."""
    return mode != "OBJECT" or any(not m.startswith(NAV) for m in modals)

class Gesture:
    """A commit = changes exist, nothing modal, quiet for `quiet` seconds."""
    def __init__(self, quiet=0.1):
        self.quiet, self.base, self.last, self.cur, self.cause = quiet, None, 0.0, None, None

    def tick(self, t, digest, modals=(), op=None, cause=None):
        if self.base is None:
            self.base = self.cur = digest
            self.op = op
            return None
        if digest != self.cur:
            self.cur, self.last = digest, t
        self.cause = cause or self.cause
        if locked(modals, "OBJECT") or t - self.last < self.quiet:
            return None
        changes = diff(self.base, self.cur)
        new_op = op if op != self.op else None
        by, self.cause, self.base, self.op = self.cause or "hand", None, self.cur, op
        if not changes:
            return None
        return {"type": "commit", "t": round(t, 3), "by": by,
                "op": new_op[1] if new_op else None, "changes": changes}
