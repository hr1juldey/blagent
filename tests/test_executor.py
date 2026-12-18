import pytest

from blagent.contract.common import ExitCode, RefusalError
from blagent.contract.plan import Plan


def _plan(gates=None, allow_save=False):
    return Plan.model_validate({
        "intent": "move the cube up",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [1.0, 0.0, 2.0]}}],
        "gates": gates or ["contact"],
        "allow_save": allow_save,
    })


def test_plan_passes_and_journal_records(store, dispatcher):
    before = list(store.objects["Cube"]["location"])
    journal = dispatcher.executor.execute(_plan())
    assert journal.status == "passed"
    assert store.objects["Cube"]["location"] != before
    assert journal.ops[0].ok
    assert journal.saved is False


def test_unknown_op_refuses_before_mutation(store, dispatcher):
    plan = Plan.model_validate({"intent": "bad op",
                                "ops": [{"op": "transform.teleport", "args": {}}],
                                "gates": []})
    with pytest.raises(RefusalError):
        dispatcher.executor.execute(plan)
    assert store.state_hash() == dispatcher.store.state_hash()


def test_block_gate_failure_rolls_back(store, dispatcher):
    # a move that sinks the cube below the floor = the defect the gate catches
    plan = Plan.model_validate({
        "intent": "sink the cube",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [0.0, 0.0, -1.0]}}],
        "gates": ["contact"],
    })
    journal = dispatcher.executor.execute(plan)
    assert journal.status == "rolled_back"
    assert journal.exit_code == ExitCode.GATE_FAILED
    # rollback removed both the defect and the op's effect
    assert "penetration" not in store.objects["Cube"]
    assert store.objects["Cube"]["location"] == [0.0, 0.0, 0.0]


def test_allow_save_only_writes_when_gates_pass(store, dispatcher):
    sinking = Plan.model_validate({
        "intent": "sink",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "location": [0.0, 0.0, -0.5]}}],
        "gates": ["contact"], "allow_save": True,
    })
    journal = dispatcher.executor.execute(sinking)
    assert journal.status == "rolled_back"
    assert store.saved is False  # binding law 2: never save through a failed gate

    journal = dispatcher.executor.execute(_plan(allow_save=True))
    assert journal.status == "passed"
    assert store.saved is True


def test_bad_arg_typo_refuses_with_did_you_mean(store, dispatcher):
    plan = Plan.model_validate({
        "intent": "typo",
        "ops": [{"op": "material.set_input",
                 "args": {"target": {"kind": "named", "value": "Cube"},
                          "input": "roughnes", "value": 0.5}}],
        "gates": [],
    })
    with pytest.raises(RefusalError) as e:
        dispatcher.executor.execute(plan)
    assert "roughness" in (e.value.refusal.fix or "")


def test_selector_resolving_to_nothing_refuses(store, dispatcher):
    plan = Plan.model_validate({
        "intent": "ghost",
        "ops": [{"op": "transform.set_location",
                 "args": {"target": {"kind": "named", "value": "Ghost"},
                          "location": [0, 0, 0]}}],
        "gates": [],
    })
    journal = dispatcher.executor.execute(plan)
    assert journal.status == "refused"
    assert journal.exit_code == ExitCode.REFUSED
