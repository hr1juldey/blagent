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
            pier=dict(kind='vertex', size=dict(w=0.5, h=1.2), color='#7d7267'),
            shingle=dict(construction=True), tile=dict(construction=True), plank=dict(construction=True), frame=dict(construction=True), rail=dict(construction=True), walls=dict(construction=True), gable=dict(construction=True), stair=dict(construction=True))
CONSTRUCTIONS = ('shingle', 'tile', 'plank', 'frame', 'rail', 'walls', 'gable', 'stair')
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
def _j(x):
    """a value for a call string: the JSON text as a Python literal, parsed inside Blender (so True and None arrive as themselves)"""
    return f'json.loads({json.dumps(x)!r})'
def housekeeping(claims, parts, call):
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py', 'templates_snippet.py', 'housekeeping_snippet.py')) + f'\nprint(json.dumps({call}))'
    return rt(code)
def focus_of(text):
    m = re.search(r'focus\s+(?:on\s+)?(.+)', text)
    if not m: return None
    want = m.group(1).strip().lower(); paths = H.tree_paths(json.load(open(ROOM / 'tree.json')))
    hit = [p for p in paths if p.lower() == want] or [p for p in paths if p.lower().endswith('/' + want)] or [p for p in paths if want in p.lower()]
    return hit[0] if hit else None
def adopt_live_edits():
    """a part the owner moved or turned by hand LEADS: its live matrix is written back into its claim (the append-only way), so a
    rebuild never undoes a hand edit (27 Dec: the owner shoved the railing into place himself; a rebuild would have pulled it back)"""
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + '''
import json
out = []
for ob in bpy.data.scenes['Room'].objects:
    if ob.name.startswith('P_') and 'on' in ob.keys():
        m = ob.matrix_world; ax = [list(m.col[i][:3]) for i in range(3)]
        out.append(dict(id=ob.name[2:], origin=[round(float(v), 4) for v in m.translation], axes=[[round(c, 4) for c in a] for a in ax]))
print(json.dumps(out))
'''
    live = {o['id']: o for o in result(rt(code)) if isinstance(o, dict) and 'id' in o} if isinstance(result(rt(code)), list) else {}
    adopted = []
    for c in H.read_claims(ROOM):
        o = live.get(c['id'])
        if not o or not c.get('origin'): continue
        d = sum((a - b) ** 2 for a, b in zip(o['origin'], c['origin'])) ** 0.5
        if d > 0.001:
            c2 = dict(c, origin=o['origin'], axes=o['axes'], adopted=True); H.append_claim(ROOM, c2); adopted.append((c['id'], round(d, 3)))
    return adopted

def after(msg, said, vocabulary):
    """rule 1 and 4: the scene filed, audited, and the state written after every step"""
    claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    adopted = adopt_live_edits()
    if adopted: said.append('Adopted into the claims (moved by hand): ' + ', '.join(f'{i} by {d} m' for i, d in adopted) + '.'); claims = H.read_claims(ROOM)
    r = housekeeping(claims, parts, 'dict(audit=audit(%s), focus=set_focus(%s))' % (_j(claims), _j(json.load(open(ROOM / 'focus.json')).get('focus', 'House') if (ROOM / 'focus.json').exists() else 'House')))
    try:
        res = result(r); a = res['audit']
        if a['missing']: said.append(f"Re-applying {len(a['missing'])} claim(s) that had no part."); housekeeping(claims, parts, f'rebuild({_j(claims)}, {_j(parts)})')
        if a['loose'] or a['orphan']: said.append(f"Loose: {a['loose'][:4]} orphan: {a['orphan'][:4]} (filed under House/loose until claimed)")
        if a.get('unfiled'): housekeeping(claims, parts, 'organize()'); said.append(f"Filed {len(a['unfiled'])} part(s) that were still in the master collection.")
    except Exception as e: said.append(f'(audit unreadable: {str(e)[:120]})')
    st = H.write_state(ROOM, vocabulary=vocabulary, last=dict(text=msg.get('text'), about=(msg.get('about') or {}).get('element')))
    with open(ROOM / 'history.jsonl', 'a') as f: f.write(json.dumps(dict(at=msg.get('at'), text=msg.get('text'), about=msg.get('about'), said=said)) + '\n')
    return st
