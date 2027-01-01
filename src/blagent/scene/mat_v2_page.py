"""The materials page: the photo, the first cut (ten-slider Principled) and the v2 procedural stack side by side, whole
frame and in three 1:1 crops (floor, stairs, buckets), plus the loop's curve when it has run. Usage:
mat_v2_page.py OUTDIR [TITLE]  (reads ../mat_scene/final_exposed.png as the first cut, OUTDIR/final_exposed.png as v2)"""
import json
import os
import sys

from PIL import Image, ImageDraw

out = sys.argv[1]
title = sys.argv[2] if len(sys.argv) > 2 else "The procedural v2 stack, before the loop"
photo = Image.open("/home/riju279/Downloads/stairwell_photo.jpg").convert("RGB")
first = Image.open(os.path.join(out, "..", "mat_scene", "final_exposed.png")).convert("RGB")
v2p = os.path.join(out, "final_exposed.png")
v2 = Image.open(v2p if os.path.exists(v2p) else os.path.join(out, "..", "mat_scene", "v2_test.png")).convert("RGB")
W, H = photo.size
v2 = v2.resize((W, H)) if v2.size != (W, H) else v2
first = first.resize((W, H)) if first.size != (W, H) else first
labels = ["the photo", "first cut: ten sliders on a Principled", "v2: procedural layers, noise, bevel, AO, geometry"]
crops = {"floor (1:1)": (200, 640, 520, 899), "stairs (1:1)": (430, 150, 675, 480), "buckets and drum (1:1)": (150, 480, 480, 800)}
curves = ""
jl = os.path.join(out, "scene_tune.jsonl")
recs = [json.loads(l) for l in open(jl)] if os.path.exists(jl) else []
if len(recs) >= 2:
    pts = " ".join("%d,%d" % (40 + i * 900 / max(len(recs) - 1, 1), 260 - min(r["total"], 80) * 2.6) for i, r in enumerate(recs))
    curves = '<h2>Total band error per iteration (lower is closer to the photo): %.1f to %.1f over %d iterations</h2><svg width="980" height="300" style="background:#1a1a1a"><polyline fill="none" stroke="#6c6" stroke-width="2" points="%s"/></svg>' % (recs[0]["total"], recs[-1]["total"], len(recs) - 1, pts)


def strip(box, scale):
    ims = [im.crop(box) for im in (photo, first, v2)]
    w, h = int((box[2] - box[0]) * scale), int((box[3] - box[1]) * scale)
    s = Image.new("RGB", (3 * w + 20, h + 26), (25, 25, 25))
    d = ImageDraw.Draw(s)
    for i, (im, lab) in enumerate(zip(ims, labels)):
        s.paste(im.resize((w, h)), (i * (w + 10), 26)); d.text((i * (w + 10) + 4, 6), lab, fill=(220, 220, 220))
    p = os.path.join(out, "strip_%d.png" % box[0]); s.save(p); return p


whole = strip((0, 0, W, H), 0.75)
parts = [strip(b, 2.0) for b in crops.values()]


def inline(p):                                                            # Firefox gives every local file its own origin: a
    import base64                                                          # file:// page cannot load file:// images, so inline them
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()


html = """<!doctype html><html><head><meta charset="utf-8"><title>%s</title><style>body{background:#111;color:#ddd;font:15px sans-serif;margin:14px}img{display:block;max-width:100%%;margin:6px 0 18px;border:1px solid #333}h1{font-size:18px;margin:0 0 6px}h2{font-size:15px;color:#9a9}</style></head><body>
<h1>%s</h1><div>Left to right in every strip: the photo, the first cut, the v2 stack. No image texture anywhere in v2: every layer is noise, Voronoi, bevel, ambient occlusion or geometry, with its amount and scale as sliders the loop fits to the photo's statistics at three scales.</div>
<img src="%s">%s</body></html>""" % (title, title, inline(whole), "".join('<h2>%s</h2><img src="%s">' % (k, inline(p)) for k, p in zip(crops.keys(), parts)) + curves)
open(os.path.join(out, "materials.html"), "w").write(html)
print("PAGE", os.path.join(out, "materials.html"))
