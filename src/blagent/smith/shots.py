"""Hero shots: the harness's PRESENTATION renders, measured.

The evidence renders (clay.png, the photo-matched render.png) prove where things are. A hero shot makes the built
room worth looking at: a composed camera per beat, light that is motivated by the room's own openings, depth of
field on the close-ups, and NUMBERS per frame (subject fill, mean, dynamic range, clipping) so a shot is accepted
or refused by a gate, never by mood (26 Dec 2026: three build-log videos were cut from unlit thumbnails because
nothing measured a frame before the mux).

The geometry is pure maths and tested without Blender (tests/smith/test_shots.py): beats() chooses a camera per
beat from the spec, the room and the stairs layout; project() is the pinhole; framing() tells whether the subject
is inside the frame and how much of it it covers; measure() and gate() read a rendered frame and its coverage.
render_shots() is the bpy lane (the same in-process bpy the build uses): full_build's coloured scene, the hero
rig, one still per beat, shots.json with every number, shots.blend with the four cameras.
"""
import json
import math
import os

SENSOR_MM = 36.0
RES = (1920, 1080)                 # the film is 16:9
HERO_MEAN = (0.10, 0.42)           # sRGB luma, 0..1: darker than this is a black frame, lighter is flat
HERO_CLIP = 0.02                   # at most 2% of pixels may sit at sRGB >= 0.98 (build.CLIP_MAX)
HERO_CRUSH = 0.35                  # at most 35% of pixels may sit at luma <= 0.02
HERO_RANGE = 3.0                   # p95 / p5 luma: a grey box render reads about 1.5
TITLE_WORDS = 6                    # a caption names the beat in six words or fewer (the reference's rule)


def _n(v):
    l = math.sqrt(sum(c * c for c in v))
    return tuple(c / l for c in v) if l else (0.0, 0.0, 0.0)


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _mul(a, k):
    return tuple(x * k for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def basis(shot):
    """(forward, right, up) of the shot's camera: forward to the target, right = forward x world up, up = right x forward"""
    fwd = _n(_sub(shot['target'], shot['pos']))
    right = _n(_cross(fwd, (0.0, 0.0, 1.0)))
    up = _cross(right, fwd)
    return fwd, right, up


def project(shot, pts):
    """world points -> (nx, ny, depth): nx, ny across the frame's width and height, 0..1, ny down from the top;
    depth along the view in metres. A 36 mm sensor across the width, the lens in mm."""
    w, h = shot.get('res', RES)
    fwd, right, up = basis(shot)
    k = shot['lens'] / SENSOR_MM
    out = []
    for q in pts:
        d = _sub(q, shot['pos'])
        z = sum(a * b for a, b in zip(d, fwd))
        x = sum(a * b for a, b in zip(d, right))
        y = sum(a * b for a, b in zip(d, up))
        out.append((0.5 + (x / z) * k if z > 1e-6 else float('nan'),
                    0.5 - (y / z) * k * (w / h) if z > 1e-6 else float('nan'), z))
    return out


def _corners(b):
    return [(x, y, z) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]


def union(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), min(b[2] for b in boxes),
            max(b[3] for b in boxes), max(b[4] for b in boxes), max(b[5] for b in boxes)]


def framing(shot, boxes):
    """the subjects' boxes through the shot's camera: the projected bounding box (nx0, ny0, nx1, ny1) clipped to the
    frame, whether every corner is in front of the camera and inside the frame, and the share of the frame the
    bounding box covers (an upper bound of the true fill: the coverage render measures the real one)."""
    pts = project(shot, [c for b in boxes for c in _corners(b)])
    ok = all(0.0 <= p[0] <= 1.0 and 0.0 <= p[1] <= 1.0 for p in pts)
    raw = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    x0, y0, x1, y1 = max(raw[0], 0.0), max(raw[1], 0.0), min(raw[2], 1.0), min(raw[3], 1.0)
    fill = max(x1 - x0, 0.0) * max(y1 - y0, 0.0)
    return dict(box=[round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)], raw=[round(v, 3) for v in raw],
                inside=bool(ok), fill_estimate=round(fill, 3))


