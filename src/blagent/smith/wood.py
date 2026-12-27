"""Room B: the mathematics of a plank, as pure numpy (no Blender). The formulas are docs/research/WOOD_MATHEMATICS.md,
section by section, under the same names; every expression here is one a geometry node group can evaluate (vector
math, trigonometry, a logarithm, a noise texture). Read the document first.

The model in one breath: a plank is a box in its own frame (x along the length = the grain, y through the thickness
= the wide face's normal, z across the width, the origin at the centre, metres). The log is a pith axis (a point,
a direction, a slight bend) with the rings as cones around it (the taper). A point of the plank maps to log
coordinates (rho, theta, s); the ring field is the number of rings from the plank's centre, n = integral of
d rho / w, and the phase phi = frac(n + phase0); latewood is the outer band of every ring. The saw angle is the
angle between a face's normal and the ring tangent: 90 degrees plain sawn (cathedral figure), 0 quarter sawn
(stripes). Per point the grain direction (the fibres), the end grain, the earlywood and the exposure are stored
as named attributes, and the surface displacement (rings, fibre noise, checks, knots) and the damage (split, blow,
nail, rot, weathering) are functions of those attributes.

Every array argument is (N,) or (N, 3); every function broadcasts scalars. Seeds fix the noise and the checks'
angles; nothing else is random.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

END_GRAIN_ANGLE = math.radians(20.0)     # a face whose normal is within this of the grain direction is end grain
END_GRAIN_SOFT = math.radians(10.0)      # the soft ramp around that threshold (full at 10 degrees, none at 30)
SAW_FLAT_MIN = math.radians(60.0)        # ring angle beta >= 60 deg: plain sawn (the rings within 30 deg of the face)
SAW_QUARTER_MAX = math.radians(30.0)     # beta <= 30 deg: quarter sawn (the rings at 60..90 deg to the face)
FSP = 0.30                               # fibre saturation point, moisture content fraction
FIBRE_STRETCH = 0.05                     # the fibre noise's coordinate scale along the grain (1 across)


@dataclass(frozen=True)
class Plank:
    """every attribute a plank carries (section 4): the per-plank inputs a modifier reads, with the defaults of a
    2 m x 16 cm x 4 cm softwood board plain sawn 18 cm from the pith (the pith at +y, beyond the wide face)."""
    L: float = 2.0                 # m, length along x (the grain)
    W: float = 0.16                # m, width along z
    T: float = 0.04                # m, thickness along y (the wide face's normal)
    log_pith: tuple = (0.0, 0.2, 0.0)        # m, the pith axis at the plank's centre (s = 0), plank-local
    log_axis: tuple = (1.0, 0.0, 0.0)        # unit, along the pith, +s toward the top of the tree
    log_bend: float = 0.03                   # 1/m, the pith axis's curvature (an arc; 0: straight)
    log_bend_dir: tuple = (0.0, 1.0, 0.0)    # unit, the direction the axis bends toward (made orthogonal to log_axis)
    log_taper: float = 0.006                 # m/m, the cone radius lost per metre of s (half the stem taper rate)
    ring_w: float = 0.004                    # m, the ring width at the plank's centre
    ring_phase0: float = 0.0                 # the ring phase at the plank's centre, [0, 1)
    drift_a: float = 0.03                    # the ring width's slow drift along the axis, as a fraction
    drift_lambda: float = 3.0                # m, its wavelength
    drift_phi: float = 0.0                   # rad, its phase at the centre (g(0) = 1 whatever it is)
    drift_r: float = -0.15                   # the ring width's trend with the cone radius, fraction per rho_c0
    latewood_frac: float = 0.25              # f_lw, the latewood's share of a ring
    latewood_tau: float = 0.08               # the earlywood/latewood transition's width, in ring phase
    saw_angle: float | None = None           # rad, beta of the wide face; None: derived (saw_angle_of the +y face)
    grain_tilt: float = 0.03                 # rad, spiral grain: the fibres' angle in the ring's tangent plane
    knot_list: tuple = ()                    # ((x, y, z, radius), ...) in plank-local metres; the knot's axis is radial
    seed: int = 0
    eps_t: float = 0.08                      # tangential shrinkage green to oven dry (southern pine, flat grain)
    eps_r: float = 0.05                      # radial shrinkage (vertical grain)
    latewood_shrink: float = 1.5             # the latewood shrinks this many times the earlywood (shrinkage follows density)
    drying: float = 1.0                      # the moisture change the plank went through, as a fraction of FSP (1: green to dry)
    A_ring: float = 0.0004                   # m, the ring term's amplitude (latewood proud of earlywood)
    A_fibre: float = 0.0002                  # m, the fibre noise's amplitude
    A_check: float = 0.002                   # m, a check's depth
    A_knot: float = 0.001                    # m, a knot's bulge
    fibre_scale: float = 0.002               # m, the fibre noise's feature size across the grain
    check_width: float = 0.0015              # m, a check's half-width at full ring angle
    check_length: float | None = None        # m, how far a check reaches from the end; None: the thickness
    check_floor: float = 0.25                # the quarter-sawn share of the check width (fewer, not none)
    check_spacing: float = 0.08              # m of width per check
    split_width: float = 0.004               # m, a split's half-width at the end, fully dried
    split_length: float | None = None        # m, how far a split reaches from the end; None: four thicknesses
    chip_depth: float = 0.002                # m, a blow of unit energy chips this deep in pure earlywood
    nail_crush: float = 0.0015               # m, the head's crush depth at unit load in pure earlywood
    nail_split_width: float = 0.002          # m, the nail split's half-width at unit load
    nail_split_angle: float = math.radians(15.0)   # the split is full below this ring angle, none above twice it
    nail_split_length: float = 0.15          # m, how far the nail split runs along the grain from the nail
    rot_rate: float = 0.002                  # m/year across the grain in pure earlywood, fully exposed, wet and warm
    rot_along: float = 5.0                   # the rot front's speed ratio along the grain over across it
    rot_Q10: float = 2.0                     # the rot rate doubles per 10 degrees of temperature
    grey_years: float = 3.0                  # years to the full grey at full exposure
    erode_rate: float = 0.06e-3              # m/year, earlywood's weathering erosion at full exposure (latewood half)
    up_local: tuple = (0.0, 1.0, 0.0)        # the plank's up in its own frame (the +y wide face looks at the sky)
    weather_local: tuple = (1.0, 0.0, 0.0)   # the prevailing weather's direction in the plank's frame (wind-driven rain)
    exposure_weights: tuple = (1.0, 0.6, 0.4)  # end grain, up-facing, weather-facing


# ---------------------------------------------------------------- 1. the log frame

def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _smooth01(x):
    x = np.clip(np.asarray(x, float), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _frac(x):
    x = np.asarray(x, float)
    return x - np.floor(x)


def _pts(p):
    return np.asarray(p, float).reshape(-1, 3)


def log_frame(plank: Plank):
    """the pith axis at the plank: p0 the pith point at s = 0, a the axis (unit, +s toward the top), b the bend
    direction (unit, orthogonal to a; the axis curves toward b), n = a x b the bend plane's normal, R = 1/kappa
    (inf when straight). c(s) = p0 + R sin(s/R) a + R (1 − cos(s/R)) b."""
    a = _unit(plank.log_axis)
    b0 = np.asarray(plank.log_bend_dir, float)
    b0 = b0 - np.dot(b0, a) * a
    if np.linalg.norm(b0) < 1e-9:
        b0 = np.cross(a, [0.0, 0.0, 1.0] if abs(a[2]) < 0.9 else [0.0, 1.0, 0.0])
    b = _unit(b0)
    n = np.cross(a, b)
    R = math.inf if plank.log_bend == 0 else 1.0 / plank.log_bend
    return np.asarray(plank.log_pith, float), a, b, n, R


def log_coords(p, plank: Plank):
    """plank-local metres -> log coordinates (rho, theta, s): s along the axis from the pith point nearest the plank's
    centre, rho the distance from the axis in the cross-section plane (the plane through c(s) orthogonal to the axis),
    theta the angle around the axis measured from the bend direction b toward n. Straight axis: s = (p − p0).a,
    d = (p − p0).b, u = (p − p0).n; arc: d = R − |w_parallel| with O = p0 + R b, w = p − O, w_parallel the in-plane part
    of w, s = R atan2(w.a, −w.b), u = w.n; rho = sqrt(d² + u²), theta = atan2(u, d) in both. Returns (rho, theta, s)."""
    p = _pts(p)
    p0, a, b, n, R = log_frame(plank)
    if math.isinf(R):
        v = p - p0
        s, d, u = v @ a, v @ b, v @ n
    else:
        w = p - (p0 + R * b)
        s = R * np.arctan2(w @ a, -(w @ b))
        u = w @ n
        d = R - np.sqrt(np.maximum(np.sum(w * w, axis=1) - u * u, 0.0))    # the in-plane radius (the arc is planar)
    return np.hypot(d, u), np.arctan2(u, d), s


def log_coords_inverse(rho, theta, s, plank: Plank):
    """(rho, theta, s) -> plank-local metres: d = rho cos theta, u = rho sin theta; straight: p0 + s a + d b + u n;
    arc: O + (R − d)(sin(s/R) a − cos(s/R) b) + u n."""
    p0, a, b, n, R = log_frame(plank)
    rho, theta, s = (np.asarray(x, float) for x in (rho, theta, s))
    d, u = rho * np.cos(theta), rho * np.sin(theta)
    if math.isinf(R):
        return p0 + s[..., None] * a + d[..., None] * b + u[..., None] * n
    O = p0 + R * b
    ca, sa = np.cos(s / R)[..., None], np.sin(s / R)[..., None]
    return O + (R - d)[..., None] * (sa * a - ca * b) + u[..., None] * n


def log_basis(theta, s, plank: Plank):
    """the orthonormal frame (e_s, e_rho, e_theta) at log coordinates (theta, s): e_s the axis tangent, e_rho the
    radial unit vector (cos theta e_b + sin theta n, e_b the in-plane direction orthogonal to e_s at s), e_theta = e_s x e_rho."""
    p0, a, b, n, R = log_frame(plank)
    theta, s = (np.asarray(x, float) for x in (theta, s))
    if math.isinf(R):
        ca, sa = np.ones_like(s), np.zeros_like(s)
    else:
        ca, sa = np.cos(s / R), np.sin(s / R)
    e_s = ca[..., None] * a + sa[..., None] * b
    e_b = -sa[..., None] * a + ca[..., None] * b
    ct, st = np.cos(theta)[..., None], np.sin(theta)[..., None]
    e_rho = ct * e_b + st * n
    return e_s, e_rho, np.cross(e_s, e_rho)


# ---------------------------------------------------------------- 2. the ring field

def cone_radius(rho, s, plank: Plank):
    """rho_c = rho + k_t s: the rings are cones around the pith (radius lost per metre toward the top)."""
    return np.asarray(rho, float) + plank.log_taper * np.asarray(s, float)


def ring_drift(s, plank: Plank):
    """g(s) = 1 + a_s (sin(2 pi s / lambda + psi) − sin psi): the slow drift of the ring width along the axis, 1 at s = 0."""
    s = np.asarray(s, float)
    return 1.0 + plank.drift_a * (np.sin(2 * math.pi * s / plank.drift_lambda + plank.drift_phi) - math.sin(plank.drift_phi))


def ring_drift_derivative(s, plank: Plank):
    """dg/ds = a_s (2 pi / lambda) cos(2 pi s / lambda + psi)."""
    s = np.asarray(s, float)
    return plank.drift_a * (2 * math.pi / plank.drift_lambda) * np.cos(2 * math.pi * s / plank.drift_lambda + plank.drift_phi)


def _rho_c0(plank: Plank):
    return float(np.linalg.norm(plank.log_pith))


def ring_width_trend(rho_c, plank: Plank):
    """h(rho_c) = (1 + a_r rho_c / rho_c0) / (1 + a_r): the ring width's trend with the cone radius, 1 at the plank's centre."""
    a = plank.drift_r
    return (1.0 + a * np.asarray(rho_c, float) / _rho_c0(plank)) / (1.0 + a)


def ring_integral(rho_c, plank: Plank):
    """G(rho_c) = integral_0^rho_c d rho' / h(rho') = (1 + a_r) rho_c0 / a_r ln(1 + a_r rho_c / rho_c0); a_r -> 0: rho_c.
    The one logarithm in the model (a Math node, base e)."""
    x = np.asarray(rho_c, float)
    a = plank.drift_r
    if abs(a) < 1e-9:
        return x
    return (1.0 + a) * _rho_c0(plank) / a * np.log1p(a * x / _rho_c0(plank))


_G = ring_integral


def ring_width(rho_c, s, plank: Plank):
    """w(rho_c, s) = ring_w h(rho_c) g(s) [m]: the ring width; earlywood takes (1 − f_lw) w, latewood f_lw w."""
    return plank.ring_w * ring_width_trend(rho_c, plank) * ring_drift(s, plank)


def earlywood_width(rho_c, s, plank: Plank):
    return (1.0 - plank.latewood_frac) * ring_width(rho_c, s, plank)


def latewood_width(rho_c, s, plank: Plank):
    return plank.latewood_frac * ring_width(rho_c, s, plank)


def ring_number(rho_c, s, plank: Plank):
    """n(rho_c, s) = (G(rho_c) / g(s) − G(rho_c0)) / ring_w: the integral of d rho / w from the pith, counted from the
    plank's centre (n = 0 there), +1 per ring toward the bark."""
    return (_G(rho_c, plank) / ring_drift(s, plank) - _G(_rho_c0(plank), plank)) / plank.ring_w


