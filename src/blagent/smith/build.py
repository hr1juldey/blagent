"""Blender side: spec -> scene, numeric critic, de-lighting. No screenshots are sent to any model."""
import bpy, json, math, os, random
import numpy as np
from mathutils import Vector
from . import prims, materials, parts
from .camera import Camera

MT = {}


class Obj:
    def __init__(s, name):
        s.name, s.parts = name, []
        s.t = bpy.data.node_groups.new('GN_' + name, 'GeometryNodeTree')
        s.t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    def add(s, group, mat, col, col2=None, **kw):
        n = s.t.nodes.new('GeometryNodeGroup')
        n.node_tree = G[group]
        kw.update(col=col, col2=col2 or col, Material=MT[mat])
        for k, v in kw.items():
            prims.sock(n.inputs, k.replace('_', ' ')).default_value = v
        s.parts.append(n)

    def box(s, loc, size, mat, col, col2=None, r=0.008, rot=(0, 0, 0), wob=0.0, res=8):
        s.add('box', mat, col, col2, Location=loc, Size=size, Radius=r, Rotation=rot, Wobble=wob, Res=res)

    def cone(s, loc, rb, rt, h, mat, col, col2=None, seg=40, capb=True, capt=True):
        s.add('cone', mat, col, col2, Location=loc, R_Bottom=rb, R_Top=rt, Height=h, Segments=seg,
              Cap_Bottom=capb, Cap_Top=capt)

    def tube(s, a, b, r, mat, col, col2=None, mid=None, sides=8):
        mid = mid or tuple((x + y) / 2 for x, y in zip(a, b))
        s.add('tube', mat, col, col2, Start=a, Middle=mid, End=b, Radius=r, Sides=sides, Points=16)

    def ring(s, loc, r, th, mat, col):
        for i in range(8):
            a0, a1 = i * math.tau / 8, (i + 1) * math.tau / 8
            am, rm = (a0 + a1) / 2, r / math.cos(math.tau / 16)
            p = lambda a, q: (loc[0] + q * math.cos(a), loc[1] + q * math.sin(a), loc[2])
            s.tube(p(a0, r), p(a1, r), th, mat, col, mid=p(am, rm))

    def blob(s, loc, scale, mat, col, col2=None, lumps=0.0, ls=3.0, rot=(0, 0, 0)):
        s.add('blob', mat, col, col2, Location=loc, Scale=scale, Lumps=lumps, Lump_Scale=ls, Rotation=rot)

    def build(s):
        j = s.t.nodes.new('GeometryNodeJoinGeometry')
        out = s.t.nodes.new('NodeGroupOutput')
        for n in s.parts:
            s.t.links.new(n.outputs[0], j.inputs[0])
        s.t.links.new(j.outputs[0], out.inputs[0])
        ob = bpy.data.objects.new(s.name, bpy.data.meshes.new(s.name))
        bpy.context.collection.objects.link(ob)
        ob.modifiers.new('GN', 'NODES').node_group = s.t
        return ob


G = {}
GREY = (0.5, 0.5, 0.5, 1.0)


def room_dims(cam, room):
    """room spec in pixels -> metres. Every field is something a person can point at."""
    back = cam.floor_depth(room['back_floor_row'])
    out = {'back': back}
    for side in ('left_wall', 'right_wall'):
        if room.get(side):                      # [u,v] where that wall meets the floor
            u, v = room[side]
            out[side] = cam.world(u, v, cam.floor_depth(v))[0]
    if room.get('ceiling'):                     # [row of ceiling front edge, its depth as a floor row]
        v, depth_row = room['ceiling']
        out['ceiling'] = cam.world(cam.vx, v, cam.floor_depth(depth_row))[2]
    return out


