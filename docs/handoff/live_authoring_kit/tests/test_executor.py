from blagent.bridge.executor import Executor

def make(**kw):
    s = {"locked": False, "sel": set(), "rev": 1, "undo": [], "done": []}
    ex = Executor(lambda: s["locked"], lambda: s["sel"], lambda n: s["rev"], s["undo"].append, **kw)
    def prep():
        yield
        yield
    ex.submit("j1", prep, lambda: s["done"].append(1), targets={"drum"}, expect={"drum": 1})
    return ex, s

def run(ex, n=10):
    for _ in range(n): ex.tick()

def test_waits_for_hand_then_one_undo_step():
    ex, s = make(); s["locked"] = True; run(ex); assert not s["done"]
    s["locked"] = False; s["sel"] = {"drum"}; run(ex); assert not s["done"]
    s["sel"] = set(); run(ex); assert s["done"] == [1] and s["undo"] == ["agent:j1"]

def test_stale_and_cancel_change_nothing():
    ex, s = make(); s["rev"] = 2; run(ex); assert ex.log == [("j1", "stale")] and not s["done"]
    ex, s = make(); ex.tick(); ex.cancel(); run(ex); assert not s["done"] and not s["undo"]