def construction_for(k, about, params):
    """the level-two words -> construction dicts for apply_constructions (one object per element; the many live in the node group)"""
    on = about.get('element', ''); mass = on.split('/')[0]
    if k == 'gable' and ('gable' in mass or 'roof' in mass):
        # the gable is a wall on its wall's top: the long roof's gable on the long wall's end, the tall roof's on the upper floor's front
        name = mass if 'gable' in mass else mass + '_gable'
        roof = 'long_roof' if name.startswith('long') else 'tall_roof'; wall = 'long_wall' if name.startswith('long') else 'tall_wall_upper'
        if roof not in mesh.masses or wall not in mesh.masses: return None, f'{roof} or {wall} is not a mass of the house'
        r, w = mesh.masses[roof], mesh.masses[wall]; yaw = 0 if name.startswith('long') else 90
        half_span = ((r.hi[0] - r.lo[0]) if yaw else (r.hi[1] - r.lo[1])) / 2; rise = float(r.hi[2] - r.lo[2]); zr = float(r.hi[2])
        z0 = float(w.hi[2]) + 0.001
        if yaw == 0:   # the ridge along x: the wall's depth across; the gable at the wall's far (-x) end plane, inside the wall's footprint
            c0, c1 = float(w.lo[1]), float(w.hi[1]); width = c1 - c0; zc = zr - (width / 2) * (rise / half_span); along0, along1 = float(w.lo[0]), float(w.lo[0]) + 0.2
        else:          # the ridge along y: the wall's width across; the gable on the upper floor's front (-y) wall plane
            c0, c1 = float(w.lo[0]), float(w.hi[0]); width = c1 - c0; zc = zr - (width / 2) * (rise / half_span); along0, along1 = float(w.lo[1]), float(w.lo[1]) + 0.2
        spec = dict(base=round(width, 3), z0=round(z0, 3), zc=round(zc, 3), zr=round(zr, 3), t=0.2, yaw=yaw, c0=round(c0, 3), c1=round(c1, 3), along0=round(along0, 3), along1=round(along1, 3))
        return [dict(id=f'gable_{name}', asset='gable', on=name + '/f2', inputs=spec, gable=spec, color='#5e524a', construction=True, shell=True)], None
    if k == 'stair' and mass in mesh.masses:
        m = mesh.masses[mass]; dx, dy, dz = float(m.hi[0] - m.lo[0]), float(m.hi[1] - m.lo[1]), float(m.hi[2] - m.lo[2])
        steps = max(2, round(dz / 0.19))
        return [dict(id=f'stair_{mass}', asset='stair', on=mass + '/f2', inputs=dict(Run=round(dx, 3), Rise=round(dz, 3), Width=round(dy, 3), Steps=steps, Rail=0.95, Thick=0.08),
                      lo=[round(float(v), 4) for v in m.lo], color='#8f7d62', construction=True, shell=True)], None
    if k == 'walls' and mass in mesh.masses:
        m = mesh.masses[mass]; lo, hi = m.lo, m.hi
        inputs = dict(Cx=round(float((lo[0] + hi[0]) / 2), 3), Cy=round(float((lo[1] + hi[1]) / 2), 3), Cz=round(float((lo[2] + hi[2]) / 2), 3), L=round(float(hi[0] - lo[0]), 3), D=round(float(hi[1] - lo[1]), 3), H=round(float(hi[2] - lo[2]), 3), t=0.2, Post=0.2, N=max(2, round(float(hi[0] - lo[0]) / 2.2) + 1))
        if params.get('N'): inputs['N'] = int(params['N'])
        inputs.update({k: v for k, v in params.items() if k != 'N'})
        return [dict(id=f'walls_{mass}', asset='walls', on=mass + '/f2', inputs=inputs, color='#5e524a', construction=True, shell=True)], None
    if k in ('shingle', 'tile'):
        m = mesh.masses.get(mass)
        if m is None: return None, f'{mass} is not a mass of the house'
        other = 'tall_roof' if mass == 'long_roof' else 'long_roof' if mass == 'tall_roof' else None      # the valley partner
        lo, hi = m.lo, m.hi; dx, dy, dz = float(hi[0] - lo[0]), float(hi[1] - lo[1]), float(hi[2] - lo[2]); cx, cy, ze = float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2), float(lo[2])
        L, S, R = (dx, dy, dz) if dx >= dy else (dy, dx, dz); inputs = dict(L=round(L, 3), S=round(S, 3), R=round(R, 3), **params)
        if dx >= dy: A = dict(origin=[cx, cy - S / 2, ze], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]); B = dict(origin=[cx, cy + S / 2, ze], axes=[[-1, 0, 0], [0, -1, 0], [0, 0, 1]])
        else: A = dict(origin=[cx - S / 2, cy, ze], axes=[[0, 1, 0], [1, 0, 0], [0, 0, 1]]); B = dict(origin=[cx + S / 2, cy, ze], axes=[[0, -1, 0], [-1, 0, 0], [0, 0, 1]])
        return [dict(id=f'shingle_{mass}_A', asset='shingle', on=mass + '/f5', inputs=inputs, color='#d1bba8', construction=True, carve=other, **A), dict(id=f'shingle_{mass}_B', asset='shingle', on=mass + '/f5', inputs=inputs, color='#d1bba8', construction=True, carve=other, **B)], None
    if k == 'plank' and about.get('kind') == 'face':
        f = mesh.face(on); c, n, tu, tv = [float(v) for v in f.centre], [float(v) for v in f.normal], [float(v) for v in f.tu], [float(v) for v in f.tv]
        return [dict(id=f'plank_{on.replace("/", "_")}', asset='plank', on=on, inputs=dict(L=round(f.width, 3), W=round(f.height, 3), **params), color='#a89a82', construction=True, origin=c, axes=[tu, n, [-tv[0], -tv[1], -tv[2]]])], None
    if k == 'frame' and about.get('kind') == 'face':
        f = mesh.face(on); c, n, tu, tv = [float(v) for v in f.centre], [float(v) for v in f.normal], [float(v) for v in f.tu], [float(v) for v in f.tv]
        return [dict(id=f'frame_{on.replace("/", "_")}', asset='frame', on=on, inputs=dict(L=round(f.width, 3), H=round(f.height, 3), N=max(2, round(f.width / 2.2) + 1), **params), color='#3a2b1f', construction=True, origin=c, axes=[tu, n, [-tv[0], -tv[1], -tv[2]]])], None
    if k == 'rail' and about.get('kind') in ('edge', 'face'):
        name = on if about['kind'] == 'edge' else sorted(e for e in mesh.edges if e.startswith(mass + '/e'))[0]
        e = mesh.edge(name); d = [float(v) for v in e.direction]; side = [-d[1], d[0], 0] if abs(d[2]) < 1e-6 else [1, 0, 0]
        m = mesh.masses[mass]; lo, hi = m.lo, m.hi
        # the railing stands on the mass's TOP surface, on the edge's top counterpart, inset half its thickness into the mass
        start = e.start.copy(); start[2] = float(hi[2])
        inward = np.array(lo + hi) / 2 - start; inward[2] = 0; inward = inward / (np.linalg.norm(inward) or 1)
        start = start + inward * float(params.get('Thick', 0.08)) / 2
        return [dict(id=f'rail_{name.replace("/", "_")}', asset='rail', on=name, inputs=dict(L=round(e.length, 3), **params), color='#8f7d62', construction=True, origin=[float(v) for v in start], axes=[d, side, [0, 0, 1]])], None
    return None, None

