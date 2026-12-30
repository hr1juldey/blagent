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
    return math.degrees(math.atan((horizon_row - 0.5) * H / f))   # FR-025: rotation is (90 + p), so positive = looking UP; a horizon ABOVE centre (row < 0.5) is a camera looking DOWN (verified in Blender: row 0.550 measured for p +2.42)

def frame_bg(cd, frame):
    cd.show_background_images = True
    for b in list(cd.background_images): cd.background_images.remove(b)
    bg = cd.background_images.new(); bg.image = bpy.data.images.load(IMG + frame); bg.display_depth = 'FRONT'; bg.alpha = 0.5

def place_cam(scene, name, loc, lens, horizon_row, yaw_deg, frame, active=False, pitch=None):
    sc = bpy.data.scenes[scene]
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.lens = lens; cd.sensor_width = 36; cd.sensor_fit = 'HORIZONTAL'
    co = bpy.data.objects.get(name)
    if co is None:
        co = bpy.data.objects.new(name, cd); sc.collection.objects.link(co)
    p = pitch_deg(lens, horizon_row) if pitch is None else pitch   # pitch override (deg, - = down, same sign as pitch_deg) for macro / top-down shots beyond the horizon-row range
    co.location = loc; co.rotation_euler = (math.radians(90 + p), 0, math.radians(yaw_deg))
    frame_bg(cd, frame)
    if active: sc.camera = co
    # yaw: 180 looks -Y, 90 looks -X, -90 looks +X, 0 looks +Y
    print(f'CAM {scene} {name}: {lens} mm, horizon row {horizon_row} -> pitch {p:+.1f} deg, yaw {yaw_deg}, at {tuple(round(v, 2) for v in loc)}, frame {frame}')

place_cam('Munshi_Ghat', 'Munshi_Ghat_cam', (4.40, -41.33, 0.66), 24, 0.4495, 0.26, 'r-000.png', active=True)   # L02: from the KF-01 masks (widths+figure height): palace 55.5 m, horizon row 340 -> pitch +2.43, Cx from palace centre col 181; camera looks along +Y (river east)
place_cam('Munshi_Ghat', 'KF-03_cam', (-40.0, 0.0, 1.6), 50, 0.57, -90, 'r-005.png')   # the pavilion 34 m ahead, arches distant as in the frame   # along the bank toward the pavilion and the temple, river right                           # KF-03 the landing and the pavilion
place_cam('Millennium_Park', 'Millennium_Park_cam', (-5.0, -0.8, 1.55), 50, 0.52, 80, 'r-003.png', active=True)   # r-003 zoom: looks -X, river right; pylon at x 0.815 (yaw 80 measured), horizon 0.48   # facing the river (+Y), bridge ahead right   # KF-25 over the shoulder
place_cam('Millennium_Park', 'KF-05_cam', (-9.5, -1.68, 1.6), 28, 0.54, -69, 'r-001.png')   # r-001 fit 30 Dec: rail top at left edge 0.69, rail VP 0.80, horizon 0.46 -> pitch 1.66 down   # along the rail, river and rail left, lamps right   # at the end of the rail run, looking down it, river left                         # KF-05 along the rail

