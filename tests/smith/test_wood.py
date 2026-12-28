"""Room B: the wood mathematics gates (docs/research/WOOD_MATHEMATICS.md, src/blagent/smith/wood.py). Pure numpy, no Blender.
A plain sawn plank's grain lines on the wide face curve one way (concave toward the pith line, both sides); a quarter
sawn plank's are straight stripes a ring width apart; end grain is 1 only on the two end faces; every displacement term
stays inside its amplitude; a split's width grows toward the end; the volumes are positive."""
import math

import numpy as np

from blagent.smith import wood as wm

FACE_Y = wm.Plank().T / 2          # the wide face nearest the pith (+y) of the default plank


def _face_points(x, z, plank):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    return np.stack([x, np.full(x.shape, plank.T / 2), z], -1).reshape(-1, 3)


def _ring_number_on_face(x, z, plank):
    p = _face_points(x, z, plank)
    rho, theta, s = wm.log_coords(p, plank)
    return wm.ring_number(wm.cone_radius(rho, s, plank), s, plank)


def _trace(plank, ring, xs, side=1.0, exclude=0.01):
    """the grain line ring_number = ring on the +y face for z of one sign: bisection in z for every x; points closer
    than `exclude` to the pith line (z = 0) are dropped (the apex has a vertical tangent)."""
    out = []
    for x in xs:
        lo, hi = exclude, plank.W / 2
        f_lo, f_hi = _ring_number_on_face(x, side * lo, plank) - ring, _ring_number_on_face(x, side * hi, plank) - ring
        if f_lo * f_hi > 0:
            continue
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            f_mid = _ring_number_on_face(x, side * mid, plank) - ring
            if f_mid * f_lo > 0:
                lo, f_lo = mid, f_mid
            else:
                hi = mid
        out.append((x, side * 0.5 * (lo + hi)))
    return np.array(out).reshape(-1, 2)


def _signed_curvature(line):
    """the signed curvature (counterclockwise positive) of a polyline through three consecutive points."""
    p0, p1, p2 = line[:-2], line[1:-1], line[2:]
    a, b, c = p1 - p0, p2 - p1, p2 - p0
    cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    return 2.0 * cross / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(c, axis=1))


# ---------------------------------------------------------------- 1. the log frame

def test_log_coords_round_trip_straight_and_bent():
    rng = np.random.default_rng(1)
    p = rng.uniform([-1.0, -0.03, -0.1], [1.0, 0.03, 0.1], (400, 3))
    for plank in (wm.Plank(log_bend=0.0), wm.Plank(), wm.Plank(log_bend=0.08, log_axis=(0.0, 0.0, 1.0), log_bend_dir=(1.0, 0.0, 0.0))):
        rho, theta, s = wm.log_coords(p, plank)
        q = wm.log_coords_inverse(rho, theta, s, plank)
        assert np.abs(q - p).max() < 1e-10, np.abs(q - p).max()
        assert (rho >= 0).all() and (np.abs(theta) <= math.pi).all()
    # the pith point itself: rho 0, s 0
    rho, theta, s = wm.log_coords(np.array(wm.Plank().log_pith)[None], wm.Plank())
    assert rho[0] < 1e-12 and abs(s[0]) < 1e-12
    # the basis is orthonormal and right handed
    e_s, e_rho, e_theta = wm.log_basis(np.array([0.3, -2.0]), np.array([0.2, -0.4]), wm.Plank())
    for i in range(2):
        assert abs(np.dot(e_s[i], e_rho[i])) < 1e-12 and abs(np.dot(e_s[i], e_theta[i])) < 1e-12 and abs(np.dot(e_rho[i], e_theta[i])) < 1e-12
        assert np.allclose(np.cross(e_rho[i], e_theta[i]), e_s[i])


# ---------------------------------------------------------------- 2. the ring field

