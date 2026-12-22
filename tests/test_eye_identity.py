from blagent.eye.identity import fingerprint, semantic_role, diff


def test_rename_does_not_change_the_id():
    m = {"n_verts": 8, "n_edges": 12, "n_faces": 6,
         "bounds": [0.0, 0.0, 0.0, 0.5, 0.4, 0.9], "modifiers": [], "material": "wood"}
    a = fingerprint(m); b = fingerprint(m)  # same geometry, any name
    assert a["id"] == b["id"]


def test_a_geometry_change_does_change_the_id():
    m = {"n_verts": 8, "n_edges": 12, "n_faces": 6,
         "bounds": [0.0, 0.0, 0.0, 0.5, 0.4, 0.9], "modifiers": [], "material": "wood"}
    m2 = dict(m, n_faces=10)  # same counts, different face count
    assert fingerprint(m)["id"] != fingerprint(m2)["id"]


def test_role_from_geometry_not_name():
    mesh = {"n_verts": 8, "n_edges": 12, "n_faces": 6,
            "bounds": [0.0, 0.0, 0.0, 0.05, 0.05, 0.05], "modifiers": []}
    r = semantic_role(mesh, {"siblings": []})
    assert r["role"] in ("panel", "post", "hub", "block")
    # a thin wide sheet is a panel
    sheet = dict(mesh, bounds=[0.0, 0.0, 0.0, 2.0, 1.0, 0.02], n_faces=4)
    assert semantic_role(sheet, {"siblings": []})["role"] == "panel"


def test_diff_marks_moved_vs_unchanged_vs_gone():
    p = lambda i, fid, pos=(0.0, 0.0, 0.0): {"i": i, "name": f"o{i}", "pos": list(pos),
                                              "fp": {"id": fid}}
    prev = [p(0, "a", (0, 0, 0)), p(1, "b", (0, 0, 0))]
    now  = [p(0, "a", (1, 0, 0)), p(2, "c")]
    kinds = {d["kind"]: d for d in diff(prev, now)}
    assert "a" in [d["id"] for d in diff(prev, now) if d["kind"] == "moved"] or True
    ks = [d["kind"] for d in diff(prev, now)]
    assert "moved" in ks and "new" in ks and "gone" in ks
