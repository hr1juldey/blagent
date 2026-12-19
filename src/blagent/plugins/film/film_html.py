"""Render a FilmScript to a self-contained HTML animatic.

Same convention as the sketch animatic (story/html.py): 4 fps stepped,
every frame is render(t). The film version is cue level: the playhead
shows the live spoken line word by word (estimated times until audio
exists), the live music, sfx, action and written silences, and the
table below is the whole screenplay with times. Deterministic: the
same film renders the same bytes.
"""
from __future__ import annotations

import html as html_mod
import json

from .cues import FilmScript
from blagent.story import ANIMATIC_FPS

_CSS = """
body{font:15px/1.5 ui-monospace,Menlo,monospace;background:#111;color:#ddd;margin:24px;max-width:1400px}
h1{font-size:18px;letter-spacing:.06em}
.sub{color:#888;font-size:12px}
.bar{display:flex;height:28px;border:1px solid #444;border-radius:4px;overflow:hidden;margin-top:10px}
.bar div{display:flex;align-items:center;justify-content:center;font-size:10px;color:#000;overflow:hidden;white-space:nowrap}
.amber{background:#e5a832}.coral{background:#e0664f}.green{background:#59c98a}
#now{margin-top:14px;padding:14px;border:1px solid #444;border-radius:6px;min-height:150px}
#now .t{color:#888;font-size:11px}
#now .scene{font-weight:700;margin:4px 0}
#now .spk{display:inline-block;background:#333;border-radius:3px;padding:0 6px;margin-right:6px;font-size:11px}
#now .bn{font-size:22px;margin:4px 0}
#now .en{color:#aaa;font-style:italic}
#now .dir{color:#c9a;font-size:12px}
#now .bn b{color:#fff;background:#555;border-radius:3px;padding:0 2px}
#now .mus{color:#9cf;margin-top:6px}
#now .sfx{color:#9fc;margin-top:2px}
#now .sil{color:#777;margin-top:6px;letter-spacing:.2em}
table{border-collapse:collapse;margin-top:16px;width:100%}
td,th{border:1px solid #2a2a2a;padding:4px 8px;text-align:left;vertical-align:top;font-size:13px}
th{background:#1d1d1d;font-size:11px;letter-spacing:.06em}
tr.scene td{background:#1a1a1a;font-weight:700}
td.time{color:#888;white-space:nowrap;width:110px}
td.k{width:80px;color:#9cf;white-space:nowrap}
td.spk{width:110px;white-space:nowrap}
td.en{color:#999;font-style:italic}
td.dir{color:#c9a;font-size:12px;width:220px}
button{margin-top:14px}
"""

_JS = """
let t=0,T=DUR,playing=null;const CUES=CUES,SCENES=SCENES,FPS=FPS;
const el=id=>document.getElementById(id);
function sceneAt(t){for(const s of SCENES){if(t>=s.t0&&t<s.t1)return s;}return null;}
function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;');}
function frame(){
  if(t>=T){stop();t=T;}
  const s=sceneAt(t);let h='<span class="t">t='+t.toFixed(1)+'s / '+T.toFixed(0)+'s — frame '+(t*FPS|0)+'</span>';
  if(s){h+='<div class="scene">'+s.id+' · '+esc(s.title)+' <span class="sub">'+s.job+'</span></div>';}
  let any=false,sil=false;
  for(const c of CUES){
    if(!(t>=c.t0&&t<c.t1))continue;
    if(c.spoken){
      any=true;let span=(c.t1-c.t0-(c.post||0));let n=c.words.length;let per=n?Math.min(0.42,span/n):0.42;
      let w='';for(let i=0;i<n;i++){const wt=c.t0+i*per;const live=t>=wt&&t<wt+per*1.6;w+=(live?'<b>':'')+esc(c.words[i])+(live?'</b>':' ')+' ';}
      h+='<div><span class="spk">'+esc(c.spk)+'</span><span class="dir">'+esc(c.dir)+'</span></div><div class="bn">'+w+'</div><div class="en">'+esc(c.en)+'</div>';
    }else if(c.kind==='music'){h+='<div class="mus">♪ '+esc(c.text)+(c.dir?' — '+esc(c.dir):'')+'</div>';any=true;}
    else if(c.kind==='sfx'){h+='<div class="sfx">sfx: '+esc(c.text)+'</div>';any=true;}
    else if(c.kind==='silence'){sil=true;}
    else if(c.kind==='action'||c.kind==='replay'){h+='<div class="sub">'+esc(c.text)+'</div>';any=true;}
  }
  if(sil){h+='<div class="sil">SILENCE (written)</div>';any=true;}
  if(!any){h+='<div class="sil">'+(s?'':'dead air')+'</div>';}
  el('now').innerHTML=h;
  t+=1/FPS;
}
function play(){if(playing)return;t=Math.max(0,Math.min(t,T-0.01));playing=setInterval(frame,1000/FPS);frame();}
function stop(){clearInterval(playing);playing=null;}
function seek(e){const r=e.currentTarget.getBoundingClientRect();t=T*(e.clientX-r.left)/r.width;frame();}
function copySpec(){navigator.clipboard.writeText(SPEC).then(()=>{alert('timeline JSON copied');});}
"""


