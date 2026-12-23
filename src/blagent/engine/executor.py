"""PlanExecutor: validate -> snapshot -> run ops -> gates -> journal/rollback.

The loop's invariant: the scene only moves forward through passing
BLOCK gates. Any failure rolls back to the plan's snapshot and the
journal says exactly why, with the refusal attached (never a bare
string). Headless-testable via the SceneStore protocol.
"""
from __future__ import annotations

import time
from typing import Any, Optional, Protocol, Sequence

from ..contract.gates import GateOutcome, GatePack, GateResult, GateSpec
from ..contract.journal import OpRecord, PlanJournal, PlanStatus, SnapshotRef
from ..contract.observation import Observation
from ..contract.plan import Plan
from ..ops.base import OpRegistry, validate_args
from ..contract.common import ExitCode, Refusal, RefusalError

RETRY_BUDGET = 2  # W-1: two worker fixes, then escalate with evidence


class SceneStore(Protocol):
    """The Blender-side world, abstract. Production: socket bridge to
    the 5.3 addon. Tests: FakeSceneStore. Never bypassed by ops.

    The executor attaches the running plan journal as
    ``store.last_journal`` so gate predicates (eido_check) can read
    what the plan actually did."""

    def state_hash(self) -> str: ...
    def snapshot(self, label: str) -> SnapshotRef: ...
    def rollback(self, ref: SnapshotRef) -> None: ...
    def save(self, path: str) -> None: ...
    def digest_summary(self) -> dict[str, Any]: ...
    def observe(self, scope: str) -> Observation: ...
    def resolve(self, selector: dict[str, Any]) -> list[str]: ...
    def mutate(self, object_name: str, change: dict[str, Any]) -> None: ...
    def read(self, object_name: str) -> dict[str, Any]: ...
    last_journal: "dict | None"


