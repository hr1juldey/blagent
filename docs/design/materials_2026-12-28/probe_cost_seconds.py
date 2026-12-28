"""I10 measured: the cost units calibrated to SECONDS at the harness's camera (the probe render's
orthographic camera, white world, Cycles 8 samples, no denoise), 1080p (1920x1080), on this box:
CPU fixed at 8 of 16 threads (the owner's law) and GPU OptiX (RTX 3060 12 GB, free since 25 Dec).

usage: .venv/bin/python probe_cost_seconds.py     (from the repo root; writes probe_out/cost_seconds.json
and probe_out/cost_seconds.md, and prints the table and the fits)

The ladder: seven claims hand-built at costs 10, 15, 20, 25, 30, 35, 40 (asserted against
matclaim.cost before compiling: the cost column is the schema's own count, fields shared between
layers counted once, every layer needs its sourced rough and metal per I9). Each material renders
four times per device (one warmup — shader and kernel compile — then three timed); the table's
seconds are the median of the three, taken from matclaim.RENDER_SECONDS[0] so the EXR write and
read are NOT in the measurement. The fit is least squares seconds = a + b x cost; R^2 reported per
device; the 40-unit budget restated in seconds against the cycle's 90 s rule (room_driver: the one
command, rebuild + audit + looks, under 90 s on this machine).
"""
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent.parent / 'src'))

import numpy as np

from blagent.smith import matclaim


def C(v, tag, src):
    return {"v": v, "tag": tag, "src": src}


def layer(name, field, rough=0.6):
    return dict(name=name, color=[C("#666055", "assumed", "benchmark"), C("#8f8a7d", "assumed", "benchmark")],
                field=field, rough=C(rough, "assumed", "benchmark: finish class"), metal=C(0.0, "adopted", "benchmark: a dielectric"))


def noise(detail, size):
    return dict(kind="noise", size=C(size, "assumed", "benchmark"), detail=C(detail, "assumed", "benchmark"))


def cells(detail, size):
    return dict(kind="cells", size=C(size, "assumed", "benchmark"), detail=C(detail, "assumed", "benchmark"))


# the ladder: (name, fields, layers) -> cost(claim) == sum(fields) + len(layers) + 6, asserted below
LADDER = [
    (10, [noise(2, 0.5)]),
    (15, [noise(4, 0.4), noise(1, 0.9)]),
    (20, [noise(4, 0.4), noise(2, 0.6), noise(2, 1.4)]),
    (25, [noise(4, 0.4), noise(3, 0.7), noise(2, 0.6), noise(2, 1.4)]),
    (30, [noise(4, 0.4), noise(3, 0.7), noise(3, 1.1), noise(2, 0.6), noise(2, 1.4)]),
    (35, [cells(1, 0.8), noise(3, 0.7), noise(1, 0.9), noise(0, 1.6)]),
    (40, [cells(2, 0.8), noise(4, 0.4)]),
]


def claim_at(target, fields):
    c = dict(name=f"_bench_{target}", layers=[layer(f"l{i}", f) for i, f in enumerate(fields)])
    got = matclaim.cost(c)
    assert got == target, f"ladder: cost {got} != {target}"
    return c


def enable_gpu():
    import bpy
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    try:
        prefs.get_devices()
    except Exception:
        pass
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    return [f"{d.type}:{d.name}" for d in prefs.devices if d.use]


def bench(device, threads, mats, reps=5):
    """seconds per material at 1080p: warmup once (shader/kernel compile), then five timed renders.
    The table's seconds are the MINIMUM (the least-contended run: this box shares its CPU with the
    live build harness and its GPU with the owner's editor; a median is a measurement of the
    neighbours too). All five reps are recorded."""
    out = []
    for target, m in mats:
        matclaim.probe_render(m, 1920, 3.0, res_y=1080, device=device, threads=threads)  # warmup
        ts = []
        for _ in range(reps):
            matclaim.probe_render(m, 1920, 3.0, res_y=1080, device=device, threads=threads)
            ts.append(matclaim.RENDER_SECONDS[0])
        out.append(dict(cost=target, seconds=round(float(min(ts)), 4), reps=[round(t, 3) for t in ts]))
        print(f"  {device} cost {target}: min {out[-1]['seconds']:.3f} s  reps {[round(t, 3) for t in ts]}")
    return out