def rings_from_pith(rho_c, s, plank: Plank):
    """the same integral from the pith itself: G(rho_c) / (ring_w g(s)); used by the ring normal."""
    return _G(rho_c, plank) / (plank.ring_w * ring_drift(s, plank))


def ring_phase(rho_c, s, plank: Plank):
    """phi = frac(n + ring_phase0) in [0, 1): 0 at a ring boundary, earlywood first, latewood last."""
    return _frac(ring_number(rho_c, s, plank) + plank.ring_phase0)


def latewood(phi, plank: Plank):
    """L(phi) in [0, 1]: the latewood mask, a band of nominal width f_lw that ends at the ring boundary, entered through a
    smoothstep of width tau centred on phi = 1 − f_lw and left through a half one centred on the boundary itself (the
    density jump at the boundary is real: the next ring's earlywood starts at 0). Its mean over a ring is
    latewood_mean = f_lw − 3 tau / 32 (the half ramp's deficit)."""
    f, tau = plank.latewood_frac, plank.latewood_tau
    phi = np.asarray(phi, float)
    return _smooth01(0.5 + (phi - (1.0 - f)) / tau) * _smooth01(0.5 + (1.0 - phi) / tau)


def latewood_mean(plank: Plank):
    """the mean of L over a ring: f_lw − 3 tau / 32."""
    return plank.latewood_frac - 3.0 * plank.latewood_tau / 32.0