def fit(shot, inner, mode, want, tries=4):
    """put the shot's frame_box at `want` of the frame (its larger share of width or height), by measurement:
    project the box, read its share, scale, look again. mode 'dist' keeps the lens and moves the camera along its
    view line (a close-up keeps its telephoto); mode 'lens' keeps the camera where a person stands and picks the
    lens (18..135 mm). The camera never leaves the room's inner box inner = (x0, y0, z0, x1, y1, z1); when the room
    stops a 'dist' move short the lens is fitted instead. want shrinks a fifth per try while the box overflows."""
    aimed = False
    for _ in range(tries + 1):
        fr = framing(shot, [shot['frame_box']])
        share = fr['raw'][2] - fr['raw'][0], fr['raw'][3] - fr['raw'][1]
        big = max(share)
        if not _isfinite(big) or big <= 1e-6:
            break
        if fr['inside'] and abs(big - want) <= 0.05 * want:
            return shot
        fb = shot['frame_box']
        if not fr['inside'] and big <= 1.08 * want and not aimed:   # it fits but sits off centre: aim at its centre
            shot['target'] = [(fb[0] + fb[3]) / 2, (fb[1] + fb[4]) / 2, (fb[2] + fb[5]) / 2]
            aimed = True
            continue
        fwd = basis(shot)[0]
        if mode == 'dist':
            d = _dist(shot['pos'], shot['target']) * big / want
            new = _sub(shot['target'], _mul(fwd, d))
            shot['pos'] = [min(max(new[0], inner[0]), inner[3]), min(max(new[1], inner[1]), inner[4]),
                           min(max(new[2], inner[2]), inner[5])]
            if framing(shot, [shot['frame_box']])['inside']:
                return shot
            mode = 'lens'                                     # the room stopped the move: keep the camera, fit the lens
        else:
            shot['lens'] = float(min(135.0, max(18.0, shot['lens'] * want / big)))   # too big a subject: a shorter lens
            if framing(shot, [shot['frame_box']])['inside']:
                return shot
        want *= 0.8 if mode == 'lens' and shot['lens'] <= 18.0 else 1.0
    return shot


def _isfinite(v):
    return v == v and abs(v) != float('inf')


