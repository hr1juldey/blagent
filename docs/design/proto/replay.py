"""Run parts.py builders without bpy: a recording Obj keeps one AABB per primitive."""
import sys, types, json, math, csv, itertools
S = sys.argv[1] if len(sys.argv) > 1 else None
sys.path.insert(0, S + '/src')
pkg = types.ModuleType('blagent'); pkg.__path__ = [S + '/src/blagent']; sys.modules['blagent'] = pkg
from blagent.smith import parts
from blagent.smith.camera import Camera
TREAD, LANDING = 0.25, 0.542          # inferred: 0.25 is hard-coded in parts.frame; LANDING from recess_wall y0=6.15
sg = types.ModuleType('blagent.smith.stairs_graph'); sg.TREAD, sg.LANDING = TREAD, LANDING
sys.modules[sg.__name__] = sg

def bb(c, h): return [c[0]-h[0], c[1]-h[1], c[2]-h[2], c[0]+h[0], c[1]+h[1], c[2]+h[2]]
def hull(ps, pad=0): return [min(p[i] for p in ps)-pad for i in range(3)] + [max(p[i] for p in ps)+pad for i in range(3)]

class Rec:
    def __init__(s): s.b = []
    def box(s, loc, size, *a, **k): s.b.append(bb(loc, [v/2 for v in size]))
    def cone(s, loc, rb, rt, h, *a, **k): r = max(rb, rt); s.b.append(bb(loc, (r, r, h/2)))
    def tube(s, a, b, r, *x, mid=None, **k): s.b.append(hull([a, b] + ([mid] if mid else []), r))
    def ring(s, loc, r, th, *a): s.b.append(bb(loc, (r+th, r+th, th)))
    def blob(s, loc, sc, *a, **k): s.b.append(bb(loc, sc))
    def add(s, g, m, c1, c2=None, **k):
        if g == 'cloth':
            a, b, L, dp = k['Top_Left'], k['Top_Right'], k['Length'], k['Depth']
            s.b.append(hull([a, b, (a[0], a[1], a[2]-L), (b[0], b[1], b[2]-L)], dp/2))
        elif g == 'corr':
            x, y, z = k['Location']; s.b.append(bb((x, y, z), (k['Width']/2, k['Amplitude'], k['Length']/2)))
        elif g == 'straws':
            r = k['Base_Radius']; s.b.append(hull([(k['Base'][0]-r, k['Base'][1]-r, k['Base'][2]), (k['Tip'][0]+r, k['Tip'][1]+r, k['Tip'][2])]))

def load():
    d = json.load(open(S + '/exam/project.json'))['spec']
    cam = Camera(**d['camera']); rm = d['room']
    R = dict(back=cam.floor_depth(rm['back_floor_row']))
    for side in ('left_wall', 'right_wall'):
        u, v = rm[side]; R[side] = cam.world(u, v, cam.floor_depth(v))[0]
    R['ceiling'] = cam.world(cam.vx, rm['ceiling'][0], cam.floor_depth(rm['ceiling'][1]))[2]
    return d, cam, R

def order(items):
    done, out, left = set(), [], list(items); ids = {i['id'] for i in items}
    while left:
        for i in [i for i in left if i.get('on') not in ids or i.get('on') in done]:
            out.append(i); done.add(i['id']); left.remove(i)
    return out

def build(d, cam, R):
    ctx, out = {'room': R, 'depth': {}}, {}
    for it in order(d['items']):
        if it['kind'] == 'stairs':
            lay = parts.stairs_layout(cam, it, R)
            ctx['steps'] = {it['id']: (lay['d'], lay['h'], lay['n'])}; ctx['depth'][it['id']] = lay['d']
            continue
        o = Rec(); parts.PARTS[it['kind']]['fn'](o, cam, it, ctx, 'm', (0,)*4, (0,)*4)
        out[it['id']] = o.b
    lay = parts.stairs_layout(cam, next(i for i in d['items'] if i['kind'] == 'stairs'), R)
    return out, lay, ctx

def solids(R, lay):
    """room + stairs as boxes: each step is its own prism (one AABB over the flight would be wrong)"""
    far = max(R['back'], lay['reach'] + 0.10); top = R['ceiling']
    # walls are half-spaces (99 m outward), so an item BEHIND a wall collides too: overlap alone misses it
    w = {'left_wall': [[-99, -0.62, 0, R['left_wall'], far+0.12, top]],
         'right_wall': [[R['right_wall'], -0.62, 0, 99, far+0.12, top]],
         'back_wall': [[R['left_wall'], R['back'], 0, lay['split'], 99, top]],
         'floor': [[R['left_wall'], -0.5, -0.03, R['right_wall'], far, 0]]}
    st = []
    for k in range(1, lay['n']+1):
        y0 = lay['d'] + (k-1)*lay['tread']
        y1 = y0 + lay['tread'] + (lay['landing'] if k == lay['n'] else 0)
        x0 = lay['x0'] + (lay['xt']-lay['x0'])*(k-1)/(lay['n']-1)
        st.append([x0, y0, 0, lay['x1'], y1, k*lay['h']])
    w['stairs'] = st
    return w

def depth(a, b): return min(min(a[3+i], b[3+i]) - max(a[i], b[i]) for i in range(3))
def pen(A, B): return max((depth(a, b) for a in A for b in B), default=-1)
def union(bs): return [min(b[i] for b in bs) for i in range(3)] + [max(b[i+3] for b in bs) for i in range(3)]

def pairs(items, sol, skin=0.005, allow=()):
    names = list(items); out = []
    for i, a in enumerate(names):
        for s, B in sol.items():
            p = pen(items[a], B)
            if p > skin and (a, s) not in allow: out.append((a, s, p))
        for b in names[i+1:]:
            p = pen(items[a], items[b])
            if p > skin and (a, b) not in allow and (b, a) not in allow: out.append((a, b, p))
    return out

def project_box(cam, bs):
    pts = [cam.pixel((x, y, z)) for b in bs for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
