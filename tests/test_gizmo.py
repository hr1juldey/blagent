"""The navigation gizmo gives each viewport frame's view rotation (src/blagent/smith/gizmo.py). Real data only: the
hero frame of the medieval house video, whose gizmo a human read first (27 Dec 2026: the X and Y dots on one row,
so a level view; the yaw 36 degrees; out/night/hero_camera.json)."""
import os
import numpy as np, pytest
from PIL import Image

from blagent.smith import gizmo

FX = os.path.join(os.path.dirname(__file__), 'smith', 'fixtures', 'grid')


def test_the_hero_frames_gizmo_reads_the_level_view_and_the_yaw():
    path = os.path.join(FX, 'viewport_1380s.jpg')
    if not os.path.exists(path): pytest.skip('fixture not distributed')
    g = gizmo.read(Image.open(path))                                          # the ball is found by its dots
    assert g['dots'] >= 3, g
    assert abs(g['pitch_deg']) < 1.5, g                                # level: the X and Y dots share a row
    acute = min(g['yaw_deg'] % 90.0, 90.0 - g['yaw_deg'] % 90.0)
    assert abs(acute - 36.0) < 4.0, g                                # the view's angle to the grid's axes; the quadrant is the view's
    assert 8 < g['radius'] < 40, g


def test_a_frame_without_a_gizmo_refuses():
    with pytest.raises(ValueError):
        gizmo.read(Image.new('RGB', (960, 540), (40, 40, 40)))
