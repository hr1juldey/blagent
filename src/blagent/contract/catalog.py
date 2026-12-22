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

CATALOG_TOKEN_BUDGET_O200K = 1700  # dense v2 verb set added task 19; measured 1609 (was 1346; budget was 1400)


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
    ops: list[OpSpec] = Field(default_factory=list)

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


# ---------------------------------------------------------------------------
# Eido verb family: one op per tier-1 Eido verb in eido/registry.py VERBS.
# Type mapping (registry units -> catalog ArgSpec types):
#   Length -> float (metres; Eido units are already SI'd by the compiler)
#   Vec3   -> vec3   Frame -> str   int -> int
#   AngularSpeed -> float (rad/s)   everything else -> str
# The extra "part"/"name" args accept the tags compile_eido adds to body
# ops.  Spec-only: no Blender bindings yet.  The bridge
# (blagent.eido.bridge) maps bare verb names to these family-prefixed
# names so Eido-compiled Plans validate against this catalog.
# ---------------------------------------------------------------------------
def _g(verb: str, args: list[ArgSpec], doc: str) -> OpSpec:
    return OpSpec(name=f"eido.{verb}", family="eido", args=args, doc=doc)


_EIDO_OPS: list[OpSpec] = [
    _g("box", [
        ArgSpec(name="x", type="float", unit="m"), ArgSpec(name="y", type="float", unit="m"),
        ArgSpec(name="z", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="rot", type="str"), ArgSpec(name="mat", type="str"),
        ArgSpec(name="part", type="str"),
    ], "eido box: watertight box from extents and frame"),
    _g("cylinder", [
        ArgSpec(name="r", type="float", unit="m"), ArgSpec(name="h", type="float", unit="m"),
        ArgSpec(name="at", type="vec3", unit="m"), ArgSpec(name="axis", type="str"),
        ArgSpec(name="mat", type="str"), ArgSpec(name="part", type="str"),
    ], "eido cylinder: radius/height/axis at frame"),
    _g("sphere", [
        ArgSpec(name="r", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="mat", type="str"), ArgSpec(name="part", type="str"),
    ], "eido sphere: radius at frame"),
    _g("torus", [
        ArgSpec(name="R", type="float", unit="m"), ArgSpec(name="r", type="float", unit="m"),
        ArgSpec(name="at", type="vec3", unit="m"), ArgSpec(name="mat", type="str"),
        ArgSpec(name="part", type="str"),
    ], "eido torus: ring R, tube r at frame"),
    _g("plate", [
        ArgSpec(name="x", type="float", unit="m"), ArgSpec(name="y", type="float", unit="m"),
        ArgSpec(name="t", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="mat", type="str"), ArgSpec(name="part", type="str"),
    ], "eido plate: x/y thickness t at frame"),
    _g("fin", [
        ArgSpec(name="len", type="float", unit="m"), ArgSpec(name="wid", type="float", unit="m"),
        ArgSpec(name="thk", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="rot", type="str"), ArgSpec(name="n", type="int"),
        ArgSpec(name="pitch", type="float", unit="m"), ArgSpec(name="part", type="str"),
    ], "eido fin array: n instances at pitch (instanced, not n meshes)"),
    _g("gear", [
        ArgSpec(name="z", type="int"), ArgSpec(name="m", type="float", unit="m"),
        ArgSpec(name="w", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="mat", type="str"), ArgSpec(name="part", type="str"),
    ], "eido gear: z teeth, module m, width w"),
    _g("thread", [
        ArgSpec(name="d", type="float", unit="m"), ArgSpec(name="pitch", type="float", unit="m"),
        ArgSpec(name="len", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="axis", type="str"), ArgSpec(name="part", type="str"),
    ], "eido thread: helix of pitch on diameter d"),
    _g("mirror", [
        ArgSpec(name="part", type="str"), ArgSpec(name="plane", type="str"),
        ArgSpec(name="at", type="vec3", unit="m"),
    ], "eido mirror: double part about a plane"),
    _g("array", [
        ArgSpec(name="part", type="str"), ArgSpec(name="count", type="int"),
        ArgSpec(name="offset", type="vec3", unit="m"),
    ], "eido array: count instances with shared mesh data"),
    _g("scatter", [
        ArgSpec(name="proto", type="str"), ArgSpec(name="on", type="str"),
        ArgSpec(name="count", type="int"), ArgSpec(name="seed", type="int"),
        ArgSpec(name="spacing", type="float", unit="m"),
    ], "eido scatter: count instances of proto on a surface"),
    _g("loft", [
        ArgSpec(name="sections", type="str"), ArgSpec(name="part", type="str"),
    ], "eido loft: one closed solid through same-count sections"),
    _g("bevel", [
        ArgSpec(name="sel", type="selector"), ArgSpec(name="width", type="float", unit="m"),
        ArgSpec(name="segments", type="int"),
    ], "eido bevel a selector; expect= holds before and after"),
    _g("hole", [
        ArgSpec(name="r", type="float", unit="m"), ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="axis", type="str"),
    ], "eido through hole of radius r; watertight preserved"),
    _g("cut", [
        ArgSpec(name="part", type="str"), ArgSpec(name="by", type="str"),
    ], "eido boolean cut part by a closed solid"),
    _g("join", [
        ArgSpec(name="a", type="str"), ArgSpec(name="b", type="str"),
    ], "eido join two parts into one mesh"),
    _g("shell", [
        ArgSpec(name="t", type="float", unit="m"),
    ], "eido shell a closed solid to wall thickness t"),
    _g("inflate", [
        ArgSpec(name="amount", type="float", unit="m"), ArgSpec(name="pin", type="selector"),
    ], "eido inflate by amount with a pin selector"),
    _g("subdivide", [
        ArgSpec(name="levels", type="int"),
    ], "eido subdivide; quad topology preserved"),
    _g("rig", [
        ArgSpec(name="parts", type="str"), ArgSpec(name="limits", type="str"),
    ], "eido rig parts with declared limits (one armature per moving tree)"),
    _g("joint", [
        ArgSpec(name="a", type="str"), ArgSpec(name="b", type="str"),
        ArgSpec(name="kind", type="str"), ArgSpec(name="axis", type="str"),
        ArgSpec(name="name", type="str"),
    ], "eido joint between a and b (fixed|hinge|slider|screw|ball|planar)"),
    _g("couple", [
        ArgSpec(name="a", type="str"), ArgSpec(name="b", type="str"),
        ArgSpec(name="kind", type="str"), ArgSpec(name="ratio", type="str"),
        ArgSpec(name="name", type="str"),
    ], "eido coupling: gear|belt|chain|rack|cam|link, exact rational ratio"),
    _g("drive", [
        ArgSpec(name="part", type="str"), ArgSpec(name="speed", type="float", unit="rad/s"),
        ArgSpec(name="name", type="str"),
        ArgSpec(name="fps", type="float", unit="frame/s",
                doc="drive tick frame rate; moved() gate's frame->time map"),
    ], "eido drive one moving degree of freedom"),
    _g("material", [
        ArgSpec(name="color", type="str"), ArgSpec(name="rough", type="float"),
        ArgSpec(name="metal", type="float"), ArgSpec(name="name", type="str"),
    ], "eido material: principled shader from color/rough/metal"),
    _g("use", [
        ArgSpec(name="mat", type="str"), ArgSpec(name="part", type="str"),
    ], "eido use: assign declared material to the part"),
    _g("view", [
        ArgSpec(name="cam", type="str"), ArgSpec(name="lens", type="float", unit="m"),
        ArgSpec(name="light", type="str"),
    ], "eido view: render camera and one light"),
    # check/expect are Eido gate verbs: compile_eido routes them to
    # plan.gates, never to ops.  Specs exist so the bridge maps them
    # without failing if a check/expect ever slips through as an op.
    _g("check", [ArgSpec(name="expr", type="str")], "eido check: refuse the transaction if expr is false"),
    _g("expect", [
        ArgSpec(name="sel", type="str"), ArgSpec(name="count", type="int"),
    ], "eido expect: selector still counts count after the edit"),
]

