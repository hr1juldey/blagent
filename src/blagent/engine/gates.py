"""The gate engine: severities, overrides, health, escalation (G2-G6)."""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable, Optional, Sequence

from ..contract.gates import (
    GateOutcome,
    GatePack,
    GateResult,
    GateSpec,
    HealthStats,
    OverrideEntry,
)
from ..contract.common import Severity

if TYPE_CHECKING:  # pragma: no cover
    from .executor import SceneStore

PredicateFn = Callable[[GateSpec, "SceneStore"], Optional[tuple[float, Optional[int], Optional[str]]]]
"""A predicate returns (worst_value, worst_frame, worst_subject) or None
for not-applicable. Predicates MEASURE; they never judge taste."""


class GateEngine:
    def __init__(self, packs: Sequence[GatePack], store: "SceneStore"):
        self.packs = {p.name: p for p in packs}
        self.store = store
        self.predicates: dict[str, PredicateFn] = {}
        self.overrides: list[OverrideEntry] = []
        self.health: dict[str, HealthStats] = {}
        self._register_defaults()

    # -- wiring -----------------------------------------------------------
    def register_predicate(self, predicate_id: str, fn: PredicateFn) -> None:
        self.predicates[predicate_id] = fn

    def _register_defaults(self) -> None:
        """Built-in predicates: eido_check + mesh_expect_count + eido_assembly.

        eido_check (eido_predicates) measures period/moved/assembly equalities
        for Eido check.* gates.  eido_assembly measures the assembly-proof
        report (overlap/float/contact) for the third check form
        'assembly(a, b) {==, !=} <contact>'.  mesh_expect_count measures
        selector counts for Eido expect.* gates.  All are auto-registered
        so Eido-bridged plans measure for real without manual wiring."""
        from .eido_predicates import eido_assembly, eido_check, mesh_expect_count

        self.predicates.setdefault("eido_check", eido_check)
        self.predicates.setdefault("mesh_expect_count", mesh_expect_count)
        self.predicates.setdefault("eido_assembly", eido_assembly)
        # The 'expect gn_groups N' form (task 19b): the GN census gate
        # rides the mesh_expect_count predicate (it is an expect-form
        # gate); registered under its own id so the engine routes by name.
        self.predicates.setdefault("gn_expect_count", mesh_expect_count)

    def active_severity(self, gate: GateSpec) -> Severity:
        """G3: the most recent matching override wins; permanent > project > plan."""
        eff = gate.severity
        for ov in reversed(self.overrides):
            if ov.gate == gate.name and ov.new_severity is not None:
                eff = ov.new_severity
                if ov.scope == "permanent":
                    return eff
        return eff

    def effective_threshold(self, gate: GateSpec) -> Optional[float]:
        thr = gate.threshold
        for ov in reversed(self.overrides):
            if ov.gate == gate.name and ov.new_threshold is not None:
                thr = ov.new_threshold
                if ov.scope == "permanent":
                    return thr
        return thr

    # -- evaluation --------------------------------------------------------
    def evaluate(self, specs: Sequence[GateSpec]) -> list[GateResult]:
        results: list[GateResult] = []
        for g in specs:
            if not g.enabled:
                continue
            stats = self.health.setdefault(g.name, HealthStats(gate=g.name))
            stats.fired += 1
            pred = self.predicates.get(g.predicate)
            if pred is None:
                results.append(
                    GateResult(
                        gate=g.name,
                        outcome=GateOutcome.NOT_APPLICABLE,
                        severity=Severity.NOTE,
                        detail=f"predicate '{g.predicate}' not registered (unimplemented in this build)",
                    )
                )
                continue
            measured = pred(g, self.store)
            if measured is None:
                results.append(
                    GateResult(gate=g.name, outcome=GateOutcome.NOT_APPLICABLE, severity=Severity.NOTE)
                )
                continue
            value, worst_frame, worst_subject = measured
            thr = self.effective_threshold(g)
            failed = thr is not None and value > thr
            waived = any(o.gate == g.name and o.scope in ("plan",) for o in self.overrides)
            if waived:
                outcome = GateOutcome.WAIVED
                stats.waived += 1
            elif failed:
                outcome = GateOutcome.FAIL
                stats.failed += 1
                if g.severity == Severity.BLOCK:
                    stats.caught_defects += 1
            else:
                outcome = GateOutcome.PASS
                stats.passed += 1
            results.append(
                GateResult(
                    gate=g.name,
                    outcome=outcome,
                    severity=self.active_severity(g),
                    value=value,
                    worst_frame=worst_frame,
                    worst_subject=worst_subject,
                )
            )
        return results

    def record_override(self, entry: OverrideEntry) -> None:
        self.overrides.append(entry)

    def flag_redundant(self) -> list[str]:
        """G6: propose demotion for high-override/low-catch gates. Proposals
        only — never auto-applied."""
        proposals = []
        for name, s in self.health.items():
            if s.fired >= 5 and s.waived >= 3 and s.caught_defects == 0:
                proposals.append(name)
        return proposals
