"""MaterialSpec — one material, three consumers (owner ruling 18 Dec).

"Bind visual material and audio material in the same way" — a single
Blender material object carries:
  visual   : the shader half (Blender renders it)
  acoustic : the sound half (absorption per octave band + scattering;
             the ray-traced audio lane shades sound energy with it)
  semantic : the generation half (tags + prompt fragment; the ComfyUI/
             Ideogram tier reads it when keyframing the material)

Acoustic VALUES are measured facts from the open databases (ODEON /
U-Hartford via CRAM / textbook tables). OWNER LAW (18 Dec): "Film is
the film, agent is agent" — blagent is the MAKER and must NOT consume
the film itself. The material LIBRARY (which materials, which values,
which location) belongs to the FILM's project (the vault), never to
this repo. This module carries only the general CONTRACT and the
load_library() READER that reads whatever library path the film's
project supplies. A tiny fixture under tests/ proves the mechanism.
"""
from __future__ import annotations

import json
from pathlib import Path


from pydantic import BaseModel, Field, field_validator

OCTAVE_BANDS_HZ = (62.5, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0,
                   8000.0)


class Visual(BaseModel, extra="forbid"):
    """Principled-BSDF-compatible shader parameters."""
    base_color: tuple[float, float, float] = (0.8, 0.8, 0.8)
    roughness: float = Field(0.5, ge=0.0, le=1.0)
    metallic: float = Field(0.0, ge=0.0, le=1.0)
    specular: float = Field(0.5, ge=0.0, le=1.0)


class Acoustic(BaseModel, extra="forbid"):
    """The sound material: 8 octave-band absorption coefficients and
    a scattering coefficient (sound shading knobs)."""
    absorption_8band: tuple[float, ...]
    scattering: float = Field(0.1, ge=0.0, le=1.0)

    @field_validator("absorption_8band")
    @classmethod
    def _eight_bands(cls, v):
        if len(v) != 8:
            raise ValueError("need exactly 8 octave bands (62.5..8k Hz)")
        for a in v:
            if not 0.0 <= a <= 1.0:
                raise ValueError(f"absorption {a} outside 0..1")
        return tuple(float(a) for a in v)


class Semantic(BaseModel, extra="forbid"):
    """What the generation tier needs: this material as words."""
    tags: tuple[str, ...] = ()
    prompt_fragment: str = ""


class MaterialSpec(BaseModel, extra="forbid"):
    name: str
    visual: Visual = Field(default_factory=Visual)
    acoustic: Acoustic
    semantic: Semantic = Semantic()
    source: str = "unspecified"

    def bind_key(self) -> str:
        """The custom-property key on a bpy material that carries the
        full spec as JSON (the binding: visual and audio live on the
        SAME Blender material object)."""
        return "blagent.material"

    def bind_json(self) -> str:
        return self.model_dump_json()

    @staticmethod
    def from_bind_json(text: str) -> "MaterialSpec":
        return MaterialSpec.model_validate(json.loads(text))


def load_library(path: Path) -> dict[str, MaterialSpec]:
    """Read the FILM'S material library (kept in the film project/
    vault — blagent never ships one; it only reads the path the
    caller gives)."""
    p = Path(path)
    if not p.exists():
        return {}
    raw = json.loads(p.read_text())
    return {m["name"]: MaterialSpec.model_validate(m)
            for m in raw["materials"]}


def steam_audio_material(spec: MaterialSpec) -> dict:
    """MaterialSpec's 8 octave bands (62.5..8k Hz) -> Steam Audio's
    3 bands (400 Hz, 2.5 kHz, 15 kHz). Fixed mapping, tested:
    low  = mean(62.5, 125, 250); mid = mean(500, 1k, 2k);
    high = mean(4k, 8k). Scattering passes through per band;
    transmission defaults to 0 (add when the film needs thin walls).
    The 8-band truth stays in MaterialSpec; this is the reduced
    engine view."""
    a = spec.acoustic.absorption_8band
    s = spec.acoustic.scattering
    return {
        "absorption": [round((a[0] + a[1] + a[2]) / 3, 6),
                       round((a[3] + a[4] + a[5]) / 3, 6),
                       round((a[6] + a[7]) / 2, 6)],
        "scattering": [s, s, s],
        "transmission": [0.0, 0.0, 0.0],
    }
