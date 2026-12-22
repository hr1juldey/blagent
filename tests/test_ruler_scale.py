"""Tests for the MAGE accidental-ruler scale gate (task 38).

Pure-math gate: ruler_scale_gate + GateEngine predicate.  No GPU, no depth
model, no VLM, no network — 6001-point grid MAP + RANSAC in log-space,
Student-t/lognormal logpdfs, golden-section refinement, Laplace posterior.

The coherent-error test is MAGE's own Fig. S6 failure mode (B.5 p.19):
all rulers agree on the wrong size, RANSAC keeps them all, sigma_log is
low, the variance gate cannot see it — the gate must carry the flag.
"""
from __future__ import annotations

import math

import pytest

from blagent.eido.ruler_scale import (
    check_ruler_scale,
    make_gate_predicate,
    ruler_scale_gate,
)
from blagent.engine.gates import GateEngine
from blagent.contract.gates import GateSpec

# ---------------------------------------------------------------------------
# The spec's kitchen example (MAGE Fig. 2, main p.4 — MAGE_DEEP 3.4):
# 4 rulers, expect s* ~2.5-2.6, sigma_log ~0.016 (1.6%), all 4 inliers.
# ---------------------------------------------------------------------------

KITCHEN_RULERS = [
    {"name": "dishwasher", "L": 0.606, "y": 0.244, "family": "known_size"},
    {"name": "switch_plate", "L": 0.128, "y": 0.046, "family": "known_size"},
    {"name": "person", "L": 1.613, "y": 0.655, "family": "known_distribution", "tol": 0.076},
    {"name": "stand_mixer", "L": 0.418, "y": 0.160, "family": "sample_based", "tol": 0.019},
]


def test_kitchen_example_reproduces_figure_2():
    """MAGE Fig. 2: s* ~2.5-2.6, sigma_log < 0.05, verdict PASS, all 4 inliers."""
    R = ruler_scale_gate(KITCHEN_RULERS)
    assert 2.4 <= R["s_star"] <= 2.8, f"s*={R['s_star']:.4f} outside [2.4, 2.8]"
    assert R["sigma_log"] < 0.05, f"sigma_log={R['sigma_log']:.4f} not < 0.05"
    assert R["verdict"] == "PASS"
    # RANSAC: all 4 proposals within 1.1x of the winner -> 4 inliers, 0 outliers
    assert R["n_inliers"] == 4, f"n_inliers={R['n_inliers']} expected 4"
    assert R["n_outliers"] == 0
    assert R["outlier_ratio"] == 0.0
    assert R["no_ransac"] is False
    assert R["coherent_error"] is False


def test_kitchen_sigma_log_in_tight_band():
    """sigma_log must sit in the PASS band (< 0.03) for the kitchen example."""
    R = ruler_scale_gate(KITCHEN_RULERS)
    assert R["sigma_log"] < 0.03, f"sigma_log={R['sigma_log']:.4f} not < 0.03"


def test_two_rulers_no_ransac_note():
    """<4 rulers -> no RANSAC (the paper keeps all, supp A.1.4 p.16)."""
    R = ruler_scale_gate(KITCHEN_RULERS[:2])
    assert R["no_ransac"] is True
    assert R["verdict"] in ("PASS", "WARN"), "no FAIL-on-count"
    assert "no RANSAC protection" in (R["note"] or "")
    # s* should still be in a reasonable band (2 rulers, both agreeing)
    assert 2.0 <= R["s_star"] <= 3.2, f"s*={R['s_star']:.4f} out of range"


def test_empty_rulers_hard_fail():
    """Empty ruler list -> verdict FAIL, note 'no usable ruler'."""
    R = ruler_scale_gate([])
    assert R["verdict"] == "FAIL"
    assert R["note"] == "no usable ruler"
    assert R["no_ransac"] is True
    assert R["s_star"] is None and R["sigma_log"] is None


def test_coherent_error_flags_not_clean_pass():
    """MAGE Fig. S6 (B.5 p.19): one ruler's L understated to 80% of
    true while the other 3 are correct -> the inlier cluster's internal
    spread exceeds COHERENT_LOG_BAND (the paper's 0.08 log noise, spec
    3.4).  RANSAC keeps the 3 agreeing rulers (outlier_ratio ~0.25,
    tight cluster), sigma_log is low (the variance gate is blind to a
    one-ruler coherent shift), but the gate must carry the coherent-
    error flag and the verdict must NOT be a clean PASS.
    """
    Kc = [dict(r) for r in KITCHEN_RULERS]
    Kc[0] = dict(Kc[0], L=Kc[0]["L"] * 0.80)   # dishwasher understated
    R = ruler_scale_gate(Kc)
    # 3 rulers agree, 1 off -> RANSAC keeps the 3; outlier ratio 1/4
    assert R["outlier_ratio"] < 0.30, f"outlier_ratio={R['outlier_ratio']:.4f} not tight"
    # the coherent flag must fire (internal spread > band)
    assert R["coherent_error"] is True, "Fig. S6 failure not flagged"
    # verdict must NOT be a clean PASS
    assert R["verdict"] != "PASS", f"coherent-error case verdict={R['verdict']} must not be PASS"
    # the flag must carry a direction
    assert R["coherent_dir"] is not None


