"""Camera and geometry solved together, on the room folder's own files (model_parts.json, cameras.json,
measurements_<frame>.json, bindings.json). One least squares: every mass dimension, and each camera held near its grid
solve by priors, against the PIXELS of the readings. It returns the number, its error, or "no frame shows this".

  python -m blagent.smith.geosolve ROOM bind               propose bindings.json: each reading -> the nearest built feature
  python -m blagent.smith.geosolve ROOM table              measured against built, per dimension and per reading
  python -m blagent.smith.geosolve ROOM apply [--camera]   a new parts version, only if the readings agree better and
                                                           no two masses newly run into each other (--camera: refine every camera
                                                           but the squarest one)

binding {frame, feature, mass, kind: foot | top | eave | apex | edge, element (optional: v0..v7 or e0..e11)}
No name of any house is in this file."""
import argparse
import json
import os
import pathlib
import sys

import numpy as np

from blagent.smith import gridcam
from blagent.smith.room import geom

DIMS = ('x', 'y', 'z', 'w', 'd', 'h')
EDGES = [(0, 4), (4, 6), (2, 6), (0, 2), (1, 5), (5, 7), (1, 3), (3, 7), (0, 1), (4, 5), (6, 7), (2, 3)]
KINDS = dict(foot=['v0', 'v2', 'v4', 'v6'], top=['v1', 'v3', 'v5', 'v7'], apex=['v1', 'v3', 'v5', 'v7'],
             eave=['v0', 'v2', 'v4', 'v6'], edge=[f'e{i}' for i in range(12)])
ROOFS = ('roof_slab', 'gable')
# how far a grid-solved camera may honestly move: focal length (fraction), centre (m), rotation (rad)
CAM_SIGMA = np.array([0.03, 0.3, 0.3, 0.15, 0.025, 0.025, 0.025])


# ---- the parts file <-> boxes (the same mapping as ControlMesh.from_parts)
def keys_of(p):
    """(param of w, param of d, param of h); None where the dimension is fixed"""
    yaw = p.get('yaw', 0)
    if p['asset'] == 'mass':
        return 'w', 'd', 'h'
    if p['asset'] in ROOFS:
        s = 'span' if 'span' in p['params'] else None
        return ('length', s, 'rise') if yaw == 0 else (s, 'length', 'rise')
    if p['asset'] == 'stair':
        return ('run', 'width', 'rise') if yaw in (0, 180) else ('width', 'run', 'rise')
    return None, None, None


def dims_of(p):
    w, d, h = (p['params'].get(k, 0.2) if k else 1.0 for k in keys_of(p))
    return [p['at'][0], p['at'][1], p['at'][2], w, d, h]


def write_dims(p, v):
    p['at'] = [round(float(x), 3) for x in v[:3]]
    for k, x in zip(keys_of(p), v[3:]):
        if k:
            p['params'][k] = round(float(x), 3)


def corners(v):
    x, y, z, w, d, h = v
    return np.array([(x + w * (((i >> 2) & 1) - .5), y + d * (((i >> 1) & 1) - .5), z + h * (i & 1)) for i in range(8)])


def points(p, v, element):
    """the world point(s) an element names; a roof's top vertices are its ridge ends"""
    V = corners(v)
    if p['asset'] in ROOFS:
        V[1::2, 1 if v[3] >= v[4] else 0] = v[1] if v[3] >= v[4] else v[0]
    i = int(element[1:])
    return V[[i]] if element[0] == 'v' else V[list(EDGES[i])]


# ---- cameras
def rotation(r):
    a = float(np.linalg.norm(r))
    if a < 1e-12:
        return np.eye(3)
    k = r / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def camera(c, delta=None):
    cam = gridcam.GridCam(c['f'], c['pp'], c['axes'], c.get('height', 0.0))
    if 'centre' in c:
        cam.C = np.array(c['centre'], float)
    if delta is not None:
        cam.f *= 1 + delta[0]
        cam.C = cam.C + delta[1:4]
        cam.R = rotation(delta[4:]) @ cam.R
    return cam


def residual(cam, part, v, ob):
    P, px = points(part, v, ob['element']), np.array(ob['px'], float)
    if len(P) == 1:
        return cam.project(P[0]) - px
    a, b = cam.project(P[0]), cam.project(P[1])
    t = (b - a) / (np.linalg.norm(b - a) or 1)
    return np.array([t[0] * (px - a)[1] - t[1] * (px - a)[0]])


