"""The flange bar and the bore direction, as wrong-copy tests.

1. test_bore_direction_follows_the_host_axis: an `hl` on a revolved part whose frame carries no
   joint must be cut along the part's own axis (euler 0,0,0 in part-local coordinates). The 20 Dec
   defect cut the EN 18 holes with world Z (euler 0,90,0): vertical slots through the disc rim.
2. test_flange_bar (needs the last cycle JSON; skipped when absent): 18 seats at 0.0 mm, 16
   shank|hole clearances within 1.0 +- 0.1, exact [], floating [].
"""
import json
import re
from pathlib import Path

import pytest

from blagent.isa.notation import load_isa
from blagent.isa.compile import compile_pack

PACK = Path(__file__).resolve().parents[1] / "src/blagent/isa/packs/flange_joint.isa"
CYCLE = Path.home() / ".hermes/cache/scratch/make/isa_flange_joint_cycle.json"


def _bores_of(src, part):
    m = re.search(r"^PART_SPECS = (\[.*?\])\n(?=[A-Z_]+ = )", src, re.S | re.M)
    import ast
    specs = ast.literal_eval(m.group(1))
    return next(s for s in specs if s["name"] == part)["bores"]


def test_bore_direction_follows_the_host_axis():
    scene = load_isa(PACK.read_text())
    src, _ = compile_pack(scene, pack_text=PACK.read_text())
    bores = _bores_of(src, "flange_a")
    holes = [b for b in bores if b[0].startswith("f_ga_")]
    assert len(holes) == 8, holes
    for bf, br, depth, loc, euler in holes:
        assert abs(br - 0.009) < 1e-9, (bf, br)          # the EN 18 mm hole, not the pin radius
        assert euler == [0.0, 0.0, 0.0], (bf, euler)       # along the part's own axis, never world Z


def test_flange_bar():
    if not CYCLE.exists():
        pytest.skip("no cycle JSON: run `blagent cycle packs/flange_joint.isa` first")
    d = json.loads(CYCLE.read_text())
    if d.get("pack", "").endswith("station_pack.isa"):
        pytest.skip("the last cycle was another pack")
    c = d["contacts"]
    gaps = [v["gap_mm"] for v in c.values()]
    seats = [g for g in gaps if g < 0.005]
    clr = [v["gap_mm"] for k, v in c.items() if k.startswith("bolt_shank")]
    assert len(seats) >= 18, seats
    assert len(clr) == 16, clr
    assert all(0.9 <= g <= 1.1 for g in clr), clr
    assert not d["exact"], d["exact"]                 # the cycle JSON carries the clash count (0) or the list
    assert d["floating_make"] == [], d["floating_make"]
    assert (d.get("float_probe") or {}).get("floating") == [], d.get("float_probe")
