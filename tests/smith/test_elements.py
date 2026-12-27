"""The element resolver: claims on the ELEMENTS of a control mesh (face, edge, vertex IDs) -> placements in metres, with no
camera and no solver. The control mesh is boxes with named elements; a face can be cut into sub-faces (the traditional
way the video builds: the box, its faces cut, an asset on each ID)."""
import json, pathlib, time
import numpy as np
import pytest

from blagent.smith import elements as E


def wall():
    return E.ControlMesh([E.Mass('wall', lo=(0, 0, 0), hi=(4, 0.3, 3))])          # 4 m long, 0.3 thick, 3 tall


def test_six_faces_with_centres_normals_and_extents():
    m = wall()
    f = m.face('wall/f2')                                         # the -y face (toward a camera at -y)
    assert np.allclose(f.centre, [2, 0, 1.5]) and np.allclose(f.normal, [0, -1, 0])
    assert abs(f.width - 4) < 1e-9 and abs(f.height - 3) < 1e-9
    assert np.allclose(m.face('wall/f3').normal, [0, 1, 0]) and np.allclose(m.face('wall/f5').normal, [0, 0, 1]) and np.allclose(m.face('wall/f0').normal, [-1, 0, 0])
    assert np.allclose(m.face('wall/f5').centre, [2, 0.15, 3])


def test_a_claim_on_a_face_lands_at_its_u_v_with_an_offset_along_the_normal():
    m = wall()
    p = m.resolve(dict(id='window', on='wall/f2', at=dict(u=0.25, v=0.5), size=dict(w=0.8, h=1.0), offset=0.05))
    assert np.allclose(p.position, [1.0, -0.05, 1.5]) and np.allclose(p.normal, [0, -1, 0]) and np.allclose(p.size, [0.8, 1.0, 0.1])
    assert p.refused is None


def test_a_face_cut_into_sub_faces_and_a_claim_on_one():
    m = wall(); m.cut('wall/f2', 2, 1)
    names = [k for k in m.faces if k.startswith('wall/f2/')]
    assert len(names) == 2
    a = m.face('wall/f2/0,0'); b = m.face('wall/f2/1,0')
    assert np.allclose(a.centre, [1.0, 0, 1.5]) and np.allclose(b.centre, [3.0, 0, 1.5]) and abs(a.width - 2) < 1e-9
    p = m.resolve(dict(id='door', on='wall/f2/1,0', at=dict(u=0.5, v=0.2), size=dict(w=0.9, h=2.0)))
    assert np.allclose(p.position, [3.0, 0, 0.6]) and p.refused is None


def test_edges_and_vertices():
    m = wall()
    e = m.edge('wall/e7'); assert np.allclose(e.mid, [2, 0.3, 3]) and np.allclose(e.direction, [1, 0, 0]) and abs(e.length - 4) < 1e-9
    p = m.resolve(dict(id='post', on='wall/e7', at=dict(t=0.25), size=dict(w=0.2, h=0.2, l=2.0)))
    assert np.allclose(p.position, [1.0, 0.3, 3]) and np.allclose(p.along, [1, 0, 0])
    v = m.vertex('wall/v6'); assert np.allclose(v.position, [4, 0.3, 0])
    p = m.resolve(dict(id='pier', on='wall/v6', size=dict(w=0.5, h=1.2)))
    assert np.allclose(p.position, [4, 0.3, 0]) and np.allclose(p.size, [0.5, 0.5, 1.2])


def test_refusals_in_words():
    m = wall()
    assert 'no element' in m.resolve(dict(id='x', on='wall/f9'))['refused'] if isinstance(m.resolve(dict(id='x', on='wall/f9')), dict) else 'no element' in m.resolve(dict(id='x', on='wall/f9')).refused
    r = m.resolve(dict(id='x', on='wall/f2', at=dict(u=1.4, v=0.5)))
    assert r.refused and 'u = 1.4' in r.refused
    r = m.resolve(dict(id='x', on='wall/f2', at=dict(u=0.5, v=0.5), size=dict(w=5.0)))
    assert r.refused and 'wider than the face' in r.refused


def test_the_house_from_claude_parts_resolves_twenty_claims_fast():
    parts = json.load(open(pathlib.Path(__file__).parent / 'fixtures' / 'house_parts.json'))['parts']
    m = E.ControlMesh.from_parts(parts)
    claims = [dict(id=f'w{i}', on='long_wall/f2', at=dict(u=u, v=0.6), size=dict(w=0.6, h=0.6), offset=0.03) for i, u in enumerate((0.2, 0.5, 0.8))]
    claims += [dict(id=f'p{i}', on='porch_deck/e3', at=dict(t=t), size=dict(w=0.2, h=2.0)) for i, t in enumerate((0.1, 0.5, 0.9))]
    claims += [dict(id=f'r{i}', on='tall_wall/f3', at=dict(u=u, v=v), size=dict(w=0.4, h=0.4)) for i, (u, v) in enumerate(((0.3, 0.3), (0.7, 0.7)))]
    claims += [dict(id=f'v{i}', on='long_base/e2', at=dict(t=t), size=dict(w=0.3, h=0.3)) for i, t in enumerate((0.0, 0.25, 0.5, 0.75))]
    claims += [dict(id=f's{i}', on='side_deck/f5', at=dict(u=u, v=v), size=dict(w=0.5, h=0.1)) for i, (u, v) in enumerate(((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)))]
    claims += [dict(id=f't{i}', on='porch_deck/v0', size=dict(w=0.3, h=0.3)) for i in range(4)]
    t0 = time.perf_counter(); out = [m.resolve(c) for c in claims]; ms = (time.perf_counter() - t0) * 1000
    assert len(out) == 20 and not any(o.refused for o in out), [o.refused for o in out if o.refused]
    assert ms < 50, ms
    w = out[0]; assert abs(w.position[0] - (3.19 + 0.2 * 7.8)) < 0.01 and abs(w.position[2] - 1.39 - 0.6 * 3.51) < 0.01     # on the long wall's front face, in metres (to a centimetre: the expectation is hand-typed)
