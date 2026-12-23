"""The scene loop's report page: the photo beside the converged render, the sky rig, the family profiles, and the
region table (photo bands, render bands, errors, what was excluded and why). Shown in the owner's Firefox."""
import json
import os
import sys

out = sys.argv[1]
p = json.load(open(os.path.join(out, "profiles.json")))
recs = [json.loads(l) for l in open(os.path.join(out, "scene_tune.jsonl"))]
sky = p["sky"]
rows = []
for n, d in p["regions"].items():
    e = d["errors"]
    flag = "sunlit in the render, excluded" if n in p.get("sunlit_excluded", []) else ""
    cells = [n] + ["%.3f / %.3f" % (d["photo"][k], d["render"][k]) for k in ("lum_p50", "mean_sat", "mean_hue")] + ["%.4f / %.4f" % (d["photo"]["band_16"], d["render"]["band_16"])] \
        + ["%+.1f" % e.get(k, 0.0) for k in ("lum_p50", "mean_sat", "mean_hue", "band_2", "band_16", "band_128")] + [flag]
    rows.append("<tr>" + "".join("<td>%s</td>" % c for c in cells) + "</tr>")
fam = []
for f, pr in p["families"].items():
    fam.append("<tr><td>%s</td><td>%s</td></tr>" % (f, ", ".join("%s %.2f" % (k, v) for k, v in pr.items() if k not in ("seed",))))
curve = ", ".join("%.1f" % r["total"] for r in recs)
html = """<!doctype html><html><head><meta charset="utf-8"><title>Scene materials under the sky (24 Dec 2026)</title>
<style>body{background:#111;color:#ddd;font:14px/1.4 sans-serif;margin:16px}h1{font-size:18px;margin:0 0 8px}
.v{background:#1c2a1c;border-left:4px solid #6c6;padding:6px 10px;margin:8px 0 14px}
.row{display:flex;gap:14px;flex-wrap:wrap}figure{margin:0;background:#1a1a1a;padding:8px;border:1px solid #333}img{display:block;max-width:100%%}
table{border-collapse:collapse;margin-top:10px}td,th{border:1px solid #333;padding:3px 8px;text-align:right}th{color:#9a9}td:first-child{text-align:left}
.small{color:#999;font-size:12px}</style></head><body>
<h1>Every material converged in context, under the physical sky (multiple scattering): %d iterations, total band error %s to %s</h1>
<div class="v">Sky: sun disc %s, elevation %s deg, rotation %s deg, strength 1.0 (physical). White balance on the photo's whites: %s. Exposure %s EV (the view setting).<br>
Judged in context: brightness, colour and texture of each region against its object's own pixels. Not judged: the shadow structure (the light's and the geometry's) and the highlight area (roughness stays at the class prior here). Excluded as sunlit in the render: %s.</div>
<div class="row"><figure><img src="file://%s/photo.png"><figcaption>The photo</figcaption></figure>
<figure><img src="file://%s/final_exposed.png"><figcaption>The converged scene, Camera.001, the sky and the bulb, white balanced and exposed as the judge measured it</figcaption></figure></div>
<h2>Total band error per iteration</h2><div class="small">%s</div>
<h2>Families (the sliders the loop moved; colour is per object, measured from its own pixels)</h2><table><tr><th>family</th><th>sliders</th></tr>%s</table>
<h2>Regions: photo / render, errors in threshold units (inside +-1 is a pass)</h2>
<table><tr><th>region</th><th>p50</th><th>sat</th><th>hue</th><th>band16</th><th>e p50</th><th>e sat</th><th>e hue</th><th>e b2</th><th>e b16</th><th>e b128</th><th>note</th></tr>%s</table>
</body></html>""" % (len(recs) - 1, recs[0]["total"], recs[-1]["total"], "on" if sky.get("sun_disc") else "off", sky["elevation"], sky["rotation"], p.get("wb"), p.get("ev"),
                   ", ".join(p.get("sunlit_excluded", [])) or "none", out, out, curve, "".join(fam), "".join(rows))
open(os.path.join(out, "report.html"), "w").write(html)
print("REPORT", os.path.join(out, "report.html"), len(rows), "regions", len(recs), "iterations")