def latewood_profile(phi, plank: Plank):
    """L~(phi) = L(phi) − mean(L): the centred latewood profile the ring displacement uses (zero mean, so no net volume)."""
    return latewood(phi, plank) - latewood_mean(plank)


def earlywood(phi, plank: Plank):
    """1 − L(phi): the earlywood attribute, 0 to 1."""
    return 1.0 - latewood(phi, plank)


def drying_strain(phi, plank: Plank):
    """eps(phi) = eps_t (1 + (r_eps − 1) L(phi)): the tangential drying strain of the ring layer at phi [m/m]; the
    latewood shrinks r_eps times the earlywood (shrinkage follows density)."""
    return plank.eps_t * (1.0 + (plank.latewood_shrink - 1.0) * latewood(phi, plank))


# ---------------------------------------------------------------- knots (positions and radii)

def knot_axes(plank: Plank):
    """each knot's axis is the radial direction e_rho at its centre (a branch grows out of the pith): [(centre, radius, axis)]."""
    out = []
    for k in plank.knot_list:
        c = np.asarray(k[:3], float)
        r = float(k[3])
        rho, theta, s = log_coords(c, plank)
        _, e_rho, _ = log_basis(theta, s, plank)
        out.append((c, r, e_rho[0]))
    return out


def knot_shift(p, plank: Plank):
    """Delta(p) = sum_k (r_k² / (2 d_k)) d_hat_k, the outward shift of the grain lines around a knot (a cylinder's
    flow displacement; clamped to r_k / 2 inside the knot). The ring field is read at p − Delta."""
    p = _pts(p)
    shift = np.zeros_like(p)
    for c, r, axis in knot_axes(plank):
        v = p - c
        d2 = v - (v @ axis)[:, None] * axis
        d = np.maximum(np.linalg.norm(d2, axis=1), r)
        shift += (r * r / (2.0 * d))[:, None] * d2 / d[:, None]
    return shift


