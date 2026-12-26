import os
import numpy as np
import cv2
import silhouette
from place import SKIN


class Cam:
    w, h, f, vx, vy, z = 675, 899, 850.0, 325.0, 390.0, 1.35

    def pixel(s, p):
        x, y, z = p
        return (s.vx + x * s.f / y, s.vy - (z - s.z) * s.f / y)


def picture(x_floor, x_ceil):
    im = np.full((899, 675), 0.5, np.float32)
    for x, z in ((x_floor, 0.0), (x_ceil, 2.77)):
        a, b = (tuple(int(round(v)) for v in Cam().pixel((x, y, z))) for y in (1.2, 4.25))
        cv2.line(im, a, b, 0.1, 2)
    return im


def test_displaced_wall_is_moved_back():
    r = silhouette.wall(Cam(), picture(-1.0, -1.0), -0.82, 2.77, 4.25)
    assert r['verdict'] == 'move' and abs(r['x'] + 1.0) < 0.02, r


def test_right_place_is_ok():
    assert silhouette.wall(Cam(), picture(-0.82, -0.82), -0.82, 2.77, 4.25)['verdict'] == 'ok'


def test_two_lines_that_disagree_ask():
    r = silhouette.wall(Cam(), picture(-1.05, -0.62), -0.82, 2.77, 4.25)
    assert r['verdict'] == 'ask' and r['conf'] < 0.5, r


def test_no_lines_no_opinion():
    r = silhouette.wall(Cam(), np.full((899, 675), 0.5, np.float32), -0.82, 2.77, 4.25)
    assert r['verdict'] == 'ok' and r['conf'] == 0.0
