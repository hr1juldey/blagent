"""GPU Cycles renders for the material judge (bpy): one crop of an object framed like the photo, and the shader wall
(N candidates as tiles in one render). Runs inside Blender. The judge has its own scene, MAT_JUDGE, holding the
object alone under the photo's light (one key from the front-left above, a dim neutral world): the room's geometry
never blocks the key, and the owner's scene settings are never touched. The bpy wheel carries no denoiser, so the
noise is paid in samples."""
from __future__ import annotations

import math

from PIL import Image

JUDGE = "MAT_JUDGE"


def gpu_setup(bpy, scene, samples=256, view="Standard"):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    on = []
    for ct in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = ct
            prefs.refresh_devices()
            on = [d for d in prefs.devices if d.type == ct]
            if on:
                break
        except Exception:
            on = []
    for d in prefs.devices:
        d.use = d.type in ("OPTIX", "CUDA")
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU" if on else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = view      # Standard: the judge measures scene-linear colour; AgX bleaches saturated plastic at mid luminance
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    return scene.cycles.device


def judge_scene(bpy, obj=None):
    """The scene the judge renders in: obj alone, a key light, a world, a camera. Made once, reused."""
    sc = bpy.data.scenes.get(JUDGE)
    if sc is None:
        sc = bpy.data.scenes.new(JUDGE)
    if obj is not None and obj.name not in sc.objects:
        sc.collection.objects.link(obj)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("JUDGE_world")
        sc.world.use_nodes = True
        bg = sc.world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Color"].default_value = (0.42, 0.40, 0.37, 1)
            bg.inputs["Strength"].default_value = 0.15          # the rig's ambient; set_rig() changes it
    light = bpy.data.objects.get("JUDGE_light")
    if light is None:
        light = bpy.data.objects.new("JUDGE_light", bpy.data.lights.new("JUDGE_light", "AREA"))
        light.data.size = 1.5                                     # the rig's key size; set_rig() changes it
        light.data.energy = 150.0
        light.data.color = (1.0, 0.95, 0.88)
    if light.name not in sc.objects:
        sc.collection.objects.link(light)
    cam = bpy.data.objects.get("JUDGE_cam")
    if cam is None:
        cam = bpy.data.objects.new("JUDGE_cam", bpy.data.cameras.new("JUDGE_cam"))
    if cam.name not in sc.objects:
        sc.collection.objects.link(cam)
    return sc, light, cam


def set_rig(sc, light, size=None, ambient=None, energy=None, color=None):
    """The judge rig's four knobs: the key's size (softness), the world ambient, the key's power, the key's colour (the
    photo's measured white, so a neutral albedo renders as the photo's neutral). Calibrated once on a neutral drum
    against the photo, then frozen for every material."""
    if size is not None:
        light.data.size = float(size)
    if ambient is not None:
        bg = sc.world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs["Strength"].default_value = float(ambient)
    if energy is not None:
        light.data.energy = float(energy)
    if color is not None:
        light.data.color = tuple(float(c) for c in color[:3])


def _aim(d):
    import mathutils
    return mathutils.Vector(d).to_track_quat("-Z", "Y").to_euler()


def _key(bpy, light, centre, size, yaw=-10.0, pitch=35.0):
    """The key light sits on the camera's side (the photo's doorway), higher: front-left, 35 degrees up."""
    ya, pa = math.radians(yaw - 40.0), math.radians(pitch)
    d = (math.sin(ya) * math.cos(pa), -math.cos(ya) * math.cos(pa), math.sin(pa))
    light.location = (centre[0] + d[0] * size * 3.0, centre[1] + d[1] * size * 3.0, centre[2] + d[2] * size * 3.0)
    light.rotation_euler = _aim([-d[0], -d[1], -d[2]])


