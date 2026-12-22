"""blagent.run — headless end-to-end Eido runner.

`python -m blagent.run <file.eido> [--json]`
pipes parse -> compile -> bridge -> Dispatcher.act against a fresh
FakeSceneStore and prints the one-line journal (or --json for the full
journal).  Refusals print the refusal message, not a traceback.

Exit codes: 0 = PASSED, 3 = refusal, 4 = BLOCK gate failed, 6 = engine
error.

Wired as a plugin command (extensions.register_command) so `blagent run
<file>` works from the console entry point too.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from blagent.contract.envelope import Request
from blagent.contract.gates import GatePack
from blagent.engine.dispatch import Dispatcher
from blagent.engine.gates import GateEngine
from blagent.eido.bridge import bridge_gates, bridge_plan
from blagent.eido.compile import compile_eido
from blagent.eido.parse import EidoError, parse
from blagent.ops import build_p0_registry


def _fake_store() -> Any:
    """The headless SceneStore test double: supports creation + mutation."""
    from tests.conftest import FakeSceneStore

    return FakeSceneStore(objects={})


def _refusal_dict(r) -> dict[str, Any]:
    return {"code": int(r.code), "op": r.op, "path": r.path,
            "message": r.message, "fix": r.fix}


def _run_one(path: Path, store: Any) -> dict[str, Any]:
    """Parse -> compile -> bridge -> Dispatcher.act on *store*.

    Returns the act payload on success; {'refusal': ...} when the
    pipeline refused anything (bridge gate forms, catalog op, args)."""
    raw_plan = compile_eido(parse(path.read_text()))
    # The bridge strips 'a'/'b' args from joint/couple ops (not in the
    # catalog spec), so the gear-train structure must be captured from
    # the RAW plan before bridging.  Attach it to the store so the
    # eido_check predicate can walk the gear train.
    _attach_gear_train_facts(raw_plan, store)
    plan = bridge_plan(raw_plan)
    gate_res = bridge_gates(plan)
    if not gate_res.ok:
        return {"refusal": _refusal_dict(gate_res.refusal)}
    plan = plan.model_copy()
    # the eido-checks pack gates are matched by FULL NAME
    # ('eido-checks.eido.check') — _gate_specs_for splits on the first dot,
    # so the bare gate name ('eido.check') would refuse as 'unknown pack'.
    # All check gates share the name 'eido.check' (the bridge uses
    # f'eido.{form}'), which makes _gate_specs_for match every entry to
    # every spec (N entries x M specs).  Differentiate by index so each
    # entry matches exactly one spec.
    distinct_specs = [s.model_copy(update={"name": f"eido.check.{i}"})
                      for i, s in enumerate(gate_res.specs)]
    plan.gates = [f"eido-checks.{s.name}" for s in distinct_specs]
    pack = GatePack(name="eido-checks", version=1, gates=distinct_specs)
    engine = GateEngine([pack], store)
    dispatcher = Dispatcher(store=store, registry=build_p0_registry(),
                            gate_engine=engine, packs=[pack])
    req = Request(method="act", payload=plan.model_dump())
    resp = dispatcher.dispatch(req)
    if resp.refusal is not None:
        return {"refusal": _refusal_dict(resp.refusal)}
    return dict(resp.result or {})


def _attach_gear_train_facts(raw_plan, store: Any) -> None:
    """Extract the gear-train structure from the raw (pre-bridge) plan
    and attach it to the store so eido_check can measure periods.

    The raw joint/couple ops carry args like:
      joint {'j1': {'call': 'fixed', 'args': {'_pos': ['a', 'ap']}}}
      couple {'c1': {'call': 'gear', 'args': {'_pos': ['s', 'a']}}}
    The bridge strips 'a'/'b' from these ops, so the predicate reads
    the gear-train facts from the raw plan attached here as
    store.last_journal['raw_plan_ops']."""
    plan_ops = []
    for op in raw_plan.ops:
        op_dict = {"op": op.op, "args": op.args}
        plan_ops.append(op_dict)
    journal = getattr(store, "last_journal", None) or {}
    store.last_journal = {**journal, "raw_plan_ops": plan_ops}


def add_parser(p: argparse.ArgumentParser) -> None:
    p.add_argument("file", help="a .eido file to run headless")
    p.add_argument("--json", action="store_true",
                   help="print the full journal instead of the one-line form")


def run(args) -> int:
    try:
        path = Path(args.file)
        if not path.exists():
            print(f"error: no such file '{path}'", file=sys.stderr)
            return 3
        out = _run_one(path, _fake_store())
    except EidoError as e:
        print(f"REFUSED [3] {e}")
        return 3
    except (KeyError, ValueError) as e:
        # Unknown verb / bad arg: the compiler raises KeyError or ValueError
        print(f"REFUSED [3] {type(e).__name__}: {e}")
        return 3
    except Exception as e:
        print(f"error [6] {type(e).__name__}: {e}", file=sys.stderr)
        return 6

    if "refusal" in out:
        r = out["refusal"]
        print(f"REFUSED [{r['code']}] {r['message']}")
        if r.get("fix"):
            print(f"  fix: {r['fix']}")
        return int(r["code"])

    status = out.get("status", "?")
    gates = out.get("gates") or []
    gate_str = (" ".join(f"{g.get('gate','?')}={g.get('outcome','?')}"
                          for g in gates) if gates else "gates=0")
    exit_code = int(out.get("exit_code", 0))
    if args.json:
        print(json.dumps(out, indent=2, default=str))
    else:
        print(f"[{status}] {Path(args.file).name} ops={out.get('ops', 0)} "
              f"{gate_str} exit={exit_code}")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    """The `python -m blagent.run` entry point."""
    ap = argparse.ArgumentParser(prog="blagent run")
    add_parser(ap)
    args = ap.parse_args(argv)
    return run(args)


def _register() -> None:
    """Register the `blagent run` command via the plugin surface so the
    kernel (cli.py) stays closed — same pattern as `blagent director`."""
    from blagent import extensions

    if "run" not in extensions.REGISTRY["commands"]:
        extensions.register_command(
            "run", add_parser=add_parser, run=run,
            help="end to end headless: parse -> compile -> bridge -> act on a .eido file",
        )


_register()


if __name__ == "__main__":
    import sys
    sys.exit(main())
