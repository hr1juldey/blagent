"""Blender side: spec -> scene, numeric critic, de-lighting. No screenshots are sent to any model."""
import bpy, json, math, os, random, time
import numpy as np
from mathutils import Vector
from blagent.smith import prims, materials, parts, place, wear as wearlib
from blagent.smith import materials_clear  # noqa: F401  the item-only families (plastic_clear) join materials.REG before make_all
from blagent.smith.camera import Camera

MT = {}
TAG = 'smith'             # marks every datablock build() makes, so a rebuild removes only its own
ROOM_W = 4.0              # metres between the side walls when the photo shows only one of them
FRONT = -0.5              # inner face of the front wall, behind the camera
WALLS = ('plaster', 'concrete', 'wallpaper', 'wood')   # recipes a wall can be made of
RECESS_GAP = parts.RECESS_GAP   # the stair recess: one source (parts.py), so the layout, the build and the
                          # features agree on where the recessed wall stands
WALL_CAP = 0.04           # every wall runs this far up into the ceiling sheet's ridges (its amplitude is 0.027): a
                          # closed joint (owner 26 Dec 2026, fault 11: thin gaps where the sheets meet the walls)
ROOF_OVER = 0.45          # the ceiling sheet overhangs every wall's INNER face by this much (a wall is 0.16 thick): no
                          # sliver along a wobbled wall face (owner 26 Dec 2026, fault 11)
SNAP_UNTRUSTED_CONF = 0.9 # the photo snap (R3b) corrects a MODEL's pointing only: an item with conf below this
SNAP_MIN_SCORE = 0.25     # ...whose snapped sides found edges at least this strong (photocheck score: edge + Lab)


def _tag(id_):
    id_[TAG] = 1
    return id_


def purge():
    """remove everything an earlier build() made (tagged datablocks). Foreign data is never touched."""
    G.clear(); MT.clear()                           # they hold references that are about to die
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.node_groups, bpy.data.materials,
                 bpy.data.cameras, bpy.data.lights, bpy.data.worlds):
        for id_ in [i for i in coll if TAG in i.keys()]:
            coll.remove(id_)


class Obj:
    def __init__(s, name):
        s.name, s.parts, s.objs = name, [], []        # objs: ready objects a part hands over with extra()
        s.boxes = []                                  # one ANALYTIC box per primitive (place.py's maths, R2): the gate's
        s.props = {}                                  # object properties set at build() (R7: a side wall's sx_wear_* reading)
        s.t = _tag(bpy.data.node_groups.new('GN_' + name, 'GeometryNodeTree'))   # 'prim' source, what the solver reads
        s.t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

    def add(s, group, mat, col, col2=None, **kw):
        n = s.t.nodes.new('GeometryNodeGroup')
        n.node_tree = G[group]
        kw.update(col=col, col2=col2 or col, Material=MT[mat])
        for k, v in kw.items():
            prims.sock(n.inputs, k.replace('_', ' ')).default_value = v
        s.parts.append(n)
        s.boxes.extend(place.add_boxes(group, kw))

    def box(s, loc, size, mat, col, col2=None, r=0.008, rot=(0, 0, 0), wob=0.0, res=8):
        s.boxes.append(place.box_box(loc, size, rot))
        s.add('box', mat, col, col2, Location=loc, Size=size, Radius=r, Rotation=rot, Wobble=wob, Res=res)

    def cone(s, loc, rb, rt, h, mat, col, col2=None, seg=40, capb=True, capt=True):
        s.boxes.append(place.cone_box(loc, rb, rt, h))
        s.add('cone', mat, col, col2, Location=loc, R_Bottom=rb, R_Top=rt, Height=h, Segments=seg,
              Cap_Bottom=capb, Cap_Top=capt)

    def tube(s, a, b, r, mat, col, col2=None, mid=None, sides=8):
        mid = mid or tuple((x + y) / 2 for x, y in zip(a, b))
        s.boxes.append(place.tube_box(a, b, r, mid))
        s.add('tube', mat, col, col2, Start=a, Middle=mid, End=b, Radius=r, Sides=sides, Points=16)

    def ring(s, loc, r, th, mat, col):
        s.boxes.append(place.ring_box(loc, r, th))
        for i in range(8):
            a0, a1 = i * math.tau / 8, (i + 1) * math.tau / 8
            am, rm = (a0 + a1) / 2, r / math.cos(math.tau / 16)
            p = lambda a, q: (loc[0] + q * math.cos(a), loc[1] + q * math.sin(a), loc[2])
            s.add('tube', mat, col, col, Start=p(a0, r), Middle=p(am, rm), End=p(a1, r), Radius=th, Sides=8, Points=16)

    def blob(s, loc, scale, mat, col, col2=None, lumps=0.0, ls=3.0, rot=(0, 0, 0)):
        s.boxes.append(place.blob_box(loc, scale, rot, lumps))
        s.add('blob', mat, col, col2, Location=loc, Scale=scale, Lumps=lumps, Lump_Scale=ls, Rotation=rot)

    def extra(s, ob):
        """a part made its object itself (the stairs graph builds its own): it becomes this item's object.
        projected_box and critic look an item up as bpy.data.objects[item id] and idmap ray casts the scene, so
        the object must carry the item id as its name and sit in a collection of the scene."""
        if ob.name != s.name:
            raise ValueError(f'object named {ob.name!r}, not {s.name!r}: something else holds that name')
        if not ob.users_collection:
            bpy.context.collection.objects.link(ob)
        s.objs.append(ob)

    def build(s):
        if s.objs:                                    # ready objects only: no prim tree, the empty GN_ group goes
            if s.parts:
                raise ValueError('a part cannot mix extra(ob) with prims: the prims would get a second object')
            bpy.data.node_groups.remove(s.t)
            for k, v in s.props.items():
                s.objs[0][k] = v
            return s.objs[0]
        j = s.t.nodes.new('GeometryNodeJoinGeometry')
        out = s.t.nodes.new('NodeGroupOutput')
        for n in s.parts:
            s.t.links.new(n.outputs[0], j.inputs[0])
        s.t.links.new(j.outputs[0], out.inputs[0])
        ob = _tag(bpy.data.objects.new(s.name, _tag(bpy.data.meshes.new(s.name))))
        bpy.context.collection.objects.link(ob)
        ob.modifiers.new('GN', 'NODES').node_group = s.t
        for k, v in s.props.items():                  # R7: the wall's wear reading, read by the recipe (Attribute, OBJECT)
            ob[k] = v
        return ob


