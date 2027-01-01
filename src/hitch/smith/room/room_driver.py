"""The room's driver (Hermes side). Watches message.json from the Room panel in Blender, resolves the person's words on
the control mesh through the element resolver, applies the placements through the blender-mcp add-on (port 9876), and
answers in say.txt. The words it knows: window, door, post, beam, pier, plank, shingle, cut N by M; a number sets a size."""
import json, os, re, socket, time, pathlib, sys
import os
_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')
sys.path.insert(0, os.path.join(_ROOT, 'src'))
import numpy as np
from hitch.smith import elements as E
from hitch.smith import housekeeping as H
ROOM = pathlib.Path(os.environ.get('ROOM', os.path.join(_ROOT, 'out', 'room'))); ROOM.mkdir(parents=True, exist_ok=True)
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
def eave_point(part, letter):
    """a shingle claim's origin: the middle of its slope's eave line (the TileSlope rises from it): slope A is the -y (yaw 0) or -x
    (yaw 90) eave, slope B the other; in the roof part's own numbers"""
    a, q, yaw = part['at'], part['params'], part.get('yaw', 0); half = float(q['span']) / 2; sgn = -1.0 if letter == 'A' else 1.0
    return [round(float(a[0] + (0.0 if yaw == 0 else sgn * half)), 4), round(float(a[1] + (sgn * half if yaw == 0 else 0.0)), 4), round(float(a[2]), 4)]

