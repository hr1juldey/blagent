"""The digest: one line per object, in reading order (top of frame first).
Numbers carry units. No screenshot is needed to know the scene."""
from __future__ import annotations

import math


def _camera_frame(pos, yaw_deg, pitch_deg):
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    fwd = [math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p)]
    up0 = [0.0, 0.0, 1.0]
    right = [up0[1] * fwd[2] - up0[2] * fwd[1], up0[2] * fwd[0] - up0[0] * fwd[2], up0[0] * fwd[1] - up0[1] * fwd[0]]
    n = math.sqrt(sum(x * x for x in right)); right = [x / n for x in right]
    fwd = [right[1] * up0[2] - right[2] * up0[1], right[2] * up0[0] - right[0] * up0[2], right[0] * up0[1] - right[1] * up0[0]]
    upv = [fwd[1] * right[2] - fwd[2] * right[1], fwd[2] * right[0] - fwd[0] * right[2], fwd[0] * right[1] - fwd[1] * right[0]]
    return fwd, right, upv


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def digest(scene: dict) -> str:
    cam = scene["camera"]
    f_px = cam["lens_mm"] * cam["res"][1] / cam["sensor_mm"]
    fwd, right, upv = _camera_frame(cam["pos"], cam["yaw_deg"], cam["pitch_deg"])
    eye = cam["pos"]
    floor_z = scene.get("floor_z", 0.0)

    rows = []
    for o in scene["objects"]:
        if "bbox" not in o:
            f = o.get("frame", [0,0,0])
            o = {**o, "bbox": [f[0], f[1], f[2], f[0], f[1], f[2]]}
        lo, hi = o["bbox"][:3], o["bbox"][3:]
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]
        w = [c[i] - eye[i] for i in range(3)]
        d = _dot(w, fwd)
        if d <= 1e-6:
            rows.append((9e9, 0, f"{o['name']} (behind the camera)"))
            continue
        px = cam["res"][0] / 2 + _dot(w, right) * f_px / d
        py = cam["res"][1] / 2 - _dot(w, upv) * f_px / d
        pts = []
        for vx in (lo[0], hi[0]):
            for vy in (lo[1], hi[1]):
                for vz in (lo[2], hi[2]):
                    vv = [vx - eye[0], vy - eye[1], vz - eye[2]]
                    dd = _dot(vv, fwd)
                    if dd > 1e-6:
                        pts.append((cam["res"][0] / 2 + _dot(vv, right) * f_px / dd,
                                    cam["res"][1] / 2 - _dot(vv, upv) * f_px / dd))
        if pts:
            x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
            y0, y1 = min(q[1] for q in pts), max(q[1] for q in pts)
        else:
            x0 = x1 = y0 = y1 = 0.0
        R = cam["res"]
        pxs = [max(0, min(R[0], int(math.floor(x0)))), max(0, min(R[0], int(math.ceil(x1))))]
        pys = [max(0, min(R[1], int(math.floor(y0)))), max(0, min(R[1], int(math.ceil(y1))))]
        size = [hi[i] - lo[i] for i in range(3)]
        gap = lo[2] - floor_z
        if gap < 0.01:
            rel = "rests_on: floor"
        elif gap < 2.0:
            rel = f"floating (gap to floor {int(round(gap * 1000))} mm)"
        else:
            rel = f"hangs (gap to floor {int(round(gap * 1000))} mm)"
        line = (f"{o['name']}  x {o['frame'][0]:.2f} y {o['frame'][1]:.2f} z {o['frame'][2]:.2f} m  "
                f"{size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f} m  {o.get('material', '?')}  "
                f"{rel}  px {pxs[0]},{pys[0]},{pxs[1]},{pys[1]}")
        rows.append((py, px, line))
    rows.sort(key=lambda r: (r[0], r[1]))
    out = [f"scene: {len(scene['objects'])} objects; camera lens {cam['lens_mm']:.0f} mm at {cam['pos']} {cam['res'][0]}x{cam['res'][1]} px"]
    out += [r[2] for r in rows]
    return "\n".join(out)


def look(client) -> str:
    """Run the extraction script in Blender through the bridge client, digest the result."""
    import json
    raw = client.run_script(
        "eye_scene",
        "import json\n"
        "def _box(o):\n"
        "    m = o.bound_box\n"
        "    return [min(c[0] for c in m), min(c[1] for c in m), min(c[2] for c in m),\n"
        "            max(c[0] for c in m), max(c[1] for c in m), max(c[2] for c in m)]\n"
        "cam = bpy.context.scene.camera\n"
        "print(json.dumps({'objects': [{'name': o.name, 'frame': list(o.matrix_world.translation) + list(o.rotation_euler),\n"
        "    'bbox': _box(o), 'material': o.data.materials[0].name if o.data and o.data.materials else ''} for o in bpy.data.objects]})")
    s = json.loads(raw)
    cam = s.get("camera") or {"lens_mm": 30.0, "sensor_mm": 36.0, "res": [675, 899],
                             "pos": [0, -4, 1.5], "yaw_deg": 0.0, "pitch_deg": 0.0}
    s["camera"] = cam
    s.setdefault("floor_z", 0.0)
    return digest(s)