def build_room(cam, spec, R, col):
    room = spec['room']
    back, xl, xr = R['back'], R.get('left_wall', -2.0), R.get('right_wall', 2.0)
    top = R.get('ceiling', 3.2)
    c = lambda k: col.get(k, (GREY, GREY))
    r = random.Random(1)
    size = room.get('tile', 0.45)
    y, n = 1.0, 0
    while y < back + 0.3:
        x = xl
        while x < xr - 0.02:                      # one object per tile: each gets its own colour
            w = min(size * r.uniform(0.6, 1.3), xr - x)
            o = Obj(f'floor_{n:03d}')
            o.add('slab', 'concrete', *c(o.name), A=(x, y, -0.015), B=(x + w - .008, y, -0.015),
                  C=(x + w - .008, y + size - .008, -0.015), D=(x, y + size - .008, -0.015),
                  Thickness=0.03, Wobble=0.006)
            o.build()
            x += w
            n += 1
        y += size
    stair_x = xr                                   # stairs climb through the far wall: leave a gap
    for it in spec['items']:
        if it['kind'] == 'stairs':
            u0, _, _, v1 = it['first_step_box']
            stair_x = cam.world(u0, v1, cam.floor_depth(v1))[0]
    walls = [('back_wall', ((xl + stair_x) / 2, back + 0.06, top / 2), (stair_x - xl + 0.02, 0.12, top))]
    if 'left_wall' in R:
        walls.append(('left_wall', (xl - 0.08, (back + 1) / 2, top / 2), (0.16, back - 1, top)))
    if 'right_wall' in R:
        walls.append(('right_wall', (xr + 0.08, (back + 1) / 2, top / 2), (0.16, back - 1, top)))
    if stair_x < xr:                                   # close the stairwell behind the gap
        walls.append(('stair_end_wall', ((stair_x + xr) / 2, back + 1.15, top / 2), (xr - stair_x, 0.1, top)))
    for name, loc, sz in walls:
        o = Obj(name)
        o.box(loc, sz, room.get(name + '_material', 'plaster'), *c(name), res=30, wob=0.008)
        o.build()
    if 'ceiling' in R:
        o = Obj('ceiling')
        front = cam.floor_depth(room['ceiling'][1])
        o.add('corr', 'metal', *c('ceiling'), Location=((xl + xr) / 2, (1.2 + back) / 2, top + 0.04),
              Width=xr - xl, Length=back - 1.2, Waves=17.0, Amplitude=0.027)
        for yy in (front, back - 0.1):
            o.box(((xl + xr) / 2, yy, top - 0.03), (xr - xl, 0.07, 0.07), 'metal', *c('ceiling'))
        o.build()


def order(items):
    """anchored-on items come after their anchor"""
    done, out, left = set(), [], list(items)
    ids = {i['id'] for i in items}
    while left:
        ready = [i for i in left if i.get('on') not in ids or i.get('on') in done]
        if not ready:
            raise ValueError('items anchor on each other in a loop: ' + ', '.join(i['id'] for i in left))
        for i in ready:
            out.append(i); done.add(i['id']); left.remove(i)
    return out


