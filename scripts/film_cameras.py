"""Camera solve for the two place scenes from the reference frames (Hitch method: horizon row gives the pitch, the lens is the brief's,
the vanishing points give the yaw). Writes the cameras into out/film/hitch_film.blend in one bpy process."""
import bpy, math, os
OUT = os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend')
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(OUT))
W, H = 1344, 756

def solve(name, lens_mm, horizon_row, note):
    f = lens_mm / 36.0 * W                       # focal length in pixels (36 mm sensor, 1344 px wide)
    pitch = math.degrees(math.atan((H / 2 - horizon_row * H) / f))   # horizon above centre -> camera pitched up
    print(f'CAM {name}: lens {lens_mm} mm = {f:.0f} px, horizon row {horizon_row:.2f} -> pitch {pitch:+.1f} deg. {note}')
    return pitch

# KF-01 (r-000): 24 mm, wide crane. The far bank sits at row 0.47, so the camera is level, not pitched down; the bank (+X) vanishes
# right of centre (x ~ 0.6), so the camera is yawed ~10 deg toward the palace (+Y) from the bank line. River on the right (-Y).
p1 = solve('Munshi_Ghat KF-01', 24, 0.47, 'river right, palace left, level camera over the water off the flight foot')
c = bpy.data.objects['Munshi_Ghat_cam']; c.data.lens = 24; c.data.sensor_width = 36; c.data.sensor_fit = 'HORIZONTAL'
c.location = (-7.0, -11.0, 9.0); c.rotation_euler = (math.radians(90 - p1), 0, math.radians(-90 + 10))
# KF-25 (r-003): 50 mm over the shoulder on the promenade. Far bank at row 0.45; lamps recede to the left, river on the right.
p2 = solve('Millennium_Park KF-25', 50, 0.45, 'eye level 1.55 m on the pavers, river right, lamps left, yawed ~15 deg to the river')
c = bpy.data.objects['Millennium_Park_cam']; c.data.lens = 50; c.data.sensor_width = 36; c.data.sensor_fit = 'HORIZONTAL'
c.location = (-5.0, -0.4, 1.55); c.rotation_euler = (math.radians(90 - p2), 0, math.radians(-90 + 15))
# the reference frames as camera backgrounds: the solve is checked by overlaying them in the viewport
for scn, img in (('Munshi_Ghat', 'r-000.png'), ('Millennium_Park', 'r-003.png')):
    s = bpy.data.scenes[scn]
    im = bpy.data.images.load(os.path.expanduser('~/.hermes/cache/scratch/concept/img/' + img))
    s.camera.data.show_background_images = True
    bg = s.camera.data.background_images.new() if not s.camera.data.background_images else s.camera.data.background_images[0]
    bg.image = im; bg.display_depth = 'FRONT'; bg.alpha = 0.5
    rr = s.render.resolution_x, s.render.resolution_y = W, H
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
print('CAM saved')