def beats(spec, R, lay, boxes, cam=None):
    """the four hero beats as camera data. Everything is read from the build: the photo camera's own eye for the
    wide shot (the lens fitted to the items), the flight's third nosing for the macro, the largest placed cloth for
    the texture shot (seen from the side the photo saw it, its lower half and what hangs around it), the door in
    the back wall's opening from the foot of the flight. Each camera is fitted to its frame_box (fit). A beat whose
    subject the build does not have is left out, never faked."""
    res = RES
    zc = cam.z if cam else 1.35
    inner = (R['left_wall'] + 0.15, 0.25, 0.3, R['right_wall'] - 0.15, R['back'] - 0.15, R.get('ceiling', 3.2) - 0.2)
    items = [it for it in spec['items'] if it['id'] in boxes and it['kind'] != 'stairs']
    out = []

    def shot(id_, title, subjects, frame_box, pos, target, lens, fstop, fill_min, mode, want):
        s = dict(id=id_, title=title, subjects=list(subjects), frame_box=[round(v, 3) for v in frame_box],
                 pos=[round(v, 3) for v in pos], target=[round(v, 3) for v in target], lens=float(lens),
                 res=list(res), fill_min=fill_min, fstop=fstop, want=want)
        fit(s, inner, mode, want)
        s['pos'], s['target'], s['lens'] = [round(v, 3) for v in s['pos']], [round(v, 3) for v in s['target']], round(s['lens'], 1)
        s['focus'] = round(_dist(s['pos'], s['target']), 3)
        return s

    if items:
        out.append(shot('hero', 'the room, built from one photo', [it['id'] for it in items],
                        [R['left_wall'], R['back'] - 0.05, 0.0, R['right_wall'], R['back'], R.get('ceiling', 3.2)],
                        (0.0, 0.0, zc), (0.0, R['back'], 1.15), 40.0, None, 0.12, 'lens', 0.95))   # the whole back wall in
    if lay:
        xc = (lay['x0'] + lay['x1']) / 2
        k = min(3, lay['n'])
        ny, nz = lay['d'] + (k - 1) * lay['tread'], k * lay['h']
        frame = [xc - 0.14, ny - 0.1, nz - 0.07, xc + 0.14, ny + 0.1, nz + 0.1]
        out.append(shot('nosing', 'the flight, nosing by nosing', ['stairs'], frame,
                        (xc, ny - 1.0, nz + 0.2), (xc, ny, nz), 85.0, 2.8, 0.45, 'dist', 0.62))
    cloths = sorted((it for it in items if it['kind'] == 'cloth'), key=lambda it: -_area(boxes[it['id']]))
    if cloths:
        c = cloths[0]
        u = union(boxes[c['id']])
        ctr = ((u[0] + u[3]) / 2, (u[1] + u[4]) / 2, (u[2] + u[5]) / 2)
        frame = [u[0] - 0.1, u[1], u[2], u[3] + 0.1, u[4], u[2] + 0.6 * (u[5] - u[2])]   # its lower folds and hem
        back = _n(_sub((0.0, 0.0, zc), ctr))                                     # from the side the photo saw it
        pos = _add(_add(ctr, _mul(back, 1.5)), (0.0, 0.0, 0.05))
        out.append(shot('cloth', 'cloth, folds and colour', [c['id']], frame, pos,
                        (ctr[0], ctr[1], u[2] + 0.3 * (u[5] - u[2])), 85.0, 2.8, 0.2, 'dist', 0.7))
    door = next((f['item'] for f in (spec.get('_feats') or []) if f.get('type') == 'door' and f.get('item') in boxes), None)
    if door:
        u = union(boxes[door])
        ctr = ((u[0] + u[3]) / 2, (u[1] + u[4]) / 2, (u[2] + u[5]) / 2)
        pos = (ctr[0], lay['d'] - 1.2, 1.25) if lay else (ctr[0], ctr[1] - 2.2, 1.25)
        out.append(shot('door', 'the doorway up the flight', [door], u, pos, ctr, 35.0, 4.0, 0.03, 'lens', 0.5))
    return out


def _area(boxes):
    u = union(boxes)
    return max(u[3] - u[0], 0.0) * max(u[5] - u[2], 0.0)


# ---------------------------------------------------------------- reading a frame
def measure(rgb, alpha=None):
    """the numbers of a rendered frame (an RGB array HxWx3, 0..1 sRGB) and of its coverage render (an HxW alpha,
    0..1: 1 where a subject pixel is): mean / p5 / p95 luma, the clipped and crushed shares, the dynamic range and
    the subjects' share of the frame."""
    import numpy as np
    a = np.asarray(rgb, np.float32)
    if a.max() > 1.5:
        a = a / 255.0
    lum = a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722
    p5, p95 = (float(v) for v in np.percentile(lum, [5, 95]))
    out = dict(mean=round(float(lum.mean()), 4), p5=round(p5, 4), p95=round(p95, 4),
               range=round(p95 / max(p5, 0.004), 2),
               clip=round(float((a.max(axis=2) >= 0.98).mean()), 4), crush=round(float((lum <= 0.02).mean()), 4))
    if alpha is not None:
        al = np.asarray(alpha, np.float32)
        if al.max() > 1.5:
            al = al / 255.0
        out['fill'] = round(float((al > 0.5).mean()), 4)
    return out


def gate(row):
    """what keeps this frame out of a film: a list of failed checks (empty: the shot passes)"""
    fails = []
    if not (HERO_MEAN[0] <= row['mean'] <= HERO_MEAN[1]):
        fails.append(f"mean {row['mean']:.3f} outside {HERO_MEAN}")
    if row['range'] < HERO_RANGE:
        fails.append(f"range {row['range']:.2f} under {HERO_RANGE} (flat light)")
    if row['clip'] > HERO_CLIP:
        fails.append(f"clip {row['clip']:.3f} over {HERO_CLIP}")
    if row['crush'] > HERO_CRUSH:
        fails.append(f"crush {row['crush']:.3f} over {HERO_CRUSH}")
    if 'fill' in row and row['fill'] < row.get('fill_min', 0.0):
        fails.append(f"fill {row['fill']:.3f} under {row.get('fill_min', 0.0)}")
    if any(math.isnan(v) for v in row.get('framing', {}).get('box', [0.0] * 4)):
        fails.append('a subject corner is behind the camera')
    if len(row.get('title', '').split()) > TITLE_WORDS:
        fails.append(f"title over {TITLE_WORDS} words")
    return fails