def answer(msg):
    text = (msg.get('text') or '').lower().strip(); about = msg.get('about') or {}; said = []; placements = []; claims_out = []; constructions = []; handled = False
    foc = focus_of(text)
    if foc:
        json.dump(dict(focus=foc), open(ROOM / 'focus.json', 'w')); said.append(f'Focus on {foc}: {len(H.subtree_masses(json.load(open(ROOM / "tree.json")), foc))} mass(es) in context; the rest is hidden, not gone.')
        after(msg, said, list(KINDS)); return '\n'.join(said)
    if text.startswith('unfocus') or text.startswith('focus house'):
        json.dump(dict(focus='House'), open(ROOM / 'focus.json', 'w')); said.append('Focus on the whole House.'); after(msg, said, list(KINDS)); return '\n'.join(said)
    nums = [float(x) for x in re.findall(r'(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])', text)]
    n = nums[0] / 1000 if nums and nums[0] > 10 else (nums[0] if nums else None)
    words = [k for k in KINDS if k in text]
    if words and words[0] in CONSTRUCTIONS and about.get('element'):
        k = words[0]; params = dict(shingle=dict(TileW=n) if n else {}, plank=dict(PlankW=n) if n else {}, frame=dict(N=int(n)) if n else {}, rail=dict(H=n) if n else {}, walls=(dict(N=int(n)) if 'post' in text else dict(t=n)) if n else {}, gable={}, stair=dict(Steps=int(n)) if n else {})[k]
        cs, why = construction_for(k, about, params)
        if cs is None or why: said.append(why or f'A {k} needs a {"roof mass" if k in ("shingle", "tile") else "face" if k in ("plank", "frame") else "mass" if k == "walls" else "edge"}; you pressed {about.get("element")} ({about.get("kind")}).')
        else:
            constructions += cs; claims_out += [dict(id=c['id'], on=c['on'], asset=c['asset'], construction=True, shell=c.get('shell', False), inputs=c['inputs'], origin=c.get('origin'), axes=c.get('axes'), lo=c.get('lo'), hi=c.get('hi'), yaw=c.get('yaw'), carve=c.get('carve'), gable=c.get('gable'), color=c['color']) for c in cs]
            said.append(f'{k.capitalize()} on {cs[0]["on"].split("/")[0]}: ' + (f'the gable is a wall on its wall\u2019s top: {cs[0]["gable"]["base"]} m wide, ridge at {cs[0]["gable"]["zr"]:.2f} m, its edges on the roof\u2019s slopes.' if k == 'gable' else f'the block itself is now the stair: {cs[0]["inputs"]["Steps"]} steps of {cs[0]["inputs"]["Run"] / cs[0]["inputs"]["Steps"]:.2f} m, stringers and a railing on its open side.' if k == 'stair' else f'{len(cs)} slopes, {cs[0]["inputs"]["L"]} m along the ridge, rise {cs[0]["inputs"]["R"]} m; the tile size and overlap are live in the modifier.' if k in ('shingle', 'tile') else f'the block itself now generates its walls: four panels {cs[0]["inputs"]["t"]} m thick, the openings cut from its claims, the frames on them; thickness, post size and count are live in the modifier.' if k == 'walls' else f'one object, {cs[0]["inputs"]}; the parameters are live in the modifier.'))
        words = []; handled = True
    cut = re.search(r'cut\s+(\d+)\s*(?:by|x|,)\s*(\d+)', text)
    if cut and about.get('kind') == 'face':
        names = mesh.cut(about['element'], int(cut.group(1)), int(cut.group(2))); said.append(f'Cut {about["element"]} into {cut.group(1)} by {cut.group(2)}: {len(names)} faces; press one and say what goes on it.')
    elif words and about.get('element'):
        k = words[0]; spec = KINDS[k]; at = {}
        if spec['kind'] == 'face' and about['kind'] == 'face': at = dict(u=about['u'], v=about['v'])
        elif spec['kind'] == 'edge' and about['kind'] in ('edge', 'face'): at = dict(t=about.get('t', 0.5))
        size = dict(spec['size'])
        if n is not None:
            if 'wide' in text or 'window' in k: size['w'] = n
            if 'tall' in text or 'high' in text or 'door' in k or 'post' in k or 'pier' in k: size['h'] = n
        target = about['element'] if spec['kind'] == about.get('kind') or (spec['kind'] == 'edge' and about.get('kind') == 'face') else about['element']
        claim = dict(id=f'{k}_{msg["id"]}', on=target, at=at, size=size, color=spec['color'])
        if k in ('window', 'door') and about.get('kind') == 'face':
            # an opening is an asset (jambs, head, sill, mullions, a pane) in a cut 2 cm larger: never a box through the panel
            f = mesh.face(target); tu, tv, nm = [float(v) for v in f.tu], [float(v) for v in f.tv], [float(v) for v in f.normal]
            c = [float(v) for v in f.lo] + np.array(tu) * at['u'] * f.width + np.array(tv) * at['v'] * f.height
            cs = [dict(id=claim['id'], asset=k, on=target, construction=True, inputs=dict(W=size['w'], H=size['h'], t=0.2, Frame=0.08, Mullions=1 if k == 'window' else 0, PaneT=0.02 if k == 'window' else 0.05),
                      color=spec['color'], origin=[float(v) for v in c], axes=[tu, nm, [-tv[0], -tv[1], -tv[2]]])]
            constructions += cs; claims_out += [dict(id=cs[0]['id'], on=target, asset=k, construction=True, at=at, size=size, inputs=cs[0]['inputs'], origin=cs[0]['origin'], axes=cs[0]['axes'], color=spec['color'])]
            said.append(f'A {k} {size["w"]:.2f} by {size["h"]:.2f} m on {target} at u {at["u"]:.2f} v {at["v"]:.2f}: frame, sill, {"mullion and pane" if k == "window" else "board"}; the cut in the wall is 2 cm larger all round.')
            handled = True
        elif about.get('kind') == 'face' and spec['kind'] == 'edge':
            # a post on a face: stand it at the face's point, on the surface
            p = mesh.resolve(dict(id=claim['id'], on=about['element'], at=dict(u=about['u'], v=0.0), size=dict(w=size['w'], h=0.1, d=size['w'])))
            if p.refused: said.append(p.refused)
            else: placements.append(dict(id=claim['id'], kind='post', on=about['element'], asset=k, position=[float(v) for v in p.position], normal=[0, 0, 1], size=[size['w'], size['w'], size['h']], color=spec['color'])); claims_out.append(claim); said.append(f'A {k} {size["w"]:.2f} by {size["h"]:.2f} m on {about["element"]}.')
        else:
            p = mesh.resolve(claim)
            if p.refused: said.append(p.refused)
            else:
                placements.append(dict(id=claim['id'], kind=p.kind, on=target, asset=k, position=[float(v) for v in p.position], normal=[float(v) for v in p.normal], size=[float(v) for v in p.size], color=spec['color'], along=[float(v) for v in p.along] if p.along is not None else None)); claims_out.append(claim); said.append(f'A {k} on {target} at ' + (f'u {at.get("u", 0.5):.2f} v {at.get("v", 0.5):.2f}.' if at else 'its middle.'))
    elif about.get('element') and not handled:
        said.append(f'You pressed {about["element"]} ({about.get("kind")}); I know: window, door, post, beam, pier, shingle (a roof mass), plank, frame (a face), rail (an edge), walls (a mass), cut N by M, focus on <part of the tree>. Say one with a size if you like ("window 1.2 wide", "plank 0.15", "frame 6", "walls 0.3").')
    elif not handled:
        said.append('Press a part of the house first (click it), put the 3D cursor where you mean (Shift+RightClick), then write.')
    for c in claims_out: H.append_claim(ROOM, c)            # rule 1: the claim first, then the part
    if placements:
        r = apply(placements); said.append('(applied)' if r and r.get('status') == 'success' else f'(apply failed: {str(r)[:160]})')
    if constructions:
        shells = [c for c in constructions if c.get('shell')]; others = [c for c in constructions if not c.get('shell')]
        code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py', 'templates_snippet.py'))
        code += f'\nmade = apply_constructions({_j(others)})\nshells = apply_shells({_j(shells)}, {_j(H.read_claims(ROOM))}, {_j(json.load(open(ROOM / "model_parts.json"))["parts"])})\nprint(json.dumps(dict(made=made, shells=shells, filed=organize())))'
        r = rt(code); said.append('(built)' if r and r.get('status') == 'success' else f'(build failed: {str(r)[:200]})')
        # a shell carries its own frame: a standalone frame on a face of a shelled mass is superseded (the append-only way back)
        shelled = {s['on'].split('/')[0] for s in shells}
        for c in H.read_claims(ROOM):
            if c.get('asset') == 'frame' and c['on'].split('/')[0] in shelled:
                H.append_claim(ROOM, dict(id=c['id'], superseded=True)); said.append(f'The standalone frame on {c["on"]} is superseded by the walls\u2019 own frame.')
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
        r = housekeeping(claims, parts, f'rebuild({_j(claims)}, {_j(parts)})'); print(json.dumps(result(r))); return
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
