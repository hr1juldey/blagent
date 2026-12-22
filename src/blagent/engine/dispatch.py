"""Dispatcher: Request frame -> engine call -> Response frame.

Runs identically on the host (tests, headless) and inside Blender
(the addon's main-thread pump calls dispatch()). This is the whole
method surface: catalog | act | ask | observe | verify | render | session.
"""
from __future__ import annotations

from typing import Any, Optional

from ..contract.catalog import P0_CATALOG
from ..contract.common import ExitCode, Refusal
from ..contract.envelope import Request, Response
from ..contract.gates import GateOutcome, GatePack
from ..contract.journal import PlanJournal
from ..contract.observation import DigestSummary
from ..contract.plan import Plan
from ..engine.executor import PlanExecutor, SceneStore
from ..engine.gates import GateEngine
from ..ops.base import OpRegistry
from ..contract.common import RefusalError
from ..contract.plan import Op as PlanOp


class Dispatcher:
    def __init__(self, store: SceneStore, registry: OpRegistry,
                 gate_engine: GateEngine, packs: list[GatePack]):
        self.store = store
        self.registry = registry
        self.gates = gate_engine
        self.executor = PlanExecutor(store, registry, gate_engine, packs)
        self.journal: list[PlanJournal] = []

    def dispatch(self, req: Request) -> Response:
        method = req.method
        try:
            if method == "catalog":
                return self._ok(req, {"ops": P0_CATALOG.compact_json(),
                                      "n_ops": len(P0_CATALOG.ops),
                                      "families": P0_CATALOG.families()})
            if method == "act":
                plan = Plan.model_validate(req.payload)
                journal = self.executor.execute(plan)
                self.journal.append(journal)
                payload = {"status": journal.status.value,
                           "exit_code": journal.exit_code,
                           "ops": len(journal.ops),
                           "gates": [g.model_dump() for g in journal.gate_results],
                           "saved": journal.saved,
                           "one_line": journal.one_line()}
                ok = journal.exit_code == ExitCode.OK
                return Response(in_reply_to=req.id, session=req.session, ok=ok,
                                exit_code=journal.exit_code, result=payload)
            if method == "observe":
                level = req.payload.get("level", "scene")
                if level == "scene":
                    d = DigestSummary(state_hash=self.store.state_hash(), n_objects=0,
                                      n_rigs=0, n_cameras=0)
                    return self._ok(req, d.model_dump())
                obs = self.store.observe(scope=req.payload.get("scope", ""))
                return self._ok(req, obs.model_dump())
            if method == "verify":
                results = self.gates.evaluate(self._all_specs())
                return self._ok(req, {"gates": [g.model_dump() for g in results]})
            if method == "ask":
                return self._ok(req, {"note": "P1: digest queries land here"})
            if method in ("plan", "render", "session"):
                return self._ok(req, {"note": f"{method}: P1 surface"})
            raise RefusalError(Refusal(code=ExitCode.INVALID, message=f"unhandled method {method}"))
        except Exception as e:
            if isinstance(e, RefusalError):
                return Response(in_reply_to=req.id, session=req.session, ok=False,
                                exit_code=e.refusal.code, refusal=e.refusal)
            import traceback
            return Response(in_reply_to=req.id, session=req.session, ok=False,
                            exit_code=ExitCode.INTERNAL,
                            refusal=Refusal(code=ExitCode.INTERNAL,
                                            message=traceback.format_exc(limit=3)))

    def _all_specs(self):
        plan = Plan(intent="verify", ops=[PlanOp(op="scene.new")],
                    gates=list(self.executor.packs))
        return self.executor._gate_specs_for(plan)

    def _ok(self, req: Request, result: dict[str, Any]) -> Response:
        return Response(in_reply_to=req.id, session=req.session, ok=True, result=result)


