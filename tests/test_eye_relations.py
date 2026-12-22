from blagent.eye.relations import RELATIONS_CODE


def test_the_relations_code_is_self_contained():
    import ast
    ast.parse(RELATIONS_CODE)
    for token in ("parents", "constraints", "drivers", "modifiers", "rigids"):
        assert token in RELATIONS_CODE
