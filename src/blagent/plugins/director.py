"""The director: the strong model (Opus through the owner's endpoint) as the working brain of the harness, not a
critic on the side (owner, 21 Dec 2026: "I am giving you that model so that it can work, and also critique"). It
builds: it reads the reference segment by segment and writes the asset list; it answers cards (cards run --api
anthropic --image); it lays the scene out (director layout writes the placements); and it audits the result
(director diff: what is there, at what depth, how it is there, what is missing or misplaced). Nothing of its
context is trimmed: the whole reference, the scene render from the reference viewpoint, every segment crop and
the scene's inventory go in one request. Credentials come from the environment (BLAGENT_OPUS_URL / _MODEL / _KEY, set by the
blagent-opus wrapper from ~/.config/blagent/opus.json), never from a flag, never printed.

  blagent-opus director ping                 one tiny call: is the endpoint alive, which model answers
  blagent-opus director render --project P   a render of the live scene from the reference viewpoint
  blagent-opus director diff --project P     the audit: per segment what is there, depth, how, relations; then
                                            MISSING / MISPLACED / WRONG SHAPE, the room itself, placements to
                                            change; writes director_diff.md and director_assets.json
  blagent-opus director layout --project P   the work: every asset's placement written from the reference, the
                                            shell boxes and the assets' measured bounds -> placements_opus.json
                                            (--apply copies it over placements.json and places)
  blagent-opus cards run --project P --ids a029 --api anthropic --image P/reference.png   it builds a card
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from .agent import chat
from .make import _run_script

PORT = 9846
SYSTEM = ("You are the art director and the layout auditor of a Blender build. You are given a reference photograph of a real room, "
          "a render of the current 3D scene from the same viewpoint, twelve crops of the photograph (segments) and the scene's "
          "inventory with world boxes in millimetres. You read like a set designer: every object, where it stands in depth, how it "
          "is supported or hung, what it touches, how big it is against known sizes. You never guess a size without saying what "
          "you measured it against. You write plain markdown tables and one JSON block, no preamble.")


def _env() -> tuple[str, str, str]:
    url, model, key = os.environ.get("BLAGENT_OPUS_URL", ""), os.environ.get("BLAGENT_OPUS_MODEL", ""), os.environ.get("BLAGENT_OPUS_KEY", "")
    missing = [n for n, v in (("BLAGENT_OPUS_URL", url), ("BLAGENT_OPUS_MODEL", model), ("BLAGENT_OPUS_KEY", key)) if not v]
    if missing:
        raise SystemExit("no credentials in the environment (%s); start through the blagent-opus wrapper" % ", ".join(missing))
    return url, model, key


def _scene_boxes() -> dict:
    code = ("import bpy\nfrom mathutils import Vector\nresult = {}\n"
            "for o in bpy.data.objects:\n    if o.type != 'MESH': continue\n"
            "    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]\n"
            "    result[o.name] = [round(min(v.x for v in bb)*1000), round(max(v.x for v in bb)*1000), round(min(v.y for v in bb)*1000), round(max(v.y for v in bb)*1000), round(min(v.z for v in bb)*1000), round(max(v.z for v in bb)*1000)]\n")
    return _run_script(PORT, code)


def render_reference_view(project: Path, cam: str = "cam_ref") -> Path:
    """A camera inside the front of the room at eye height, wide lens, looking in; EEVEE, the reference's frame."""
    out = project / "renders" / "ref_view.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    code = """
import bpy, math
result = {'ok': False}
try:
    cam = bpy.data.objects.get('cam_ref')
    if cam is None:
        cd = bpy.data.cameras.new('cam_ref'); cam = bpy.data.objects.new('cam_ref', cd); bpy.context.scene.collection.objects.link(cam)
    cam.location = (0.70, 0.06, 1.45); cam.rotation_euler = (math.radians(87), 0, 0); cam.data.lens = 26; cam.data.sensor_width = 36; cam.data.clip_end = 50
    sc = bpy.context.scene; sc.camera = cam
    sc.render.resolution_x = 675; sc.render.resolution_y = 899; sc.render.resolution_percentage = 100
    for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'BLENDER_WORKBENCH'):
        try:
            sc.render.engine = eng; break
        except Exception:
            continue
    if sc.render.engine.startswith('BLENDER_EEVEE'):
        try: sc.eevee.taa_render_samples = 16
        except Exception: pass
    sc.render.image_settings.file_format = 'PNG'; sc.render.filepath = %r
    bpy.ops.render.render(write_still=True)
    result['ok'] = True; result['engine'] = sc.render.engine