def fit(rows, key='cost'):
    x = np.array([r[key] for r in rows], float)
    y = np.array([r['seconds'] for r in rows], float)
    b, a = np.polyfit(x, y, 1)
    r2 = 1 - ((y - (a + b * x)) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return dict(slope_per_unit=round(float(b), 4), intercept=round(float(a), 4), r2=round(float(r2), 4),
                budget40_seconds=round(float(a + 40 * b), 3))


if __name__ == '__main__':
    mats = []
    for target, fields in LADDER:
        c = claim_at(target, fields)
        m = matclaim.compile_material(c)
        mats.append((target, m, len(fields)))
    print("== CPU (8 of 16 threads, fixed) ==")
    cpu = bench('CPU', 8, [(t, m) for t, m, _ in mats])
    for r, n in zip(cpu, [nl for _, _, nl in mats]):
        r['layers'] = n
    print("== GPU (OptiX) ==")
    print("  devices:", enable_gpu())
    gpu = bench('GPU', None, [(t, m) for t, m, _ in mats])
    for r, n in zip(gpu, [nl for _, _, nl in mats]):
        r['layers'] = n
    fits = {dev: dict(cost=fit(rows, 'cost'), layers=fit(rows, 'layers'))
            for dev, rows in (('cpu', cpu), ('gpu', gpu))}
    for dev, f in fits.items():
        print(f"== fit {dev} by COST: {f['cost']['slope_per_unit']} s per unit, intercept "
              f"{f['cost']['intercept']} s, R2 {f['cost']['r2']}, 40 units = {f['cost']['budget40_seconds']} s ==")
        print(f"== fit {dev} by LAYERS: {f['layers']['slope_per_unit']} s per layer, intercept "
              f"{f['layers']['intercept']} s, R2 {f['layers']['r2']} ==")
    verdict = {}
    for dev, f in fits.items():
        verdict[dev] = ("PASS: R2 above 0.8, the units predict time" if f['cost']['r2'] > 0.8 else
                        "FALLS SHORT: the units do not predict time; the blend-group chain (the layer "
                        f"count) does, R2 {f['layers']['r2']} by layers against {f['cost']['r2']} by cost")
    doc = dict(
        camera="the harness's probe camera (matclaim.probe_render): orthographic, white world, Cycles, 8 samples, no denoise",
        resolution="1920x1080", plane_width_m=3.0, cpu_threads=8, gpu_device="OptiX, RTX 3060 12 GB",
        cycle_rule="room_driver.cycle: the one command (rebuild + audit + looks) under 90 s on this machine",
        stat="min of five timed renders after a warmup (the least-contended run; all five recorded)",
        cpu=cpu, gpu=gpu, fits=fits, verdict=verdict,
        budget_restatement={
            dev: f"the whole 40-unit budget renders one 1080p frame in {f['cost']['budget40_seconds']} s "
                 f"({f['cost']['slope_per_unit']} s per unit); against the cycle's 90 s rule that is "
                 f"{round(90 / f['cost']['budget40_seconds'], 1)} budget-material frames per cycle"
            for dev, f in fits.items()},
        date=time.strftime('%Y-%m-%d %H:%M'))
    out = HERE / 'probe_out'
    out.mkdir(exist_ok=True)
    (out / 'cost_seconds.json').write_text(json.dumps(doc, indent=1))
    md = ["# I10: cost in seconds at the harness's camera (1080p, 8 samples)", "",
          "CPU fixed at 8 of 16 threads; GPU OptiX (RTX 3060 12 GB). Seconds are the minimum of five",
          "timed renders after a warmup (the least-contended run; this box is shared), the render",
          "operator alone (the EXR write and read are excluded).", "",
          "| cost | layers | CPU s | GPU s |", "|---|---|---|---|"]
    for c, g in zip(cpu, gpu):
        md.append(f"| {c['cost']} | {c['layers']} | {c['seconds']:.3f} | {g['seconds']:.3f} |")
    for dev, f in fits.items():
        md += ["", f"## {dev}",
               f"- by COST: {f['cost']['slope_per_unit']} s per unit, intercept {f['cost']['intercept']} s, "
               f"R2 = {f['cost']['r2']}",
               f"- by LAYERS: {f['layers']['slope_per_unit']} s per layer, intercept "
               f"{f['layers']['intercept']} s, R2 = {f['layers']['r2']}",
               f"- **40 units = {f['cost']['budget40_seconds']} s** "
               f"({round(90 / f['cost']['budget40_seconds'], 1)} budget-material frames per 90 s cycle)",
               f"- verdict: {verdict[dev]}"]
    (out / 'cost_seconds.md').write_text("\n".join(md) + "\n")
    print("\n".join(md))
