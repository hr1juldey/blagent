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
                events.append({"order": order,
                               "delay_s": float(np.median(
                                   path[lands] + d[lands]) / SPEED_OF_SOUND),
                               "energy_8band": frac.tolist()})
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
