"""geo: nodekit's Geometry Nodes vocabulary (the procedural-blender-nodes skill) from blagent.

One kernel, two vocabularies: `blagent s3d` runs solid programs, `blagent geo` runs node graphs. Both are
held to the same standard: a program is a builder, its proof is the evaluated geometry, its record is a digest
in tests/golden. The library, the catalog, the guard and the corpus live in the skill (one copy, under its own
git history); this plugin is the bridge to it: build a corpus program in the live Blender, or run its proofs.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SKILL = Path(os.environ.get("NODEKIT_SKILL", Path.home() / ".agents/skills/procedural-blender-nodes"))
CORPUS = ["house_gn", "sdf_blend", "closure_scatter", "bundle_parts", "growth_repeat", "csv_points",
          "gizmo_control", "hair_cap", "cloth_flag", "fence_run"]
SCENE = "NK Corpus"

PRE = f"""
import sys, bpy
sys.path.insert(0, {str(SKILL)!r}); sys.path.insert(0, {str(SKILL)!r} + "/templates")
from nodekit.graph import Graph
from nodekit import inspect
import corpus
"""


def _client(port: int):
    from blagent.engine.lanes import SyncBridgeClient

    return SyncBridgeClient(port=port, session="geo", timeout=240)


def _script(c, code: str) -> dict:
    r = c.request("act", {"ops": [{"op": "script.run", "args": {"code": PRE + code}}]})
    if not r.get("ok"):
        return {"refusal": r.get("refusal")}
    op = r["result"]["ops"][0]
    return {"refusal": {"message": f"script failed: {op}"} } if not op.get("ok") else {"result": op.get("result")}


def ensure_scene(c, scene: str) -> dict:
    """A scene beside the film's: ground, sun, camera, world (scene common sense: it must be visible)."""
    return _script(c, f"""
scene = bpy.data.scenes.get({scene!r}) or bpy.data.scenes.new({scene!r})
if "ground" not in bpy.data.objects:
    me = bpy.data.meshes.new("ground"); me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("ground", me); scene.collection.objects.link(g); g.location = (10, 0, -0.001)
    mat = bpy.data.materials.new("ground grey"); mat.diffuse_color = (0.45, 0.45, 0.45, 1); me.materials.append(mat)
sun = bpy.data.objects.get("sun") or bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.0; sun.rotation_euler = (0.9, 0.2, 0.6)
if sun.name not in scene.collection.objects: scene.collection.objects.link(sun)
cam = bpy.data.objects.get("corpus camera") or bpy.data.objects.new("corpus camera", bpy.data.cameras.new("corpus camera"))
cam.location = (26, -26, 18); cam.rotation_euler = (1.0, 0, 0.8)
if cam.name not in scene.collection.objects: scene.collection.objects.link(cam)
scene.camera = cam
scene.world = scene.world or bpy.data.worlds.new("NK world"); scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.65, 0.7, 1)
result = {{"scene": scene.name}}
""")["result"]


def build_live(program: str, port: int, scene: str = SCENE, x: float | None = None) -> dict:
    """Build one corpus program in the live Blender, in its own scene; returns the evaluated proof."""
    c = _client(port)
    ensure_scene(c, scene)
    if program == "fence_run":
        code = f"""
scene = bpy.data.scenes[{scene!r}]
cu = bpy.data.curves.get("fence line") or bpy.data.curves.new("fence line", "CURVE"); cu.dimensions = "3D"
if not cu.splines:
    sp = cu.splines.new("POLY"); sp.points.add(3)
    for pt, co in zip(sp.points, [(8, -8, 0), (12, -9, 0), (16, -8, 0), (20, -10, 0)]):
        pt.co = (*co, 1.0)
line = bpy.data.objects.get("fence line") or bpy.data.objects.new("fence line", cu)
if line.name not in scene.collection.objects: scene.collection.objects.link(line)
w = Graph("Fence Wrapper", description="live fence", modifier=True)
oi = w.node("GeometryNodeObjectInfo", props={{"transform_space": "RELATIVE"}}, Object=line)
gn = w.group(corpus.build("fence_run")["tree"])
w.connect(oi["Geometry"], gn.i("Geometry"))
w.output("Geometry", "GEOMETRY", gn.out); w.finish()
old = bpy.data.objects.get("fence_run")
if old is not None: bpy.data.objects.remove(old, do_unlink=True)
ob = bpy.data.objects.new("fence_run", bpy.data.meshes.new("fence_run")); scene.collection.objects.link(ob)
ob.modifiers.new("fence", "NODES").node_group = w.nt
tree = w.nt
"""
    else:
        code = f"""
scene = bpy.data.scenes[{scene!r}]
old = bpy.data.objects.get({program!r})
if old is not None: bpy.data.objects.remove(old, do_unlink=True)
prog = corpus.build({program!r})
tree, host = prog["tree"], prog.get("mesh")
if hasattr(tree, "is_modifier"): tree.is_modifier = True
ob = bpy.data.objects.new({program!r}, host if host is not None else bpy.data.meshes.new({program!r}))
scene.collection.objects.link(ob)
ob.location = ({x if x is not None else 0.0}, 0.0, 0.0)
ob.modifiers.new({program!r}, "NODES").node_group = tree
"""
    code += f"""
if bpy.context.window is not None:
    bpy.context.window.scene = scene
scene.frame_set(1)
st = inspect.evaluated_stats(ob)
warns = [f"{{x.type}}: {{x.message}}" for x in ob.modifiers[0].node_warnings]
result = {{"program": {program!r}, "tree": tree.name, "nodes": len(tree.nodes), "verts": st["verts"], "curves": st.get("curves", 0),
          "closed": st.get("closed"), "size_m": st.get("size"), "scale": st.get("scale", "ok"), "warnings": warns,
          "digest": inspect.digest(ob)["digest"]}}
"""
    return _script(c, code)


