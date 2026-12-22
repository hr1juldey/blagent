"""PLACES.md from plan.py and the script: every place, its city, its speakers with direction, cone and lines.
Run: uv run python films/chhayar_pakhi/places/places_md.py"""
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import plan  # noqa: E402

spec = importlib.util.spec_from_file_location("story_build", ROOT / "tests/fixtures/chhayar_pakhi_build_v2.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
rows, starts, total = mod.build()
ids = {}
for r in rows:
    if r["kind"] in ("D", "V", "DEC") and r["spk"]:
        ids.setdefault(r["scene"], {}).setdefault(r["spk"], []).append(r["id"])

L = ["# The places of ছায়ার পাখি (where the audio happens)", "",
     "Two cities, Mumbai and Bengaluru (owner, 19 Dec 2026). Built from the script's own headings. Meters. Rooms by the",
     "HouseGN program from `places.json`; one Speaker per speaking character per scene, aimed at the one it speaks to;",
     "a LISTEN empty at the camera (the listener for the ray tracing). Voice over (ARKA_VO, CHHOTO_VO) is never in a room.",
     "", "A Blender speaker sounds along its local minus Z (a camera's axis) and defaults to a 360 degree cone: omni,",
     "aimed at the floor. Every speaker here carries a cone by kind (inner, outer, level outside) and a facing point:", ""]
for kind, (i, o, v) in plan.CONES.items():
    L.append(f"- {kind}: inner {i:.0f}, outer {o:.0f}, outside {v}")
L.append("")
for p in plan.PLACES:
    f = p["footprint"]
    L += [f"## {p['name']}  ({f[0]} by {f[1]} m, {p['wall_height']} m{' ceiling' if p['ceiling'] else ', open'}): scenes {', '.join(p['scenes'])}", "",
          p["note"] + ".", "", "| speaker | kind | at (x y z) | faces | scenes | lines |", "|---|---|---|---|---|---|"]
    for s in p["speakers"]:
        n = sum(len(ids.get(sc, {}).get(s["character"], [])) for sc in s["scenes"]) if s["character"] else 0
        L.append(f"| {s['name']} | {s['kind']} | {' '.join(str(v) for v in s['at'])} | {' '.join(str(v) for v in s['faces'])} | {', '.join(s['scenes'])} | {n} |")
    L += ["", f"Listener (camera): {' '.join(str(v) for v in p['listener'])}.  Surfaces: {p['surfaces']['floor']} floor, "
          f"{p['surfaces']['walls']} walls, {p['surfaces']['ceiling']} ceiling; absorbers: {', '.join(p['surfaces']['absorbers']) or 'none'}.", ""]
vo = {c: sum(len(ids.get(sc, {}).get(c, [])) for sc in v["scenes"]) for v in plan.VO for c in [v["character"]]}
L += ["## Voice over (with the listener, never in a room)", "", f"ARKA_VO {vo['ARKA_VO']} lines, CHHOTO_VO {vo['CHHOTO_VO']} lines.", "",
      "## What is not decided yet", "",
      "- The ray tracing of sound starts after the owner walks through these rooms (his hold, 19 Dec 2026).",
      "- Voices: Orko's reference sample is with the owner; other voices come from him; IndicF5 is installed in blvoice.",
      "- A Speaker carries its line ids in `spk_lines`; binding the VSE sound strips to speakers is the next step.", ""]
(HERE / "PLACES.md").write_text("\n".join(L))
print(len(L), "lines written")