def grain_dir(p, plank: Plank):
    """the fibre direction (unit, (N, 3)): cos(tilt) e_s + sin(tilt) e_theta (spiral grain), then the deflection of a
    flow around each knot's cylinder: v -> v + (r/d)² (v − 2 (v . d_hat) d_hat), d clamped to r inside the knot."""
    p = _pts(p)
    rho, theta, s = log_coords(p, plank)
    e_s, _, e_theta = log_basis(theta, s, plank)
    v = math.cos(plank.grain_tilt) * e_s + math.sin(plank.grain_tilt) * e_theta
    for c, r, axis in knot_axes(plank):
        w = p - c
        d2 = w - (w @ axis)[:, None] * axis
        d = np.maximum(np.linalg.norm(d2, axis=1), r)
        dhat = d2 / d[:, None]
        v = v + (r / d)[:, None] ** 2 * (v - 2.0 * np.sum(v * dhat, axis=1)[:, None] * dhat)
    return v / np.linalg.norm(v, axis=1)[:, None]


def ring_normal(rho_c, s, theta, plank: Plank):
    """g = grad n / |grad n| (unit, (N, 3)): the ring surface's normal, e_rho + (k_t − w N_pith g'/g) e_s, normalised;
    N_pith = rings from the pith, g' = dg/ds. The bend's own O(kappa rho) term is left out."""
    e_s, e_rho, _ = log_basis(theta, s, plank)
    tilt = plank.log_taper - ring_width(rho_c, s, plank) * rings_from_pith(rho_c, s, plank) \
        * ring_drift_derivative(s, plank) / ring_drift(s, plank)
    g = e_rho + tilt[..., None] * e_s
    return g / np.linalg.norm(g, axis=1)[:, None]


# ---------------------------------------------------------------- 3. the sawing

def saw_angle_of(n_face, e_rho, e_theta):
    """beta = atan2(|n_f . e_rho|, |n_f . e_theta|) in [0, pi/2]: the angle between a face's normal (projected into the
    cross-section plane) and the ring tangent at the point; pi/2 plain sawn, 0 quarter sawn. n_face (3,) or (N, 3),
    e_rho and e_theta (3,) or (N, 3), broadcast against each other."""
    n_f = np.asarray(n_face, float)
    n_f = n_f / np.linalg.norm(n_f, axis=-1, keepdims=True)
    n_f, e_rho, e_theta = np.broadcast_arrays(n_f, np.asarray(e_rho, float), np.asarray(e_theta, float))
    return np.arctan2(np.abs(np.sum(n_f * e_rho, axis=-1)), np.abs(np.sum(n_f * e_theta, axis=-1)))


def ring_face_angle(beta):
    """alpha = pi/2 − beta: the angle of the rings to the face, the trade's quantity (0 to 30 plain, 30 to 60 rift, 60 to 90 quarter)."""
    return math.pi / 2 - np.asarray(beta, float)


def saw_figure(beta):
    """'flat' (cathedral) for beta >= 60 deg, 'rift' for 30 < beta < 60 deg, 'quarter' (stripes) for beta <= 30 deg."""
    b = float(beta)
    if b >= SAW_FLAT_MIN:
        return 'flat'
    if b > SAW_QUARTER_MAX:
        return 'rift'
    return 'quarter'


def plank_saw_angle(plank: Plank):
    """the plank's own saw angle: the attribute if given, else beta of the +y wide face at the centre."""
    if plank.saw_angle is not None:
        return float(plank.saw_angle)
    _, e_rho, e_theta = log_basis(*log_coords(np.zeros(3), plank)[1:], plank)
    return float(saw_angle_of(plank.up_local, e_rho, e_theta)[0])


def grain_line_family(x, cone_radius_N, face_distance, taper):
    """the grain line of one ring on a face parallel to the axis: z_N(x) = ± sqrt((R_N − k_t x)² − d²), R_N the ring's
    cone radius at x = 0, d the pith's distance from the face (NaN where the ring does not reach the face). d >> 0 is the
    plain sawn face (cathedral branches), d = 0 the quarter sawn face (two straight lines z = ±(R_N − k_t x))."""
    x = np.asarray(x, float)
    u = cone_radius_N - taper * x
    z2 = u * u - face_distance ** 2
    z = np.sqrt(np.where(z2 > 0, z2, np.nan))
    return np.stack([z, -z])