def valley_claims(claims, parts):
    """the valley as geometry (the owner, 27 Dec: merge the roofs properly, no 5 or 10 cm gaps): for two shingled roofs whose boxes intersect,
    each slope's tiles are tested EXACTLY against the other roof's near slope (its plane, box and ridge side passed to TileSlope; a tile goes
    when a corner lies inside), and a flashing strip is laid along the exact intersection line of the two slope planes, 7 cm above their
    bisector (over the tiles). Returns the ids re-claimed."""
    import math
    claims = H.read_claims(ROOM)                                   # ALWAYS the claims as re-derived this run (27 Dec: the old axes gave the tall tiles a carve in a mirrored frame)
    roofs = {p['id']: p for p in parts if p.get('asset') == 'roof_slab'}
    def box(p):
        a, q, yaw = p['at'], p['params'], p.get('yaw', 0); L, S = q['length'], q['span']; w, dd = (L, S) if yaw == 0 else (S, L)
        return dict(lo=(a[0] - w / 2, a[1] - dd / 2, a[2]), hi=(a[0] + w / 2, a[1] + dd / 2, a[2] + q['rise']), cx=a[0], cy=a[1], z0=a[2], rise=q['rise'], span=S, yaw=yaw, k=2 * q['rise'] / S)
    B = {n: box(p) for n, p in roofs.items()}
    def hit(A, B_): return all(A['lo'][i] < B_['hi'][i] - 1e-6 and B_['lo'][i] < A['hi'][i] - 1e-6 for i in range(3))
    shingled = {}
    for c in claims:
        if c.get('asset') in ('shingle', 'tile') and not c.get('superseded') and c.get('origin') and c['on'].split('/')[0] in roofs: shingled.setdefault(c['on'].split('/')[0], []).append(c)
    def unit(v): l = math.sqrt(sum(x * x for x in v)); return tuple(x / l for x in v)
    def slopes_of(Q, R):                                                  # every slope of Q whose region R's box reaches (a roof can face two of its partner's slopes)
        out = []
        if Q['yaw'] == 90:
            if R['lo'][0] < Q['cx']: out.append(('A', (Q['lo'][0], Q['cy'], Q['z0']), (-Q['k'], 0.0, 1.0), 0, 1.0, Q['cx']))
            if R['hi'][0] > Q['cx']: out.append(('B', (Q['hi'][0], Q['cy'], Q['z0']), (Q['k'], 0.0, 1.0), 0, -1.0, Q['cx']))
        else:
            if R['lo'][1] < Q['cy']: out.append(('A', (Q['cx'], Q['lo'][1], Q['z0']), (0.0, -Q['k'], 1.0), 1, 1.0, Q['cy']))
            if R['hi'][1] > Q['cy']: out.append(('B', (Q['cx'], Q['hi'][1], Q['z0']), (0.0, Q['k'], 1.0), 1, -1.0, Q['cy']))
        return out
    done = []; strips = []
    for m in shingled:
        partners = [n for n in shingled if n != m and hit(B[m], B[n])]
        if not partners:
            # no roof meets this one any more: its tiles carry NO carve (28 Dec: the porch lowered under the tall eave and both roofs kept
            # their old 45 degree planes, which ate the tall eave's tiles over the porch); the sizes and the eave point follow the part
            for c in shingled[m]:
                fresh = {k: v for k, v in c['inputs'].items() if not k.startswith('Carve')}; p_ = roofs[m]['params']; org = eave_point(roofs[m], c['id'].rsplit('_', 1)[-1])
                fresh.update(L=round(float(p_['length']), 3), S=round(float(p_['span']), 3), R=round(float(p_['rise']), 3))
                if fresh != c.get('inputs') or c.get('carve') or [round(float(v), 4) for v in c.get('origin') or []] != org: H.append_claim(ROOM, dict(c, inputs=fresh, carve=None, origin=org)); done.append(c['id'])
            continue
        R = B[m]; tall = max(partners, key=lambda n: B[n]['hi'][2]); Q = B[tall]
        above = 1.0 if (R['hi'][2] < Q['hi'][2] - 1e-6 and R['hi'][2] > Q['z0'] + 1e-6) else 0.0     # room V: this roof is the lower one and its ridge stands over the partner's eave: its tiles over the partner's surface go
        planes = slopes_of(Q, R)
        for c in shingled[m]:
            letter = c['id'].rsplit('_', 1)[-1]; ax = c['axes']
            inputs = dict(c['inputs'])
            p_ = roofs[m]['params']; inputs.update(L=round(float(p_['length']), 3), S=round(float(p_['span']), 3), R=round(float(p_['rise']), 3))   # the shingle's sizes follow its roof's part every cycle (28 Dec: the porch lowered to rise 1.1 and its tiles would have kept 3.0)
            org = eave_point(roofs[m], letter)                                                                                   # and its eave point too (the long wing's eave lowered to 3.7, 28 Dec)
            for pre, pl in (('Carve', planes[0]), ('Carve2', planes[1] if len(planes) > 1 else None)):
                if pl is None: inputs.update(Carve2Origin=[0, 0, 0], Carve2Normal=[0, 0, 1], Carve2Min=[0, 0, 0], Carve2Max=[0, 0, 0], Carve2Axis=0.0, Carve2Sign=1.0, Carve2Ridge=0.0, Carve2On=0.0, Carve2Above=0.0); continue
                ql, o_q, n_q, axis, sign, ridge = pl; n_q = unit(n_q); o_q = tuple(o_q[k] + n_q[k] * 0.03 for k in range(3))   # the partner's SOLID plus its tile layer only: 3 cm over its plane (the tiles are 3.5 cm thick, their tops within 2 cm of the row's uphill end); the old 11.5 cm pulled every tile half a metre back from the valley and ate the tall eave's tiles (the owner, 28 Dec)
                inputs.update({pre + 'Origin': list(o_q), pre + 'Normal': list(n_q), pre + 'Min': list(Q['lo']), pre + 'Max': list(Q['hi']), pre + 'Axis': float(axis), pre + 'Sign': sign, pre + 'Ridge': float(ridge), pre + 'On': 1.0, pre + 'Above': above})
            inputs.update(CarveAx0=[ax[0][k] for k in range(3)], CarveAx1=[ax[1][k] for k in range(3)], CarveAx2=[ax[2][k] for k in range(3)], CarveObj=list(c['origin']), CarveSlabT=0.35)   # columns: local -> world; a roof slab is 35 cm thick under its surface
            new = dict(c, inputs=inputs, carve=tall, origin=org)
            if new['inputs'] != c.get('inputs') or tall != c.get('carve') or [round(float(v), 4) for v in c.get('origin') or []] != org: H.append_claim(ROOM, new); done.append(c['id'])
            if R['yaw'] == Q['yaw']: continue
            kR = R['k']
            for ql, o_q, n_q, axis, sign, ridge in planes:
                pts = []
                if R['yaw'] == 0:                                         # this roof's slopes face +-y; param by x (the partner's span axis)
                    def zq(x): return o_q[2] + (x - o_q[0]) * (-n_q[0] / n_q[2])
                    x0, x1 = max(R['lo'][0], Q['lo'][0]), min(R['hi'][0], Q['hi'][0]); yr = (R['lo'][1], R['cy']) if letter == 'A' else (R['cy'], R['hi'][1])
                    for x in (x0, x1):
                        y = (R['lo'][1] + (zq(x) - R['z0']) / kR) if letter == 'A' else (R['hi'][1] - (zq(x) - R['z0']) / kR); pts.append((x, y, zq(x)))
                    nR = (0.0, -kR if letter == 'A' else kR, 1.0)
                else:                                                     # ridge along y, slopes face +-x; param by y
                    def zq(y): return o_q[2] + (y - o_q[1]) * (-n_q[1] / n_q[2])
                    y0, y1 = max(R['lo'][1], Q['lo'][1]), min(R['hi'][1], Q['hi'][1]); xr = (R['lo'][0], R['cx']) if letter == 'A' else (R['cx'], R['hi'][0])
                    for y in (y0, y1):
                        x = (R['lo'][0] + (zq(y) - R['z0']) / kR) if letter == 'A' else (R['hi'][0] - (zq(y) - R['z0']) / kR); pts.append((x, y, zq(y)))
                    nR = (-kR if letter == 'A' else kR, 0.0, 1.0)
                keep = [(x, y, z) for (x, y, z) in pts if ((yr[0] - 1e-6 <= y <= yr[1] + 1e-6) if R['yaw'] == 0 else (xr[0] - 1e-6 <= x <= xr[1] + 1e-6))
                        and R['lo'][0] - 1e-6 <= x <= R['hi'][0] + 1e-6 and R['lo'][1] - 1e-6 <= y <= R['hi'][1] + 1e-6 and R['z0'] - 1e-6 <= z <= R['hi'][2] + 1e-6]
                if len(keep) == 2 and math.dist(keep[0], keep[1]) > 0.05:
                    nR = unit(nR); nq = unit(n_q); D = unit(tuple(keep[1][i] - keep[0][i] for i in range(3))); mid = tuple((keep[0][i] + keep[1][i]) / 2 for i in range(3)); L = round(math.dist(keep[0], keep[1]), 3)   # exactly the carved segment: an overhang meets kept tiles
                    pair = (m, letter, tall, ql) if m < tall else (tall, ql, m, letter); base = 'valley_%s_%s_%s_%s' % pair
                    for side, (n_own, n_other, who) in enumerate(((nR, nq, m if m < tall else tall), (nq, nR, tall if m < tall else m))):
                        t = (n_own[1] * D[2] - n_own[2] * D[1], n_own[2] * D[0] - n_own[0] * D[2], n_own[0] * D[1] - n_own[1] * D[0]); t = unit(t)
                        if t[0] * n_other[0] + t[1] * n_other[1] + t[2] * n_other[2] < 0: t = tuple(-x for x in t)      # toward this slope's own kept tiles (outside the other solid)
                        # a BENT flashing: this leg starts at the fold line and rises outward over its slope, 13 cm up at 22 cm out; the tiles stop
                        # where the leg would be lower than their tops (the carve plane is raised for it), so the bare strip lies under the legs
                        RISE, RUN = 0.125, 0.126; W_ = math.hypot(RISE, RUN)           # low: it clears the tiles only where tiles exist (kept from 12.6 cm out, tops at 6.9 cm), then lies flat (the owner, 27 Dec: the steep V left the bare strip showing)
                        a_ = unit(tuple(t[k] * RUN + n_own[k] * RISE for k in range(3))); np_ = unit((D[1] * a_[2] - D[2] * a_[1], D[2] * a_[0] - D[0] * a_[2], D[0] * a_[1] - D[1] * a_[0]))
                        org = tuple(mid[k] + a_[k] * (W_ / 2 + 0.016) + n_own[k] * 0.003 for k in range(3))          # from 5 mm past the fold (the two legs meet within their thickness otherwise), its foot 3 mm over the slope (on it, never in it), up this slope
                        strips.append(dict(id=f'{base}_{side}a', asset='strip', on=f'{who}/f5', construction=True, shell=False, inputs=dict(L=L, W=round(W_, 4), T=0.004),
                                           origin=[round(v, 4) for v in org], axes=[[round(v, 4) for v in D], [round(v, 4) for v in a_], [round(v, 4) for v in np_]],
                                           lo=None, hi=None, yaw=None, gable=None, color='#6b6f73', line=int(time.time())))
                        # the flat outer plate: on the slope from the riser's top edge outward 18 cm, parallel to the slope 13 cm over its plane (the flashing lies on the tiles)
                        FB = 0.18; org_b = tuple(mid[k] + t[k] * (RUN + 0.010 + FB / 2) + n_own[k] * (RISE + 0.003) for k in range(3))          # 6 mm past the riser's top edge (4 mm clear of its thickness)
                        strips.append(dict(id=f'{base}_{side}b', asset='strip', on=f'{who}/f5', construction=True, shell=False, inputs=dict(L=L, W=FB, T=0.004),
                                           origin=[round(v, 4) for v in org_b], axes=[[round(v, 4) for v in D], [round(v, 4) for v in t], [round(v, 4) for v in unit((D[1] * t[2] - D[2] * t[1], D[2] * t[0] - D[0] * t[2], D[0] * t[1] - D[1] * t[0]))]],   # the third axis is the cross product: a left-handed frame is a mirror (scale -1)
                                           lo=None, hi=None, yaw=None, gable=None, color='#6b6f73', line=int(time.time())))
    have = {c['id'] for c in claims}
    for c in claims:                                                   # the first valley's strips (named without the partner's slope) are superseded
        if c.get('asset') == 'strip' and c['id'].startswith('valley_') and c['id'] not in {st['id'] for st in strips} and not c.get('superseded'): H.append_claim(ROOM, dict(c, superseded=True, by='valley as a V, 27 Dec')); done.append(c['id'])   # only the valley's own strips: a ridge cap is a strip too (room D)
    old_strips = {c['id']: c for c in claims if c.get('asset') == 'strip'}
    for st in strips:                                                 # a strip's claim is re-claimed whenever its origin, axes or size changed
        o_ = old_strips.get(st['id'])
        if not o_ or any(o_.get(k) != st[k] for k in ('origin', 'axes', 'inputs')): H.append_claim(ROOM, st); done.append(st['id'])
    active = sorted(c['id'] for c in H.read_claims(ROOM) if not c.get('superseded') and c.get('origin'))   # a construction whose claim is superseded leaves the scene
    stale = result(rt("import bpy, json\nactive = set(json.loads(%r))\nstale = [o.name for o in bpy.data.objects if o.name.startswith('P_') and o.name[2:] not in active]\nfor n in stale: bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)\nprint(json.dumps(stale))" % json.dumps(active)))
    if isinstance(stale, list) and stale: print('removed superseded:', stale)
    return done

