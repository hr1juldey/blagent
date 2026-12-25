import pytest
bpy = pytest.importorskip("bpy")
from blagent.bridge import capture, swap

@pytest.fixture(autouse=True)
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=False)

def test_swap_keeps_transform_modifier_material_and_one_undo(tmp_path):
    o = bpy.data.objects["Cube"]; o.location = (1, 2, 3); o.modifiers.new("b", "BEVEL")
    mat = bpy.data.materials.new("mine"); o.data.materials[0] = mat
    me = bpy.data.meshes.new("v2"); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    me.materials.append(None)
    lib = str(tmp_path / "v2.blend"); bpy.data.libraries.write(lib, {me}, fake_user=True); bpy.data.meshes.remove(me)
    bpy.ops.ed.undo_push(message="before")
    new = swap.load_mesh(lib, "v2"); assert swap.check(o, new) == []
    swap.swap(o, new); bpy.ops.ed.undo_push(message="agent")
    assert len(o.data.vertices) == 3 and tuple(o.location) == (1, 2, 3)
    assert o.modifiers[0].name == "b" and o.data.materials[0] == mat
    bpy.ops.ed.undo(); assert len(bpy.data.objects["Cube"].data.vertices) == 8

def test_check_reports_lost_vertex_group():
    o = bpy.data.objects["Cube"]; o.vertex_groups.new(name="pin").add([0], 1.0, "REPLACE")
    assert swap.check(o, bpy.data.meshes.new("e")) == ["vertex_group:pin"]

def test_uid_survives_undo_and_undo_post_is_not_a_commit():
    fired = []; h = lambda *a: fired.append(1); bpy.app.handlers.undo_post.append(h)
    uid = bpy.data.objects["Cube"].session_uid
    bpy.ops.ed.undo_push(message="a"); bpy.data.objects["Cube"].location.x = 5; bpy.ops.ed.undo_push(message="b")
    assert not fired
    bpy.ops.ed.undo(); assert fired and uid in capture.digest()
    bpy.app.handlers.undo_post.remove(h)

def test_material_kept_when_new_mesh_has_no_slots():
    o = bpy.data.objects["Cube"]; mat = bpy.data.materials.new("mine"); o.data.materials[0] = mat
    swap.swap(o, bpy.data.meshes.new("bare"))
    assert o.data.materials[0] == mat

def test_group_present_on_new_mesh_is_not_reported_lost():
    o = bpy.data.objects["Cube"]; o.vertex_groups.new(name="pin").add([0], 1.0, "REPLACE")
    assert swap.check(o, o.data.copy()) == []
