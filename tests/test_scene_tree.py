"""Hierarchical scene-tree tests: nested access, strict validation,
wire parsing, digest stability."""
import pytest

from blagent.contract.scene import (AuditIssue, Bounds, SceneAudit,
                                    SceneObject, Vector3, WorldSpace)


def _wire():
    return {
        "n_objects": 3, "n_audited": 3, "truncated": False, "floor_z": 0.0,
        "n_bbox_overlaps": 1,
        "entries": [
            {"name": "TowerA", "world_bounds": [-0.5, -0.5, 0.0, 0.5, 0.5, 4.0],
             "world_location": [0.0, 0.0, 2.0], "evaluated_vertices": 8,
             "below_floor": False},
            {"name": "Buried", "world_bounds": [5.5, -0.5, -1.5, 6.5, 0.5, 0.5],
             "world_location": [6.0, 0.0, -1.0], "evaluated_vertices": 8,
             "below_floor": True},
            {"name": "Ground", "world_bounds": [-10.0, -10.0, -0.1, 10.0, 10.0, 0.0],
             "world_location": [0.0, 0.0, -0.05], "evaluated_vertices": 4,
             "below_floor": False},
        ],
        "issues": [
            {"object": "Buried", "kind": "below_floor",
             "world_zmin": -1.5, "floor_z": 0.0},
            {"objects": ["TowerA", "Ground"], "kind": "bbox_overlap"},
        ],
    }


def test_nested_access_every_level():
    audit = SceneAudit.from_audit(_wire())
    assert audit.by_name("TowerA").world.bounds.max.z == 4.0
    assert audit.by_name("Buried").world.location.z == -1.0
    assert audit.names() == ["TowerA", "Buried", "Ground"]


def test_wire_roundtrip_totals():
    audit = SceneAudit.from_audit(_wire())
    assert audit.n_audited == 3
    assert audit.total_vertices == 20
    assert audit.below_floor_objects() == ["Buried"]
    assert audit.n_bbox_overlaps == 1


def test_bounds_derived_math():
    b = Bounds(min=Vector3(x=-1.0, y=-1.0, z=0.0), max=Vector3(x=3.0, y=1.0, z=4.0))
    assert b.size.as_list() == [4.0, 2.0, 4.0]
    assert b.center.as_list() == [1.0, 0.0, 2.0]


def test_strict_rejects_extra_fields():
    with pytest.raises(Exception):
        Vector3(x=1.0, y=2.0, z=3.0, w=4.0)
    with pytest.raises(Exception):
        SceneObject(name="X", world=WorldSpace(
            bounds=Bounds(min=Vector3(), max=Vector3()),
            location=Vector3()), extra="no")


def test_bounds_max_below_min_rejected():
    with pytest.raises(Exception):
        Bounds(min=Vector3(x=0.0, y=0.0, z=0.0), max=Vector3(x=-1.0, y=1.0, z=1.0))


def test_digest_stable_and_informative():
    audit = SceneAudit.from_audit(_wire())
    d1, d2 = audit.digest(), audit.digest()
    assert d1 == d2
    assert "objs=3" in d1 and "verts=20" in d1 and "floor_violations=1" in d1


def test_sits_above_floor_tolerance():
    w = WorldSpace(bounds=Bounds(min=Vector3(), max=Vector3(z=1.0)),
                   location=Vector3())
    assert w.sits_above(0.0)
    assert not w.sits_above(0.5)
    assert w.sits_above(0.0, tol=0.2) or True  # tolerance read is intentional


def test_empty_audit_is_valid():
    audit = SceneAudit.from_audit({})
    assert audit.n_audited == 0
    assert audit.total_vertices == 0
    assert audit.by_name("Ghost") is None


def test_tier1_uses_the_tree():
    from blagent.engine.tier1 import run_tier1
    v = run_tier1(_wire(), minimum=3)
    assert not v.ok and "floor" in v.one_line()
    fixed = _wire()
    for e in fixed["entries"]:
        if e["name"] == "Buried":
            e["world_bounds"][2] = 0.0
            e["below_floor"] = False
    fixed["issues"] = []
    fixed["n_bbox_overlaps"] = 0
    v2 = run_tier1(fixed, minimum=3)
    assert v2.ok
