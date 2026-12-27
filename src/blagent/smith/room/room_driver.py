"""The room's driver (Hermes side). Watches message.json from the Room panel in Blender, resolves the person's words on
the control mesh through the element resolver, applies the placements through the blender-mcp add-on (port 9876), and
answers in say.txt. The words it knows: window, door, post, beam, pier, plank, shingle, cut N by M; a number sets a size."""
import json, os, re, socket, time, pathlib, sys
sys.path.insert(0, '/home/riju279/Documents/code/blagent/src')
import numpy as np
from blagent.smith import elements as E
from blagent.smith import housekeeping as H
ROOM = pathlib.Path(os.environ.get('ROOM', '/home/riju279/Documents/code/blagent/out/room')); ROOM.mkdir(parents=True, exist_ok=True)
CODE = pathlib.Path(__file__).parent            # the snippets and the tree live with the code; ROOM holds only state
mesh = E.ControlMesh.from_parts(json.load(open(ROOM / 'model_parts.json'))['parts'])
KINDS = dict(window=dict(kind='face', size=dict(w=0.8, h=1.0, d=0.12), color='#15110c'), door=dict(kind='face', size=dict(w=0.95, h=2.0, d=0.14), color='#3c302c'),
            post=dict(kind='edge', size=dict(w=0.22, h=2.2, l=0.22), color='#5e524a'), beam=dict(kind='edge', size=dict(w=0.18, h=0.2, l=1.0), color='#5e524a'),
            pier=dict(kind='vertex', size=dict(w=0.5, h=1.2), color='#7d7267'), plank=dict(kind='face', size=dict(w=0.18, h=1.0, d=0.04), color='#8f7e6c'),
            shingle=dict(kind='face', size=dict(w=0.32, h=0.3, d=0.04), color='#d1bba8'), tile=dict(kind='face', size=dict(w=0.32, h=0.3, d=0.04), color='#d1bba8'))
def rt(code, port=9876, timeout=120):
    s = socket.create_connection(('127.0.0.1', port), timeout=timeout); s.sendall(json.dumps(dict(type='execute_code', params=dict(code=code))).encode())
    buf = b''
    while True:
        try: chunk = s.recv(65536)
        except socket.timeout: break
        if not chunk: break
        buf += chunk
        try: return json.loads(buf.decode())
        except json.JSONDecodeError: continue
    s.close(); return json.loads(buf.decode()) if buf else None
def result(r):
    """the last JSON line a call printed (a call may print lines before its result)"""
    txt = ((r or {}).get('result') or {}).get('result') or ''
    for line in reversed([l for l in txt.splitlines() if l.strip()]):
        try: return json.loads(line)
        except json.JSONDecodeError: continue
    return dict(error=str(r)[:200])
def apply(placements, snippets=('apply_snippet.py', 'organize_snippet.py', 'housekeeping_snippet.py')):
    code = ''.join(open(CODE / s).read() + '\n' for s in snippets) + f'\nprint(json.dumps(dict(made=apply_placements({json.dumps(placements)}), filed=organize())))'
    return rt(code)
def housekeeping(claims, parts, call):
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py', 'housekeeping_snippet.py')) + f'\nprint(json.dumps({call}))'
    return rt(code)
def focus_of(text):
    m = re.search(r'focus\s+(?:on\s+)?(.+)', text)
    if not m: return None
    want = m.group(1).strip().lower(); paths = H.tree_paths(json.load(open(ROOM / 'tree.json')))
    hit = [p for p in paths if p.lower() == want] or [p for p in paths if p.lower().endswith('/' + want)] or [p for p in paths if want in p.lower()]
    return hit[0] if hit else None
def after(msg, said, vocabulary):
    """rule 1 and 4: the scene filed, audited, and the state written after every step"""
    claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    r = housekeeping(claims, parts, 'dict(audit=audit(%s), focus=set_focus(%r))' % (json.dumps(claims), json.load(open(ROOM / 'focus.json')).get('focus', 'House') if (ROOM / 'focus.json').exists() else 'House'))
    try:
        res = result(r); a = res['audit']
        if a['missing']: said.append(f"Re-applying {len(a['missing'])} claim(s) that had no part."); housekeeping(claims, parts, f'rebuild({json.dumps(claims)}, {json.dumps(parts)})')
        if a['loose'] or a['orphan']: said.append(f"Loose: {a['loose'][:4]} orphan: {a['orphan'][:4]} (filed under House/loose until claimed)")
        if a.get('unfiled'): housekeeping(claims, parts, 'organize()'); said.append(f"Filed {len(a['unfiled'])} part(s) that were still in the master collection.")
    except Exception as e: said.append(f'(audit unreadable: {str(e)[:120]})')
    st = H.write_state(ROOM, vocabulary=vocabulary, last=dict(text=msg.get('text'), about=(msg.get('about') or {}).get('element')))
    with open(ROOM / 'history.jsonl', 'a') as f: f.write(json.dumps(dict(at=msg.get('at'), text=msg.get('text'), about=msg.get('about'), said=said)) + '\n')
    return st
