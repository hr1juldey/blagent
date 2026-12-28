"""Camera and geometry together, on an invented room folder in the harness's own file formats."""
import json

import numpy as np
import pytest

from blagent.smith import geosolve as G

TRUE = [dict(id='a', asset='mass', at=[0, 0, 0], params=dict(w=6, d=4, h=3)),
        dict(id='b', asset='mass', at=[6, -1, 0], params=dict(w=3, d=5, h=2.2)),
        dict(id='r', asset='roof_slab', at=[0, 0, 3.0], yaw=0, params=dict(length=6.4, span=4.6, rise=2))]


def look(centre, at=(2, 0, 1.5), f=1100.0):
    fwd = np.subtract(at, centre) / np.linalg.norm(np.subtract(at, centre))
    right = np.cross(fwd, [0, 0, 1]) / np.linalg.norm(np.cross(fwd, [0, 0, 1]))
    return dict(f=f, pp=[640, 360], axes=np.array([right, np.cross(fwd, right), fwd]).T.tolist(), centre=list(centre), height=centre[2])


def folder(tmp_path, camera_error=False, error=0.3):
    cams = dict(f1=look((14, -13, 8)), f2=look((-11, -10, 6)))
    for frame, cam in cams.items():
        floor, heights, gables = {}, {}, {}
        for p in TRUE:
            for group, kind in ((floor, 'foot'), (heights, 'top')):
                for e in G.KINDS[kind]:
                    group[f'{p["id"]}_{e}'] = dict(px=G.camera(cam).project(G.points(p, G.dims_of(p), e)[0]).round(2).tolist())
        (tmp_path / f'measurements_{frame}.json').write_text(json.dumps(dict(frame=frame, floor=floor, heights=heights, gables=gables, px_tol=1.0)))
    parts = json.loads(json.dumps(TRUE))
    rng = np.random.default_rng(3)
    for p in parts:
        v = np.array(G.dims_of(p), float)
        v[[0, 1, 3, 4, 5]] += rng.uniform(-error, error, 5)
        G.write_dims(p, v)
    if camera_error:                       # the grid solve was a little off
        cams['f1']['square'] = 1.001
        c = cams['f2']
        c.update(f=c['f'] * 1.02, centre=(np.array(c['centre']) + [0.2, -0.15, 0.1]).tolist())
    (tmp_path / 'model_parts.json').write_text(json.dumps(dict(version=1, parts=parts)))
    (tmp_path / 'cameras.json').write_text(json.dumps(cams))
    bindings = [dict(frame=f, feature=f'{p["id"]}_{e}', mass=p['id'], kind=k, element=e)
                for f in cams for p in TRUE for k in ('foot', 'top') for e in G.KINDS[k]]
    (tmp_path / 'bindings.json').write_text(json.dumps(bindings))
    return parts


def worst(tmp_path):
    got = json.loads((tmp_path / 'model_parts.json').read_text())['parts']
    return max(float(np.abs(np.subtract(G.dims_of(a), G.dims_of(b))).max()) for a, b in zip(got, TRUE))


def test_apply_reaches_the_true_sizes_and_keeps_a_way_back(tmp_path):
    folder(tmp_path)
    assert worst(tmp_path) > 0.15
    message, ok = G.apply(tmp_path)
    assert ok and worst(tmp_path) < 0.03, message
    assert (tmp_path / 'model_parts.json.v1').exists()
    assert not G.apply(tmp_path)[1]                                   # nothing left to do: the loop ends


def test_a_slightly_wrong_camera_is_solved_with_the_geometry(tmp_path):
    folder(tmp_path, camera_error=True)
    doc, cams, reads, bindings = G.load(tmp_path)
    obs, _ = G.observations(doc['parts'], cams, reads, bindings)
    held, free = G.solve(doc['parts'], cams, obs), G.solve(doc['parts'], cams, obs, free_cameras=True)
    err = lambda s: max(float(np.abs(s['dims'][p['id']] - G.dims_of(p)).max()) for p in TRUE)
    assert err(free) < 0.05 < err(held), (err(free), err(held))
    assert G.apply(tmp_path, free_cameras=True)[1] and worst(tmp_path) < 0.05


def test_a_number_no_reading_shows_is_left_alone(tmp_path):
    folder(tmp_path)
    doc, cams, reads, bindings = G.load(tmp_path)
    one = [b for b in bindings if b['frame'] == 'f1' and b['mass'] == 'a' and b['element'] in ('v0', 'v4')]
    obs, _ = G.observations(doc['parts'], cams, reads, one)
    sol = G.solve(doc['parts'], cams, obs)
    depth = G.DIMS.index('d')
    assert not sol['seen']['a'][depth] and sol['dims']['a'][depth] == pytest.approx(G.dims_of(doc['parts'][0])[depth])


def test_bind_finds_each_readings_mass(tmp_path):
    folder(tmp_path, error=0.05)
    doc, cams, reads, _ = G.load(tmp_path)
    got = G.bind(doc['parts'], cams, reads)
    right = sum(b['feature'].startswith(b['mass'] + '_') for b in got)
    assert len(got) == len(reads) and right >= 0.9 * len(got), (right, len(got))
