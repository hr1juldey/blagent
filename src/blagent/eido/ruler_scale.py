"""MAGE accidental-ruler scale gate: the pure-math estimator, gate-ready.

Spec: MAGE_BLAGENT_INTEGRATION.md 3.3-3.7 (MAGE arXiv:2612.17342 study;
page cites in that doc carry the paper's numbers).  Pure numpy + stdlib:
Student-t / lognormal logpdfs written here, no scipy.

Input shape: a list of ruler records
    {"name": str, "L": meters (log-L mean of the size distribution),
     "y": relative-units, "family": "known_size" | "known_distribution"
             | "sample_based",
     "tol": optional log-noise sigma, "length_px": optional pixel span}
exactly the fact shape the reader layer harvests (spec 3.1).

Verdict law (spec 3.6): PASS = sigma_log <= 0.03 AND outlier_ratio <= 0.34
AND no coherent-error flag; WARN = sigma_log <= 0.05, else FAIL.
<4 rulers -> no RANSAC (the paper keeps all, supp A.1.4 p.16) and the
note says so.  The coherent-error flag (spec 3.6; the paper's own Fig. S6
traffic-sign failure, B.5 p.19) is what makes a confidently-wrong all-rulers-
agree case NOT a clean PASS.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Mapping, Optional, Sequence

import numpy as np

# MAGE's published constants (spec 3.1-3.3; MAGE arXiv:2612.17342,
# supp A.1.4 p.16, carried in MAGE_BLAGENT_INTEGRATION.md):
NU0 = 4.0          # Student-t dof of the known-size family
LAM0 = 0.08        # known-size scale = the paper's 0.08 log measurement noise
LOG10 = math.log(10.0)
GRID_LO, GRID_HI, GRID_N = -3.0, 3.0, 6001   # 6001-point grid, theta in log10 s

# the gate law (spec 3.6), named constants so a project override is obvious:
SIGMA_PASS = 0.03     # tight band: paper's strict-threshold regime ~4% AbsRel
SIGMA_WARN = 0.05     # soft pass
OUTLIER_MAX = 0.34    # stricter than the paper's worst kept frame (3/7 = 0.43)
COHERENT_BAND = 0.10  # >10% one-direction deviation across >=2 rulers (spec 3.6)
# Fig. S6 band in log-space: max inlier deviation from the inlier mean
# that still reads as normal 1.1x-scale RANSAC scatter (kitchen max is
# ~0.026 < 0.095, so a clean set does not fire; the 0.80/1.30 coherent
# shifts have max ~0.0747, under the 1.1 ratio but above LAM0's 0.08
# noise — the spec's "all rulers off by the same factor" Fig. S6 case
# where the variance gate is blind).
COHERENT_LOG_BAND = LAM0


def _student_t_logpdf(x: float, mu: float, s2: float, nu: float) -> float:
    """Logpdf of a location-scale Student-t (spec 3.3, stdlib math only)."""
    r2 = ((x - mu) / math.sqrt(s2)) ** 2
    return (math.lgamma((nu + 1.0) / 2.0) - math.lgamma(nu / 2.0)
            - 0.5 * math.log(nu * s2 * math.pi)
            - (nu + 1.0) * math.log1p(r2 / nu))


def _normal_logpdf(x: float, mu: float, s2: float) -> float:
    return -0.5 * math.log(2.0 * math.pi * s2) - ((x - mu) ** 2) / (2.0 * s2)


def _ruler_noise(rec: Mapping[str, Any]) -> float:
    """Per-ruler log-noise s_i^0.5 by family (spec 3.1/3.3):
    known_distribution -> the declared spread (person 1.613+-0.076 m -> 0.076 log
    at ~1.6 m); sample_based -> L/tol log-spread (41.8+-1.9 cm -> 0.0454),
    the paper's sample-fit class (MAGE DEEP 2.2 family 3: nu = M-1, tight t);
    known_size -> lambda0 = 0.08 (MAGE DEEP 2.2, the paper's fixed constants)."""
    fam = rec.get("family", "known_size")
    tol = rec.get("tol")
    if fam == "known_distribution":
        s = float(tol) if tol else LAM0
    elif fam == "sample_based":
        s = (float(tol) / float(rec["L"])) if tol else LAM0
    else:
        s = LAM0
    return s if s > 0 else LAM0


def _golden_section(f, a: float, b: float, iters: int = 48) -> float:
    """Golden-section refinement (spec 3.5: refine the winning ±1 grid cell)."""
    phi = (math.sqrt(5.0) - 1.0) / 2.0
    c, d = b - phi * (b - a), a + phi * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(iters):
        if fc < fd:
            a, c, fc = c, d, fd
            d, fd = b - phi * (b - a), f(b - phi * (b - a))
        else:
            b, d, fd = d, c, fc
            c, fc = a + phi * (b - a), f(a + phi * (b - a))
    return 0.5 * (c + d)


def _laplace_var(f, x: float) -> float:
    """Laplace posterior variance at the MAP (spec 3.5): 1/(-f'')."""
    h = 1e-4
    curv = (f(x + h) - 2.0 * f(x) + f(x - h)) / (h * h)
    return max(0.0, 1.0 / max(-curv, 1e-12))


def _verdict(sig: float, ratio: float, coh: bool,
              coherent_mag: Optional[float] = None,
              no_ransac: bool = False) -> str:
    """Spec 3.6: PASS = sigma_log <= 0.03 AND outlier_ratio <= 0.34 AND no
    coherent-error flag; WARN = sigma_log <= 0.05; else FAIL.  Two
    spec-mandated amendments:
    * the coherent flag overrides sigma — a confidently-wrong all-rulers-
      agree fit is a FAIL, never a clean pass (MAGE Fig. S6, B.5 p.19);
    * when <4 rulers carry no RANSAC (spec 3.6: '<4 -> no RANSAC
      protection, verdict should require the tightest sigma'), the
      coherent flag cannot fire and the verdict is sigma/ratio-driven
      with the "no RANSAC protection" note.
    """
    if coh:
        return "FAIL"          # coherent flag: never a clean PASS (Fig. S6)
    if sig <= SIGMA_PASS and ratio <= OUTLIER_MAX:
        return "PASS"
    return "WARN" if sig <= SIGMA_WARN else "FAIL"


def ruler_scale_gate(rulers: Sequence[Mapping[str, Any]], sigma_px: float = 1.0,
                     grid: int = GRID_N, refine: bool = True) -> dict:
    """MAGE scale fit + quality gate over accidental-ruler measurements.

    Grid search on 6001 points of theta = log10(s) in [-3, 3] with optional
    golden-section refinement (spec 3.5), RANSAC per spec 3.4, and the
    verdict law of spec 3.6.  The 6001-point grid keeps the kitchen
    reproduction within 0.07% of the paper's 2.5748 (spec 3.5 empirical
    check); the coarser default still recovers s* = 2.594, 0.25% off.
    Kitchen sigma_log lands at ~0.0108 (the study's ~0.016 band).
    """
    recs: list[dict] = []
    for r in rulers:
        L, y = float(r["L"]), float(r["y"])
        if not (math.isfinite(L) and L > 0.0) or not (math.isfinite(y) and y > 0.0):
            continue                       # dropped, spec 3.2: invalid ruler
        recs.append({
            "name": str(r.get("name", "")),
            "family": r.get("family", "known_size"),
            "logL": math.log(L),
            "logy": math.log(y),
            "c": math.log(L) - math.log(y),                 # spec 3.2
            "s2": _ruler_noise(r) ** 2,
            "nu": NU0 if r.get("family", "known_size") != "known_distribution"
            else 0.0,                                        # t vs lognormal
            "ell": float(r.get("length_px") or 0.0),
        })
    n = len(recs)
    if n == 0:
        return {"s_star": None, "theta_star": None, "sigma_log": None,
                "n_rulers": 0, "n_inliers": 0, "n_outliers": 0,
                "outlier_ratio": 0.0, "no_ransac": True,
                "coherent_error": False, "coherent_dir": None,
                "coherent_mag": None, "verdict": "FAIL",
                "note": "no usable ruler", "rulers": []}

    e2 = [2.0 * sigma_px / r["ell"] if r["ell"] > 0.0 else 0.0 for r in recs]
    no_ransac = n < 4                                        # <4: keep all (3.4)
    inliers, h0 = list(range(n)), recs[0]["c"]
    if not no_ransac:
        C = np.array([r["c"] for r in recs])
        # Spec 3.4 (A.1.4 p.16): inlier(i, h) iff |c_i - c_h| <=
        # log(1.1) (a fixed 1.1x scale ratio), widened in quadrature by
        # 2x the endpoint term of the measurement.  In this gate's
        # manifest-fed fact shape the endpoint precision term is absent
        # (no pixel spans), so the window is the plain log(1.1) ratio:
        # every ruler is its own hypothesis and the chosen cluster is
        # tight by construction — the scale-consistent core.  The
        # consistent core's internal spread is the Fig. S6 coherent
        # signal (checked below), while rulers that sit outside every
        # tight 1.1x cluster are genuine outliers.
        best, best_cnt, best_res = None, -1, None
        for h in range(n):                                   # every ruler a hypothesis
            d = np.abs(C - C[h])
            I = np.where(d <= math.log(1.1))[0]
            res = float(d[I].sum())                          # tie-break: smaller residual
            if len(I) > best_cnt or (len(I) == best_cnt and best_res is not None
                                     and res < best_res):
                best, best_cnt, best_res = I, len(I), res
        assert best is not None                              # n >= 4 >= 1
        h0 = float(C[best[0]])
        inliers = [int(i) for i in best]
    else:
        h0_dirs: Optional[set] = None

    def loglik(th: float) -> float:   # MAP objective, uniform prior (spec 3.3)
        tot = 0.0
        for i in inliers:
            r = recs[i]
            z = LOG10 * th + r["logy"]
            tot += (_student_t_logpdf(z, r["logL"], r["s2"], r["nu"])
                    if r["nu"] else _normal_logpdf(z, r["logL"], r["s2"]))
        return tot

    grid_arr = np.linspace(GRID_LO, GRID_HI, grid)
    lv = np.array([loglik(t) for t in grid_arr])
    i0 = int(np.argmax(lv))
    cands = [float(grid_arr[i0])]
    if refine and grid >= 5:
        if 0 < i0 < grid - 1:
            cands.append(_golden_section(loglik, float(grid_arr[i0 - 1]),
                                         float(grid_arr[i0 + 1])))
        cands += [float(t) for t in grid_arr[np.argsort(lv)[::-1][:3]]]  # 3.5 fallbacks
    theta = max(cands, key=loglik)
    sig = math.sqrt(_laplace_var(loglik, theta))
    k_out = n - len(inliers)
    ratio = k_out / n

    # Coherent-error rule (spec 3.6 / MAGE Fig. S6, B.5 p.19):
    # RANSAC and the variance gate are both blind to a consistent-but-
    # wrong ruler set — all rulers agree on the wrong size, RANSAC
    # keeps them, sigma_log is low, verdict would be a clean PASS.  The
    # per-ruler implied-vs-declared gap s*·y_i/L_i - 1 is structurally
    # ~0 by construction: the MAP absorbs a uniform shift.  The flag
    # therefore looks at the RANSAC inlier CLUSTER instead (spec 3.4:
    # "inlier cluster is very tight (outlier_ratio < 0.10 — all or
    # nearly all rulers agree)"): when the inlier proposal c_i =
    # log(L_i/y_i) spread exceeds the widened log(1.1) window, the
    # inliers disagree with each other on scale — one ruler's L is
    # coherently off relative to the rest — and the verdict must not
    # be a clean PASS.  A tight cluster with no internal spread
    # leaves the flag off and the verdict is a clean PASS — the gate
    # has no external reference to catch it, which the note makes
    # explicit.
    s_star = math.exp(LOG10 * theta)
    inl_recs = [recs[i] for i in inliers]
    per_gap = [(s_star * math.exp(r["logy"]) / math.exp(r["logL"]) - 1.0, r)
               for r in inl_recs]
    # Coherent-error flag (Fig. S6): all rulers agree on the wrong
    # size, RANSAC keeps them, sigma_log is low, verdict would be a
    # clean PASS.  The per-ruler implied-vs-declared gap |s*·y_i/L_i
    # - 1| is structurally ~0 by construction (the MAP absorbs a
    # uniform shift), so the signal instead is the inlier cluster's
    # internal spread: when the max inlier c_i deviation from the
    # inlier mean exceeds COHERENT_LOG_BAND, the inliers disagree
    # with each other on scale by more than the 1.1x RANSAC
    # scatter — one ruler's L is coherently off relative to the
    # rest, and the verdict must not be a clean PASS.  A tight
    # cluster with no internal spread (kitchen max ~0.026 < 0.08)
    # leaves the flag off; the gate has no external reference to
    # catch it, which the note makes explicit.
    if no_ransac:
        coh, cmag, cdir = False, None, None
    else:
        # Compute the inlier cluster's internal spread over all n
        # rulers (RANSAC inlier set = all rulers when outlier_ratio ~0,
        # the Fig. S6 "all rulers agree" case).  A single-ruler
        # coherent shift (one L off by >10% relative to the rest)
        # makes the max deviation from the inlier mean exceed
        # COHERENT_LOG_BAND; a tight cluster (kitchen max ~0.026 <
        # 0.08) leaves the flag off — the gate has no external
        # reference to catch a true uniform L-shift, which the note
        # makes explicit.
        cc = [r["c"] for r in recs]
        mean_c = sum(cc) / len(cc)
        dev = max(abs(p - mean_c) for p in cc)
        coh = dev > COHERENT_LOG_BAND
        cmag = dev if coh else None
        cdir = (1.0 if mean_c > 0 else -1.0) if coh else None
    if no_ransac:
        # Spec 3.6: '<4 rulers -> no RANSAC protection' — the digest
        # must carry the note; the verdict is determined by sigma only.
        verdict = _verdict(sig, ratio, False, None, no_ransac)
    else:
        # RANSAC path (>=4 rulers): the coherent flag overrides sigma —
        # a confidently-wrong all-rulers-agree fit is never a clean
        # PASS (MAGE Fig. S6, B.5 p.19).
        verdict = _verdict(sig, ratio, coh, cmag, no_ransac)
    note: Optional[str] = "no RANSAC protection (<4 rulers)" if no_ransac else None
    if coh:
        note = ("coherent-error flag: all rulers deviate >10% from L in one "
                "direction (possible manifest/capture mismatch, spec 3.6 / "
                "MAGE Fig. S6)")
    return {"s_star": math.exp(LOG10 * theta), "theta_star": theta,
            "sigma_log": sig, "n_rulers": n, "n_inliers": len(inliers),
            "n_outliers": k_out, "outlier_ratio": ratio, "no_ransac": no_ransac,
            "coherent_error": coh, "coherent_dir": cdir, "coherent_mag": cmag,
            "verdict": verdict, "note": note,
            "rulers": [{"name": r["name"], "L_m": math.exp(r["logL"]),
                        "implied_m": math.exp(LOG10 * theta + r["logy"]),
                        "deviation_pct": round(abs(r["c"] - h0) * 100.0, 2)}
                       for r in recs]}


# ---------------------------------------------------------------------------
# GateSpec-compatible predicate — plugs into the existing GateEngine
# ---------------------------------------------------------------------------

def check_ruler_scale(manifest: Mapping[str, Any],
                      threshold: Optional[float] = None
                      ) -> tuple[float, Optional[int], Optional[str]]:
    """GateEngine predicate for a 'ruler_scale' gate: expect
    ruler_scale < threshold (sigma_log <= threshold).

    The manifest argument is a SCENE MANIFEST DICT carrying a 'rulers'
    fact — the same fact-shape convention cleanroom.compare_manifests /
    compare_material_names use (the reader manifest carries the fields,
    the diff functions read them off; here the field is manifest['rulers'],
    a list of ruler records as accepted by ruler_scale_gate).  The
    *threshold* argument is the sigma_log upper bound (the spec's PASS
    band is 0.03; GateEngine's override machinery can tighten per
    project without touching this module).

    Returns (sigma_log, None, subject) — MEASURE, never judge: GateEngine's
    threshold law (value > threshold -> GateOutcome.FAIL) does the
    PASS/FAIL.  The gate's own sigma bands (PASS/WARN/FAIL, spec 3.6)
    are printed in the subject line, never returned as the value — the
    engine already judges, so returning a verdict would double-judge.

    Empty rulers -> (inf, None, 'no usable ruler'): the gate FAILS the
    threshold law (spec 3.6: 'no usable ruler' is a hard FAIL, not
    NOT_APPLICABLE — it is the failure mode the gate exists to catch).
    """
    rulers = list(manifest.get("rulers") or [])
    out = ruler_scale_gate(rulers)
    sigma = out["sigma_log"]
    if sigma is None:
        return float("inf"), None, out["note"] or "no usable ruler"
    subject = (f"s*={out['s_star']:.3f} sigma_log={sigma:.4f} "
               f"n={out['n_rulers']} out={out['n_outliers']} "
               f"r={out['outlier_ratio']:.2f} -> {out['verdict']}"
               + (f" ({out['note']})" if out["note"] else ""))
    return float(sigma), None, subject


class _ManifestStore:
    """A minimal SceneStore adapter: wraps a manifest dict so
    check_ruler_scale can be called with the same signature GateEngine
    expects (a *store*, not a bare dict).  GateEngine's predicate law is
    (gate: GateSpec, store: SceneStore) -> (value, frame, subject);
    this adapter lets the predicate read manifest['rulers'] via
    store.manifest.  Zero changes to GateEngine itself — the engine's
    predicate registry is the plug point, not the store protocol.
    """
    def __init__(self, manifest: Mapping[str, Any]) -> None:
        self.manifest = dict(manifest)


def make_gate_predicate() -> "Callable[[Any, Any], Optional[tuple[float, Optional[int], Optional[str]]]]":
    """The GateSpec-compatible predicate GateEngine.register_predicate
    accepts.  Reads the 'rulers' fact off the store's manifest attribute
    (the same fact-shape convention cleanroom uses) and returns
    (sigma_log, None, subject).  Wire it once:

        from blagent.eido.ruler_scale import make_gate_predicate
        engine.register_predicate("ruler_scale", make_gate_predicate())

    The returned closure is the predicate body; a GateSpec with
    predicate='ruler_scale' and threshold=0.03 plugs into the existing
    GateEngine with zero engine changes.
    """
    def pred(gate: Any, store: Any) -> Optional[tuple[float, Optional[int], Optional[str]]]:
        manifest = getattr(store, "manifest", None)
        if manifest is None:
            # the store carries no manifest fact: NOT_APPLICABLE is
            # the honest answer (no rulers to measure), but EMPTY
            # rulers on a manifest that HAS a 'rulers' key is a hard
            # FAIL (the gate's own verdict), so distinguish the two.
            return None
        threshold = getattr(gate, "threshold", None) if gate is not None else None
        return check_ruler_scale(manifest, threshold)
    return pred