except Exception as e:
    result['error'] = repr(e)[:200]
""" % str(out)
    r = _run_script(PORT, code)
    if not r.get("ok"):
        raise RuntimeError("render failed: %s" % r.get("error"))
    return out


def diff(project: Path, max_tokens: int, thinking_budget: int) -> dict:
    url, model, key_env = _env(), None, "BLAGENT_OPUS_KEY"
    image = project / "reference.png"
    if not image.exists():
        raise SystemExit("no reference.png in %s" % project)
    renders = sorted((project / "renders").glob("ref_view*.png"))
    segments = sorted((project / "segments").glob("*.png")) if (project / "segments").exists() else []
    boxes = _scene_boxes()
    inventory = "\n".join("%-42s x %5d..%5d  y %5d..%5d  z %5d..%5d" % ((k[:42],) + tuple(v)) for k, v in sorted(boxes.items()))
    ask = ("Read the reference photograph SEGMENT BY SEGMENT against the render and the inventory. "
           "Coordinates: millimetres; origin at the inner front-left floor corner; X to the right (the room is about 1900 wide in the scene, "
           "say if the photograph says otherwise and by how much); Y into the room (3600 deep in the scene); Z up. The camera stands at the front at eye height looking in. "
           "Known sizes to measure against: the blue ribbed drum about 580 by 880, the stair risers about 170, the table about 750 high, a bucket about 300 by 380.\n\n"
           "For EVERY segment (1 to 12, in order) write a table with one row per distinct object you can see, columns:\n"
           "| object (colour, material, state) | depth: near / mid / far and an estimated Y in mm | how it is there: on the floor, on X, inside X, hanging from X, leaning on X, built in | "
           "relation to its neighbours (left of, in front of, touching, overlapping in the view) | size estimate in mm and what you measured it against | "
           "scene status: PRESENT where it is, MISPLACED (say where it is in the scene and where it should be), WRONG SHAPE (say what is wrong), MISSING | the fix in one line |\n\n"
           "Then three lists:\n"
           "1. MISSING: every object of the photograph with no counterpart in the scene, grouped by segment, with an estimated size and its support (what it stands on or hangs from).\n"
           "2. MISPLACED: every object that exists but sits elsewhere; give the scene position from the inventory and the position it should have.\n"
           "3. WRONG SHAPE: every object whose model contradicts the photograph (the broom, the stairs, the window, the room's size, the door, the landing, where the stair leads).\n\n"
           "Then a section THE ROOM ITSELF: the room's real width, depth and height as the photograph shows them against the scene's 1900 by 3600 by 3650; "
           "where the staircase starts, where it leads, how many steps and what tread; the window: which wall, how far along it, how high, how big, what is in front of it; the door and the landing; the roof and beams.\n\n"
           "Then a section PLACEMENTS TO CHANGE: for every asset in the inventory that must move, one line: name, new pos [x y z] mm, rot [x y z] degrees, and one line why.\n\n"
           "Then ONE JSON block, nothing else in it, the complete asset list the scene needs:\n"
           "```json [{'id': 'b01', 'name': 'snake_case', 'class': 'bucket|drum|cloth|shoe|...', 'size_mm': [x, y, z], 'count': 1, 'support': 'floor|on <name>|line|wall', 'segment': 5, 'exists_as': 'a029 or null'}] ```\n")
    content = [{"type": "text", "text": ask},
               {"type": "text", "text": "IMAGE 1: the reference photograph (675 by 899)."},
               {"type": "image", "path": str(image)}]
    for i, r in enumerate(renders):
        content += [{"type": "text", "text": "IMAGE %d: the scene rendered from the reference viewpoint (%s)." % (2 + i, r.name)},
                    {"type": "image", "path": str(r)}]
    n = 2 + len(renders)
    for s in segments:
        content += [{"type": "text", "text": "IMAGE %d: segment %s (a crop of the photograph, upscaled)." % (n, s.stem)},
                    {"type": "image", "path": str(s)}]
        n += 1
    content += [{"type": "text", "text": "THE SCENE INVENTORY (name, world box mm, x0..x1 y0..y1 z0..z1):\n" + inventory}]
    # the chat() takes text messages and a list of image paths; keep the labels by interleaving through a flat content list
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]
    os.environ.setdefault("BLAGENT_OPUS_KEY_READ", "1")
    t = time.time()
    msg, usage = _chat_blocks(url[0], url[1], msgs, max_tokens, thinking_budget, key_env)
    text = msg.get("content") or ""
    (project / "director_diff.md").write_text(text)
    m = re.search(r"```json\\s*(\\[.*?\\])\\s*```", text, re.S)
    assets = None
    if m:
        try:
            assets = json.loads(m.group(1))
            (project / "director_assets.json").write_text(json.dumps(assets, indent=1))
        except json.JSONDecodeError:
            assets = None
    usage["seconds"] = round(time.time() - t, 1)
    (project / "director_usage.json").write_text(json.dumps({k: v for k, v in usage.items() if k != "reasoning"}, indent=1))
    return {"text": text, "assets": assets, "usage": usage}


def _chat_blocks(url: str, model: str, msgs: list, max_tokens: int, thinking_budget: int, key_env: str) -> tuple[dict, dict]:
    """Flatten the labelled blocks: a text message per label is impossible in one user turn, so the labels are
    joined into one text and the images follow in order; the labels name the order."""
    images, texts = [], []
    for b in msgs[-1]["content"]:
        if b["type"] == "text":
            texts.append(b["text"])
        else:
            texts.append("[image %d follows]" % (len(images) + 1))
            images.append(b["path"])
    flat = [{"role": "system", "content": msgs[0]["content"]}, {"role": "user", "content": "\n\n".join(texts)}]
    return chat(url, model, flat, None, max_tokens, None, thinking_budget, key_env, "budget", "anthropic", images)


def layout(project: Path, max_tokens: int, thinking_budget: int, apply: bool) -> dict:
    """Every asset's placement, written by the model from the reference, the shell boxes and the measured bounds."""
    url, model, key_env = _env()[0], _env()[1], "BLAGENT_OPUS_KEY"
    image = project / "reference.png"
    renders = sorted((project / "renders").glob("ref_view*.png"))
    segments = sorted((project / "segments").glob("*.png")) if (project / "segments").exists() else []
    boxes = _scene_boxes()
    last = {}
    for line in (project / "ledger.jsonl").open():
        r = json.loads(line)
        if r.get("verdict") in ("PASS", "PASS_WITH_NOTE") and r.get("bounds_mm"):
            last[r["id"]] = (r["card"], json.loads(r["bounds_mm"]) if isinstance(r["bounds_mm"], str) else r["bounds_mm"])
    inventory = "\n".join("%-42s x %5d..%5d  y %5d..%5d  z %5d..%5d" % ((k[:42],) + tuple(v)) for k, v in sorted(boxes.items()))
    assets = "\n".join("%s %-40s size x y z = %d %d %d mm (local, base at z 0)" % (cid, v[0][:40], v[1][1] - v[1][0], v[1][3] - v[1][2], v[1][5] - v[1][4]) for cid, v in sorted(last.items()))
    ask = ("You lay out the scene. Write the complete placements for every asset below so that the render matches the photograph. "
           "Coordinates: millimetres; origin at the inner front-left floor corner; X right, Y into the room, Z up; the camera stands at the front at eye height looking in. "
           "The shell boxes are in the inventory: read the room's real proportions from the photograph first and say in two lines whether the shell must change (room size, stair run and where it leads, window wall and position); "
           "then place every asset. Rules: an asset's pos is its local origin in the scene; every asset must rest on something real (the floor at z 0, the top of what it is on by the inventory numbers, a wall face, a line) and must not interpenetrate any box in the inventory or any other placed asset; "
           "use the assets' local sizes below to compute clearances; a thing on a bucket sits at the bucket's top z; a thing hanging on a line has its top at the line; rotated assets use rot in degrees XYZ (prefer multiples of 90 about Z; a thin plate against the left wall uses rot y 90). "
           "Give several copies where the photograph shows several (shoes, pots, cloths) as separate entries with ids like a029#2. "
           "Output: two lines on the shell, then ONE JSON block and nothing else in it: {\"_shell_notes\": \"...\", \"a049\": {\"pos\": [x, y, z], \"rot\": [0, 0, 0], \"on\": \"floor\", \"why\": \"one line\"}, ...} for every asset id.\n\n"
           "ASSETS WITH MEASURED LOCAL SIZES (id name size):\n" + assets)
    content = [{"type": "text", "text": ask}, {"type": "text", "text": "IMAGE 1: the reference photograph."}, {"type": "image", "path": str(image)}]
    n = 2
    for r in renders:
        content += [{"type": "text", "text": "IMAGE %d: the scene rendered from the reference viewpoint (%s)." % (n, r.name)}, {"type": "image", "path": str(r)}]; n += 1
    for sg in segments:
        content += [{"type": "text", "text": "IMAGE %d: segment %s (crop of the photograph)." % (n, sg.stem)}, {"type": "image", "path": str(sg)}]; n += 1
    content += [{"type": "text", "text": "THE SCENE INVENTORY (name, world box mm):\n" + inventory}]
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]
    t = time.time()
    msg, usage = _chat_blocks(url, model, msgs, max_tokens, thinking_budget, key_env)
    text = msg.get("content") or ""
    (project / "director_layout.md").write_text(text)
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    out = None
    if m:
        try:
            out = json.loads(m.group(1))
            (project / "placements_opus.json").write_text(json.dumps(out, indent=1))
        except json.JSONDecodeError:
            out = None
    if apply and out:
        keep = {k: v for k, v in json.loads((project / "placements.json").read_text()).items() if k.startswith("_")}
        (project / "placements.json").write_text(json.dumps({**keep, **{k: v for k, v in out.items() if not k.startswith("_")}}, indent=1))
        from .cards import place
        place(project)
    usage["seconds"] = round(time.time() - t, 1)
    return {"text": text, "placements": out, "usage": usage}