def face_grain_map(p, n_face, plank: Plank):
    """per point of a face with normal n_f: the log coordinates, the ring number and phase (read around the knots),
    the latewood, the ring normal, the grain-line direction (g x n_f: where the ring surfaces meet the face), the
    face's saw angle and figure, the fibre direction and the end-grain flag."""
    p = _pts(p)
    n_f = _unit(n_face)
    rho, theta, s = log_coords(p - knot_shift(p, plank), plank)
    _, e_rho, e_theta = log_basis(theta, s, plank)
    rho_c = cone_radius(rho, s, plank)
    n_ring = ring_number(rho_c, s, plank)
    phi = _frac(n_ring + plank.ring_phase0)
    g = ring_normal(rho_c, s, theta, plank)
    line = np.cross(g, n_f)
    line = line / np.maximum(np.linalg.norm(line, axis=1)[:, None], 1e-12)
    beta = saw_angle_of(n_f, e_rho, e_theta)
    gd = grain_dir(p, plank)
    return dict(rho=rho, theta=theta, s=s, ring_radius=rho_c, ring_number=n_ring, ring_phase=phi,
                latewood=latewood(phi, plank), earlywood=earlywood(phi, plank), ring_normal=g, grain_line=line,
                saw_angle=beta, figure=[saw_figure(b) for b in np.atleast_1d(beta)], grain_dir=gd,
                end_grain=end_grain(np.repeat(n_f[None], len(p), 0), gd))


# ---------------------------------------------------------------- 4. the attributes per point or face

def end_grain(n_faces, grain_dirs, angle=END_GRAIN_ANGLE):
    """1 where the face normal is within `angle` of the fibre direction (arccos |n . g| <= angle), else 0."""
    n = _pts(n_faces)
    g = _pts(grain_dirs)
    cosg = np.abs(np.sum(n * g, axis=1)) / np.maximum(np.linalg.norm(n, axis=1) * np.linalg.norm(g, axis=1), 1e-12)
    return (np.arccos(np.clip(cosg, -1.0, 1.0)) <= angle).astype(float)


def end_grain_soft(n_faces, grain_dirs):
    """the soft ramp of the end-grain threshold: 1 within 10 degrees of the grain, 0.5 at 20, 0 from 30."""
    n = _pts(n_faces)
    g = _pts(grain_dirs)
    cosg = np.abs(np.sum(n * g, axis=1)) / np.maximum(np.linalg.norm(n, axis=1) * np.linalg.norm(g, axis=1), 1e-12)
    gamma = np.arccos(np.clip(cosg, -1.0, 1.0))
    return _smooth01((END_GRAIN_ANGLE + END_GRAIN_SOFT - gamma) / (2.0 * END_GRAIN_SOFT))


def end_distance(p, plank: Plank):
    """the distance to the nearer end of the plank along its length: L/2 − |x| [m]."""
    return plank.L / 2 - np.abs(_pts(p)[:, 0])


def exposure(p, n_faces, plank: Plank):
    """exposure(p) = clamp01(w_end e_end + w_up max(0, n_f . up) + w_side max(0, n_f . weather)) in [0, 1]: e_end is the
    larger of the soft end-grain ramp and exp(−d_end / T), the water that enters the ends."""
    p = _pts(p)
    n_f = _pts(n_faces)
    e_end = np.maximum(end_grain_soft(n_f, grain_dir(p, plank)), np.exp(-end_distance(p, plank) / plank.T))
    w_end, w_up, w_side = plank.exposure_weights
    up, wd = np.asarray(plank.up_local, float), np.asarray(plank.weather_local, float)
    return np.clip(w_end * e_end + w_up * np.maximum(0.0, n_f @ up) + w_side * np.maximum(0.0, n_f @ wd), 0.0, 1.0)


def attributes(p, n_faces, plank: Plank):
    """the stored per-point attributes of section 4 as a dict of arrays: ring_phase, ring_radius, ring_number, grain_dir,
    end_grain, earlywood, latewood, exposure, saw_angle (of the face each point belongs to)."""
    p, n_f = _pts(p), _pts(n_faces)
    rho, theta, s = log_coords(p - knot_shift(p, plank), plank)
    rho_c = cone_radius(rho, s, plank)
    phi = ring_phase(rho_c, s, plank)
    _, e_rho, e_theta = log_basis(theta, s, plank)
    gd = grain_dir(p, plank)
    return dict(ring_phase=phi, ring_radius=rho, ring_number=ring_number(rho_c, s, plank), ring_cone_radius=rho_c,
                grain_dir=gd, end_grain=end_grain(n_f, gd), earlywood=earlywood(phi, plank),
                latewood=latewood(phi, plank), exposure=exposure(p, n_f, plank),
                saw_angle=saw_angle_of(n_f, e_rho, e_theta))


# ---------------------------------------------------------------- 5. the surface displacement