def answer(msg):
    text = (msg.get('text') or '').lower().strip(); about = msg.get('about') or {}; said = []; placements = []; claims_out = []
    foc = focus_of(text)
    if foc:
        json.dump(dict(focus=foc), open(ROOM / 'focus.json', 'w')); said.append(f'Focus on {foc}: {len(H.subtree_masses(json.load(open(ROOM / "tree.json")), foc))} mass(es) in context; the rest is hidden, not gone.')
        return '\n'.join(said + [after(msg, said, list(KINDS)) and ''])
    if text.startswith('unfocus') or text.startswith('focus house'):
        json.dump(dict(focus='House'), open(ROOM / 'focus.json', 'w')); said.append('Focus on the whole House.')
        return '\n'.join(said + [after(msg, said, list(KINDS)) and ''])
    words = [k for k in KINDS if k in text]
    cut = re.search(r'cut\s+(\d+)\s*(?:by|x|,)\s*(\d+)', text)
    if cut and about.get('kind') == 'face':
        names = mesh.cut(about['element'], int(cut.group(1)), int(cut.group(2))); said.append(f'Cut {about["element"]} into {cut.group(1)} by {cut.group(2)}: {len(names)} faces; press one and say what goes on it.')
    elif words and about.get('element'):
        k = words[0]; spec = KINDS[k]; at = {}
        if spec['kind'] == 'face' and about['kind'] == 'face': at = dict(u=about['u'], v=about['v'])
        elif spec['kind'] == 'edge' and about['kind'] in ('edge', 'face'): at = dict(t=about.get('t', 0.5))
        size = dict(spec['size']); nums = [float(x) for x in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])', text)]
        if nums:
            n = nums[0]; n = n / 1000 if n > 10 else n
            if 'wide' in text or 'window' in k: size['w'] = n
            if 'tall' in text or 'high' in text or 'door' in k or 'post' in k or 'pier' in k: size['h'] = n
        target = about['element'] if spec['kind'] == about.get('kind') or (spec['kind'] == 'edge' and about.get('kind') == 'face') else about['element']
        claim = dict(id=f'{k}_{msg["id"]}', on=target, at=at, size=size, color=spec['color'])
        if about.get('kind') == 'face' and spec['kind'] == 'edge':
            # a post on a face: stand it at the face's point, on the surface
            p = mesh.resolve(dict(id=claim['id'], on=about['element'], at=dict(u=about['u'], v=0.0), size=dict(w=size['w'], h=0.1, d=size['w'])))
            if p.refused: said.append(p.refused)
            else: placements.append(dict(id=claim['id'], kind='post', on=about['element'], asset=k, position=[float(v) for v in p.position], normal=[0, 0, 1], size=[size['w'], size['w'], size['h']], color=spec['color'])); claims_out.append(claim); said.append(f'A {k} {size["w"]:.2f} by {size["h"]:.2f} m on {about["element"]}.')
        else:
            p = mesh.resolve(claim)
            if p.refused: said.append(p.refused)
            else:
                placements.append(dict(id=claim['id'], kind=p.kind, on=target, asset=k, position=[float(v) for v in p.position], normal=[float(v) for v in p.normal], size=[float(v) for v in p.size], color=spec['color'], along=[float(v) for v in p.along] if p.along is not None else None)); claims_out.append(claim); said.append(f'A {k} on {target} at ' + (f'u {at.get("u", 0.5):.2f} v {at.get("v", 0.5):.2f}.' if at else 'its middle.'))
    elif about.get('element'):
        said.append(f'You pressed {about["element"]} ({about.get("kind")}); I know: window, door, post, beam, pier, plank, shingle, tile, cut N by M, focus on <part of the tree>. Say one with a size if you like ("window 1.2 wide").')
    else:
        said.append('Press a part of the house first (click it), put the 3D cursor where you mean (Shift+RightClick), then write.')
    for c in claims_out: H.append_claim(ROOM, c)            # rule 1: the claim first, then the part
    if placements:
        r = apply(placements); said.append('(applied)' if r and r.get('status') == 'success' else f'(apply failed: {str(r)[:160]})')
    after(msg, said, list(KINDS) + ['cut', 'focus'])
    return '\n'.join(said)
def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--check':
        c = H.check(ROOM, code=CODE); claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
        r = housekeeping(claims, parts, f'audit({json.dumps(claims)})')
        print(json.dumps(dict(folder=c, scene=result(r)), indent=1))
        return
    if len(sys.argv) > 1 and sys.argv[1] == '--rebuild':
        claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
        r = housekeeping(claims, parts, f'rebuild({json.dumps(claims)}, {json.dumps(parts)})'); print(json.dumps(result(r))); return
    last = 0.0; print('driver up', flush=True)
    if (ROOM / 'message.json').exists(): last = (ROOM / 'message.json').stat().st_mtime      # the last message before this start is already answered
    H.write_state(ROOM, vocabulary=list(KINDS) + ['cut', 'focus'])
    while True:
        p = ROOM / 'message.json'
        if p.exists() and p.stat().st_mtime > last:
            last = p.stat().st_mtime; msg = json.load(open(p)); print('message:', msg.get('text'), '| about:', (msg.get('about') or {}).get('element'), flush=True)
            say = answer(msg); (ROOM / 'say.txt').write_text(say); print('say:', say, flush=True)
        time.sleep(0.4)
if __name__ == '__main__': main()
