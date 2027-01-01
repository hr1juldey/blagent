"""night_report.py: the morning report page from the night's files (owner, 27 Dec 2026: "let's see what happens in
the morning"). One page in his Firefox: the camera on record, the pack, the blockout beside the hero frame (both
cropped to the viewport), the two comparison tables (the engine against the driver), the findings, the next steps.
    uv run python scripts/night_report.py OUT.html"""
import json, os, sys, html, re
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); N = os.path.join(ROOT, 'out', 'night'); S = os.path.expanduser('~/.hermes/cache/scratch/medieval')
cam = json.load(open(os.path.join(N, 'hero_camera.json'))); rep = json.load(open(os.path.join(N, 'blockout_G', 'report.json')))
REG = tuple(cam['viewport_region'])
hero = Image.open(os.path.join(S, 'key1080', 'k_1380.jpg')).crop(REG); rend = Image.open(os.path.join(N, 'blockout_D', 'render.png')).crop(REG)
w = 900; h = int(w * hero.height / hero.width)
side = Image.new('RGB', (2 * w, h), 'white'); side.paste(hero.resize((w, h)), (0, 0)); side.paste(rend.resize((w, h)), (w, 0))
side.save(os.path.join(N, 'report_side.jpg'), quality=85)
cmp_edges = Image.open(os.path.join(N, 'blockout_D', 'compare.png')); pw = cmp_edges.width // 3
cmp_edges.crop((2 * pw, 0, 3 * pw, cmp_edges.height)).crop(REG).resize((1400, int(1400 * (REG[3] - REG[1]) / (REG[2] - REG[0])))).save(os.path.join(N, 'report_edges.jpg'), quality=85)
md = open(os.path.join(N, 'comparison_models.md')).read()
table = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % html.escape(c.strip()) for c in row.strip('|').split('|')) for row in md.splitlines() if row.startswith('|') and '---' not in row)
prose = ''.join('<p>%s</p>' % html.escape(l) for l in md.splitlines() if l and not l.startswith('|') and not l.startswith('#'))
readme_md = ''.join('<h3>%s</h3>' % html.escape(l.lstrip('#')) for l in md.splitlines() if l.startswith('#'))
page = f'''<html><head><meta charset="utf-8"><title>The night of 27 Dec: the harness on the new data</title>
<style>body{{background:#111;color:#ddd;font:16px/1.4 sans-serif;max-width:1400px;margin:16px}}h1{{font-size:24px}}h2{{font-size:19px;color:#f4c542;margin-top:28px}}h3{{font-size:16px;color:#f4c542}}
table{{border-collapse:collapse;font-size:14px}}td{{border:1px solid #333;padding:3px 7px;vertical-align:top}}img{{max-width:100%;display:block;margin:8px 0}}code{{color:#9fd}}ol li,ul li{{margin:4px 0}}.box{{background:#1c1c1c;padding:10px 14px;border-radius:6px}}</style></head><body>
<h1>The night of 27 Dec 2026: the harness on the new data</h1>
<p>Scene two is the medieval house from its 34-minute build video. The stairwell stays as scene one. The question the night served: does the same path (camera, cards, solver, gates, builders, compare) build a thing it has never seen, and what stands when the small model is the engine.</p>
<h2>1. The hero camera, a human calibration on record</h2><div class="box"><code>f {cam['f_px']:.0f} px on the 1920 frame, level view (horizon row {cam['vy']:.0f}), yaw {cam['yaw_deg']} deg, camera height {cam['H_m']} m, one grid cell = 1 m; the house about {cam['house']['width_m']} m wide, its door about {cam['house']['door_m']} m.</code>
<p>{html.escape(cam['method'])}</p><p><b>What failed and why:</b> {html.escape(cam['what_failed'])}</p></div>
<h2>2. The frame pack</h2><p><a href="../packs/medieval_house/pack.html">The pack</a>: 60 frames at 1920x1080 (48 stage frames where the picture changed most, 12 key frames), Bonsai's naming of 41 stages, the ten parts in assembly order, every field with its source.</p>
<h2>3. The first blockout through the harness</h2><p>Nine blocks pointed by the driver on the hero frame, placed by the solver (the deck on the ground at 9.7 m, the walls atop it, the roof atop the walls), built by the harness's own families, rendered through the same camera: <code>{html.escape(rep.get('gate_line', ''))}</code> in 109 s with the roof family (a prism: two slopes and a ridge beam, its lowest corner on the eave). The critic's overlap against the pointed boxes: {html.escape(json.dumps({k: round(v, 2) for k, v in rep.get('scores', {}).items()}))}.</p>
<img src="report_side.jpg"><img src="report_edges.jpg"><p>The edges: the blockout's silhouette (cyan) spans the house's width exactly and its ridge sits on the house's ridge. The deck reads dark (no edges); the porch steps were dropped (my block penetrated the deck; the steps family is their proper road); the roof is a slab until its family exists.</p>
<h2>4. What stands across the models</h2>{readme_md}{prose}<table>{table}</table>
<h2>5. The engine's naming of 22 code-pointed crops</h2><p>Kinds right in about 18 (deck, stone footing, shingle roof, braces, barrels); interface noise named as interface with confidence 0.95; the uncertain ones at 0.1 to 0.5. Pointing by code works only while the viewport is in solid mode (the first twelve minutes); the path-traced viewport re-noises the whole frame.</p>
<h2>6. Asset mode, started</h2><ol><li>A room card with <code>"asset": true</code>: the ground is one slab, no walls, no ceiling; the gate's ceiling half-space goes to a kilometre (build.py).</li><li>The room builder lays a floor one object per tile: a 24 x 20 m field is three thousand objects and ten minutes a pass. The asset field is one slab.</li><li>The camera module <code>smith/grid.py</code> with real-data tests (six video frames: solve or refuse with a reason; never guess). Synthetic images are out, by the owner's word.</li></ol>
<h2>7. Next</h2><ol><li>The card loop in asset mode: the harness asks the engine non-pointing cards (kind, name, what it stands on) over code-found boxes; the engine answers through its own backend (<code>--backend openai:http://127.0.0.1:8188/v1:bonsai2.5-27b</code>); a card failed twice is the driver's.</li><li>The stage cameras for the solid-mode frames, so the code-found boxes of the early parts (deck, posts, footings) place without the driver's pointing.</li><li>The gable ends as triangles (the roof family's slopes exist; its gables are open), the stairs family for the porch, the cylinder for the barrels; then part two, the constructions, one part at a time.</li><li>The stairwell's five known reds and the owner's open rulings, as written in pull request #1.</li></ol>
</body></html>'''
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(N, 'report.html'); open(out, 'w').write(page); print('report:', out)