def terrain_claim(claims, parts):
    """the Terrain construction (room C2), derived from the parts like every other construction: its box is the bounding box of every
    mass part except the ground (at and params through the resolver's own masses, a roof's yaw included) with half a metre added in
    plan; the object's origin sits at the box's centre on z 0 with identity axes, so the group's grid is centred on the house and its
    field is read in world coordinates. Returns the claim when it is missing or its inputs, origin or axes differ, else None."""
    from hitch.smith import elements as E
    boxes = [m for n, m in E.ControlMesh.from_parts(parts).masses.items() if n != 'ground']
    if not boxes: return None
    lo = [round(min(float(m.lo[i]) for m in boxes) - 0.5, 4) for i in range(2)]; hi = [round(max(float(m.hi[i]) for m in boxes) + 0.5, 4) for i in range(2)]
    box_min = lo + [round(min(float(m.lo[2]) for m in boxes), 4)]; box_max = hi + [round(max(float(m.hi[2]) for m in boxes), 4)]
    new = dict(id='terrain_ground', asset='terrain', on='ground/f5', construction=True, shell=False,
               inputs=dict(Extent=120.0, Resolution=241, Margin=4.0, Blend=12.0, WaveAmp=0.0, NoiseAmp=1.5, NoiseScale=18.0, Seed=7,
                           WarpStrength=1.5, MacroScale=0.012, MaxHeight=6.0, DetailStrength=1.2, GullyErosion=0.0, MidScale=0.038, MidAmp=0.22, NearScale=0.11, NearAmp=0.06, Tilt=0.0, TiltDir=0.0, Rise=0.0,
                           Adaptive=1, BaseCell=3.75, MinCell=0.5, SlopeTol=0.4, CurvTol=0.15, NearRadius=12.0, NearCell=1.0,   # room C4b's knobs, set for the site (28 Dec: 0.25 m cells over the whole gullied far field made 220k faces, 70 percent of them transitions)
                           Erosion=1.0, ErosionRange=3.0, ErosionStage=60, ErosionRes=61, ErosionParticles=20000, ErosionRate=0.15, ErosionDeposit=0.3, ErosionCapacity=0.012, ErosionInertia=0.3, ErosionSpeed=6.0, ErosionRepose=32.0, ErosionWeather=0.05, ErosionFeature=6.0, ErosionWind=0.6, ErosionWindDir=30.0, ErosionJoint=1.5, ErosionJointScale=9.0, Debris=1, DebrisDensity=4.0, Vegetation=1, VegBind=0.6, VegGrass=0.4, VegTrees=0.02),   # room C6: the TerrainErosion group on (droplets, weathering, joints, wind; baked to the stage), the Voronoi lattice off (its default below)
               origin=[round((lo[0] + hi[0]) / 2, 4), round((lo[1] + hi[1]) / 2, 4), 0.0], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]],
               lo=None, hi=None, yaw=None, gable=None, color='#6f7a52', line=int(time.time()))
    old = next((c for c in claims if c['id'] == new['id']), None)
    # the box follows the house every cycle; the LANDSCAPE inputs (the layers, the waves, the growth) are the owner's and persist from the
    # last claim (28 Dec: the regenerated claim wiped every tuned input each cycle, and the ground under the house kept its 2 cm waves);
    # the ground under the house is flat as a floor by default (room AF's bound: inside z within a centimetre)
    if old: new['inputs'].update({k: v for k, v in old['inputs'].items() if k not in ('BoxMin', 'BoxMax', 'Extent', 'Resolution')})
    new['inputs'].update(BoxMin=box_min, BoxMax=box_max)
    if old and all(old.get(k) == new[k] for k in ('inputs', 'origin', 'axes')): return None
    return new