def ping(max_tokens: int = 64) -> dict:
    url, model, _ = _env()
    msg, usage = chat(url, model, [{"role": "user", "content": "Reply with the single word: ready"}], None, max_tokens, None, 0, "BLAGENT_OPUS_KEY", "off", "anthropic")
    return {"model": model, "reply": (msg.get("content") or "").strip()[:80], "usage": {k: v for k, v in usage.items() if k != "reasoning"}}


def add_parser(p):
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("ping")
    g.add_argument("--max-tokens", type=int, default=64)
    r = sub.add_parser("render")
    r.add_argument("--project", required=True)
    d = sub.add_parser("diff")
    d.add_argument("--project", required=True)
    d.add_argument("--max-tokens", type=int, default=32000)
    d.add_argument("--thinking-budget", type=int, default=0)
    l = sub.add_parser("layout")
    l.add_argument("--project", required=True)
    l.add_argument("--max-tokens", type=int, default=32000)
    l.add_argument("--thinking-budget", type=int, default=0)
    l.add_argument("--apply", action="store_true", help="copy the placements over placements.json and place them")


def run_cli(a) -> int:
    if a.cmd == "ping":
        print(json.dumps(ping(a.max_tokens)))
        return 0
    project = Path(a.project).expanduser().resolve()
    if a.cmd == "render":
        print("rendered", render_reference_view(project))
        return 0
    if a.cmd == "layout":
        r = layout(project, a.max_tokens, a.thinking_budget, a.apply)
        print(json.dumps({k: v for k, v in r["usage"].items()}, default=str))
        print("placements:", len([k for k in (r["placements"] or {}) if not k.startswith("_")]) if r["placements"] else "no json block", "| written:", project / "placements_opus.json", "| applied" if a.apply else "")
        return 0
    r = diff(project, a.max_tokens, a.thinking_budget)
    print(json.dumps({k: v for k, v in r["usage"].items()}, default=str))
    print("assets:", len(r["assets"]) if r["assets"] else "no json block", "| written:", project / "director_diff.md")
    return 0


def register() -> None:
    from blagent import extensions
    extensions.register_command("director", add_parser, run_cli, help="the strong model works: asset list, cards with the reference, the layout, the audit")
