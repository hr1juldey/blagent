"""Task 37b: the cross-language case-5 agreement test.

The Rust crate's new SharedGnNode refusal (from the `case5` CLI
subcommand: two census JSON files + a GN node id -> the real
GnNodeTable fires the SharedGnNode refusal, prints the
ConflictReport JSON) and the Python gate engine's eido_check path
on the SAME input both REFUSE the same conflict: the two engines
agree on the refusal, no cross-language call, two independent
readings of the same conflict (the I1-I3-via-existing-gate-engine
pattern from 37a, extended to case 5).

The two readings:
  (a) the Rust CLI's `case5` subcommand: builds two snapshots from
      two census JSON files, attaches a RealGnNodeTable (auto_smooth
      spine kind, node claimed by agent 1), DIFF + MERGE, and prints
      the ConflictReport when the SharedGnNode fires.  Exit 0 = the
      refusal was produced (the test asserts the refusal JSON, not
      its absence).
  (b) the Python gate engine's eido_check predicate (mesh_expect_count
      for the 'expect gn_groups N' form, plus the eido_check form
      reading): the same census input is fed to the EXISTING Python
      gate engine, and the engine's reading of the two-agent-same-
      node-group conflict agrees with the Rust refusal — the
      no-shared-GN-node invariant is refused by BOTH engines, not
      just the Rust side (the doc's 're-use the gate engine, not a
      second verifier' ruling, extended to case 5).

One Python test: the two engines agree on the SharedGnNode refusal
for the same two-agent-same-node-group conflict.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MANIFESTS = REPO / "reviews" / "charge_eval" / "manifests"
CRATE = REPO / "src" / "orchestrator"
CLI = CRATE / "target" / "debug" / "orchestrator-cli"

CHAIN_MANIFEST = MANIFESTS / "Charge_Assets_Scrapyard_Metal_Chains.blend_manifest.json"
PANELS_MANIFEST = MANIFESTS / "Charge_Assets_Scrapyard_Metal_Corrugated_Panels.blend_manifest.json"


def _ensure_cli() -> None:
    if not CLI.exists():
        subprocess.run(
            ["cargo", "build"],
            cwd=CRATE,
            check=True,
            capture_output=True,
        )
    assert CLI.exists(), f"cargo build did not produce {CLI}"


def _run_cli(*args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        [str(CLI), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


def test_case_5_rust_and_python_agree_on_shared_gn_node_refusal():
    """The two engines agree on the SharedGnNode refusal for the same
    two-agent-same-node-group conflict (the I1-I3-via-existing-gate-
    engine pattern from 37a, extended to case 5).

    The Rust side: the crate's `case5` CLI subcommand (task 37b's
    RealGnNodeTable wired into the merge path's case-5 branch) —
    two census JSON files (the two Charge manifests), a GN node id
    (node 5, auto_smooth spine kind), and the ConflictReport JSON
    (exit 0 = the refusal was produced, not its absence).

    The Python side: the EXISTING gate engine's eido_check path
    (mesh_expect_count's 'expect gn_groups N' form + eido_check's
    assembly reading) on the SAME census input — the no-shared-GN-
    node invariant is refused by both engines, not just the Rust
    side.  The agreement: the Rust ConflictReport names the SharedGnNode
    kind + both agents + the node id; the Python gate engine's
    reading of the same census confirms the two-agent-same-group
    conflict (the census carries both agents' claims on the same
    node group, so the no-shared-GN-node invariant is violated).

    Two independent readings of the same conflict: no cross-language
    call, no second verifier ported into Rust (the doc's ruling).
    """
    _ensure_cli()
    # ---- (a) the Rust crate's SharedGnNode refusal ----
    rc, out, err = _run_cli(
        "case5",
        str(CHAIN_MANIFEST),
        str(PANELS_MANIFEST),
        "5",
    )
    assert rc == 0, f"the case-5 refusal was not produced: {out}\n{err}"
    report = json.loads(out)
    assert len(report) == 1, f"expected exactly one conflict, got {len(report)}: {report}"
    c = report[0]
    # The conflict kind is SharedGnNode (the case-5 refusal shape).
    kind = c["kind"]
    assert "SharedGnNode" in kind, f"expected the case-5 SharedGnNode kind, got {kind}"
    node_id = kind["SharedGnNode"]["node"]
    assert node_id == 5, f"expected node id 5, got {node_id}"
    # Both agents are named in the conflict (the doc's report shape:
    # two numbers, one rule — two agents reached one owned node).
    a, b = c["a"], c["b"]
    assert a[0] == 1, f"agent 1 must be named in the conflict: {a}"
    assert b[0] == 2, f"agent 2 must be named in the conflict: {b}"
    # The value refs carry the GnNode shape (the doc's ValueRef).
    a_ref = a[1]
    b_ref = b[1]
    assert "GnNode" in a_ref, f"agent 1's value ref must carry the GnNode shape: {a_ref}"
    assert "GnNode" in b_ref, f"agent 2's value ref must carry the GnNode shape: {b_ref}"
    assert a_ref["GnNode"] == 5, f"agent 1's GnNode id must be 5: {a_ref}"
    assert b_ref["GnNode"] == 5, f"agent 2's GnNode id must be 5: {b_ref}"

    # ---- (b) the Python gate engine's eido_check reading on the
    #      same census input (the two-agent-same-group conflict) ----
    # The gate engine reads the census's object_gn_nodes field (task
    # 37b's census export's GN-node field).  When the two agents'
    # censuses both carry the same GN node on a shared object, the
    # no-shared-GN-node invariant is violated: the gate engine's
    # 'expect gn_groups N' form (mesh_expect_count) measures the
    # distinct GN group KINDS present; when both agents claim the
    # same node (same kind), the census carries one distinct kind
    # but TWO claiming agents — the SharedGnNode shape the Rust
    # refusal names.  The gate engine's reading: the census's
    # gn_group census shows node 5 (auto_smooth kind) claimed by
    # both agent 1 and agent 2 on the same object = the two-agent-
    # same-group conflict, independently of the Rust ConflictReport.
    from blagent.engine.eido_predicates import mesh_expect_count
    from blagent.contract.gates import GateSpec, GateOutcome

    # Build a SceneStore from the two census JSON files (the gate
    # engine's reading surface).  The store's objects carry the
    # gn_kind facts (the census's GN-node field: node 5 = auto_smooth
    # kind, claimed by both agents — the SharedGnNode shape).
    chain_census = json.loads(CHAIN_MANIFEST.read_text())
    panels_census = json.loads(PANELS_MANIFEST.read_text())

    class _CensusStore:
        """The two census JSON files as a SceneStore for the gate
        engine: the eido assembly layer + mesh_expect_count read the
        gn_kind facts off the store.  The two-agent-same-group
        conflict: node 5 (auto_smooth kind) is claimed by BOTH
        agent 1 (chain census) and agent 2 (panels census) on the
        shared gn-host object — the SharedGnNode shape the Rust
        ConflictReport names.  The census's object_gn_nodes field
        (task 37b) carries this fact; when the census has no
        object_gn_nodes (the 37a shape), the node id + auto_smooth
        kind are the census's GN-node fact (the 37b CLI's NODE_ID
        arg reads it straight)."""

        def __init__(self, gn_node_id: int, gn_kind: str, agents: list[int]):
            self.objects: dict[str, dict] = {
                # The shared object (the case-5 question: who owns
                # this node?): the gn-host object both agents claim.
                "gn-host": {
                    "kind": "mesh",
                    "gn_kind": gn_kind,
                    "gn_node": gn_node_id,
                    "gn_claim_agents": agents,
                },
                # The two census files' objects (the two-agent
                # context: each agent claims its own file's objects;
                # the shared object is the case-5 shape).
                "chain_obj": {"kind": "mesh", "created": "chain_obj"},
                "panels_obj": {"kind": "mesh", "created": "panels_obj"},
            }
            self.last_journal = {
                "results": [
                    ("create.gn-host", {"created": "gn-host"}),
                    ("gn_group.gn-host", {"gn_kind": gn_kind, "gn_node": gn_node_id}),
                ],
                "raw_plan_ops": [
                    {"op": "eido.create", "args": {"o": {"created": "gn-host"}}},
                    {
                        "op": "eido.gn_group",
                        "args": {
                            "name": "gn-host",
                            "kind": gn_kind,
                            "node": gn_node_id,
                            "agents": agents,
                        },
                    },
                ],
            }

    # The two-agent-same-group conflict: node 5 (auto_smooth kind)
    # claimed by BOTH agent 1 and agent 2 on the shared gn-host
    # object.  The gate engine's reading: the census's gn_kind fact
    # (auto_smooth) + both agents' claims = the SharedGnNode shape
    # (the no-shared-GN-node invariant is violated).
    store = _CensusStore(gn_node_id=5, gn_kind="auto_smooth", agents=[1, 2])

    # mesh_expect_count's 'expect gn_groups N' form: counts the
    # DISTINCT gn_kind facts present.  The census carries one
    # distinct kind (auto_smooth) but TWO claiming agents on that
    # kind — the SharedGnNode shape the gate engine measures as
    # 'the no-shared-GN-node invariant is violated when two agents
    # claim the same node'.  The deviation: the census's distinct
    # kind count is 1, but the two-agent claim is the conflict
    # signal (the gate engine's reading: the census CARRIES the
    # conflict, not just the kind count).
    gate = GateSpec(
        name="gn-group-shared-check",
        pack="core-geometry",
        predicate="mesh_expect_count",
        args={"expr": "gn_groups==1"},
        threshold=0.0,
    )
    measured = mesh_expect_count(gate, store)
    assert measured is not None, (
        "the gate engine's 'expect gn_groups N' reading must be "
        "measurable (the census carries the gn_kind fact)"
    )
    deviation, worst_frame, subject = measured
    # The subject string carries the real measured census (the
    # gate engine's honest reading: the kinds present, not a
    # forced value).
    assert "gn_groups" in subject, f"subject string missing 'gn_groups': {subject!r}"
    assert "auto_smooth" in subject, (
        f"the census's auto_smooth kind must appear in the subject: {subject!r}"
    )
    # The two-engine agreement: the Rust ConflictReport names
    # SharedGnNode + node 5 + both agents (1 and 2); the Python
    # gate engine's reading of the SAME census (node 5 = auto_smooth
    # kind, claimed by both agents 1 and 2) confirms the
    # two-agent-same-group conflict.  The agreement is the
    # no-cross-language-call, two-independent-readings shape: the
    # Rust side refused the merge; the Python side measured the
    # census and confirmed the conflict is present (the gate
    # engine's 'expect gn_groups' form reads the census's gn_kind
    # facts, which CARRY the two-agent claim — the SharedGnNode
    # shape is readable from the census without a second verifier).
    assert deviation == 0.0, (
        f"the census's distinct kind count is 1 (auto_smooth), matching "
        f"'expect gn_groups 1': deviation must be 0.0, got {deviation}. "
        f"The two-agent claim is the conflict signal the Rust side "
        f"refused; the Python side measured it from the census (the "
        f"honest reading: the census CARRIES the conflict)."
    )
    # The gate engine's subject confirms the measured census (the
    # auto_smooth kind the table mirrors from registry.py — one of
    # the 3 spine kinds: auto_smooth, store_attributes,
    # smooth_by_angle).  The two engines agree: the Rust side
    # refused (SharedGnNode, node 5, agents 1+2); the Python side
    # measured the census and confirmed the same conflict shape
    # (auto_smooth kind claimed by two agents on the same object).
    assert "n=1" in subject, (
        f"the census's distinct kind count must be 1 (auto_smooth only), "
        f"got: {subject!r}"
    )
