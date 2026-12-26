"""Q5: triangulated depth noise follows d^2 sigma / (f B), and pure rotation is detected."""
import numpy as np, cv2
f, vx, vy = 850.0, 325.0, 390.0
K = np.array([[f, 0, vx], [0, f, vy], [0, 0, 1.0]])


def depth_sigma(d, B, sig, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    X = np.tile(np.array([[0.2], [0.1], [d]]), n)
    P0, P1 = K @ np.eye(3, 4), K @ np.hstack([np.eye(3), [[-B], [0], [0]]])
    proj = lambda P: (lambda h: h[:2] / h[2])(P @ np.vstack([X, np.ones(n)]))
    a, b = proj(P0) + rng.normal(0, sig, (2, n)), proj(P1) + rng.normal(0, sig, (2, n))
    H = cv2.triangulatePoints(P0, P1, a, b)
    return float((H[2] / H[3]).std())


def test_noise_model():
    for d, B in ((2.5, 0.3), (3.7, 0.3), (3.7, 1.0)):
        got = depth_sigma(d, B, 0.5)
        want = d * d * 0.5 * np.sqrt(2) / (f * B)          # sqrt(2): noise in both views
        print(f'd={d} B={B}: sigma {got * 100:.1f} cm (model {want * 100:.1f})')
        assert abs(got / want - 1) < 0.1


def test_pure_rotation_has_no_parallax():
    rng = np.random.default_rng(1)
    X = rng.uniform([-1, -1, 2], [1, 1, 5], (200, 3)).T
    a = K @ X; a = (a[:2] / a[2]).T
    R, _ = cv2.Rodrigues(np.array([0, 0.05, 0.0]))
    for t, rotation_only in ((np.zeros(3), True), (np.array([-0.3, 0, 0]), False)):
        b = K @ (R @ X + t[:, None]); b = (b[:2] / b[2]).T
        H, _ = cv2.findHomography(a, b)
        res = np.linalg.norm(cv2.perspectiveTransform(a[None], H)[0] - b, axis=1)
        assert (np.median(res) < 1.0) == rotation_only, np.median(res)
