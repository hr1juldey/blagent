"""mat_net_torch: the loss and the node-graph twin in torch, on the card.

The numpy twin (mat_net.twin) carries its partials by hand; the same chain in torch needs only forward code, and
autograd gives every partial, so roughness-adjacent terms can be added without writing duals. The filter bank is a
separable circular convolution, exactly the adjoint scipy computes with mode='wrap' (checked by --selftest).
"""
from __future__ import annotations

import math

import numpy as np
import torch
torch.backends.cudnn.enabled = False   # 25 Dec 2026: with four worker contexts on the 3060, cuDNN threw INTERNAL_ERROR in backward once and silently miscomputed the drum's twin another time; the filter bank's convolutions are tiny and run fine on torch's own kernels
import torch.nn.functional as TF

LUMW = (0.2126, 0.7152, 0.0722)
Q, K = 24, 96
DOGS, DERIV = (1.0, 2.0, 4.0, 8.0, 16.0), (1.5, 3.0, 6.0, 12.0)


def gauss1d(sigma, order=0, dtype=torch.float64):
    r = int(math.ceil(4 * sigma))
    x = torch.arange(-r, r + 1, dtype=dtype)
    g = torch.exp(-x * x / (2 * sigma * sigma))
    if order == 0:
        return g / g.sum()
    k = x / (sigma * sigma) * g / g.sum()                 # correlation form of d/dx of the normalised Gaussian
    return k


def _circ_pad(t, r, axis):
    """Periodic extension by r on both sides along axis (exact for any r; torch's circular pad wraps once only)."""
    size = t.shape[axis]; reps = r // size + 1
    n = [1, 1, 1, 1]; n[axis] = 2 * reps + 1
    big = t.repeat(*n)
    off = reps * size - r
    sl = [slice(None)] * 4; sl[axis] = slice(off, off + size + 2 * r)
    return big[tuple(sl)]


def gfilter(L, sigma, order=(0, 0)):
    """Separable Gaussian (or its derivative) with circular boundaries; L is (H, W)."""
    t = L[None, None]
    for axis, od in ((1, order[1]), (0, order[0])):
        k = gauss1d(sigma, od, L.dtype).to(L.device)
        r = (k.numel() - 1) // 2
        tt = _circ_pad(t, r, axis + 2)
        w = k.view(1, 1, 1, -1) if axis == 1 else k.view(1, 1, -1, 1)
        t = TF.conv2d(tt, w)
    return t[0, 0]


def bands_of(disp):
    L = disp @ torch.tensor(LUMW, dtype=disp.dtype, device=disp.device)
    out = {"R": disp[..., 0], "G": disp[..., 1], "B": disp[..., 2], "L": L}
    for s in DOGS:
        out["dog%g" % s] = gfilter(L, s) - gfilter(L, 2 * s)
    for s in DERIV:
        gx, gy = gfilter(L, s, (0, 1)), gfilter(L, s, (1, 0))
        out["dx%g" % s], out["dy%g" % s] = gx, gy
        out["d45_%g" % s], out["d135_%g" % s] = (gx + gy) / math.sqrt(2), (gx - gy) / math.sqrt(2)
    return out


def sw_blocks(rv, q_ref, scale):
    idx = torch.argsort(rv)
    if rv.numel() != Q * K:
        raise RuntimeError("sw_blocks: a region's sample count %d is not Q*K = %d (a region lost its pixels: render or index changed?)" % (rv.numel(), Q * K))
    q = rv[idx].reshape(Q, K).mean(1)
    diff = q - q_ref
    return (diff ** 2).mean() / scale ** 2


def srgb(x):
    x = x.clamp_min(0)
    return torch.where(x <= 0.0031308, 12.92 * x, 1.055 * x.clamp_min(1e-9) ** 0.4397 - 0.055)


def hsv_to_rgb(h, s, v):
    """h, s, v: (N, 1) tensors; returns (N, 3). Differentiable everywhere (the hue wraps through the sector index)."""
    h6 = h[:, 0] * 6.0; s_ = s[:, 0]; v_ = v[:, 0]
    i = torch.floor(h6); f = h6 - i
    p = v_ * (1 - s_); q = v_ * (1 - s_ * f); t = v_ * (1 - s_ * (1 - f))
    i = (i.long() % 6)[:, None]
    r = torch.stack((v_, q, p, p, t, v_), 1).gather(1, i)[:, 0]
    g = torch.stack((t, v_, v_, q, p, p), 1).gather(1, i)[:, 0]
    b = torch.stack((p, p, t, v_, v_, q), 1).gather(1, i)[:, 0]
    return torch.stack((r, g, b), 1)


