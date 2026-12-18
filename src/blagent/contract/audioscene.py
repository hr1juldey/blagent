"""The AudioScene contract: the Blender scene as the audio render
engine sees it. Exported by the bridge op `audio.export_scene`
(depsgraph meshes, MaterialSpec absorption via the SAME
blagent.material custom property, speakers as sources, camera as
listener). Consumed by the engines OUTSIDE the repo (Steam Audio in
blvoice via ctypes, pyroomacoustics, the numpy CI kernel).
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, field_validator


class Material3(BaseModel, extra="forbid"):
    """Steam Audio's 3-band material view of a MaterialSpec."""
    name: str
    absorption: tuple[float, float, float]
    scattering: tuple[float, float, float]
    transmission: tuple[float, float, float] = (0.0, 0.0, 0.0)

    @field_validator("absorption", "scattering", "transmission")
    @classmethod
    def _three(cls, v):
        if len(v) != 3:
            raise ValueError("exactly 3 bands (400Hz/2.5k/15k)")
        for x in v:
            if not 0.0 <= x <= 1.0:
                raise ValueError(f"coefficient {x} outside 0..1")
        return tuple(float(x) for x in v)


class AudioMesh(BaseModel, extra="forbid"):
    name: str
    vertices: list[tuple[float, float, float]]
    triangles: list[tuple[int, int, int]]
    material: Material3

    @field_validator("vertices")
    @classmethod
    def _verts(cls, v):
        if not v:
            raise ValueError("empty mesh")
        for p in v:
            if len(p) != 3:
                raise ValueError("vertex must be xyz")
        return [tuple(float(c) for c in p) for p in v]

    @field_validator("triangles")
    @classmethod
    def _tris(cls, v, info):
        n_verts = len(info.data.get("vertices", []))
        for t in v:
            if len(t) != 3:
                raise ValueError("triangle must be 3 indices")
            for i in t:
                if not 0 <= i < n_verts:
                    raise ValueError(
                        f"triangle index {i} out of vertex range")
        return [tuple(int(i) for i in t) for t in v]


class AudioSource(BaseModel, extra="forbid"):
    name: str
    position: tuple[float, float, float]


class AudioListener(BaseModel, extra="forbid"):
    position: tuple[float, float, float]
    forward: tuple[float, float, float]
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)

    @field_validator("forward", "up")
    @classmethod
    def _unit(cls, v):
        n = sum(c * c for c in v) ** 0.5
        if abs(n - 1.0) > 1e-3:
            raise ValueError("forward/up must be unit vectors")
        return tuple(float(c) for c in v)


class AudioScene(BaseModel, extra="forbid"):
    meshes: list[AudioMesh]
    sources: list[AudioSource]
    listener: AudioListener
    fps: float = 24.0
    frame: int = 1

    def dump(self, path):
        Path(path).write_text(self.model_dump_json(exclude_none=True))

    @staticmethod
    def load(path) -> "AudioScene":
        return AudioScene.model_validate(
            json.loads(Path(path).read_text()))