def build(spec, colors=None, library=None):
    """returns (cam, room_metres, errors{id: message}). A bad item never stops the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    G.clear(); MT.clear()
    MT.update(materials.make_all(library))
    G.update(box=prims.g_rounded_box(), cone=prims.g_frustum(), tube=prims.g_tube(),
             slab=prims.g_quad_slab(), corr=prims.g_corrugated(), blob=prims.g_blob(),
             straws=prims.g_straws(), text=prims.g_label(), cloth=prims.g_cloth_panel())
    colors = colors or {}
    cam = Camera(**spec['camera'])
    R = room_dims(cam, spec['room'])
    build_room(cam, spec, R, colors)
    ctx, errors = {'room': R, 'depth': {}}, {}
    for it in order(spec['items']):
        p = parts.PARTS[it['kind']]
        o = Obj(it['id'])
        try:
            c1, c2 = colors.get(it['id'], (GREY, GREY))
            p['fn'](o, cam, it, ctx, it.get('material') or p['mat'], c1, c2)
            o.build()
        except Exception as e:
            bpy.data.node_groups.remove(o.t)
            errors[it['id']] = f'{type(e).__name__}: {e}'
    camera_and_light(cam, R)
    return cam, R, errors


def camera_and_light(cam, R):
    sc = bpy.context.scene
    c = bpy.data.cameras.new('cam')
    c.sensor_fit, c.sensor_height = 'VERTICAL', 36.0
    c.lens = cam.f * 36.0 / cam.h
    c.shift_x = (cam.w / 2 - cam.vx) / cam.h
    c.shift_y = (cam.vy - cam.h / 2) / cam.h
    o = bpy.data.objects.new('cam', c)
    o.location, o.rotation_euler = (0, 0, cam.z), (math.radians(90), 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.75, 0.82, 0.92, 1)
    bg.inputs['Strength'].default_value = 1.0
    top = R.get('ceiling', 3.2)
    for name, loc, tgt, size, power in (('sky', (-0.4, 0.4, top), (0, R['back'], 0.6), 1.8, 70),
                                        ('fill', (0.3, -0.4, 1.5), (0, R['back'], 1.2), 2.4, 40),
                                        ('under', (0, R['back'] - 1.4, top - 0.2), (0, R['back'], 0.8), 0.9, 15)):
        li = bpy.data.lights.new(name, 'AREA')
        li.size, li.energy = size, power
        ob = bpy.data.objects.new(name, li)
        ob.location = loc
        ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(ob)
    sc.render.engine = 'CYCLES'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = cam.w, cam.h


def idmap(cam, step=4):
    """which object is seen at each grid pixel (ray casts, no rendering)"""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    names, grid = [], np.full((cam.h // step, cam.w // step), -1, np.int32)
    origin = Vector((0, 0, cam.z))
    for j in range(grid.shape[0]):
        for i in range(grid.shape[1]):
            u, v = i * step + step / 2, j * step + step / 2
            d = Vector(((u - cam.vx) / cam.f, 1, -(v - cam.vy) / cam.f)).normalized()
            hit, *_, ob, _ = sc.ray_cast(dg, origin, d)
            if hit:
                if ob.name not in names:
                    names.append(ob.name)
                grid[j, i] = names.index(ob.name)
    return names, grid


def declared_box(it):
    if 'box' in it:
        return it['box']
    if 'first_step_box' in it:
        return None
    pts = it.get('points') or [it['top_left'], it['top_right'], [it['top_left'][0], it['bottom']]]
    pad = it.get('thick', 0) / 2
    return [min(p[0] for p in pts) - pad, min(p[1] for p in pts) - pad,
            max(p[0] for p in pts) + pad, max(p[1] for p in pts) + pad]


def projected_box(cam, name):
    dg = bpy.context.evaluated_depsgraph_get()
    e = bpy.data.objects[name].evaluated_get(dg)
    me = e.to_mesh()
    if not len(me.vertices):
        return None
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', a)
    a = a.reshape(-1, 3)
    y = np.maximum(a[:, 1], 1e-3)
    u, v = cam.vx + a[:, 0] * cam.f / y, cam.vy - (a[:, 2] - cam.z) * cam.f / y
    e.to_mesh_clear()
    return [float(u.min()), float(v.min()), float(u.max()), float(v.max())]


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter, 1e-9)


def critic(cam, spec, errors):
    """list of one-line findings. Numbers, not pictures."""
    out = [dict(id=k, code='BUILD_FAILED', msg=v) for k, v in errors.items()]
    names, grid = idmap(cam)
    scores = {}
    for it in spec['items']:
        if it['id'] in errors:
            continue
        want, got = declared_box(it), projected_box(cam, it['id'])
        seen = int((grid == names.index(it['id'])).sum()) if it['id'] in names else 0
        if got is None or seen == 0:
            out.append(dict(id=it['id'], code='HIDDEN', msg='not visible from the camera: it is behind '
                            'something or outside the frame'))
            continue
        if want:
            s = scores[it['id']] = round(iou(want, got), 2)
            if s < 0.55:
                out.append(dict(id=it['id'], code='MISMATCH', msg=f'drawn at {[round(x) for x in got]} '
                                f'but you pointed at {[round(x) for x in want]} (overlap {s})'))
    return out, scores, (names, grid)


def render(path, samples=24, percent=100):
    sc = bpy.context.scene
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_percentage = percent
    sc.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


def lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def delight(photo_path, clay_path, names, grid, step=4):
    """albedo = 0.5 * photo / clay-render, per object. The clay render holds ONLY lighting, so
    dividing removes the photo's shadows and colour cast from the material colours."""
    from PIL import Image
    h, w = grid.shape
    load = lambda p: lin(np.asarray(Image.open(p).convert('RGB').resize((w * step, h * step)),
                                    np.float32) / 255.0)[step // 2::step, step // 2::step]
    photo, clay = load(photo_path), load(clay_path)
    alb = np.clip(0.5 * photo / np.maximum(clay, 0.03), 0.01, 0.9)
    out = {}
    for k, name in enumerate(names):
        px = alb[grid == k]
        if len(px) < 3:
            continue
        lum = px @ np.array([0.2126, 0.7152, 0.0722])
        cut = np.median(lum)
        a, b = px[lum >= cut], px[lum < cut]
        a = np.median(a, 0)
        b = np.median(b, 0) if len(b) else a
        out[name] = ([*map(float, a), 1.0], [*map(float, b), 1.0])
    return out


def full_build(spec, photo, outdir, library=None, samples=32, save=True):
    """clay pass -> colours -> final build. Returns the report."""
    os.makedirs(outdir, exist_ok=True)
    cam, R, errors = build(spec, library=library)
    findings, scores, (names, grid) = critic(cam, spec, errors)
    render(os.path.join(outdir, 'clay.png'), 12, 100)
    colors = delight(photo, os.path.join(outdir, 'clay.png'), names, grid)
    for k, v in spec.get('colors', {}).items():          # human override, linear RGB
        colors[k] = ([*v[0], 1], [*v[-1], 1])
    spec['last_colors'] = colors
    cam, R, errors = build(spec, colors, library)
    render(os.path.join(outdir, 'render.png'), samples)
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(outdir, 'scene.blend')))
    report = dict(findings=findings, scores=scores, room_m={k: round(v, 2) for k, v in R.items()},
                  objects=len(spec['items']))
    json.dump(report, open(os.path.join(outdir, 'report.json'), 'w'), indent=1)
    return report