# ---- the room folder
def readings(room):
    """{(frame, feature): (px, px tolerance)} from every measurements_<frame>.json"""
    out = {}
    for f in sorted(pathlib.Path(room).glob('measurements_*.json')):
        T = json.loads(f.read_text())
        frame = T.get('frame') or f.stem[len('measurements_'):]
        for group in ('floor', 'heights', 'gables'):
            for name, r in T.get(group, {}).items():
                out[(frame, name)] = (r['px'], float(T.get('px_tol', 4.0)), dict(floor='foot', heights='top', gables='apex')[group])
    return out


def load(room):
    room = pathlib.Path(room)
    parts = json.loads((room / 'model_parts.json').read_text())
    cams = json.loads((room / 'cameras.json').read_text())
    cams = {k: v for k, v in cams.items() if isinstance(v, dict) and {'f', 'pp', 'axes'} <= set(v)}
    path = room / 'bindings.json'
    return parts, cams, readings(room), json.loads(path.read_text()) if path.exists() else []


def observations(parts, cams, reads, bindings):
    by = {p['id']: p for p in parts}
    out, skipped = [], []
    for b in bindings:
        r = reads.get((b['frame'], b['feature']))
        if r is None or b['frame'] not in cams or b['mass'] not in by:
            skipped.append(f'{b["frame"]}:{b["feature"]}->{b["mass"]}')
            continue
        px, sigma, _ = r
        p = by[b['mass']]
        cam = camera(cams[b['frame']])
        # which corner: the one whose projection is nearest, decided ONCE so the solver cannot hop between corners
        element = b.get('element') or min(KINDS[b['kind']], key=lambda e: np.linalg.norm(residual(cam, p, dims_of(p), dict(element=e, px=px))))
        out.append(dict(frame=b['frame'], feature=b['feature'], mass=b['mass'], element=element, px=px, sigma=sigma))
    return out, skipped


def bind(parts, cams, reads, limit=60.0):
    """each reading to the nearest built feature of its kind, nearer masses first on a tie; review before trusting"""
    out = []
    for (frame, name), (px, _, kind) in sorted(reads.items()):
        if frame not in cams:
            continue
        cam, found = camera(cams[frame]), []
        for p in parts:
            for e in KINDS[kind]:
                P = points(p, dims_of(p), e)[0]
                q = cam.R.T @ (P - cam.C)
                if q[2] > 0 and (kind != 'apex' or p['asset'] in ROOFS):
                    found.append((float(np.linalg.norm(cam.project(P) - px)), float(q[2]), p['id'], e))
        if found:
            d, _, mass, e = min(found, key=lambda t: (round(t[0] / 3), t[1]))
            if d <= limit:
                out.append(dict(frame=frame, feature=name, mass=mass, kind=kind, element=e, distance_px=round(d, 1)))
    return out


# ---- the joint solve
def anchor(cams, frames):
    """the camera that is held: the squarest grid solve. Without one held, two refined cameras share any error between them"""
    def off(f):
        square = cams[f].get('square') or (cams[f].get('report') or {}).get('square')
        return (abs(square - 1) if square else 1.0, f)
    return min(frames, key=off)


