"""geo: the plugin that reaches nodekit (the procedural-blender-nodes skill) from blagent. No Blender here:
the parser, the skill path, and that the golden holds every corpus program."""
import json
from pathlib import Path

from blagent.plugins import geo


def test_skill_has_library_catalog_and_golden():
    assert (geo.SKILL / "nodekit" / "graph.py").exists()
    assert (geo.SKILL / "references" / "catalog" / "bpy-5.3.gn.md").exists()
    golden = json.loads((geo.SKILL / "tests" / "golden" / "bpy-5.3.json").read_text())
    for name in geo.CORPUS:
        assert golden["digests"][name], name
    assert len(golden["digests"]) >= 29


def test_parser_registers_every_command():
    import argparse

    root = argparse.ArgumentParser()
    p = root.add_subparsers(dest="cmd", required=True).add_parser("geo")
    geo.add_parser(p)
    a = root.parse_args(["geo", "golden", "--write"])
    assert a.geo_cmd == "golden" and a.write is True and a.port == 9841
    a = root.parse_args(["geo", "run", "house_gn"])
    assert a.program == "house_gn" and a.scene == geo.SCENE
