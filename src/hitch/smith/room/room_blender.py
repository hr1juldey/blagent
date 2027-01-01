"""The room inside Blender, sent through the blender-mcp add-on's execute_code (port 9876). Self-contained: it builds the
control mesh from the parts file in a scene called Room, registers a Room panel (a text field, a Send button, the agent's
answer), and a timer that shows the agent's say.txt. Press = the active object plus the 3D cursor (Shift+RightClick)."""
import bpy, json, os, sys, time, math
from mathutils import Vector, Matrix
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')
ROOM = os.path.join(_ROOT, 'out', 'room')
sys.path.insert(0, os.path.join(_ROOT, 'src'))
import numpy as np
from hitch.smith import elements as E

def build_scene(parts):
    sc = bpy.data.scenes.get('Room') or bpy.data.scenes.new('Room')
    for o in list(sc.objects): bpy.data.objects.remove(o, do_unlink=True)
    mesh = E.ControlMesh.from_parts(parts)
    mat = bpy.data.materials.get('Room_daub') or bpy.data.materials.new('Room_daub')
    mat.diffuse_color = (0.55, 0.52, 0.47, 1.0)
    for m in mesh.masses.values():
        lo, hi = m.lo, m.hi
        verts = [tuple(lo), (hi[0], lo[1], lo[2]), (hi[0], hi[1], lo[2]), (lo[0], hi[1], lo[2]), (lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])]
        faces = [(0, 3, 7, 4), (1, 5, 6, 2), (0, 4, 5, 1), (3, 2, 6, 7), (0, 1, 2, 3), (4, 7, 6, 5)]   # f0 -x, f1 +x, f2 -y, f3 +y, f4 -z, f5 +z
        me = bpy.data.meshes.new(m.name); me.from_pydata(verts, [], faces); me.update(); me.materials.append(mat)
        ob = bpy.data.objects.new(m.name, me); sc.collection.objects.link(ob)
        ob['lo'] = [float(v) for v in lo]; ob['hi'] = [float(v) for v in hi]
    return sc, len(mesh.masses)

