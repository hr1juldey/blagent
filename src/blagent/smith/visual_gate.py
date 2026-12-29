"""visual_gate: the look-and-judge gate of a material pass (29 Dec 2026, the owner's design).

The pattern is skill_gates': a gate function returns rows (code, value, bar, ok, why) that CAN fail; a runner collects them;
`failed(rows)` and `fmt(row)` are the shared ones. What is new is that one row's evidence comes from a local multimodal
model (Muse Glimmer on Magnitude) instead of numpy: the render crop, the pass context and a fixed JSON rubric go to the
model, its answer comes back as data. Nothing here reasons in the main model: the main model reads `fmt` lines.

Pure python (numpy, urllib): bpy stays in scripts/visual_gate.py, which renders the PRESETS and calls run_visual().
"""
import base64
import json
import math
import pathlib
import re
import time
import urllib.request

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_URL = 'http://127.0.0.1:10100/inference/v1/chat/completions'
DEFAULT_MODEL = 'hf:magnitudedev/Muse-Glimmer-1.5-30B-GGUF/IQ2_XXS/Muse-Glimmer-1.5-30B-IQ2_XXS.gguf'
CONFIDENCE_MIN = 0.6          # under this the read is UNCERTAIN: a finding, not a pass
SEVERITY_MAX = 2              # a severity-3 fault (breaks the illusion) fails the gate however confident

PRESETS = {  # the measured QA cameras of 29 Dec: name -> view (cam, rot deg, lens, ROI fractions); 'room' is the house camera
    'daub_close': dict(cam=[7.1, 9.55, 2.75], rot=[88, 0, 0], lens=35, roi=[0.20, 0.812, 0.515, 0.995], family='lime', distance_m=2.58,   # the wall face at y=12.13
                       question='Does this read as hand-troweled limewash on earth plaster (smooth creamy wash, broad lighter patches over a darker tan substrate, fine grain) or as roughcast stucco / sandpaper / plastic?'),
    'plinth_close': dict(cam=[7.1, 10.45, 0.72], rot=[88, 0, 0], lens=35, roi=[0.22, 0.78, 0.30, 0.80], family='stone', distance_m=1.78,   # the plinth face at y=12.23
                         question='Does this read as coursed rubble masonry (irregular bedded stones, per-stone value, recessed mortar joints that shade, chipped arrises) or as a drawn / cracked-pavement pattern?'),
    'room': dict(cam='house_cam', roi=[0.0, 1.0, 0.0, 1.0], family=None, distance_m=22.0,     # house_cam at (-1,-11,2.2) to the house centre
                 question='Which two material areas break the photo-real illusion most in this whole-house view, and why (one line each)?'),
    # 29 Dec, the owner's word: do not always look at the same place. Four more places on the house (bounds read from materials_v43):
    'pier_raking': dict(cam=[8.4, 6.0, 0.75], rot=[88, 0, -55], lens=50, roi=[0.30, 0.70, 0.30, 0.72], family='stone', distance_m=2.9,   # footing1 (10.5-11.1, 7.25-7.86) seen along the tall house front, raking
                        question='Seen at a raking angle along the wall: do the pier stones and their joints read as real coursed rubble with depth, or as a flat pattern? Where does the illusion break first?'),
    'gable_mid': dict(cam=[13.9, -1.5, 7.0], rot=[90, 0, 0], lens=35, roi=[0.25, 0.75, 0.28, 0.72], family='lime', distance_m=9.0,   # the tall gable (x 9.8-17.9, z 6.1-10.2, face y 7.45)
                      question='The gable at 9 m: does the limewashed daub read as a real wall (broad wash, fine grain, soft relief) or as a flat printed sheet? What breaks it first?'),
    'plinth_ground': dict(cam=[7.1, 11.2, 0.35], rot=[84, 0, 0], lens=35, roi=[0.25, 0.75, 0.35, 0.80], family='stone', distance_m=1.0,   # the long base front (y 12.21) where it meets the ground
                          question='The base course meets the ground at 1 m: do the stones, the mortar and the ground line read as real (damp, splash, soil against stone) or as clean CG? What breaks it first?'),
    'eave_daub': dict(cam=[7.1, 10.2, 3.2], rot=[96, 0, 0], lens=35, roi=[0.25, 0.75, 0.30, 0.75], family='lime', distance_m=2.0,   # the long wall top (z to 3.95) under the long roof (from 3.7)
                      question='The wall top under the eave at 2 m: do the daub, the eave shadow line and the roof edge read as real, or as CG? What breaks it first?'),
    'stairs_rail': dict(cam=[7.6, 9.9, 1.7], rot=[61.8, 0, -116.6], lens=50, roi=[0.2, 0.8, 0.3, 0.8], family='wood', distance_m=1.4,  # standing on the side deck at the foot of the flight, beside the rail's lower end (1.3 m): the handrail, the balusters, the tread ends at the stringer
                         question='The rail at 1.4 m from beside: handrail worn pale, balusters uneven, tread ends torn'),
    'stairs_foot': dict(cam=[7.4, 8.9, 0.55], rot=[73.9, 0, -97.1], lens=35, roi=[0.15, 0.85, 0.25, 0.85], family='wood', distance_m=1.25,  # low at the foot of the flight: the first treads, the stringer's foot and the ground line (moss, rot, drip streaks)
                         question='At the foot of the stair, 1.25 m: the lowest treads, the stringer foot, the ground line: moss, lichen, rot (brown, white or black), drip streaks: which are there, which are missing?'),
    'stairs_close': dict(cam=[6.5, 5.5, 1.6], rot=[94, 0, -43], lens=35, roi=[0.20, 0.80, 0.25, 0.85], family='wood', distance_m=4.4,   # the flight 'steps' (8.4-10.5, 8.0-9.5, 0-2.6) from its front left
                         question='The outdoor wooden stair at 4 m: does the wood read as weathered (silver-grey, grain ridges, checks, rounded nosings, algae on the up faces) or as new? What breaks it first?'),
    'stairs_detail': dict(cam=[7.2, 8.55, 1.55], rot=[61, 0, -91.6], lens=40, roi=[0.15, 0.85, 0.30, 0.85], family='wood', distance_m=2.1,  # walking up to the flight: eyes 1.55 m, 1.8 m before the first step, looking down 29 deg (rot_x 61) at the nosings of treads 3 to 5 (owner, 30 Dec: a close-up is taken by walking closer, never from under or inside the stair)
                          question='Treads at two metres, standing before the stair: grain, checks, nail heads, rust stains, crushed fibres, worn nosings, torn ends: which are there, which are missing, versus an old outdoor stair?'),
}
DEFAULT_VIEWS = ['daub_close', 'plinth_close']
RUBRIC = """You are a plasterer, stonemason and VFX material supervisor judging a render crop as a photo-real material target.
Answer with ONE JSON object and nothing else (no markdown fences), exactly this shape:
{"reads_as": "<what the surface reads as, one phrase>", "verdict": "pass"|"fail", "confidence": <0..1>,
 "faults": [{"what": "<one line>", "where": "<region or scale>", "severity": <1..3>}],
 "fix": "<the single highest-leverage fix, one sentence>",
 "scores": {"patchiness": <0..10>, "grain": <0..10>, "relief": <0..10>, "colour": <0..10>}}
Judge against the question and the context (what the pass intended, the measured numbers and their bands). Be candid; severity 3 = breaks the illusion."""