# ---- blockout shot cameras from the shot list (31 Dec): positions as placed, LENSES and reference FRAMES from the frame captions
# (out/film/refcrop/captions_0.jpg, captions_1.jpg; frame r-NNN -> KF). yaw/horizon are blockout guesses to be fitted per frame.
# yaw: 180 looks -Y, 90 -X, -90 +X, 0 +Y.
SHOTS = [
    ('Munshi_Ghat', 'KF-02_cam', (0.0, 1.6, -0.55), 85, 0.50, 180, 'r-004.png'), ('Munshi_Ghat', 'KF-04_cam', (-1.0, -14.0, 0.0), 35, 0.50, 0, 'r-006.png'),
    ('Munshi_Ghat', 'KF-07_cam', (-1.17, 3.3, 2.0), 50, 0.50, 180, 'r-008.png'), ('Munshi_Ghat', 'KF-09_cam', (-8.0, -9.0, 0.2), 85, 0.50, -57, 'r-012.png'),
    ('Munshi_Ghat', 'KF-10_cam', (-12.0, -6.0, 6.0), 35, 0.65, -57, 'r-013.png'), ('Munshi_Ghat', 'KF-15_cam', (-0.4, 16.2, 6.2), 35, 0.50, 180, 'r-018.png'),
    ('Munshi_Ghat', 'KF-17_cam', (14.0, -13.5, -1.4), 50, 0.50, 90, 'r-020.png'), ('Munshi_Ghat', 'KF-19_cam', (8.0, 3.2, -0.7), 50, 0.85, 180, 'r-022.png'),
    ('Munshi_Ghat', 'KF-20_cam', (6.0, 1.6, -0.85), 85, 0.50, 90, 'r-002.png'), ('Munshi_Ghat', 'KF-21_cam', (-12.0, 2.0, 0.2), 35, 0.53, -57, 'r-024.png'),
    ('Munshi_Ghat', 'KF-23_cam', (-3.0, -7.5, -1.6), 50, 0.55, 180, 'r-026.png'), ('Munshi_Ghat', 'KF-26_cam', (-9.0, -7.0, -0.5), 24, 0.10, 4, 'r-029.png'),
    ('Munshi_Ghat', 'KF-27_cam', (-2.0, 4.9, 2.82), 135, 0.50, 180, 'r-030.png'), ('Munshi_Ghat', 'KF-29_cam', (-14.0, 1.5, 0.3), 35, 0.52, -90, 'r-032.png'),
    ('Munshi_Ghat', 'KF-31_cam', (-16.0, 6.0, 2.5), 35, 0.68, -57, 'r-034.png'), ('Munshi_Ghat', 'KF-32_cam', (-3.0, -9.0, 0.6), 85, 0.50, 190, 'r-035.png'),
    ('Millennium_Park', 'KF-06_cam', (0.0, -1.5, 0.25), 50, 0.50, 180, 'r-007.png'), ('Millennium_Park', 'KF-08_cam', (6.0, -1.5, 1.2), 24, 0.15, 180, 'r-011.png'),
    ('Millennium_Park', 'KF-11_cam', (3.0, -2.0, 5.0), 24, 0.50, -90, 'r-014.png'), ('Millennium_Park', 'KF-12_cam', (6.0, 1.2, 3.6), 135, 0.49, 117, 'r-015.png'),
    ('Millennium_Park', 'KF-14_cam', (0.4, 2.2, 1.25), 85, 0.50, 180, 'r-017.png'), ('Millennium_Park', 'KF-16_cam', (-2.0, -2.0, 1.5), 135, 0.42, 67, 'r-019.png'),
    ('Millennium_Park', 'KF-18_cam', (2.0, 1.6, 1.5), 28, 0.52, 90, 'r-021.png'), ('Millennium_Park', 'KF-22_cam', (2.0, 1.0, 0.3), 35, 0.50, -90, 'r-025.png'),
    ('Millennium_Park', 'KF-24_cam', (6.5, 2.5, 1.8), 85, 0.50, 180, 'r-027.png'), ('Millennium_Park', 'KF-28_cam', (6.0, 0.0, 1.6), 28, 0.50, 80, 'r-031.png'),
    ('Millennium_Park', 'KF-30_cam', (-4.0, -5.2, 1.5), 28, 0.50, 90, 'r-033.png'), ('Millennium_Park', 'KF-33_cam', (8.0, -2.5, 1.6), 24, 0.50, 90, 'r-036.png'),
    ('Millennium_Park', 'KF-34_cam', (0.0, 1.0, 1.5), 24, 0.50, 90, 'r-037.png'),
]
for sc_name, cname, loc, lens, hrow, yaw, frame in SHOTS:
    place_cam(sc_name, cname, loc, lens, hrow, yaw, frame)
# steep shots need the pitch override (the horizon-row range reaches only about 11 deg down at 85 mm)
place_cam('Munshi_Ghat', 'KF-02_cam', (0.0, 1.6, -0.55), 85, 0.50, 180, 'r-004.png', pitch=-35.0)   # step macro: low over the landing edge, 35 deg down
place_cam('Munshi_Ghat', 'KF-13_cam', (8.0, 1.2, -0.3), 50, 0.62, 135, 'r-016.png')   # stair head, looking diagonally down the flight toward the water
place_cam('Munshi_Ghat', 'KF-32_cam', (-3.0, -9.0, 0.6), 85, 0.5, 190, 'r-035.png', pitch=-20.0)   # water reflection: 20 deg down over the river
# KF-13 (straight down 50 mm at (2, 4, 10.5)) is not placed: place_cam cannot pitch to -90 deg; add a dedicated up/down camera when needed.

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('CAM saved')
