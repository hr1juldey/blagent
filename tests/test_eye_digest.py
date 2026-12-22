import re
from blagent.eye.digest import digest


SCENE = {
    "camera": {"lens_mm": 30.0, "sensor_mm": 36.0, "res": [675, 899],
               "pos": [1.2, -2.0, 1.5], "yaw_deg": -5.0, "pitch_deg": -7.0},
    "objects": [
        {"name": "drum",  "frame": [1.147, 2.1, 0.0, 0, 0, 0], "bbox": [0.9, 1.9, 0.0, 1.4, 2.3, 0.9],  "material": "plastic_blue"},
        {"name": "table", "frame": [0.5, 2.1, 0.0, 0, 0, 0],   "bbox": [0.0, 1.7, 0.0, 1.0, 2.5, 0.75], "material": "wood"},
        {"name": "bulb",  "frame": [1.225, 1.6, 1.9, 0, 0, 0], "bbox": [1.18, 1.55, 1.85, 1.27, 1.65, 1.95], "material": "bulb"},
    ],
    "floor_z": 0.0,
}


def test_reading_order_is_top_of_frame_first():
    lines = digest(SCENE).splitlines()
    # verified: bulb reads py 458, drum 743, table 755 -> bulb, drum, table
    assert lines[1].startswith("bulb") and lines[2].startswith("drum") and lines[3].startswith("table")
    assert "x 1.15 y 2.10 z 0.00 m" in lines[2]
    assert "0.50 x 0.40 x 0.90 m" in lines[2]
    assert "plastic_blue" in lines[2]


def test_screen_rectangles_are_integer_pixels():
    lines = digest(SCENE).splitlines()
    assert re.search(r"px \d+,\d+,\d+,\d+", lines[2])


def test_floating_and_support_are_said_in_millimetres():
    t = digest(SCENE)
    assert "floating: bulb (gap to floor 900 mm)" in t
    assert "rests_on: floor" in t


def test_the_digest_is_a_bounded_number_of_tokens():
    assert len(digest(SCENE)) < 1500
