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
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from blagent.contract.envelope import Request
from blagent.contract.gates import GatePack
from blagent.contract.plan import MAX_OPS_PER_PLAN
from blagent.engine.dispatch import Dispatcher
from blagent.engine.gates import GateEngine
from blagent.eido.bridge import bridge_gates, bridge_plan
from blagent.eido.compile import compile_eido, compile_to_subplans
from blagent.eido.parse import EidoError, parse
from blagent.ops import build_p0_registry


def _fake_store() -> Any:
    """The headless SceneStore test double: supports creation + mutation."""
    from tests.conftest import FakeSceneStore

    return FakeSceneStore(objects={})


def _refusal_dict(r) -> dict[str, Any]:
    return {"code": int(r.code), "op": r.op, "path": r.path,
            "message": r.message, "fix": r.fix}


def _run_subplan(sub: Any, store: Any, full_raw_ops: list[dict]) -> dict[str, Any]:
    """Bridge one sub-plan and run it against *store*.

    Gear-train facts (the RAW plan's joint/couple/drive args) are attached
    ONCE, for the whole chain, from *full_raw_ops* — so gate predicates
    measure the full program's structure plus the journal accumulated so
    far on the shared store."""
    plan = bridge_plan(sub)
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
    # The eido_check predicate MEASURES a deviation (0.0 on a true
    # equality, the gap on a false one).  A check that claims "==" or
    # "!=" is a hard assertion: a small positive threshold lets
    # near-exact measurements pass (float residue ~1e-12) while
    # genuine gaps (moved(mins,86400)==90.0 vs truth 360 → gap 270)
    # FAIL honestly.  Checks that are range bounds (<=, >=) keep the
    # bridge's default (no threshold: measure only).
    _HARD_ASSERT_OPS = ("==", "!=")
    distinct_specs = [
        s.model_copy(update={"threshold": 1e-6})
        if any(op in (s.args.get("expr") or "") for op in _HARD_ASSERT_OPS)
        else s
        for s in distinct_specs
    ]
    plan.gates = [f"eido-checks.{s.name}" for s in distinct_specs]
    pack = GatePack(name="eido-checks", version=1, gates=distinct_specs)
    journal = getattr(store, "last_journal", None) or {}
    store.last_journal = {**journal, "raw_plan_ops": full_raw_ops}
    engine = GateEngine([pack], store)
    dispatcher = Dispatcher(store=store, registry=build_p0_registry(),
                            gate_engine=engine, packs=[pack])
    req = Request(method="act", payload=plan.model_dump())
    resp = dispatcher.dispatch(req)
    if resp.refusal is not None:
        return {"refusal": _refusal_dict(resp.refusal)}
    return dict(resp.result or {})


def _run_one(path: Path, store: Any) -> dict[str, Any]:
    """Parse -> compile (to the sub-plan chain) -> run each sub-plan in
    sequence against ONE shared FakeSceneStore -> bridge -> Dispatcher.act.

    The journal on the store accumulates across the sub-plans, so gate
    predicates measure the FULL journal of the whole program.  Returns the
    last sub-plan's act payload on success, extended with 'ops' (total) and
    'ops_per_subplan'; {'refusal': ...} when the pipeline refused anything
    (bridge gate forms, catalog op, args)."""
    subplans = compile_to_subplans(path.read_text())
    chain_id = subplans[0].chain_id or "chain"
    # raw (pre-bridge) ops across the WHOLE program, for the gate
    # predicates: the gear-train facts (joint/couple/drive args) are
    # stripped from the bridged sub-plans, so they must be re-attached
    # from the pre-bridge form.  In the single-plan case the sub-plans
    # carry exactly those ops; the split case is repaired chunk-by-chunk.
    full_raw_ops = [{"op": op.op, "args": op.args} for sub in subplans
                    for op in sub.ops]
    out: dict[str, Any] = {"ops_per_subplan": [len(p.ops) for p in subplans]}
    for i, sub in enumerate(subplans):
        res = _run_subplan(sub, store, full_raw_ops)
        if "refusal" in res:
            return {"refusal": res["refusal"],
                    "refused_subplan": i,
                    **{k: v for k, v in out.items() if k != "refusal"}}
        out.update(res)
        out["chain_id"] = chain_id
        out["chain_index"] = i
        out["chain_total"] = len(subplans)
    out["ops"] = sum(out["ops_per_subplan"])
    out.pop("refusal", None)
    return out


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


