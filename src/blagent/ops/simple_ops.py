"""P0 op implementations.

Every impl is a thin allowlisted wrapper: validate args, resolve
selectors through the context, mutate, return an observation seed.
The production OpContext talks to Blender 5.3 over the socket bridge;
tests run the same impls against a fake context. No impl imports bpy.
"""
from __future__ import annotations

from typing import Any

from ..contract.catalog import OpSpec, P0_CATALOG
from ..contract.common import ExitCode, Refusal, RefusalError
from .base import OpContext, OpRegistry, validate_args


class SimpleOp:
    """Validating op that emits a single mutation per resolved target."""

    def __init__(self, spec: OpSpec, mutate_fn):
        self.spec = spec
        self._mutate = mutate_fn

    def run(self, ctx: OpContext, raw_args: dict[str, Any]) -> dict[str, Any]:
        args = validate_args(self.spec, raw_args)
        target = args.get("target")
        names: list[str] = []
        if isinstance(target, dict):
            names = ctx.resolve(target)
            if not names:
                raise RefusalError(
                    Refusal(
                        code=ExitCode.REFUSED,
                        op=self.spec.name,
                        path="args.target",
                        message="selector resolved to nothing",
                        fix="check the digest (observe.digest) for valid names",
                    )
                )
        changed = self._mutate(ctx, args, names or [None])
        return {"ok": True, "changed": changed}


def _set_location(ctx: OpContext, args: dict[str, Any], names: list[str]) -> list[str]:
    for n in names:
        ctx.mutate(n, {"location": args["location"]})
    return list(names)


def _set_rotation(ctx: OpContext, args: dict[str, Any], names: list[str]) -> list[str]:
    for n in names:
        ctx.mutate(n, {"rotation_euler": args["rotation"]})
    return list(names)


def _material_input(ctx: OpContext, args: dict[str, Any], names: list[str]) -> list[str]:
    for n in names:
        ctx.mutate(n, {"material_input": (args["input"], args["value"])})
    return list(names)


def _p0_core() -> OpRegistry:
    """The original P0 bindings (transform/material families)."""
    reg = OpRegistry(P0_CATALOG)
    for name, fn in (
        ("transform.set_location", _set_location),
        ("transform.set_rotation_euler", _set_rotation),
        ("material.set_input", _material_input),
    ):
        spec = P0_CATALOG.get(name)
        if spec is None:
            raise ValueError(f"catalog spec missing: {name}")
        reg.bind(SimpleOp(spec, fn))
    return reg


def build_p0_registry() -> OpRegistry:
    """P0 registry + every eido.* op binding (ops/eido_ops.build_eido_registry)."""
    from .eido_ops import build_eido_registry

    return build_eido_registry(_p0_core())
