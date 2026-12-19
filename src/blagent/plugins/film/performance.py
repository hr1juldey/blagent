"""The performance model: emotion as an EASED PATH over time, in context.

Owner rulings (19 Dec): "emotion vectors have to interpolate properly
with proper easing methods"; "one value per line becomes very bad and
weird sounding from line to line"; "it has to be contextual, not like
AI porn videos".

So a line never carries a lone value. Each speaker's state is a path
across the whole scene: the speaker's base, shaped by the scene's job
(a prior, provenance inferred), anchored at the writer's directions
(provenance script), interpolated with an easing curve. A line samples
the path at its own time, a sentence at its own mid-time; neighbouring
lines therefore sit on one continuous curve and never jump.

Paths live on the compiled film time (seconds). Nothing here renders.
"""
from __future__ import annotations

from bisect import bisect_right
from math import floor, ceil
from typing import Any, Callable

Vector = list[float]          # [valence, arousal, dominance, intensity]
Knobs = list[float]           # [rate, pitch, expressivity, closeness]

EASINGS: dict[str, Callable[[float], float]] = {
    "linear": lambda t: t,
    "smoothstep": lambda t: t * t * (3.0 - 2.0 * t),                 # zero slope at both ends
    "in_quad": lambda t: t * t,
    "out_quad": lambda t: 1.0 - (1.0 - t) ** 2,
    "in_out_cubic": lambda t: 4.0 * t ** 3 if t < 0.5 else 1.0 - (-2.0 * t + 2.0) ** 3 / 2.0,
    "out_back": lambda t: 1.0 + 2.70158 * (t - 1.0) ** 3 + 1.70158 * (t - 1.0) ** 2,  # a small overshoot
    "hold": lambda t: 0.0 if t < 1.0 else 1.0,
}


def ease(t: float, method: str = "smoothstep") -> float:
    if method not in EASINGS:
        raise KeyError(f"unknown easing '{method}' (have {sorted(EASINGS)})")
    t = max(0.0, min(1.0, t))
    return EASINGS[method](t)


def lerp(a: Vector, b: Vector, u: float) -> Vector:
    return [x + (y - x) * u for x, y in zip(a, b)]


class Path:
    """Keyframes (t, vector, easing-to-next). sample(t) eases between
    the neighbouring keys; outside the range the end values hold."""

    def __init__(self, keys: list[tuple[float, Vector]], default_easing: str = "smoothstep"):
        if not keys:
            raise ValueError("a path needs at least one key")
        keys = sorted(keys, key=lambda k: k[0])
        self.ts = [k[0] for k in keys]
        self.vs = [list(k[1]) for k in keys]
        self.default_easing = default_easing
        self.easing = [default_easing] * (len(keys) - 1)

    def set_easing(self, i: int, method: str) -> None:
        """Easing of the segment LEAVING key i; the last key has none."""
        if method not in EASINGS:
            raise KeyError(method)
        if 0 <= i < len(self.easing):
            self.easing[i] = method

    def sample(self, t: float) -> Vector:
        if t <= self.ts[0]:
            return list(self.vs[0])
        if t >= self.ts[-1]:
            return list(self.vs[-1])
        i = bisect_right(self.ts, t) - 1
        t0, t1 = self.ts[i], self.ts[i + 1]
        u = ease((t - t0) / (t1 - t0), self.easing[i])
        return lerp(self.vs[i], self.vs[i + 1], u)

    def curve(self, t0: float, t1: float, step: float = 0.25) -> list[tuple[float, Vector]]:
        n = max(2, int(ceil((t1 - t0) / step)) + 1)
        return [(t0 + (t1 - t0) * i / (n - 1), self.sample(t0 + (t1 - t0) * i / (n - 1))) for i in range(n)]


# ---------------------------------------------------------------- scene priors
# The generic shape of a scene's job over its normalized time u in [0, 1]:
# deltas on [valence, arousal] for a speaker IN the scene. Priors, not
# performance: the writer's directions anchor the real targets.
JOB_ARCS: dict[str, list[tuple[float, list[float]]]] = {
    "HOOK":     [(0.0, [0.0, 0.0]), (1.0, [0.0, 0.2])],
    "HOLD":     [(0.0, [0.0, 0.0]), (1.0, [0.0, -0.1])],
    "REDIRECT": [(0.0, [0.0, 0.0]), (0.55, [0.0, 0.15]), (1.0, [0.0, -0.05])],
    "TWIST":    [(0.0, [0.0, -0.1]), (0.6, [0.0, 0.45]), (0.68, [0.0, 0.6]), (0.78, [-0.2, -0.55]), (1.0, [-0.1, -0.4])],
    "PAYOFF":   [(0.0, [0.0, 0.2]), (0.5, [0.1, -0.1]), (1.0, [0.2, -0.4])],
}


