"""The smith's 'program' step: an agent-written program runs on the footage in its own process and writes an
artifact (a trajectory, depth or masks); Hitch scores the artifact against the truth it has.
Rule from code-vision-model.com: a task-specific measurement, classical operations, scene values in the program."""
import json
import subprocess
import sys
import numpy as np
import pytest
from hitch.smith import programs


def textured_frames(tmp_path, shifts):
    """A camera sliding along a textured wall: frame t is the wall cropped at x = shifts[t]. Known truth."""
    rng = np.random.default_rng(0)
    wall = rng.integers(0, 255, (120, 400 + max(shifts) + 40, 3), np.uint8)
    d = tmp_path / 'footage'
    d.mkdir()
    for i, s in enumerate(shifts):
        import cv2
        cv2.imwrite(str(d / f'{i:05d}.png'), wall[:, 40 + s:40 + s + 200])
    return d


LK_PROGRAM = '''
import sys, glob, numpy as np, cv2
d, out = sys.argv[1], sys.argv[2]
files = sorted(glob.glob(d + '/*.png'))
xs = [0.0]
for a, b in zip(files, files[1:]):
    g, h = (cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2GRAY).astype(np.float32) for f in (a, b))
    (dx, dy), _ = cv2.phaseCorrelate(g, h)
    xs.append(xs[-1] - dx)                      # the camera moved right when the wall moved left
np.save(out, np.array(xs))
'''

WRONG_PROGRAM = 'import sys, numpy as np; np.save(sys.argv[2], np.zeros(5))'


def test_a_right_program_recovers_the_camera_path_and_a_wrong_one_fails(tmp_path):
    shifts = [int(round(6 * i + 3 * np.sin(i / 3))) for i in range(30)]
    d = textured_frames(tmp_path, shifts)
    prog = tmp_path / 'track.py'
    prog.write_text(LK_PROGRAM)
    r = programs.run_program(prog, footage=d, out=tmp_path / 'out', timeout=120)
    assert r['exit_code'] == 0 and r['artifact'] == str(tmp_path / 'out' / 'trajectory.npy')
    pred = np.load(r['artifact'])
    ate = programs.score('trajectory', pred, np.array(shifts, float))
    assert ate < 1.0                                      # pixels, over the whole path
    bad = tmp_path / 'bad.py'
    bad.write_text(WRONG_PROGRAM)
    r2 = programs.run_program(bad, footage=d, out=tmp_path / 'out2', timeout=120)
    assert programs.score('trajectory', np.load(r2['artifact']), np.array(shifts, float)) > 1.0


def test_a_crashing_program_is_reported_not_raised(tmp_path):
    d = textured_frames(tmp_path, [0, 1, 2])
    prog = tmp_path / 'crash.py'
    prog.write_text('import sys; print("boom", file=sys.stderr); raise SystemExit(3)')
    r = programs.run_program(prog, footage=d, out=tmp_path / 'out', timeout=60)
    assert r['exit_code'] == 3 and r['artifact'] is None and 'boom' in r['stderr']


def test_scores_for_depth_and_masks():
    assert programs.score('depth', np.array([1.0, 2.0]), np.array([1.0, 2.0])) == 0.0
    assert abs(programs.score('depth', np.array([1.1]), np.array([1.0])) - 0.1) < 1e-9
    m = np.zeros((4, 4), bool); m[:2] = True
    assert programs.score('masks', m, m) == 1.0
    half = m.copy(); half[2:] = True; half[:2] = False
    assert programs.score('masks', half, m) == 0.0


def test_a_program_step_writes_a_ledger_row(tmp_path):
    d = textured_frames(tmp_path, [0, 2, 4])
    prog = tmp_path / 'p.py'
    prog.write_text(LK_PROGRAM)
    row = programs.step('trajectory', prog, footage=d, out=tmp_path / 'o', truth=np.array([0, 2, 4], float), timeout=60)
    assert row['step'] == 'program' and row['kind'] == 'trajectory' and 'score' in row and row['seconds'] >= 0


def test_trajectory_score_survives_a_similarity_change_of_frame():
    truth = np.stack([np.cos(np.linspace(0, 6, 40)), np.sin(np.linspace(0, 6, 40)), np.full(40, 0.5)], 1)   # planar in x, y
    ang = 0.7
    pred = np.stack([np.cos(ang) * truth[:, 0] - np.sin(ang) * truth[:, 1], np.sin(ang) * truth[:, 0] + np.cos(ang) * truth[:, 1]], 1) * 3.5 + 17
    r = programs.score('trajectory', pred, truth)
    assert r['ate'] < 1e-6 and 0 < r['path_length'] and r['relative'] < 1e-6
    bad = programs.score('trajectory', pred[::-1].copy(), truth)
    assert bad['relative'] > 0.1


def test_self_score_is_high_for_the_true_path_and_low_for_a_wrong_one(tmp_path):
    shifts = [int(round(5 * i)) for i in range(12)]
    d = textured_frames(tmp_path, shifts)
    good = programs.self_score(np.array(shifts, float).reshape(-1, 1), d)
    assert good['explained'] > 0.9 and good['helps'] == 1.0
    bad = programs.self_score(np.zeros((12, 1)), d)
    assert bad['explained'] <= 0.0 and bad['helps'] == 0.0