def solve(parts, cams, obs, free_cameras=False, iterations=40):
    """Levenberg-Marquardt over dims and cameras with priors. -> dict(dims, sigma, seen, cameras (deltas))"""
    by = {p['id']: p for p in parts}
    ids = sorted({o['mass'] for o in obs})
    frames = sorted({o['frame'] for o in obs}) if free_cameras else []
    n = 6 * len(ids)
    start = np.concatenate([np.array([dims_of(by[m]) for m in ids], float).reshape(-1), np.zeros(7 * len(frames))])
    fixed = np.zeros(len(start), bool)
    if frames:
        a = n + 7 * frames.index(anchor(cams, frames))
        fixed[a:a + 7] = True
    for i, m in enumerate(ids):
        k = keys_of(by[m])
        for j in range(3):
            fixed[6 * i + 3 + j] = k[j] is None
        if by[m].get('adopted'):                       # the owner's hand outranks a reading
            fixed[6 * i:6 * i + 6] = True
    grounded = [6 * i + 2 for i, m in enumerate(ids) if abs(by[m]['at'][2]) <= 0.004 and not fixed[6 * i + 2]]
    prior = np.concatenate([np.full(n, 30.0), np.tile(CAM_SIGMA, len(frames))])
    idx = np.nonzero(~fixed)[0]

    def data(x):
        out = []
        for o in obs:
            d = x[n + 7 * frames.index(o['frame']):][:7] if frames else None
            v = x[6 * ids.index(o['mass']):][:6]
            out.extend(residual(camera(cams[o['frame']], d), by[o['mass']], v, o) / o['sigma'])
        return np.array(out + [(x[i] - start[i]) / 0.01 for i in grounded])

    def full(p):
        x = start.copy()
        x[idx] = p
        return x

    def linear(p):
        x = full(p)
        r = data(x)
        J = np.zeros((len(r), len(p)))
        for j, i in enumerate(idx):
            y = x.copy()
            y[i] += 1e-6
            J[:, j] = (data(y) - r) / 1e-6
        return r, J

    def cost(p):
        e = np.concatenate([data(full(p)), (p - start[idx]) / prior[idx]])
        return float(e @ e)

    p, lam = start[idx].copy(), 1e-3
    for _ in range(iterations):
        r, J = linear(p)
        J = np.concatenate([J, np.diag(1 / prior[idx])])
        r = np.concatenate([r, (p - start[idx]) / prior[idx]])
        A = J.T @ J
        step = np.linalg.solve(A + lam * np.diag(np.diag(A)), -J.T @ r)
        if cost(p + step) < cost(p):
            p, lam = p + step, lam / 3
        else:
            lam *= 10
        if np.linalg.norm(step) < 1e-7:
            break
    # what do the DATA (plus, for cameras, their priors) fix? a mass number with a null direction is unknown
    r, J = linear(p)
    cam_rows = np.diag(np.where(idx >= n, 1 / prior[idx], 0.0))
    J = np.concatenate([J, cam_rows[idx >= n]])
    scale = np.linalg.norm(J, axis=0)
    scale[scale == 0] = 1
    U, sv, Vt = np.linalg.svd(J / scale, full_matrices=False)
    good = sv > sv.max() * 1e-5 if len(sv) else sv > 0
    seen_free = 1 - (Vt[good] ** 2).sum(0) < 1e-4
    chi = max(1.0, float(np.sqrt(r @ r / max(len(r) - good.sum(), 1))))
    sig_free = np.sqrt(((Vt[good].T / sv[good]) ** 2).sum(1)) / scale * chi
    x, sigma, seen = start.copy(), np.full(len(start), np.inf), np.zeros(len(start), bool)
    seen[idx], sigma[idx] = seen_free, sig_free
    x[idx] = np.where(seen_free | (idx >= n), p, start[idx])
    return dict(dims={m: x[6 * i:6 * i + 6] for i, m in enumerate(ids)}, sigma={m: sigma[6 * i:6 * i + 6] for i, m in enumerate(ids)},
                seen={m: seen[6 * i:6 * i + 6] for i, m in enumerate(ids)}, cameras={f: x[n + 7 * i:n + 7 * i + 7] for i, f in enumerate(frames)})


# ---- table and gate
def miss(parts, cams, obs, deltas=None):
    by = {p['id']: p for p in parts}
    return [float(np.linalg.norm(residual(camera(cams[o['frame']], (deltas or {}).get(o['frame'])), by[o['mass']], dims_of(by[o['mass']]), o))) for o in obs]


def rows(parts, sol):
    by = {p['id']: p for p in parts}
    out = []
    for m, v in sol['dims'].items():
        for j, k in enumerate(DIMS):
            if not sol['seen'][m][j]:
                continue
            built, s = dims_of(by[m])[j], float(sol['sigma'][m][j])
            out.append(dict(mass=m, dim=k, measured=round(float(v[j]), 3), built=round(built, 3), diff=round(built - float(v[j]), 3),
                            sigma=round(s, 3), fix=abs(built - v[j]) > max(0.02, 2 * s) and s < 0.4))
    return sorted(out, key=lambda r: (not r['fix'], -abs(r['diff']) / max(r['sigma'], 0.01)))


def overlaps(parts):
    bodies = [geom.box(p['id'], corners(dims_of(p))[0], corners(dims_of(p))[7]) for p in parts if p['asset'] == 'mass']
    return {(r['a'], r['b']) for r in geom.check(bodies) if r['gap_mm'] < -5}