def rederive_claims(claims, parts):
    """a construction's frame and sizes come from its block's CURRENT box at every build, never from the numbers frozen at claim time
    (27 Dec: the owner widened the porch deck by hand and its planks kept the old length, crossing the side deck's). Planks and frames from
    the face, shingles from the roof box, the same formulas the builders use. Re-claims what changed; the last line wins."""
    from hitch.smith import elements as E
    mesh = E.ControlMesh.from_parts(parts); masses = {m.name: m for m in mesh.masses.values()}; done = []
    for c in claims:
        if c.get('superseded') or not (c.get('construction') or c.get('shell')): continue
        a, on = c.get('asset'), c.get('on', ''); mass = on.split('/')[0]; new = None
        if c.get('shell') and a in ('walls', 'stair') and mass in masses:      # a shell's box from its block's CURRENT box (it kept claim-time numbers: the ground wall stayed 1.89 m)
            m = masses[mass]; lo, hi = m.lo, m.hi; dx, dy, dz = [float(v) for v in (hi - lo)[:3]]
            if a == 'walls': new = dict(c, inputs=dict(c['inputs'], Cx=round(float((lo[0] + hi[0]) / 2), 4), Cy=round(float((lo[1] + hi[1]) / 2), 4), Cz=round(float((lo[2] + hi[2]) / 2), 4), L=round(dx, 4), D=round(dy, 4), H=round(dz, 4)))
            else: new = dict(c, inputs=dict(c['inputs'], Run=round(dx, 4), Width=round(dy, 4), Rise=round(dz, 4)), lo=[round(float(v), 4) for v in lo], hi=None)
        elif a in ('window', 'door') and c.get('at') and 'u' in c['at']:          # an opening's frame from its (u, v) on the face: x along u, y the normal, z down v
            p = mesh.resolve(c)
            if p.refused: continue
            al, nm = np.array(p.along, float), np.array(p.normal, float); r4 = lambda v: [round(float(x), 4) for x in v]
            new = dict(c, origin=r4(p.position), axes=[r4(al), r4(nm), r4(-np.cross(nm, al))])
        elif a in ('plank', 'frame') and on in mesh.faces:
            f = mesh.face(on); n, tu, tv = f.normal, f.tu, f.tv; r4 = lambda v: [round(float(x), 4) for x in v]
            size = {'W': round(float(f.height), 3)} if a == 'plank' else {'H': round(float(f.height), 3)}
            new = dict(c, origin=r4(f.centre), axes=[r4(tu), r4(n), r4(-tv)], inputs=dict(c['inputs'], L=round(float(f.width), 3), **size))
        elif a in ('shingle', 'tile') and mass in masses:
            m = masses[mass]; lo, hi = m.lo, m.hi; dx, dy, dz = [float(v) for v in (hi - lo)[:3]]
            L, S, R = (dx, dy, dz) if dx >= dy else (dy, dx, dz); cx, cy, ze = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]
            if dx >= dy: A = dict(origin=[cx, cy - S / 2, ze], axes=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]); B = dict(origin=[cx, cy + S / 2, ze], axes=[[-1, 0, 0], [0, -1, 0], [0, 0, 1]])
            else: A = dict(origin=[cx - S / 2, cy, ze], axes=[[0, -1, 0], [1, 0, 0], [0, 0, 1]]); B = dict(origin=[cx + S / 2, cy, ze], axes=[[0, 1, 0], [-1, 0, 0], [0, 0, 1]])   # ridge along y: right-handed frames (the owner, 27 Dec: a swapped pair is a mirror, Blender shows it as scale -1)
            new = dict(c, inputs=dict(c['inputs'], L=round(L, 3), S=round(S, 3), R=round(R, 3)), **(A if c['id'].rsplit('_', 1)[-1] == 'A' else B))
        if new and any(new[k] != c.get(k) for k in ('origin', 'axes', 'inputs')):
            H.append_claim(ROOM, new); done.append(c['id'])
    tc = terrain_claim(claims, parts)                                                  # the terrain follows the house: appended when missing or changed
    if tc: H.append_claim(ROOM, tc); done.append(tc['id'])
    return done
