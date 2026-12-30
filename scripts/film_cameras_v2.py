"""Camera solves for the place scenes (Hitch method: the far-bank row gives the pitch, the brief gives the lens, the vanishing points give the yaw).
Scene frame: bank along X, river toward -Y. Horizon row above centre = camera pitched down (rot_x < 90); below centre = pitched up.
Run inside the build process (film_build_v2.py execs this) or alone against the saved file."""
import bpy, math, os
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
IMG = os.path.expanduser('~/.hermes/cache/scratch/concept/img/')
if bpy.data.scenes.get('Munshi_Ghat') is None or not bpy.data.scenes['Munshi_Ghat'].objects.get('landing'):
    bpy.ops.wm.open_mainfile(filepath=OUT)
W, H = 1344, 756

def pitch_deg(lens, horizon_row):
    f = lens / 36.0 * W
    return math.degrees(math.atan((0.5 - horizon_row) * H / f))   # positive = looking down

def frame_bg(cd, frame):
    cd.show_background_images = True
    for b in list(cd.background_images): cd.background_images.remove(b)
    bg = cd.background_images.new(); bg.image = bpy.data.images.load(IMG + frame); bg.display_depth = 'FRONT'; bg.alpha = 0.5

def place_cam(scene, name, loc, lens, horizon_row, yaw_deg, frame, active=False):
    sc = bpy.data.scenes[scene]
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.lens = lens; cd.sensor_width = 36; cd.sensor_fit = 'HORIZONTAL'
    co = bpy.data.objects.get(name)
    if co is None:
        co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co)
    p = pitch_deg(lens, horizon_row)
    co.location = loc; co.rotation_euler = (math.radians(90 + p), 0, math.radians(yaw_deg))
    frame_bg(cd, frame)
    if active: sc.camera = co
    # yaw: 180 looks -Y, 90 looks -X, -90 looks +X, 0 looks +Y
    print(f'CAM {scene} {name}: {lens} mm, horizon row {horizon_row} -> pitch {p:+.1f} deg, yaw {yaw_deg}, at {tuple(round(v, 2) for v in loc)}, frame {frame}')

place_cam('Munshi_Ghat', 'Munshi_Ghat_cam', (-34.0, -18.0, 4.0), 24, 0.56, -64, 'r-000.png', active=True)   # r-000 near-field fit 30 Dec: pavilion tower 0.40,0.13; palace end 0.44; boat 0.69,0.57   # high and far over the water, along the bank   # KF-01 high wide
place_cam('Munshi_Ghat', 'KF-03_cam', (-40.0, 0.0, 1.6), 50, 0.57, -90, 'r-005.png')   # the pavilion 34 m ahead, arches distant as in the frame   # along the bank toward the pavilion and the temple, river right                           # KF-03 the landing and the pavilion
place_cam('Millennium_Park', 'Millennium_Park_cam', (-5.0, -0.8, 1.55), 50, 0.45, -18, 'r-003.png', active=True)   # facing the river (+Y), bridge ahead right   # KF-25 over the shoulder
place_cam('Millennium_Park', 'KF-05_cam', (-9.5, -0.6, 1.6), 28, 0.49, -90, 'r-001.png')   # along the rail, river and rail left, lamps right   # at the end of the rail run, looking down it, river left                         # KF-05 along the rail
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('CAM saved')
