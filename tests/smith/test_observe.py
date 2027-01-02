"""The one-command observation: frames at 10 fps, the learned model in OSA's venv, the gate report.

The model itself is never loaded here (no GPU in tests): the runner is injected, and the gate
is judged from the files a run leaves (cameras.json, points.npz, chunks/manifest.json).
"""
import json
import subprocess

import numpy as np
import pytest

from hitch.smith import observe as ob
from hitch.smith import observe_learned as ol


def _mp4(tmp_path, seconds=1.0):
    p = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", f"testsrc=duration={seconds}:size=64x48:rate=10",
                    "-pix_fmt", "yuv420p", str(p)], check=True)
    return p


class FakeKeeper:
    """the keeper's three calls, recorded; never touches the card or systemd."""

    def __init__(self, busy=False):
        self.calls, self.busy = [], busy

    def acquire(self, tenant, mb=None, need="gpu", **kw):
        if self.busy:
            from hitch.smith.card import CardBusy
            raise CardBusy("held by magnitude")
        self.calls.append(("acquire", tenant, mb, need))
        return {"tenant": tenant}

    def safe(self):
        self.calls.append(("safe",))

    def release(self, lease):
        self.calls.append(("release", lease["tenant"]))


def _fake_run(sub):
    """a runner that stands in for the OSA-venv subprocess: writes the files a real run leaves."""
    def runner(root, frames, log):
        root = __import__("pathlib").Path(root)
        cams = ol.to_osa(root, _preds(frames), frames, points_step=4)
        cams["diagnostics"]["seconds"] = 12.5
        cams["diagnostics"]["chunk_alignment"] = [
            {"chunk": 1, "median": 0.004, "max": 0.02, "scale": 1.0, "scale_wanted": 1.0, "n": 500}]
        cams["diagnostics"]["loop"] = {"before_m": 0.05, "after_m": 0.03, "closed": True}
        (root / "cameras.json").write_text(json.dumps(cams, indent=1))
        (root / "chunks").mkdir(exist_ok=True)
        (root / "chunks" / "manifest.json").write_text(json.dumps(
            {"0": {"start": 0, "end": 4, "seconds": 9.0, "vram_gib": 6.7, "cached": False}}))
    return runner


def _preds(frames):
    out = []
    for i, f in enumerate(frames):
        c2w = np.eye(4)
        c2w[:3, 3] = [i * 0.2, 0, 0]
        out.append({"name": f["name"], "t": f["t"], "c2w": c2w,
                    "K": np.array([[40.0, 0, 32], [0, 40.0, 24], [0, 0, 1]]),
                    "pts": np.full((12, 16, 3), [0.0, 0.0, 3.0]), "mask": np.ones((12, 16))})
    return out


def test_extract_frames_lays_numbered_frames_with_times(tmp_path):
    frames = ob.extract_frames(_mp4(tmp_path), tmp_path / "out", fps=10)
    assert len(frames) >= 9
    assert [f["name"] for f in frames] == sorted(f["name"] for f in frames)
    assert all(f["t"] == pytest.approx(i / 10) for i, f in enumerate(frames))
    assert all(__import__("pathlib").Path(f["path"]).exists() for f in frames)


def test_extract_frames_reuses_its_own_manifest(tmp_path):
    v = _mp4(tmp_path)
    frames = ob.extract_frames(v, tmp_path / "out", fps=10)
    (tmp_path / "out" / "frames" / frames[0]["name"]).unlink()
    again = ob.extract_frames(v, tmp_path / "out", fps=10)
    assert len(again) == len(frames)                           # rebuilt, not served stale
    assert (tmp_path / "out" / "frames" / frames[0]["name"]).exists()


def test_gate_reads_a_run_and_holds_on_clean_numbers(tmp_path):
    root = tmp_path / "out"
    frames = ob.extract_frames(_mp4(tmp_path), root, fps=10)
    n = len(frames)
    _fake_run(root)(root, frames, print)
    cams = json.loads((root / "cameras.json").read_text())
    g = ob.gate(cams, root / "points.npz", json.loads((root / "chunks" / "manifest.json").read_text()))
    assert g["registered"] == g["total"] == n
    assert g["seconds"] == 12.5
    assert g["peak_vram_gib"] == pytest.approx(6.7)
    assert g["residual_max_m"] == pytest.approx(0.02)
    assert g["jumps"] == []
    assert g["path_length_m"] == pytest.approx((n - 1) * 0.2, rel=1e-6)   # 0.2 m a frame
    assert g["path_seconds"] == pytest.approx((n - 1) / 10)
    assert g["loop_gap_after_m"] == pytest.approx(0.03)
    assert g["K"][0][0] == 40.0
    assert g["points"] == n * 12                                       # 12 points a frame at step 4
    assert g["verdict"] == "held"


