"""Camera fit by Gauss-Newton on SAM2-mask targets and 3D anchors (master prompt section 5.7).
Input: a JSON shot file (out/film/targets/KFxx_fit.json):
  {"lens": 50.0, "image": [1344, 756],
   "guess": {"C": [x, y, z], "yaw": 180.0, "pitch": 0.0},
   "anchors": [{"name": "...", "world": [x, y, z], "target_px": [px, py], "sigma": 2.0}, ...],
   "horizon": {"row_px": 300.0, "sigma": 2.0},
   "known": [{"name": "...", "metres": 2.0, "px": 580.0, "distance_anchor": 0, "sigma": 3.0}],
   "bounds": {"pitch": [-45, 45], "z_min": 0.0}}
Writes the fitted camera (C, yaw, pitch) and the trace; prints one FIT line.
Usage: .venv/bin/python scripts/film_fit_cam.py out/film/targets/KF07_fit.json [--apply]
--apply (with six.venv bpy): not here; application to the .blend is done by the camera table in film_cameras_v2.py.
"""
import sys, json, math
import numpy as np

W, H = 1344, 756

def basis(yaw_deg, pitch_deg):
    y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    # Blender camera: R = Rz(yaw) Rx(90 + pitch); forward = R @ (0,0,-1), right = R @ (1,0,0), up = R @ (0,1,0)
    fwd = np.array([-math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])
    right = np.array([math.cos(y), math.sin(y), 0.0])
    up = np.cross(right, fwd) * -1.0
    return fwd, right, up

def project(P, C, yaw, pitch, lens):
    fwd, right, up = basis(yaw, pitch)
    d = np.asarray(P, float) - np.asarray(C, float)
    zc = d @ fwd
    if abs(zc) < 1e-6: zc = 1e-6
    fpx = lens / 36.0 * W
    u = 0.5 + (d @ right) / zc * fpx / W
    v = 0.5 + (d @ up) / zc * fpx / H
    return np.array([u * W, v * H]), zc

def horizon_row(yaw, pitch, lens):
    fpx = lens / 36.0 * W
    return 0.5 * H + math.tan(math.radians(pitch)) * fpx   # FR-025: measured in Blender (pitch +2.42 -> horizon row 416, i.e. 0.5 + tan p)

def residuals(x, shot):
    C = x[:3]; yaw = x[3]; pitch = x[4]; lens = shot['lens']
    r = []
    for a in shot.get('anchors', []):
        px, zc = project(a['world'], C, yaw, pitch, lens)
        sig = a.get('sigma', 2.0)
        r.extend([(px[0] - a['target_px'][0]) / sig, (px[1] - a['target_px'][1]) / sig])
    if 'horizon' in shot:
        h = shot['horizon']; r.append((horizon_row(yaw, pitch, lens) - h['row_px']) / h.get('sigma', 2.0))
    for kn in shot.get('known', []):
        a = shot['anchors'][kn.get('distance_anchor', 0)]
        px, zc = project(a['world'], C, yaw, pitch, lens)
        pp, _ = project(np.asarray(a['world']) + np.array([0, 0, kn['metres']]), C, yaw, pitch, lens)
        size_px = abs(pp[1] - px[1])
        r.append((size_px - kn['px']) / kn.get('sigma', 3.0))
    return np.array(r)

def solve(shot, iters=40):
    x = np.array(shot['guess']['C'] + [shot['guess']['yaw'], shot['guess']['pitch']], float)
    lam = 1e-2
    r = residuals(x, shot); E = float(r @ r)
    trace = [{'it': 0, 'cost': E, 'x': x.tolist()}]
    for it in range(1, iters + 1):
        J = np.zeros((len(r), 5))
        for j in range(5):
            h = 1e-4 * (10.0 if j < 3 and False else 1.0)
            dx = np.zeros(5); dx[j] = h if j < 3 else 1e-4
            J[:, j] = (residuals(x + dx, shot) - r) / dx[j]
        A = J.T @ J + lam * np.eye(5); g = J.T @ r
        step = -np.linalg.solve(A, g)
        xn = x + step
        b = shot.get('bounds', {})
        if 'pitch' in b: xn[4] = min(max(xn[4], b['pitch'][0]), b['pitch'][1])
        rn = residuals(xn, shot); En = float(rn @ rn)
        if En < E:
            x, r, E = xn, rn, En; lam = max(lam * 0.3, 1e-9)
        else:
            lam *= 10.0
            if lam > 1e6: break
        trace.append({'it': it, 'cost': E, 'x': x.tolist(), 'max_res_px': float(np.max(np.abs(r)) * 2.0) if len(r) else 0.0})
        if abs(step).max() < 1e-6: break
    # Jacobian conditioning at the solution
    J = np.zeros((len(r), 5))
    for j in range(5):
        dx = np.zeros(5); dx[j] = 1e-4 if j < 3 else 1e-4
        J[:, j] = (residuals(x + dx, shot) - r) / dx[j]
    sv = np.linalg.svd(J, compute_uv=False)
    return x, E, trace, sv

def main():
    shot = json.load(open(sys.argv[1]))
    x, E, trace, sv = solve(shot)
    out = {'C': x[:3].tolist(), 'yaw': float(x[3]), 'pitch': float(x[4]), 'cost': E, 'singular_values': sv.tolist(), 'trace': trace[-3:]}
    json.dump(out, open(sys.argv[1].replace('_fit.json', '_fit_result.json'), 'w'), indent=1)
    print('FIT C=(%.3f, %.3f, %.3f) yaw=%.2f pitch=%.2f cost=%.3f sv=%s' % (x[0], x[1], x[2], x[3], x[4], E, np.round(sv, 1)))
    print('TRACE', json.dumps(trace[-3:]))

if __name__ == '__main__':
    main()
