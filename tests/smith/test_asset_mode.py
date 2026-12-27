"""Asset mode on synthetic ground truth: a camera recovered from a drawn floor grid, metres recovered from pixels,
every library asset inside its envelope. No video frame and no model is needed."""
import json
import pathlib

import cv2
import numpy as np
import pytest

from blagent.smith import assemble, gridcam, massing

VIEWPORT = [0, 45, 1583, 1010]


def truth(f=900.0, yaw=38.0, pitch=4.0, height=5.0, pp=(791.0, 527.0)):
    y, p = np.radians(yaw), np.radians(pitch)
    forward = np.array([np.sin(y) * np.cos(p), np.cos(y) * np.cos(p), -np.sin(p)])
    right = np.array([np.cos(y), -np.sin(y), 0.0])
    down = np.cross(forward, right)
    world_to_cam = np.array([right, down, forward])
    return gridcam.GridCam(f, pp, world_to_cam.T, height)       # R rows are the world axes in camera coordinates


def grid_image(cam, cells=40):
    im = np.full((1080, 1920, 3), 45, np.uint8)
    for k in range(-cells, cells + 1):
        for a, b in (((k, -cells), (k, cells)), ((-cells, k), (cells, k))):
            pts = [np.array([*(np.array(a) + (np.array(b) - a) * t), 0.0]) for t in np.linspace(0, 1, 400)]
            for p, q in zip(pts, pts[1:]):
                if all((cam.R.T @ (v - cam.C))[2] > 1.0 for v in (p, q)):
                    u, w = cam.project(p), cam.project(q)
                    if max(np.abs(u).max(), np.abs(w).max()) < 1e4:
                        cv2.line(im, u.round().astype(int), w.round().astype(int), (110, 110, 110), 1, cv2.LINE_AA)
    x0, y0, x1, y1 = VIEWPORT
    out = np.full_like(im, 45)
    out[y0:y1, x0:x1] = im[y0:y1, x0:x1]
    return out


@pytest.mark.parametrize('f,yaw,pitch,height', [(771, 40, 3, 5.4), (1100, 25, 9, 5.8), (900, 52, 14, 7.0)])
def test_camera_from_grid(f, yaw, pitch, height):
    want = truth(f, yaw, pitch, height)
    got, report = gridcam.solve(grid_image(want), VIEWPORT)
    assert abs(got.f / f - 1) < 0.04
    assert abs(got.height / height - 1) < 0.05
    assert abs(report['square'] - 1) < 0.02


def test_metres_from_pixels():
    cam = truth()
    px = lambda *p: cam.project(p).tolist()
    claims = [{'id': 'a', 'near': px(3, 9, 0), 'x': px(8, 9, 0), 'y': px(3, 13, 0), 'top': px(3, 9, 3)},
              {'id': 'b', 'near': px(9, 8, 0), 'like': 'a'},
              {'id': 'roof', 'kind': 'roof', 'on': 'a', 'ridge': 'x', 'apex': px(3, 11, 5), 'eave': px(3, 8.5, 3),
               'far': px(8, 11, 5)}]
    parts, refused = massing.solve(cam, claims)
    assert refused == {}
    by = {p['id']: p for p in parts}
    assert np.allclose(by['a']['at'], [5.5, 11, 0], atol=1e-6)
    assert np.allclose([by['a']['params'][k] for k in 'wdh'], [5, 4, 3], atol=1e-6)
    assert np.allclose([by['b']['params'][k] for k in 'wdh'], [5, 4, 3], atol=1e-6)
    assert np.allclose([by['roof']['params'][k] for k in ('length', 'span', 'rise')], [5, 5, 2], atol=1e-6)


def test_wrong_edge_and_missing_reference_are_refused_with_a_reason():
    cam = truth()
    px = lambda *p: cam.project(p).tolist()
    parts, refused = massing.solve(cam, [
        {'id': 'a', 'near': px(3, 9, 0), 'x': px(8, 11, 0), 'y': px(3, 13, 0), 'h': 2},
        {'id': 'b', 'near': px(9, 8, 0), 'like': 'a'}])
    assert parts == [] and 'x axis' in refused['a'] and "'a'" in refused['b']


def test_assets_stay_inside_their_envelope_and_swap_keeps_it():
    roof = dict(id='r', asset='roof_slab', at=[0, 0, 0], yaw=0, params=dict(length=6.0, span=5.0, rise=3.0))
    stair = dict(id='s', asset='stair', at=[0, 10, 0], yaw=0, params=dict(run=2.0, width=1.5, rise=1.4, steps=6))
    sizes = []
    for detail in (None, {'roof_slab': 'roof_shingled'}):
        scene = assemble.build([roof, stair], detail)
        deps = assemble.bpy.context.evaluated_depsgraph_get()
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for inst in deps.object_instances:                      # instances too: shingles and treads
            if inst.object.type != 'MESH' or (inst.parent or inst.object).original.name != 'r':
                continue
            for corner in inst.object.bound_box:
                v = np.array(inst.matrix_world @ assemble.Matrix.Translation(corner).translation)
                lo, hi = np.minimum(lo, v), np.maximum(hi, v)
        sizes.append(hi - lo)
        assert scene.objects['s']
    for size in sizes:
        assert np.all(size <= [6.0 + 0.4, 5.0 + 0.4, 3.0 + 0.4]) and np.all(size >= [5.5, 4.8, 2.9])


def test_the_house_claims_parse_in_dependency_order():
    claims = json.loads((pathlib.Path(__file__).parent / 'fixtures' / 'timber_house_claims.json').read_text())
    seen = set()
    for c in claims:
        refs = [c.get(k) for k in ('on', 'like', 'footprint', 'to')]
        assert all(r in seen for r in refs if r and r != 'floor'), c['id']
        seen.add(c['id'])
