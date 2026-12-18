"""Op implementation binding + argument validation against the catalog.

Args are validated against OpSpec BEFORE any mutation: type, enum
(with did-you-mean), range, required. Wrong intents refuse with exit 3
and never touch the scene (SD §3).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, Sequence

from ..contract.catalog import ArgSpec, OpCatalog, OpSpec
from ..contract.common import ExitCode, Refusal, RefusalError, did_you_mean

if TYPE_CHECKING:  # pragma: no cover
    from ..contract.plan import Op


class OpContext(Protocol):
    """Everything an op may touch. Blender-backed in production; a fake
    in tests. Ops never import bpy directly."""

    def resolve(self, selector: dict[str, Any]) -> list[str]: ...
    def read(self, object_name: str) -> dict[str, Any]: ...
    def mutate(self, object_name: str, change: dict[str, Any]) -> None: ...


class OpImpl(Protocol):
    spec: OpSpec

    def run(self, ctx: OpContext, args: dict[str, Any]) -> dict[str, Any]: ...


class OpRegistry:
    """Binds catalog specs to implementations by name."""

    def __init__(self, catalog: OpCatalog):
        self.catalog = catalog
        self._impls: dict[str, OpImpl] = {}

    def bind(self, impl: OpImpl) -> None:
        if impl.spec.name not in self.catalog.names():
            raise ValueError(f"impl {impl.spec.name} not in catalog")
        self._impls[impl.spec.name] = impl

    def get(self, name: str) -> OpImpl:
        if name not in self._impls:
            _, fix = did_you_mean(name, self.catalog.names())
            raise RefusalError(
                Refusal(
                    code=ExitCode.REFUSED,
                    op=name,
                    message=f"unknown op '{name}'",
                    fix=fix or None,
                    n_candidates=len(self._impls) or len(self.catalog.names()),
                )
            )
        return self._impls[name]


def validate_args(spec: OpSpec, raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and default an args dict against an OpSpec. Refuses
    unknown keys, wrong enums, out-of-range values, missing required."""
    valid_keys = [a.name for a in spec.args]
    unknown = [k for k in raw if k not in valid_keys]
    if unknown:
        _, fix = did_you_mean(unknown[0], valid_keys)
        raise RefusalError(
            Refusal(
                code=ExitCode.INVALID,
                op=spec.name,
                path=f"args.{unknown[0]}",
                message=f"unknown argument '{unknown[0]}' for {spec.name}",
                fix=fix or f"valid args: {', '.join(valid_keys)}",
                candidates=tuple(valid_keys[:5]),
                n_candidates=len(valid_keys),
            )
        )
    out: dict[str, Any] = {}
    for a in spec.args:
        if a.name in raw:
            out[a.name] = _check_value(spec, a, raw[a.name])
        elif a.required:
            raise RefusalError(
                Refusal(
                    code=ExitCode.INVALID,
                    op=spec.name,
                    path=f"args.{a.name}",
                    message=f"missing required argument '{a.name}'",
                    fix=f"provide {a.name}: {a.type}"
                    + (f" one of {', '.join(a.enum_values)}" if a.enum_values else ""),
                )
            )
        else:
            out[a.name] = a.default
    return out


def _check_value(spec: OpSpec, a: ArgSpec, v: Any) -> Any:
    path = f"args.{a.name}"
    if a.enum_values and a.type == "enum":
        if v not in a.enum_values:
            cands, fix = did_you_mean(str(v), a.enum_values)
            raise RefusalError(
                Refusal(
                    code=ExitCode.INVALID,
                    op=spec.name,
                    path=path,
                    message=f"invalid {a.name} '{v}'",
                    fix=fix,
                    candidates=cands,
                    n_candidates=len(a.enum_values),
                )
            )
        return v
    if a.type == "float":
        try:
            fv = float(v)
        except (TypeError, ValueError):
            raise RefusalError(
                Refusal(code=ExitCode.INVALID, op=spec.name, path=path,
                        message=f"{a.name} must be a number, got {v!r}")
            ) from None
        if a.range and not (a.range[0] <= fv <= a.range[1]):
            raise RefusalError(
                Refusal(
                    code=ExitCode.INVALID,
                    op=spec.name,
                    path=path,
                    message=f"{a.name}={fv} out of range {list(a.range)}",
                    fix=f"use a value in [{a.range[0]}, {a.range[1]}]"
                    + (f" ({a.unit})" if a.unit else ""),
                )
            )
        return fv
    if a.type == "vec3":
        if not (isinstance(v, (list, tuple)) and len(v) == 3):
            raise RefusalError(
                Refusal(code=ExitCode.INVALID, op=spec.name, path=path,
                        message=f"{a.name} must be [x, y, z], got {v!r}")
            )
        return [float(c) for c in v]
    if a.type == "bool":
        if not isinstance(v, bool):
            raise RefusalError(
                Refusal(code=ExitCode.INVALID, op=spec.name, path=path,
                        message=f"{a.name} must be true/false, got {v!r}")
            )
        return v
    if a.type == "int":
        if isinstance(v, bool) or not isinstance(v, int):
            raise RefusalError(
                Refusal(code=ExitCode.INVALID, op=spec.name, path=path,
                        message=f"{a.name} must be an integer, got {v!r}")
            )
        return v
    return v  # str / selector: shape checked at resolve time
