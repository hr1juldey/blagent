"""visual_gate.py: render the PRESETS of a material pass and run the G_VISUAL_READ rows (src/blagent/smith/visual_gate.py).

One call does what used to cost the main model its tokens: render each preset view (Cycles, CUDA without OptiX by
default, OpenImageDenoise on CPU, exposure calibrated so the ROI sits near mid-grey, --res2x for 2x pixel density on
the surface), measure the ROI, send the zoom crops plus the PARAMETERISED context (--intent, the pass's claim files,
skill_gates' bands, the previous gate's verdict) to Muse Glimmer on Magnitude with the fixed rubric, and print the rows.
usage: python scripts/visual_gate.py --blend B --name v38 --intent "..." [--views daub_close,plinth_close,room]
                                   [--spp 64] [--res 1280x720] [--res2x] [--device CUDA|CPU] [--no-llm] [--claims a,b]
"""
import argparse, json, math, os, pathlib, subprocess, sys, threading, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import numpy as np
from blagent.smith import visual_gate as vg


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--blend', required=True); ap.add_argument('--name', required=True)
    ap.add_argument('--views', default=','.join(vg.DEFAULT_VIEWS), help='preset names (daub_close, plinth_close, room) or a json file')
    ap.add_argument('--spp', type=int, default=64); ap.add_argument('--res', default='1280x720'); ap.add_argument('--res2x', action='store_true')
    ap.add_argument('--device', default='CUDA', help='CUDA (no OptiX) or CPU')
    ap.add_argument('--no-llm', action='store_true'); ap.add_argument('--reuse', action='store_true', help='judge the existing renders of this name again (no render)')
    ap.add_argument('--intent', default='', help='one or two sentences: what this pass changed and what it wants seen')
    ap.add_argument('--claims', default='', help='claim names the pass compiled (default: the claim materials in the blend)')
    ap.add_argument('--bands', default='', help='json overrides of the bands (default: skill_gates constants)')
    ap.add_argument('--url', default=os.environ.get('GLIMMER_URL', vg.DEFAULT_URL)); ap.add_argument('--model', default=os.environ.get('GLIMMER_MODEL', vg.DEFAULT_MODEL))
    a = ap.parse_args()
    import bpy
    from PIL import Image
    from blagent.smith import skill_gates
    views = ([dict(v, name=v.get('name', f'view{i}')) for i, v in enumerate(json.loads(pathlib.Path(a.views).read_text()))]
             if a.views.endswith('.json') else [dict(vg.PRESETS[n.strip()], name=n.strip()) for n in a.views.split(',') if n.strip()])
    W, H = (int(x) for x in a.res.lower().split('x')); rs = 2 if a.res2x else 1
    out = ROOT / 'out' / 'room' / 'gate' / a.name; out.mkdir(parents=True, exist_ok=True)
    log = open(out / 'run.log', 'w')
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    bpy.context.window.scene = bpy.data.scenes['Room']
    scn = bpy.context.scene; scn.frame_set(60)
    claims = [c.strip() for c in a.claims.split(',') if c.strip()] or sorted({m.name for m in bpy.data.materials if m.get('bl_claim')})
    bands_override = json.loads(a.bands) if a.bands else None
    ctx = vg.build_context(a.name, a.intent, claims, bands_override, vg.last_verdicts(a.name))
    print('context: claims', claims, '| last verdicts from', list(ctx['last_verdicts']), flush=True)
    scn.render.engine = 'CYCLES'
    if a.device.upper() == 'CUDA':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'CUDA'; prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == 'CUDA')            # never OPTIX: the BVH and the OptiX denoiser are the VRAM hogs
        scn.cycles.device = 'GPU'
    else:
        scn.cycles.device = 'CPU'; scn.render.threads_mode = 'FIXED'; scn.render.threads = 8
    scn.cycles.samples = a.spp; scn.cycles.use_adaptive_sampling = True
    scn.cycles.use_denoising = True; scn.cycles.denoiser = 'OPENIMAGEDENOISE'
    scn.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; scn.cycles.denoising_use_gpu = False
    scn.render.resolution_x, scn.render.resolution_y = W * rs, H * rs; scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = 'PNG'
    camd = bpy.data.cameras.new('GateCam'); cam = bpy.data.objects.new('GateCam', camd)
    scn.collection.objects.link(cam); camd.sensor_width = 36.0
    results = []
    for v in views:
        if isinstance(v['cam'], str):
            scn.camera = bpy.data.objects[v['cam']]
        else:
            scn.camera = cam; cam.location = v['cam']; cam.rotation_euler = [math.radians(x) for x in v['rot']]; camd.lens = v.get('lens', 35)
        x0, x1, y0, y1 = v['roi']
        def render(path, spp, exp):
            scn.cycles.samples = spp; scn.view_settings.exposure = exp; scn.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            return np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
        t0 = time.time()
        fp = out / f"{v['name']}.png"
        if a.reuse and fp.exists():                   # the render is already there: judge it again with a new intent or rubric
            full = np.asarray(Image.open(fp).convert('RGB')).astype(np.float32) / 255.0
            exp, peak, rt = v.get('exposure', 0.0), 0, 0.0
        else:
          with VramWatch() as watch:
            probe = render(out / f"{v['name']}_probe.png", 8, -0.55)
            h, w = probe.shape[:2]; lum = probe @ np.array([.2126, .7152, .0722], dtype=np.float32)
            exp = vg.exposure_for(lum[int(h * y0):int(h * y1), int(w * x0):int(w * x1)])
            full = render(fp, a.spp, exp); peak = watch.peak
          rt = time.time() - t0
        h, w = full.shape[:2]
        crop = full[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]
        cp = out / f"{v['name']}_zoom.png"; Image.fromarray((np.clip(crop, 0, 1) * 255).astype(np.uint8)).save(cp)
        lum = crop @ np.array([.2126, .7152, .0722], dtype=np.float32)
        r = dict(view=v['name'], question=v.get('question', ''), family=v.get('family'), render_s=round(rt, 1), vram_peak_mib=peak, exposure=exp,
                 res=[w, h], crop_px=[crop.shape[1], crop.shape[0]], zoom=rs, metrics=vg.roi_metrics(lum), zoom_png=str(cp))
        results.append(r)
        print(f"rendered {v['name']}: {rt:.0f}s, VRAM peak {peak} MiB, exposure {exp}, crop {crop.shape[1]}x{crop.shape[0]}, metrics {r['metrics']}", flush=True)
    if not a.no_llm:
        for r in results:
            try:
                ans, reasoning, secs = vg.ask(a.url, a.model, vg.prompt_for(ctx, r), [(f"IMAGE: {r['view']} — {r['question']}", pathlib.Path(r['zoom_png']).read_bytes())])
                r['answer'] = ans; r['llm_seconds'] = round(secs, 1); r['reasoning_head'] = reasoning
                (out / f"{r['view']}_llm.txt").write_text(ans + '\n--- reasoning head ---\n' + reasoning)
                print(f"Glimmer {r['view']}: {secs:.0f}s", flush=True)
            except Exception as e:
                r['error'] = str(e); print('LLM gate failed:', r['view'], e, flush=True)
    rows = vg.run_visual(results, bands=ctx['bands'])
    for r in rows:
        print(skill_gates.fmt(r), flush=True)
    (out / 'gate.json').write_text(json.dumps(dict(name=a.name, blend=a.blend, spp=a.spp, device=a.device, zoom=rs, intent=a.intent,
                                                   claims=claims, context=ctx, views=results, rows=rows), indent=1))
    bad = skill_gates.failed(rows)
    print(f"GATE {a.name}: {len(rows)} rows, {len(bad)} failed -> {out / 'gate.json'}", flush=True)
    log.close()


if __name__ == '__main__':
    main()
