from blagent.scene.merge_plan import plan_actions

ITEMS = [("room", "room/model.glb", (0, 0, 0), 0), ("table", "table/model.glb", (-1, 5, 0), 180),
         ("hose", "hose/model.glb", (-1, 0.5, 0), 0), ("rags", None, (0, 0, 0), 0),
         ("new", "new/model.glb", (0, 0, 0), 0), ("ghost", "ghost/model.glb", (0, 0, 0), 0)]


def kinds(existing, **kw):
    return [(a.kind, a.item) for a in plan_actions(ITEMS, set(existing), **kw)]


def test_an_existing_item_is_left_alone_unless_named():
    assert kinds(["room", "table"]) == [("skip", "room"), ("skip", "table"), ("import", "hose"), ("skip", "rags"),
                                        ("import", "new"), ("import", "ghost")]


def test_the_shell_is_never_reimported_unless_named():
    assert kinds(["room"], reimport=["hose"])[0] == ("skip", "room")
    assert kinds(["room", "hose"], reimport=["hose"])[2] == ("import", "hose")


def test_only_a_named_item_moves():
    assert kinds(["table"], moved=["table"])[1] == ("move", "table")


def test_a_removed_item_is_never_imported_and_is_removed_once():
    assert kinds(["room", "table", "rags"], remove=["rags"]) == [("skip", "room"), ("skip", "table"), ("import", "hose"), ("skip", "rags"),
                                                              ("import", "new"), ("import", "ghost"), ("remove", "rags")]
    plan = kinds([], remove=["hose"])                      # a removed item with a file is never imported, and there is nothing to remove
    assert ("skip", "hose") in plan and ("import", "hose") not in plan and ("remove", "hose") not in plan


def test_a_missing_file_is_reported_never_imported():
    assert kinds([], missing=["ghost/model.glb"])[5] == ("missing", "ghost")