def apply(room, free_cameras=False):
    """-> (message, applied). Every faulty number moves together, or nothing does."""
    doc, cams, reads, bindings = load(room)
    parts = doc['parts']
    obs, _ = observations(parts, cams, reads, bindings)
    if not obs:
        return 'no bound readings: run "bind" first', False
    sol = solve(parts, cams, obs, free_cameras)
    new = json.loads(json.dumps(parts))
    by = {p['id']: p for p in new}
    changed = []
    for r in rows(parts, sol):
        if r['fix']:
            v = dims_of(by[r['mass']])
            v[DIMS.index(r['dim'])] = r['measured']
            write_dims(by[r['mass']], v)
            changed.append(f'{r["mass"]}.{r["dim"]} {r["built"]}->{r["measured"]}')
    before, after = np.mean(miss(parts, cams, obs)), np.mean(miss(new, cams, obs, sol['cameras']))
    if after > before - 0.05 or (not changed and not free_cameras):
        return f'nothing applied: the readings would not agree better ({before:.1f} -> {after:.1f} px)', False
    worse = overlaps(new) - overlaps(parts)
    if worse:
        return 'nothing applied: it would run ' + ', '.join(f'{a} into {b}' for a, b in sorted(worse)[:3]), False
    for name, d in sol['cameras'].items():
        if not d.any():
            continue                                        # the anchor
        cam = camera(cams[name], d)
        cams[name].update(f=cam.f, axes=cam.R.tolist(), centre=cam.C.tolist(), height=float(cam.C[2]), refined=True)
    doc['parts'] = new
    doc['version'] = doc.get('version', 1) + 1
    doc['note'] = doc.get('note', '') + f'; geosolve: {len(changed)} numbers from the readings'
    room = pathlib.Path(room)
    files = [('model_parts.json', doc)]
    if sol['cameras']:
        files.append(('cameras.json', {**json.loads((room / 'cameras.json').read_text()), **cams}))
    for name, data in files:
        (room / (name + f'.v{doc["version"] - 1}')).write_text((room / name).read_text())        # the way back
        (room / (name + '.tmp')).write_text(json.dumps(data, indent=1))
        os.replace(room / (name + '.tmp'), room / name)
    return f'applied v{doc["version"]}: {before:.1f} -> {after:.1f} px; ' + ', '.join(changed[:8]), True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('room')
    ap.add_argument('command', choices=['bind', 'table', 'apply'])
    ap.add_argument('--camera', action='store_true')
    a = ap.parse_args(argv)
    doc, cams, reads, bindings = load(a.room)
    if a.command == 'bind':
        out = pathlib.Path(a.room) / 'bindings.json'
        if out.exists():
            sys.exit('bindings.json exists; delete it to propose again')
        got = bind(doc['parts'], cams, reads)
        out.write_text(json.dumps(got, indent=1))
        print(f'{len(got)} of {len(reads)} readings bound -> {out}\n' + '\n'.join(f'  {b["frame"]} {b["feature"]} -> {b["mass"]} {b["element"]} ({b["distance_px"]} px)' for b in got))
    elif a.command == 'apply':
        message, ok = apply(a.room, a.camera)
        print(message)
        sys.exit(0 if ok else 1)
    else:
        obs, skipped = observations(doc['parts'], cams, reads, bindings)
        if not obs:
            sys.exit('no bound readings: run "bind" first')
        sol = solve(doc['parts'], cams, obs, a.camera)
        table = rows(doc['parts'], sol)
        d = miss(doc['parts'], cams, obs)
        width = 2 * next(iter(cams.values()))['pp'][0]
        print(f'{len(obs)} readings, mean miss {np.mean(d):.1f} px (about {100 * np.mean(d) / width:.2f}% of the frame), {sum(r["fix"] for r in table)} numbers to fix'
              + (f', {len(skipped)} bindings skipped' if skipped else ''))
        for r in [r for r in table if r['fix']][:12]:
            print(f'  {r["mass"]}.{r["dim"]} built {r["built"]} measured {r["measured"]} +-{r["sigma"]}')
        for o, px in sorted(zip(obs, d), key=lambda t: -t[1])[:5]:
            print(f'  reading {o["frame"]} {o["feature"]} on {o["mass"]} misses by {px:.0f} px')
        for f, delta in sol['cameras'].items():
            print(f'  camera {f}: f {100 * delta[0]:+.1f}%, moved {np.linalg.norm(delta[1:4]):.2f} m, turned {np.degrees(np.linalg.norm(delta[4:])):.2f} deg')
        unknown = sum(int((~v).sum()) for v in sol['seen'].values())
        if unknown:
            print(f'  {unknown} numbers of the bound masses are shown by no reading (left as built)')


if __name__ == '__main__':
    main()