def frame_object(bpy, obj, out, aspect=0.54, height_px=480, yaw=-10.0, pitch=12.0, lens=50.0, dist_mult=1.05, samples=256):
    """Renders obj with its bounding box filling the frame's height, seen from the front (slightly left, slightly
    above). Returns (path, (w, h) pixels, (centre, size), device). The caller crops by fractions of the extent."""
    sc, light, cam = judge_scene(bpy, obj)
    bpy.context.window.scene = sc
    dev = gpu_setup(bpy, sc, samples)
    dg = bpy.context.evaluated_depsgraph_get()
    ob = obj.evaluated_get(dg)
    bb = [ob.matrix_world @ __import__("mathutils").Vector(c) for c in ob.bound_box]
    xs, ys, zs = [v.x for v in bb], [v.y for v in bb], [v.z for v in bb]
    centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    size = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    _key(bpy, light, centre, size, yaw, pitch=35.0)
    cam.data.type = "PERSP"                                   # the wall leaves it orthographic
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24.0
    fov = 2 * math.atan(12.0 / lens)
    dist = (size / 2) / math.tan(fov / 2) * dist_mult
    ya, pa = math.radians(yaw), math.radians(pitch)
    d = (math.sin(ya) * math.cos(pa), -math.cos(ya) * math.cos(pa), math.sin(pa))
    cam.location = (centre[0] + d[0] * dist, centre[1] + d[1] * dist, centre[2] + d[2] * dist)
    cam.rotation_euler = _aim([-d[0], -d[1], -d[2]])
    sc.camera = cam
    w = int(round(height_px * aspect))
    sc.render.resolution_x = w
    sc.render.resolution_y = height_px
    sc.render.resolution_percentage = 100
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return out, (w, height_px), (centre, size), dev


def render_wall(bpy, family, candidates, out, tile_px=160, samples=128):
    """The shader wall: len(candidates) tiles, each a 20 cm plane with its candidate material, under the key light,
    in one orthographic render. Returns (path, cols, rows, tile_px). Tile i is at (i % cols, i // cols)."""
    from blagent.scene import mat_groups
    sc, light, cam = judge_scene(bpy)
    bpy.context.window.scene = sc
    gpu_setup(bpy, sc, samples)
    n = len(candidates)
    cols = math.isqrt(n) if math.isqrt(n) ** 2 == n else math.isqrt(n) + 1
    rows = (n + cols - 1) // cols
    coll = bpy.data.collections.get("MAT_WALL") or bpy.data.collections.new("MAT_WALL")
    if coll.name not in sc.collection.children:
        sc.collection.children.link(coll)
    for o in list(coll.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    tile = 0.2
    meshes = []
    for i in range(n):
        r, c = divmod(i, cols)
        me = bpy.data.meshes.new("WALLM_%03d" % i)
        me.from_pydata([(-tile / 2, -tile / 2, 0), (tile / 2, -tile / 2, 0), (tile / 2, tile / 2, 0), (-tile / 2, tile / 2, 0)], [], [(0, 1, 2, 3)])
        me.update()
        p = bpy.data.objects.new("WALL_%03d" % i, me)
        p.location = (c * tile, -r * tile, 0)
        coll.objects.link(p)
        mat = bpy.data.materials.get("WALL_%03d" % i) or bpy.data.materials.new("WALL_%03d" % i)
        mat_groups.build_material(bpy, "WALL_%03d" % i, family, candidates[i], existing=mat)
        me.materials.append(mat)
        meshes.append(p)
    W, H = cols * tile, rows * tile
    centre = ((cols - 1) * tile / 2, -(rows - 1) * tile / 2, 0)
    _key(bpy, light, (centre[0], centre[1], 0), max(W, H), yaw=0.0, pitch=45.0)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, H) * 1.02
    cam.location = (centre[0], centre[1], 5.0)
    cam.rotation_euler = (0, 0, 0)
    sc.camera = cam
    sc.render.resolution_x = cols * tile_px
    sc.render.resolution_y = rows * tile_px
    sc.render.resolution_percentage = 100
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return out, cols, rows, tile_px


def tiles(path, cols, rows, tile_px):
    """Tile images in wall order (row 0 is the top row of the image, which is the LAST row in the scene's -Y layout)."""
    im = Image.open(path).convert("RGB")
    out = []
    for i in range(cols * rows):
        c, r = divmod(i, cols)
        top = im.height - (r + 1) * tile_px
        out.append(im.crop((c * tile_px, top, (c + 1) * tile_px, top + tile_px)))
    return out
