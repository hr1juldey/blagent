"""Declarative op catalog (DSH shape): the model-facing vocabulary.

The catalog is DATA: names, families, arg schemas, valid enum values.
It is exported as compact JSON for token-budget measurement — the
900-token surface budget is a TEST, not a hope (SD §3).
Implementations live in blagent.ops and are bound by name.
"""
from __future__ import annotations

import json
from typing import Any, Optional, Sequence

from pydantic import Field

from .common import StrictModel

CATALOG_TOKEN_BUDGET_O200K = 900  # sculta's measured MCP budget


class ArgSpec(StrictModel):
    name: str
    type: str = Field(description="float | int | str | bool | vec3 | enum | selector")
    required: bool = False
    default: Any = None
    enum_values: Sequence[str] = Field(default_factory=tuple)
    range: Optional[Sequence[float]] = None  # [min, max]
    unit: Optional[str] = None               # "m", "deg", "frame"
    doc: str = Field(default="", max_length=80)


class OpSpec(StrictModel):
    """One allowlisted operation. No free Python crosses the wire."""

    name: str = Field(description="'family.action', e.g. 'transform.set_location'")
    family: str
    args: Sequence[ArgSpec] = Field(default_factory=list)
    outputs: Sequence[str] = Field(default_factory=tuple)
    doc: str = Field(default="", max_length=120)
    reads: bool = False      # pure read path (ask): never mutates
    writes: bool = True


class OpCatalog(StrictModel):
    ops: Sequence[OpSpec] = Field(default_factory=list)

    def names(self) -> list[str]:
        return [o.name for o in self.ops]

    def families(self) -> list[str]:
        return sorted({o.family for o in self.ops})

    def get(self, name: str) -> Optional[OpSpec]:
        for o in self.ops:
            if o.name == name:
                return o
        return None

    def compact_json(self) -> str:
        """The wire form an agent loads: name + one-line doc + args."""
        return json.dumps(
            [
                {
                    "op": o.name,
                    "doc": o.doc,
                    "args": [
                        {
                            a.name: a.type
                            + (f" enum:{'|'.join(a.enum_values)}" if a.enum_values else "")
                            + (f" {a.range}" if a.range else "")
                        }
                        for a in o.args
                    ],
                }
                for o in self.ops
            ],
            separators=(",", ":"),
        )

    def approx_tokens(self) -> int:
        return len(self.compact_json()) // 4  # rough o200k estimate


# ---------------------------------------------------------------------------
# P0 catalog: the first op families (specs only; impls bind in blagent.ops)
# ---------------------------------------------------------------------------
P0_CATALOG = OpCatalog(
    ops=[
        OpSpec(
            name="scene.new",
            family="scene",
            doc="fresh empty scene; refuses if unsaved work exists",
            args=[ArgSpec(name="factory", type="bool", default=False)],
        ),
        OpSpec(
            name="object.add_primitive",
            family="object",
            doc="add a parametric primitive mesh",
            args=[
                ArgSpec(
                    name="kind",
                    type="enum",
                    required=True,
                    enum_values=("cube", "sphere", "cylinder", "plane", "cone", "ico"),
                ),
                ArgSpec(name="name", type="str"),
                ArgSpec(name="size", type="float", default=1.0, range=[0.001, 1000.0], unit="m"),
                ArgSpec(name="location", type="vec3", default=[0.0, 0.0, 0.0], unit="m"),
            ],
        ),
        OpSpec(
            name="transform.set_location",
            family="transform",
            doc="set world location of selector-resolved objects",
            args=[
                ArgSpec(name="target", type="selector", required=True),
                ArgSpec(name="location", type="vec3", required=True, unit="m"),
                ArgSpec(name="frame", type="int"),
            ],
        ),
        OpSpec(
            name="transform.set_rotation_euler",
            family="transform",
            doc="set euler rotation in degrees",
            args=[
                ArgSpec(name="target", type="selector", required=True),
                ArgSpec(name="rotation", type="vec3", required=True, unit="deg"),
                ArgSpec(name="frame", type="int"),
            ],
        ),
        OpSpec(
            name="material.set_input",
            family="material",
            doc="set one Principled BSDF input; refuses unknown input names",
            args=[
                ArgSpec(name="target", type="selector", required=True),
                ArgSpec(
                    name="input",
                    type="enum",
                    required=True,
                    enum_values=("base_color", "metallic", "roughness", "alpha", "emission_color"),
                ),
                ArgSpec(name="value", type="float", required=True, range=[0.0, 1.0]),
            ],
        ),
        OpSpec(
            name="camera.add",
            family="camera",
            doc="add camera at position aimed at target (CameraSheet seed)",
            args=[
                ArgSpec(name="name", type="str"),
                ArgSpec(name="location", type="vec3", required=True, unit="m"),
                ArgSpec(name="target", type="vec3", required=True, unit="m"),
                ArgSpec(name="focal_mm", type="float", default=50.0, range=[1.0, 1000.0]),
            ],
        ),
        OpSpec(
            name="light.add",
            family="light",
            doc="add point/area light with energy in watts",
            args=[
                ArgSpec(
                    name="kind",
                    type="enum",
                    required=True,
                    enum_values=("point", "area", "spot", "sun"),
                ),
                ArgSpec(name="name", type="str"),
                ArgSpec(name="location", type="vec3", required=True, unit="m"),
                ArgSpec(name="energy", type="float", default=100.0, range=[0.0, 1000000.0], unit="W"),
            ],
        ),
        OpSpec(
            name="observe.digest",
            family="observe",
            doc="return digest summary or object observation (delta-first)",
            reads=True,
            writes=False,
            args=[
                ArgSpec(name="level", type="enum", default="scene", enum_values=("scene", "object")),
                ArgSpec(name="target", type="selector"),
            ],
        ),
        OpSpec(
            name="render.still",
            family="render",
            doc="milestone render: ONE frame, low samples by default",
            args=[
                ArgSpec(name="camera", type="selector"),
                ArgSpec(name="frame", type="int", default=1),
                ArgSpec(name="samples", type="int", default=32, range=[1, 4096]),
                ArgSpec(name="out", type="str", required=True),
            ],
        ),
    ]
)
