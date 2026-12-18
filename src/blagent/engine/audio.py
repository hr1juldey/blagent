"""Ray-traced audio kernel v0 (owner order 18 Dec: sound is math).

Geometry in, impulse responses out — the 2018 Just4RIR precedent's
algorithm (arXiv 1811.05784) re-implemented as engine code:
  rays from a source (Fibonacci sphere), vectorized Moller-Trumbore
  ray-triangle intersection, specular reflection, per-octave-band
  energy loss (1 - alpha_band) on each hit (SOUND SHADING), events
  collected on the listener sphere -> banded impulse response.

Honest v0 scope: numpy, no BVH yet (fine for room-scale meshes of a
few thousand triangles at 100k rays), direct + early reflections.
The listener is the CAMERA (owner: the camera has the microphone).
Speakers are the sources. Blender data comes in through meshes_from_
bridge(); the kernel itself is pure math (no bpy import) so it tests
offline against ANALYTIC ground truth (image-source delays in a box).
"""
from __future__ import annotations

from typing import Optional

import numpy as np

SPEED_OF_SOUND = 343.0
N_BANDS = 8


def fibonacci_sphere(n: int) -> np.ndarray:
    i = np.arange(n)
    phi = np.pi * (3.0 - np.sqrt(5.0))
    y = 1.0 - (2.0 * i + 1.0) / n
    r = np.sqrt(np.maximum(0.0, 1.0 - y * y))
    theta = phi * i
    return np.stack([r * np.cos(theta), y, r * np.sin(theta)], axis=1)


def ray_triangle(origins, dirs, v0, v1, v2, eps=1e-9):
    """Vectorized Moller-Trumbore: origins/dirs (N,3) vs ONE triangle
    (v0,v1,v2) (3,). Returns (t, hit_mask, barycentric u,v)."""
    e1 = v1 - v0
    e2 = v2 - v0
    p = np.cross(dirs, e2[None, :])
    det = np.einsum("ij,ij->i", p, e1[None, :].repeat(len(dirs), axis=0))
    hit = np.abs(det) > eps
    t = np.full(len(dirs), np.inf)
    u = np.zeros(len(dirs))
    v = np.zeros(len(dirs))
    if hit.any():
        inv = 1.0 / det[hit]
        o = origins[hit]
        d = dirs[hit]
        pv = p[hit]
        s = o - v0
        uu = np.einsum("ij,ij->i", pv, s) * inv
        q = np.cross(s, e1[None, :].repeat(len(s), axis=0))
        vv = np.einsum("ij,ij->i", q, d) * inv
        ok = (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (
            np.einsum("ij,ij->i", q, e2[None, :].repeat(len(s), axis=0))
            * inv > eps)
        tt = np.einsum("ij,ij->i", q, e2[None, :].repeat(len(s), axis=0)) * inv
        idx = np.where(hit)[0][ok]
        t[idx] = tt[ok]
        u[idx] = uu[ok]
        v[idx] = vv[ok]
    return t, hit, u, v


class MeshScene:
    """Triangles + per-face 8-band absorption (the sound materials)."""

    def __init__(self, verts, faces, face_absorption):
        self.verts = np.asarray(verts, dtype=float)
        self.faces = np.asarray(faces, dtype=int)
        self.abs = np.asarray(face_absorption, dtype=float)
        assert self.faces.shape[1] == 3
        assert self.abs.shape == (len(self.faces), N_BANDS)

    def intersect(self, origins, dirs):
        """Nearest triangle hit for each ray: (t, face_idx)."""
        best_t = np.full(len(dirs), np.inf)
        best_f = np.full(len(dirs), -1, dtype=int)
        for fi, (a, b, c) in enumerate(self.faces):
            v0, v1, v2 = self.verts[a], self.verts[b], self.verts[c]
            t, hit, _, _ = ray_triangle(origins, dirs, v0, v1, v2)
            closer = t < best_t
            best_t[closer] = t[closer]
            best_f[closer] = fi
        return best_t, best_f

    def reflect(self, dirs, face_idx, best_t):
        """Specular reflection off the hit face normals."""
        a = self.faces[face_idx]
        n = np.cross(self.verts[a[:, 1]] - self.verts[a[:, 0]],
                     self.verts[a[:, 2]] - self.verts[a[:, 0]])
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        d = dirs - 2.0 * np.einsum("ij,ij->i", dirs, n)[:, None] * n
        return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True),
                              1e-12)


