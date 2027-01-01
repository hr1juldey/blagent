"""named looks of the live scene: viewport screenshots through the add-on's socket (no render), the owner's view restored at the end.
usage: uv run --no-project python out/room/looks.py valley back_piers upper_windows"""
import json, sys, time
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')
sys.path.insert(0, os.path.join(_ROOT, 'src'))
from hitch.smith.room import room_driver as rd
LOOKS = dict(
    valley=dict(centre=(10.3, 13.4, 6.8), radius=2.4, az=330, el=38),
    valley_w=dict(centre=(10.1, 14.8, 7.0), radius=3.4, az=268, el=24),       # the two roofs' intersection from the west: the long ridge against the tall west slope
    valley_sw=dict(centre=(10.2, 13.5, 6.8), radius=3.0, az=300, el=32),      # the long south slope under the tall eave
    valley_n=dict(centre=(10.2, 16.2, 6.8), radius=3.0, az=235, el=32),       # the long north slope under the tall eave
    valley_close=dict(centre=(10.2, 14.7, 7.3), radius=1.6, az=285, el=40),   # the ridge end itself
    porch_roof_sw=dict(centre=(6.6, 14.7, 5.4), radius=9.5, az=235, el=26),      # the whole porch roof from the south west
    porch_roof_nw=dict(centre=(6.6, 14.7, 5.4), radius=9.5, az=305, el=26),      # the whole porch roof from the north west
    porch_end_w=dict(centre=(2.6, 14.7, 5.4), radius=5.0, az=262, el=12),        # the porch's gable end, straight on
    valley_top=dict(centre=(10.3, 13.4, 6.8), radius=2.4, az=330, el=70),
    back_piers=dict(centre=(13.7, 16.8, 1.0), radius=5.5, az=180, el=12),
    back_piers_low=dict(centre=(13.7, 16.8, 1.0), radius=5.5, az=215, el=4),
    upper_windows=dict(centre=(13.7, 10.7, 4.6), radius=5.5, az=0, el=8),
    front=dict(centre=(9.5, 14.5, 4.0), radius=17.0, az=325, el=14),
    terrain=dict(centre=(9.5, 14.5, 2.0), radius=70.0, az=325, el=22),      # the whole site (room C3): the hills rise past the 16 m ring and carry ridges and gullies; the ground under the house stays flat
    tall_upper_left=dict(centre=(11.6, 10.7, 4.9), radius=2.6, az=0, el=4),
    porch_left=dict(centre=(10.8, 9.3, 2.0), radius=2.6, az=340, el=8),
    deck=dict(centre=(13.75, 8.34, 1.55), radius=1.6, az=330, el=35),
    back_roof=dict(centre=(10.6, 14.5, 7.0), radius=4.5, az=150, el=28),
    back_gable=dict(centre=(13.9, 18.6, 7.5), radius=5.5, az=180, el=12),
)
SETUP = '''import bpy, json, math
from mathutils import Euler
area = max([a for a in bpy.context.screen.areas if a.type == 'VIEW_3D'], key=lambda a: a.width * a.height); sp = area.spaces[0]; r3d = sp.region_3d
if not hasattr(bpy.types.Scene, 'room_saved_view'):
    bpy.types.Scene.room_saved_view = json.dumps(dict(rotation=list(r3d.view_rotation), location=list(r3d.view_location), distance=r3d.view_distance, perspective=r3d.view_perspective))
sh = sp.shading
if sh.type != 'SOLID': sh.type = 'SOLID'
sh.light = 'STUDIO'; sh.color_type = 'RANDOM'; sh.show_shadows = True; sh.show_cavity = True; sh.cavity_type = 'BOTH'; sh.show_object_outline = True
'''
def view(centre, radius, az, el):
    return rd.rt(SETUP + f'''r3d.view_perspective = 'PERSP'; r3d.view_location = {list(centre)!r}; r3d.view_distance = {radius!r}
r3d.view_rotation = Euler((math.pi / 2 - math.radians({el}), 0, math.radians({az})), 'XYZ').to_quaternion(); area.tag_redraw(); print('ok')''', timeout=30)
def shot(path):
    s = rd.socket.create_connection(('127.0.0.1', 9876), timeout=40); s.sendall(json.dumps(dict(type='get_viewport_screenshot', params=dict(max_size=1280, filepath=path, format='png'))).encode())
    buf = b''
    while True:                                                   # read the WHOLE reply before closing (a client that leaves mid-write stalls the server for the next look)
        try: c = s.recv(65536)
        except rd.socket.timeout: break
        if not c: break
        buf += c
        try: json.loads(buf.decode()); break
        except json.JSONDecodeError: continue
    s.close(); return buf.decode()[:80]
def restore():
    return rd.result(rd.rt(SETUP + "v = json.loads(bpy.types.Scene.room_saved_view); r3d.view_rotation = v['rotation']; r3d.view_location = v['location']; r3d.view_distance = v['distance']; r3d.view_perspective = v['perspective']; area.tag_redraw(); print('ok')", timeout=30))
if __name__ == '__main__':
    names = sys.argv[1:] or ['front']; made = []
    for n in names:
        L = LOOKS[n]; view(L['centre'], L['radius'], L['az'], L['el']); time.sleep(1.2)
        p = os.path.join(_ROOT, 'out', 'room', 'views', f'look_{n}.png'); made.append((n, shot(p)[:60]))
    print(json.dumps(made)); print('restored:', json.dumps(restore()))