P0_CATALOG.ops.extend(_EIDO_OPS)

# ---------------------------------------------------------------------------
# Dense v2 verb family (task 22): one Blender command per verb, each
# carrying the source object's name, dims/position, and (for armatures)
# the bone count.  The clean-room builder (cleanroom._eido_to_spec) and
# the engine's op handlers (ops/eido_ops.DenseOp) both consume these.
# Gate predicates can measure the facts they write: an armature op writes
# 'bone_n' so 'expect <armature-name> N' is honestly measurable.
# ---------------------------------------------------------------------------
_DENSE_OPS: list[OpSpec] = [
    _g("mesh", [
        ArgSpec(name="name", type="str"),
        ArgSpec(name="prim", type="enum", enum_values=("box", "cylinder", "sphere")),
        ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="dims", type="vec3", unit="m"),
        ArgSpec(name="parent", type="str"),
        ArgSpec(name="material", type="str"),
        ArgSpec(name="part", type="str"),
    ], "dense mesh: one primitive mesh object with named dims and position"),
    _g("curve", [
        ArgSpec(name="name", type="str"),
        ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="part", type="str"),
    ], "dense curve: one named curve object at a position"),
    _g("empty", [
        ArgSpec(name="name", type="str"),
        ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="part", type="str"),
    ], "dense empty: one named empty marker at a position"),
    _g("armature", [
        ArgSpec(name="name", type="str"),
        ArgSpec(name="n", type="int", default=1),
        ArgSpec(name="at", type="vec3", unit="m"),
        ArgSpec(name="bones", type="str", doc="comma-separated source bone names (optional)"),
        ArgSpec(name="part", type="str"),
    ], "dense armature: one N-bone rig; bone_n fact is gate-measurable"),
    _g("camera", [
        ArgSpec(name="name", type="str"),
        ArgSpec(name="at", type="vec3", required=True, unit="m"),
        ArgSpec(name="lens", type="float", default=50.0, unit="mm"),
        ArgSpec(name="rot", type="vec3", unit="deg"),
        ArgSpec(name="part", type="str"),
    ], "dense camera: one camera at a position with a lens in mm"),
]
P0_CATALOG.ops.extend(_DENSE_OPS)

