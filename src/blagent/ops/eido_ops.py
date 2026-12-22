"""Eido op implementations: every catalog eido.* op gets an honest binding.

Geometry verbs (box, cylinder, sphere, torus, plate, fin, gear, thread)
perform real scene mutations through the same store protocol _set_location
uses: a SceneStore is an OpContext (resolve/read/mutate).  A geometry op
creates a named object (the part name) via ctx.mutate with the op's spec
recorded under one 'eido' key — one mutation, so a plan snapshot+rollback
restores everything the plan touched.

Honesty law: if the store refuses to create the object (the fake's
KeyError / a bridge RefusalError), the op returns
{'ok': False, 'reason': ...} — it does not pretend it executed.

Declarative verbs (rig, joint, couple, drive, use, material, view,
check, expect, mirror, array, scatter, loft, bevel, hole, cut, join,
shell, inflate, subdivide) are validated against the catalog spec and
recorded as a declarative note when the store supports creation, or
returned as a documented unimplemented-but-validated result otherwise.

No impl imports bpy.
"""
from __future__ import annotations

from typing import Any, Optional

from ..contract.catalog import OpSpec
from .base import OpContext, OpRegistry

# The geometry verbs: their spec IS the object's measurable identity.
_GEOMETRY: dict[str, tuple[str, ...]] = {
    "box": ("x", "y", "z", "at"),
    "cylinder": ("r", "h", "at"),
    "sphere": ("r", "at"),
    "torus": ("R", "r", "at"),
    "plate": ("x", "y", "t", "at"),
    "fin": ("len", "wid", "thk", "n", "pitch", "at"),
    "gear": ("z", "m", "w", "at"),
    "thread": ("d", "pitch", "len", "at"),
}

_KIND_BY_VERB = {
    "box": "mesh", "cylinder": "mesh", "sphere": "mesh", "torus": "mesh",
    "plate": "mesh", "fin": "mesh", "gear": "mesh", "thread": "mesh",
    "mirror": "mesh", "array": "mesh", "scatter": "mesh", "loft": "mesh",
    "bevel": "mesh", "hole": "mesh", "cut": "mesh", "join": "mesh",
    "shell": "mesh", "inflate": "mesh", "subdivide": "mesh",
    "rig": "armature", "joint": "constraint", "couple": "constraint",
    "drive": "drive", "material": "material", "view": "camera",
    "use": "assignment", "check": "gate", "expect": "gate",
}


class EidoOp:
    """Validates args against the eido spec, then dispatches on verb shape."""

    def __init__(self, spec: OpSpec, verb: str):
        self.spec = spec
        self.verb = verb

    def run(self, ctx: OpContext, args: dict[str, Any]) -> dict[str, Any]:
        from .base import validate_args

        args = validate_args(self.spec, args)
        match self.verb:
            case v if v in _GEOMETRY:
                return self._geometry(ctx, v, args)
            case _:
                return self._declarative(ctx, args)

    # -- geometry: real creation mutation ----------------------------------
    def _geometry(self, ctx, verb: str, args: dict[str, Any]) -> dict[str, Any]:
        name = args.get("part") or f"eido_{verb}"
        record = {"kind": _KIND_BY_VERB[verb], "eido": {verb: {k: args[k]
                   for k in _GEOMETRY[verb] if args.get(k) is not None}},
                  "part": name}
        created = self._probe_create(ctx, name, record)
        if created is None:
            return {"ok": False, "reason": (
                f"eido.{verb}: scene store does not support object creation "
                f"('mutate' refused the '{name}' record); nothing executed")}
        # echo the spec back in the result so the eido_check predicate can
        # read z-facts from the plan journal (the drive law)
        return {"ok": True, "changed": [created], "created": name, "part": name,
                "eido": {verb: {k: args[k] for k in _GEOMETRY[verb]
                               if args.get(k) is not None}}}

    def _probe_create(self, ctx, name: str, record: dict[str, Any]) -> Optional[str]:
        """Materialize the object in the store; None when unsupported."""
        try:
            ctx.mutate(name, record)
        except Exception:
            # KeyError from the fake (no object creation), a RefusalError
            # from a live bridge, or anything else the store raises.
            return None
        return name

    # -- declarative: validated + recorded or documented unimplemented -----
    def _declarative(self, ctx, args: dict[str, Any]) -> dict[str, Any]:
        name = args.get("name") or args.get("part") or f"eido_{self.verb}"
        record = {"kind": _KIND_BY_VERB[self.verb],
                  "eido": {self.verb: dict(args)},
                  "status": "unimplemented-but-validated"}
        if self._probe_create(ctx, name, record) is not None:
            return {"ok": True, "changed": [name],
                    "note": f"eido.{self.verb}: validated and recorded declaratively "
                            f"(Blender effect unimplemented in this build)",
                    "eido": {self.verb: dict(args)}}
        return {"ok": False,
                "reason": f"eido.{self.verb}: validated, declarative effect "
                          f"unimplemented in this build"}


def build_eido_registry(registry: OpRegistry) -> OpRegistry:
    """Bind every catalog eido.<verb> spec to an EidoOp on *registry* in place."""
    for spec in registry.catalog.ops:
        if spec.family != "eido":
            continue
        verb = spec.name.removeprefix("eido.")
        registry.bind(EidoOp(spec, verb))
    return registry
