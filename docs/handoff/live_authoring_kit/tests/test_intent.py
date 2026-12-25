from blagent.scene.intent import from_speech, from_commit
LEX = {"more pleats": {"param": "fullness", "dir": 1, "kinds": {"saree"}}}
OBJ = {"ITEM_saree": "saree", "ITEM_drum": "drum"}
say = lambda t, att=None, sel=(): from_speech(t, att, list(sel), LEX, OBJ)

def test_pointed_object_beats_selection_for_this():
    i = say("isko more pleats", att="ITEM_saree", sel=["ITEM_drum"])
    assert i["action"] == "set_param" and i["target"] == "ITEM_saree"

def test_never_guesses():
    assert say("make it shinier", sel=["ITEM_drum"])["action"] == "escalate"
    assert say("more pleats", sel=["ITEM_drum"])["reason"] == "param_not_on_object"
    assert say("more pleats")["reason"] == "which_object"

def test_stop_and_agent_moves_ignored():
    assert say("ruko")["action"] == "stop"
    assert from_commit({"by": "agent", "changes": [{"k": "moved", "name": "a", "to": ()}]}) == []