def _hash3(ij, seed):
    """a splitmix-style integer hash of lattice cells -> uniform in [−1, 1] (translation invariant, like a noise texture)."""
    ij = np.asarray(ij, np.int64).reshape(-1, 3)
    with np.errstate(over='ignore'):                      # uint64 arithmetic wraps by design
        h = (ij[:, 0].astype(np.uint64) * np.uint64(0x9E3779B185EBCA87)) ^ (ij[:, 1].astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)) \
            ^ (ij[:, 2].astype(np.uint64) * np.uint64(0x165667B19E3779F9)) ^ (np.uint64(seed & 0xFFFFFFFFFFFFFFFF) * np.uint64(0x27D4EB2F165667C5))
        h ^= h >> np.uint64(29); h *= np.uint64(0xBF58476D1CE4E5B9); h ^= h >> np.uint64(32)
        h *= np.uint64(0x94D049BB133111EB); h ^= h >> np.uint64(31)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53) * 2.0 - 1.0


def value_noise(q, seed, octaves=((1.0, 1.0), (2.0, 0.5))):
    """seeded trilinear value noise (smoothstep interpolation) in [−1, 1] at q (N, 3): one lattice value per unit cell,
    octaves ((frequency, amplitude)); the reference for a Noise Texture node."""
    q = _pts(q)
    out, total = np.zeros(len(q)), 0.0
    for freq, amp in octaves:
        qq = q * freq
        i = np.floor(qq).astype(np.int64)
        t = qq - i
        t = t * t * (3.0 - 2.0 * t)
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                    out += amp * w * _hash3(i + [dx, dy, dz], seed)
        total += amp
    return out / total


def fibre_coords(p, plank: Plank):
    """q = (s / (0.05 scale), d / scale, u / scale): the grain-stretched coordinates of the fibre noise, scale across
    the grain `fibre_scale`, the along-grain coordinate shrunk by FIBRE_STRETCH (features 20 times longer along the grain)."""
    p = _pts(p)
    rho, theta, s = log_coords(p, plank)
    k = plank.fibre_scale
    return np.stack([s / (FIBRE_STRETCH * k), rho * np.cos(theta) / k, rho * np.sin(theta) / k], 1)


def check_angles(plank: Plank):
    """the K radial planes the checks lie in: theta_k spread over the plank's angular span as seen from the pith, one
    per `check_spacing` of width, jittered by the seed."""
    corners = np.array([[x, y, z] for x in (-plank.L / 2, plank.L / 2) for y in (-plank.T / 2, plank.T / 2) for z in (-plank.W / 2, plank.W / 2)])
    theta = log_coords(corners, plank)[1]
    # the span is taken around the centre's angle so that it never straddles +-pi
    centre = float(log_coords(np.zeros(3), plank)[1][0])
    theta = centre + np.angle(np.exp(1j * (theta - centre)))
    lo, hi = float(theta.min()), float(theta.max())
    K = max(1, int(round(plank.W / plank.check_spacing)))
    rng = np.random.default_rng(plank.seed)
    jitter = rng.uniform(-0.25, 0.25, K) * (hi - lo) / K
    theta_k = centre + np.angle(np.exp(1j * (lo + (np.arange(K) + 0.5) / K * (hi - lo) + jitter - centre)))
    return theta_k


def check_width_at(plank: Plank, beta=None):
    """w_check (c_q + (1 − c_q) sin beta): the half-width of a check grows with the ring angle beta [m]."""
    b = plank_saw_angle(plank) if beta is None else beta
    return plank.check_width * (plank.check_floor + (1.0 - plank.check_floor) * math.sin(b))


def check_field(p, n_faces, plank: Plank):
    """C(p) in [0, 1]: sum over the K radial planes of a V-groove in the tangential distance d_k = rho sin(theta − theta_k)
    (half-width w_check(beta)), times the opening drying exp(−d_end / lambda_c), times the face weight
    m_face = max(end-grain ramp, sin² beta_face) (checks show on end grain and on plain sawn faces, not on a quarter
    sawn face). The groove's apparent width on a face is w_check / sqrt(1 − (n_f . e_theta_k)²) by the geometry."""
    p, n_f = _pts(p), _pts(n_faces)
    rho, theta, s = log_coords(p, plank)
    _, e_rho, e_theta = log_basis(theta, s, plank)
    lam = plank.T if plank.check_length is None else plank.check_length
    opening = plank.drying * np.exp(-end_distance(p, plank) / lam)
    beta_face = saw_angle_of(n_f, e_rho, e_theta)
    m_face = np.maximum(end_grain_soft(n_f, grain_dir(p, plank)), np.sin(beta_face) ** 2)
    half = check_width_at(plank)
    field = np.zeros(len(p))
    for th_k in check_angles(plank):
        d_k = rho * np.sin(theta - th_k)
        field = field + np.maximum(0.0, 1.0 - np.abs(d_k) / half)
    return field * opening * m_face


def knot_bulge(p, plank: Plank):
    """sum_k B_k(p), B_k = (1 − (d_perp / r_k)²)² inside the knot's radius (a compact dome, C¹ at its edge), 0 outside."""
    p = _pts(p)
    out = np.zeros(len(p))
    for c, r, axis in knot_axes(plank):
        v = p - c
        d2 = v - (v @ axis)[:, None] * axis
        x2 = np.sum(d2 * d2, axis=1) / (r * r)
        out += np.where(x2 < 1.0, (1.0 - x2) ** 2, 0.0)
    return out