class AudioRayTracer:
    """Sources + listener + mesh -> banded impulse response events."""

    def __init__(self, mesh: MeshScene, n_rays: int = 50000,
                 max_reflections: int = 3, listener_radius: float = 0.15):
        self.mesh = mesh
        self.n_rays = n_rays
        self.max_ref = max_reflections
        self.r_listener = listener_radius

    def impulse_response(self, source, listener):
        """Trace; return list of {delay_s, energy_8band} events hitting
        the listener sphere (direct + reflected paths)."""
        source = np.asarray(source, dtype=float)
        listener = np.asarray(listener, dtype=float)
        dirs = fibonacci_sphere(self.n_rays)
        origins = np.repeat(source[None, :], self.n_rays, axis=0)
        energy = np.ones((self.n_rays, N_BANDS)) / self.n_rays
        path = np.zeros(self.n_rays)
        events = []
        for order in range(self.max_ref + 1):
            # listener-sphere crossing BEFORE the next surface hit
            t_hit, face_idx = self.mesh.intersect(origins, dirs)
            rel = listener - origins
            proj = np.einsum("ij,ij->i", dirs, rel)
            to_center = np.linalg.norm(rel, axis=1)
            perp2 = to_center ** 2 - proj ** 2
            enters = (proj > 0) & (perp2 < self.r_listener ** 2)
            d = proj + np.sqrt(np.maximum(
                self.r_listener ** 2 - perp2, 0.0))
            lands = enters & (d < t_hit)
            if lands.any():
                frac = energy[lands].sum(axis=0)
                dirs_hit = dirs[lands]
                # mean arrival DIRECTION (points from listener back
                # along the ray) — the binaural tier's input for ITD/
                # ILD; unit vector, robust to cancellation by median
                # per axis.
                med_dir = np.median(dirs_hit, axis=0)
                n = np.linalg.norm(med_dir)
                if n < 1e-9:
                    med_dir = dirs_hit.mean(axis=0)
                    n = np.linalg.norm(med_dir)
                # ARRIVAL-FROM direction: points from the listener
                # TOWARD where the sound came from (opposite of the
                # ray's propagation direction) — the intuitive input
                # for binaural ITD/ILD.
                arr = -med_dir / max(n, 1e-12)
                events.append({"order": order,
                               "delay_s": float(np.median(
                                   path[lands] + d[lands]) / SPEED_OF_SOUND),
                               "energy_8band": frac.tolist(),
                               "direction": arr.tolist()})
            alive = np.isfinite(t_hit)
            if not alive.any():
                break
            o = origins[alive]
            d_vec = dirs[alive]
            t = t_hit[alive]
            f = face_idx[alive]
            hit_pts = o + d_vec * t[:, None]
            new_dirs = self.mesh.reflect(d_vec, f, t)
            origins = np.concatenate([hit_pts])
            dirs = np.concatenate([new_dirs])
            path = np.concatenate([path[alive] + t])
            energy = energy[alive] * (1.0 - self.mesh.abs[f])
        return events


def box_room(size=(4.0, 5.0, 3.0), absorption=None) -> MeshScene:
    """Analytic ground truth room: 12 triangles, uniform absorption."""
    absorption = absorption if absorption is not None else np.full(
        N_BANDS, 0.1)
    w, d, h = size
    V = np.array([[0, 0, 0], [w, 0, 0], [w, d, 0], [0, d, 0],
                  [0, 0, h], [w, 0, h], [w, d, h], [0, d, h]],
                 dtype=float)
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
             (2, 3, 7, 6), (3, 0, 4, 7)]
    faces, ab = [], []
    for a, b, c, d in quads:
        faces.extend([(a, b, c), (a, c, d)])
        ab.extend([absorption, absorption])
    return MeshScene(V, np.array(faces), np.array(ab))


def image_source_delays(source, listener, size, order=1):
    """Analytic first-order reflection delays in a box (ground truth
    for the kernel test): mirror the source across each wall."""
    w, d, h = size
    s, l = np.asarray(source, float), np.asarray(listener, float)
    out = [np.linalg.norm(l - s) / SPEED_OF_SOUND]
    if order >= 1:
        mirrors = [s + np.array([2 * (0 - s[0]), 0, 0]),
                   s + np.array([2 * (w - s[0]), 0, 0]),
                   s + np.array([0, 2 * (0 - s[1]), 0]),
                   s + np.array([0, 2 * (d - s[1]), 0]),
                   s + np.array([0, 0, 2 * (0 - s[2])]),
                   s + np.array([0, 0, 2 * (h - s[2])])]
        out += [float(np.linalg.norm(l - m) / SPEED_OF_SOUND)
                for m in mirrors]
    return sorted(out)


