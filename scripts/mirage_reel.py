"""Mirage segmentation pass over a reel's frames (owner, 19 Dec 2026): 'ask Mirage to do the segmentation mapping,
it will tell you what it is seeing'. Every Nth frame (12 fps capture) -> caption + closed enums -> JSON lines.

usage: uv run python scripts/mirage_reel.py <frames_dir or glob> <out.jsonl> [step=3] [form=reel|wheel]
"""
import glob
import json
import sys
import time

import cactus
from cactus import Mirage

cactus.set_threads(8)   # the owner's CPU law: a job gets at most 8 of 16 threads (the engine is CPU only, it took 11 cores on automatic)

FORM = {
    "segment": {"enum": ["wheel rods", "hub and axle", "bolted bracket", "suspension link", "spring or damper",
                         "chassis rail", "engine", "radiator or grille", "body plates", "cockpit", "ground", "rig lines", "unsure"]},
    "view": {"enum": ["close-up", "medium", "far"]},
    "repetition": {"enum": ["none", "few", "many"]},
    "moves": {"enum": ["static", "slow", "fast"]},
}
# the wheel reel (DeFeTHbzcnL): closed enums that count a wheel's architecture in buckets (Mirage forms are enums only)
FORM_WHEEL = {
    "view": {"enum": ["open end face on", "tread side", "three quarter", "under inboard", "bracket close up", "other"]},
    "tread_rows": {"enum": ["none", "one", "two", "three", "four", "five", "more"]},
    "links_around": {"enum": ["none", "few", "about ten", "about twenty", "more"]},
    "fan_rod_layers": {"enum": ["none", "one", "two", "more"]},
    "fan_rods": {"enum": ["none", "few", "about twelve", "about twenty four", "more"]},
    "coilovers": {"enum": ["none", "one", "two", "more"]},
    "hinge_pins": {"enum": ["yes", "no"]},
    "lug_ring": {"enum": ["yes", "no"]},
    "brass_ring_hub": {"enum": ["yes", "no"]},
    "moves": {"enum": ["static", "turntable", "rolling", "other"]},
}
# the mechanism pass (owner, 20 Dec 2026): 'exact mechanisms, movement groups, suspension, and the scale: one tire is
# bigger than two humans'. Closed enums only (Mirage forms are enums). The human in frame is the scale key.
FORM_MECH = {
    "humans": {"enum": ["none", "one", "two", "more"]},
    "wheel_vs_human": {"enum": ["none in frame", "about one human tall", "taller than two humans", "smaller than a human", "unsure"]},
    "view": {"enum": ["whole vehicle", "wheel and ground contact", "hub and axle", "suspension", "chassis", "cabin or body", "close up of one part", "other"]},
    "motion": {"enum": ["static", "rolling", "turning", "bouncing", "suspension working", "wheel deforming", "unclear"]},
    "wheel_shape": {"enum": ["round", "flattened at contact", "elongated", "lobed", "unsure"]},
    "mechanism": {"enum": ["none visible", "hub with cylinder fan", "suspension arm", "knuckle or joint", "coilover or damper", "tread carrier", "leading arm", "universal joint", "several", "unsure"]},
    "cylinders": {"enum": ["none", "one", "two", "few", "many"]},
    "attachment": {"enum": ["bolted", "pinned", "hinged", "riveted", "welded", "several", "unsure"]},
    "part_detail": {"enum": ["low", "medium", "high"]},
}
FORMS = {"reel": FORM, "wheel": FORM_WHEEL, "mech": FORM_MECH}


def main() -> int:
    pattern = sys.argv[1]
    out = open(sys.argv[2], "w")
    step = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    FORM = FORMS[(sys.argv[4] if len(sys.argv) > 4 else "reel")]
    frames = sorted(glob.glob(pattern))
    m = Mirage()
    t0 = time.time()
    for i, f in enumerate(frames[::step]):
        try:
            cap = m.describe(f, options={"max_tokens": 24}) if False else m.describe(f)
            cap = cap if isinstance(cap, str) else json.dumps(cap)   # FULL caption: the objects' bboxes and masks are the segmentation maps (the [:200] truncation of the first pass threw them away)
        except Exception as e:  # noqa: BLE001
            cap = "ERR " + str(e)[:80]
        try:
            ans = m.extract(f, form=FORM)
            ans = ans if isinstance(ans, dict) else json.loads(json.dumps(ans))
        except Exception as e:  # noqa: BLE001
            ans = {"error": str(e)[:80]}
        rec = {"frame": f.split("/")[-1], "t": round(i * step / 12, 2), "caption": cap, "extract": ans}   # FULL caption: describe() returns the segmentation (scene, objects, per-field probabilities)
        out.write(json.dumps(rec) + "\n")
        out.flush()
        if i % 40 == 0:
            print("HEARTBEAT", f.split("/")[-2] if "/" in f else "", i, "of", len(frames), round(time.time() - t0, 1), "s", flush=True)
    out.close()
    print("MIRAGE REEL DONE", len(frames[::step]), "frames", round(time.time() - t0, 1), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
