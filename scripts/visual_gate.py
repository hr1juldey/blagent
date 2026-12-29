"""visual_gate.py: render the PRESETS of material passes and run the G_VISUAL_READ rows (src/blagent/smith/visual_gate.py).

BATCH MODE (owner, 29 Dec): `--variants materials_v38,materials_v39,...` renders EVERY variant x view in ONE GPU window
(Magnitude stopped, CUDA without OptiX, OpenImageDenoise on CPU, exposure calibrated to the ROI, 2x pixel density crops),
then loads the model (19 s: the kernel tuning is cached per configuration in ~/.magnitude/cache) and judges every crop in
one sitting, with the planned view metadata (lens, FOV, distance, pixel pitch, crop size in cm) inside the prompt.
Each variant's intent is its pass script's docstring (scripts/weather_<tag>.py); claims come from the blend's claim
materials; bands from skill_gates; the last verdict from the previous gate.json. Never a hand-written json.
usage: python scripts/visual_gate.py --variants materials_v38,materials_v39 [--views daub_close,plinth_close,room]
                                   [--spp 64] [--res 1280x720] [--res2x] [--device CUDA|CPU] [--no-llm] [--keep-model]
       python scripts/visual_gate.py --blend B --name v38 [--intent "..."] [--claims a,b] [--reuse]   (single pass)
"""
import argparse, json, math, os, pathlib, subprocess, sys, threading, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import numpy as np
from blagent.smith import visual_gate as vg

MAG = os.path.expanduser('~/.magnitude/bin/magnitude')
LAB = ROOT / 'out' / 'room' / 'lab'


class VramWatch:
    """samples nvidia-smi memory.used every 2 s while alive; peak_mib is the reading to quote."""
    def __init__(self):
        self.peak = 0; self._stop = False; self._t = threading.Thread(target=self._run, daemon=True)
    def _run(self):
        while not self._stop:
            try:
                v = int(subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0])
                self.peak = max(self.peak, v)
            except Exception:
                pass
            time.sleep(2)
    def __enter__(self): self._t.start(); return self
    def __exit__(self, *a): self._stop = True; self._t.join(timeout=5)


def vram_free_gb():
    try:                                                                                                   # 29 Dec: the GPU fell off the bus (Xid 79); nvidia-smi then prints words, not numbers
        o = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0]
        used, total = (int(x) for x in o.split(',')); return (total - used) / 1024
    except Exception:
        return 0.0


SCENE_COST = {}                                                                                               # variant -> the cost measured in render_variant
def scene_cost_rows(variant, a):
    from blagent.scene import cost as scene_cost
    sc = SCENE_COST.get(variant)
    return scene_cost.cost_rows(sc, vram_gb=getattr(a, 'vram_gb', None)) if sc else []


def model_state():
    try:
        return subprocess.run([MAG, 'models', 'show', vg.DEFAULT_MODEL], capture_output=True, text=True, timeout=30).stdout
    except Exception:
        return ''


def model_stop():
    subprocess.run([MAG, 'models', 'stop', vg.DEFAULT_MODEL], capture_output=True, text=True, timeout=60)
    for _ in range(20):
        if vram_free_gb() > 6:
            return True
        time.sleep(1)
    return vram_free_gb() > 2.5


def model_load():
    subprocess.run([MAG, 'models', 'load', vg.DEFAULT_MODEL], capture_output=True, text=True, timeout=60)
    for _ in range(100):
        s = model_state()
        if 'Ready' in s:
            return True
        if 'Failed' in s:
            return False
        time.sleep(2)
    return False


def view_meta(view, res_x, res_y, zoom, distance_m, lens_mm=None):
    """the planning the judge is given: lens, FOV, distance to the surface, pixel pitch there, the crop's size in cm."""
    sensor = 36.0; lens = lens_mm or view.get('lens', 35)
    hfov = 2 * math.degrees(math.atan(sensor / 2 / lens))
    x0, x1, y0, y1 = view['roi']
    width_m = 2 * distance_m * math.tan(math.radians(hfov / 2))        # the full frame's width at the surface
    height_m = width_m * res_y / res_x
    return dict(lens_mm=round(lens, 1), hfov_deg=round(hfov, 1), distance_m=round(distance_m, 2),
                px_pitch_mm=round(width_m / (res_x * zoom) * 1000, 2),                 # per crop pixel (zoom = pixel density)
                crop_cm=[round(width_m * (x1 - x0) * 100), round(height_m * (y1 - y0) * 100)],
                full_frame_m=[round(width_m, 2), round(height_m, 2)])


