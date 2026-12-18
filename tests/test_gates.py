from blagent.contract.common import Severity
from blagent.contract.gates import CONTACT_PACK, GateSpec, OverrideEntry
from blagent.engine.gates import GateEngine
from blagent.engine.gates import GateOutcome


def test_defaults_are_warn_without_provenance():
    g = GateSpec(name="x.style_drift", predicate="palette_drift", pack="style", pack_version=1)
    assert g.severity == Severity.WARN  # G7: no story, no BLOCK


def test_override_threshold_wins():
    eng = GateEngine([CONTACT_PACK], store=type("S", (), {"penetration": lambda self: 7.0})())
    eng.register_predicate("mesh_penetration", lambda g, s: (s.penetration(), None, None))
    gate = CONTACT_PACK.gates[0]  # contact.penetration BLOCK, threshold 0.0
    results = eng.evaluate([gate])
    assert results[0].outcome == GateOutcome.FAIL

    # the user's need changed: 10mm slop is fine for this project
    eng.record_override(OverrideEntry(gate=gate.name, old_threshold=0.0,
                                       new_threshold=10.0, scope="project",
                                       reason="blockout phase, no precision needed"))
    results = eng.evaluate([gate])
    assert results[0].outcome == GateOutcome.PASS
    assert results[0].value == 7.0


def test_waive_makes_failure_visible_not_silent():
    eng = GateEngine([CONTACT_PACK], store=type("S", (), {"penetration": lambda self: 7.0})())
    eng.register_predicate("mesh_penetration", lambda g, s: (s.penetration(), None, None))
    gate = CONTACT_PACK.gates[0]
    eng.record_override(OverrideEntry(gate=gate.name, old_threshold=0.0, new_threshold=None,
                                       scope="plan", reason="waived once"))
    results = eng.evaluate([gate])
    assert results[0].outcome == GateOutcome.WAIVED
    assert results[0].value == 7.0  # the number stays in the report


def test_redundancy_flag_proposes_not_applies():
    eng = GateEngine([CONTACT_PACK], store=type("S", (), {"penetration": lambda self: 0.0})())
    eng.register_predicate("mesh_penetration", lambda g, s: (s.penetration(), None, None))
    gate = CONTACT_PACK.gates[0]
    for _ in range(5):
        eng.evaluate([gate])
        eng.record_override(OverrideEntry(gate=gate.name, old_threshold=0.0,
                                           new_threshold=None, scope="plan", reason="noise"))
    assert gate.name in eng.flag_redundant()
