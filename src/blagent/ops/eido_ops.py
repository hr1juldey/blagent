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
        # A gear object is a mesh: record its tooth count so kind-counting
        # gates can distinguish it from other mesh objects.  Without this,
        # 'expect mesh 8' on the clock cannot tell the 8 gears apart from
        # any other mesh objects the scene might carry.
        if verb == "gear":
            record["teeth"] = int(args.get("z", 0))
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
        # For the 'use' verb on an existing object: preserve the original
        # kind (e.g. a gear object keeps kind 'gear') and only add the
        # material-assignment fact.  Without this, the gear objects in
        # the clock lose their kind and 'expect mesh 8' cannot count them.
        if self.verb == "use":
            try:
                existing = ctx.read(name)
            except Exception:
                existing = None
            if existing is not None:
                # object already exists: add the use fact without overwriting kind
                record = {"eido": {"use": dict(args)},
                          "status": "unimplemented-but-validated"}
            else:
                record = {"kind": _KIND_BY_VERB["use"],
                          "eido": {"use": dict(args)},
                          "status": "unimplemented-but-validated"}
        else:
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


# Dense v2 verb families (task 22): one Blender command per verb.  The
# op handlers write the same facts the clean-room builder builds (mesh
# dims/prim/position, N-bone armature, named material, camera lens),
# and the journal's op results carry those facts so gate predicates can
# measure them (bone_n for 'expect <armature> N', dims for mesh fact
# checks, lens for camera).
_DENSE_VERBS = frozenset(("mesh", "curve", "empty", "armature", "camera", "bone", "gn_group"))


class DenseOp:
    """Real creation op for the dense v2 verb family.

    Writes the scene facts a gate predicate can measure directly to the
    store (not a 'unimplemented-but-validated' note): mesh objects carry
    their dims/prim/position, armature objects carry their bone count
    (bone_n), curve/empty objects carry their kind/position, and
    camera objects carry their lens.  The journal's op results
    (store.last_journal['results']) echo the same facts so a gate
    predicate can measure them without a live Blender session."""

    def __init__(self, spec: OpSpec, verb: str):
        self.spec = spec
        self.verb = verb

    def run(self, ctx: OpContext, args: dict[str, Any]) -> dict[str, Any]:
        from .base import validate_args
        args = validate_args(self.spec, args)
        name = args.get("name") or f"eido_{self.verb}"
        record = self._record(args)
        try:
            ctx.mutate(name, record)
        except Exception:
            return {"ok": False, "reason": (
                f"eido.{self.verb}: scene store refused creation of '{name}'")}
        return {"ok": True, "changed": [name], "created": name, **record}

    def _record(self, args: dict[str, Any]) -> dict[str, Any]:
        at = args.get("at") or [0.0, 0.0, 0.0]
        match self.verb:
            case "mesh":
                rec = {"kind": "mesh",
                        "dims": args.get("dims") or [0.1, 0.1, 0.1],
                        "prim": args.get("prim") or "box",
                        "location": at}
                # task 39: a dense mesh op may name the primitive it wants;
                # 'gear' is a real geometry verb, not just a label — carry
                # the teeth count into the record so the geometry builder
                # (cleanroom._make_mesh) can cut actual teeth, and the
                # reader's census can measure tooth count, not just kind.
                if (args.get("prim") or "").lower() == "gear" and args.get("z"):
                    rec["teeth"] = int(args["z"])
                return rec
            case "curve":
                return {"kind": "curve", "location": at}
            case "empty":
                return {"kind": "empty", "location": at}
            case "armature":
                n = int(args.get("n", 1))
                return {"kind": "armature", "bone_n": n,
                        "bones": args.get("bones", ""),
                        "location": at}
            case "camera":
                return {"kind": "camera",
                        "lens_mm": float(args.get("lens", 50.0)),
                        "location": at,
                        "rot": args.get("rot")}
            case "gn_group":
                # The GN node-group fact: the object's group KIND (the spine)
                # plus its socket counts (the fringe fact the gate measures).
                # The kind enum is closed (catalog); a typo is a compile-time
                # refusal, not a silent runtime miss.  The journal fact
                # 'gn_groups' is a name->kind map + per-object socket counts.
                #
                # Socket counts: the narration's 'in'/'out' args carry the
                # primary socket names (bare Eido NAME tokens — the Eido
                # tokenizer rejects ':' so 'name:type' pairs cannot ride the
                # narration; the full spelling lives in the version table in
                # eido/registry.py, GN_SOCKET_SPLICINGS).  The handler reads
                # the version table for the AUTHORITATIVE socket counts and
                # uses the narration's in/out only as a sanity hint.  The
                # journal fact is the version-table count, not a parsed
                # narration fragment.
                name = args.get("name") or f"eido_gn_group"
                kind = args.get("kind") or "auto_smooth"
                # Count sockets from the version table (authoritative fringe).
                # If the kind is not in the table the handler falls back to
                # the narration's in/out arg count (0 when absent) — never a
                # forced value that would make the gate PASS silently.
                try:
                    from ..eido.registry import gn_socket_spelling
                    spelling = gn_socket_spelling(kind)
                    in_n = len(spelling.get("in", []))
                    out_n = len(spelling.get("out", []))
                except (KeyError, Exception):
                    # Unknown kind or version table miss: count from the
                    # narration's in/out args (bare socket names the bridge
                    # passes through).  This is the honest fallback — the
                    # gate measures what the handler actually wrote, and a
                    # forced count would NOT appear in the subject string.
                    in_sp = args.get("in") or ""
                    out_sp = args.get("out") or ""
                    # The Eido parser treats 'in=a,b,c' as in='a' (commas
                    # become separate bare-ref keys), so the narration's
                    # 'in' arg is a single socket name or empty.
                    in_n = 1 if in_sp else 0
                    out_n = 1 if out_sp else 0
                return {"kind": "gn_group",
                        "gn_kind": kind,
                        "gn_name": name,
                        "gn_in": in_n,
                        "gn_out": out_n,
                        "location": at}
            case _:
                return {"kind": self.verb}


def build_eido_registry(registry: OpRegistry) -> OpRegistry:
    """Bind every catalog eido.<verb> spec to an EidoOp on *registry* in place."""
    for spec in registry.catalog.ops:
        if spec.family != "eido":
            continue
        verb = spec.name.removeprefix("eido.")
        if verb in _DENSE_VERBS:
            registry.bind(DenseOp(spec, verb))
        else:
            registry.bind(EidoOp(spec, verb))
    return registry
