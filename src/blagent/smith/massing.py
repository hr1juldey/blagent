"""Claims -> metres. A model (or the driver) only names PIXELS and RELATIONS; every number in metres is computed here.

A claim is one part. Base level: "on": "floor" or an id (stands on its top). Kinds:
  box    near [u,v] (nearest base corner); x and y (the extents along the grid): a pixel on that edge, metres,
         {"flush": id} (ends where that part ends) or {"meet": id} (runs until it touches it);
         top [u,v] above near, or h in metres; "footprint": id copies x/y; "like": id copies the size;
         "hangs": true puts the box's TOP on the support level instead of its base
  roof   on a box; ridge "x"|"y"; apex [u,v] and eave [u,v] of the nearer verge; far [u,v] (other ridge end) or
         {"meet": id}. The roof is centred on its wall, which is what turns two pixels into span, rise and place.
  stair  foot_a, foot_b [u,v] (the bottom edge); to: id (it climbs to that part's top); top [u,v] above foot_a's side
Every value a claim did not show is listed in part['assumed']."""
import numpy as np

AXES = 'xy'
SKEW = 0.15          # an edge pointed this far off its grid axis (tan) is rejected: it is a different edge
SLACK = 0.15         # m: a short edge may drift this much whatever its angle (pointing precision)


def _box(cam, c, done):
    lo, hi, assumed = {}, {}, []
    on = c.get('on', 'floor')
    z = 0.0 if on == 'floor' else done[on]['hi']['z']
    source = c.get('like') or c.get('footprint')
    like = done[source] if source else None
    h = c.get('h')
    if h is None and c.get('like'):
        h = like['hi']['z'] - like['lo']['z']
    near = None
    if 'near' in c:
        near = cam.on('z', z, c['near'])
    for i, a in enumerate(AXES):
        other = AXES[1 - i]
        if c.get('footprint'):
            lo[a], hi[a] = like['lo'][a], like['hi'][a]
            continue
        start, spec = float(near[i]), c.get(a)
        if spec is None and c.get('like'):
            end = start + (like['hi'][a] - like['lo'][a])
        elif isinstance(spec, (int, float)):
            end, _ = start + spec, assumed.append(a)
        elif isinstance(spec, dict) and 'flush' in spec:
            t = done[spec['flush']]
            end = max((t['lo'][a], t['hi'][a]), key=lambda v: abs(v - start))
            assumed.append(a)
        elif isinstance(spec, dict) and 'meet' in spec:
            t = done[spec['meet']]
            end = min((t['lo'][a], t['hi'][a]), key=lambda v: abs(v - start))
            assumed.append(a)
        elif spec is not None:
            p = cam.on('z', z, spec)
            run, drift = p[i] - near[i], p[1 - i] - near[1 - i]
            if abs(drift) > max(SKEW * abs(run), SLACK):
                raise ValueError(f'"{a}" of {c["id"]} is not along the grid\'s {a} axis: it drifts {drift:+.2f} m in '
                                 f'{other} over {run:+.2f} m. Point at the other end of the SAME edge.')
            end = float(p[i])
        else:
            raise ValueError(f'{c["id"]}: give "{a}" (a pixel, metres, flush or meet), "like" or "footprint"')
        lo[a], hi[a] = sorted((start, end))
    if 'top' in c:
        foot = near if near is not None else np.array([lo['x'], lo['y'], z])
        h = cam.height_over(foot, c['top']) - z
    elif h is None:
        h, _ = 0.0, assumed.append('h')            # a roof on it sets its height
    if h < 0:
        raise ValueError(f'{c["id"]}: "top" is below the base')
    lo['z'], hi['z'] = (z - h, z) if c.get('hangs') else (z, z + h)
    return dict(id=c['id'], asset=c.get('asset', 'mass'), lo=lo, hi=hi, assumed=assumed)


def _part(id_, asset, at, yaw=0, assumed=(), **params):
    return dict(id=id_, asset=asset, at=[float(v) for v in at], yaw=yaw, assumed=list(assumed),
                params={k: v if isinstance(v, int) else float(v) for k, v in params.items()})