def test_ring_field_phase_latewood_and_width():
    plank = wm.Plank(drift_a=0.0, drift_r=0.0, log_bend=0.0)
    y = np.linspace(-0.02, 0.02, 4001)
    pts = np.stack([np.zeros_like(y), y, np.zeros_like(y)], 1)             # along the radius from the pith (z = 0)
    rho, theta, s = wm.log_coords(pts, plank)
    n = wm.ring_number(wm.cone_radius(rho, s, plank), s, plank)
    assert np.allclose(np.diff(n) / np.diff(rho), 1.0 / plank.ring_w, rtol=1e-9), 'a ring width is 1/(dn/d rho): n is the integral of d rho / w'
    assert abs(n[2000]) < 1e-12                                             # counted from the plank's centre
    phi = wm.ring_phase(wm.cone_radius(rho, s, plank), s, plank)
    assert ((phi >= 0) & (phi < 1)).all() and abs(phi[2000] - plank.ring_phase0) < 1e-12
    ring = np.linspace(0.0, 1.0, 20001, endpoint=False)
    L = wm.latewood(ring, plank)
    assert L.min() >= 0 and L.max() <= 1
    assert abs(L.mean() - wm.latewood_mean(plank)) < 1e-3, L.mean()       # the latewood band's share is f_lw − 3 tau / 32
    assert abs(wm.latewood_profile(ring, plank).mean()) < 1e-3
    assert wm.latewood_mean(plank) < plank.latewood_frac                   # the half ramp at the boundary
    assert L[ring > 0.995].mean() > 0.4 and L[ring < 0.5].max() == 0      # the band ends at the ring boundary
    w = wm.ring_width(0.2, 0.0, plank)
    assert abs(w - plank.ring_w) < 1e-15 and abs(wm.earlywood_width(0.2, 0.0, plank) + wm.latewood_width(0.2, 0.0, plank) - w) < 1e-15
    drifted = wm.Plank()
    assert abs(wm.ring_width(0.2, 0.0, drifted) - drifted.ring_w) < 1e-12   # the ring width at the centre is ring_w whatever the drift
    assert wm.ring_width(0.2, 0.75, drifted) > drifted.ring_w and wm.ring_width(0.22, 0.0, drifted) < drifted.ring_w   # the drift along the axis, the trend across


# ---------------------------------------------------------------- 3. the sawing

def test_flat_sawn_grain_lines_curve_one_way():
    """plain sawn, straight axis, cones (no drift): the grain lines are the hyperbola family z = ±sqrt((R_N − k x)² − d²);
    on both sides of the pith line their signed curvature relative to the pith line has one sign, and the traced lines
    agree with the closed form to machine precision."""
    plank = wm.Plank(log_bend=0.0, drift_a=0.0, drift_r=0.0)
    d = float(np.linalg.norm(plank.log_pith)) - plank.T / 2           # the pith's distance from the +y face
    xs = np.linspace(-0.95, 0.95, 96)
    signs, magnitude = [], []
    for ring in (-4.0, -3.0, -2.0, -1.0):
        closed = wm.grain_line_family(xs, np.linalg.norm(plank.log_pith) + ring * plank.ring_w, d, plank.log_taper)
        for side in (1.0, -1.0):
            line = _trace(plank, ring, xs, side)
            assert len(line) >= 10, (ring, side, len(line))
            on = np.isfinite(closed[0]) & np.isin(np.round(xs, 6), np.round(line[:, 0], 6))
            err = np.abs(np.abs(line[:, 1]) - closed[0][on][:len(line)])
            assert err.max() < 1e-9, err.max()
            kappa = _signed_curvature(line) * side                  # relative to the pith line: the mirror branch flips
            kappa = kappa[np.abs(line[1:-1, 1]) > 0.012]             # away from the apex
            signs.append(np.sign(kappa))
            magnitude.append(np.abs(kappa))
    signs = np.concatenate(signs)
    assert len(signs) > 200 and (signs < 0).all(), 'every branch bends toward the pith line'
    assert np.concatenate(magnitude).min() > 1e-4, 'and is truly curved'
    # the analytic curvature of the hyperbola branch agrees with the discrete one away from the apex
    line = _trace(plank, -3.0, xs, 1.0)
    keep = np.abs(line[:, 1]) > 0.03
    line = line[keep]
    k = plank.log_taper
    U = np.linalg.norm(plank.log_pith) - 3.0 * plank.ring_w - k * line[:, 0]
    z = line[:, 1]
    zp = -k * U / z
    zpp = k * k * (1.0 - U * U / (z * z)) / z
    exact = zpp / (1.0 + zp * zp) ** 1.5
    got = _signed_curvature(line)
    assert np.allclose(got, exact[1:-1], rtol=0.05, atol=1e-5), (got[:3], exact[1:4])


