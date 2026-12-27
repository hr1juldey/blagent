"""two_view.py: the second reading (owner, 27 Dec 2026: "a second hero from another direction is the cross-check the
single photo never had"). The blockout's three dimensions come from frame one; frame two contributes a camera position
and nothing else: no box is pointed again.

    PYTHONPATH=src python scripts/two_view.py SPEC PHOTO2 --yaw1 216.5 --yaw2 226.3 --region 60 100 1560 990 [--render SCENE.blend OUT.png]

The thing's mass in frame two: the bright connected region inside the viewport region (the floor and the background
of a rendered-mode viewport are dark; the built thing is lit). The blockout's analytic boxes (the harness's own
place.solve and builders, no Blender) are turned about the vertical by the gizmo's yaw difference between the frames
(a level view both times; f and H from the first frame's record), then projected with the harness camera for a grid
of camera positions; the position with the best overlap of the projected silhouette with the mass is frame two's.
With --render, the saved scene is opened, its objects turned by the yaw difference, the camera set to the fitted
position, and one render written. Prints the fit: the position, the overlap, the mass's box, the silhouette's box.
"""
import argparse, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from blagent.smith import parts, place
from blagent.smith.camera import Camera


def mass_mask(gray, region, thr=95):
    x0, y0, x1, y1 = region; m = gray[y0:y1, x0:x1] > thr
    for _ in range(3):                                               # opening: the bright grid lines are thin, the thing is not
        e = m.copy()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1): e &= np.roll(np.roll(m, dr, 0), dc, 1)
        m = e
    for _ in range(3):
        d = m.copy()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1): d |= np.roll(np.roll(m, dr, 0), dc, 1)
        m = d
    h, w = m.shape; seen = np.zeros_like(m); best = (0, None)
    for r in range(0, h, 2):
        for c in range(0, w, 2):
            if not m[r, c] or seen[r, c]: continue
            stack = [(r, c)]; seen[r, c] = True; n = 0; px = []
            while stack:
                a, b = stack.pop(); n += 1; px.append((a, b))
                for p, q in ((a - 1, b), (a + 1, b), (a, b - 1), (a, b + 1)):
                    if 0 <= p < h and 0 <= q < w and m[p, q] and not seen[p, q]:
                        seen[p, q] = True; stack.append((p, q))
            if n > best[0]: best = (n, px)
    out = np.zeros((gray.shape[0], gray.shape[1]), bool)
    if best[1]:
        for a, b in best[1]: out[a + y0 - 1:a + y0 + 2, b + x0 - 1:b + x0 + 2] = True     # the 2-px scan, dilated back
    return out


def corners3d(spec, cam, R):
    _, rows = place.solve(cam, R, spec); ctx = {'room': R, 'depth': {}, 'steps': {}}
    cs = []
    for it in spec['items']:
        if it['kind'] == 'stairs' or 'place' not in it: continue
        for b in place.build_boxes(parts.PARTS[it['kind']]['fn'], cam, it, ctx):
            cs += [(x, y, z) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
    return np.array(cs) if cs else np.zeros((0, 3))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('spec'); ap.add_argument('photo2'); ap.add_argument('--yaw1', type=float, required=True)
    ap.add_argument('--yaw2', type=float, required=True); ap.add_argument('--region', nargs=4, type=int, required=True)
    ap.add_argument('--thr', type=int, default=95); ap.add_argument('--render', nargs=2); ap.add_argument('--out', default='')
    a = ap.parse_args(); spec = json.load(open(a.spec)); cam = Camera(**spec['camera'])
    from blagent.smith.build import room_dims
    R = room_dims(cam, spec['room']); C = corners3d(spec, cam, R)
    g = np.asarray(Image.open(a.photo2).convert('L')); mass = mass_mask(g, a.region, a.thr)
    ys, xs = np.nonzero(mass); mbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None
    dth = math.radians(a.yaw2 - a.yaw1); c, s = math.cos(dth), math.sin(dth)
    # turn the boxes about the vertical (the camera looks along +y for both frames), then search the camera's ground position
    Ct = np.stack([c * C[:, 0] - s * C[:, 1], s * C[:, 0] + c * C[:, 1], C[:, 2]], 1)
    x0, y0, x1, y1 = a.region; W, H = g.shape[1], g.shape[0]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    best = None
    for dx in np.arange(-8, 8.01, 0.5):
        for dy in np.arange(-8, 8.01, 0.5):
            cam2 = Camera(W, H, cam.f, cx, cy, cam.z)
            u = cx + (Ct[:, 0] - dx) * cam2.f / np.maximum(Ct[:, 1] - dy, 0.05); v = cy - (Ct[:, 2] - cam2.z) * cam2.f / np.maximum(Ct[:, 1] - dy, 0.05)
            sil = np.zeros_like(mass); uu, vv = u[(u > 0) & (u < W) & (v > 0) & (v < H)], v[(u > 0) & (u < W) & (v > 0) & (v < H)]
            if len(uu) < 4: continue
            hull = Image.new('1', (W, H)); ImageDraw.Draw(hull).polygon(list(zip(uu.tolist(), vv.tolist())), fill=1); sil = np.asarray(hull, bool)
            iou = float((sil & mass).sum() / max(1, (sil | mass).sum()))
            if best is None or iou > best[0]: best = (iou, float(dx), float(dy), sil)
    iou, dx, dy, sil = best
    sys.path.insert(0, os.path.dirname(__file__))
    result = dict(photo2=a.photo2, yaw1=a.yaw1, yaw2=a.yaw2, camera2=dict(x=dx, y=dy, H=cam.z, f=cam.f, vx=cx, vy=cy), overlap=round(iou, 3),
                  mass_box=mbox, silhouette_box=[int(np.nonzero(sil)[1].min()), int(np.nonzero(sil)[0].min()), int(np.nonzero(sil)[1].max()), int(np.nonzero(sil)[0].max())])
    print(json.dumps(result))
    if a.out: json.dump(result, open(a.out, 'w'), indent=1)
    if a.render:
        import bpy
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.render[0])); sc = bpy.context.scene
        for ob in sc.objects:                                           # turn the built thing about the vertical by the yaw difference
            x, y = ob.location.x, ob.location.y; ob.location.x, ob.location.y = c * x - s * y, s * x + c * y
            ob.rotation_euler.z += dth
        cd = sc.camera.data; cd.lens = cam.f * 36.0 / W                  # the focal length in pixels on the full frame: lens on a 36 mm sensor
        camob = sc.camera; camob.location = (dx, dy, cam.z); camob.rotation_euler = (math.radians(90), 0, 0)   # level, looking along +y
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
        sc.render.filepath = os.path.abspath(a.render[1]); bpy.ops.render.render(write_still=True); print('render', a.render[1])


if __name__ == '__main__':
    main()
