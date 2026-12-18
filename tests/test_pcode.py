import pytest

from blagent.contract.common import RefusalError
from blagent.engine.pcode import Fuel, PCodeMachine


def _host():
    calls = []

    def place(name, location):
        calls.append((name, location))
        return {"changed": [name]}

    return place, calls


def test_imports_refused():
    m = PCodeMachine(host={})
    with pytest.raises(RefusalError) as e:
        m.compile("import os\n")
    assert "no ambient authority" in e.value.refusal.message


def test_attribute_access_refused():
    m = PCodeMachine(host={})
    with pytest.raises(RefusalError) as e:
        m.compile("x = os.path\n")
    assert "attribute access is refused" in e.value.refusal.message


def test_function_def_refused():
    m = PCodeMachine(host={})
    with pytest.raises(RefusalError):
        m.compile("def f():\n    return 1\n")


def test_generative_loop_through_host_calls():
    place, calls = _host()
    m = PCodeMachine(host={"place": place})
    out = m.run(
        "n = 0\n"
        "for i in range(4):\n"
        "    for j in range(3):\n"
        "        place(f\"brick\", [i, j, 0])\n"  # f-strings are JoinedStr -> refused
    ) if False else m.run(
        "for i in range(4):\n"
        "    for j in range(3):\n"
        "        place('brick', [i, j, 0])\n"
        "n = 12\n"
    )
    assert len(calls) == 12
    assert m.host_calls == 12
    assert calls[4] == ("brick", [1, 1, 0])


def test_undefined_name_names_valid_hosts():
    place, _ = _host()
    m = PCodeMachine(host={"place": place})
    with pytest.raises(RefusalError) as e:
        m.run("palce('x', [0, 0, 0])\n")
    assert "known hosts: place" in (e.value.refusal.fix or "")


def test_fuel_kills_runaway_loop():
    m = PCodeMachine(host={}, max_steps=1000)
    with pytest.raises(Fuel):
        m.run("while 1:\n    n = 1\n")


def test_host_call_budget():
    place, calls = _host()
    m = PCodeMachine(host={"place": place}, max_host_calls=5)
    with pytest.raises(Fuel):
        m.run("for i in range(50):\n    place('b', [i, 0, 0])\n")
    assert len(calls) <= 6


def test_math_and_conditionals():
    m = PCodeMachine(host={})
    out = m.run(
        "x = 3\n"
        "y = x * 4 - 2\n"
        "if y > 9:\n"
        "    z = y / 2\n"
        "else:\n"
        "    z = 0\n"
    )
    assert out is None  # statements produce no value; last Expr does
    m2 = PCodeMachine(host={})
    assert m2.run("x = 5\nx\n") == 5