def test_flat_sawn_default_plank_lines_are_curves():
    """with the pith's bend and the ring drift the lines are no longer the pure family, but still curves: each traced
    line leaves its straight chord by more than a millimetre."""
    plank = wm.Plank()
    xs = np.linspace(-0.9, 0.9, 73)
    worst = 0.0
    for ring in (-3.0, -2.0, -1.0):
        line = _trace(plank, ring, xs, 1.0)
        if len(line) < 8:
            continue
        chord = np.linspace(line[0], line[-1], len(line))
        worst = max(worst, np.abs(line - chord).max())
    assert worst > 1e-3, worst


def test_quarter_sawn_stripes_are_straight_and_a_ring_width_apart():
    """quarter sawn: the pith in the plane of the +y face beyond one edge; the rings cross the face as the straight
    lines z = z0 − (R_N − k_t x); along z at fixed x consecutive stripes are ring_w apart (exactly with no drift and
    no taper; within 15 percent with the defaults, where the local ring width is w(rho_c, s))."""
    for plank, straight_tol, spacing_tol in ((wm.Plank(log_pith=(0.0, wm.Plank().T / 2, 0.15), log_bend=0.0, drift_a=0.0, drift_r=0.0), 1e-9, 1e-9),
                                             (wm.Plank(log_pith=(0.0, wm.Plank().T / 2, 0.15), log_bend=0.0), 2.5e-4, 0.15)):
        fm = wm.face_grain_map(np.array([[0.0, plank.T / 2, 0.0]]), [0.0, 1.0, 0.0], plank)
        assert fm['figure'] == ['quarter'] and fm['saw_angle'][0] < math.radians(10)
        # the figure reads as stripes: the grain-line direction is along x (tilted by the taper)
        assert abs(fm['grain_line'][0][0]) > 0.999
        xs = np.linspace(-0.9, 0.9, 181)
        zz = np.linspace(-0.08, 0.08, 16001)
        n0 = _ring_number_on_face(0.0, zz, plank)
        crossings = zz[np.where(np.diff(np.floor(n0 + plank.ring_phase0)) != 0)[0]]
        assert len(crossings) >= 20
        # the stripe spacing along z at x = 0 against the local ring width
        spacing = np.diff(crossings)                                      # ring boundaries along z, in order
        w_local = wm.ring_width(wm.cone_radius(wm.log_coords(_face_points(0.0, crossings[:-1], plank), plank)[0], 0.0, plank), 0.0, plank)
        assert np.all(np.abs(spacing - w_local) < spacing_tol * plank.ring_w), (spacing[:3], w_local[:3])
        assert np.all(np.abs(spacing - plank.ring_w) < 0.15 * plank.ring_w)
        # each stripe is straight: trace it and fit a line
        for ring in (np.floor(n0[len(zz) // 2]) + 1, np.floor(n0[len(zz) // 2]) + 6):
            line = _trace(plank, ring, xs, 1.0)                        # upper half (z > 0)
            if len(line) < 10:
                continue
            A = np.stack([line[:, 0], np.ones(len(line))], 1)
            coef, *_ = np.linalg.lstsq(A, line[:, 1], rcond=None)
            assert np.abs(line[:, 1] - A @ coef).max() < straight_tol
            assert abs(coef[0] - plank.log_taper) < 1e-3, coef          # tilted by the taper angle


def test_saw_angle_and_figure_classes():
    e_s, e_rho, e_theta = wm.log_basis(np.array([0.0]), np.array([0.0]), wm.Plank())
    flat = wm.saw_angle_of([0.0, 1.0, 0.0], e_rho, e_theta)                # the wide face: normal radial
    quarter = wm.saw_angle_of([0.0, 0.0, 1.0], e_rho, e_theta)             # the edge face: normal tangential
    assert abs(flat[0] - math.pi / 2) < 1e-12 and abs(quarter[0]) < 1e-12
    tilted = wm.saw_angle_of([0.0, 1.0, 1.0], e_rho, e_theta)
    assert abs(tilted[0] - math.pi / 4) < 1e-12
    assert [wm.saw_figure(b) for b in (math.radians(90), math.radians(60), math.radians(45), math.radians(30), math.radians(0))] == ['flat', 'flat', 'rift', 'quarter', 'quarter']
    assert abs(wm.ring_face_angle(math.radians(90)) - 0.0) < 1e-12 and abs(wm.ring_face_angle(math.radians(20)) - math.radians(70)) < 1e-12
    assert abs(wm.plank_saw_angle(wm.Plank()) - math.pi / 2) < 1e-9          # the default plank is plain sawn
    assert wm.plank_saw_angle(wm.Plank(log_pith=(0.0, wm.Plank().T / 2, 0.15))) < math.radians(10)
    assert wm.plank_saw_angle(wm.Plank(saw_angle=0.3)) == 0.3                   # the attribute wins when stored
    cones = wm.Plank(drift_a=0.0, log_bend=0.0)                               # cones around a straight axis
    fm = wm.face_grain_map(np.array([[0.0, FACE_Y, 0.03]]), [0.0, 1.0, 0.0], cones)
    assert fm['figure'] == ['flat']
    line = fm['grain_line'][0] * np.sign(fm['grain_line'][0][0])            # along the length, oriented +x
    rho = fm['ring_radius'][0]
    assert abs(line[0]) > 0.99 and abs(line[2] / line[0] + cones.log_taper * rho / 0.03) < 1e-6   # the hyperbola's slope −k rho / z
    drifted = wm.face_grain_map(np.array([[0.0, FACE_Y, 0.03]]), [0.0, 1.0, 0.0], wm.Plank())
    assert abs(drifted['grain_line'][0][0]) > 0.99 and abs(drifted['grain_line'][0][2]) > 0.02   # the drift tilts the ring shells more than the taper does
    assert np.allclose(fm['grain_dir'][0], [1.0, 0.0, 0.0], atol=0.1)


# ---------------------------------------------------------------- 4. the attributes

def test_end_grain_is_one_only_on_the_two_end_faces():
    p, n, _ = wm.box_surface(2.0, 0.16, 0.04)
    plank = wm.Plank(grain_tilt=0.0)
    g = wm.grain_dir(p, plank)
    eg = wm.end_grain(n, g)
    ends = np.abs(n[:, 0]) > 0.5
    assert eg[ends].astype(bool).all() and not eg[~ends].any(), (n[eg > 0], n[eg == 0])
    assert (eg[n[:, 0] > 0.5].size + eg[n[:, 0] < -0.5].size) == 2            # the two end faces, one sample each
    # the threshold is 20 degrees: 15 is end grain, 25 is not
    a = math.radians(15)
    assert wm.end_grain([math.cos(a), math.sin(a), 0.0], [1.0, 0.0, 0.0])[0] == 1
    a = math.radians(25)
    assert wm.end_grain([math.cos(a), math.sin(a), 0.0], [1.0, 0.0, 0.0])[0] == 0
    assert wm.end_grain([0.0, 0.0, -1.0], [0.0, 0.0, -1.0])[0] == 1           # the grain direction's sign does not matter
    soft = wm.end_grain_soft(np.stack([[math.cos(math.radians(10)), math.sin(math.radians(10)), 0.0], [math.cos(math.radians(30)), math.sin(math.radians(30)), 0.0]]), [1.0, 0.0, 0.0])
    assert soft[0] == 1 and soft[1] < 1e-6


def test_attributes_are_complete_and_bounded():
    plank = wm.Plank(knot_list=((0.3, 0.0, 0.02, 0.015),), seed=3)
    p, n, _ = wm.box_surface(plank.L, plank.W, plank.T, n_per_face=16)
    att = wm.attributes(p, n, plank)
    for name in ('ring_phase', 'ring_radius', 'ring_number', 'grain_dir', 'end_grain', 'earlywood', 'latewood', 'exposure', 'saw_angle'):
        assert name in att, name
    assert ((att['ring_phase'] >= 0) & (att['ring_phase'] < 1)).all()
    assert (att['ring_radius'] > 0).all()
    assert np.allclose(np.linalg.norm(att['grain_dir'], axis=1), 1.0)
    assert set(np.unique(att['end_grain'])) <= {0.0, 1.0}
    assert ((att['earlywood'] >= 0) & (att['earlywood'] <= 1)).all() and np.allclose(att['earlywood'] + att['latewood'], 1.0)
    assert ((att['exposure'] >= 0) & (att['exposure'] <= 1)).all()
    up = n[:, 1] > 0.5
    ends = np.abs(n[:, 0]) > 0.5
    assert att['exposure'][ends].min() > att['exposure'][up].max() and (att['exposure'][up] > 0).all()   # the ends take water first, the sky face next
    # the knot bends the fibres around it and shifts the rings outward
    bare = wm.Plank(knot_list=((0.3, 0.0, 0.02, 0.015),), grain_tilt=0.0, log_bend=0.0)
    g = wm.grain_dir(np.array([[0.31, 0.0, 0.03], [0.3, 0.0, 0.0], [-1.0, 0.0, 0.0]]), bare)
    assert g[0, 2] < -0.5 and g[0, 0] > 0.5, g                # beside the knot (45 degrees off its axis) the fibre turns around it
    assert np.allclose(g[2], [1.0, 0.0, 0.0], atol=1e-4) and np.abs(g[1, 1:]).max() < 0.01, g   # far away (1e-4: the far field r²/d²) and beside the knot the fibre is straight
    shift = wm.knot_shift(np.array([[0.3, 0.0, 0.03], [-1.0, 0.0, 0.0]]), plank)
    assert shift[0, 2] > 1e-4 and np.abs(shift[1]).max() < 1e-4


# ---------------------------------------------------------------- 5. the displacement

def test_displacement_stays_within_its_amplitudes():
    plank = wm.Plank(knot_list=((0.3, 0.0, 0.0, 0.015), (-0.5, 0.01, -0.03, 0.01)), seed=5)
    p, n, _ = wm.box_surface(plank.L, plank.W, plank.T, n_per_face=25)
    extra = np.vstack([p, [[0.99, 0.02, 0.0], [0.95, 0.02, 0.0], [0.9, -0.02, 0.01], [0.3, 0.02, 0.0], [0.3, 0.02, 0.01], [-0.5, -0.02, -0.03]]])   # the ends (checks) and the knots
    n_extra = np.vstack([n, [[0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0], [0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0]]])
    d = wm.displacement(extra, n_extra, plank)
    assert d['D'].shape == (len(extra),), d['D'].shape
    assert np.abs(d['ring']).max() <= plank.A_ring * (1.0 - wm.latewood_mean(plank)) + 1e-12
    assert np.abs(d['fibre']).max() <= plank.A_fibre + 1e-12 and np.abs(d['fibre']).max() > 0.2 * plank.A_fibre
    assert d['check'].max() <= 0 and d['check'].min() >= -plank.A_check * len(wm.check_angles(plank)) - 1e-12
    # on the end face, in a check's radial plane, the groove is nearly full depth
    theta_k = wm.check_angles(plank)[0]
    on_check = wm.log_coords_inverse(np.array([0.19, 0.19]), np.array([theta_k, theta_k + 0.02]), np.array([plank.L / 2 - 0.005] * 2), plank)
    d2 = wm.displacement(on_check, np.repeat([[1.0, 0.0, 0.0]], 2, 0), plank)
    assert d2['check'][0] < -0.5 * plank.A_check, d2['check']
    assert d2['check'][1] > -0.05 * plank.A_check, 'two degrees off the radial plane the groove is gone'
    assert (d['knot'] >= 0).all() and d['knot'].max() <= 2 * plank.A_knot + 1e-12 and d['knot'].max() > 0.5 * plank.A_knot
    assert abs(d['knot'][-3] - plank.A_knot) < 1e-3 * plank.A_knot and abs(d['knot'][-2] - plank.A_knot * (1 - (0.01 / 0.015) ** 2) ** 2) < 0.02 * plank.A_knot   # the dome: 1 at the centre, (1 − (d/r)²)² at d (the pith's bend tilts the axis by 0.009 rad)
    bound = plank.A_ring + plank.A_fibre + plank.A_check * len(wm.check_angles(plank)) + 2 * plank.A_knot
    assert np.abs(d['D']).max() <= bound + 1e-12
    assert np.allclose(d['D'], d['ring'] + d['fibre'] + d['check'] + d['knot'])
    # a quarter sawn plank (saw angle ~0) carries no check worth the name: the width grows with the ring angle
    quarter = wm.Plank(log_pith=(0.0, plank.T / 2, 0.15))
    assert wm.check_width_at(plank) > 2.5 * wm.check_width_at(quarter)
    assert wm.check_width_at(plank) == plank.check_width                                                 # beta = 90 deg: the full width
    assert abs(wm.check_width_at(quarter) - plank.check_width * (plank.check_floor + (1 - plank.check_floor) * math.sin(wm.plank_saw_angle(quarter)))) < 1e-15
    assert wm.plank_saw_angle(quarter) < math.radians(10)                                                  # quarter sawn: the ring tangent is 8 deg off the face normal
    # the fibre noise is stretched along the grain: its variation across is 20 times faster than along
    q = wm.fibre_coords(np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0], [0.0, 0.0, 0.1]]), wm.Plank(log_bend=0.0, log_pith=(0.0, 0.2, 0.0)))
    assert np.allclose(q[1] - q[0], [0.1 / (wm.FIBRE_STRETCH * plank.fibre_scale), 0, 0]) and np.allclose(q[2] - q[0], [0, 0, 0.1 / plank.fibre_scale])
    assert abs(wm.value_noise(np.zeros((5, 3)), 1)[0] - wm.value_noise(np.zeros((1, 3)), 1)[0]) < 1e-12      # translation invariant, seeded
    assert wm.value_noise(np.zeros((1, 3)), 1)[0] != wm.value_noise(np.zeros((1, 3)), 2)[0]
    grid = np.random.default_rng(0).uniform(-3, 3, (2000, 3))
    assert np.abs(wm.value_noise(grid, 7)).max() <= 1 + 1e-12