def two_room_box(size=(8.0, 4.0, 3.0), doorway=(3.5, 0.9, 2.1, 2.1),
                 absorption=None) -> MeshScene:
    """Two rooms sharing a solid partition with a doorway hole (the
    'talking from another room' test). doorway = (wall_x, hy0, hy1,
    hz1): the hole spans y in [hy0, hy1], z from 0 (floor) to hz1."""
    absorption = absorption if absorption is not None else np.full(
        N_BANDS, 0.1)
    w, d, h = size
    wx, hy0, hy1, hz1 = doorway
    V = np.array([
        [0, 0, 0], [w, 0, 0], [w, d, 0], [0, d, 0],
        [0, 0, h], [w, 0, h], [w, d, h], [0, d, h],
        # partition outline corners
        [wx, 0, 0], [wx, d, 0], [wx, 0, h], [wx, d, h],
        # hole bottom corners (floor level)
        [wx, hy0, 0], [wx, hy1, 0],
        # hole top corners (lintel level)
        [wx, hy0, hz1], [wx, hy1, hz1],
    ], dtype=float)
    faces = [
        (0, 3, 2), (0, 2, 1),   # floor
        (4, 5, 6), (4, 6, 7),   # ceiling
        (0, 1, 5), (0, 5, 4),   # -x wall
        (1, 2, 6), (1, 6, 5),   # +x wall
        (2, 3, 7), (2, 7, 6),   # +y wall
        (3, 0, 4), (3, 4, 7),   # -y wall
        # partition, panel left of the hole (y in 0..hy0, full height)
        (8, 12, 14), (8, 14, 10),
        # partition, panel right of the hole (y in hy1..d, full height)
        (13, 9, 11), (13, 11, 15),
        # lintel above the hole (y in hy0..hy1, z in hz1..h)
        (14, 15, 11), (14, 11, 10),
    ]
    ab = np.array([absorption] * len(faces))
    return MeshScene(V, np.array(faces), ab)


def binaural_stereo(events, sr: int = 48000,
                    head_width_m: float = 0.175,
                    forward=(1.0, 0.0, 0.0), up=(0.0, 0.0, 1.0)):
    """v0.1 binaural with an EXPLICIT listener facing (owner caught
    the rotation: front was rendered right, right rendered left —
    the world x-axis was wrongly used as lateral). right = cross(
    forward, up); lateral = dot(arrival_from, right). A source at
    the listener's RIGHT lights the RIGHT ear. Front/back stays
    centered in v0 (pinnae cues come with full HRTF)."""
    f = np.asarray(forward, float)
    f = f / max(np.linalg.norm(f), 1e-12)
    u = np.asarray(up, float)
    u = u / max(np.linalg.norm(u), 1e-12)
    right = np.cross(f, u)
    right = right / max(np.linalg.norm(right), 1e-12)
    ir_len = int(max(e["delay_s"] for e in events) * sr) + int(
        0.001 * sr)
    L = np.zeros(ir_len)
    R = np.zeros(ir_len)
    itd_max = head_width_m / SPEED_OF_SOUND  # ~0.5 ms
    shadow = 10 ** (-4.0 / 20.0)  # contralateral ~4 dB
    for e in events:
        d = np.asarray(e["direction"], dtype=float)
        n = max(np.linalg.norm(d), 1e-12)
        lateral = float(np.dot(d / n, right))
        i = int(e["delay_s"] * sr)
        e_energy = float(np.mean(e["energy_8band"]))
        if lateral >= 0:     # source on the RIGHT side
            R_i = i
            L_i = i + int(itd_max * lateral * sr)
            R_g, L_g = 1.0, shadow ** abs(lateral)
        else:                # source on the LEFT side
            L_i = i
            R_i = i - int(itd_max * lateral * sr)
            L_g, R_g = 1.0, shadow ** abs(lateral)
        for idx, gain, ch in ((L_i, L_g, L), (R_i, R_g, R)):
            if 0 <= idx < len(ch):
                ch[idx] += e_energy * gain
    return L, R