def ramp(x, p0, p1):
    return ((x - p0) / (p1 - p0)).clamp(0, 1)


def lerp(a, b, f):
    f = f.clamp(0, 1) if torch.is_tensor(f) else f
    return a * (1 - f) + b * f


def overlay(a, b):
    return torch.where(a < 0.5, 2 * a * b, 1 - 2 * (1 - a) * (1 - b))


def ramp3(x, stops):
    v = torch.zeros(x.shape + (3,), dtype=x.dtype, device=x.device)
    xs = x.clamp(stops[0][0], stops[-1][0])
    for (pa, ca), (pb, cb) in zip(stops[:-1], stops[1:]):
        t = ((xs - pa) / (pb - pa)).clamp(0, 1)[..., None]
        ca_t = torch.tensor(ca, dtype=x.dtype, device=x.device); cb_t = torch.tensor(cb, dtype=x.dtype, device=x.device)
        v = torch.where(((xs >= pa) & (xs <= pb))[..., None], ca_t * (1 - t) + cb_t * t, v)
    v = torch.where((x < stops[0][0])[..., None], torch.tensor(stops[0][1], dtype=x.dtype, device=x.device), v)
    return torch.where((x > stops[-1][0])[..., None], torch.tensor(stops[-1][1], dtype=x.dtype, device=x.device), v)


def twin(p, h, s, v, F, tex=None):
    """The v2 colour chain on the fields F (dict name -> (P,) tensors); p is a dict of scalar tensors (the family's
    analytic sliders), h, s, v scalars. Mirrors mat_groups.build_material node for node.
    tex = the localized texture layer (25 Dec 2026, the owner's design): dict with Phi (P, K2) cosine atoms in the
    object's own box, a (K2, 3) colour coefficients, m (K2,) mask coefficients, t (K2,) roughness-field coefficients,
    r0, g, kap scalars. One scalar field T = clamp(r0 + M * (g * nm + Phi @ t)) with M = ramp(Phi @ m + 0.5 nm, .4, .7)
    drives roughness (T), bump (height T, strength sigma: a render-only path, SPSA) and colour (albedo lerped to dust
    by kap * T). The colour is exact here: B_loc = clamp(B + Phi @ a)."""
    B = hsv_to_rgb(h.expand(F["nm"].shape[0], 1), s.expand(F["nm"].shape[0], 1), v.clamp(0.0, 1.0).expand(F["nm"].shape[0], 1))   # the material clips v (mat_groups._rgb); the drum sat at 1.5 and the twin mispriced it by half (25 Dec 2026)
    if tex is not None:
        B = (B + torch.matmul(tex["Phi"], tex["a"])).clamp(0.0, 1.0)
    dark = B * 0.72; light = (B * 1.12).clamp_max(1.0)
    facm_raw = F["nm"][:, None] * p["weight_m"]
    c1 = lerp(dark, light, facm_raw)
    fv = ramp(F["nv"], 0.4, 0.6)[:, None] * p["var_amount"]
    lum = (c1 * torch.tensor(LUMW, dtype=c1.dtype, device=c1.device)).sum(1, keepdim=True)
    cv = lerp(c1, lerp(c1, lum, 0.5) * 0.85, fv)
    facc_raw = F["nc"][:, None] * p["weight_cm"]
    c2 = lerp(cv, B * 0.6 + 0.3, facc_raw * p["fade"])
    grunge = (ramp(F["ngf"], 0.45, 0.75)[:, None] * p["grunge_fine"] + ramp(F["ngm"], 0.45, 0.75)[:, None] * p["grunge_med"]
              + ramp(F["ngl"], 0.4, 0.7)[:, None] * p["grunge_large"]).clamp_max(1.0)
    g_ = p["grime"]
    grime_col = torch.stack((0.25 + 0.45 * (1 - g_), 0.22 + 0.42 * (1 - g_), 0.19 + 0.40 * (1 - g_)))
    cg = lerp(c2, c2 * grime_col, grunge)
    nz = F["nz"].clamp_min(0)[:, None]
    c4 = lerp(cg, torch.tensor((0.5, 0.48, 0.45), dtype=c2.dtype, device=c2.device), nz * facm_raw * p["dust"])
    invao = (1 - F["ao"])[:, None]
    rd = ramp3(1 - F["ao"], [(0.25, (0.55, 0.42, 0.30)), (0.6, (0.45, 0.50, 0.62)), (0.7, (1.0, 1.0, 1.0))])
    cd = lerp(c4, overlay(c4, rd), invao * p["dust"])
    aor = ramp(F["ao"], 0.5, 0.9)
    wear = (F["em"] * aor)[:, None] * p["edge_wear"]
    halo = (F["hm"] * aor)[:, None] * p["halo"]
    ch = lerp(cd, torch.minimum(cd, torch.tensor((0.12, 0.08, 0.06), dtype=cd.dtype, device=cd.device)), halo)
    wl = (B * (1 + p["wear_lighten"]) + 0.05 * p["wear_lighten"]).clamp_max(1.0)
    cw = lerp(ch, torch.maximum(ch, wl), wear)
    scr = (ramp(F["ns"], 0.47, 0.53) * ramp(F["nc"] * p["weight_cm"], 0.4, 0.6))[:, None] * p["scratches"]
    scol = (B * 1.5 + 0.1).clamp_max(1.0)
    A = lerp(cw, torch.maximum(cw, scol), scr)
    if tex is None:
        return A
    T = tex_field(tex, F, p)
    return lerp(A, torch.tensor((0.5, 0.48, 0.45), dtype=A.dtype, device=A.device), (tex["kap"] * T)[:, None])


