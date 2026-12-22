"""Identity tests run through the live bridge (bmesh lives inside Blender).
The host-side tests only verify the diff logic, which is pure Python."""
from blagent.eye.identity import diff


def test_diff_marks_moved_same_new_gone():
    prev = [{"name": "a", "id": "x", "pos": [0,0,0]}, {"name": "b", "id": "y", "pos": [0,0,0]}]
    now  = [{"name": "a", "id": "x", "pos": [1,0,0]}, {"name": "c", "id": "z"}]
    kinds = [d["kind"] for d in diff(prev, now)]
    assert "moved" in kinds and "new" in kinds and "gone" in kinds


def test_diff_same_position_is_not_moved():
    prev = [{"name": "a", "id": "x", "pos": [0,0,0]}]
    now  = [{"name": "a", "id": "x", "pos": [0,0,0]}]
    assert diff(prev, now)[0]["kind"] == "same"
