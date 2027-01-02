"""Blind pairwise judging with a sign test and early stopping.

Ported from OpenSceneAnything's osa/judge.py (Apache-2.0), which implements the SceneAnything acceptance rule
(arXiv 2611.25340, supplement S2): a pair counts for a side only if that side wins in BOTH display orders;
one identical-image control in every batch; a two-sided exact sign test at alpha; early stopping once the
posterior-predictive chance that the full set would give the current verdict exceeds stop_prob, and never
before min_pairs. The judge is any callable choose(ref, one, two, group) -> 1, 2 or 0 (tie), so the tests
need no model. The sheet (reference above, the two renders below, numbered) is built with OpenCV when present.
"""
from dataclasses import dataclass
import math
from concurrent.futures import ThreadPoolExecutor
import numpy as np


@dataclass
class JudgeConfig:
    alpha: float = 0.05        # the paper's significance level
    min_pairs: int = 8         # no stop before this many judged pairs
    batch: int = 4             # the paper judges in batches of four
    stop_prob: float = 0.95    # early stop when the full set would keep the verdict with this chance
    draws: int = 2000          # posterior draws for the stop rule
    workers: int = 4


def sign_test(wins, losses) -> float:
    """Two-sided exact binomial p-value, ties excluded."""
    n, k = wins + losses, max(wins, losses)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def verdict(w, l, alpha) -> int:
    if sign_test(w, l) >= alpha:
        return 0
    return 1 if w > l else -1


def stop_probability(w, l, t, remaining, alpha, rng, draws=2000) -> float:
    """Posterior-predictive chance that judging all pairs would give the current verdict.
    Win/loss/tie rates get a uniform Dirichlet prior."""
    if remaining <= 0:
        return 1.0
    p = rng.dirichlet([w + 1, l + 1, t + 1], size=draws)
    more = np.array([rng.multinomial(remaining, q) for q in p])
    now = verdict(w, l, alpha)
    memo, same = {}, 0
    for a, b, _ in more:
        k = (int(a), int(b))
        if k not in memo:
            memo[k] = verdict(w + k[0], l + k[1], alpha) == now
        same += memo[k]
    return same / draws


def sheet(ref, one, two):
    """Reference on top, the two renders below numbered 1 and 2 (labels need OpenCV)."""
    import cv2
    h, w = one.shape[:2]
    ref = cv2.resize(ref, (w, h), interpolation=cv2.INTER_AREA)
    pad, bar = 12, 34
    out = np.full((2 * h + 3 * bar, 2 * w + pad, 3), 255, np.uint8)
    x = (out.shape[1] - w) // 2
    out[bar:bar + h, x:x + w] = ref
    y = h + 2 * bar + bar // 2
    out[y:y + h, :w], out[y:y + h, w + pad:] = one, two
    for s, p in (("Reference", (x, 24)), ("1", (4, y - 8)), ("2", (w + pad + 4, y - 8))):
        cv2.putText(out, s, p, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
    return out


class MetricJudge:
    """No-model fallback (OSA): blurred colour error plus gradient structure; ties on novel views."""
    margin = 0.02

    @staticmethod
    def distance(ref, img):
        import cv2
        ref = cv2.resize(ref, img.shape[1::-1], interpolation=cv2.INTER_AREA)
        a, b = (cv2.cvtColor(x.astype(np.float32) / 255, cv2.COLOR_BGR2LAB) / 100 for x in (ref, img))
        d = 0.0
        for s in (2, 6):
            p, q = cv2.GaussianBlur(a, (0, 0), s), cv2.GaussianBlur(b, (0, 0), s)
            d += np.abs(p - q).mean()
            gp, gq = (np.hypot(cv2.Sobel(z[..., 0], cv2.CV_32F, 1, 0), cv2.Sobel(z[..., 0], cv2.CV_32F, 0, 1)) for z in (p, q))
            d += 1 - float((2 * gp * gq + 1e-4).sum() / (gp ** 2 + gq ** 2 + 1e-4).sum())
        return float(d) / 4

    def choose(self, ref, one, two, group):
        if group != "original":
            return 0
        a, b = self.distance(ref, one), self.distance(ref, two)
        return 0 if abs(a - b) < self.margin * max(a, b) else (1 if a < b else 2)


def compare(judge, pairs, cfg: JudgeConfig, group: str, seed: int = 0):
    """pairs: [(reference, parent render, candidate render)], BGR uint8 arrays.
    Returns wins, losses, ties (a pair counts only when the same side wins in both orders), the control's tie,
    the sign-test p and the verdict: 1 the candidate wins, -1 lost, 0 no verdict."""
    rng = np.random.default_rng(seed)
    pairs = [pairs[i] for i in rng.permutation(len(pairs))]

    def one(job):
        (ref, par, cand), flip = job
        order = [(cand, par, 1), (par, cand, 2)]           # third entry: the candidate's position
        seq = order[::-1] if flip else order
        got = [judge.choose(ref, a, b, group) for a, b, _ in seq]
        s = [0 if g == 0 else (1 if g == c else -1) for g, (_, _, c) in zip(got, seq)]
        return s[0] if s[0] == s[1] else 0

    w = l = t = 0
    with ThreadPoolExecutor(cfg.workers) as ex:
        ctrl = ex.submit(judge.choose, pairs[0][0], pairs[0][1], pairs[0][1], group) if pairs else None
        for i in range(0, len(pairs), cfg.batch):
            jobs = [(p, bool(rng.integers(2))) for p in pairs[i:i + cfg.batch]]
            for r in ex.map(one, jobs):
                w, l, t = w + (r > 0), l + (r < 0), t + (r == 0)
            n = w + l + t
            if n >= cfg.min_pairs and stop_probability(w, l, t, len(pairs) - n, cfg.alpha, rng, cfg.draws) > cfg.stop_prob:
                break
        return {"group": group, "wins": int(w), "losses": int(l), "ties": int(t), "planned": len(pairs),
                "p": round(sign_test(w, l), 5), "verdict": verdict(w, l, cfg.alpha),
                "control_tied": ctrl.result() == 0 if ctrl else None}