def tex_field(tex, F, p):
    """The one scalar roughness texture of an object: T = clamp(r0 + M * (g * nm + Phi @ t)), M the localized mask."""
    m_raw = torch.matmul(tex["Phi"], tex["m"]) + 0.5 * F["nm"] * p["weight_m"]
    M = ramp(m_raw, 0.4, 0.7)
    return (tex["r0"] + M * (tex["g"] * F["nm"] + torch.matmul(tex["Phi"], tex["t"]))).clamp(0.0, 1.0)


class Net:
    """The reference loss on the card. regions: list of dicts with 'ys', 'xs' (render pixel sample indices), 'p_q'
    (dict band -> (Q,) reference quantiles), 'p_scale', 'p_mean', 'p_mscale', 'w'."""

    def __init__(self, dev, regions):
        self.dev = dev
        self.regions = []
        for r in regions:
            self.regions.append({"name": r["name"], "ys": torch.as_tensor(r["ys"], device=dev), "xs": torch.as_tensor(r["xs"], device=dev),
                                 "ys_val": torch.as_tensor(r.get("ys_val", r["ys"]), device=dev), "xs_val": torch.as_tensor(r.get("xs_val", r["xs"]), device=dev),
                                 "p_q": {b: torch.as_tensor(q, dtype=torch.float64, device=dev) for b, q in r["p_q"].items()},
                                 "p_scale": r["p_scale"], "p_mean": torch.as_tensor(r["p_mean"], dtype=torch.float64, device=dev),
                                 "p_mscale": torch.as_tensor(r["p_mscale"], dtype=torch.float64, device=dev), "w": r["w"]})

    def loss(self, lin_np, wb, ev, want_grad):
        """lin_np: (H, W, 3) scene-linear frame; wb: (3,), ev: float (solved outside). Returns loss, per-region, the
        display image, dL/d(lin_np) as a numpy array when asked, and the held-out loss on the other half of the
        samples (the Chinchilla check: training down, held-out flat means the photo's information is spent)."""
        lin = torch.as_tensor(lin_np, dtype=torch.float64, device=self.dev)
        if want_grad:
            lin.requires_grad_(True)
        x = lin * torch.as_tensor(wb, dtype=torch.float64, device=self.dev) * (2.0 ** ev)
        disp = srgb(x).clamp(0, 1)
        rb = bands_of(disp)
        total = torch.zeros((), dtype=torch.float64, device=self.dev); per = {}; val = 0.0
        for r in self.regions:
            ys, xs = r["ys"], r["xs"]
            Lr = torch.zeros((), dtype=torch.float64, device=self.dev)
            for b, q in r["p_q"].items():
                try:
                    Lr = Lr + sw_blocks(rb[b][ys, xs], q, r["p_scale"][b])
                except RuntimeError as e:
                    raise RuntimeError("%s | region %s band %s rb %s ys %s xs %s" % (e, r["name"], b, tuple(rb[b].shape), tuple(ys.shape), tuple(xs.shape)))
            dmean = x[ys, xs].mean(0) - r["p_mean"]
            Lr = Lr + ((dmean / r["p_mscale"]) ** 2).sum()
            per[r["name"]] = float(Lr); total = total + r["w"] * Lr
            with torch.no_grad():
                Lv = torch.zeros((), dtype=torch.float64, device=self.dev)
                for b, q in r["p_q"].items():
                    Lv = Lv + sw_blocks(rb[b][r["ys_val"], r["xs_val"]], q, r["p_scale"][b])
                dmv = x[r["ys_val"], r["xs_val"]].mean(0) - r["p_mean"]
                val = val + r["w"] * float(Lv + ((dmv / r["p_mscale"]) ** 2).sum())
        glin = None
        if want_grad:
            total.backward(); glin = lin.grad.detach().cpu().numpy()
        return float(total), per, disp.detach().cpu().numpy(), glin, val

    def twin_grad(self, objects, glin_t, D_t, feats, ANALYTIC, resp=None, tex_of=None):
        """objects: list of (key_prefix, fam, p_leaf dict, h/s/v leaves (N,1) or scalars, ys, xs tensors, use_glossy).
        Returns {key: grad} for ('f', fam, k) and ('c', name, k).
        resp = (dL_dg (3,), W (H, W) white-region mask, white_med (3,) [, dL_dev (,), lr (,), m_c (3,)]):
        the white balance is re-solved on every render from the white objects, so a white object's own albedo moves the
        global gains; the true gradient carries that response, -sum_c dL_dg_c * mean_whites(D_c dA_c) / white_c
        (implicit differentiation of the inner solve). Without it the optimizer over-brightens the basin, the gains
        drop and every saturated object pays (25 Dec 2026: the drum-vs-basin trade with the light already frozen).
        The exposure is re-solved too, on the white-balanced frame's median: the gains' own move lifts that median and
        the re-solved ev scales every region by 2^dev, the gain-anchored whites hardest. When the extra three entries
        are given (dL_dev = dL/dev / ln2, lr = the anchor's current value, m_c = d(anchor)/d(gain_c)), the term
        +(dL_dev/lr) * sum_c (m_c/white_c) * dwhite_c is added on the same dwhite machinery - same dg model as the
        gains response, priced through ev. Without it (26 Dec 2026 alarm) darkening the whites is priced by its
        benefit to the gain-hungry colours and never by its cost: gains up, ev down, the whites pay, held-out up."""
        sur = torch.zeros((), dtype=torch.float64, device=self.dev)
        A_out = {}
        tex_leaves = {}
        k_ev = None
        if resp is not None:
            dL_dg, W, med = resp[:3]
            dL_dg = torch.as_tensor(dL_dg, dtype=torch.float64, device=self.dev) / torch.as_tensor(med, dtype=torch.float64, device=self.dev).clamp_min(1e-6)
            Wt = torch.as_tensor(W, dtype=torch.float64, device=self.dev); Wsum = Wt.sum().clamp_min(1.0)
            D_full = torch.as_tensor(D_t, dtype=torch.float64, device=self.dev)
            if len(resp) > 3:
                dL_dev, lr, m_c = float(resp[3]), float(resp[4]), np.asarray(resp[5], float)
                k_ev = dL_dev / max(lr, 1e-8)
                m_over = torch.as_tensor(m_c / np.maximum(np.asarray(med, float), 1e-6), dtype=torch.float64, device=self.dev)
        for name, fam, p, h, s, v, ys, xs, glossy in objects:
            P = int(ys.shape[0])
            F = {k: t[ys, xs].double() for k, t in feats.items()}
            pt = {k: (t.double() if torch.is_tensor(t) else torch.tensor(float(t), dtype=torch.float64, device=self.dev)) for k, t in p.items()}
            tex = None
            if tex_of is not None and name in tex_of:
                tex = {}
                for k, val in tex_of[name].items():                       # leaves with gradients: Phi (no grad), a, m, t, r0, g, kap; atoms = the (k, l) order of Phi's rows
                    t_ = torch.as_tensor(val, dtype=torch.float64, device=self.dev) if k != "atoms" else list(val)
                    tex[k] = t_ if k in ("Phi", "atoms") else t_.clone().requires_grad_(True)
                tex_leaves[name] = tex
            A = twin(pt, h.view(1, 1).expand(P, 1), s.view(1, 1).expand(P, 1), v.view(1, 1).expand(P, 1), F, tex=tex)
            A_out[name] = A
            sur = sur + (torch.as_tensor(glin_t, device=self.dev)[ys, xs].double() * torch.as_tensor(D_t, device=self.dev)[ys, xs].double() * A).sum()
            if resp is not None:
                Wo = Wt[ys, xs][:, None]
                dw = (Wo * D_full[ys, xs].double() * A).sum(0) / Wsum
                sur = sur - (dL_dg * dw).sum()
                if k_ev is not None:
                    sur = sur + k_ev * (m_over * dw).sum()
        sur.backward()
        grads = {}
        for name, fam, p, h, s, v, ys, xs, glossy in objects:
            for k, t in p.items():
                if t.grad is not None and k in ANALYTIC:
                    grads[("f", fam, k)] = grads.get(("f", fam, k), 0.0) + float(t.grad)
            for k, t in (("hue", h), ("sat", s), ("value", v)):
                if t.grad is not None:
                    grads[("c", name, k)] = float(t.grad)
            if tex_of is not None and name in tex_of and name in tex_leaves:
                tx = tex_leaves[name]; ats = tx["atoms"]
                if tx["a"].grad is not None:
                    for i, (k, l) in enumerate(ats):
                        for c, ch in enumerate("rgb"): grads[("t", name, "a", k, l, ch)] = float(tx["a"].grad[i, c])
                if tx["m"].grad is not None:
                    for i, (k, l) in enumerate(ats): grads[("t", name, "m", k, l)] = float(tx["m"].grad[i])
                if tx["t"].grad is not None:
                    for i, (k, l) in enumerate(ats): grads[("t", name, "t", k, l)] = float(tx["t"].grad[i])
                for key in ("r0", "g", "kap"):
                    if tx[key].grad is not None: grads[("t", name, "s", key)] = float(tx[key].grad)
        return grads, A_out