# ---------------------------------------------------------------- pure parts
def parse_json_answer(text):
    """the model's answer -> dict; tolerates fences and leading prose. ValueError with the head of the text when it is not one object."""
    if not text:
        raise ValueError('empty answer')
    t = re.sub(r'\s*```$', '', re.sub(r'^```(?:json)?\s*', '', text.strip()))
    i, j = t.find('{'), t.rfind('}')
    if i < 0 or j <= i:
        raise ValueError('no JSON object in: ' + t[:120])
    try:
        return json.loads(t[i:j + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f'{e} in: ' + t[i:i + 120])


def roi_metrics(lum):
    """mean, std, mean gradient and high-pass std (k=9) of a luminance patch in 0..1 display units: the bands' units."""
    a = np.asarray(lum, dtype=np.float32); k = 9
    box = np.cumsum(np.cumsum(np.pad(a, k, mode='edge'), 0), 1); box = np.pad(box, ((1, 0), (1, 0)))
    s = box[2 * k + 1:, 2 * k + 1:] - box[:-2 * k - 1, 2 * k + 1:] - box[2 * k + 1:, :-2 * k - 1] + box[:-2 * k - 1, :-2 * k - 1]
    hp = a - s / ((2 * k + 1) ** 2)
    return dict(mean=round(float(a.mean()), 4), std=round(float(a.std()), 4),
                grad=round(float((np.abs(np.diff(a, axis=1)).mean() + np.abs(np.diff(a, axis=0)).mean()) / 2), 4),
                hp=round(float(hp.std()), 4))


def s2l(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def exposure_for(lum_roi, anchor=0.214, start=-0.55):
    """the exposure that puts the ROI's linear mean on the anchor (mid-grey), from an 8 spp probe."""
    return round(start + math.log2(anchor / max(float(s2l(lum_roi).mean()), 1e-4)), 2)


# ---------------------------------------------------------------- the model
def ask(url, model, prompt, images, max_tokens=1200, effort='low', timeout=900):
    """images: [(label, png_bytes)] -> (content, reasoning_head, seconds). Raises on transport errors."""
    content = [{'type': 'text', 'text': prompt}]
    for label, b in images:
        content.append({'type': 'text', 'text': label})
        content.append({'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(b).decode()}})
    body = dict(model=model, messages=[dict(role='user', content=content)], max_tokens=max_tokens, temperature=0.2,
                reasoning_effort=effort)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    msg = out['choices'][0]['message']
    return msg.get('content') or '', (msg.get('reasoning_content') or '')[:400], time.time() - t0


# ---------------------------------------------------------------- the context, parameterised
def build_context(name, intent, claims, bands_override=None, last=None, claims_dir=None):
    """never a hand-written json per check: the intent is a CLI string, the claim summaries come from the claim files the
    pass compiled, the bands from skill_gates' constants, the last verdicts from the previous gate.json."""
    from blagent.smith import matclaim, skill_gates
    LAB = pathlib.Path(claims_dir) if claims_dir else ROOT / 'out' / 'room' / 'lab' / 'claims'
    fam = skill_gates.FAMILIES
    bands = {}
    for f in ('lime', 'stone', 'timber'):
        fb = fam.get(f, {})
        if fb.get('patch_std'):
            bands[f'patch_std_{f}'] = list(fb['patch_std']); bands[f'patch_gradient_{f}'] = list(fb.get('patch_gradient', ()))
    bands.update({'tilt_std_deg_lime': [0.8, 2.0], 'tilt_std_deg_stone': [1.5, 4.0], 'micro_distance_m': skill_gates.BUMP_MICRO_DISTANCE_M})   # 29 Dec: the judge passed lime at ~1 deg
    bands.update(bands_override or {})
    cl = []
    for cn in claims:
        p = LAB / f'{cn}.json'
        if not p.exists():
            continue
        c = matclaim.load(str(p)); f = skill_gates.family(c)
        cl.append(dict(claim=cn, family=f, layers=[dict(name=l['name'][:60], kind=l['field']['kind'], coverage=l.get('coverage', {}).get('v'),
                                                         relief_mm=l.get('relief', {}).get('v'), soft=l.get('soft', {}).get('v'),
                                                         colors=[x['v'] for x in l.get('color', [])]) for l in c['layers']],
                       spec={k: c[k]['v'] for k in ('micro', 'grain', 'macro', 'warp', 'vary', 'sheen') if k in c}))
    return dict(pass_name=name, intent=intent or 'no intent given', claims=cl, bands=bands, last_verdicts=last or {})


def last_verdicts(name, gate_root=None):
    """the llm verdict of the newest OTHER gate.json: what the gate said last time."""
    root = pathlib.Path(gate_root) if gate_root else ROOT / 'out' / 'room' / 'gate'
    cands = sorted((p for p in root.glob('*/gate.json') if p.parent.name != name), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in cands:
        try:
            g = json.loads(p.read_text())
        except Exception:
            continue
        v = next((v.get('llm') for v in g.get('views', []) if v.get('llm')), None)
        if v:
            return {p.parent.name: dict(verdict=v.get('verdict'), reads_as=v.get('reads_as'), faults=v.get('faults'), fix=v.get('fix'))}
    return {}


def prompt_for(ctx, view):
    """one view per call: the rubric, the pass context, this view's PLANNING (lens, FOV, distance, pixel pitch, crop size) and
    measured numbers, then the question. The judge is told what it is looking at, how far, and how fine it can see."""
    meta = view.get('meta') or {}
    plan = (f"PLANNING: {meta.get('lens_mm', '?')} mm lens on a 36 mm sensor, HFOV {meta.get('hfov_deg', '?')} deg, camera {meta.get('distance_m', '?')} m from the surface; "
            f"the crop is {meta.get('crop_px', ['?'])[0]}x{meta.get('crop_px', ['?', '?'])[1]} px covering about {meta.get('crop_cm', ['?'])[0]}x{meta.get('crop_cm', ['?', '?'])[1]} cm "
            f"of surface, so one pixel is about {meta.get('px_pitch_mm', '?')} mm: anything finer than 2 px is not resolvable here") if meta else ''
    return '\n'.join([RUBRIC, '', 'CONTEXT OF THE PASS:', json.dumps(ctx, indent=1)[:6000], '',
                      f"VIEW: {view['view']}", plan,
                      f"MEASURED (display units, exposure calibrated to the ROI): {json.dumps(view.get('metrics'))}",
                      f"QUESTION: {view.get('question', '')}"])


# ---------------------------------------------------------------- the gate rows (skill_gates' pattern)
def _row(gid, code, item, value, bar, unit, ok, why, **ev):
    return dict(gate=gid, cls='material', code=code, item=str(item), value=round(float(value), 4), bar=bar, unit=unit,
                ok=bool(ok), why=why, evidence=ev)


def visual_read(view, answer=None, error=None, metrics=None, bands=None):
    """G_VISUAL_READ rows for one view: the model's verdict (READS_WRONG / UNCERTAIN / SEVERE_FAULT / LLM_ERROR / BAD_JSON),
    then the measured numbers against their bands (PATCH_STD, GRADIENT). A row that cannot fail is not written."""
    gid = 'G_VISUAL_READ'; rows = []; bands = bands or {}
    if error:
        rows.append(_row(gid, 'LLM_ERROR', view, 0, 1, 'answer', False, f'the visual gate got no answer: {str(error)[:160]}'))
    elif answer is None:
        rows.append(_row(gid, 'NO_LLM', view, 0, 1, 'answer', False, 'no answer given (run with the model, or --no-llm is a render-only run)'))
    else:
        try:
            a = parse_json_answer(answer) if isinstance(answer, str) else answer
        except ValueError as e:
            rows.append(_row(gid, 'BAD_JSON', view, 0, 1, 'answer', False, f'the model did not answer in the rubric: {e}'))
            a = None
        if a:
            conf = float(a.get('confidence', 0) or 0)
            verdict = str(a.get('verdict', '')).lower()
            faults = a.get('faults') or []
            sev = max((int(f.get('severity', 1) or 1) for f in faults if isinstance(f, dict)), default=0)
            ok = verdict == 'pass' and conf >= CONFIDENCE_MIN and sev <= SEVERITY_MAX
            code = ('OK' if ok else 'READS_WRONG' if verdict != 'pass' else 'SEVERE_FAULT' if sev > SEVERITY_MAX else 'UNCERTAIN')
            rows.append(_row(gid, code, view, conf, CONFIDENCE_MIN, 'confidence', ok,
                             f"reads as: {a.get('reads_as')}; verdict {verdict or '?'}, confidence {conf:.2f}, worst fault severity {sev}/3"
                             + (': ' + '; '.join(str(f.get('what')) for f in faults[:3] if isinstance(f, dict)) if faults else '')
                             + (f' | fix: {a.get("fix")}' if a.get('fix') else ''),
                             reads_as=a.get('reads_as'), verdict=verdict, severity=sev, faults=faults, fix=a.get('fix'), scores=a.get('scores')))
    if metrics:
        fam = (bands.get('_family') or 'lime')
        ps = bands.get(f'patch_std_{fam}') or bands.get('patch_std')
        if ps and len(ps) == 2:
            inside = ps[0] <= metrics['std'] <= ps[1]
            rows.append(_row(gid, 'OK' if inside else ('PATCH_FLAT' if metrics['std'] < ps[0] else 'PATCH_BUSY'), view, metrics['std'], ps[0] if metrics['std'] < ps[0] else ps[1], 'std', inside,
                             f"patch std {metrics['std']} against the {fam} band {ps[0]}..{ps[1]} (display units, mid-grey anchored)", band=ps))
        pg = bands.get(f'patch_gradient_{fam}') or bands.get('patch_gradient')
        if pg and len(pg) == 2:
            inside = pg[0] <= metrics['grad'] <= pg[1]
            rows.append(_row(gid, 'OK' if inside else ('GRADIENT_LOW' if metrics['grad'] < pg[0] else 'GRADIENT_HIGH'), view, metrics['grad'], pg[0] if metrics['grad'] < pg[0] else pg[1], 'gradient', inside,
                             f"mean gradient {metrics['grad']} against the {fam} band {pg[0]}..{pg[1]}", band=pg))
    return rows


def run_visual(results, bands=None):
    """results: [{view, answer|error|llm, metrics, family}] -> every row of every view, failures first (skill_gates' order).
    The bands are the family's: a stone face is not judged by the lime patch band, a whole-room view by neither."""
    rows = []
    for r in results:
        b = dict(bands or {}); b['_family'] = r.get('family') or (None if r.get('family') is None and 'family' in r else 'lime')
        rows += visual_read(r['view'], answer=r.get('answer') if 'answer' in r else r.get('llm'), error=r.get('error'),
                            metrics=r.get('metrics') if b['_family'] else None, bands=b)
    bad = [x for x in rows if not x['ok']]
    return bad + [x for x in rows if x['ok']]