def apply_placements(placements):
    """placements: [{id, kind, position, normal, size, color}] -> boxes at real dimensions (no object scaling)"""
    sc = bpy.data.scenes['Room']; made = []
    for p in placements:
        name = 'P_' + p['id']
        old = bpy.data.objects.get(name)
        if old: bpy.data.objects.remove(old, do_unlink=True)
        w, h, d = p['size']; me = bpy.data.meshes.new(name)
        x, y, z = w / 2, h / 2, d / 2
        verts = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        me.from_pydata(verts, [], faces); me.update()
        col = p.get('color', '#888888'); rgb = [int(col[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        mat = bpy.data.materials.get('Room_' + col) or bpy.data.materials.new('Room_' + col); mat.diffuse_color = (*rgb, 1.0); me.materials.append(mat)
        ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
        n = Vector(p.get('normal') or [0, 0, 1]); a = Vector(p.get('along') or [1, 0, 0])
        if p.get('kind') == 'face':            # the box's y axis along the normal (depth), x along the face's u, z up
            zax = Vector((0, 0, 1)); xax = a.normalized(); yax = n.normalized(); zax = xax.cross(yax).normalized()
            ob.matrix_world = Matrix(((xax.x, yax.x, zax.x, p['position'][0]), (xax.y, yax.y, zax.y, p['position'][1]), (xax.z, yax.z, zax.z, p['position'][2]), (0, 0, 0, 1))) @ Matrix.Translation((0, d / 2, h / 2 - h / 2))
            ob.location = Vector(p['position']) + yax * (d / 2) + zax * (h / 2)      # the asset's origin at the element: it rises from the point and goes out by its depth
        else:
            ob.location = Vector(p['position']) + Vector((0, 0, h / 2))
        made.append(name)
    return made

def nearest_element(ob, point):
    """the element of a control-mesh object nearest to a point: a face (with u, v), an edge (with t) or a vertex"""
    m = E.ControlMesh([E.Mass(ob.name, ob['lo'], ob['hi'])]); P = np.array(point, float)
    best = None
    for name, f in m.faces.items():
        d = abs(np.dot(P - f.centre, f.normal)); inside = abs(np.dot(P - f.centre, f.tu)) <= f.width / 2 and abs(np.dot(P - f.centre, f.tv)) <= f.height / 2
        if inside and (best is None or d < best[0]): best = (d, dict(element=name, kind='face', u=float(np.dot(P - f.lo, f.tu) / f.width), v=float(np.dot(P - f.lo, f.tv) / f.height)))
    for name, e in m.edges.items():
        t = float(np.clip(np.dot(P - e.start, e.direction) / e.length, 0, 1)); d = float(np.linalg.norm(P - (e.start + e.direction * t * e.length)))
        if best is None or d < best[0]: best = (d, dict(element=name, kind='edge', t=t))
    for name, v in m.vertices.items():
        d = float(np.linalg.norm(P - v.position))
        if best is None or d < best[0]: best = (d, dict(element=name, kind='vertex'))
    return best[1]

# ---- the panel, the operator, the timer
if not hasattr(bpy.types.Scene, 'room_text'):
    bpy.types.Scene.room_text = bpy.props.StringProperty(name='To the builder', default='')
    bpy.types.Scene.room_say = bpy.props.StringProperty(name='The builder says', default='Press a part, put the 3D cursor on the spot (Shift+RightClick), write here, Send.')

class ROOM_OT_send(bpy.types.Operator):
    bl_idname = 'room.send'; bl_label = 'Send'; bl_options = {'REGISTER'}
    def execute(self, context):
        ob = context.active_object; sc = context.scene; cur = sc.cursor.location
        about = None
        if ob is not None and 'lo' in ob.keys():
            el = nearest_element(ob, [cur.x, cur.y, cur.z]); about = dict(object=ob.name, **el, point=[cur.x, cur.y, cur.z])
        msg = dict(id=str(int(time.time() * 1000)), text=sc.room_text, about=about, at=time.time(),
                   view=dict(scene=sc.name, cursor=[cur.x, cur.y, cur.z]))
        json.dump(msg, open(ROOM + '/message.json', 'w'), indent=1); json.dump(dict(about=about, view=msg['view']), open(ROOM + '/selection.json', 'w'), indent=1)
        sc.room_say = 'Working on it...'; return {'FINISHED'}

class ROOM_PT_panel(bpy.types.Panel):
    bl_label = 'Room'; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'
    def draw(self, context):
        col = self.layout.column(align=True); sc = context.scene
        col.prop(sc, 'room_text', text=''); col.operator('room.send', icon='PLAY')
        ob = context.active_object
        if ob is not None and 'lo' in ob.keys():
            el = nearest_element(ob, [sc.cursor.location.x, sc.cursor.location.y, sc.cursor.location.z])
            col.label(text=f'{ob.name}  {el["element"]}  ' + (f'u {el["u"]:.2f} v {el["v"]:.2f}' if el['kind'] == 'face' else (f't {el["t"]:.2f}' if el['kind'] == 'edge' else 'vertex')))
        for line in (sc.room_say or '').split('\n')[:6]: col.label(text=line[:120])

def room_poll():
    try:
        p = ROOM + '/say.txt'
        if os.path.exists(p) and os.path.getmtime(p) > room_poll.last:
            room_poll.last = os.path.getmtime(p); bpy.data.scenes['Room'].room_say = open(p).read().strip() or 'Done.'
    except Exception as e:
        print('room_poll', e)
    return 0.5
room_poll.last = 0.0

for cls in (ROOM_OT_send, ROOM_PT_panel):
    if getattr(bpy.types, cls.__name__, None): bpy.utils.unregister_class(getattr(bpy.types, cls.__name__))
    bpy.utils.register_class(cls)
if not bpy.app.timers.is_registered(room_poll): bpy.app.timers.register(room_poll, first_interval=0.5, persistent=True)
parts = json.load(open(ROOM + '/model_parts.json'))['parts']
sc, n = build_scene(parts)
open(ROOM + '/say.txt', 'w').write('The house stands as its 16 masses. Press a part, put the 3D cursor on the spot, write, Send.')
bpy.context.window.scene = sc           # the owner asked for the room in his window
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        for region in area.regions:
            if region.type == 'WINDOW':
                with bpy.context.temp_override(area=area, region=region): bpy.ops.view3d.view_all(center=False)
print(json.dumps(dict(scene=sc.name, masses=n, panel='Room in the N sidebar')))
