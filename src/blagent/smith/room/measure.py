"""Measure a reference frame into metres: pixel readings (a JSON file per frame, read on zoomed crops) through that frame's
solved camera (smith.gridcam). Floor points = the ray meets z = 0; heights over a foot; gable points on a wing's end plane.
The readings file: {"feet": {name: [x, y]}, "heights": {name: [foot_name, [x, y]]}, "planes": {name: [foot_name, "front"|"end"]},
"gables": {name: [plane_name, [x, y]]}, "derived": {...expressions...}} (derived computed by the caller's rules below).
Usage: PYTHONPATH=src .venv/bin/python -m blagent.smith.room.measure k_1380 [readings.json]  -> out/room/measurements_<frame>.json"""
import json, sys, pathlib
import numpy as np
from blagent.smith import gridcam
ROOM = pathlib.Path(__file__).resolve().parents[4] / 'out' / 'room'

def load_cam(frame):
    d = json.load(open(ROOM / 'cameras.json'))[frame]
    return gridcam.GridCam(d['f'], d['pp'], d['axes'], d['height']), d

def measure(frame, readings):
    cam, d = load_cam(frame)
    def foot(px): return np.array(cam.on('z', 0, px), float)
    def over(f, px): return float(cam.height_over(f, px))
    def on_plane(px, P0, u):
        n = np.array([-u[1], u[0], 0.0]); n /= np.linalg.norm(n); r = cam.ray(px); return cam.C + ((P0 - cam.C) @ n) / (r @ n) * r
    T = dict(frame=frame, camera=dict(f=round(d['f'], 1), pp=d['pp'], height=round(d['height'], 2), square=d.get('report', {}).get('square')), floor={}, heights={}, planes={}, gables={})
    for k, px in readings['feet'].items():
        p = foot(px); T['floor'][k] = dict(px=px, m=[round(float(v), 2) for v in p[:2]])
    for k, (f, px) in readings['heights'].items():
        T['heights'][k] = dict(px=px, over=f, z=round(over(foot(readings['feet'][f]), px), 2))
    F = {k: foot(v) for k, v in readings['feet'].items()}
    for k, (a, b, kind) in readings.get('planes', {}).items():          # a plane through foot a, along a->b ('front') or across it ('end')
        u = F[b] - F[a]; u[2] = 0
        if kind == 'end': u = np.array([-u[1], u[0], 0.0])
        T['planes'][k] = dict(through=a, dir=[round(float(v), 3) for v in (u / np.linalg.norm(u))], _P0=F[a], _u=u)
    for k, (pl, px) in readings.get('gables', {}).items():
        P = T['planes'][pl]; p = on_plane(px, P['_P0'], P['_u']); T['gables'][k] = dict(px=px, plane=pl, xyz=[round(float(v), 2) for v in p], _p=p)
    for P in T['planes'].values(): P.pop('_P0', None); P.pop('_u', None)
    for g in T['gables'].values(): g.pop('_p', None)
    return T

def derived(T, rules):
    """distances between floor points, heights, gable widths: computed from the table by named rules"""
    out = {}
    fl = {k: np.array(v['m'] + [0.0]) for k, v in T['floor'].items()}; ga = {k: np.array(v['xyz']) for k, v in T['gables'].items()}
    for name, rule in rules.items():
        kind, args = rule[0], rule[1:]
        if kind == 'dist': out[name] = round(float(np.linalg.norm((fl[args[0]] - fl[args[1]])[:2])), 2)
        elif kind == 'z': out[name] = T['heights'][args[0]]['z']
        elif kind == 'gwidth': out[name] = round(float(np.linalg.norm((ga[args[0]] - ga[args[1]])[:2])), 2)
        elif kind == 'gz': out[name] = round(float(ga[args[0]][2]), 2)
        elif kind == 'rise': out[name] = round(float(ga[args[0]][2] - ga[args[1]][2]), 2)
        elif kind == 'pitch': out[name] = round(float(np.degrees(np.arctan2(ga[args[0]][2] - ga[args[1]][2], np.linalg.norm((ga[args[0]] - ga[args[1]])[:2])))), 1)
    return out

if __name__ == '__main__':
    frame = sys.argv[1]; rd = json.load(open(sys.argv[2] if len(sys.argv) > 2 else ROOM / f'readings_{frame}.json'))
    T = measure(frame, rd); T['derived'] = derived(T, rd.get('rules', {})); T['notes'] = rd.get('notes', '')
    out = ROOM / f'measurements_{frame}.json'; out.write_text(json.dumps(T, indent=1)); print(json.dumps(T['derived'])); print('->', out)
