import pytest

from blagent.scene.metrology import camera_from_shift, floor_point


def test_the_centre_pixel_at_45_degrees_lands_one_camera_height_ahead():
    assert floor_point(337, 450, 720, 337, 450, h_cam=1.5, pitch_deg=45.0) == (1.5, 0.0, pytest.approx(2.1213, abs=1e-4))


def test_a_pixel_on_or_above_the_horizon_never_meets_the_floor():
    assert floor_point(337, 0, 720, 337, 450, h_cam=1.5, pitch_deg=10.0) is None


def test_a_pixel_right_of_centre_lands_to_the_right():
    assert floor_point(500, 600, 720, 337, 450, h_cam=1.5, pitch_deg=30.0)[1] > 0


def test_lower_in_the_picture_means_nearer():
    near = floor_point(337, 800, 720, 337, 450, h_cam=1.5, pitch_deg=30.0)
    far = floor_point(337, 500, 720, 337, 450, h_cam=1.5, pitch_deg=30.0)
    assert near[0] < far[0]


def test_this_photos_camera_from_the_morning_solve():
    cam = camera_from_shift(lens_mm=38.4, sensor_mm=36.0, width_px=675, height_px=899, shift_x=-0.0333, shift_y=-0.0289)
    assert cam["f"] == pytest.approx(720.0, abs=0.5) and cam["cx"] == pytest.approx(359.5, abs=0.5)