def render_variant(bpy, Image, cam, camd, variant, views, a, device, out_dir, blend_path=None):
    """render every view of one variant; returns (the blend's claim names, the view results with metadata)."""
    bpy.ops.wm.open_mainfile(filepath=blend_path or str(LAB / f'{variant}.blend'))
    bpy.context.window.scene = bpy.data.scenes['Room']; scn = bpy.context.scene; scn.frame_set(60)
    claims = sorted({m.name for m in bpy.data.materials if m.get('bl_claim')})
    from blagent.scene import cost as scene_cost                                          # the scene cost law (29 Dec): measured on every render, before it
    SCENE_COST[variant] = scene_cost.measure(); scene_cost.report(SCENE_COST[variant])
    (out_dir / f'{variant}_scene_cost.json').write_text(json.dumps(SCENE_COST[variant], indent=1))
    camd = bpy.data.cameras.new('GateCam'); cam = bpy.data.objects.new('GateCam', camd); camd.sensor_width = 36.0   # after the load: a camera made before it is dead RNA
    scn.collection.objects.link(cam)
    W, H = (int(x) for x in a.res.lower().split('x')); rs = 2 if a.res2x else 1
    scn.render.engine = 'CYCLES'
    if device.upper() == 'CUDA':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'; prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'CUDA')            # never OPTIX: the BVH and the OptiX denoiser are the VRAM hogs
        scn.cycles.device = 'GPU'
    else:
        scn.cycles.device = 'CPU'; scn.render.threads_mode = 'FIXED'; scn.render.threads = 8
    spp = a.spp if device.upper() == 'CUDA' else max(16, a.spp // 2)   # 4x the pixels on CPU: half the samples
    scn.cycles.samples = spp; scn.cycles.use_adaptive_sampling = True
    scn.cycles.use_denoising = True; scn.cycles.denoiser = 'OPENIMAGEDENOISE'
    scn.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; scn.cycles.denoising_use_gpu = False
    scn.render.resolution_x, scn.render.resolution_y = W * rs, H * rs; scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = 'PNG'
    vdir = out_dir / variant; vdir.mkdir(parents=True, exist_ok=True)
    results = []
    for v in views:
        if isinstance(v['cam'], str):
            scn.camera = bpy.data.objects[v['cam']]
        else:
            scn.camera = cam; cam.location = v['cam']; cam.rotation_euler = [math.radians(x) for x in v['rot']]; camd.lens = v.get('lens', 35)
        x0, x1, y0, y1 = v['roi']
        cam_ob = scn.camera
        def render(path, spp_, exp):
            scn.cycles.samples = spp_; scn.view_settings.exposure = exp; scn.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            return np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
        dist = v.get('distance_m')                 # the distance to the surface along the ROI centre ray (one ray)
        if not dist:
            try:
                dg = bpy.context.evaluated_depsgraph_get(); frame = cam_ob.data.view_frame(scene=scn)
                tl, bl = cam_ob.matrix_world @ frame[3], cam_ob.matrix_world @ frame[2]
                p = tl + (bl - tl) * ((y0 + y1) / 2); d = (p - cam_ob.matrix_world.translation).normalized()
                hit, loc, nrm, idx, obj, mat = scn.ray_cast(dg, cam_ob.matrix_world.translation, d)
                dist = (loc - cam_ob.matrix_world.translation).length if hit else 2.0
            except Exception:
                dist = 2.0
        fp = vdir / f"{v['name']}.png"; t0 = time.time()
        with VramWatch() as watch:
            probe = render(vdir / f"{v['name']}_probe.png", 8, -0.55)
            h, w = probe.shape[:2]; lum = probe @ np.array([.2126, .7152, .0722], dtype=np.float32)
            exp = 0.0 if a.no_cal else vg.exposure_for(lum[int(h * y0):int(h * y1), int(w * x0):int(w * x1)])   # --no-cal: the exposure is left at 0 so a material's own darkness shows (the calibration undoes a darkening of the wood)
            full = render(fp, spp, exp); peak = watch.peak
        rt = time.time() - t0; h, w = full.shape[:2]
        crop = full[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]
        cp = vdir / f"{v['name']}_zoom.png"; Image.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).save(cp)
        lum = crop @ np.array([.2126, .7152, .0722], dtype=np.float32)
        lens = cam_ob.data.lens
        meta = view_meta(v, w, h, rs, dist, lens)
        r = dict(variant=variant, view=v['name'], question=v.get('question', ''), family=v.get('family'), render_s=round(rt, 1),
                 vram_peak_mib=peak, exposure=exp, res=[w, h], crop_px=[crop.shape[1], crop.shape[0]], zoom=rs,
                 metrics=vg.roi_metrics(lum), zoom_png=str(cp), meta=meta)
        results.append(r)
        print(f"rendered {variant}/{v['name']}: {rt:.0f}s, VRAM peak {peak} MiB, {meta['lens_mm']} mm, {meta['distance_m']} m, pitch {meta['px_pitch_mm']} mm/px, "
              f"crop {crop.shape[1]}x{crop.shape[0]} px = {meta['crop_cm'][0]}x{meta['crop_cm'][1]} cm, metrics {r['metrics']}", flush=True)
    return claims, results