def _roof(cam, c, done):
    wall = done[c['on']]
    i = AXES.index(c['ridge'])
    along, cross = AXES[i], AXES[1 - i]
    mid = (wall['lo'][cross] + wall['hi'][cross]) / 2
    apex = cam.on(cross, mid, c['apex'])
    a0 = float(apex[i])
    eave = cam.on(along, a0, c['eave'])
    half, rise = abs(float(eave[1 - i]) - mid), float(apex[2] - eave[2])
    if half <= 0 or rise <= 0:
        raise ValueError(f'{c["id"]}: the eave must be below the apex and to one side of it')
    far, assumed = c['far'], []
    if isinstance(far, dict):
        t = done[far['meet']]
        a1, _ = (t['lo'][along] + t['hi'][along]) / 2, assumed.append('far')
    else:
        a1 = float(cam.on(cross, mid, far)[i])
    z = float(eave[2])
    if 'h' in wall['assumed']:                      # the wall rises to the eaves
        wall['hi']['z'] = z
    yaw = 0 if along == 'x' else 90

    def at(a, height):
        return (a, mid, height) if along == 'x' else (mid, a, height)

    width = wall['hi'][cross] - wall['lo'][cross]
    end = min((wall['lo'][along], wall['hi'][along]), key=lambda v: abs(v - a0))     # the gable nearer the verge
    end += 0.1 if end < a1 else -0.1
    return [_part(c['id'], c.get('asset', 'roof_slab'), at((a0 + a1) / 2, z), yaw, assumed,
                  length=abs(a1 - a0), span=2 * half, rise=rise),
            _part(c['id'] + '_gable', 'gable', at(end, wall['hi']['z']), yaw, ['gable'],
                  length=0.2, span=width, rise=rise * min(1.0, width / (2 * half)))]


def _stair(cam, c, done):
    on = c.get('on', 'floor')
    z0 = 0.0 if on == 'floor' else done[on]['hi']['z']
    z1 = done[c['to']]['hi']['z']
    a, b = cam.on('z', z0, c['foot_a']), cam.on('z', z0, c['foot_b'])
    w = 0 if abs(b[0] - a[0]) > abs(b[1] - a[1]) else 1          # the axis the bottom edge runs along
    top = cam.on('z', z1, c['top'])
    r = 1 - w                                                    # the axis it climbs along
    run = float(top[r] - (a[r] + b[r]) / 2)
    centre = [0.0, 0.0, z0]
    centre[w], centre[r] = (a[w] + b[w]) / 2, (a[r] + b[r]) / 2 + run / 2
    yaw = (0 if run > 0 else 180) if r == 0 else (90 if run > 0 else -90)
    rise = z1 - z0
    return [_part(c['id'], 'stair', centre, yaw, run=abs(run), width=abs(b[w] - a[w]), rise=rise,
                  steps=max(2, int(c.get('steps', round(rise / 0.22)))))]


def solve(cam, claims):
    """claims in dependency order -> (parts for assemble.build, {claim id: message} for the ones refused)"""
    done, extra, refused = {}, [], {}
    for c in claims:
        try:
            kind = c.get('kind', 'box')
            if kind == 'box':
                done[c['id']] = _box(cam, c, done)
            elif kind == 'roof':
                extra += _roof(cam, c, done)
            elif kind == 'stair':
                extra += _stair(cam, c, done)
            else:
                raise ValueError(f'unknown kind {kind!r}: box, roof or stair')
        except KeyError as e:
            refused[c['id']] = f'{c["id"]} needs {e.args[0]!r}, which is missing or was itself refused'
        except (ValueError, np.linalg.LinAlgError) as e:
            refused[c['id']] = str(e)
    boxes = [_part(b['id'], b['asset'], ((b['lo']['x'] + b['hi']['x']) / 2, (b['lo']['y'] + b['hi']['y']) / 2, b['lo']['z']),
                   0, b['assumed'], w=b['hi']['x'] - b['lo']['x'], d=b['hi']['y'] - b['lo']['y'],
                   h=b['hi']['z'] - b['lo']['z']) for b in done.values()]
    return boxes + extra, refused


def shaky(cam, claims, parts, jitter=4.0, limit=0.4):
    """{part id: metres} for parts whose size or place moves more than `limit` when one pointed pixel moves `jitter`
    px: this view cannot see that dimension well, so it needs a second view or a relation instead of a pixel."""
    def numbers(p):
        return np.array(p['at'] + [p['params'][k] for k in sorted(p['params']) if k != 'steps'])
    base, worst = {p['id']: numbers(p) for p in parts}, {}
    for n, claim in enumerate(claims):
        for key, value in claim.items():
            if not (isinstance(value, list) and len(value) == 2):
                continue
            for dx, dy in ((jitter, 0), (-jitter, 0), (0, jitter), (0, -jitter)):
                moved = [dict(c) for c in claims]
                moved[n][key] = [value[0] + dx, value[1] + dy]
                for p in solve(cam, moved)[0]:
                    if p['id'] in base:
                        d = float(np.abs(numbers(p) - base[p['id']]).max())
                        if d > max(limit, worst.get(p['id'], 0.0)):
                            worst[p['id']] = round(d, 2)
    return worst