# ---------------------------------------------------------------- 6. the damage

def test_split_width_grows_toward_the_end():
    plank = wm.Plank()
    theta_plane = float(wm.log_coords(np.zeros(3), plank)[1][0])
    x = np.linspace(plank.L / 2 - 0.3, plank.L / 2 - 0.002, 60)
    pts = np.stack([x, np.zeros_like(x), np.zeros_like(x)], 1)         # on the split plane, mid thickness
    width, groove = wm.damage_split(pts, plank, theta_plane)
    assert (np.diff(width) > -0.6 * plank.split_width * (plank.latewood_shrink - 1)).all()   # the ring layer's share of the jump when crossing a boundary
    assert width[-1] > 5 * width[0] and width.argmax() == len(width) - 1                     # the split is widest at the end and closes inward
    # with the ring layer left out the growth is strictly monotone: the drying strain alone
    flat_layer = wm.Plank(latewood_shrink=1.0)
    width, _ = wm.damage_split(pts, flat_layer, theta_plane)
    assert (np.diff(width) > 0).all() and width[0] < 0.2 * width[-1]
    assert width.max() <= plank.split_width * plank.drying * plank.latewood_shrink + 1e-12
    assert groove.max() <= 1 and groove.min() >= 0
    # a dried plank splits, a green one does not
    green = wm.Plank(drying=0.0)
    assert wm.damage_split(pts, green, theta_plane)[0].max() == 0
    # the split lies in a radial plane: its groove is 1 on the plane and 0 a few widths away
    off = pts.copy()
    off[:, 2] += 0.05
    assert wm.damage_split(off, plank, theta_plane)[1].max() == 0


