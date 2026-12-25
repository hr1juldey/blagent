"""run place.py on the 31 exam items:  python3 -I exam_place.py <slice> [left_wall_x]"""
import sys, os, time, copy
S = sys.argv[1]; HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(HERE + '/replay.py').read())
import importlib.util
spec_ = importlib.util.spec_from_file_location('place', HERE + '/place.py'); place = importlib.util.module_from_spec(spec_); spec_.loader.exec_module(place)

ROUND = ('bucket', 'barrel')
ALLOW_KIND = {'inside', 'atop'}

def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1])); i = ix*iy
    return i / max((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - i, 1e-9)

def decl(it):
    if 'box' in it: return it['box']
    pts = it.get('points') or [it['top_left'], it['top_right'], [it['top_left'][0], it['bottom']]]
    pad = it.get('thick', 0)/2
    return [min(p[0] for p in pts)-pad, min(p[1] for p in pts)-pad, max(p[0] for p in pts)+pad, max(p[1] for p in pts)+pad]

def run_builder(it, ctx):
    o = Rec(); parts.PARTS[it['kind']]['fn'](o, cam, it, ctx, 'm', (0,)*4, (0,)*4); return o.b

def shift(bs, dx=0, dy=0, dz=0): return [[b[0]+dx, b[1]+dy, b[2]+dz, b[3]+dx, b[4]+dy, b[5]+dz] for b in bs]
def thin(bs, s):
    f = min(b[1] for b in bs); return [[b[0], f+(b[1]-f)*s, b[2], b[3], f+(b[4]-f)*s, b[5]] for b in bs]

def plan(wall_left=None):
    global d, cam, R
    d, cam, R = load()
    if wall_left is not None: R['left_wall'] = wall_left
    before, lay, ctx = build(d, cam, R)
    sol = solids(R, lay)
    items = {i['id']: i for i in d['items']}
    stairs = dict(lay)
    placed, rel, findings, needs = {}, {}, {}, {}
    def rank(it):
        on = it.get('on', 'floor')
        if it['kind'] in ('cloth', 'rod') and on not in items: return 3
        if on in items: return 2
        if on in ('left_wall', 'right_wall', 'back_wall'): return 1
        return 0
    todo = [i for i in d['items'] if i['kind'] != 'stairs']
    todo.sort(key=lambda i: (rank(i), -(decl(i)[2]-decl(i)[0])*(decl(i)[3]-decl(i)[1])))
    layer = {}
    while todo:
        it = next(i for i in todo if i.get('on') not in items or i['on'] == 'stairs' or i['on'] in placed)
        todo.remove(it)
        n, on, kind = it['id'], it.get('on', 'floor'), it['kind']
        if on in findings:                                    # never judge a child of an unplaced parent
            placed[n] = run_builder(it, ctx); findings[n] = ('BLOCKED_BY', on); continue
        base = run_builder(it, ctx)
        u = union(base); variants = []
        scales = (1,) if kind in ROUND else (1, .75, .5, .35)
        skip = set()
        if on in items and on != 'stairs':
            r = place.relation(decl(it), decl(items[on]), items[on]['kind'], kind)
            rel[n] = (on, r)
            P = union(placed[on])
            if r == 'inside':
                variants = [(0, r, base and shift(base, dy=(P[1]+P[4])/2-(u[1]+u[4])/2))]
                skip = {on}
            elif r == 'atop':
                for k in range(21):
                    y = P[1] + (P[4]-P[1])*k/20
                    bs = run_builder(dict(it, nudge=it.get('nudge', 0)+y-ctx['depth'][n]), dict(ctx, depth=dict(ctx['depth'])))
                    bs = shift(bs, dz=P[5]-union(bs)[2])
                    err = abs(cam.pixel((0, y, P[5]))[1]-it['box'][3])/place.TAU_PX
                    for s in scales:
                        variants.append((err**2 + .5*(1-s), r, thin(bs, s)))
            else:
                for s in scales:
                    t = thin(base, s); variants.append((.5*(1-s), r, shift(t, dy=P[1]-place.SKIN-union(t)[4])))
        elif on in ('left_wall', 'right_wall') and kind not in ('cloth', 'rod'):
            wx = R[on]; sg_ = 1 if on == 'left_wall' else -1
            u0, v0, u1, v1 = it['box']
            for p in (.3, .25, .35, .2, .4, .15, .45, .12, .08):
                inner = wx + sg_*p
                near = wx*cam.f/((u0 if sg_ > 0 else u1)-cam.vx); far = inner*cam.f/((u1 if sg_ > 0 else u0)-cam.vx)
                if not (0 < near < far): continue
                z1 = cam.z-(v0-cam.vy)*(near if v0 < cam.vy else far)/cam.f
                z0 = cam.z-(v1-cam.vy)*(near if v1 > cam.vy else far)/cam.f
                xs = sorted((wx+sg_*place.SKIN, inner))
                if z1 > z0: variants.append((abs(p-.2), f'wall p={p}', [[xs[0], near, z0, xs[1], far, min(z1, R['ceiling'])]]))
        elif on in ('left_wall', 'right_wall'):
            wx = R[on]; sg_ = 1 if on == 'left_wall' else -1
            if kind == 'rod':
                rad = (u[3]-u[0])/2 if False else cam.size(it['thick'], cam.side_depth(it['points'][0][0], wx))/2
                x = wx + sg_*(rad+place.SKIN)
                pts = [cam.world(*p, cam.side_depth(p[0], x)) for p in it['points']]
                variants = [(0, 'wall', [hull(pts, rad)])]
            else:                                   # cloths on one line: stacked layers 4 cm apart
                for k in range(8):
                    x = wx*0.72 + sg_*0.04*k*(1) - sg_*0.08
                    tl, tr = it['top_left'], it['top_right']
                    d0, d1 = cam.side_depth(tl[0], x), cam.side_depth(tr[0], x)
                    a, b = cam.world(*tl, d0), cam.world(*tr, d1)
                    L = a[2]-cam.world(tl[0], it['bottom'], (d0+d1)/2)[2]
                    variants.append((abs(k-2)/10, f'line layer {k}', [hull([a, b, (a[0], a[1], a[2]-L), (b[0], b[1], b[2]-L)], .0175)]))
        elif on == 'back_wall' or kind == 'cloth':
            for s in scales:
                t = thin(base, s); back = R['back'] - place.SKIN
                for k in range(6):
                    dy = min(back - union(t)[4], 0) - 0.04*k
                    variants.append((.5*(1-s)+.1*k, 'back', shift(t, dy=dy)))
        else:                                       # floor or stairs
            v1 = it['box'][3] if 'box' in it else max(p[1] for p in it['points'])
            dd = ctx['depth'].get(n)
            sup = place.supports(cam, v1, lambda q: (u[0], u[3]), stairs)
            if on == 'stairs': sup = [s for s in sup if s[1] != 'floor']
            for err, name, z, lo, hi in sup:
                for k in range(25):
                    y = lo+(hi-lo)*k/24
                    if 'box' in it:
                        j = dict(it, nudge=it.get('nudge', 0)+y-dd) if kind != 'shoes' else it
                        c = dict(ctx, depth=dict(ctx['depth']))
                        bs = run_builder(j, c)
                        if kind != 'shoes': bs = shift(bs, dz=z-union(bs)[2])
                    else:
                        bs = shift(base, dz=z-u[2])
                    rowerr = abs(cam.vy+(cam.z-z)*cam.f/y-v1)/place.TAU_PX
                    for s in scales:
                        variants.append((rowerr**2+.5*(1-s), name, thin(bs, s)))
            if 'box' in it and on == 'floor':       # raised on something the inventory does not name (a brick)
                for k in range(1, 11):
                    z = k/100; y = (cam.z-z)*cam.f/(v1-cam.vy)
                    for back_y in [R['back']-place.SKIN-(u[4]-u[1])*s for s in scales]:
                        if back_y < y:
                            zz = cam.z-(v1-cam.vy)*back_y/cam.f
                            if 0 < zz <= .10:
                                bs = run_builder(dict(it, nudge=it.get('nudge', 0)+back_y-dd), dict(ctx, depth=dict(ctx['depth'])))
                                bs = shift(bs, dz=zz-union(bs)[2])
                                for s in scales: variants.append((1+zz+.5*(1-s), f'shim {zz*100:.0f}cm', thin(bs, s)))
                    break
            if not sup and not variants: findings[n] = ('NO_SUPPORT', f'no floor or tread within {place.TAU_PX} px of row {v1}')
        obstacles = {**{k: v for k, v in sol.items() if not (k == 'floor')}, **{k: v for k, v in placed.items() if k not in skip}}
        if 'box' in it and kind != 'shoes':
            variants = [v for v in variants if iou(decl(it), project_box(cam, v[2])) >= min(.55, iou(decl(it), project_box(cam, base))-.02)]
        if {n} & {'pillar'}: skip = skip | {'ledge'}                     # masonry of one wall may join (Q2 owns it)
        tag, boxes, cost = place.solve(variants, obstacles) if variants else (None, {}, None)
        if tag is None:
            placed[n] = base
            findings.setdefault(n, ('NO_FIT', ', '.join(f'{k} {v*100:.1f}cm' for k, v in (boxes or {}).items()) or 'no candidate'))
        else:
            placed[n] = boxes; rel.setdefault(n, (None, tag))
        # how far each side wall would have to move for this item as pointed (floor items only)
        if on == 'floor' and 'box' in it:
            need_l = R['left_wall'] - union(base)[0]
            need_r = union(base)[3] - R['right_wall']
            if need_l > 0: needs[n] = ('left_wall', need_l)
            elif need_r > 0: needs[n] = ('right_wall', need_r)
    return before, placed, rel, findings, needs, sol, lay

for wl in (None, -1.083):
    t = time.time()
    before, placed, rel, findings, needs, sol, lay = plan(wl)
    ms = (time.time()-t)*1000
    allow = {(n, p) for n, (p, r) in rel.items() if p and r == 'inside'} | {('ledge', 'pillar')}
    def count(S_):
        return [p for p in pairs(S_, sol, allow=allow) if p[1] != 'floor']
    ib = {n: iou(decl(i), project_box(cam, before[n])) for i in d['items'] for n in [i['id']] if n in before}
    ia = {n: iou(decl(i), project_box(cam, placed[n])) for i in d['items'] for n in [i['id']] if n in placed}
    A = count(placed)
    print(f'--- left_wall={R["left_wall"]:.3f}  solve {ms:.0f} ms')
    print(f'pairs >5mm: before {len(count(before))}  after {len(A)}; mean IoU (8-corner projection) {sum(ib.values())/len(ib):.3f} -> {sum(ia.values())/len(ia):.3f}; below .55: {sum(v<.55 for v in ib.values())} -> {sum(v<.55 for v in ia.values())}')
    print('findings', len(findings)); [print('  ', k, v) for k, v in findings.items()]
    print('residual', [(a, b, round(p*100, 1)) for a, b, p in A])
    print('lost>0.15 IoU', {n: (round(ib[n], 2), round(ia[n], 2)) for n in ia if ib[n]-ia[n] > .15})
    print('wall needs (m)', {k: (v[0], round(v[1], 3)) for k, v in needs.items()}, 'shared', [(a, round(b, 3), c) for a, b, c in place.shared_cause(needs)])
    print('supports', {n: t for n, (p, t) in rel.items() if 'tread' in str(t) or 'shim' in str(t) or t in ALLOW_KIND or t == 'in_front'})
