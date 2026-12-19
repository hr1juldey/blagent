"""The film plugin — cue-level narrative film for blagent.

Registers itself with the kernel's extension surface (extensions.py):
the 'story' command, the 'feature' vault format (compiler, outputs,
sync) and the 'story' gate. The kernel (story/, engine/, cli.py) is
not edited for a film: a new film is DATA (its DSL + meta + songs.json
+ mix.json in its vault), a new need is a new plugin.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from . import gate, plan, vse
from .cues import FilmScript, load_film, write_vault
from .film_html import render_film
from .gate import check_vault, compile_vault_film, story_evidence
from .importer import import_to_vault
from .timing import load_measured


_SOURCE: dict[int, str] = {}   # id(film) -> vault path (the watcher's sync needs it)


def compile_feature(path: str) -> FilmScript:
    """Vault -> timed film (the kernel's compile_vault delegates here)."""
    film = compile_vault_film(path)
    _SOURCE[id(film)] = str(path)
    return film


def outputs(path: str, film: FilmScript) -> dict[str, str]:
    """timeline.json, animatic.html, MIX_PLAN.md (+ mix.json/songs.json
    defaults on first run) — the vault's compiled, never hand-edited files."""
    p = Path(path)
    (p / "timeline.json").write_text(
        json.dumps(film.timeline(), indent=1, ensure_ascii=False), encoding="utf-8")
    (p / "animatic.html").write_text(render_film(film), encoding="utf-8")
    plan.write_plan(str(p), film)
    return {"timeline": str(p / "timeline.json"), "html": str(p / "animatic.html"),
            "mix_plan": str(p / "MIX_PLAN.md")}


def sync(film: FilmScript, port: int = 9841, scene: str | None = None,
         mode: str = "storyboard") -> dict[str, Any]:
    return vse.sync(film, port=port, scene=scene, vault=_SOURCE.get(id(film)), mode=mode)


def _print_evidence(ev: dict[str, Any]) -> None:
    print(f"{ev['title']}  {ev['format']}  {ev['duration_s']:.0f}s  "
          f"{ev['n_scenes']} scenes  {ev['n_cues']} cues  {ev['n_spoken']} lines  "
          f"{ev['words']} words  {ev['words_per_min']} wpm  measured {ev['measured_cues']}")
    for s in ev["scenes"]:
        print(f"  {s['id']:>4} {s['t0']:7.1f}-{s['t1']:7.1f}  {s['job']:8} "
              f"{s['words']:4d} w  {s['wpm']:3d} wpm")
    print(f"  dead air {ev['dead_air_s']}s (longest {ev['dead_air_longest_s']}s)  "
          f"overlaps {len(ev['overlaps'])}  long cues {len(ev['long_cues'])}  "
          f"no direction {len(ev['no_direction'])}")
    for d in ev["density"]:
        print(f"  minute {d['minute']:02d}: {d['flag']} ({d['words']} words)")
    for i in ev["issues"]:
        print(f"  ISSUE {i}")
    print(f"  story gate: {'PASS' if ev['ok'] else 'FAIL'}"
          + (f"  locked -> {ev['lock_file']}" if ev.get("locked") else ""))


def add_parser(p: argparse.ArgumentParser) -> None:
    ss = p.add_subparsers(dest="scmd", required=True)
    i = ss.add_parser("import", help="cue DSL (+ meta) -> vault, compile, plan, gate, lock")
    i.add_argument("dsl")
    i.add_argument("--vault", required=True)
    i.add_argument("--meta", help="narrative layer JSON (jobs, why, logline, notes)")
    i.add_argument("--no-lock", action="store_true")
    i.add_argument("--json", action="store_true")
    c = ss.add_parser("check", help="recompile the vault, run the story gate, lock on pass")
    c.add_argument("vault")
    c.add_argument("--no-lock", action="store_true")
    c.add_argument("--json", action="store_true")
    r = ss.add_parser("report", help="gate evidence only (never locks)")
    r.add_argument("vault")
    r.add_argument("--json", action="store_true")
    y = ss.add_parser("sync", help="film EDL -> Blender by mix.json (bridge on --port); "
                                     "default: the Storyboarding template's Edit scene")
    y.add_argument("vault")
    y.add_argument("--port", type=int, default=9841)
    y.add_argument("--mode", choices=("storyboard", "vse"), default="storyboard",
                   help="storyboard: shot scenes held as scene strips in the Edit (default); "
                        "vse: flat strips in a Video Editing scene")
    y.add_argument("--scene", default=None,
                   help="the sequencer scene (default: Edit for storyboard, Timeline for vse)")
    y.add_argument("--subtitles", action="store_true",
                   help="also put Bengali + English subtitle strips in (off by default)")
    y.add_argument("--json", action="store_true")
    v = ss.add_parser("voice", help="lines -> captions -> stems through blvoice (stand-in cast; re-times the film)")
    v.add_argument("vault")
    v.add_argument("--limit", type=int, default=0, help="render only the first N lines (smoke test)")
    v.add_argument("--no-render", action="store_true", help="compile the captions only (voice_job.jsonl)")
    v.add_argument("--json", action="store_true")
    h = ss.add_parser("html", help="write animatic.html + MIX_PLAN.md")
    h.add_argument("vault")


def run(a: argparse.Namespace) -> int:
    vault = str(Path(a.vault).resolve())
    if a.scmd == "import":
        res = import_to_vault(a.dsl, vault, a.meta or None)
        film = res["film"]
        outputs(vault, film)
        ev = check_vault(vault, lock=not a.no_lock)
    elif a.scmd in ("check", "report"):
        ev = story_evidence(vault) if a.scmd == "report" \
            else check_vault(vault, lock=not a.no_lock)
        if a.scmd == "check":
            outputs(vault, compile_vault_film(vault))
    elif a.scmd == "sync":
        film = compile_vault_film(vault)
        res = vse.sync(film, port=a.port, scene=a.scene, vault=vault, mode=a.mode,
                       subtitles=a.subtitles)
        scene = a.scene or (vse.EDIT_SCENE if a.mode == "storyboard" else "Timeline")
        landed = sum(1 for o in (res["reply"].get("result") or {}).get("ops", [])
                     if o.get("ok") and o["op"] in ("vse.add_color_strip", "vse.add_sound_strip",
                                                     "vse.add_scene_strip", "vse.add_text_strip",
                                                     "vse.add_marker"))
        refusal = (res["reply"].get("result") or {}).get("refusal") or {}
        res.update(landed=landed, ok=bool(res["reply"].get("ok")), refusal=refusal, mode=a.mode)
        if a.json:
            print(json.dumps(res, indent=2, ensure_ascii=False, default=str))
        elif res["ok"]:
            c = res["counts"]
            what = ""
            if a.mode == "storyboard":
                what = (f"{c.get('shot_scenes', 0)} new shot scenes, {c.get('scene_strips', 0)} scene strips, "
                        f"{c.get('boards', 0)} boards drawn, {c.get('sound', 0)} voice/music/sfx strips"
                        + (f" ({c['standin']} stand-in voices)" if c.get("standin") else "") + ", ")
            print(f"{what}{landed} ops landed in scene '{scene}' "
                  f"(port {a.port}, {a.mode}); sequencer on screen")
        else:
            print(f"REFUSED by the bridge: {refusal.get('message')} — nothing was changed")
        return 0 if res["ok"] else 1
    elif a.scmd == "voice":
        from . import voice as _voice
        res = _voice.stage(vault, limit=a.limit, render=not a.no_render)
        if a.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(f"{res['jobs']} lines compiled ({res['script']} with a written direction, "
                  f"{len(res['asked'])} on the speaker's base, listed to ask)")
            for spk, vv in res["cast"].items():
                print(f"  {spk:12s} stand-in {vv}")
            if res.get("quality"):
                q = res["quality"]
                print(f"rendered in {res['wall_s']}s -> {res['measured_csv']}")
                print(f"quality: {q['n']} clips, highest peak {q['peak_max_dbfs']} dBFS, "
                      f"start blow-ups {len(q['start_blowups'])}")
                for cid in q["start_blowups"][:10]:
                    print(f"  START BLOW-UP {cid}")
            else:
                print("captions written to voice_job.jsonl (no render)")
        return 0
    elif a.scmd == "html":
        film = compile_vault_film(vault)
        out = outputs(vault, film)
        print(out["html"]); print(out["mix_plan"])
        return 0
    if a.json:
        print(json.dumps(ev, indent=2, ensure_ascii=False))
    else:
        _print_evidence(ev)
    return 0 if ev["ok"] else 1


def register() -> None:
    from blagent import extensions
    extensions.register_command("story", add_parser, run,
                                help="cue-level film: import a cue DSL, gate it, mix it, show it in the VSE")
    extensions.register_format("feature", loader=load_film, compiler=compile_feature,
                               sync=sync, outputs=outputs)
    extensions.register_gate("story", gate.story_gate)