def diffuse_tail(events, room_m3, mean_absorption, sr: int = 48000,
                 seed: int = 7, early_rms: float = 0.0,
                 level: float = 0.15, attack_ms: float = 25.0,
                 lp_hz: float = 4000.0):
    """Late-field reverberation. OWNER VERDICTS: (18 Dec evening) no
    start explosion -> RMS-relative gain, raised-cosine attack,
    lowpassed noise; (later) 'echo of bathroom with the mic in the
    bathroom' -> the SABINE TERM WAS WRONG: T60 = 0.161 V / (alpha *
    S), S = total surface area, not 0.161 V / alpha. The bug made
    T60 = 400 s -> clamped 0.8 s of bright reverb. mean_absorption
    is the coefficient alpha (0..1); a furnished room is ~0.35,
    a bathroom is ~0.02-0.05 — the render must choose like a set
    designer, and the listener's room is NOT a bathroom."""
    alpha = float(min(max(mean_absorption, 0.02), 0.95))
    surface = 6.0 * room_m3 ** (2.0 / 3.0)   # cube-equivalent area
    t60 = 0.161 * room_m3 / (alpha * surface)
    t60 = min(max(t60, 0.12), 1.2)
    last = max(e["delay_s"] for e in events)
    n = int((last + t60) * sr)
    if n <= 0 or early_rms <= 0.0:
        return np.zeros(1), np.zeros(1)
    rng = np.random.default_rng(seed)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    spec_l = rng.standard_normal(n // 2 + 1)
    spec_r = rng.standard_normal(n // 2 + 1)
    shelf = 1.0 / (1.0 + (freqs / max(lp_hz, 1.0)) ** 2)
    L = np.fft.irfft(spec_l * shelf, n)
    R = np.fft.irfft(spec_r * shelf, n)
    for ch in (L, R):
        ch /= max(np.std(ch), 1e-12)
    t = np.arange(n) / sr
    decay = np.where(t < last, 0.0,
                     np.exp(-6.9 * (t - last) / t60))
    attack = np.clip((t - last) / max(attack_ms / 1000.0, 1e-9),
                     0.0, 1.0)
    env = decay * (0.5 - 0.5 * np.cos(np.pi * attack))
    scale = level * early_rms
    return L * env * scale, R * env * scale


def hf_tilt(x: np.ndarray, distance_m: float, sr: int) -> np.ndarray:
    """Distance coloring for close/far (owner: 'not understandable'):
    air absorption grows with distance — a one-pole spectral tilt.
    Room-scale air loss is physically small; this encodes the
    PERCEPTUAL cue honestly (level + brightness together)."""
    if distance_m <= 1.0:
        return x
    cutoff = 8000.0 * np.exp(-(distance_m - 1.0) / 8.0)
    cutoff = max(cutoff, 800.0)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1 / sr)
    spec = spec * 1.0 / (1.0 + (freqs / max(cutoff, 1.0)) ** 2)
    return np.fft.irfft(spec, n=len(x))


def convolve_stereo(dry: np.ndarray, events, sr: int = 48000):
    L, R = binaural_stereo(events, sr=sr)
    n = len(dry)
    nfft = 1 << (n + max(len(L), len(R))).bit_length()
    sl = np.fft.rfft(dry, nfft) * np.fft.rfft(L, nfft)
    sr_ = np.fft.rfft(dry, nfft) * np.fft.rfft(R, nfft)
    left = np.fft.irfft(sl, nfft)[:n]
    right = np.fft.irfft(sr_, nfft)[:n]
    return np.stack([left, right], axis=1)


def convolve(dry: np.ndarray, events, sr: int = 48000) -> np.ndarray:
    """Banded IR -> broadband FIR (mean over bands per event, v0) and
    FFT convolution of a mono dry signal."""
    ir_len = int(max(e["delay_s"] for e in events) * sr) + 1
    ir = np.zeros(ir_len)
    for e in events:
        i = int(e["delay_s"] * sr)
        ir[i] += float(np.mean(e["energy_8band"]))
    n = len(dry) + len(ir) - 1
    nfft = 1 << (n - 1).bit_length()
    spec = np.fft.rfft(dry, nfft) * np.fft.rfft(ir, nfft)
    return np.fft.irfft(spec, nfft)[:len(dry)]