G = {}
GREY = (0.5, 0.5, 0.5, 1.0)
DOOR_MATERIAL = 'painted_wood'   # R7: a door (a panel inside an opening) is painted wood by default, a plain panel is wood


def room_dims(cam, room):
    """room spec in pixels -> metres. Every field is something a person can point at.
    A side wall nobody pointed at still exists: it sits ROOM_W from the wall that was pointed at."""
    out = {'back': cam.floor_depth(room['back_floor_row'])}
    for side in ('left_wall', 'right_wall'):
        if room.get(side):                      # [u,v] where that wall meets the floor
            u, v = room[side]
            out[side] = cam.world(u, v, cam.floor_depth(v))[0]
    if 'left_wall' in out and 'right_wall' in out and out['left_wall'] >= out['right_wall']:
        raise ValueError('left_wall must be left of right_wall')
    if 'left_wall' not in out or 'right_wall' not in out:
        out.setdefault('right_wall', out.get('left_wall', -ROOM_W / 2) + ROOM_W)
        out.setdefault('left_wall', out['right_wall'] - ROOM_W)
    c = room.get('ceiling')                     # [row of ceiling front edge, its depth as a floor row] or 'none'
    if c not in (None, 'none'):
        try:
            v, depth_row = c
            out['ceiling'] = cam.world(cam.vx, v, cam.floor_depth(depth_row))[2]
        except (TypeError, ValueError) as e:
            raise ValueError(f'ceiling must be [row above horizon, floor row below horizon] or "none", got {c!r}') from e
    return out


def wall_material(room, name=None):
    """per-wall '<name>_material', else room['wall_material'], else the first wall recipe materials.py has. A part material
    (cement reads the stair graph's sx_ attributes, a wall has none) is refused by name instead of silently becoming plaster."""
    menu = materials.wall_menu()
    for want in ([room.get(name + '_material')] if name else []) + [room.get('wall_material')]:
        if want in menu:
            return want
        if want in materials.PART:
            raise ValueError(f'wall_material {want!r} is a part material, not a wall recipe; use one of {menu}')
    return next(w for w in WALLS if w in menu)


