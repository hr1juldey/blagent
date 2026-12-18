"""AudioScene contract tests (T4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from blagent.contract.audioscene import (AudioScene,  # noqa: E402
                                         AudioListener, AudioMesh,
                                         AudioSource, Material3)


def mesh():
    return AudioMesh(name="wall",
                     vertices=[[0, 0, 0], [4, 0, 0], [4, 4, 0],
                               [0, 4, 0]],
                     triangles=[[0, 1, 2], [0, 2, 3]],
                     material=Material3(
                         name="concrete", absorption=[0.1, 0.2, 0.3],
                         scattering=[0.1, 0.1, 0.1],
                         transmission=[0.0, 0.0, 0.0]))


def scene():
    return AudioScene(
        meshes=[mesh()],
        sources=[AudioSource(name="Voice1", position=[1, 2, 1.5])],
        listener=AudioListener(position=[7, 2, 1.5],
                               forward=[1, 0, 0], up=[0, 0, 1]))


def test_mesh_validation():
    with pytest.raises(ValidationError):
        AudioMesh(name="bad", vertices=[[0, 0], [1, 0]],
                  triangles=[[0, 1]], material={})
    with pytest.raises(ValidationError):
        AudioMesh(name="bad", vertices=[[0, 0, 0]],
                  triangles=[[0, 1, 2]], material={})


def test_listener_unit_vectors():
    with pytest.raises(ValidationError):
        AudioListener(position=[0, 0, 0], forward=[2, 0, 0],
                      up=[0, 0, 1])


def test_round_trip(tmp_path):
    p = tmp_path / "s.json"
    scene().dump(p)
    back = AudioScene.load(p)
    assert back == scene()
    assert back.meshes[0].material.absorption == (0.1, 0.2, 0.3)


def test_material3_bands():
    with pytest.raises(ValidationError):
        Material3(name="x", absorption=[0.1, 0.2],
                  scattering=[0, 0, 0], transmission=[0, 0, 0])
    with pytest.raises(ValidationError):
        Material3(name="x", absorption=[1.5, 0.2, 0.2],
                  scattering=[0, 0, 0], transmission=[0, 0, 0])
