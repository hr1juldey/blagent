"""The learned observation: stitching chunks by their shared frames, and OSA's files."""
import json
import numpy as np
import pytest

from hitch.smith import observe_learned as ol


def _rot(axis, deg):
    a = np.asarray(axis, float); a /= np.linalg.norm(a)
    th = np.radians(deg); k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(th) * k + (1 - np.cos(th)) * k @ k


def test_umeyama_recovers_rotation_translation_and_scale():
    rng = np.random.default_rng(0)
    src = rng.normal(size=(8, 3)) * 3
    R, s = _rot([0.3, 0.7, 0.2], 35), 1.7
    t = np.array([4.0, -2.0, 0.5])
    r, tt, sc = ol._umeyama(src, s * src @ R.T + t)
    assert sc == pytest.approx(s, rel=1e-6)
    assert np.allclose(tt, t, atol=1e-6)
    assert np.allclose(r, R, atol=1e-6)


def test_stitch_puts_every_chunk_in_the_frame_of_the_first():
    # chunk 0: four poses; chunk 1: two overlap poses in ITS frame plus one new pose
    c2w0 = np.tile(np.eye(4), (4, 1, 1)); c2w0[:, :3, 3] = [[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0]]
    c2w1 = np.tile(np.eye(4), (3, 1, 1)); c2w1[:, :3, 3] = [[0, 0, 0], [2, 0, 0], [4, 0, 0]]   # x2 scale, same rotation
    chunks = [[{"name": f"a{i}", "c2w": m.copy()} for i, m in enumerate(c2w0)],
              [{"name": f"b{i}", "c2w": m.copy()} for i, m in enumerate(c2w1)]]
    out, report = ol.stitch(chunks, overlap=2, scale="umeyama", by="centres")
    assert report[0]["scale"] == pytest.approx(0.5, rel=1e-6)
    assert len(out) == 5 and report[0]["overlap"] == 2
    assert np.allclose([v["c2w"][:3, 3] for v in out[4:]], [[4, 0, 0]])
    assert report[0]["max"] < 1e-9


def test_stitch_metric_mode_trusts_the_model_scale_and_reports_the_wanted_one():
    c2w0 = np.tile(np.eye(4), (4, 1, 1)); c2w0[:, :3, 3] = [[0, 0, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0]]
    c2w1 = np.tile(np.eye(4), (3, 1, 1)); c2w1[:, :3, 3] = [[0, 0, 0], [2, 0, 0], [4, 0, 0]]
    chunks = [[{"name": f"a{i}", "c2w": m.copy()} for i, m in enumerate(c2w0)],
              [{"name": f"b{i}", "c2w": m.copy()} for i, m in enumerate(c2w1)]]
    out, report = ol.stitch(chunks, overlap=2, scale="metric", by="centres")   # metric: rotation and translation only
    assert report[0]["scale"] == 1.0 and report[0]["scale_wanted"] == pytest.approx(0.5, rel=1e-6)
    assert len(out) == 5                                  # the new frame keeps its own metric depth:
    assert np.isclose(np.linalg.norm(out[4]["c2w"][:3, 3] - out[3]["c2w"][:3, 3]), 2.5)   # 2 units in its frame, 1 in the last


def _grid(n=12, m=16):
    g = np.stack(np.meshgrid(np.arange(m), np.arange(n)), -1).reshape(-1, 2)
    return g


def test_align_by_points_recovers_a_similarity_from_shared_frames_and_trims_outliers():
    rng = np.random.default_rng(1)
    g = _grid()
    depth = rng.uniform(2, 6, len(g))
    pts = np.c_[g[:, 0] * 0.01 * depth, g[:, 1] * 0.01 * depth, depth]        # a wall-ish cloud
    R, s, t = _rot([0.2, 0.5, 0.9], 20), 1.3, np.array([1.0, -0.5, 2.0])
    new_pts = s * pts @ R.T + t
    new_pts[5] += 50.0                                                           # one wild outlier
    prev = [{"pts": pts.reshape(12, 16, 3), "mask": np.ones((12, 16))}] * 2
    new = [{"pts": new_pts.reshape(12, 16, 3), "mask": np.ones((12, 16))}] * 2
    r, tt, sc, s_want, rep = ol.align_by_points(prev, new, 2)
    assert s_want == pytest.approx(1 / s, rel=1e-3)            # the new chunk is 1.3x the last: it comes back down
    back = sc * (new_pts @ r.T) + tt
    good = np.ones(len(pts), bool); good[5] = False
    assert np.allclose(back[good], pts[good], atol=1e-3)      # the shared frame lands where the last chunk has it
    assert rep["max"] < 0.05 and 0.6 * 2 * len(g) <= rep["n"] <= 0.85 * 2 * len(g)   # the trimmed share is gone