def _build_blend(eido_path: Path, out_blend: Path) -> Path:
    """Save a real .blend from the .eido narration (the one-step compile).

    Reuses the clean-room builder machinery — spec-flatten the narration,
    run the bpy build script under headless Blender, save the file —
    pointed at the narration and the caller's output path.  The .blend is
    the asset; the run line only names it once this returns.  Raises on
    any blender-side failure (never a fake success)."""
    from blagent.eido.cleanroom import _eido_to_spec, _run_bpy_build

    out_blend = out_blend.absolute()
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    spec = _eido_to_spec(eido_path)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(spec, tf, indent=2)
        spec_path = tf.name
    try:
        _run_bpy_build(spec_path, str(out_blend))
    finally:
        os.unlink(spec_path)
    return out_blend


def add_parser(p: argparse.ArgumentParser) -> None:
    p.add_argument("file", help="a .eido file to run headless")
    p.add_argument("--json", action="store_true",
                   help="print the full journal instead of the one-line form")
    p.add_argument("--blend", nargs="?", const="", default=None,
                   help="save a real .blend of the run: an explicit OUT path, "
                        "or bare --blend for <stem>.blend next to the narration "
                        "(the default OUT). The blend is only written when the "
                        "whole run PASSED — on a refusal or a gate FAIL the "
                        "asset is not touched.")


def _save_blend(eido_path: Path, out_blend: Path) -> Path:
    """Build the real .blend (the clean-room machinery) and verify it by
    reading it back with the reader.  No trust in the save call: the run
    line only gains blend= after read_blend opens the file successfully.
    Raises on a failed build or a read-back that doesn't reopen."""
    from blagent.eido.reader import read_blend

    blend = _build_blend(eido_path, out_blend)
    if not blend.exists() or blend.stat().st_size == 0:
        raise RuntimeError(f"blender build reported success but {blend} is missing or empty")
    m = read_blend(blend, timeout_s=300)
    if m.status != "ok":
        raise RuntimeError(f"blend read-back failed: {m.error_msg}")
    return blend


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

    # A refusal prints first and never touches the asset.
    if "refusal" in out:
        r = out["refusal"]
        print(f"REFUSED [{r['code']}] {r['message']}")
        if r.get("fix"):
            print(f"  fix: {r['fix']}")
        return int(r["code"])

    # The gate FAIL verdict (any outcome=fail) prints first and the
    # .blend is NOT saved: a narration that did not pass is not an asset.
    # The run line still shows the full gate outcomes, exit=4.
    gate_fails = [g for g in (out.get("gates") or [])
                  if str(g.get("outcome", "")).lower().endswith("fail")]
    exit_code = 4 if gate_fails else 0

    # the whole program passed (no FAIL gate): compile it to the asset on
    # disk (the clean-room machinery, verified by read-back), and the one
    # line states where it landed.
    blend_str = ""
    if not gate_fails and getattr(args, "blend", None) is not None:
        out_blend = Path(args.blend) if args.blend else path.with_suffix(".blend")
        try:
            blend = _save_blend(path, out_blend)
            blend_str = f" blend={blend}"
        except Exception as e:
            print(f"error [6] blend save: {type(e).__name__}: {e}", file=sys.stderr)
            return 6

    status = out.get("status", "?")
    gates = out.get("gates") or []
    gate_str = (" ".join(f"{g.get('gate','?')}={g.get('outcome','?')}"
                         for g in gates) if gates else "gates=0")
    if args.json:
        print(json.dumps({**out, "blend": blend_str.strip() if blend_str else None},
                         indent=2, default=str))
    else:
        # the one-line journal.  Per-sub-plan op counts come from the
        # assembler chain: the single-sub-plan case keeps the old shape
        # 'ops=N'; a split chain shows the total plus every sub-plan's
        # count and the chain size: 'ops=46 (30+16) chain=2'.  When the
        # run passed and --blend was requested, the line gains
        # ' blend=<absolute path>' — the saved asset, read back first.
        per = out.get("ops_per_subplan") or [out.get("ops", 0)]
        total = out.get("ops", sum(per))
        chain_str = ""
        if len(per) > 1:
            chain_str = f" ({'+'.join(str(n) for n in per)}) chain={len(per)}"
        print(f"[{status}] {Path(args.file).name} ops={total}{chain_str} "
              f"{gate_str} exit={exit_code}{blend_str}")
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