def _tool(cmd: str, *args: str) -> int:
    """Run one of the skill's proofs (golden, catalog, verbs, guard, check) with the Blender blagent knows."""
    exe = os.environ.get("BLENDER")
    env = dict(os.environ)
    if exe is None:
        for cand in (Path.home() / ".hermes/cache/scratch/blender-flatpak", Path("/usr/bin/blender")):
            if cand.exists():
                env["BLENDER"] = str(cand)
                break
    done = subprocess.run([sys.executable, str(SKILL / "scripts" / "nodes_tools.py"), cmd, *args],
                          cwd=SKILL, env=env, capture_output=True, text=True)
    lines = [ln for ln in done.stdout.splitlines() if not ln.startswith("  ")]
    print("\n".join(lines[-12:]) if lines else done.stderr[-2000:])
    return done.returncode


def add_parser(p: argparse.ArgumentParser) -> None:
    p.add_argument("--port", type=int, default=9841, help="the live Blender's bridge (default 9841)")
    ss = p.add_subparsers(dest="geo_cmd", required=True)
    r = ss.add_parser("run", help="build a corpus program in the live Blender's NK Corpus scene; reports the evaluated proof")
    r.add_argument("program", help=f"a corpus program: {' | '.join(CORPUS)}")
    r.add_argument("--scene", default=SCENE)
    r.add_argument("--x", type=float, help="where along the row to place it (meters)")
    g = ss.add_parser("golden", help="library and corpus built twice in fresh Blenders; agree + hold to tests/golden")
    g.add_argument("--write", action="store_true", help="record the digests for this Blender version")
    ss.add_parser("catalog", help="the node catalog held to the one generated from the live Blender")
    ss.add_parser("verbs", help="the 5.2+ verbs, built and evaluated in Blender")
    ss.add_parser("guard", help="the guard at the verb, tested in Blender")


def run_cli(a: argparse.Namespace) -> int:
    if a.geo_cmd == "run":
        out = build_live(a.program, a.port, a.scene, a.x)
        if "refusal" in out:
            print("REFUSED:", out["refusal"])
            return 1
        r = out["result"]
        print(f"{r['program']:<16} {r['tree']:<28} {r['nodes']:>3} nodes  {r['verts']:>6} verts  {r['curves']:>4} curves  "
              f"closed {r['closed']}  size {r['size_m']} m  scale {r['scale']}  {r['digest']}")
        for w in r["warnings"]:
            print("  WARNING", w)
        return 0 if (r["verts"] or r["curves"]) and r["scale"] != "foolish" and not r["warnings"] else 1
    if a.geo_cmd == "golden":
        return _tool("golden", *(["--write"] if a.write else []))
    if a.geo_cmd == "catalog":
        return _tool("catalog")
    if a.geo_cmd in ("verbs", "guard"):
        return _tool(a.geo_cmd)
    return 2


def register() -> None:
    from blagent import extensions

    extensions.register_command("geo", add_parser, run_cli,
                                help="nodekit node graphs in the live Blender, held to digests (run / golden / catalog / verbs / guard)")