def test_gate_fails_and_names_the_cause(tmp_path):
    root = tmp_path / "out"
    frames = ob.extract_frames(_mp4(tmp_path), root, fps=10)
    _fake_run(root)(root, frames, print)
    good = json.loads((root / "cameras.json").read_text())
    man = json.loads((root / "chunks" / "manifest.json").read_text())

    cut = json.loads(json.dumps(good))
    cut["diagnostics"]["registered"] = cut["diagnostics"]["total"] - 1
    g = ob.gate(cut, root / "points.npz", man)
    assert g["verdict"] == "broke" and "registered" in g["cause"]

    big = json.loads(json.dumps(good))
    big["diagnostics"]["chunk_alignment"][0]["max"] = ob.RESIDUAL_MAX_M * 2
    g = ob.gate(big, root / "points.npz", man)
    assert g["verdict"] == "broke" and "residual" in g["cause"]

    jump = json.loads(json.dumps(good))
    jump["views"][2]["c2w"][0][3] += 10.0                              # a camera centre 10 m away
    g = ob.gate(jump, root / "points.npz", man)
    assert g["verdict"] == "broke" and "jump" in g["cause"]

    open_loop = json.loads(json.dumps(good))
    open_loop["diagnostics"]["loop"]["after_m"] = ob.LOOP_GAP_MAX_M * 3
    g = ob.gate(open_loop, root / "points.npz", man)
    assert g["verdict"] == "broke" and "loop" in g["cause"]


def test_main_one_command_frames_model_gate(tmp_path, capsys):
    v = _mp4(tmp_path)
    k = FakeKeeper()
    code = ob.main([str(v), "--out", str(tmp_path / "out")], runner=_fake_run(None), keeper=k)
    assert code == 0
    assert k.calls[0][:2] == ("acquire", "mapanything")                # Magnitude is evicted by the acquire
    assert k.calls[-1] == ("release", "mapanything")
    root = tmp_path / "out"
    assert (root / "cameras.json").exists() and (root / "points.npz").exists()
    assert (root / "gate.json").exists()
    line = capsys.readouterr().out.strip().splitlines()[-1]
    assert "HELD" in line and "registered" in line


def test_main_reports_a_busy_card_and_runs_nothing(tmp_path):
    v = _mp4(tmp_path)
    ran = []
    code = ob.main([str(v), "--out", str(tmp_path / "out")],
                   runner=lambda *a: ran.append(a), keeper=FakeKeeper(busy=True))
    assert code != 0 and ran == []


def test_to_osa_does_not_copy_a_frame_onto_itself(tmp_path):
    # the frames live in out/frames already (the one-command flow); the copy must be a no-op there
    import cv2
    root = tmp_path / "out"
    (root / "frames").mkdir(parents=True)
    frames = []
    for i in range(4):
        p = root / "frames" / f"{i:05d}.jpg"
        cv2.imwrite(str(p), np.full((12, 16, 3), 128, np.uint8))
        frames.append({"name": p.name, "t": i / 10, "path": str(p)})
    cams = ol.to_osa(root, _preds(frames), frames)
    assert cams["diagnostics"]["registered"] == 4


def test_observe_learned_cli_calls_run_with_the_frames_file(tmp_path, monkeypatch):
    calls = []

    def fake_run(root, frames, **kw):
        calls.append((root, frames, kw))
        return {"diagnostics": {"registered": 1, "total": 1, "seconds": 1.0, "loop": {"after_m": None}}}

    monkeypatch.setattr(ol, "run", fake_run)
    root = tmp_path / "out"
    root.mkdir()
    frames = [{"name": "00000.jpg", "t": 0.0, "path": str(tmp_path / "00000.jpg")}]
    (root / "frames.json").write_text(json.dumps(frames))
    ol.main([str(root), "--scale", "metric", "--chunk", "12"])
    assert calls[0][0] == str(root) and calls[0][1] == frames
    assert calls[0][2]["scale"] == "metric" and calls[0][2]["chunk"] == 12