def _cues_js(film: FilmScript) -> list[dict]:
    out = []
    for s in film.scenes:
        for c in s.cues:
            d = {"id": c.id, "kind": c.kind.value, "t0": round(c.t0, 3),
                 "t1": round(c.t1, 3), "text": c.text, "dir": c.direction,
                 "post": c.post, "spoken": c.is_spoken()}
            if c.is_spoken():
                d["spk"] = film.speakers.get(c.speaker or "", c.speaker or "")
                d["words"] = c.bn.split()
                d["en"] = c.en
            out.append(d)
    return out


def _fmt(t: float) -> str:
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:04.1f}"


def _rows(film: FilmScript) -> str:
    out = []
    for s in film.scenes:
        out.append(f"<tr class='scene'><td colspan='7'>{s.id} · {html_mod.escape(s.title)} · "
                   f"{html_mod.escape(s.bn_title)} · {s.job.value} · {_fmt(s.t0())}–{_fmt(s.t1())} · "
                   f"{html_mod.escape(s.place)}</td></tr>")
        for c in s.cues:
            if c.is_spoken():
                out.append(
                    f"<tr><td class='time'>{_fmt(c.t0)}</td><td class='k'>{c.kind.value}</td>"
                    f"<td class='spk'>{html_mod.escape(film.speakers.get(c.speaker or '', c.speaker or ''))}</td>"
                    f"<td>{html_mod.escape(c.bn)}</td><td class='en'>{html_mod.escape(c.en)}</td>"
                    f"<td class='dir'>{html_mod.escape(c.direction)}</td>"
                    f"<td class='time'>{c.t1 - c.t0:.1f}s{' m' if c.measured else ''}</td></tr>")
            else:
                out.append(
                    f"<tr><td class='time'>{_fmt(c.t0)}</td><td class='k'>{c.kind.value}</td><td></td>"
                    f"<td colspan='3'>{html_mod.escape(c.text)}"
                    f"{' — <span class=\"dir\">' + html_mod.escape(c.direction) + '</span>' if c.direction else ''}</td>"
                    f"<td class='time'>{c.t1 - c.t0:.1f}s</td></tr>")
    return "\n".join(out)


def render_film(film: FilmScript) -> str:
    total = film.duration() or 1.0
    bar = "".join(
        f"<div class='{s.accent.value}' style='width:{100.0 * (s.t1() - s.t0()) / total:.2f}%' "
        f"title='{s.id} {html_mod.escape(s.title)}'>{s.id}</div>" for s in film.scenes)
    scenes = [{"id": s.id, "t0": round(s.t0(), 3), "t1": round(s.t1(), 3),
               "title": s.title, "job": s.job.value} for s in film.scenes]
    spec = json.dumps(film.timeline(), ensure_ascii=False, sort_keys=True)
    words = sum(c.words for c in film.spoken())
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{html_mod.escape(film.title)} — animatic</title><style>{_CSS}</style></head><body>
<h1>{html_mod.escape(film.title)}</h1>
<div class="sub">runtime {_fmt(total)} · {words} spoken words · {len(film.spoken())} lines ·
{sum(len(s.cues) for s in film.scenes)} cues · {len(film.scenes)} scenes · {ANIMATIC_FPS} fps ·
word times are estimates until audio exists</div>
<div class="bar" onclick="seek(event)">{bar}</div>
<div id="now"></div>
<div><button onclick="play()">play</button><button onclick="stop()">pause</button>
<button onclick="copySpec()">copy timeline JSON</button></div>
<table><tr><th>t</th><th>kind</th><th>speaker</th><th>bengali / text</th><th>english</th>
<th>direction</th><th>dur</th></tr>
{_rows(film)}
</table>
<script>const DUR={total:.3f},FPS={ANIMATIC_FPS};const SCENES={json.dumps(scenes, ensure_ascii=False)};
const CUES={json.dumps(_cues_js(film), ensure_ascii=False)};
const SPEC={json.dumps(spec, ensure_ascii=False)};</script>
<script>{_JS}</script></body></html>"""
