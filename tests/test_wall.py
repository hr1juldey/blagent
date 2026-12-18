"""WallSpec: walls with door AND window openings — the anthropometric
library element (owner 18 Dec: 'who will create the windows?').
Door 0.9x2.1 from floor; window sill 0.9, head 2.1; glass pane its
own part with acoustic transmission (one material, both shaders)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from blagent.contract.wall import (  # noqa: E402
    Opening, WallSpec, GLASS_8BAND_TRANSMISSION)


def test_door_defaults_are_anthropometric():
    o = Opening(kind="door", center=2.0)
    assert o.width == 0.9 and o.head == 2.1 and o.sill == 0.0


def test_window_defaults_are_anthropometric():
    o = Opening(kind="window", center=2.0)
    assert o.sill == 0.9 and o.head == 2.1 and o.width == 1.2


def test_window_sill_must_be_above_floor():
    with pytest.raises(ValidationError):
        Opening(kind="window", center=2.0, sill=0.0)


def test_openings_cannot_overlap():
    with pytest.raises(ValidationError):
        WallSpec(size=(6, 0.2, 3), openings=[
            Opening(kind="door", center=2.0),
            Opening(kind="window", center=2.4, width=1.2)])


def test_openings_must_fit_inside_wall():
    with pytest.raises(ValidationError):
        WallSpec(size=(4, 0.2, 3), openings=[
            Opening(kind="window", center=3.8, width=1.2)])


def test_cut_boxes_emitted_per_opening():
    w = WallSpec(size=(6, 0.2, 3), openings=[
        Opening(kind="door", center=2.0),
        Opening(kind="window", center=4.5, width=1.2)])
    cuts = w.cut_boxes()
    assert len(cuts) == 2
    door, win = cuts
    assert door["z0"] == 0.0 and door["z1"] == 2.1
    assert win["z0"] == 0.9 and win["z1"] == 2.1
    assert door["y_pad"] > 0.2  # cutter deeper than the wall
    glass = w.glass_panes()
    assert len(glass) == 1 and glass[0]["thickness"] == 0.008


def test_glass_transmission_is_high_but_not_one():
    t = GLASS_8BAND_TRANSMISSION
    assert len(t) == 8
    assert all(0.3 <= x <= 0.98 for x in t)
    assert t[0] > t[7]  # thin glass passes lows better than highs