def intent_of(variant):
    """the pass's intent is its script's docstring: scripts/weather_<tag>.py for materials_<tag>."""
    tag = variant.replace('materials_', '')
    p = ROOT / 'scripts' / f'weather_{tag}.py'
    if p.exists():
        txt = p.read_text(); doc = txt.split('"""')[1] if txt.count('"""') >= 2 else txt[:400]
        return ' '.join(doc.replace('Builds materials', 'Builds').split())[:1400]
    return 'no pass script found for ' + variant


def judge(a, batch, out_root, bands_override=None):
    """Phase B: the model is loaded; every crop is judged with its planning in the prompt; rows per variant."""
    from blagent.smith import skill_gates
    summary = []
    for variant, (claims, results, intent) in batch.items():
        out = out_root / variant; out.mkdir(parents=True, exist_ok=True)
        ctx = vg.build_context(variant, intent, claims, bands_override, vg.last_verdicts(variant))
        if not a.no_llm:
            for r in results:
                try:
                    ans, reasoning, secs = vg.ask(a.url, a.model, vg.prompt_for(ctx, r), [(f"IMAGE: {r['view']} — {r['question']}", pathlib.Path(r['zoom_png']).read_bytes())])
                    r['answer'] = ans; r['llm_seconds'] = round(secs, 1); r['reasoning_head'] = reasoning
                    (out / f"{r['view']}_llm.txt").write_text(ans + '\n--- reasoning head ---\n' + reasoning)
                    print(f"Glimmer {variant}/{r['view']}: {secs:.0f}s", flush=True)
                except Exception as e:
                    r['error'] = str(e); print('LLM gate failed:', variant, r['view'], e, flush=True)
        rows = scene_cost_rows(variant, a) + vg.run_visual(results, bands=ctx['bands'])   # G_SCENE_COST beside G_VISUAL_READ
        (out / 'gate.json').write_text(json.dumps(dict(name=variant, intent=intent, claims=claims, context=ctx, views=results, rows=rows), indent=1))
        bad = skill_gates.failed(rows)
        print(f"GATE {variant}: {len(rows)} rows, {len(bad)} failed -> {out / 'gate.json'}", flush=True)
        for r in rows:
            print('  ' + skill_gates.fmt(r), flush=True)
        summary.append(dict(variant=variant, failed=len(bad), rows=len(rows),
                            verdicts={r['view']: (r.get('answer') or r.get('error') or '')[:500] for r in results}))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--blend', default=''); ap.add_argument('--name', default='')
    ap.add_argument('--variants', default='', help='blend stems under out/room/lab, comma separated: the batch')
    ap.add_argument('--views', default=','.join(vg.DEFAULT_VIEWS), help='preset names (daub_close, plinth_close, room) or a json file')
    ap.add_argument('--spp', type=int, default=64); ap.add_argument('--res', default='1280x720'); ap.add_argument('--res2x', action='store_true')
    ap.add_argument('--device', default='CUDA', help='CUDA (no OptiX) or CPU; in batch mode CUDA takes the model stopped')
    ap.add_argument('--vram-gb', type=float, default=None, help='the card the scene cost is budgeted against (default: BLAGENT_VRAM_GB, then nvidia-smi)')
    ap.add_argument('--no-llm', action='store_true'); ap.add_argument('--keep-model', action='store_true', help='batch: leave the model loaded (CPU when VRAM is short)')
    ap.add_argument('--no-cal', action='store_true', help='leave the exposure at 0 (no ROI calibration)')
    ap.add_argument('--reuse', action='store_true', help='single pass: judge the existing renders again (no render)')
    ap.add_argument('--intent', default=''); ap.add_argument('--claims', default=''); ap.add_argument('--bands', default='')
    ap.add_argument('--url', default=os.environ.get('GLIMMER_URL', vg.DEFAULT_URL)); ap.add_argument('--model', default=os.environ.get('GLIMMER_MODEL', vg.DEFAULT_MODEL))
    a = ap.parse_args()
    import bpy
    from PIL import Image
    views = ([dict(v, name=v.get('name', f'view{i}')) for i, v in enumerate(json.loads(pathlib.Path(a.views).read_text()))]
             if a.views.endswith('.json') else [dict(vg.PRESETS[n.strip()], name=n.strip()) for n in a.views.split(',') if n.strip()])
    camd = None; cam = None                     # made per blend inside render_variant (after the file load)
    need_gb = 2.5 if a.res2x else 2.0
    # ------------------------------------------------------------------ batch: one GPU window, then one sitting
    if a.variants:
        out_root = ROOT / 'out' / 'room' / 'gate' / f"_batch_{time.strftime('%H%M%S')}"; out_root.mkdir(parents=True, exist_ok=True)
        variants = [v.strip() for v in a.variants.split(',') if v.strip()]
        device = a.device
        if device.upper() == 'CUDA':
            if not a.keep_model and 'Ready' in model_state():
                print('stopping the model for the render window', flush=True); model_stop()
            if vram_free_gb() < need_gb:
                device = 'CPU'; print(f'not enough VRAM ({vram_free_gb():.1f} GB free) -> CPU', flush=True)
        batch = {}; t0 = time.time()
        for var in variants:
            claims, results = render_variant(bpy, Image, cam, camd, var, views, a, device, out_root)
            batch[var] = (claims, results, intent_of(var))
        print(f'render window: {time.time() - t0:.0f}s for {len(variants)} variants x {len(views)} views on {device}', flush=True)
        (out_root / 'manifest.json').write_text(json.dumps(dict(device=device, variants=variants, views=[v['name'] for v in views],
                                                                 results={k: v[1] for k, v in batch.items()}), indent=1))
        if not a.no_llm:
            if 'Ready' not in model_state():
                print('loading the model for the judging', flush=True); model_load()
            summary = judge(a, batch, out_root, json.loads(a.bands) if a.bands else None)
            (out_root / 'summary.json').write_text(json.dumps(summary, indent=1))
            print('BATCH', out_root, '| failed per variant:', {s['variant']: s['failed'] for s in summary}, flush=True)
        return
    # ------------------------------------------------------------------ single pass
    out_root = ROOT / 'out' / 'room' / 'gate'; out_root.mkdir(parents=True, exist_ok=True)
    out = out_root / a.name; out.mkdir(parents=True, exist_ok=True)
    variant = a.name
    device = a.device
    if device.upper() == 'CUDA' and vram_free_gb() < need_gb:
        device = 'CPU'; print(f'CUDA skipped: {vram_free_gb():.1f} GB free -> CPU', flush=True)
    rs = 2 if a.res2x else 1
    results = None; claims = [c.strip() for c in a.claims.split(',') if c.strip()]
    if a.reuse and (out / f"{views[0]['name']}.png").exists():
        results = []
        for v in views:
            fp = out / f"{v['name']}.png"; full = np.asarray(Image.open(fp).convert('RGB')).astype(np.float32) / 255.0
            h, w = full.shape[:2]; x0, x1, y0, y1 = v['roi']; crop = full[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]
            cp = out / f"{v['name']}_zoom.png"; Image.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).save(cp)
            lum = crop @ np.array([.2126, .7152, .0722], dtype=np.float32)
            results.append(dict(variant=variant, view=v['name'], question=v.get('question', ''), family=v.get('family'), metrics=vg.roi_metrics(lum), zoom_png=str(cp),
                                render_s=0, vram_peak_mib=0, exposure=0, res=[w, h], crop_px=[crop.shape[1], crop.shape[0]], zoom=rs, meta=view_meta(v, w, h, rs, v.get('distance_m', 2.0))))
    else:
        _, results = render_variant(bpy, Image, cam, camd, variant, views, a, device, out_root, blend_path=a.blend)
        if not claims:
            claims = sorted({m.name for m in bpy.data.materials if m.get('bl_claim')})
    intent = a.intent or intent_of(variant)
    summary = judge(a, {variant: (claims, results, intent)}, out_root, json.loads(a.bands) if a.bands else None)
    print('GATE', a.name, {s['variant']: s['failed'] for s in summary}, '->', out / 'gate.json')


if __name__ == '__main__':
    main()
