import pytest
from blagent.smith.camera import Camera
def test_fixed_calibration_round_trips():
    c = Camera(675, 899, 850.0, 325.0, 390.0, 1.35)
    assert c.floor_depth(690) == pytest.approx(1.35 * 850 / 300)
    x, y, z = c.world(325, 690, c.floor_depth(690))
    assert x == 0 and z == pytest.approx(0, abs=1e-9)
    assert c.pixel((x, y, z))[1] == pytest.approx(690)