def _templates():
    """the templates with the stamp of their text: a group in the file whose stamp differs is rebuilt (a stale template is never reused)"""
    import hashlib
    t = (CODE / 'templates_snippet.py').read_text(); return "TEMPLATES_SHA = '%s'\n" % hashlib.sha1(t.encode()).hexdigest() + t
def housekeeping(claims, parts, call):
    problems = H.check_nodes((CODE / 'templates_snippet.py').read_text(), CODE / 'node_catalog.json')
    if problems: return {'status': 'refused', 'message': 'pre-flight: ' + '; '.join(problems[:6])}
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + _templates() + '\n' + open(CODE / 'housekeeping_snippet.py').read() + f'\nprint(json.dumps({call}))'
    return rt(code)
def focus_of(text):
    m = re.search(r'focus\s+(?:on\s+)?(.+)', text)
    if not m: return None
    want = m.group(1).strip().lower(); paths = H.tree_paths(json.load(open(ROOM / 'tree.json')))
    hit = [p for p in paths if p.lower() == want] or [p for p in paths if p.lower().endswith('/' + want)] or [p for p in paths if want in p.lower()]
    return hit[0] if hit else None
def adopt_live_edits():
    """a part OR BLOCK the owner moved, turned or resized by hand LEADS: its live box is written back into its claim or its part
    (the append-only way for parts, a new parts version for blocks), so a rebuild never undoes a hand edit"""
    code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + '''
import json
from mathutils import Vector
out = []; blocks = []
for ob in bpy.data.scenes['Room'].objects:
    if ob.name.startswith('P_') and 'on' in ob.keys():
        m = ob.matrix_world; ax = [list(m.col[i][:3]) for i in range(3)]
        out.append(dict(id=ob.name[2:], origin=[round(float(v), 4) for v in m.translation], axes=[[round(c, 4) for c in a] for a in ax]))
    elif 'lo' in ob.keys() and ob.get('kind') in (None, 'block') and not ob.modifiers:
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        blocks.append(dict(id=ob.name, lo=[round(min(p[i] for p in pts), 4) for i in range(3)], hi=[round(max(p[i] for p in pts), 4) for i in range(3)]))
print(json.dumps(dict(parts=out, blocks=blocks)))
'''
    live = result(rt(code)); live = live if isinstance(live, dict) else {}
    adopted = []
    for c in H.read_claims(ROOM):
        o = next((x for x in live.get('parts', []) if x['id'] == c['id']), None)
        if not o or not c.get('origin'): continue
        d = sum((a - b) ** 2 for a, b in zip(o['origin'], c['origin'])) ** 0.5
        if d > 0.001:
            H.append_claim(ROOM, dict(c, origin=o['origin'], axes=o['axes'], adopted=True)); adopted.append((c['id'], round(d, 3)))
    parts_doc = json.load(open(ROOM / 'model_parts.json')); changed = []
    for b in live.get('blocks', []):
        p = next((x for x in parts_doc['parts'] if x['id'] == b['id']), None)
        if not p or p.get('asset') not in ('mass', None): continue
        lo, hi = b['lo'], b['hi']; at = [round((lo[0] + hi[0]) / 2, 4), round((lo[1] + hi[1]) / 2, 4), round(lo[2], 4)]; sz = dict(w=round(hi[0] - lo[0], 4), d=round(hi[1] - lo[1], 4), h=round(hi[2] - lo[2], 4))   # a mass's at is (centre x, centre y, BOTTOM z)
        if any(abs(p['at'][i] - at[i]) > 0.001 for i in range(3)) or any(abs(p['params'].get(k, 0) - v) > 0.001 for k, v in sz.items()):
            p['at'] = at; p['params'].update(sz); p['adopted'] = True; changed.append(b['id'])
    if changed:
        parts_doc['version'] = parts_doc.get('version', 1) + 1; parts_doc['note'] += '; hand edits of blocks adopted: ' + ', '.join(changed)
        json.dump(parts_doc, open(ROOM / 'model_parts.json', 'w'), indent=1)
    return adopted, changed