def displacement(p, n_faces, plank: Plank):
    """D(p) along the face normal, outward positive [m]: A_ring L~(phi) + A_fibre noise(q) − A_check C(p) + A_knot sum_k B_k.
    Returns a dict with the total and the four terms; |term| <= its amplitude."""
    p, n_f = _pts(p), _pts(n_faces)
    rho, theta, s = log_coords(p - knot_shift(p, plank), plank)
    rho_c = cone_radius(rho, s, plank)
    ring = plank.A_ring * latewood_profile(ring_phase(rho_c, s, plank), plank)
    fibre = plank.A_fibre * value_noise(fibre_coords(p, plank), plank.seed)
    check = -plank.A_check * check_field(p, n_f, plank)
    knot = plank.A_knot * knot_bulge(p, plank)
    return dict(D=ring + fibre + check + knot, ring=ring, fibre=fibre, check=check, knot=knot)


# ---------------------------------------------------------------- 6. the damage

def _radial_groove(p, theta_plane, half_width, plank: Plank):
    rho, theta, _ = log_coords(p, plank)
    return np.maximum(0.0, 1.0 - np.abs(rho * np.sin(theta - theta_plane)) / np.maximum(half_width, 1e-12))


def damage_split(p, plank: Plank, theta_plane=None):
    """a drying split in the radial plane theta_s (default: through the plank's centre): its half-width
    w_s(p) = split_width (drying) (eps(phi) / eps_t) exp(−d_end / lambda_s) [m]: along grain_dir, open in proportion to
    the drying strain of the ring layer at phi and closing from the end inward over lambda_s (four thicknesses). Returns
    (half_width, groove) with the groove a V-profile in the tangential distance from the plane."""
    p = _pts(p)
    if theta_plane is None:
        theta_plane = float(log_coords(np.zeros(3), plank)[1][0])
    rho, theta, s = log_coords(p - knot_shift(p, plank), plank)
    lam = 4 * plank.T if plank.split_length is None else plank.split_length
    eps = drying_strain(ring_phase(cone_radius(rho, s, plank), s, plank), plank)
    width = plank.split_width * plank.drying * (eps / plank.eps_t) * np.exp(-end_distance(p, plank) / lam)
    return width, _radial_groove(p, theta_plane, width, plank) * (width > 0)


def damage_blow(p, plank: Plank, p_hit, energy=1.0, radius=0.03, n_faces=None):
    """a blow at p_hit of normalised energy: the chip depth c(p) = chip_depth energy earlywood(p) m_ring exp(−(|p − p_hit| / r)²)
    [m], m_ring = 1 − sin beta_face (full on end grain and on quarter sawn faces, none on plain sawn): earlywood chips
    where the rings meet the face at a steep angle."""
    p = _pts(p)
    n_f = _pts(n_faces if n_faces is not None else plank.up_local)
    att = dict(attributes(p, n_f, plank))
    beta_face = np.where(att['end_grain'] > 0.5, 0.0, att['saw_angle'])
    m_ring = 1.0 - np.sin(beta_face)
    fall = np.exp(-np.sum((p - np.asarray(p_hit, float)) ** 2, axis=1) / radius ** 2)
    return plank.chip_depth * energy * att['earlywood'] * m_ring * fall


def damage_nail(p, plank: Plank, p_nail, n_face, load=1.0, d_nail=0.0035):
    """a nail of diameter d_nail driven at p_nail into the face of normal n_face under a normalised load:
    crush(p) = nail_crush load (1 − L(phi)) exp(−(|p − p_nail| / (1.5 d_nail))²) [m] (the head crushes the earlywood);
    split(p) = (half-width, groove) of a crack in the tangential plane of the ring boundary nearest the nail,
    half-width nail_split_width load S((2 beta_0 − beta) / beta_0) over the ring angle beta of the plank (full when
    beta <= beta_0 = 15 deg, none from 30 deg: quarter sawn faces split along the rings, plain sawn do not), running
    nail_split_length along the grain from the nail with a linear taper."""
    p, n_f = _pts(p), _unit(n_face)
    att = dict(attributes(p, n_f, plank))
    crush = plank.nail_crush * load * (1.0 - att['latewood']) * np.exp(-np.sum((p - np.asarray(p_nail, float)) ** 2, axis=1) / (1.5 * d_nail) ** 2)
    beta = plank_saw_angle(plank)
    b0 = plank.nail_split_angle
    m = float(_smooth01((2 * b0 - beta) / b0))
    half = plank.nail_split_width * load * m
    rho_n, theta_n, s_n = log_coords(np.asarray(p_nail, float)[None] - knot_shift(np.asarray(p_nail, float)[None], plank), plank)
    rho_cn, s_n = cone_radius(rho_n, s_n, plank)[0], s_n[0]
    w_n = ring_width(rho_cn, s_n, plank)
    boundary = rho_cn - float(ring_phase(rho_cn, s_n, plank)) * w_n   # the ring boundary just inside the nail (earlywood side)
    rho_c = att['ring_cone_radius']
    along = np.clip(1.0 - np.abs(log_coords(p, plank)[2] - s_n) / plank.nail_split_length, 0.0, 1.0)
    groove = np.maximum(0.0, 1.0 - np.abs(rho_c - boundary) / max(half, 1e-12)) * (along * m > 0)
    return crush, half * np.ones(len(p)), groove