def test_blow_nail_rot_and_weathering_follow_their_rules():
    flat = wm.Plank()
    quarter = wm.Plank(log_pith=(0.0, flat.T / 2, 0.15))
    zs = np.linspace(-0.08, 0.08, 401)
    q_face = np.stack([np.full_like(zs, 0.0), np.full_like(zs, quarter.T / 2), zs], 1)
    att = wm.attributes(q_face, np.repeat([[0.0, 1.0, 0.0]], len(q_face), 0), quarter)
    hit = q_face[np.argmax(att['earlywood'])]                                       # a pure earlywood spot of the quarter sawn face
    # a blow chips the earlywood of a quarter sawn face or the end grain, not a plain sawn face
    chip_flat = wm.damage_blow(hit[None], flat, hit, energy=1.0, radius=0.03)
    chip_quarter = wm.damage_blow(hit[None], quarter, hit, energy=1.0, radius=0.03)
    assert chip_flat.max() < 0.15 * flat.chip_depth and chip_quarter[0] > 0.9 * quarter.chip_depth   # off the centre line a plain sawn face meets the rings at a steeper angle and chips a little
    # the end grain chips too: find a point of the end face in pure earlywood
    zz = np.linspace(-0.08, 0.08, 1601)
    end_pts = np.stack([np.full_like(zz, flat.L / 2), np.zeros_like(zz), zz], 1)
    ew = wm.attributes(end_pts, np.repeat([[1.0, 0.0, 0.0]], len(end_pts), 0), flat)['earlywood']
    end_hit = end_pts[np.argmax(ew)]
    end_face = wm.damage_blow(end_hit[None], flat, end_hit, n_faces=[[1.0, 0.0, 0.0]])
    assert ew.max() > 0.99 and end_face.max() > 0.9 * flat.chip_depth
    # earlywood chips more than latewood at the same spot
    pts = q_face
    chip = wm.damage_blow(pts, quarter, hit, energy=1.0, radius=10.0)
    assert chip[att['earlywood'] > 0.95].max() > 5 * chip[att['earlywood'] < 0.05].max()
    # a nail crushes the earlywood under its head and splits along the rings only when the ring angle is small
    crush_q, half_q, groove_q = wm.damage_nail(pts, quarter, hit, [0.0, 1.0, 0.0], load=1.0)
    crush_f, half_f, groove_f = wm.damage_nail(pts, flat, hit, [0.0, 1.0, 0.0], load=1.0)
    assert crush_q.max() > 0 and crush_f.max() > 0
    assert half_q.max() > 0 and groove_q.max() > 0.9 and half_f.max() == 0 and groove_f.max() == 0
    assert crush_q[att['latewood'] > 0.9].max() < 0.2 * crush_q[att['earlywood'] > 0.9].max()
    # rot needs water and warmth, follows the earlywood and the exposure, and runs faster along the grain
    att_f = wm.attributes(pts, np.repeat([[0.0, 1.0, 0.0]], len(pts), 0), flat)
    dry = wm.damage_rot(pts, flat, years=10, moisture=0.15)
    wet = wm.damage_rot(pts, flat, years=10, moisture=0.35)
    assert dry.max() == 0 and wet.max() > 0
    assert wm.damage_rot(pts, flat, years=10, moisture=0.35, temp_C=0.0).max() < 0.3 * wet.max()
    assert np.allclose(wm.damage_rot(pts, flat, years=20, moisture=0.35), 2 * wet)
    e_mask = att_f['earlywood'] > 0.95
    assert wet[e_mask].min() > wet[~e_mask].max(), 'the earlywood rots first'
    p_box, n_box, _ = wm.box_surface(flat.L, flat.W, flat.T, n_per_face=9)
    rot = wm.damage_rot(p_box, flat, years=10, moisture=0.4, n_faces=n_box)
    ends = np.abs(n_box[:, 0]) > 0.5
    assert rot[ends].mean() > 3 * rot[~ends].mean()
    # the grey follows exposure and time, and the latewood ridges stay darker
    grey1 = wm.weathering_grey(p_box, flat, years=1, n_faces=n_box)
    grey20 = wm.weathering_grey(p_box, flat, years=20, n_faces=n_box)
    assert ((grey1 >= 0) & (grey20 <= 1)).all() and (grey20 > grey1).all()
    assert grey20[ends].mean() > grey20[~ends].mean()
    er = wm.weathering_erosion(p_box, flat, years=100, n_faces=n_box)
    assert er.max() <= plank_rate(flat) * 100 + 1e-15 and er.max() > 0.5 * plank_rate(flat) * 100