def selftest():
    """The torch filter bank against scipy's (mode='wrap'), and the chain rule against a finite difference."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(1)
    img = rng.random((64, 80))
    t = torch.as_tensor(img, dtype=torch.float64)
    worst = 0.0
    for s in DOGS:
        worst = max(worst, float(np.abs(gfilter(t, s).numpy() - gaussian_filter(img, s, mode="wrap")).max()))
        worst = max(worst, float(np.abs((gfilter(t, s) - gfilter(t, 2 * s)).numpy() - (gaussian_filter(img, s, mode="wrap") - gaussian_filter(img, 2 * s, mode="wrap"))).max()))
    for s in DERIV:
        for od, sc_od in (((0, 1), (0, 1)), ((1, 0), (1, 0))):
            worst = max(worst, float(np.abs(gfilter(t, s, od).numpy() - gaussian_filter(img, s, order=sc_od, mode="wrap")).max()))
    print("SELFTEST filter bank max abs error vs scipy:", worst)
    assert worst < 1e-9
    # hsv against colorsys
    import colorsys
    hh, ss, vv = 0.63, 0.4, 0.7
    rgb = hsv_to_rgb(torch.tensor([[hh]], dtype=torch.float64), torch.tensor([[ss]], dtype=torch.float64), torch.tensor([[vv]], dtype=torch.float64))
    ref = colorsys.hsv_to_rgb(hh, ss, vv)
    err = float(np.abs(rgb[0].numpy() - np.array(ref)).max()); print("SELFTEST hsv max abs error:", err); assert err < 1e-12
    # chain rule: d/d(weight_m) of sum(A) by autograd vs finite difference
    P = 500
    F = {k: torch.as_tensor(rng.random(P), dtype=torch.float64) for k in ("nm", "nc", "nv", "ngf", "ngm", "ngl", "ao", "em", "hm", "ns", "nz")}
    def run(wm):
        p = {k: torch.tensor(float(v), dtype=torch.float64, requires_grad=True) for k, v in dict(weight_m=wm, weight_cm=0.5, fade=0.4, var_amount=0.5, grime=0.5, grunge_fine=0.5, grunge_med=0.5, grunge_large=0.5, dust=0.4, edge_wear=0.4, halo=0.3, wear_lighten=0.4, scratches=0.3).items()}
        A = twin(p, torch.tensor([[0.6]], dtype=torch.float64), torch.tensor([[0.5]], dtype=torch.float64), torch.tensor([[0.7]], dtype=torch.float64), F)
        A.sum().backward()
        return float(p["weight_m"].grad), A
    g_an, _ = run(0.5)
    e = 1e-6
    g_fd = (run(0.5 + e)[1].sum().item() - run(0.5 - e)[1].sum().item()) / (2 * e)
    print("SELFTEST autograd vs finite difference on weight_m:", g_an, g_fd)
    assert abs(g_an - g_fd) < 1e-5 * max(1.0, abs(g_fd))
    print("SELFTEST ok")


if __name__ == "__main__":
    selftest()
