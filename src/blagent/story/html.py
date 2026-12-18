"""Render a Storyboard spec to the exchange HTML animatic.

Same convention as the reference animatic (owner, 18 Dec): 4 fps
stepped, every frame is render(t), scenes colored by accent, voice
beats shown with ESTIMATED word times, and a 'Copy JSON spec' button
— the JSON is the agent-exchange object (code is deterministically
readable by other agents: me, Claude, anywhere; OTIO-shaped).
Deterministic: render(spec) -> identical bytes for identical spec.
"""
from __future__ import annotations

import html as html_mod
import json

from . import ANIMATIC_FPS, Storyboard

_CSS = """
body{font:14px/1.45 ui-monospace,Menlo,monospace;background:#111;color:#ddd;margin:24px}
h1{font-size:16px;letter-spacing:.08em}
.bar{display:flex;height:26px;border:1px solid #444;border-radius:4px;overflow:hidden}
.bar div{display:flex;align-items:center;justify-content:center;font-size:10px;color:#000;overflow:hidden}
.amber{background:#e5a832}.coral{background:#e0664f}.green{background:#59c98a}
table{border-collapse:collapse;margin-top:14px;width:100%}
td,th{border:1px solid #333;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#1d1d1d;font-size:11px;letter-spacing:.06em}
.job{font-weight:700}
.why{color:#888;font-style:italic}
#now{margin-top:16px;padding:10px;border:1px solid #444;border-radius:6px;min-height:64px}
#now .t{color:#888;font-size:11px}
#words b{color:#fff;background:#333;border-radius:3px;padding:1px 4px}
button{margin-top:14px}
"""

_JS = """
let t=0,T=DUR,playing=null;
const scenes=SCENES;
function sceneAt(t){for(const s of scenes){if(t>=s.t0&&t<s.t1)return s;}return null;}
function frame(){
  if(t>=T){stop();return;}
  const s=sceneAt(t),el=document.getElementById('now');
  if(s){
    let words='';
    if(s.words){for(const w of s.words){
      const live=w.t<=t&&t<w.t+0.6;
      words+=(live?'<b>':'')+w.w+(live?'</b>':' ')+' ';}}
    el.innerHTML='<span class="t">t='+t.toFixed(0)+'s / '+T.toFixed(0)+'s — frame '+(t*FPS|0)+'</span>'+
      '<div><span class="job">'+s.job+'</span> '+s.title+'</div><div id="words">'+words+'</div>';
  } else {el.innerHTML='<span class="t">t='+t.toFixed(0)+'s — dead air</span>';}
  t+=1/FPS;
}
function play(){if(playing)return;playing=setInterval(frame,1000/FPS);}
function stop(){clearInterval(playing);playing=null;}
function copySpec(){navigator.clipboard.writeText(SPEC).then(()=>{alert('JSON spec copied');});}
"""


def _scene_rows(sb: Storyboard) -> str:
    rows = []
    for s in sb.scenes:
        voice = html_mod.escape(s.voice.text) if s.voice else ""
        beats = f"<br><span class='why'>beats: {len(s.voice.beats())}</span>" \
            if s.voice else ""
        words = s.voice.estimated_word_times(s.t0, s.t1) if s.voice else []
        rows.append(
            f"<tr><td>{s.id}</td><td>{s.t0:.0f}–{s.t1:.0f}s</td>"
            f"<td>{html_mod.escape(s.title)}</td>"
            f"<td class='job'>{s.job.value}</td>"
            f"<td><span class='{s.accent.value}'>{s.accent.value}</span></td>"
            f"<td>{voice}{beats}"
            f"<script type='application/json' class='words' "
            f"data-scene='{s.id}'>{json.dumps(words)}</script></td>"
            f"<td class='why'>{html_mod.escape(s.why)}</td></tr>")
    return "\n".join(rows)


def _bar(sb: Storyboard) -> str:
    total = sb.duration()
    cells = []
    for s in sb.scenes:
        width = 100.0 * (s.t1 - s.t0) / total
        cells.append(f"<div class='{s.accent.value}' "
                     f"style='width:{width:.2f}%' title='{s.id} {s.title}'>"
                     f"{s.id}</div>")
    return "".join(cells)


def _scene_js(sb: Storyboard) -> str:
    out = []
    for s in sb.scenes:
        words = s.voice.estimated_word_times(s.t0, s.t1) if s.voice else []
        out.append({"id": s.id, "t0": s.t0, "t1": s.t1, "title": s.title,
                    "job": s.job.value, "words": words})
    return json.dumps(out)


def render(sb: Storyboard) -> str:
    """Storyboard -> self-contained HTML animatic (4 fps, JSON spec
    embedded and copyable). Deterministic output."""
    spec_json = json.dumps(sb.model_dump(), indent=1, sort_keys=True)
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{html_mod.escape(sb.title)} — blagent animatic</title>
<style>{_CSS}</style></head><body>
<h1>{html_mod.escape(sb.title.upper())} — {ANIMATIC_FPS} FPS ANIMATIC
(0–{sb.duration():.0f} s)</h1>
{sb.total_frames()} frames @ {ANIMATIC_FPS} fps · every frame is
render(t) · word times ESTIMATED until audio exists · blagent-generated
<div class="bar">{_bar(sb)}</div>
<table><tr><th>id</th><th>window</th><th>title</th><th>job</th>
<th>accent</th><th>voice</th><th>why</th></tr>{_scene_rows(sb)}</table>
<div id="now"><span class="t">press play</span></div>
<button onclick="play()">&#9654; Play {ANIMATIC_FPS} fps</button>
<button onclick="stop()">&#9632; Stop</button>
<button onclick="copySpec()">Copy JSON spec</button>
<script>
const FPS={ANIMATIC_FPS},DUR={sb.duration():.1f},
SCENES={_scene_js(sb)},SPEC={json.dumps(spec_json)};
{_JS}
</script></body></html>"""
