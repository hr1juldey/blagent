"""Audio-stage reflexes: speaker aim, light presence, camera aim —
pure geometry from the scene graph, no vision (owner 18 Dec: 'why
are you using your own vision for doing this normal work')."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402

from blagent.engine.tier1 import (  # noqa: E402
    check_speaker_aims_at_listener, check_lights_present,
    check_camera_aims_at_subject, run_tier1_audio)


def speaker(name="Voice1", pos=(6, 2, 1.5), rot=(0, 0, 0)):
    return {"name": name, "kind": "speaker", "position": list(pos),
            "rotation_deg": list(rot)}


def listener(pos=(1.5, 2, 1.5)):
    return {"name": "Listener", "kind": "camera",
            "position": list(pos)}


def test_speaker_pointing_down_is_caught():
    # default speaker rotation = emission along -Z (down): the exact
    # bug the owner caught in the viewport
    scene = {"objects": [speaker(), listener()]}
    f = check_speaker_aims_at_listener(scene)
    assert f is not None and f["gate"] == "speaker_aim"
    assert "down" in f["detail"] or "away" in f["detail"]


def test_speaker_facing_listener_passes():
    scene = {"objects": [speaker(rot=(0, 90, 0)), listener()]}
    assert check_speaker_aims_at_listener(scene) is None


def test_no_speaker_no_check():
    assert check_speaker_aims_at_listener({"objects": [listener()]}) is None


def test_lights_present_in_sealed_scene():
    scene = {"objects": [speaker(rot=(0, 90, 0)), listener(),
                         {"name": "shell", "kind": "mesh"}]}
    f = check_lights_present(scene)
    assert f is not None and f["gate"] == "lights_present"
    scene["objects"].append({"name": "KeyA", "kind": "light"})
    assert check_lights_present(scene) is None


def test_camera_aims_at_subject():
    # camera forward from its rotation; subject = first speaker
    cam = {"name": "L", "kind": "camera", "position": [1.5, 2, 1.5],
           "forward": [1.0, 0.0, 0.0]}
    scene = {"objects": [speaker(rot=(0, 90, 0)), cam]}
    assert check_camera_aims_at_subject(scene) is None
    cam_bad = {"name": "L", "kind": "camera",
               "position": [1.5, 2, 1.5],
               "forward": [0.0, 0.0, -1.0]}
    scene_bad = {"objects": [speaker(rot=(0, 90, 0)), cam_bad]}
    f = check_camera_aims_at_subject(scene_bad)
    assert f is not None and f["gate"] == "camera_aim"


def test_battery_runs_all():
    v = run_tier1_audio({"objects": [speaker(), listener(),
                                     {"name": "shell", "kind": "mesh"}]})
    gates = [f["gate"] for f in v.failures]
    assert "speaker_aim" in gates and "lights_present" in gates