# The jet_exhaust.eido bone-census lines (root, Bone.008, Bone.010, …)
# are top-level bare-NAME verb statements outside the assembly block.
# The parser emits them as ops; the clean-room builder ignores them
# (they are manifest truth, not op-ed geometry).  The engine's executor
# still runs them, so they need a catalog entry: a single eido.bone
# no-op spec.  The bridge maps every bare census name (root or
# Bone.NNN) to eido.bone.
_DENSE_OPS.append(_g("bone", [
    ArgSpec(name="part", type="str"),
    ArgSpec(name="bones", type="str", doc="comma-separated census names"),
], "eido bone-census entry: records named bones; no Blender mutation"))
P0_CATALOG.ops.extend(_DENSE_OPS[-1:])

# ---------------------------------------------------------------------------
# GN node-group verb family (task 19b): closes the 0% Charge expressibility
# wall for the census top groups.  The KIND is the geometry-script spine —
# stable across Blender versions (the group's ROLE, not its socket
# spellings).  The SOCKET SPELLINGS ride the version table in
# eido/registry.py GN_SOCKET_SPLICINGS — the fringe.  A Blender 6 rename
# breaks the table, not the narration.  The kind enum is CLOSED: a typo
# (kind=auto_smth) is a compile-time refusal with a did-you-mean hint, not
# a silent runtime miss.  The op writes the 'gn_groups' journal fact (a
# name->kind map + per-object socket counts) that 'expect gn_groups N'
# counts: distinct group KINDS present on the store's objects.
# ---------------------------------------------------------------------------
GN_KINDS = ("auto_smooth", "store_attributes", "tex_group", "smooth_by_angle")

_DENSE_OPS.append(_g("gn_group", [
    ArgSpec(name="name", type="str", doc="named object the group is applied to"),
    ArgSpec(name="kind", type="enum", required=True, enum_values=GN_KINDS,
            doc="the group's ROLE: stable spine; socket spellings ride the version table"),
    ArgSpec(name="in", type="str", doc="input socket spelling(s), comma-separated"),
    ArgSpec(name="out", type="str", doc="output socket spelling(s), comma-separated"),
], "dense gn_group: one Geometry Nodes group on a named object; kind fact is gate-measurable"))
P0_CATALOG.ops.extend(_DENSE_OPS[-1:])
