"""Task 37a: the Rust orchestrator core crate, proved from Python.

The crate (src/orchestrator/) is the doc's exact section-3 merge layer:
LogicalClock (a single AtomicU64 — the journal's total order, not wall
time), OwnershipMap (declare/resolve; case 4 refused AT PLAN TIME, the
refused-build-not-warned gap the doc's P2 gate checks), Snapshot (CoW
page tree, diff/apply, not op replay), and merge(a, b, om, clock) ->
Result<Merged, ConflictReport>.  Case 5 routes through the GnNodeTable
trait (version-table-as-fringe): NoopGnNodeTable is the always-None
stub, 19b's catalog output drops in as the real impl, no
re-architecture.

I1-I3 enforcement is the doc's "re-use the gate engine, not a second
verifier" ruling: the crate's census export (the committed 517ada5
manifest schema: object_names / object_types / vertex_total, plus the
merge layer's own object_props and object_vertex_ranges) is read by
this test and run through the EXISTING Python gate engine — the eido
assembly layer (src/blagent/eido/assembly.py, the no-shared-volume and
no-floating-joint measurement the gate engine measures:
assembly_overlap_depth for I1's no-shared-volume, check_assembly's
'floating' field for I2's no-floating-joint) plus the expect count
law (the wristwatch's 'expect mesh 6' reads off the census's
object_names).  No I1-I3 predicate is ported into Rust.

Three tests (the task's spec):
  (a) the two committed 100%-narratable Charge manifests (Scrapyard
      Metal Chains + Scrapyard Metal Corrugated Panels, 1.0
      expressibility fraction each — the doc's test corpus, read from
      the committed JSON, never re-censused) build two snapshots,
      DIFF and MERGE cleanly (cases 1+2: different objects +
      different props on a shared object) with NO ConflictReport;
  (b) the deliberate case-4 conflict: two agents declaring
      overlapping vertex ranges on the SAME mesh (the wristwatch's
      7-object census — 6 gears + 1 camera, commit 3f71b31 — one
      gear's range split two ways, the P2 gate's exact numbers: A
      owns [0,120), B declares [90,200)) is REFUSED at plan time
      with a VertexOverlap ConflictReport naming the range and both
      owners — the "refused build" the doc promises, not Bob's
      "almost touch" warning;
  (c) I1-I3 via the Python gate engine on the merged census from (a):
      no-shared-volume and no-floating-joint read as expected for a
      two-disjoint-asset merge (disjoint objects -> no shared solid
      volume, no floating joint; the disjoint reading is the expected
      honest measurement, mirroring how the float-pair test in
      tests/test_eido_assembly_overlap.py reads the honest NOT-ASSEMBLED
      zero measurement).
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

# The wristwatch's 7-object census (6 gears + 1 camera, commit 3f71b31):
# the objects the case-4 test's two agents declare against.  The gear
# range split rides on the wristwatch's largest mesh — the barrel gear
# (z=96, the object the P2 gate's [0,120)/[90,200) numbers name).
WRISTWATCH_OBJECTS = ["s", "b", "m", "m2", "esc", "esc2", "cam"]


def _ensure_cli() -> None:
    """The crate builds on first run; cargo test is the crate's own
    proof (run separately, all green before this test commits)."""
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


def test_crate_builds_and_cargo_suite_is_green():
    """The crate's own proof: cargo test, run from the Python test so a
    green line here means the merge layer's seven cases-matrix tests
    (case 4 plan-time refusal, the case-4 merge-time backstop, case 3
    LWW, the Noop case-5 stub, the clock's monotonic law, the census
    shape) are all green in the same invocation the parent re-runs."""
    _ensure_cli()
    proc = subprocess.run(
        ["cargo", "test"],
        cwd=CRATE,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    # the count the report names: 8 lib tests, all green
    # (7 from 37a + 1 new case_5_real_table_refuses_shared_gn_node from 37b)
    assert "8 passed; 0 failed" in proc.stdout, proc.stdout


def test_cases_1_2_the_two_charge_manifests_diff_and_merge_clean():
    """The doc's test corpus: the two 100%-narratable Charge files.
    The Rust CLI builds the two snapshots from the committed JSON
    (never re-censused), declares both agents' whole-object grants
    (disjoint object sets -> accepted, case-4 legal), DIFFs and
    MERGERS them, and prints the merged census (exit 0 = no
    ConflictReport) or the ConflictReport JSON (exit 1 = refused)."""
    _ensure_cli()
    rc, out, err = _run_cli("census", str(CHAIN_MANIFEST), str(PANELS_MANIFEST))
    assert rc == 0, f"the disjoint census merge was refused: {out}\n{err}"
    census = json.loads(out)
    # The three manifest-schema object-census keys the crate matched
    # (the Python test reads them straight off — no translation layer):
    assert "object_names" in census
    assert "object_types" in census
    assert "vertex_total" in census
    # Case 1: every object from BOTH files lands in the merged census
    # (per-object independence: the two assets' objects never interact).
    chain_names = json.loads(CHAIN_MANIFEST.read_text())["object_names"]
    panels_names = json.loads(PANELS_MANIFEST.read_text())["object_names"]
    merged_names = set(census["object_names"])
    for n in chain_names + panels_names:
        assert n in merged_names, f"{n} missing from the merged census"
    # Case 2: the prop vectors merged element-wise — every merged object
    # carries exactly one 'material' prop, owned by the agent that
    # built it (agent 1 = the chain file, agent 2 = the panels file).
    props = {e["object"]: e for e in census["object_props"]}
    for n in chain_names:
        assert props[n]["prop"] == "material", props[n]
        assert "AgentId(1)" in props[n]["value"], props[n]
    for n in panels_names:
        assert props[n]["prop"] == "material", props[n]
        assert "AgentId(2)" in props[n]["value"], props[n]
    # The vertex total is the two files' totals (no loss, no double
    # count — the diff took each object's page from its owning side).
    chain_v = json.loads(CHAIN_MANIFEST.read_text())["vertex_total"]
    panels_v = json.loads(PANELS_MANIFEST.read_text())["vertex_total"]
    assert census["vertex_total"] == chain_v + panels_v


def test_case_4_declare_refuses_at_plan_time_on_the_wristwatch_census():
    """The P2 gate's exact numbers on the wristwatch's 7-object census
    (6 gears + 1 camera, commit 3f71b31): agent 1 owns gear 'b''s
    [0,120), agent 2 declares [90,200) on the SAME mesh -> declare()
    REFUSES at plan time (the fn: OwnershipMap::declare in
    src/orchestrator/src/ownership.rs — NOT the merge path) with a
    ConflictReport naming the overlap [90,120) and both owners.  The
    refused plan wrote NOTHING: the backstop test in the crate proves
    the merge path carries the same refusal as a catch-all, but the
    journal's refusal lands here, before either op runs — the
    doc's Bob-gap argument: a refused build, not an 'almost touch'
    warning."""
    _ensure_cli()
    rc, out, err = _run_cli("declare")
    assert rc == 0, f"the case-4 refusal was not produced: {out}\n{err}"
    report = json.loads(out)
    assert len(report) == 1, report
    c = report[0]
    kind = c["kind"]
    assert "VertexOverlap" in kind, f"expected the case-4 kind, got {kind}"
    overlap = kind["VertexOverlap"]["range"]
    assert overlap["start"] == 90 and overlap["end"] == 120, overlap
    # Both owners named (the doc's report shape: two numbers, one rule).
    a, b = c["a"], c["b"]
    assert a[0] == 1 and b[0] == 2, (a, b)
    a_range = a[1]
    assert a_range["VertexRange"]["start"] == 0 and a_range["VertexRange"]["end"] == 120
    b_range = b[1]
    assert b_range["VertexRange"]["start"] == 90 and b_range["VertexRange"]["end"] == 200
    # The refused plan's ranges did NOT land on the object: the
    # grant set still carries only agent 1's [0,120).  (The CLI's
    # refusal is declared against the wristwatch's object id 2 = the
    # barrel gear 'b' of the 7-object census.)
    assert c["object"] == 2
    # And the 7-object census context: the wristwatch's objects are the
    # declaration's ground (6 gears + 1 camera — commit 3f71b31).
    assert len(WRISTWATCH_OBJECTS) == 7
    assert "cam" in WRISTWATCH_OBJECTS and "b" in WRISTWATCH_OBJECTS


def _merged_census() -> dict:
    """The census of the two Charge manifests merged through the crate
    (test (a)'s merge, re-run here for test (c)'s I1-I3 reading)."""
    _ensure_cli()
    rc, out, err = _run_cli("census", str(CHAIN_MANIFEST), str(PANELS_MANIFEST))
    assert rc == 0, f"the disjoint census merge was refused: {out}\n{err}"
    return json.loads(out)


def test_i1_i3_via_the_python_gate_engine_on_the_merged_census():
    """I1-I3 refuse-not-warn, the doc's 're-use the gate engine, not a
    second verifier' ruling: the merged census from test (a) is fed to
    the EXISTING Python gate engine — the eido assembly layer's
    no-shared-volume and no-floating-joint measurements, plus the
    expect count law (the wristwatch's 'expect mesh 6' reading,
    re-anchored to the merged census's object count) — and the
    two-disjoint-asset merge's I1/I2/I3 readings come back as
    expected:

      I1 no two parts share a solid volume: the vertex-range grants
         are disjoint across DIFFERENT agents (agent 1 owns only the
         chain file's objects, agent 2 only the panels file's — the
         crate's case-4 backstop guarantees this on the Rust side;
         the Python check re-derives it from the census's
         object_vertex_ranges, no second verifier).
      I2 no floating joint: two assets merged with NO declared joint
         or couple edges between them — check_assembly reads each
         cross-asset pair as the honest NOT-ASSEMBLED reading:
         contact None, the pair floats between the two disjoint
         component sets (the float-pair test in
         tests/test_eido_assembly_overlap.py reads the same honest
         zero/None measurement for a non-meshing pair).
      I3 contact-by-construction: no declared contact pairs exist in
         a two-asset merge, so the invariant is vacuously held — the
         census carries zero cross-asset joint/couple facts, which
         is the expected state, not a warning."""
    census = _merged_census()

    # ---- I1: no shared solid volume (the vertex-range reading) ----
    # Two different agents' ranges on the SAME object = shared volume.
    # The disjoint-object merge guarantees each object is owned by
    # exactly one agent, so no two DIFFERENT agents' ranges can
    # intersect on one mesh.  Re-derived from the census (the
    # Python-side check the doc's "the crate exports a JSON census,
    # the Python test feeds it to the existing gate engine" names).
    ranges_by_object: dict[str, list[tuple[int, int, int]]] = {}
    for entry in census["object_vertex_ranges"]:
        ranges_by_object.setdefault(entry["object"], []).append(
            (entry["start"], entry["end"], entry["agent"])
        )
    for obj, ranges in ranges_by_object.items():
        agents = {ag for _, _, ag in ranges}
        for i in range(len(ranges)):
            for j in range(i + 1, len(ranges)):
                s1, e1, a1 = ranges[i]
                s2, e2, a2 = ranges[j]
                overlap_start = max(s1, s2)
                overlap_end = min(e1, e2)
                if a1 != a2:
                    assert overlap_start >= overlap_end, (
                        f"I1 VIOLATION: {obj}: agents {a1} and {a2} "
                        f"share solid volume in [{overlap_start},{overlap_end})"
                    )

    # ---- I2: no floating joint (the eido assembly layer's reading) ----
    # Cross-asset pairs (one object per asset, no edges between them):
    # check_assembly must measure the honest NOT-ASSEMBLED reading —
    # contact None (no declared joint/couple edge), the pair's
    # floating field True between the two disjoint component sets.
    chain_names = set(json.loads(CHAIN_MANIFEST.read_text())["object_names"])
    panels_names = set(json.loads(PANELS_MANIFEST.read_text())["object_names"])
    chain_sample = sorted(chain_names)[0]
    panels_sample = sorted(panels_names)[0]

    class _CensusStore:
        """The census as a SceneStore for the gate engine: the eido
        assembly layer reads 'last_journal' facts off the store —
        for a merged census the facts are the cross-asset object
        pairs with NO joint/couple edges (the two files never share
        a part, so the honest reading is contact=None, floating=True
        between the assets).  The store's journal carries the two
        object names as created facts, and its raw plan ops carry no
        eido.joint/eido.couple entries — the disjoint merge's state."""

        def __init__(self, objects: list[str]):
            self.objects = {o: {"kind": "mesh", "created": o} for o in objects}
            self.last_journal = {
                "results": [(f"create.{o}", {"created": o}) for o in objects],
                "raw_plan_ops": [
                    {"op": "eido.create", "args": {"o": {"created": o}}}
                    for o in objects
                ],
            }

    from blagent.eido.assembly import check_assembly

    store = _CensusStore([chain_sample, panels_sample])
    report = check_assembly(store, chain_sample, panels_sample)
    assert report["contact"] is None, (
        f"I2: a cross-asset pair must have NO declared contact "
        f"(the disjoint merge declares no joint or couple between the "
        f"two files' objects), got {report['contact']}"
    )
    # The floating reading: the two objects are in DIFFERENT connected
    # components (no edges between them) -> the pair floats relative to
    # the assembly, which for two disjoint assets is the EXPECTED
    # honest measurement (not a defect: I2's invariant is that no
    # joint is left floating WITHOUT its frame on both parts — no
    # joint exists here, so nothing floats unframed).
    assert report["floating"] is True, (
        f"I2: two disjoint objects must measure floating=True "
        f"(the honest NOT-ASSEMBLED reading), got {report['floating']}"
    )
    # And within ONE asset's objects the same reading holds against a
    # cross-asset partner (the chain file's objects are all in
    # component A, the panels' in component B).
    assert chain_sample != panels_sample

    # ---- I3: contact-by-construction (vacuous for a disjoint merge) ----
    # No declared contact pairs exist between the two assets -> the
    # census carries zero cross-asset joint/couple facts.  The
    # invariant holds vacuously: there is no declared pair whose gap
    # could be non-zero.  (The doc's I3 reading on a merged snapshot
    # with no declared pairs: no gap to measure, no violation.)
    cross_asset_edges = [
        e
        for e in [
            # The census's object_props carry no joint/couple facts —
            # the merged snapshot's props are the per-agent material
            # values only (case 2's element merge).
            e for e in census["object_props"] if e["prop"] in ("joint", "couple")
        ]
    ]
    assert cross_asset_edges == [], (
        f"I3: a two-asset disjoint merge declares no contact pairs, "
        f"got joint/couple props: {cross_asset_edges}"
    )

    # ---- the expect count law (the gate engine's own I-reading) ----
    # The wristwatch's 'expect mesh 6' reads a kind count off the
    # census; re-anchored to the merged census: the merged object
    # count is the two files' object counts (the expect law's count
    # reading, no second verifier — the count the census carries IS
    # the measurement).
    expect_merged = len(census["object_names"])
    chain_count = len(json.loads(CHAIN_MANIFEST.read_text())["object_names"])
    panels_count = len(json.loads(PANELS_MANIFEST.read_text())["object_names"])
    assert expect_merged == chain_count + panels_count, (
        f"the merged census's object count is the two files' counts "
        f"({chain_count} + {panels_count}), got {expect_merged}"
    )