def _loop_frames(tmp_path, same_view=True):
    """Two frames of a textured view with the model's point grid (a wall at 2 m), the last one moved."""
    import cv2
    rng = np.random.default_rng(2)
    base = rng.uniform(0, 255, (120, 160)).astype(np.uint8)
    base = cv2.GaussianBlur(base, (0, 0), 1.5)
    img1 = base if same_view else cv2.GaussianBlur(rng.uniform(0, 255, (120, 160)).astype(np.uint8), (0, 0), 1.5)
    cv2.imwrite(str(tmp_path / "a.png"), base)
    cv2.imwrite(str(tmp_path / "b.png"), img1)
    hp, wp = 30, 40
    g = np.stack(np.meshgrid(np.arange(wp), np.arange(hp)), -1).reshape(-1, 2).astype(float)
    pts = np.c_[(g[:, 0] - wp / 2) * 0.02, (g[:, 1] - hp / 2) * 0.02, np.full(len(g), 2.0)].reshape(hp, wp, 3)
    R, s, t = _rot([0.1, 0.3, 0.2], 4), 1.02, np.array([0.05, -0.02, 0.0])
    views = [{"name": "a.png", "c2w": np.eye(4), "pts": pts, "mask": np.ones((hp, wp))},
             {"name": "b.png", "c2w": np.eye(4), "pts": s * pts @ R.T + t, "mask": np.ones((hp, wp))}]
    paths = {"a.png": tmp_path / "a.png", "b.png": tmp_path / "b.png"}
    return views, paths, R, s, t


def test_loop_gap_recovers_the_transform_between_the_first_and_last_frame(tmp_path):
    views, paths, R, s, t = _loop_frames(tmp_path)
    loop = ol.loop_gap(views, paths)
    assert loop is not None
    r, tt, sc, gap, n = loop
    assert np.allclose(r, R.T, atol=1e-5) and np.isclose(sc, 1 / s, atol=1e-5)   # last onto first
    assert gap < 1e-6 and n >= 40


def test_loop_gap_says_none_when_the_ends_do_not_share_a_view(tmp_path):
    views, paths, *_ = _loop_frames(tmp_path, same_view=False)
    assert ol.loop_gap(views, paths) is None


def test_close_loop_moves_the_end_and_leaves_the_start(tmp_path):
    views, paths, R, s, t = _loop_frames(tmp_path)
    views[1]["c2w"][:3, 3] = [1.0, 0.0, 0.0]                                  # the path has a length
    r, tt, sc, gap, n = ol.loop_gap(views, paths)
    before = np.array(views[1]["c2w"], float)[:3, 3].copy()
    ol.close_loop(views, 1, r, tt, sc)
    assert np.allclose(np.array(views[0]["c2w"])[:3, 3], [0, 0, 0])          # the start is untouched
    assert np.allclose(np.array(views[1]["c2w"])[:3, 3], sc * (r @ before) + tt)   # the end took the whole correction



def test_smooth_removes_jitter_and_keeps_rotations_orthonormal():
    rng = np.random.default_rng(4)
    views = []
    for i in range(60):
        c2w = np.eye(4)
        c2w[:3, 3] = [0.1 * i, rng.normal(0, 0.02), 0.0]
        c2w[:3, :3] = _rot([0, 0, 1], rng.normal(0, 0.5))
        views.append({"name": f"{i}", "c2w": c2w})
    before = np.std([v["c2w"][1, 3] for v in views])
    out = ol.smooth(views, window=11)
    after = np.std([v["c2w"][1, 3] for v in out[5:-5]])
    assert after < 0.6 * before                                  # SG(11, 2) keeps about 43 percent of white noise
    R = np.array(out[30]["c2w"])[:3, :3]
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-9) and np.isclose(np.linalg.det(R), 1.0)
    assert np.isclose(out[30]["c2w"][0, 3], 3.0, atol=0.01)       # the path itself is kept


