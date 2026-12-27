"""blagent_see: photo patch -> measured layers -> small VLM judgement -> fitted material.

run(image, llm, quad=...) is the whole tool. llm(prompt, image_path, schema) -> dict.
Pixels give: layer masks, colour, coverage, feature size, stretch, edge softness.
The model gives only what one photo cannot: substance, finish, depth, cause, albedo level.
No preset library is involved.
"""
import base64, copy, json, math, os, tempfile, urllib.request
import bpy
import numpy as np
import blagent_matlab as M

N = 160
LUMA = np.array([.2126, .7152, .0722])
ALBEDO = {"very_dark": .04, "dark": .1, "mid": .22, "light": .45, "white": .75}
ROUGH = {"mirror": .05, "gloss": .2, "satin": .4, "matte": .65, "rough": .9}
RELIEF = {"flat": 0.0, "fine": .4, "medium": 1.5, "deep": 4.0}      # mm
TINT = {"neutral": (1, 1, 1), "warm": (1.15, 1.0, .75), "cool": (.85, 1.0, 1.15), "green": (.9, 1.08, .85)}

# ------------------------------------------------------------ measure
def load(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h, w, im.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(im)
    return a

def save(path, a):
    h, w = a.shape[:2]
    im = bpy.data.images.new("_s", w, h, alpha=True)
    im.pixels = np.dstack([a[::-1], np.ones((h, w))]).astype(np.float32).ravel()
    im.filepath_raw, im.file_format = path, "PNG"
    im.save(); bpy.data.images.remove(im)

def rectify(a, quad, n=N):
    """quad: TL, TR, BR, BL corners (0..1, top-left origin) of a flat surface in the photo."""
    h, w = a.shape[:2]
    src = np.array(quad, float) * (w - 1, h - 1)
    A, b = [], []
    for (u, v), (x, y) in zip([(0, 0), (1, 0), (1, 1), (0, 1)], src):
        A += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]
        b += [x, y]
    H = np.append(np.linalg.solve(A, b), 1).reshape(3, 3)
    g = (np.arange(n) + .5) / n
    u, v = np.meshgrid(g, g)
    p = np.stack([u, v, np.ones_like(u)], -1) @ H.T
    x, y = np.clip(p[..., 0] / p[..., 2], 0, w - 1.001), np.clip(p[..., 1] / p[..., 2], 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    fx, fy = (x - i)[..., None], (y - j)[..., None]
    return ((a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy)
            + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy)

def lowpass(x, sigma):
    n, m = x.shape
    p = np.pad(x, ((n // 2,) * 2, (m // 2,) * 2), "reflect")
    f = np.fft.fftfreq(p.shape[0])[:, None] ** 2 + np.fft.fftfreq(p.shape[1])[None] ** 2
    return np.fft.ifft2(np.fft.fft2(p) * np.exp(-2 * (math.pi * sigma) ** 2 * f)).real[n//2:n//2+n, m//2:m//2+m]

def delight(srgb):
    """Linear RGB with the slow illumination gradient divided out."""
    lin = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
    l = lin @ LUMA + 1e-4
    return lin * (l.mean() / np.maximum(lowpass(l, len(l) / 5), 1e-4))[..., None]

def kmeans(f, k, it=20):
    order = np.argsort(f[:, 0])
    c = f[order[((np.arange(k) + .5) * len(f) / k).astype(int)]]
    for _ in range(it):
        d = ((f[:, None] - c[None]) ** 2).sum(2)
        lab = d.argmin(1)
        c = np.array([f[lab == j].mean(0) if (lab == j).any() else c[j] for j in range(k)])
    return lab, d.min(1).mean()

def shape_stats(mask):
    """Feature size (fraction of patch) from autocorrelation, plus elongation and its axis."""
    x = mask - mask.mean()
    ac = np.fft.ifft2(np.abs(np.fft.fft2(x, s=(2 * len(x),) * 2)) ** 2).real
    ac /= ac[0, 0] + 1e-9
    def width(line):
        below = np.nonzero(line[:len(x) // 2] < .4)[0]
        return float(below[0]) if len(below) else len(x) / 2
    wx, wy = width(ac[0]), width(ac[:, 0])
    return 3 * math.sqrt(wx * wy) / len(x), wx / wy

def measure(path, quad=((0, 0), (1, 0), (1, 1), (0, 1)), max_layers=4):
    patch = rectify(load(path), quad)
    lin = delight(patch)
    g = np.clip(lin, 0, None) ** (1 / 2.2)
    f = np.stack([g @ LUMA, (g[..., 0] - g[..., 1]) * 2, (g[..., 1] - g[..., 2]) * 2], -1)
    f = np.stack([lowpass(f[..., i], 1.0) for i in range(3)], -1).reshape(-1, 3)
    fits = {k: kmeans(f, k) for k in range(1, max_layers + 1)}
    k = 1
    while k < max_layers and fits[k + 1][1] < .72 * fits[k][1]:     # keep a layer only if it explains more
        k += 1
    k = max(k, 2)
    lab = fits[k][0].reshape(N, N)
    order = np.argsort([-(lab == j).sum() for j in range(k)])
    layers, masks = [], []
    for j in order:
        m = lab == j
        px = lin[m]; lum = px @ LUMA; lo, hi = np.quantile(lum, [.35, .65])
        size, stretch = shape_stats(m.astype(float))
        border = m ^ np.roll(m, 1, 0) | m ^ np.roll(m, 1, 1)
        grad = np.hypot(*np.gradient(lin @ LUMA))
        yy = np.nonzero(m)[0].mean() / N
        layers.append({"coverage": float(m.mean()), "dark": px[lum <= lo].mean(0), "light": px[lum >= hi].mean(0),
                       "size_frac": size, "stretch": float(np.clip(stretch, .1, 10)),
                       "soft": float(np.clip(.5 - 2 * grad[border].mean() / (np.std(lin @ LUMA) + 1e-6) * .25, .05, .45)),
                       "height_in_patch": float(1 - yy)})
        masks.append(m)
    l = lin @ LUMA
    grain = float(np.std(l - lowpass(l, 1.5)) / (l.mean() + 1e-4))      # detail finer than the masks
    return {"patch": patch, "lin": lin, "layers": layers, "masks": masks, "grain": grain}

def sheet(meas, path):
    """The one image the model sees: the patch, then each measured region highlighted in magenta."""
    tiles = [meas["patch"]]
    for m in meas["masks"]:
        tiles.append(np.where(m[..., None], meas["patch"] * .5 + np.array([.5, 0, .5]), meas["patch"] * .7))
    gap = np.ones((N, 6, 3))
    row = np.hstack([x for t in tiles for x in (t, gap)][:-1])
    save(path, np.repeat(np.repeat(row, 2, 0), 2, 1))

# ------------------------------------------------------------ judge (the only LLM step)
def question(meas):
    k = len(meas["layers"])
    item = {"type": "object", "additionalProperties": False,
            "required": ["region", "substance", "finish", "relief", "pattern", "cause"],
            "properties": {"region": {"type": "integer", "minimum": 0, "maximum": k - 1},
                           "substance": {"enum": ["dielectric", "metal", "lighting_only"]},
                           "finish": {"enum": list(ROUGH)}, "relief": {"enum": list(RELIEF)},
                           "pattern": {"enum": M.KINDS}, "cause": {"enum": M.CAUSES}}}
    schema = {"type": "object", "additionalProperties": False,
              "required": ["name", "surface", "width_m", "base_albedo", "light", "layers"],
              "properties": {"name": {"type": "string"}, "surface": {"enum": ["wall", "floor"]}, "width_m": {"type": "number", "minimum": .02, "maximum": 20},
                             "base_albedo": {"enum": list(ALBEDO)}, "light": {"enum": list(TINT)},
                             "layers": {"type": "array", "items": item, "minItems": k, "maxItems": k}}}
    rows = "; ".join(f"region {i}: {l['coverage']:.0%} of patch, stretch x/y {l['stretch']:.1f}"
                     for i, l in enumerate(meas["layers"]))
    prompt = ("Image: first tile is a flat surface patch; each next tile marks one measured region in magenta, "
              f"in order. {rows}. Return the layers bottom first (the substrate, then what sits on it). "
              "Use lighting_only for a region that is only shadow or highlight. width_m = real width of the patch. "
              "light = colour cast of the scene light. Judge materials; numbers are already measured.")
    return prompt, schema

def openai_llm(url="http://localhost:8080/v1/chat/completions", model="local"):
    """Any OpenAI-compatible vision server (llama.cpp, vLLM, Ollama)."""
    def llm(prompt, image, schema):
        b64 = base64.b64encode(open(image, "rb").read()).decode()
        body = {"model": model, "temperature": 0,
                "response_format": {"type": "json_schema", "json_schema": {"name": "layers", "schema": schema}},
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}]}]}
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(json.load(r)["choices"][0]["message"]["content"])
    return llm

# ------------------------------------------------------------ author
def build(meas, ans):
    """Deterministic: measured numbers + judgement -> (spec, target image in albedo space)."""
    picked = [a for a in ans["layers"] if a["substance"] != "lighting_only"]
    if not picked:
        raise ValueError("every region was marked lighting_only")
    base = meas["layers"][picked[0]["region"]]
    lum = float(((base["dark"] + base["light"]) / 2 / TINT[ans["light"]]) @ LUMA)
    gain = ALBEDO[ans["base_albedo"]] / max(lum, 1e-3) / np.array(TINT[ans["light"]])   # exposure + cast
    target = meas["lin"] * gain
    keep = np.zeros((N, N), bool)
    for a in picked:
        keep |= meas["masks"][a["region"]]
    target = np.where(keep[..., None], target, target[keep].mean(0))     # shadows don't steer the fit
    total = keep.mean()
    layers, W = [], ans["width_m"]
    for i, a in enumerate(picked[:4]):
        m = meas["layers"][a["region"]]
        s = max(m["stretch"], 1 / m["stretch"])
        up = 2 if ans["surface"] == "wall" else 1            # image-vertical axis
        stretch = [1, 1, 1]
        stretch[up if m["stretch"] < 1 else 0] = s
        size = float(np.clip(m["size_frac"] * W / math.sqrt(s), .001, 5))
        if a["pattern"] in ("rings", "bricks"):
            size = float(np.clip(m["size_frac"] * W / 3, .001, 5))
        layers.append({"preset": a["substance"], "color": [M._hex(m["dark"] * gain), M._hex(m["light"] * gain)],
                       "rough": ROUGH[a["finish"]], "relief": RELIEF[a["relief"]],
                       "thick": 0.0 if i == 0 else RELIEF[a["relief"]] / 2,
                       "coverage": 1.0 if i == 0 else float(np.clip(m["coverage"] / total, .02, .95)),
                       "cause": "none" if i == 0 else a["cause"], "soft": round(m["soft"], 2),
                       "field": {"kind": a["pattern"], "size": round(size, 4), "detail": 0 if a["pattern"] == "cells" else 3,
                                 "stretch": [round(float(v), 2) for v in stretch]}})
    return {"name": ans["name"], "macro": .15, "micro": .5, "grain": round(float(np.clip(meas["grain"] * 8, .05, 4)), 2), "warp": .15, "layers": layers}, np.clip(target, 0, 1)

# ------------------------------------------------------------ verify and converge
def stats(a):
    g = np.clip(a, 0, 1) ** (1 / 2.2)
    c = np.concatenate([g, g[..., :2] - g[..., 1:]], -1)          # channels and their joint hue
    q = np.quantile(c.reshape(-1, 5), [.05, .25, .5, .75, .95], axis=0)
    l = g @ LUMA; l = l - l.mean()
    P = np.abs(np.fft.fft2(l)) ** 2 / l.size
    r = np.hypot(np.fft.fftfreq(len(l))[:, None], np.fft.fftfreq(len(l))[None]) * len(l)
    e = [1, 3, 5, 8, 13, 21, 34, 55, N]
    spec = np.log10([P[(r >= lo) & (r < hi)].sum() / l.size + 1e-6 for lo, hi in zip(e, e[1:])])
    gy, gx = np.gradient(l)
    return q, spec, math.log(((gx ** 2).sum() + 1e-6) / ((gy ** 2).sum() + 1e-6))

def loss(s, t):
    return float(4 * np.abs(s[0] - t[0]).mean() + .15 * np.abs(s[1] - t[1]).mean() + .1 * abs(s[2] - t[2]))

def preview(spec, width, wall=True):
    flat = copy.deepcopy(spec)
    for l in flat["layers"]:
        l["cause"] = "none"          # a flat test plane has no edges, cavities or base height
    mat = M.compile_material(flat)
    px = M._render(mat, N, width, wall=wall)[::-1]
    bpy.data.materials.remove(mat)
    return px

def converge(spec, target, width, rounds=3, log=None, wall=True):
    """Coordinate search on the numbers only; the graph and the model's judgement stay fixed."""
    t = stats(target)
    score = lambda s: loss(stats(preview(s, width, wall)), t)
    best = first = score(spec)
    def tint(l, c, f):
        l["color"] = [M._hex(M._linear(h) * np.where(np.arange(3) == c, f, 1)) for h in l["color"]]
    def bright(l, f):
        l["color"] = [M._hex(M._linear(h) * f) for h in l["color"]]
    def contrast(l, f):
        a, b = (M._linear(h) for h in l["color"]); mid = (a + b) / 2
        l["color"] = [M._hex(mid + (a - mid) * f), M._hex(mid + (b - mid) * f)]
    def size(l, f): l["field"]["size"] = float(np.clip(l["field"]["size"] * f, .0005, 10))
    def cover(l, f): l["coverage"] = float(np.clip(l["coverage"] * f, .01, .97))
    def stretch(l, f):
        v = l["field"]["stretch"]; j = int(np.argmax(v)) if max(v) > 1 else (2 if wall else 1)
        v[j] = float(np.clip(v[j] * f ** 2, 1, 40))
    def soft(l, f): l["soft"] = float(np.clip(l["soft"] * f, .02, .5))
    moves = []
    for i in range(len(spec["layers"])):
        moves += [(i, bright), (i, contrast), (i, size), (i, stretch)] + [(i, lambda l, f, c=c: tint(l, c, f)) for c in (0, 2)]
        if i:
            moves += [(i, cover), (i, soft)]
    def grain(s, f): s["grain"] = float(np.clip(s.get("grain", .5) * f ** 2, .05, 4))
    moves.append((None, grain))
    step = 1.5
    for _ in range(rounds):
        for i, mv in moves:
            for f in (step, 1 / step):
                trial = copy.deepcopy(spec); mv(trial if i is None else trial["layers"][i], f)
                s = score(trial)
                if s < best - .002:
                    spec, best = trial, s
                    break
        step = step ** .55
    if log is not None:
        log.update(loss_before=round(first, 3), loss_after=round(best, 3))
    return spec

def run(image, llm, quad=((0, 0), (1, 0), (1, 1), (0, 1)), rounds=3, retries=2):
    """Returns (material, spec, report). Keeps the judgement and fit, adds nothing to any library."""
    meas = measure(image, quad)
    path = os.path.join(tempfile.mkdtemp(), "sheet.png"); sheet(meas, path)
    prompt, schema = question(meas)
    for attempt in range(retries + 1):
        ans = llm(prompt, path, schema)
        err = M.validate(ans, schema)
        if not err:
            break
        prompt += " Fix these errors: " + "; ".join(err[:5])
    else:
        raise ValueError("; ".join(err))
    spec, target = build(meas, ans)
    report = {}
    wall = ans["surface"] == "wall"
    spec = converge(spec, target, ans["width_m"], rounds, report, wall)
    report["target"], report["render"] = target, preview(spec, ans["width_m"], wall)
    return M.compile_material(spec), spec, report