def build_room(cam, spec, R, col, feats=None, wear=None):
    """four walls, the floor between them, and a ceiling unless the room card said 'none' (open sky).

    The stair recess (E2): the photo's stairwell is not a box, the flight climbs along the right wall PAST the back
    wall's plane. When a stairs item's reach (parts.stairs_layout) exceeds `back`, the back wall is split at the open
    flank where the flight crosses it: the portion left of the flank stays at `back`, the portion behind the flight
    stands RECESS_GAP behind the flight's end, both side walls run on to it, the floor and the ceiling cover the whole
    depth and no stair_end_wall stands in front of the flight. Items on the back wall keep their depth from R['back']
    (they sit on the left portion). A flight that ends before `back` keeps the port's notch: the back wall leaves a gap
    from the open flank to the right wall, closed by a stair_end_wall at back + 1.10.

    The room's FEATURES (features.py, R4; `feats`, or derived from the layout when None): an opening is CUT from its
    wall, which becomes up to four boxes around it (jambs, lintel, sill; one object per wall, one box per piece), and
    a shallow opening gets its recess's back wall (ALCOVE_T thick at back + depth; the jambs, lintel and sill are its
    other sides). The flank opening (derived) is the gap E2 already leaves; the landing is the flight's own.

    R7 wear (owner 26 Dec 2026, fault 7): `wear` is {wall: the object properties of its wear reading} (full_build ->
    wearlib.props); the SIDE walls carry theirs, so their recipe spends it (materials.wear); every other object of the
    same recipe (the back wall, the floor, an item) carries nothing and is unchanged."""
    from blagent.smith import features
    room = spec['room']
    back, xl, xr = R['back'], R['left_wall'], R['right_wall']
    top = R.get('ceiling', 3.2)
    c = lambda k: col.get(k, (GREY, GREY))
    r = random.Random(1)
    size = room.get('tile', 0.45)
    front = room.get('front_wall', True) is not False      # the wall behind the camera closes the room
    wear = wear or {}
    flights = [parts.stairs_layout(cam, it, R) for it in spec['items'] if it['kind'] == 'stairs']
    recess = next((f for f in flights if f['reach'] > back), None)   # the flight climbs past the back wall's plane
    far = recess['reach'] + RECESS_GAP if recess else back            # the plane of the back wall behind the stairs
    if feats is None:
        feats, _ = features.derive(cam, R, dict(items=spec['items'], room=spec.get('room') or {}), recess)
    C = features.cut(cam, R, feats, recess)
    y, n = FRONT, 0                                     # the floor runs from the front wall to the back one
    while y < far + 0.3:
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
    stair_x = flights[-1]['x0'] if flights else xr  # stairs climb through the far wall: leave a gap
    if recess:
        stair_x = recess['split']                    # the back wall ends where the flight crosses it, not at the first step
    side_y, side_len = (far + FRONT - 0.12) / 2, far - FRONT + 0.12      # side walls run front wall -> back wall
    if C['left_wall']['pieces'] == [[FRONT, 0.0, back, top]] or not C['left_wall']['pieces']:
        walls = [('left_wall', (xl - 0.08, side_y, (top + WALL_CAP) / 2), (0.16, side_len, top + WALL_CAP)),
                 ('right_wall', (xr + 0.08, side_y, (top + WALL_CAP) / 2), (0.16, side_len, top + WALL_CAP))]
    else:                                           # a side wall with its openings cut out (R4): one box per piece
        walls = []
        for name, sg in (('left_wall', -1), ('right_wall', 1)):
            o = Obj(name)
            o.props = wear.get(name) or {}             # R7: the side wall's wear reading, for its recipe
            for a0, z0, a1, z1 in C[name]['pieces'] + ([[back, 0.0, far, top]] if recess else []):
                z1 = z1 + WALL_CAP if z1 >= top - 1e-6 else z1           # a piece that meets the ceiling runs into its ridges
                o.box((R[name] + sg * 0.08, (a0 + a1) / 2, (z0 + z1) / 2), (0.16, a1 - a0 + 0.02, z1 - z0),
                      wall_material(room, name), *c(name), res=30, wob=0.008)
            o.build()
    if recess:                                       # the back wall in two pieces at two depths (one surface)
        walls.append(('recess_wall', ((xl + xr) / 2, far + 0.06, (top + WALL_CAP) / 2), (xr - xl + 0.32, 0.12, top + WALL_CAP)))
    if front:
        walls.append(('front_wall', ((xl + xr) / 2, FRONT - 0.06, (top + WALL_CAP) / 2), (xr - xl + 0.32, 0.12, top + WALL_CAP)))
    if not recess and stair_x < xr:                  # close the stairwell behind the gap
        walls.append(('stair_end_wall', ((stair_x + xr) / 2, back + 1.15, (top + WALL_CAP) / 2), (xr - stair_x, 0.1, top + WALL_CAP)))
    for name, loc, sz in walls:
        o = Obj(name)
        o.props = wear.get(name) or {}                 # R7: a side wall's wear reading, for its recipe
        o.box(loc, sz, wall_material(room, 'back_wall' if name == 'recess_wall' else name), *c(name), res=30, wob=0.008)
        o.build()
    o = Obj('back_wall')                             # the back wall left of the flight: one box per piece around
    for a0, z0, a1, z1 in C['back_wall']['pieces']:  # its openings (R4; one piece = the port's wall)
        z1 = z1 + WALL_CAP if z1 >= top - 1e-6 else z1
        o.box(((a0 + a1) / 2, back + 0.06, (z0 + z1) / 2), (a1 - a0 + 0.02, 0.12, z1 - z0), wall_material(room, 'back_wall'),
              *c('back_wall'), res=30, wob=0.008)
    o.build()
    for k, boxes in enumerate(features.alcove_boxes(C)):   # the recess behind each shallow opening: its sides and back
        o = Obj('alcove' if k == 0 else f'alcove_{k}')
        for x0, y0, z0, x1, y1, z1 in boxes:
            o.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0),
                  wall_material(room, 'back_wall'), *c('back_wall'), res=30, wob=0.008)
        o.build()
    for k, f in enumerate(feats):                       # R5: a ledge / post cast into the wall, part of the room
        if not (isinstance(f, dict) and f.get('type') in features.MASONRY):
            continue
        name, b = f.get('item') or f"{f['type']}:{k}", features.masonry_m(cam, R, f, recess)
        own = next((m for m in (it.get('material') for it in spec['items'] if it['id'] == name)
                    if m in materials.wall_menu()), None)        # the locator's own material when it is a wall recipe
        o = Obj(name)                                   # named by the item it is, so the critic scores it
        o.box(((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2), (b[3] - b[0], b[4] - b[1], b[5] - b[2]),
              own or wall_material(room, f.get('wall', 'back_wall')), *c(name), res=30, wob=0.008)
        o.build()
    for k, f in enumerate(feats):                       # R5: a window's shutter: a leaf on the wall's plane and its frame
        if not (isinstance(f, dict) and f.get('type') in features.WINDOWS):
            continue
        name, b = f.get('item') or f"window:{k}", features.window_m(cam, R, f, recess)
        wall = f.get('wall', 'back_wall')
        own = next((m for m in (it.get('material') for it in spec['items'] if it['id'] == name)
                    if m in materials.wall_menu()), None)        # the locator's own material when it is a wall recipe
        n, w_, sg = (1, 0, -1) if wall == 'back_wall' else (0, 1, 1 if wall == 'left_wall' else -1)   # normal / width axes,
        o = Obj(name)                                       # and the side the room lies on (sg: +1 at larger coordinates)
        W, T = features.FRAME_W, features.FRAME_T

        def bar(a0, a1, z0, z1):                           # a frame bar: on the leaf's inner face, T further into the room
            q = list(b)
            q[w_], q[w_ + 3], q[2], q[5] = a0, a1, z0, z1
            if sg < 0:
                q[n] = b[n] - T
            else:
                q[n + 3] = b[n + 3] + T
            return q
        centre = lambda q: ((q[0] + q[3]) / 2, (q[1] + q[4]) / 2, (q[2] + q[5]) / 2)
        size = lambda q: (q[3] - q[0], q[4] - q[1], q[5] - q[2])
        o.box(centre(b), size(b), own or 'wood', *c(name), res=12)
        a0, a1, z0, z1 = b[w_], b[w_ + 3], b[2], b[5]
        for q in (bar(a0, a1, z1 - W, z1), bar(a0, a1, z0, z0 + W), bar(a0, a0 + W, z0, z1), bar(a1 - W, a1, z0, z1)):
            o.box(centre(q), size(q), own or 'wood', *c(name), res=8)
        o.build()
    if 'ceiling' in R:                                 # only when the room card gave the ceiling rows
        o = Obj('ceiling')
        front_edge = cam.floor_depth(room['ceiling'][1])
        o.add('corr', 'metal', *c('ceiling'), Location=((xl + xr) / 2, (far + FRONT - 0.12) / 2, top + 0.005),
              Width=xr - xl + 2 * ROOF_OVER, Length=far - FRONT + 0.12 + 2 * ROOF_OVER, Waves=17.0, Amplitude=0.027)
              # troughs below the wall tops, and (26 Dec 2026, fault 11) the sheet runs ROOF_OVER past every wall
        for yy in (front_edge, back - 0.1) + ((far - 0.1,) if recess else ()):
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


def build(spec, colors=None, library=None, reset=False, boxes=None, room_m=None, feats=None, wear=None):
    """returns (cam, room_metres, errors{id: message}). A bad item never stops the scene.
    Never resets the file: objects of an earlier build() are replaced by name, everything else stays.
    `boxes`: a dict to fill with {item id: [analytic box per primitive]} (Obj.boxes, R2) for gates.run(boxes=).
    `room_m`: the room in metres when the caller already has one with a wall the photo moved (R3's recalibrate
    executor, full_build); None -> room_dims(cam, spec['room']). The spec's room card is never edited by a move.
    `feats`: the room's features (features.py, R4): the openings build_room cuts; None -> derived from the spec
    (the landing and the flank opening of a flight past the back wall; no photo, so no alcove).
    `wear` (R7): {wall: object properties} from read_wears: the side walls carry their wear reading."""
    if reset:                                          # the CLI starts from the startup file (default cube)
        bpy.ops.wm.read_factory_settings(use_empty=True)
    purge()
    if boxes is not None:
        boxes.clear()
    MT.update(materials.make_all(library))
    for m in MT.values():
        _tag(m)
    G.update(box=prims.g_rounded_box(), cone=prims.g_frustum(), tube=prims.g_tube(),
             slab=prims.g_quad_slab(), corr=prims.g_corrugated(), blob=prims.g_blob(),
             straws=prims.g_straws(), text=prims.g_label(), cloth=prims.g_cloth_panel())
    for g in G.values():
        _tag(g)
    colors = colors or {}
    from blagent.smith import features
    cam = Camera(**spec['camera'])
    R = dict(room_m) if room_m is not None else room_dims(cam, spec['room'])
    build_room(cam, spec, R, colors, feats, wear)
    mas = features.masonry_items(feats)                # R5: built by the room above, never as loose items
    doors = {f.get('item') for f in (feats or []) if isinstance(f, dict) and f.get('type') == 'door'}
    ctx, errors = {'room': R, 'depth': {}}, {}
    for it in order(spec['items']):
        if it['id'] in mas:
            continue
        p = parts.PARTS[it['kind']]
        o = Obj(it['id'])
        try:
            c1, c2 = colors.get(it['id'], (GREY, GREY))
            p['fn'](o, cam, it, ctx, it.get('material') or (DOOR_MATERIAL if it['id'] in doors else p['mat']), c1, c2)
            o.build()
            if boxes is not None:
                boxes[it['id']] = o.boxes
        except Exception as e:
            bpy.data.node_groups.remove(o.t)
            errors[it['id']] = f'{type(e).__name__}: {e}'
    camera_and_light(cam, R)
    return cam, R, errors


def camera_and_light(cam, R):
    sc = bpy.context.scene
    c = _tag(bpy.data.cameras.new('cam'))
    c.sensor_fit, c.sensor_height = 'VERTICAL', 36.0
    c.lens = cam.f * 36.0 / cam.h
    c.shift_x = (cam.w / 2 - cam.vx) / cam.h
    c.shift_y = (cam.vy - cam.h / 2) / cam.h
    o = _tag(bpy.data.objects.new('cam', c))
    o.location, o.rotation_euler = (0, 0, cam.z), (math.radians(90), 0, 0)
    sc.collection.objects.link(o)
    sc.camera = o
    w = _tag(bpy.data.worlds.new('w'))
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.75, 0.82, 0.92, 1)
    bg.inputs['Strength'].default_value = 1.0
    top = R.get('ceiling', 3.2)
    for name, loc, tgt, size, power in (('sky', (-0.4, 0.4, top), (0, R['back'], 0.6), 1.8, 70),
                                        ('fill', (0.3, -0.4, 1.5), (0, R['back'], 1.2), 2.4, 40),
                                        ('under', (0, R['back'] - 1.4, top - 0.2), (0, R['back'], 0.8), 0.9, 15)):
        li = _tag(bpy.data.lights.new(name, 'AREA'))
        li.size, li.energy = size, power
        ob = _tag(bpy.data.objects.new(name, li))
        ob.location = loc
        ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.collection.objects.link(ob)
    sc.render.engine = 'CYCLES'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x, sc.render.resolution_y = cam.w, cam.h