def test_to_osa_writes_cameras_and_points(tmp_path):
    import cv2
    frames = []
    for i in range(4):
        p = tmp_path / f"{i:05d}.png"
        cv2.imwrite(str(p), np.full((12, 16, 3), 128, np.uint8))
        frames.append({"name": p.name, "t": i / 10, "path": str(p)})
    preds = []
    for i, f in enumerate(frames):
        c2w = np.eye(4); c2w[:3, 3] = [i * 0.2, 0, 0]
        pts = np.full((12, 16, 3), [0.0, 0.0, 3.0])
        preds.append({"name": f["name"], "t": f["t"], "c2w": c2w, "K": np.array([[20.0, 0, 8], [0, 20.0, 6], [0, 0, 1]]),
                      "pts": pts, "mask": np.ones((12, 16))})
    root = tmp_path / "out"
    cams = ol.to_osa(root, preds, frames, points_step=4)
    on_disk = json.loads((root / "cameras.json").read_text())
    assert on_disk["W"] == 16 and on_disk["H"] == 12 and len(on_disk["views"]) == 4
    assert on_disk["K"][0][2] == 8.0 and on_disk["K"][1][2] == 6.0
    assert np.allclose(np.array(on_disk["views"][2]["c2w"])[:3, 3], [0.4, 0, 0])
    data = np.load(root / "points.npz")
    assert data["xyz"].shape == (4 * 3 * 4, 3) and data["rgb"].shape == (4 * 3 * 4, 3)
    assert cams["diagnostics"]["source"] == "map-anything"
    assert (root / "frames" / "00002.png").exists()


def test_to_osa_refuses_fewer_than_three_poses(tmp_path):
    with pytest.raises(RuntimeError):
        ol.to_osa(tmp_path, [], [])


def _diag(res=0.02, jumps=1, n_steps=2000, loop=None):
    d = {"registered": n_steps + 1, "total": n_steps + 1,
         "trajectory_jumps": [f"{i:05d}.png" for i in range(jumps)],
         "chunk_alignment": [{"chunk": k, "median": res, "max": res * 4, "n": 900} for k in range(1, 4)]}
    if loop is not None:
        d["loop"] = loop
    return d


def test_observation_gates_pass_a_good_run():
    d = _diag(loop={"before_m": 8.0, "after_m": 0.2, "closed": True})
    rows = ol.gates(d)
    assert rows and all(r["ok"] for r in rows)
    kinds = {r["check"] for r in rows}
    assert {"overlap_residual", "jumps", "loop"} <= kinds


def test_observation_gates_fail_a_bad_overlap_a_jumpy_path_and_an_open_loop():
    d = _diag(res=0.9)
    assert any(r["check"] == "overlap_residual" and not r["ok"] for r in ol.gates(d))
    d = _diag(jumps=200)
    assert any(r["check"] == "jumps" and not r["ok"] for r in ol.gates(d))
    d = _diag(loop={"before_m": 8.0, "after_m": 5.0, "closed": True})
    row = [r for r in ol.gates(d) if r["check"] == "loop"][0]
    assert not row["ok"] and row["value"] == pytest.approx(5.0)


def test_observation_gates_mark_a_loop_the_ends_never_closed_as_not_applicable():
    d = _diag(loop={"before_m": None, "after_m": None, "closed": False})
    row = [r for r in ol.gates(d) if r["check"] == "loop"][0]
    assert row["ok"] and row.get("na")
    assert all(r["ok"] for r in ol.gates(_diag()))      # no loop key at all: the same NA row, still ok


def test_observation_gates_read_the_per_frame_residual_report():
    d = {"registered": 100, "total": 100, "trajectory_jumps": [],
         "chunk_alignment": [{"chunk": 1, "residual_m": [0.01] * 8}, {"chunk": 2, "residual_m": [0.9] * 8}]}
    row = [r for r in ol.gates(d) if r["check"] == "overlap_residual"][0]
    assert not row["ok"] and row["chunk"] == 2 and row["value"] == pytest.approx(0.9)
    d = {"registered": 100, "total": 100, "trajectory_jumps": [],
         "chunk_alignment": [{"chunk": 1, "residual_m": [0.01, 0.02, 0.01, 0.9, 0.01, 0.02, 0.01, 0.02]}]}
    row = [r for r in ol.gates(d) if r["check"] == "overlap_residual"][0]
    assert row["ok"] and row["value"] == pytest.approx(0.015)    # a per-frame median: one wild frame does not carry it


def test_chunking_reads_arguments_then_the_environment_then_the_measured_default(monkeypatch):
    monkeypatch.delenv("HITCH_CHUNK", raising=False); monkeypatch.delenv("HITCH_OVERLAP", raising=False)
    assert ol.chunking() == (32, 8)                                   # measured on the room, 2 Jan 2027
    assert ol.chunking(64) == (64, 16) and ol.chunking(64, 12) == (64, 12)
    monkeypatch.setenv("HITCH_CHUNK", "48"); monkeypatch.setenv("HITCH_OVERLAP", "10")
    assert ol.chunking() == (48, 10) and ol.chunking(64) == (64, 10)  # arguments win over the environment