def damage_rot(p, plank: Plank, years, moisture, temp_C=20.0, n_faces=None):
    """the rot depth R(p, t) = rot_rate t f_T m(MC) earlywood exposure v(angle) [m]: proportional to the earlywood, the
    exposure and the moisture (none below 20 percent MC, full from the fibre saturation point 30 percent), doubling per
    10 degrees (rot_Q10, referenced to 20 degrees), and advancing along the grain: v = 1 + (rot_along − 1)(n_f . g)² is
    the front's speed ratio for a face (end grain rots rot_along times faster than face grain)."""
    p = _pts(p)
    n_f = _pts(n_faces if n_faces is not None else plank.up_local)
    att = dict(attributes(p, n_f, plank))
    m_mc = _smooth01((moisture - 0.20) / (FSP - 0.20))
    f_T = float(np.clip(plank.rot_Q10 ** ((temp_C - 20.0) / 10.0), 0.0, 3.0))
    cosg = np.abs(np.sum(n_f * att['grain_dir'], axis=1))
    v = 1.0 + (plank.rot_along - 1.0) * cosg ** 2
    return plank.rot_rate * years * f_T * m_mc * att['earlywood'] * att['exposure'] * v


def weathering_grey(p, plank: Plank, years, n_faces=None):
    """grey(p, t) = exposure (1 − exp(−t / tau_g)) (1 − 0.3 L): the weathering grey-scale 0 to 1, following the exposure
    and the latewood mask (the latewood ridges stay darker)."""
    p = _pts(p)
    n_f = _pts(n_faces if n_faces is not None else plank.up_local)
    att = dict(attributes(p, n_f, plank))
    return att['exposure'] * (1.0 - math.exp(-years / plank.grey_years)) * (1.0 - 0.3 * att['latewood'])


def weathering_erosion(p, plank: Plank, years, n_faces=None):
    """e(p, t) = erode_rate t exposure (1 − 0.5 L) [m]: the surface lost to weathering, earlywood at erode_rate
    (0.06 mm a year at full exposure), latewood at half."""
    p = _pts(p)
    n_f = _pts(n_faces if n_faces is not None else plank.up_local)
    att = dict(attributes(p, n_f, plank))
    return plank.erode_rate * years * att['exposure'] * (1.0 - 0.5 * att['latewood'])


# ---------------------------------------------------------------- 7. the volumes

def box_surface(length, width, thickness, n_per_face=1):
    """the six faces of the plank's box: (points, normals, areas), n_per_face sample points per face (the face centre
    repeated, or a regular grid when n > 1) with the face's area shared among its points."""
    L, W, T = length, width, thickness
    pts, nrm, area = [], [], []
    for axis, sign, ext_a, ext_b in ((0, 1, W, T), (0, -1, W, T), (1, 1, L, T), (1, -1, L, T), (2, 1, L, W), (2, -1, L, W)):
        half = (L, W, T)
        k = int(round(math.sqrt(n_per_face)))
        g = (np.arange(k) + 0.5) / k - 0.5
        a, b = np.meshgrid(g, g)
        a, b = a.ravel(), b.ravel()
        face = np.zeros((len(a), 3))
        face[:, axis] = sign * half[axis] / 2
        others = [i for i in range(3) if i != axis]
        face[:, others[0]] = a * ext_a
        face[:, others[1]] = b * ext_b
        n = np.zeros(3); n[axis] = sign
        pts.append(face); nrm.append(np.repeat(n[None], len(a), 0)); area.append(np.full(len(a), ext_a * ext_b / len(a)))
    return np.concatenate(pts), np.concatenate(nrm), np.concatenate(area)


def volumes(length, width, thickness, displacement=None, areas=None, cutter_field=None, cell_volume=None):
    """section 7: V0 = L W T; with the mean displacement offset V = V0 + sum_f D_f A_f (the surface integral of the
    displacement, first order in D: the error is bounded by the edge and corner terms, 4 D² (L + W + T) + 8 D³ for a
    uniform offset); V_removed = the integral of the cutter field sum_i c_i ΔV (and, from a damage displacement, the
    integral of its inward part sum_f max(0, −D_f) A_f)."""
    L, W, T = float(length), float(width), float(thickness)
    V0 = L * W * T
    area = 2.0 * (L * W + L * T + W * T)
    out = dict(V0=V0, area=area, D_mean=0.0, V=V0, removed_by_displacement=0.0, removed_by_cutter=0.0, V_removed=0.0)
    if displacement is not None:
        D = np.asarray(displacement, float).ravel()
        A = np.full(len(D), area / len(D)) if areas is None else np.asarray(areas, float).ravel()
        out['D_mean'] = float(np.sum(D * A) / np.sum(A))
        out['V'] = V0 + float(np.sum(D * A))
        out['removed_by_displacement'] = float(np.sum(np.maximum(0.0, -D) * A))
    if cutter_field is not None:
        c = np.asarray(cutter_field, float).ravel()
        dv = (np.asarray(cell_volume, float).ravel() if np.ndim(cell_volume) else np.full(len(c), float(cell_volume))) if cell_volume is not None else np.ones(len(c))
        out['removed_by_cutter'] = float(np.sum(np.clip(c, 0.0, 1.0) * dv))
    out['V_removed'] = out['removed_by_displacement'] + out['removed_by_cutter']
    return out