def test_coherent_error_upward():
    """One ruler's L overstated 30% -> internal spread up; flag fires."""
    Ku = [dict(r) for r in KITCHEN_RULERS]
    Ku[0] = dict(Ku[0], L=Ku[0]["L"] * 1.30)   # dishwasher overstated
    R = ruler_scale_gate(Ku)
    assert R["coherent_error"] is True, "upward coherent case not flagged"
    assert R["verdict"] != "PASS", f"verdict={R['verdict']} must not be clean PASS"


def test_outlier_rulers_reduce_verdict():
    """Two far-out rulers added -> outlier_ratio > 0.34 -> WARN (not PASS)."""
    Kx = KITCHEN_RULERS + [
        {"name": "far_hi", "L": 2.5, "y": 0.20, "family": "known_size"},
        {"name": "far_lo", "L": 0.10, "y": 0.15, "family": "known_size"},
        {"name": "far_far", "L": 3.0, "y": 0.10, "family": "known_size"},
    ]
    R = ruler_scale_gate(Kx)
    # 7 rulers; the far trio (far_hi 12.5x, far_lo 0.67x, far_far
    # 30x off in relative units) sit outside every tight 1.1x window,
    # switch_plate (11.4% off) joins them as a 4th outlier -> 4/7 =
    # 0.57 > 0.34
    assert R["n_outliers"] >= 2, f"n_outliers={R['n_outliers']} expected >=2"
    assert R["outlier_ratio"] > 0.34, f"outlier_ratio={R['outlier_ratio']:.4f} not > 0.34"
    assert R["verdict"] in ("WARN", "FAIL"), "outlier-heavy fit must not be PASS"


def test_check_ruler_scale_predicate_direct():
    """check_ruler_scale (the GateEngine predicate) on a kitchen manifest dict."""
    val, worst_frame, subject = check_ruler_scale({"rulers": KITCHEN_RULERS})
    assert val < 0.05, f"sigma_log={val:.4f} not < 0.05"
    assert worst_frame is None
    assert "PASS" in (subject or "")


def test_check_ruler_scale_empty_manifest_fail():
    """Empty rulers on a manifest -> inf, 'no usable ruler' (hard FAIL)."""
    val, worst_frame, subject = check_ruler_scale({"rulers": []})
    assert math.isinf(val)
    assert "no usable ruler" in (subject or "")


# ---------------------------------------------------------------------------
# GateEngine wiring: plug in with zero changes to the engine itself
# ---------------------------------------------------------------------------

class _StoreWithManifest:
    """Minimal SceneStore carrying a manifest dict (the fact-shape
    convention cleanroom uses)."""
    def __init__(self, manifest: dict):
        self.manifest = manifest


def test_gate_engine_pass_kitchen():
    store = _StoreWithManifest({"rulers": KITCHEN_RULERS})
    eng = GateEngine(packs=[], store=store)
    eng.register_predicate("ruler_scale", make_gate_predicate())
    spec = GateSpec(name="ruler_scale.pass", predicate="ruler_scale",
                    threshold=0.03)
    res = eng.evaluate([spec])
    assert len(res) == 1
    assert res[0].outcome.value == "pass", f"outcome={res[0].outcome}"
    assert res[0].value is not None and res[0].value < 0.05


def test_gate_engine_fail_empty():
    store = _StoreWithManifest({"rulers": []})
    eng = GateEngine(packs=[], store=store)
    eng.register_predicate("ruler_scale", make_gate_predicate())
    spec = GateSpec(name="ruler_scale.fail", predicate="ruler_scale",
                    threshold=0.03)
    res = eng.evaluate([spec])
    assert res[0].outcome.value == "fail", f"outcome={res[0].outcome}"


def test_gate_engine_fail_threshold_too_tight():
    """Kitchen sigma ~0.0108; threshold 0.005 -> value > thr -> FAIL."""
    store = _StoreWithManifest({"rulers": KITCHEN_RULERS})
    eng = GateEngine(packs=[], store=store)
    eng.register_predicate("ruler_scale", make_gate_predicate())
    spec = GateSpec(name="ruler_scale.tight", predicate="ruler_scale",
                    threshold=0.005)
    res = eng.evaluate([spec])
    assert res[0].outcome.value == "fail", f"outcome={res[0].outcome}"
