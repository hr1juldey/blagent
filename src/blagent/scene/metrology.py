"""Where a photo pixel meets the floor, for a camera whose intrinsics and height are known.
This is the perspective half of MAGE (arXiv 2612.17342): the relative geometry comes from vanishing points
or a solved camera; the scale comes from rulers through blagent.eido.ruler_scale.ruler_scale_gate.
23 Dec: depth by eye was the day's main placement fault; this function replaces it."""
import math


def floor_point(u, v, f, cx, cy, h_cam, pitch_deg, roll_deg=0.0):
    """Camera at height h_cam (m) above the floor, pitched DOWN by pitch_deg, rolled by roll_deg about its axis.
    f, cx, cy in pixels of the photo. Returns (forward_m, right_m, range_m) of the floor point the pixel sees,
    or None when the pixel is at or above the horizon."""
    p, r = math.radians(pitch_deg), math.radians(roll_deg)
    du, dv = (u - cx) / f, -(v - cy) / f                 # camera frame: x right, y up, z forward
    du, dv = du * math.cos(r) - dv * math.sin(r), du * math.sin(r) + dv * math.cos(r)
    x = du
    y = dv * math.cos(p) - math.sin(p)                   # pitched down: the forward axis dips below level
    z = dv * math.sin(p) + math.cos(p)
    if y >= -1e-9:
        return None
    t = -h_cam / y
    return (round(t * z, 4), round(t * x, 4), round(t * math.sqrt(x * x + y * y + z * z), 4))


def camera_from_shift(lens_mm, sensor_mm, width_px, height_px, shift_x, shift_y):
    """Blender's lens and shifts (shift in sensor-WIDTH units) to pixel intrinsics."""
    f = lens_mm / sensor_mm * width_px
    return {"f": f, "cx": width_px / 2 - shift_x * width_px, "cy": height_px / 2 + shift_y * width_px}
