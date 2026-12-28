"""I5 step 1: for each of the 20 crops, run Claude's see.measure() and see.sheet() EXACTLY
as received (byte-for-byte files in the parent folder) and save:
  sheets/<id>.png   the sheet image the models see (S.sheet: patch + magenta masks, 2x)
  measured.json     the measured layer numbers per crop (provenance: measured, this run)
  questions.json    the prompt + json schema per crop (S.question, unchanged)
No Blender scene is touched: bpy is used as a module for image load/save only (probe style).
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
sys.path.insert(0, HERE)

import blagent_see as see                       # Claude's file, as received
import crops

os.makedirs(os.path.join(HERE, "sheets"), exist_ok=True)
out_meas, out_q = {}, {}
t0 = time.time()
for c in crops.quads_01():
    t = time.time()
    meas = see.measure(crops.PHOTO, c["quad01"])
    path = os.path.join(HERE, "sheets", c["id"] + ".png")
    see.sheet(meas, path)
    prompt, schema = see.question(meas)
    out_meas[c["id"]] = {
        "quad_px": [list(p) for p in c["quad"]],
        "src": c["src"],
        "grain": meas["grain"],
        "layers": [{k: (list(v) if hasattr(v, "__len__") else float(v))
                    for k, v in l.items()} for l in meas["layers"]],
    }
    out_q[c["id"]] = {"prompt": prompt, "schema": schema,
                      "n_regions": len(meas["layers"])}
    print(f"{c['id']:20s} {len(meas['layers'])} regions  "
          f"{[round(l['coverage'],2) for l in meas['layers']]}  {time.time()-t:.1f}s")

json.dump(out_meas, open(os.path.join(HERE, "measured.json"), "w"), indent=1)
json.dump(out_q, open(os.path.join(HERE, "questions.json"), "w"), indent=1)
print(f"done in {time.time()-t0:.1f}s -> sheets/, measured.json, questions.json")