def idmap(cam, step=1, with_depth=False):
    """photo-size object IDs and, optionally, optical depth (one ray per pixel), no render"""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    names, grid = [], np.full((cam.h // step, cam.w // step), -1, np.int32)
    depth = np.zeros(grid.shape, np.float32)
    indices = {}
    origin = Vector((0, 0, cam.z))
    for j in range(grid.shape[0]):
        for i in range(grid.shape[1]):
            u, v = i * step + step / 2, j * step + step / 2
            d = Vector(((u - cam.vx) / cam.f, 1, -(v - cam.vy) / cam.f)).normalized()
            hit, loc, *_rest, ob, _ = sc.ray_cast(dg, origin, d)
            if hit:
                if ob.name not in indices:
                    indices[ob.name] = len(names)
                    names.append(ob.name)
                grid[j, i] = indices[ob.name]
                depth[j, i] = max(float(loc.y), 0.0)
    return (names, grid, depth) if with_depth else (names, grid)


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


def critic(cam, spec, errors, photo=None):
    """list of one-line findings. Numbers, not pictures. With `photo`, every declared box is checked against the
    photo's own edges (photocheck.snap, the outside reference this critic lacked) and the item keeps the record:
    snap = [dx_left, dy_top, dx_right, dy_bottom], snap_score, snap_rail, snap_applied. The snapped box replaces
    the declared one for the IoU only for an UNTRUSTED box (R3b): conf below SNAP_UNTRUSTED_CONF, no side at the
    search rail, score at least SNAP_MIN_SCORE; an expert box keeps its declared IoU either way."""
    out = [dict(id=k, code='BUILD_FAILED', msg=v) for k, v in errors.items()]
    names, grid, depth = idmap(cam, with_depth=True)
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
            if photo:
                from blagent.smith import photocheck
                sn = photocheck.snap(photo, want)
                it['snap'], it['snap_score'], it['snap_rail'] = sn['delta'], round(sn['score'], 3), sn['rail']
                it['snap_method'] = 'edge_snap'            # the evidence record's method (R2), when it is built
                it['snap_applied'] = bool(it.get('conf', 1.0) < SNAP_UNTRUSTED_CONF and not sn['rail']
                                          and sn['score'] >= SNAP_MIN_SCORE)
                if it['snap_applied']:
                    want = sn['new_box']
            s = scores[it['id']] = round(iou(want, got), 2)
            if it['kind'] == 'rod' and it['thick'] <= parts.ROPE_THICK and place.ends_kept(cam, it):
                continue                                   # a rope sags between its ends: it is judged by its ends
            if not place.recognisable(want, got):            # the solver's rule (place.recognisable): a thin item is
                out.append(dict(id=it['id'], code='MISMATCH', msg=f'drawn at {[round(x) for x in got]} '   # judged by its row too
                                f'but you pointed at {[round(x) for x in want]} (overlap {s})'))
    return out, scores, (names, grid, depth)


EXPOSE_MAX_ITERS = 3
EXPOSE_TOL = 0.30          # stop when |EV step| < 0.30 EV
CLAY_MEAN_LINEAR = 0.5     # delight() assumes albedo = 0.5 * photo / clay: the clay render's mean linear luminance IS 0.5
CLIP_MAX = 0.02            # never burn: at most 2% of pixels may sit at sRGB >= 0.98 (owner 26 Dec: 0.5 linear shows as 0.735 sRGB)


def render(path, samples=24, percent=100, clay=False, target_mean=None):
    """Render exposed so it never burns (owner 26 Dec 2026: value 0.5 linear is 0.735 sRGB output; do not set lights or
    exposure to 100%). clay=True renders the lighting reference (Standard view transform, mean linear = 0.5, what
    delight() divides by). Beauty renders use AgX and converge on target_mean (the photo's mean LINEAR luminance)."""
    from PIL import Image
    sc = bpy.context.scene
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_percentage = percent
    sc.render.filepath = os.path.abspath(path)
    sc.view_settings.view_transform = 'Standard' if clay else 'AgX'
    sc.render.image_settings.file_format = 'PNG'
    ev = float(sc.view_settings.exposure)
    for _ in range(EXPOSE_MAX_ITERS + 1):
        sc.view_settings.exposure = ev
        bpy.ops.render.render(write_still=True)
        a = np.asarray(Image.open(path).convert('RGB'), np.float32) / 255.0
        mean_lin = float(lin(a).mean())
        clip = float((a.max(axis=2) >= 0.98).mean())
        if clay:
            tgt = CLAY_MEAN_LINEAR
        elif target_mean is not None:
            tgt = float(target_mean)
        else:
            tgt = mean_lin
        if abs(clip) and clip > CLIP_MAX and (not clay or mean_lin >= CLAY_MEAN_LINEAR * 0.9):
            ev -= 0.5                       # overexposed highlights: bring exposure down half a stop at a time
            continue
        step_ev = 2.0 * math.log2(max(tgt, 1e-4) / max(mean_lin, 1e-4)) if not clay else math.log2(tgt / max(mean_lin, 1e-4))
        step_ev = max(-2.0, min(2.0, step_ev))
        tol = 0.08 if clay else EXPOSE_TOL
        if abs(step_ev) < tol:
            break
        ev = max(-6.0, min(4.0, ev + step_ev))
    sc.view_settings.exposure = ev
    return dict(exposure_ev=round(ev, 2), mean_linear=round(mean_lin, 3), clipped_fraction=round(clip, 4))


def lin(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


EXCLUDE_PX = 6               # R7 (owner 26 Dec: the sari's print was the wall's colour): a shell's colour is read off
                             # the photo outside every item's declared box grown by this many pixels


def _decl_box(it):
    """an item's declared extent in photo pixels [u0, v0, u1, v1]: its box, or the bounds of its points"""
    if it.get('box'):
        return list(it['box'])
    pts = list(it.get('points') or []) + [it[k] for k in ('top_left', 'top_right') if it.get(k)]
    if it.get('bottom') is not None and it.get('top_left'):
        pts = pts + [[it['top_left'][0], it['bottom']], [it['top_right'][0], it['bottom']]]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def item_mask(spec, size):
    """a photo-size bool array, True inside any item's declared extent dilated EXCLUDE_PX: the pixels a SHELL's
    colour must not be read from (a cloth's print on the wall it hangs on)"""
    import cv2
    m = np.zeros(size, np.uint8)
    for it in spec.get('items', []):
        b = _decl_box(it)
        if not b:
            continue
        x0, y0, x1, y1 = int(np.floor(b[0])), int(np.floor(b[1])), int(np.ceil(b[2])) + 1, int(np.ceil(b[3])) + 1
        m[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = 255
    if not m.any():
        return m > 0
    return cv2.dilate(m, np.ones((2 * EXCLUDE_PX + 1, 2 * EXCLUDE_PX + 1), np.uint8)) > 0


def delight(photo_path, clay_path, names, grid, step=4, exclude=None, items=None):
    """albedo = 0.5 * photo / clay-render, per object. The clay render holds ONLY lighting, so
    dividing removes the photo's shadows and colour cast from the material colours. `exclude` (a photo-size bool
    array from item_mask) with `items` (the item ids): a SHELL object's colour (a wall, the floor, the ceiling)
    is read only off the pixels outside every item's declared box, so a hanging cloth's print never enters the
    wall it hangs on (R7 first rule); an item's own colour keeps every pixel it is seen on."""
    from PIL import Image
    h, w = grid.shape
    alb = wearlib.albedo(wearlib.load_step(photo_path, w, h, step), wearlib.load_step(clay_path, w, h, step))
    ex = None
    if exclude is not None:
        im = Image.fromarray((np.asarray(exclude, bool) * 255).astype(np.uint8)).resize((w * step, h * step), Image.NEAREST)
        ex = np.asarray(im)[step // 2::step, step // 2::step] > 127
    out = {}
    for k, name in enumerate(names):
        sel = grid == k
        if ex is not None and not (items and name in items):
            sel = sel & ~ex
        px = alb[sel]
        if len(px) < 3:
            continue
        lum = px @ np.array([0.2126, 0.7152, 0.0722])
        cut = np.median(lum)
        a, b = px[lum >= cut], px[lum < cut]
        a = np.median(a, 0)
        b = np.median(b, 0) if len(b) else a
        out[name] = ([*map(float, a), 1.0], [*map(float, b), 1.0])
    return out


WEAR_WALLS = (('left_wall', 'x'), ('right_wall', 'x'), ('back_wall', 'y'))   # the walls read for wear; a side wall is the
                                                                           # plane x = const, the back wall y = const
SIDE_WALLS = ('left_wall', 'right_wall')                                     # the ones that carry it (owner, fault 7)


def read_wears(photo, clay, names, grid, exclude, cam, R, colors):
    """R7 (owner 26 Dec 2026, fault 7): the wear reading of each wall, ONCE per build, off the de-lighted photo at the
    ID pass's own pixels (grid, step 1) outside the item mask: the same pixels delight() takes the wall's colour from.
    -> {wall: the reading (wearlib.read_wall) with 'budget' (what its recipe spends, for a wall R['ceiling'] tall) and
    'photo_share' (the rule on the raw photo, lighting included, for the record)}; a wall the ID pass barely shows
    is absent. Stored in report['wear']; the side walls' budgets become object properties (wearlib.props)."""
    h, w = grid.shape
    photo_lin = wearlib.load_step(photo, w, h, 1)
    alb = wearlib.albedo(photo_lin, wearlib.load_step(clay, w, h, 1))
    top = R.get('ceiling', 3.2)
    out = {}
    for name, axis in WEAR_WALLS:
        if name not in names or (axis == 'y' and 'back' not in R):
            continue
        plane = (axis, R['back'] if axis == 'y' else R[name])     # the back wall's inner face is the plane y = back
        sel = wearlib.owned(grid, names, name, exclude)
        r = wearlib.read_wall(alb, sel, cam, plane, top, colors.get(name))
        if r is None:
            continue
        r['photo_share'] = wearlib.read_wall(photo_lin, sel, cam, plane, top)['share']
        r['budget'] = wearlib.budget(r, top)
        out[name] = r
    return out


def wear_props(wears):
    """the object properties the side walls carry: a reading's budget, nothing for any other wall"""
    return {k: wearlib.props(v['budget']) for k, v in (wears or {}).items() if k in SIDE_WALLS and v.get('budget', {}).get('share')}


def wear_line(wears, rendered=None):
    """one line: each wall's share (its lowest third's in brackets), its budget, and the render's own reading"""
    if not wears:
        return 'wear: none'
    parts = []
    for k, v in wears.items():
        b = v['budget']
        s = f"{k} {v['share']:.2f} (low {v['low'] if v['low'] is None else round(v['low'], 2)}: band {b['band_h']:.2f} m, " \
            f"streaks {b['streak']:.2f}, flakes {b['patch']:.2f})"
        if rendered and k in rendered:
            s += f" -> render {rendered[k]['share']:.2f} dark, {rendered[k]['dev']:.2f} off its median"
        parts.append(s)
    return 'wear (photo share, pixels under 75 percent of the wall\'s median): ' + '; '.join(parts)


def render_wears(path, names, grid, exclude):
    """the same rules on the render (sRGB, lit): per wall the wear share and the share of pixels off the wall's median
    colour by more than wearlib.RENDER_REL -> report['wear_render']"""
    from PIL import Image
    img = np.asarray(Image.open(path).convert('RGB'), np.float32) / 255.0
    out = {}
    for name, _ in WEAR_WALLS:
        if name not in names:
            continue
        sel = wearlib.owned(grid, names, name, exclude)
        s, d = wearlib.wear_share(img, sel), wearlib.render_share(img, sel)
        if s is not None:
            out[name] = dict(share=s, dev=d)
    return out


def pregate(spec, photo, recover=False):
    """what full_build does BEFORE any Blender work (R5: the recovery's pure-Python replay, recover.replay, runs the
    same and gates the analytic boxes): the side walls against the photo (recover=True), the room's features (the
    photo's alcove with them), the placement pass (spec['items'] mutated: it['place'] per placed item) and the room
    rows -> dict(cam, R, lay, feats, frows, fq, room_rows, questions, placed (the solver's rows), boxes ({item id:
    the analytic boxes that will be built}), V, moves)"""
    from blagent.smith import features, parts, place, silhouette, evidence
    cam = Camera(**spec['camera'])
    R = room_dims(cam, spec['room'])
    V, moves, room_rows, questions, frows, fq, boxes = None, {}, [], [], [], None, {}
    st = next((it for it in spec['items'] if it['kind'] == 'stairs'), None)
    if recover:
        V = silhouette.walls(cam, photo, R, spec['items'])   # the side walls against the photo's junction lines (their
        R, moves = silhouette.apply_moves(R, V)         # a confident move lands in R for this build
        room_rows = silhouette.verdict_rows(V) + silhouette.occluded_click(spec['room'], spec['items'], cam)
        lay = parts.stairs_layout(cam, st, R) if st else None
        feats, fq = features.derive(cam, R, dict(spec, room=spec.get('room') or {}), lay, silhouette.gray(photo))
        frows = features.validate(cam, R, feats, spec['items'], lay)
    else:
        lay = parts.stairs_layout(cam, st, R) if st else None
        feats, fq = features.derive(cam, R, dict(spec, room=spec.get('room') or {}), lay)
    spec, placed = place.solve(cam, R, spec, feats, boxes, stairs_slop=not recover)   # R2: supports, variants, the cheapest that fits; findings
    if recover:
        room_rows += silhouette.blocked_by_wall(spec, R, placed)   # the second trigger: items only a wall stops
        questions = silhouette.questions(V)
    shell = evidence.shell(cam, spec.get('room') or {}, R, feats, spec['items'], V, lay)
    return dict(cam=cam, R=R, lay=lay, feats=feats, frows=frows, fq=fq, room_rows=room_rows, questions=questions,
                placed=placed, boxes=boxes, V=V, moves=moves, shell=shell)


def gate_rows_of(spec, pre, errors=(), boxes=None, recover=False):
    """the geometry gate's rows on a BUILT scene (gates.run on the builders' analytic boxes `boxes`, default pre's
    analytic ones) plus the solver's and the room's rows, largest value first"""
    from blagent.smith import features, gates
    rows = gates.run(pre['cam'], spec, pre['R'], errors, boxes=boxes if boxes is not None else pre['boxes'],
                     feats=pre['feats'], shell=pre.get('shell'))
    rows += pre['placed'] + pre['room_rows'] + (features.feature_rows(pre['frows'], pre['fq']) if recover else [])
    rows.sort(key=lambda r: -r['value'])
    return rows


def full_build(spec, photo, outdir, library=None, samples=32, save=True, recover=False):
    """clay pass -> colours -> final build -> the compare with the photo. Returns the report: findings, scores,
    room_m, objects, errors, compare (compare.compare_render_to_reference), compare_image (compare.png: photo,
    render and their edges side by side), seconds (build = build + critic, clay = the clay render, rebuild = the
    de-light and the coloured build, render = the final render), place (it['place'] per item the solver placed, R2)
    and gates: the geometry gate's rows (gates.run, PENETRATES / OUTSIDE_ROOM / FLOATING on the builders' ANALYTIC
    boxes, source 'prim') plus the placement solver's findings (NO_FIT / NO_SUPPORT / BLOCKED_BY / SHIMMED /
    AMBIGUOUS, a shared WALL_MUST_MOVE), all read before any render (F7), with gate_line, their one line.
    The placement pass (place.solve, pure maths, about 40 ms) runs BEFORE the first build, so the builders obey
    it['place'] and the gate reads what was built. The one reset the CLI needs is here.

    recover=True (R3, the recalibrate executor's stub; off by default so the solver's findings on a spec stay
    pinnable, F8): silhouette.walls reads both side walls against the photo's junction lines BEFORE place.solve; a
    WALL_MUST_MOVE at conf >= 0.5 moves its wall in the room dict R for THIS build (room_m[side] is the moved
    wall, room_m[side + '_adjusted'] the clicked one; the spec's room card is never edited), an unclear wall becomes a
    question (report['questions'], do_build queues it through steps.ask); the solver runs on the moved R; the room
    rows (WALL_MUST_MOVE / WALL_UNCLEAR / OCCLUDED_CLICK / BLOCKED_BY_WALL, cls 'room', source 'photo' or 'prim')
    join report['gates'] and gate_line; report['walls'] and wall_line carry both verdicts, wall_moves the executed ones.
    The room's FEATURES (features.py, R4) are derived before the solver: the landing and the flank opening of a flight
    past the back wall (always), the alcove opening from the photo (recover=True: the back wall's dark region left of
    the stairs, else a question), a door per panel inside an opening; the solver and the gate read the walls cut
    around them; the validator's rules join the room rows (recover=True); report carries features and feature_line.
    R7 wear (owner 26 Dec 2026, fault 7): after the clay pass the walls' wear is READ ONCE (read_wears: each wall's
    share of its own pixels under 75 percent of its median luminance, whole wall and lowest third, the dark and pale
    tones, the runs) -> report['wear'] and wear_line; the side walls' budgets become object properties the wall recipe
    spends (materials.wear); report['wear_render'] is the same reading on the render."""
    from blagent.smith import compare, gates, features, silhouette
    t = [time.time()]
    os.makedirs(outdir, exist_ok=True)
    pre = pregate(spec, photo, recover)               # the walls, the features, the placement pass, the room rows
    cam, R, feats, fq, V, moves, questions = pre['cam'], pre['R'], pre['feats'], pre['fq'], pre['V'], pre['moves'], pre['questions']
    bx = {}
    cam, R, errors = build(spec, library=library, reset=True, boxes=bx, room_m=R, feats=feats)
    findings, scores, (names, grid, depth) = critic(cam, spec, errors, photo)
    gate_rows = gate_rows_of(spec, pre, errors, bx, recover)   # pre-render (F7): the gate on the builders' boxes
    t.append(time.time())
    render(os.path.join(outdir, 'clay.png'), 12, 100, clay=True)
    t.append(time.time())
    ex = item_mask(spec, (cam.h, cam.w))                 # R7: the wall's colour (and its wear) are read outside every item
    colors = delight(photo, os.path.join(outdir, 'clay.png'), names, grid,
                     exclude=ex, items={it['id'] for it in spec['items']})
    wears = read_wears(photo, os.path.join(outdir, 'clay.png'), names, grid, ex, cam, R, colors)   # R7, fault 7: once
    for k, v in spec.get('colors', {}).items():          # human override, linear RGB
        colors[k] = ([*v[0], 1], [*v[-1], 1])
    spec['last_colors'] = colors
    cam, R, errors = build(spec, colors, library, room_m=R, feats=feats, wear=wear_props(wears))
    t.append(time.time())
    shot = os.path.join(outdir, 'render.png')
    from PIL import Image as _Im
    photo_mean_lin = float(lin(np.asarray(_Im.open(photo).convert('RGB'), np.float32) / 255.0).mean())
    exp_report = render(shot, samples, 100, target_mean=photo_mean_lin)
    t.append(time.time())
    from blagent.smith import evidence
    item_scores, shift_distribution = evidence.item_scores(spec, photo, os.path.join(outdir, 'clay.png'), shot, names, grid, depth)
    wear_render = render_wears(shot, names, grid, ex)   # the same rules on the render: what the walls show
    if save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(outdir, 'scene.blend')))
    room_m = {k: round(v, 2) for k, v in R.items()}
    for s in moves:
        room_m[s + '_adjusted'] = round(float(V[s]['lines'][0]['x_model']), 2)
    report = dict(findings=findings, scores=scores, item_scores=item_scores, shift_distribution=shift_distribution,
                  id_pass=dict(width=int(grid.shape[1]), height=int(grid.shape[0]), ids=len(names)), room_m=room_m,
                  objects=len(spec['items']), errors=errors,
                  place={it['id']: it['place'] for it in spec['items'] if 'place' in it},
                  gates=gate_rows, gate_line=gates.line(gate_rows) + f' (f {spec["room"].get("f_state", "assumed")}; '
                      f'back wall {R["back"]:.2f} m {spec["room"].get("back_floor_row_state", "assumed")}; corner column '
                      f'{spec["room"].get("corner", ["?"])[0]} {spec["room"].get("corner", ["", "assumed"])[1]})',
                  features=feats, feature_line=features.line(feats, fq), shell=pre['shell'],
                  feature_questions=([fq] if fq else []),
                  wear=wears, wear_render=wear_render, wear_line=wear_line(wears, wear_render),   # R7, fault 7
                  compare=compare.compare_render_to_reference(photo, shot),
                  compare_image=compare.compare_image(photo, shot, os.path.join(outdir, 'compare.png')),
                  seconds={k: round(b - a, 1) for k, a, b in zip('build clay rebuild render'.split(), t, t[1:])})
    if recover:
        report.update(walls=V, wall_line=silhouette.line(V), wall_moves=moves, questions=questions)
    json.dump(report, open(os.path.join(outdir, 'report.json'), 'w'), indent=1)
    return report