class PlanExecutor:
    def __init__(self, store: SceneStore, registry: OpRegistry, gate_engine, packs: Sequence[GatePack]):
        self.store = store
        self.registry = registry
        self.gates = gate_engine
        self.packs = {p.name: p for p in packs}

    def execute(self, plan: Plan) -> PlanJournal:
        # 1. validate the whole plan BEFORE any mutation
        specs = self._gate_specs_for(plan)
        for op in plan.ops:
            spec = self.registry.catalog.get(op.op)
            if spec is None:
                raise RefusalError(
                    Refusal(
                        code=ExitCode.REFUSED,
                        op=op.op,
                        message=f"op '{op.op}' is not in the catalog",
                        fix="load the catalog (catalog.compact_json) for valid op names",
                    )
                )
            validate_args(spec, op.args)

        # 2. snapshot
        snap = self.store.snapshot(label=plan.intent[:40])
        journal = PlanJournal(plan_intent=plan.intent, snapshot=snap)

        # 3. run ops
        op_results: list[tuple[str, Any]] = []
        for i, op in enumerate(plan.ops):
            impl = self.registry.get(op.op)
            t0 = time.monotonic()
            try:
                out = impl.run(self.store, op.args)
                obs = self.store.observe(scope=str(out.get("changed", ["scene"])[:1]))
                journal.ops.append(OpRecord(index=i, op=op.op, ok=True,
                                            ms=(time.monotonic() - t0) * 1000, observation=obs))
                op_results.append((op.op, out))  # gate predicates read what the plan did
            except RefusalError as e:
                journal.ops.append(OpRecord(index=i, op=op.op, ok=False,
                                            ms=(time.monotonic() - t0) * 1000, error=e.refusal.message))
                self.store.rollback(snap)
                journal.status = PlanStatus.REFUSED
                journal.exit_code = e.refusal.code
                return journal

        # 4. gates (declared before mutation; evaluated after)
        from ..contract.gates import GateSpec as _GS
        self._attach_journal(journal, op_results, plan)
        results = self.gates.evaluate(specs)
        journal.gate_results = results
        blocking = [r for r in results if r.outcome == GateOutcome.FAIL and r.severity == "block"]

        if blocking:
            self.store.rollback(snap)
            journal.status = PlanStatus.ROLLED_BACK
            journal.exit_code = ExitCode.GATE_FAILED
            return journal

        # 5. save only when allowed AND gates passed (binding law 2)
        if plan.allow_save:
            self.store.save(path="")  # path policy owned by the store/bridge
            journal.saved = True

        journal.status = PlanStatus.PASSED
        journal.exit_code = ExitCode.OK
        return journal

    def _attach_journal(self, journal: PlanJournal, op_results: "list[tuple[str, Any]] | None" = None, plan: "Plan | None" = None) -> None:
        """The plan journal rides on the store: the eido_check gate predicate
        reads drive/period facts from it (the ops that produced them), so
        gates can MEASURE against what the plan actually did.

        Pre-seeded journal fields (e.g. gear-train plan_ops attached by
        the Eido runner before dispatch) are merged, not wiped.

        ACCUMULATION across a sub-plan chain: a program over the 30-op
        cap runs as several sub-plans against ONE shared store.  The
        journal's 'ops' and 'results' are the chain's shared memory —
        they APPEND across sub-plans, never replace — so gate predicates
        measure the FULL journal of the whole program.  (Replacing them
        per sub-plan silently dropped every earlier chunk's facts: a
        44-op watch narration kept only its last 5 results and every
        period gate read NOT_APPLICABLE.)"""
        existing = getattr(self.store, "last_journal", None) or {}
        prior_ops = existing.get("ops") or []
        prior_results = existing.get("results") or []
        new = {"plan_intent": journal.plan_intent,
               "ops": prior_ops + [dict(r.model_dump()) for r in journal.ops],
               "results": prior_results + (op_results or []),
               "plan_ops": [dict(o.model_dump()) for o in (plan.ops if plan else [])]}
        # merge: keep any pre-seeded keys the executor didn't set
        self.store.last_journal = {**existing, **new}

    def _gate_specs_for(self, plan: Plan) -> list[GateSpec]:
        # Entry grammar: "pack" (all gates in that pack) or "pack.gate",
        # where "pack" is the token BEFORE the FIRST dot — so
        # "contact.penetration" means pack "contact", gate "penetration".
        specs: list[GateSpec] = []
        pool = [p.name for p in self.packs.values()] + [
            f"{p.name}.{g.name}" for p in self.packs.values() for g in p.gates
        ]
        for entry in plan.gates:
            pack_name, _, gate_name = entry.partition(".")
            pack = self.packs.get(pack_name)
            if pack is None:
                # Unknown pack name ("nope", "contac.penetration", ...) —
                # refuse with did-you-mean against the valid tokens.
                from ..contract.common import did_you_mean
                cands, fix = did_you_mean(entry, pool)
                raise RefusalError(
                    Refusal(
                        code=ExitCode.INVALID,
                        op="plan.gates",
                        path=entry,
                        message=f"unknown gate pack '{pack_name}'",
                        fix=fix or f"valid packs: {', '.join(self.packs)}",
                        candidates=cands,
                        n_candidates=len(pool),
                    )
                )
            if not gate_name:
                # bare known pack name => enforce every gate in the pack
                specs.extend(pack.gates)
                continue
            # "pack.gate": match the gate name exactly, or the pack-prefixed
            # full name (e.g. "contact.contact.penetration").
            matches = [g for g in pack.gates if g.name == gate_name or g.name == entry]
            if not matches:
                # known pack, unknown gate — did-you-mean against this pack's
                # gate names (a typo like "bogus" gets "touch_band").
                valid = [g.name for g in pack.gates]
                from ..contract.common import did_you_mean
                cands, fix = did_you_mean(entry, valid)
                raise RefusalError(
                    Refusal(
                        code=ExitCode.INVALID,
                        op="plan.gates",
                        path=entry,
                        message=f"unknown gate '{entry}'",
                        fix=fix,
                        candidates=cands,
                        n_candidates=len(valid),
                    )
                )
            specs.extend(matches)
        return specs