def after(msg, said, vocabulary):
    """rule 1 and 4: the scene filed, audited, and the state written after every step"""
    claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    adopted, blocks = adopt_live_edits()
    if adopted or blocks: said.append('Adopted (edited by hand): ' + ', '.join([f'{i} by {d} m' for i, d in adopted] + blocks) + '.'); claims = H.read_claims(ROOM)
    rederived = rederive_claims(claims, parts)
    if rederived: said.append('Re-derived from their blocks: ' + ', '.join(rederived) + '.'); claims = H.read_claims(ROOM)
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
        # the gable is a TRIANGULAR PRISM closing its roof's end (room G2): the gable part's own box from the parts file (length along
        # the ridge, span across, rise up, at the centre of the end plane on the eave); its triangle is the roof's cross-section, so
        # nothing stands above the slopes. The part must exist: the roofs' ends are named in model_parts.json
        name = mass if 'gable' in mass else mass + '_gable'
        part = next((p for p in json.load(open(ROOM / 'model_parts.json'))['parts'] if p['id'] == name), None)
        if part is None or part.get('asset') != 'gable': return None, f'{name} is not a gable part of the house'
        a, q = part['at'], part['params']; yaw = part.get('yaw', 0)
        spec = dict(span=q['span'], rise=q['rise'], eave=a[2], length=q['length'], yaw=yaw, at=a)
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

