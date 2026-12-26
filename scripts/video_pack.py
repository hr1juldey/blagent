"""video_pack.py: a build-process video becomes a frame pack (owner, 27 Dec 2026: "structure them as a pack, as
assets will need different frames for different parts at different stages").

    uv run python scripts/video_pack.py PACK_DIR --frames DIR --stages steps.json --reads reads/ --captions caps.json
                        --camera camera.json --out index.json --page pack.html

The pack's shape follows the installed asset skills: a folder per asset, one image per view at the view's true
proportions (letterbox, never squashed), and an index where every field says where it came from (its frame, its
time, who read it). Code finds the frames (times, change), a vision model names them (the reads), a human confirms
the camera. Nothing here measures geometry; the camera is given.
"""
import argparse, json, os, re, html


def parse_read(path):
    """One vision read: a JSON array of stage objects, maybe fenced; None when unreadable (never a guess)."""
    try:
        d = json.load(open(path))
        c = d['choices'][0]['message']['content']
        m = re.search(r'\[.*\]', c, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pack'); ap.add_argument('--frames', required=True); ap.add_argument('--stages', required=True)
    ap.add_argument('--reads', default=''); ap.add_argument('--captions', default=''); ap.add_argument('--camera', default='')
    ap.add_argument('--page-name', default='pack.html')
    a = ap.parse_args(); os.makedirs(a.pack, exist_ok=True)
    steps = json.load(open(a.stages))['steps']; caps = json.load(open(a.captions)) if a.captions else {}
    cam = json.load(open(a.camera)) if a.camera else None
    frames = []                                                     # every frame with its class, time, source
    for f in sorted(os.listdir(a.frames)):
        m = re.match(r'(k|s)_(\d+)\.jpg', f)
        if not m: continue
        kind, t = ('key' if m.group(1) == 'k' else 'stage'), int(m.group(2))
        frames.append(dict(file=os.path.join(a.frames, f), cls=kind, t=t, mmss='%d:%02d' % (t // 60, t % 60)))
    stages = []
    for s in steps:
        r = dict(t=s['t'], mmss='%d:%02d' % (s['t'] // 60, s['t'] % 60), change_score=s['change'], read=None, reader=None)
        i = s['t'] // 30                                            # one read sheet covers six stages = 30 s? no: six
        # the reads are sheets of six consecutive stage times; find the sheet by order
        stages.append(r)
    if a.reads:
        idx = 0
        for sh in sorted(f for f in os.listdir(a.reads) if f.endswith('.raw') and f.startswith('p') and f[1:-4].isdigit()):   # the stage sheets only
            arr = parse_read(os.path.join(a.reads, sh))
            for obj in (arr or []):
                if idx >= len(stages): break
                if not isinstance(obj, dict): continue
                t = int(obj.get('t', -1))
                match = next((s for s in stages if s['t'] == t), None)
                if match is not None:
                    match['read'] = obj; match['reader'] = 'bonsai2.5-27b (vision, 15 s per sheet)'
            idx += len(arr or [])
    old = os.path.join(a.pack, 'index.json')
    if os.path.exists(old):                                        # merge: keep what instruments wrote per frame
        try:
            for fo in json.load(open(old)).get('frames', []):
                fn = next((x for x in frames if os.path.basename(x['file']) == os.path.basename(fo['file'])), None)
                if fn and 'gizmo' in fo: fn['gizmo'] = fo['gizmo']
        except Exception:
            pass
    index = dict(asset=caps.get('asset', 'unnamed'), source=caps.get('source', ''), camera=cam, frames=frames, stages=stages,
                 parts=caps.get('parts', []), notes=caps.get('notes', []))
    json.dump(index, open(os.path.join(a.pack, 'index.json'), 'w'), indent=1, default=str)
    # the page: every frame at its true proportions, labelled; the parts in assembly order; the camera
    out = ['<html><head><meta charset="utf-8"><title>%s: frame pack</title><style>body{background:#111;color:#ddd;'
           'font:15px/1.35 sans-serif;max-width:1400px;margin:14px}h1{font-size:21px}h2{font-size:17px;color:#f4c542;'
           'margin-top:22px}.g{display:grid;grid-template-columns:1fr 1fr;gap:8px}.c{background:#1c1c1c;padding:5px;'
           'border-radius:5px}.c img{width:100%%;display:block}.c div{padding:3px 2px;font-size:14px}.n{color:#f4c542}'
           'ol li{margin:3px 0}code{color:#9fd}</style></head><body>' % html.escape(index['asset']),
           '<h1>%s: the frame pack</h1><p>%s</p>' % (html.escape(index['asset']), html.escape(index['source']))]
    if cam:
        out.append('<h2>The hero camera (human calibration, 23:00 frame)</h2><p><code>f %s px, level view (horizon row %s), yaw %s deg, camera height %s m, cell %s m; house about %s m wide; door about %s m. %s</code></p>'
                   % (cam.get('f_px'), cam.get('vy'), cam.get('yaw_deg'), cam.get('H_m'), cam.get('cell_m'), cam.get('house', {}).get('width_m'), cam.get('house', {}).get('door_m'), html.escape(cam.get('method', ''))))
    out.append('<h2>Key frames</h2><div class="g">')
    for f in frames:
        if f['cls'] != 'key': continue
        gz = f.get('gizmo') or {}
        gzin = ('gizmo: yaw %s, pitch %s deg%s' % (gz.get('yaw_deg'), gz.get('pitch_deg'), '' if gz.get('level') else ' (tilted)')) if 'yaw_deg' in gz else ''
        out.append('<div class="c"><img src="%s"><div><span class="n">%s</span> %s <i>%s</i></div></div>' % (os.path.relpath(f['file'], a.pack), f['mmss'], html.escape(caps.get('key', {}).get(str(f['t']), '')), html.escape(gzin)))
    out.append('</div><h2>Stages in order, named by Bonsai (the harness\'s engine), to be confirmed against the frames</h2><div class="g">')
    gzb = {os.path.basename(fr['file']): fr.get('gizmo') for fr in frames}
    for s in stages:
        r = s['read'] or {}; gz = gzb.get('s_%04d.jpg' % s['t']) or {}
        gzin = (' | gizmo yaw %s pitch %s' % (gz.get('yaw_deg'), gz.get('pitch_deg'))) if 'yaw_deg' in gz else ''
        out.append('<div class="c"><img src="%s"><div><span class="n">%s</span> change %s: <b>%s</b> %s view %s, grid %s<i>%s</i></div></div>'
                   % (os.path.relpath(os.path.join(a.frames, 's_%04d.jpg' % s['t']), a.pack), s['mmss'], html.escape(str(r.get('change', 'unread'))),
                      html.escape(str(r.get('part', ''))), '' if r else '(', html.escape(str(r.get('view', ''))), html.escape(str(r.get('grid', ''))), html.escape(gzin)))
    out.append('</div><h2>The asset as parts, in assembly order</h2><ol>')
    for p in index['parts']: out.append('<li>%s</li>' % html.escape(p))
    out.append('</ol><h2>Notes</h2><ol>')
    for n in index['notes']: out.append('<li>%s</li>' % html.escape(n))
    out.append('</ol></body></html>')
    open(os.path.join(a.pack, a.page_name), 'w').write('\n'.join(out))
    print('pack:', len(frames), 'frames,', sum(1 for s in stages if s['read']), 'stages read,', len(index['parts']), 'parts ->', a.pack)


if __name__ == '__main__':
    main()