# ---------------------------------------------------------------- the bpy lane
def use_gpu():
    """Cycles on the GPU for the hero lane (OptiX, else CUDA, else what is there); the evidence renders keep
    whatever the build used. Returns the device type or None when the CPU stays."""
    import bpy
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL'):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            n = 0
            for d in prefs.devices:
                d.use = d.type == kind
                n += d.use
            if n:
                bpy.context.scene.cycles.device = 'GPU'
                return kind
    except Exception:
        pass
    return None


def rig(R, feats, lay):
    """motivated light on the built scene: the evidence rig's three flat area lights (build.camera_and_light) are
    turned down to ambient; a SUN enters through the room's largest CUT opening (a window on a side wall, else
    down the stair opening behind the back wall), a warm practical stands in the stair opening (else at the ceiling)
    aimed at the flight. World strength 0.35 keeps the sky in the openings without flattening the room."""
    import bpy
    from mathutils import Vector
    from blagent.smith import build, features
    sc = bpy.context.scene
    for name, w in (('sky', 14.0), ('fill', 8.0), ('under', 6.0)):
        if name in bpy.data.lights:
            bpy.data.lights[name].energy = w
    if sc.world and sc.world.use_nodes:
        bg = next((n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
        if bg:
            bg.inputs['Strength'].default_value = 0.35
    cuts = []
    for f in feats or []:
        wall = f.get('wall', 'back_wall')
        if f.get('type') == 'opening' and features.depth_m(f):
            b = f['box']
            cuts.append(((b[2] - b[0]) * (b[3] - b[1]), wall, f))
    cuts.sort(key=lambda c: -c[0])
    sun = build._tag(bpy.data.lights.new('key', 'SUN'))
    sun.energy, sun.angle, sun.color = 4.0, math.radians(2.5), (1.0, 0.96, 0.9)
    if cuts and cuts[0][1] == 'back_wall':
        d = Vector((-0.2, -1.0, -0.6))                 # from the stairwell behind the back wall, toward the room
    elif cuts and cuts[0][1] == 'right_wall':
        d = Vector((-1.0, -0.45, -0.6))                # in through the right window, from a little behind and above
    elif cuts and cuts[0][1] == 'left_wall':
        d = Vector((1.0, -0.45, -0.6))
    else:
        d = Vector((-0.3, -1.0, -0.8))                 # a sealed room: the sun only brushes the open front
    ob = build._tag(bpy.data.objects.new('key', sun))
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    top = R.get('ceiling', 3.2)
    if lay:
        xc = (lay['x0'] + lay['x1']) / 2
        loc, tgt = (xc, R['back'] + 0.4, top - 0.1), (xc, lay['d'] + 2 * lay['tread'], 0.6)
    else:
        cx, cy = (R['left_wall'] + R['right_wall']) / 2, R['back'] / 2
        loc, tgt = (cx, cy, top - 0.1), (cx, cy, 0.0)
    pr = build._tag(bpy.data.lights.new('practical', 'AREA'))
    pr.size, pr.energy, pr.color = 1.0, 150.0, (1.0, 0.9, 0.78)
    po = build._tag(bpy.data.objects.new('practical', pr))
    po.location = loc
    po.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.collection.objects.link(po)
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    return dict(key=[round(v, 3) for v in d], practical=[round(v, 3) for v in loc], through=cuts[0][1] if cuts else 'front')


def coverage(subjects, path):
    """the subjects' true share of the frame: a 25% transparent render with every other mesh hidden"""
    import bpy
    import numpy as np
    from PIL import Image
    sc = bpy.context.scene
    hidden = [ob for ob in bpy.data.objects if ob.type in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META')
              and ob.name not in subjects and not ob.hide_render]
    old = (sc.render.film_transparent, sc.cycles.samples, sc.render.resolution_percentage,
           sc.render.image_settings.color_mode, sc.view_settings.view_transform)
    try:
        for ob in hidden:
            ob.hide_render = True
        sc.render.film_transparent, sc.cycles.samples, sc.render.resolution_percentage = True, 4, 25
        sc.render.image_settings.color_mode, sc.view_settings.view_transform = 'RGBA', 'Standard'
        sc.render.filepath = os.path.abspath(path)
        bpy.ops.render.render(write_still=True)
    finally:
        for ob in hidden:
            ob.hide_render = False
        (sc.render.film_transparent, sc.cycles.samples, sc.render.resolution_percentage,
         sc.render.image_settings.color_mode, sc.view_settings.view_transform) = old
    return np.asarray(Image.open(path).convert('RGBA'), np.float32)[..., 3] / 255.0


def render_shots(p, outdir, samples=96, only=None, rep=None):
    """full_build's coloured scene (rep given: already built in this process), the hero rig, one still per beat at
    RES, its coverage render, the gate's verdicts -> shots.json; the four cameras stay in shots.blend."""
    import bpy
    import numpy as np
    from PIL import Image
    from mathutils import Vector
    from blagent.smith import build
    os.makedirs(outdir, exist_ok=True)
    if rep is None:
        rep = build.full_build(p.spec, p.d['photo'], outdir, samples=min(samples, 32), recover=True)
    import copy
    pre = build.pregate(copy.deepcopy(p.spec), p.d['photo'], recover=True)
    cam, R, lay, feats, boxes = pre['cam'], pre['R'], pre['lay'], pre['feats'], pre['boxes']
    spec = dict(p.spec, _feats=feats)
    want = beats(spec, R, lay, boxes, cam)
    if only:
        want = [s for s in want if s['id'] in only]
    device = use_gpu()
    light = rig(R, feats, lay)
    photo_mean = float(build.lin(np.asarray(Image.open(p.d['photo']).convert('RGB'), np.float32) / 255.0).mean())
    sc = bpy.context.scene
    rows = []
    for s in want:
        c = build._tag(bpy.data.cameras.new('shot_' + s['id']))
        c.sensor_fit, c.sensor_width = 'HORIZONTAL', SENSOR_MM
        c.lens = s['lens']
        if s['fstop']:
            c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, s['focus'], s['fstop']
        o = build._tag(bpy.data.objects.new('shot_' + s['id'], c))
        o.location = s['pos']
        o.rotation_euler = (Vector(s['target']) - Vector(s['pos'])).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(o)
        sc.camera = o
        sc.render.resolution_x, sc.render.resolution_y = s['res']
        shot_path = os.path.join(outdir, f"shot_{s['id']}.png")
        alpha_path = os.path.join(outdir, f"shot_{s['id']}_coverage.png")
        exp = build.render(shot_path, samples, 100, target_mean=photo_mean)
        al = coverage(s['subjects'], alpha_path)
        row = dict(s, **measure(np.asarray(Image.open(shot_path).convert('RGB'), np.float32) / 255.0, al),
                   framing=framing(s, [b for n in s['subjects'] for b in boxes.get(n, [])]), exposure=exp)
        row['fails'] = gate(row)
        row['pass'] = not row['fails']
        rows.append(row)
        print(f"{s['id']:7s} {'PASS' if row['pass'] else 'FAIL'} fill {row.get('fill', 0):.3f} mean {row['mean']:.3f} "
              f"range {row['range']:.1f} clip {row['clip']:.3f} ev {exp['exposure_ev']:+.2f}"
              + (''.join(' | ' + f for f in row['fails'])), flush=True)
    sc.camera = bpy.data.objects.get('cam') or sc.camera
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(outdir, 'shots.blend')))
    out = dict(shots=rows, light=light, device=device, room={k: round(float(v), 3) for k, v in R.items()}, samples=samples,
               passed=sum(r['pass'] for r in rows), beats=len(rows))
    json.dump(out, open(os.path.join(outdir, 'shots.json'), 'w'), indent=1)
    return out
