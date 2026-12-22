"""Eido -> executor bridge.

compile_eido emits Plans with bare Eido verb names (``gear``, ``use``,
``material`` ...) and gate strings like
``check.period(mins)==3600.0.period(mins)==3600.0``.  The executor only
knows the catalog (``contract.catalog.P0_CATALOG``) and its gate packs, so
this module bridges the two.  eido/ (pair 1's frozen contract) is only
READ here, never modified.

  bridge_plan(plan)   ->  a new Plan whose ops carry family-prefixed names
                          (``eido.gear`` ...) so every op validates against
                          the catalog's eido verb family (family='eido').
  bridge_gate(entry)  ->  GateBridgeResult: GateSpecs where a real
                          GateEngine predicate exists, else an honest
                          refusal listing the unimplemented gate forms.
  bridge_gates(plan)  ->  GateBridgeResult over all of plan.gates.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from ..contract.catalog import P0_CATALOG
import re as _re
from ..contract.common import ExitCode, Refusal
from ..contract.gates import GateSpec, Severity
from ..contract.plan import Op as PlanOp, Plan
from .registry import GATE_FORMS, _EIDO_VERBS, _verb_arg_types

__all__ = [

    "GATE_FORM_RE",
    "EIDO_VERB_NAMES",
    "gate_predicate",
    "GateBridgeResult",
    "bridge_gate",
    "bridge_gates",
    "bridge_plan",
]

# ---------------------------------------------------------------------------
# catalog side (deliverable 1)
# ---------------------------------------------------------------------------
EIDO_FAMILY = "eido"

#: OpSpec names available to the bridge, one per Eido verb (the eido verb
#: family added to P0_CATALOG in contract/catalog.py).
EIDO_VERB_NAMES: dict[str, str] = {verb: f"eido.{verb}" for verb in _EIDO_VERBS}

#: Dense v2 verb family (task 22): bare verb names the rewritten machine
#: narrations use, and their catalog spec names.  These ops pass through
#: the bridge unmapped (they are not in the registry's 37-verb set), so
#: _bridge_plan maps them to their eido.<name> spec and filters args to
#: the keys the spec knows.  A bare NAME with a hyphen in the source
#: (WGT-Armature_Bone.009) is tokenized as NAME(NAME)NAME and the parser
#: re-joins it into a single bare ref; its noise key is stripped here.
_DENSE_MAP: dict[str, str] = {
    "mesh": "eido.mesh",
    "curve": "eido.curve",
    "empty": "eido.empty",
    "armature": "eido.armature",
    "camera": "eido.camera",
    # the dense material header form: `material NAME = metal(color=...)`
    # compiles to op name "material.define" (the assign path in compile.py)
    "material.define": "eido.material",
    # GN node-group verb (task 19b): the dense gn_group op
    "gn_group": "eido.gn_group",
}

# The jet_exhaust bone-census lines are top-level bare-NAME statements
# ('root', 'Bone.NNN').  They are manifest truth, not op-ed geometry:
# the clean-room builder ignores them.  The engine still runs them, so
# they map to a single no-op spec.  The regex matches any bare census
# name that is not a known dense verb and not already in _EIDO_VERBS.
_CENSUS_RE = _re.compile(r"^(root|Bone\.\d+)$")


def _bone_filter_args(args: dict) -> dict:
    """Strip noise keys from a bone-census op, keeping 'part' when present.

    The census lines ride the full bone list as bare-name args
    ('root' -> {Direction, Controller, Bone, ...}).  All bare-name keys
    collapse to their names as a comma-separated string in 'bones'; the
    eido.bone op handler records it.  Identical census lines then have
    identical args, so the duplicate-op law still applies normally."""
    bones = sorted(k for k, v in args.items() if v is None)
    return {"part": args.get("part", ""), "bones": ",".join(bones)}


def _dense_filter_args(verb: str, args: dict) -> dict:
    """Strip noise keys from dense-verb args, keeping only the keys the
    eido.<verb> spec declares (plus _EXTRA_ARGS).  Casts int-typed args
    from whole-valued floats (Eido compiles every numeral to float)."""
    spec_name = _DENSE_MAP.get(verb)
    if spec_name is None:
        return args
    spec = P0_CATALOG.get(spec_name)
    if spec is None:
        return args
    known = {a.name for a in spec.args} | set(_EXTRA_ARGS)
    arg_types = {a.name: a.type for a in spec.args}
    out: dict = {}
    for k, v in args.items():
        if k not in known:
            continue
        if arg_types.get(k) == "int" and isinstance(v, float) and v.is_integer():
            v = int(v)
        out[k] = v
    return out

#: Args the compiler adds on top of the registry (part tagging on body
#: ops, statement names on joint/couple/drive/material).
_EXTRA_ARGS = ("part", "name")


def _bridge_args(verb: str, args: dict) -> dict:
    """Normalise op args to the catalog's eido.<verb> spec.

    Keep every arg the spec knows: registry-declared args plus the
    bridge extras (_EXTRA_ARGS).  Drop anything else — the frozen
    compiler can emit stray keys (parser-artefact params, bare names)
    that would make validate_args refuse the whole plan.  Int-typed
    registry args are cast: Eido compiles every literal to a float, so
    a whole-valued 8.0 becomes 8 to satisfy the int check.
    """
    types = _verb_arg_types().get(verb, {})
    known = set(types) | set(_EXTRA_ARGS)
    out = {}
    for k, v in args.items():
        if k not in known:
            continue
        if types.get(k) == "int" and isinstance(v, float) and v.is_integer():
            v = int(v)
        if k in types and types[k] == "int" and isinstance(v, bool):
            v = int(v)
        if isinstance(v, dict):
            # compiler artefact: a bare ref / scalar wrap / call dict —
            # collapse to the value the catalog sees.  A genuine Eido call
            # ({"call": ref, "args": ...}) carries its structure into the
            # str arg as-is; the binding implementation interprets it.
            val = v.get("value") if set(v.keys()) <= {"value", "ref"} else None
            if val is not None and "call" not in v:
                v = val
        out[k] = v
    return out


def bridge_plan(plan: Plan) -> Plan:
    """Return a copy of *plan* whose ops validate against P0_CATALOG.

    Bare Eido verb names map to their ``eido.<verb>`` catalog form; ops
    that are already family-prefixed (``material.define`` from the
    compiler's assign path, ``scene.new``) pass through unchanged, and
    their args are left as-is.  Gate strings are NOT rewritten here —
    use bridge_gates() for those.

    Dense v2 verbs (mesh/curve/empty/armature/camera/material.define)
    are mapped to their eido.<name> spec and their args are filtered to
    the keys the spec declares — the parser emits noise keys (a bare
    NAME whose value is a hyphenated object name tokenizes as
    NAME-NAME and the parser re-joins it, but the bare ref's key
    survives in args) that would make validate_args refuse the op.

    Bone-census names ('root', 'Bone.NNN' — the jet_exhaust top-level
    manifest-truth lines) map to eido.bone, a no-op spec that records
    the bone name without a Blender mutation."""
    ops = []
    for op in plan.ops:
        if op.op in _EIDO_VERBS:
            ops.append(PlanOp(op=EIDO_VERB_NAMES[op.op],
                              args=_bridge_args(op.op, op.args),
                              when=op.when))
        elif op.op in _DENSE_MAP:
            ops.append(PlanOp(op=_DENSE_MAP[op.op],
                              args=_dense_filter_args(op.op, op.args),
                              when=op.when))
        elif _CENSUS_RE.match(op.op):
            ops.append(PlanOp(op="eido.bone",
                              args=_bone_filter_args(op.args),
                              when=op.when))
        else:
            ops.append(op)
    return Plan(
        intent=plan.intent,
        ops=ops,
        gates=plan.gates,
        frame_range=plan.frame_range,
        allow_save=plan.allow_save,
    )


# ---------------------------------------------------------------------------
# Gate bridging (deliverable 2)
# ---------------------------------------------------------------------------
# Gate strings compile_eido emits (see _gate_name in compile.py):
#   "check.<flat>.<flat>"   e.g. check.period(mins)==3600.0.period(mins)==3600.0
#   "expect.<sel>==<count>" e.g. expect.faces==40
#
# Both forms have real GateEngine predicates:
#   check.*  -> 'eido_check'  (engine/eido_predicates.py): measures the
#               period/velocity equality deviation from the store's plan
#               journal (drive law: period(part) = 3600s * z/z_s); a true
#               equality measures 0.0 -> PASS, a false one the gap -> FAIL.
#   expect.* -> 'mesh_expect_count' (engine/gates.py)
GATE_FORM_RE = re.compile(r"^(check|expect)\.(.+)$")

# predicate ids that exist in engine/gates.py (eido_check registered by
# default on the GateEngine) for Eido forms
_PREDICATE_BY_FORM = {"check": "eido_check", "expect": "mesh_expect_count"}


def gate_predicate(gate_entry: str) -> Optional[str]:
    """Predicate id for an Eido gate string, or None when unimplemented."""
    m = GATE_FORM_RE.match(gate_entry)
    if m is None:
        return None
    return _PREDICATE_BY_FORM.get(m.group(1))


@dataclass(frozen=True)
class GateBridgeResult:
    """Outcome of bridging Eido gate strings.

    Either GateSpecs ready for the GateEngine (all forms implemented) or
    a typed Refusal listing the unimplemented forms (honest refusal).
    Never both: a plan with ANY unimplemented gate is refused whole,
    because a partially-bridged gate set would change what the engine
    measures.
    """

    specs: tuple[GateSpec, ...] = ()
    refusal: Optional[Refusal] = None
    unimplemented: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.refusal is None


def _implemented_forms() -> tuple[str, ...]:
    return tuple(f for f in GATE_FORMS if gate_predicate(f"__probe__.{f}") is not None)


def _unimplemented_forms() -> tuple[str, ...]:
    return tuple(f for f in GATE_FORMS if gate_predicate(f"__probe__.{f}") is None)


def bridge_gate(entry: str) -> GateBridgeResult:
    """Translate one Eido gate string into a GateSpec or a refusal."""
    m = GATE_FORM_RE.match(entry)
    if m is None:
        return GateBridgeResult(
            refusal=Refusal(
                code=ExitCode.INVALID,
                op="plan.gates",
                path=entry,
                message=f"gate '{entry}' is not an Eido gate form (check.* / expect.*)",
                fix=f"Eido gate forms: {'; '.join(f'{k}: {v}' for k, v in GATE_FORMS.items())}",
            ),
            unimplemented=(entry,),
        )
    form, rest = m.group(1), m.group(2)
    pred = _PREDICATE_BY_FORM.get(form)
    if pred is not None:
        spec = GateSpec(
            name=f"eido.{form}",
            pack="eido-checks",
            pack_version=1,
            predicate=pred,
            severity=Severity.WARN,
            args={"entry": entry, "form": form, "expr": rest},
            provenance="Eido gate bridged into the engine; WARN until it "
                       "has catch history (G7).",
        )
        return GateBridgeResult(specs=(spec,))
    return GateBridgeResult(
        refusal=Refusal(
            code=ExitCode.INVALID,
            op="plan.gates",
            path=entry,
            message=(
                f"Eido gate form '{form}' is unimplemented: engine/gates.py "
                f"has no predicate that measures '{entry}'"
            ),
            fix=(
                f"implemented gate forms: {', '.join(_implemented_forms())}; "
                f"unimplemented: {', '.join(_unimplemented_forms())}"
            ),
        ),
        unimplemented=(entry,),
    )


def bridge_gates(plan: Plan) -> GateBridgeResult:
    """Bridge every gate on an Eido-compiled Plan; refuse on any unimplemented."""
    specs = []
    unimpl: list[str] = []
    for entry in plan.gates:
        r = bridge_gate(entry)
        if r.refusal is not None:
            unimpl.extend(r.unimplemented)
        else:
            specs.extend(r.specs)
    if unimpl:
        uniq = tuple(dict.fromkeys(unimpl))
        return GateBridgeResult(
            refusal=Refusal(
                code=ExitCode.INVALID,
                op="plan.gates",
                path=", ".join(uniq),
                message=(
                    f"{len(uniq)} Eido gate form(s) unimplemented; "
                    f"the bridge refuses the plan: {', '.join(uniq)}"
                ),
                fix=(
                    f"implemented gate forms: {', '.join(_implemented_forms())}; "
                    f"unimplemented: {', '.join(_unimplemented_forms())}"
                ),
            ),
            unimplemented=uniq,
        )
    return GateBridgeResult(specs=tuple(specs))
