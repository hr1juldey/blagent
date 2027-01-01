from blagent.scene.events import Gesture, locked

def d(x): return {1: {"name": "drum", "m": (x,), "sel": True, "data": "drum"}}

def test_drag_is_one_commit_after_release():
    g = Gesture(); g.tick(0, d(0))
    assert g.tick(.1, d(.1), modals=["TRANSFORM_OT_translate"]) is None
    assert g.tick(.5, d(.2), modals=["TRANSFORM_OT_translate"]) is None
    ev = g.tick(.7, d(.2), op=(7, "TRANSFORM_OT_translate"))
    assert ev["by"] == "hand" and ev["op"] == "TRANSFORM_OT_translate"
    assert ev["changes"][0]["from"] == (0,) and ev["changes"][0]["to"] == (.2,)
    assert g.tick(.9, d(.2)) is None

def test_orbit_does_not_lock_but_edit_mode_does():
    assert not locked(["VIEW3D_OT_rotate"], "OBJECT")
    assert locked([], "EDIT_MESH") and locked(["TRANSFORM_OT_rotate"], "OBJECT")
