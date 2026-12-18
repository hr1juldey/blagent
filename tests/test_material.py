"""MaterialSpec tests: visual+acoustic+semantic bound in one material,
8-band validation, bind round-trip, curated library load."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from blagent.contract.material import (OCTAVE_BANDS_HZ,  # noqa: E402
                                       MaterialSpec, load_library)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "materials_test.json"


def spec():
    return MaterialSpec(name="test_wall",
                        acoustic={"absorption_8band": [0.1] * 8},
                        semantic={"tags": ("wall",),
                                  "prompt_fragment": "a wall"})


def test_eight_bands_enforced():
    with pytest.raises(ValidationError):
        MaterialSpec(name="bad", acoustic={"absorption_8band": [0.1] * 7})


def test_absorption_range_enforced():
    with pytest.raises(ValidationError):
        MaterialSpec(name="bad",
                     acoustic={"absorption_8band": [1.5] + [0.1] * 7})


def test_visual_defaults_and_bounds():
    s = spec()
    assert 0.0 <= s.visual.roughness <= 1.0
    with pytest.raises(ValidationError):
        MaterialSpec(name="bad", visual={"roughness": 2.0},
                     acoustic={"absorption_8band": [0.1] * 8})


def test_bind_round_trip():
    s = spec()
    back = MaterialSpec.from_bind_json(s.bind_json())
    assert back == s
    assert len(back.acoustic.absorption_8band) == 8
    assert back.semantic.tags == ("wall",)


def test_octave_bands_shape():
    assert len(OCTAVE_BANDS_HZ) == 8
    assert OCTAVE_BANDS_HZ[0] == 62.5 and OCTAVE_BANDS_HZ[-1] == 8000.0


def test_library_loads_and_validates():
    lib = load_library(FIXTURE)
    assert len(lib) >= 6
    for name, m in lib.items():
        assert len(m.acoustic.absorption_8band) == 8
        assert 0.0 <= m.acoustic.scattering <= 1.0
        assert m.source != "unspecified"
        assert m.semantic.prompt_fragment


def test_library_binds_to_one_object():
    lib = load_library(FIXTURE)
    key = lib["concrete_block_coarse"].bind_key()
    assert key == "blagent.material"
    j = lib["concrete_block_coarse"].bind_json()
    back = MaterialSpec.from_bind_json(j)
    assert back.acoustic.absorption_8band[0] == 0.36
    assert back.visual.metallic == 0.0