def scene_path(scene, speaker_base: Vector, anchors: list[tuple[float, Vector, str]],
               twist_event: float | None = None) -> Path:
    """The speaker's path across one film scene: base + job prior, with the
    writer's anchors at their times. `anchors` = (t, vector, easing-into-
    the-next-key). twist_event = the time of the scene's breaking event
    (a hard sfx): a TWIST rises toward it and breaks on it, fast then
    settling (out_quad), like a real shock."""
    t0, t1 = scene.t0(), scene.t1()
    dur = max(1e-6, t1 - t0)
    job = str(getattr(getattr(scene, "job", None), "value", getattr(scene, "job", "HOLD")) or "HOLD").upper().split(".")[-1]
    keys: list[tuple[float, Vector, str]] = []
    if job == "TWIST" and twist_event is not None and t0 < twist_event < t1:
        keys = [(t0, [0.0, -0.1], "in_quad"), (twist_event - 20.0, [0.0, 0.35], "in_quad"),
                (twist_event - 2.0, [0.0, 0.6], "out_quad"), (twist_event + 3.0, [-0.2, -0.55], "smoothstep"),
                (t1, [-0.1, -0.4], "smoothstep")]
    else:
        keys = [(t0 + u * dur, list(dv), "smoothstep") for u, dv in JOB_ARCS.get(job, JOB_ARCS["HOLD"])]
    pk: list[tuple[float, Vector]] = [(tt, [speaker_base[0] + dv[0], speaker_base[1] + dv[1],
                                             speaker_base[2], speaker_base[3]]) for tt, dv, _ in keys]
    for tt, v, _ in anchors:
        pk.append((tt, list(v)))
    p = Path(pk, default_easing="smoothstep")
    ts_sorted = p.ts
    for tt, _, m in keys:
        if tt in ts_sorted:
            p.set_easing(ts_sorted.index(tt), m)
    for tt, v, m in anchors:
        if tt in ts_sorted:
            p.set_easing(ts_sorted.index(tt), m)
    return p


def knob_offsets(v: Vector, base_v: Vector, base_k: Knobs) -> Knobs:
    """Vector -> knob movement: arousal moves rate and pitch, valence
    moves pitch and expressivity a little, low arousal slows. Restrained:
    nothing moves more than 0.2."""
    dv, da = v[0] - base_v[0], v[1] - base_v[1]
    # restrained: the path nudges the delivery, it never performs it
    return [base_k[0] + max(-0.2, min(0.2, 0.3 * da)),
            base_k[1] + max(-0.15, min(0.15, 0.15 * da + 0.08 * dv)),
            base_k[2] + max(-0.1, min(0.1, 0.08 * da + 0.06 * dv)),
            base_k[3]]


def continuity(paths: dict[str, Path], lines: list[tuple[str, float]]) -> dict[str, float]:
    """Largest jump between consecutive lines of one speaker (owner: 'one
    value per line becomes weird from line to line'). Paths make this
    small by construction; this measures it."""
    worst: dict[str, float] = {}
    last: dict[str, Vector] = {}
    for spk, t in lines:
        v = paths[spk].sample(t) if spk in paths else None
        if v is None:
            continue
        if spk in last:
            d = max(abs(a - b) for a, b in zip(last[spk], v))
            worst[spk] = max(worst.get(spk, 0.0), d)
        last[spk] = v
    return worst


def sentences(text: str) -> list[str]:
    """Bengali sentence split on the danda (।), keeping the sign."""
    parts = [p.strip() for p in text.replace("।", "।\n").split("\n")]
    return [p for p in parts if p] or [text.strip()]


def sentence_times(t0: float, t1: float, texts: list[str]) -> list[tuple[float, float]]:
    """Within a line, sentences are placed by word count (the same clock
    as the estimate), so each sentence has a time span on the path."""
    w = [max(1, len(x.split())) for x in texts]
    total = sum(w)
    out, t = [], t0
    for wi in w:
        d = (t1 - t0) * wi / total
        out.append((t, t + d))
        t += d
    return out