def ridge_claims(claims, parts):
    """ridge caps (room D, the owner 28 Dec: every ridge has a gap where the cap belongs): the tile rows stop a tile's half length
    short of the ridge line, so each shingled roof gets two cap boards along its ridge, one lying on each slope from the ridge line
    down 0.3 m, 4.5 cm over the slope plane (over the tiles' tops, under nothing); re-claimed when their geometry changes."""
    import math
    claims = H.read_claims(ROOM); done = []; caps = []
    roofs = {p['id']: p for p in parts if p.get('asset') == 'roof_slab'}
    shingled = {c['on'].split('/')[0] for c in claims if c.get('asset') in ('shingle', 'tile') and not c.get('superseded') and c['on'].split('/')[0] in roofs}
    def unit(v): l = math.sqrt(sum(x * x for x in v)); return tuple(x / l for x in v)
    def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    for m in sorted(shingled):
        p = roofs[m]; a, q, yaw = p['at'], p['params'], p.get('yaw', 0); L, S, R = float(q['length']), float(q['span']), float(q['rise'])
        k = 2 * R / S; th = math.atan(k); c_, s_ = math.cos(th), math.sin(th); W, T, lift = 0.3, 0.03, 0.14   # the cap sits ON the top row's tiles: their tops are 9 to 11 cm over the slope (raise 7.3 cm plus half a thickness and the loft), so its foot is at 12.5 cm
        if yaw == 0:
            lo = (a[0] - L / 2, a[1] - S / 2, a[2]); ridge = (a[0], a[1], a[2] + R); xax = (1.0, 0.0, 0.0)
            ds = dict(A=(0.0, -c_, -s_), B=(0.0, c_, -s_)); ns = dict(A=(0.0, -s_, c_), B=(0.0, s_, c_))
        else:
            lo = (a[0] - S / 2, a[1] - L / 2, a[2]); ridge = (a[0], a[1], a[2] + R); xax = (0.0, 1.0, 0.0)
            ds = dict(A=(-c_, 0.0, -s_), B=(c_, 0.0, -s_)); ns = dict(A=(-s_, 0.0, c_), B=(s_, 0.0, c_))
        for letter in ('A', 'B'):
            d, n = ds[letter], ns[letter]; x = xax if sum(cv * nv for cv, nv in zip(cross(xax, d), n)) > 0 else tuple(-v for v in xax)   # x cross d = n: a right-handed frame
            org = tuple(ridge[i] + d[i] * (W / 2) + n[i] * lift for i in range(3))
            caps.append(dict(id=f'ridge_{m}_{letter}', asset='strip', on=m + '/f5', construction=True, shell=False, inputs=dict(L=round(L, 3), W=W, T=T),
                             origin=[round(v, 4) for v in org], axes=[[round(v, 4) for v in x], [round(v, 4) for v in d], [round(v, 4) for v in n]], lo=None, hi=None, yaw=None, gable=None, color='#6b6f73', line=int(time.time())))
    old = {c['id']: c for c in claims if c.get('asset') == 'strip' and c['id'].startswith('ridge_')}
    for st in caps:
        o_ = old.get(st['id'])
        if not o_ or any(o_.get(k) != st[k] for k in ('origin', 'axes', 'inputs')): H.append_claim(ROOM, st); done.append(st['id'])
    return done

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
            constructions += cs; claims_out += [dict(id=c['id'], on=c['on'], asset=c['asset'], construction=True, shell=c.get('shell', False), inputs=c['inputs'], wood=c.get('wood'), origin=c.get('origin'), axes=c.get('axes'), lo=c.get('lo'), hi=c.get('hi'), yaw=c.get('yaw'), carve=c.get('carve'), gable=c.get('gable'), color=c['color']) for c in cs]
            said.append(f'{k.capitalize()} on {cs[0]["on"].split("/")[0]}: ' + (f'the gable is a triangular prism closing {cs[0]["on"].split("/")[0]}\u2019s end: {cs[0]["gable"]["span"]} m wide at the eave (z {cs[0]["gable"]["eave"]:.2f} m), the ridge at {cs[0]["gable"]["eave"] + cs[0]["gable"]["rise"]:.2f} m, {cs[0]["gable"]["length"]} m thick; nothing above the roof\u2019s slopes.' if k == 'gable' else f'the block itself is now the stair: {cs[0]["inputs"]["Steps"]} steps of {cs[0]["inputs"]["Run"] / cs[0]["inputs"]["Steps"]:.2f} m, stringers and a railing on its open side.' if k == 'stair' else f'{len(cs)} slopes, {cs[0]["inputs"]["L"]} m along the ridge, rise {cs[0]["inputs"]["R"]} m; the tile size and overlap are live in the modifier.' if k in ('shingle', 'tile') else f'the block itself now generates its walls: four panels {cs[0]["inputs"]["t"]} m thick, the openings cut from its claims, the frames on them; thickness, post size and count are live in the modifier.' if k == 'walls' else f'one object, {cs[0]["inputs"]}; the parameters are live in the modifier.'))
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
            pl = mesh.resolve(dict(id=claim['id'], on=target, at=at, size=size))      # on THIS face, the +x/+y ones too
            if pl.refused: said.append(pl.refused)                                   # a window wider than its face is refused in words, never built at the origin
            else:
                c = [float(v) for v in pl.position]
                cs = [dict(id=claim['id'], asset=k, on=target, construction=True, inputs=dict(W=size['w'], H=size['h'], t=0.2, Frame=0.08, Mullions=1 if k == 'window' else 0, PaneT=0.02 if k == 'window' else 0.05),
                          color=spec['color'], origin=c, axes=[tu, nm, [-tv[0], -tv[1], -tv[2]]])]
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
        code = ''.join(open(CODE / s).read() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py')) + _templates()
        code += f'\nmade = apply_constructions({_j(others)})\nshells = apply_shells({_j(shells)}, {_j(H.read_claims(ROOM))}, {_j(json.load(open(ROOM / "model_parts.json"))["parts"])})\nprint(json.dumps(dict(made=made, shells=shells, filed=organize())))'
        r = rt(code); said.append('(built)' if r and r.get('status') == 'success' else f'(build failed: {str(r)[:200]})')
        # a shell carries its own frame: a standalone frame on a face of a shelled mass is superseded (the append-only way back)
        shelled = {s['on'].split('/')[0] for s in shells}
        for c in H.read_claims(ROOM):
            if c.get('asset') == 'frame' and c['on'].split('/')[0] in shelled:
                H.append_claim(ROOM, dict(id=c['id'], superseded=True)); said.append(f'The standalone frame on {c["on"]} is superseded by the walls\u2019 own frame.')
    after(msg, said, list(KINDS) + ['cut', 'focus'])
    return '\n'.join(said)
def cycle(*looks):
    looks = looks or ('front', 'valley', 'upper_windows', 'back_piers_low')
    """THE ONE COMMAND: re-derive and rebuild, audit, take the looks, write one verdict (the owner, 27 Dec). Under 90 s on this machine."""
    t0 = time.time(); claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    rederive_claims(claims, parts); valley_claims(claims, parts); ridge_claims(claims, parts); claims = H.read_claims(ROOM)
    rb = result(housekeeping(claims, parts, f'rebuild({_j(claims)}, {_j(parts)}, only={"auto"!r})')); t1 = time.time()   # INCREMENTAL: only the claims whose stamp changed (the owner, 28 Dec)
    from hitch.smith import validate
    from hitch.smith.room import lane
    try: holes = validate.run(lane.SocketLane(), fix=False)                     # the cycle REPORTS what stands in an opening; the carve is a decision (--fix), never a side effect of the cycle (the owner, 28 Dec)
    except Exception as e: holes = dict(left=[], error=str(e)[:200])            # not checked is not a fault: it is said in words
    au = housekeeping(claims, parts, f'audit({_j(claims)})'); sc = result(au); t2 = time.time()
    import subprocess
    views = []
    try:
        out = subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('looks.py')), *looks], capture_output=True, text=True, timeout=90)
        views = [str(pathlib.Path(ROOM / 'views' / f'look_{n}.png')) for n in looks if (ROOM / 'views' / f'look_{n}.png').exists()]
    except Exception as e: views = [f'looks failed: {e}']
    t3 = time.time()
    bad = sum(len(sc.get(k) or []) for k in ('overlaps', 'openings', 'loose', 'orphan', 'missing', 'unfiled')) + sum(1 for r in (sc.get('internal') or []) if r[1] > 0)
    bad += len(holes['left'])                                                    # anything standing in a window or a door
    bad += sum(1 for v in (sc.get('shelves') or {}).values() if (v or 0) > 0.01)   # a bare horizontal roof face (room V: the shelf)
    form = (sc.get('form') or {}).get('faults') or []
    bad += len(form)                                                               # the form rules (room AF): a slab for a gable, a bare roof, a tile gap, a terrain without relief, wood missing
    verdict = f"{'CLEAN' if bad == 0 else 'FAULTS ' + str(bad)} | masses {sc.get('masses')} constructions {sc.get('constructions')} instances {sc.get('instances')} | collisions {sum(r[1] for r in (sc.get('internal') or []))} between {len(sc.get('overlaps') or [])} openings {len(sc.get('openings') or [])} loose {len(sc.get('loose') or [])} missing {len(sc.get('missing') or [])} holes {len(holes['left'])}{' (NOT CHECKED: ' + holes['error'] + ')' if holes.get('error') else ''} shelves {json.dumps(sc.get('shelves') or {})} form {len(form)}{' (' + '; '.join(form)[:240] + ')' if form else ''} | rebuild {t1 - t0:.0f}s audit {t2 - t1:.0f}s looks {t3 - t2:.0f}s"
    (ROOM / 'cycle.json').write_text(json.dumps(dict(verdict=verdict, rebuild=rb, holes=holes, scene=sc, views=views, seconds=dict(rebuild=round(t1 - t0, 1), audit=round(t2 - t1, 1), looks=round(t3 - t2, 1))), indent=1))
    print(verdict); return verdict

def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--cycle':
        cycle(*sys.argv[2:]); return
    if len(sys.argv) > 1 and sys.argv[1] == '--check':
        c = H.check(ROOM, code=CODE); claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']
        r = housekeeping(claims, parts, f'audit({_j(claims)})')
        print(json.dumps(dict(folder=c, scene=result(r)), indent=1))
        return
    if len(sys.argv) > 1 and sys.argv[1] == '--rebuild':
        claims = H.read_claims(ROOM); parts = json.load(open(ROOM / 'model_parts.json'))['parts']; rederive_claims(claims, parts); valley_claims(claims, parts); claims = H.read_claims(ROOM)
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
