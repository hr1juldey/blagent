"""Fast preview renders (detached, headless, EEVEE): the iteration loop the owner asked for. Opens a blend, renders
three fixed cameras at 960x540 with EEVEE (seconds per view, not Cycles), saves previews to out/room/lab/preview/.
Run: PYTHONPATH=src .venv/bin/python scripts/preview.py [blend] [--engine EEVEE|CYCLES]"""
import sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB = ROOT / 'out' / 'room' / 'lab'
sys.path.insert(0, str(ROOT / 'src'))
VIEWS = (('front', (-1.0, -11.0, 2.2), (10.5, 12.5, 3.8), 26.0),
         ('close', (2.0, 3.0, 2.3), (9.5, 13.5, 3.2), 30.0),
         ('ground', (4.0, -6.0, 0.9), (12.0, 8.0, 0.2), 35.0))


def main():
    import bpy
    from mathutils import Vector
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    blend = pathlib.Path(args[0]) if args else sorted(LAB.glob('materials_v*.blend'))[-1]
    engine = 'CYCLES' if '--engine' in sys.argv and sys.argv[sys.argv.index('--engine') + 1] == 'CYCLES' else 'BLENDER_EEVEE'
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    sc.render.engine = engine
    if engine == 'BLENDER_EEVEE':
        try:
            sc.eevee.taa_render_samples = 16
        except Exception:
            pass
    else:
        sc.cycles.samples = 32; sc.cycles.use_denoising = True
        try:
            prefs = bpy.context.preferences.addons['cycles'].preferences
            dev = sys.argv[sys.argv.index('--device') + 1] if '--device' in sys.argv else 'OPTIX'
            prefs.compute_device_type = dev
            prefs.get_devices()
            n = 0
            for d in prefs.devices:
                d.use = (d.type == dev)
                n += int(d.use)
            sc.cycles.device = 'GPU' if n else 'CPU'
            print('cycles devices', [(d.name, d.type, d.use) for d in prefs.devices])
        except Exception as e:
            print('gpu setup failed', e)
    sc.render.resolution_x = 960; sc.render.resolution_y = 540; sc.render.threads_mode = 'FIXED'; sc.render.threads = 8
    cam = sc.camera
    out = LAB / 'preview'; out.mkdir(exist_ok=True)
    tag = blend.stem
    times = []
    for nm, loc, tgt, lens in VIEWS:
        cam.location = loc; cam.data.lens = lens
        d = Vector(tgt) - Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(out / f'{tag}_{nm}.png')
        t0 = time.time(); bpy.ops.render.render(write_still=True, scene='Room'); times.append((nm, round(time.time() - t0, 1)))
    print('preview', blend.name, engine, times)


if __name__ == '__main__':
    main()