def plank_rate(plank):
    return plank.erode_rate


# ---------------------------------------------------------------- 7. the volumes

def test_volumes_are_positive_and_consistent():
    plank = wm.Plank(knot_list=((0.3, 0.0, 0.0, 0.015),), seed=2)
    p, n, a = wm.box_surface(plank.L, plank.W, plank.T, n_per_face=400)
    d = wm.displacement(p, n, plank)['D']
    v = wm.volumes(plank.L, plank.W, plank.T, displacement=d, areas=a)
    assert v['V0'] == plank.L * plank.W * plank.T and v['V'] > 0 and v['V_removed'] >= 0
    assert abs(v['area'] - 2 * (plank.L * plank.W + plank.L * plank.T + plank.W * plank.T)) < 1e-12
    assert abs(v['V'] - v['V0']) < 0.01 * v['V0']            # the centred ring term and the noise leave the volume; the checks and knots move it by under a percent
    assert abs(v['D_mean']) < 0.1 * (plank.A_ring + plank.A_fibre + plank.A_check + plank.A_knot)
    assert v['V_removed'] > 0 and v['V_removed'] < 0.05 * v['V0']   # the inward part of the checks
    # a uniform outward offset: the first-order volume is exact to the edge terms 4 D² (L + W + T) + 8 D³
    D = 0.001
    v = wm.volumes(plank.L, plank.W, plank.T, displacement=np.full(6, D))
    exact = (plank.L + 2 * D) * (plank.W + 2 * D) * (plank.T + 2 * D)
    assert 0 < exact - v['V'] < 4 * D * D * (plank.L + plank.W + plank.T) + 8 * D ** 3 + 1e-15
    # the cutter field: ones in a nail hole of 3.5 mm through the thickness
    n_cell = 1000
    hole = np.zeros(n_cell)
    hole[:7] = 1.0
    cell = math.pi * 0.00175 ** 2 * plank.T / 7
    v2 = wm.volumes(plank.L, plank.W, plank.T, cutter_field=hole, cell_volume=cell)
    assert abs(v2['removed_by_cutter'] - math.pi * 0.00175 ** 2 * plank.T) < 1e-15 and v2['V_removed'] > 0 and v2['V'] > 0
    v3 = wm.volumes(plank.L, plank.W, plank.T)
    assert v3['V'] == v3['V0'] == 2.0 * 0.16 * 0.04 and v3['V_removed'] == 0
