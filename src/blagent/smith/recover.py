"""R5 (docs/design/RECOVERY_DESIGN_2026-12-26.md, Q4 The recovery system; Q6 task 5): the recovery executors wired into
__main__.run. A build's report (full_build, recover=True) and its spec become FIX CARDS, one per failure class, each with
its image (compare.annotate: the boxes and lines that matter drawn in magenta on the photo); the backend answers them
(the blind exam's Expert answers from examples/reference_answers.py), the replies are applied to the SPEC (never to the
scene: the scene is rebuilt from the spec), and the spec is REBUILT and gated again: at most ROUND_MAX rounds, a card is
never repeated on the same sig (the hash of its evidence), and every fix is recorded in report['fixes'] (card, kind,
reply, the edit, the penetrating pairs before and after) and appended to the ledger <project>/failures.jsonl.

The rebuild between rounds is the pure-Python REPLAY (F7: the geometry before any render): build.pregate (the side
walls, the features, the placement pass) and build.gate_rows_of on the builders' ANALYTIC boxes (place.solve(boxes=):
the same maths the builders record, R2), so a round costs the photo's junction sweep (about 2 s) and no Blender; the
Blender build with its render runs once more at the end (`full`, do_build's full_build), so the report, the render and
the compare are the fixed spec's. test_recovery checks the replay's pairs against that build's.

The cards, the first open class first (room, then geometry, then placement; the design's Policy):
  masonry   the detector's proposals (features.masonry): a back-wall item whose box lies inside an opening's frame and
            is long and thin (a ledge) or tall and thin (a post) -> {"type": "ledge"|"post", "wall", "box", "proud"?}
            or {"keep": true}; the feature joins spec['room']['features'], the item is built as part of the room.
  anchor    an item on a side wall whose POINTED depth lies behind the back wall (the exam's dark_cloth, 1.5 m behind
            it): 'ANCHOR: which wall does it hang on, and at which depth' -> {"on": wall, "depth": metres?}; unanswered
            (ask_human, three rejections, no backend) -> the DEFAULT: the nearest wall plane its box touches (the
            opening's jamb, a corner), it['anchor'] = dict(tag='ANCHORED_DEFAULT', conf=0.5), an ANCHORED finding.
  support   NO_SUPPORT (the jerrycan: its bottom row misses tread 2 by 9.5 px, limit 8): the support row found and the
            item's bottom row drawn -> {"box": [u0,v0,u1,v1]} with the bottom on the edge it touches.
  shim      SHIMMED and PENETRATES (the drum on its 10 cm shim against the post): both drawn -> the corrected item, or
            {"keep": true}.
  attached  Q1's degenerate pairs: a cloth against its solid, a tray on its table (within CONTACT) -> {"attached":
            [[item, solid], ...]}: that pair's bar becomes CONTACT (2 cm) in the solver and in the gate.
  room      the harness's own questions (an unclear wall: its predicted lines drawn in magenta; the alcove) ->
            {"<wall>": [u,v]} or {"features": [...]} / {"none": true}: the room card is updated and the question
            answered (steps.answered); unanswered, it stays queued for the human.
The bar is never loosened: what a fix cannot clear stays in the gate and is listed with its cause (test_recovery)."""
import hashlib, json, os, time
from blagent.smith import features, gates, place, steps
from blagent.smith.camera import Camera

ROUND_MAX = 3            # rounds of cards + rebuild per build
TRIES = 3                # rejections of one card before its default (or nothing) is applied
TOUCH_PX = 40            # px: a wall plane this close to the item's box is a candidate anchor
Y_NEAR = 1.2             # m: the predicted wall lines are drawn from here to the back wall (silhouette.Y_NEAR)


def sig_of(obj):
    """the sig of a card: the hash of its evidence (Q4: an action is never repeated on the same sig)"""
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:10]


def pairs(rows):
    """the distinct PENETRATES pairs of a gate's rows: {(item, against)}"""
    return {(r['item'], r['against']) for r in rows if r['code'] == 'PENETRATES'}


def replay(spec, photo, recover=True):
    """the pure-Python rebuild (F7): build.pregate (the walls, the features, the placement pass; spec['items'] get
    their it['place']) then the gate on the analytic boxes -> dict(cam, R, lay, feats, fq, questions, boxes, rows, pairs,
    gate_line, feature_line)"""
    from blagent.smith import build
    pre = build.pregate(spec, photo, recover)
    rows = build.gate_rows_of(spec, pre, (), None, recover)
    return dict(pre, rows=rows, pairs=pairs(rows), gate_line=gates.line(rows),
                feature_line=features.line(pre['feats'], pre['fq']))


# ---------------------------------------------------------------- the anchor rule
def pointed_boxes(cam, R, it):
    """the item's boxes as POINTED (no solver place): its builder on a recording Obj"""
    from blagent.smith import parts
    return place.build_boxes(parts.PARTS[it['kind']]['fn'], cam, {k: v for k, v in it.items() if k != 'place'},
                             {'room': R, 'depth': {}, 'steps': {}})


def behind_back(cam, R, it):
    """metres the item's pointed geometry reaches past the back wall's plane (0 when it stays before it, or its
    builder cannot run without its parent)"""
    try:
        bs = pointed_boxes(cam, R, it)
    except Exception:
        return 0.0
    return max(gates.union(bs)[4] - R['back'], 0.0) if bs else 0.0


def anchor_candidates(cam, R, feats, it, lay=None):
    """the wall planes the item's declared box touches, nearest first -> [(on, name, column, gap_px, why)]: the back
    wall's extent (gap 0 when the box lies on it), each back-wall opening's jambs (a plane at the opening's side, its
    column at the back plane) and the side walls at the back corners. `on` is the wall the item hangs on once anchored
    there: a jamb's plane IS the back wall's (the jamb's face is the wall's face)."""
    b = place.decl(it)
    if not b:
        return []
    ua, ub = features.wall_cols(cam, R, 'back_wall', lay)
    out = []
    if min(b[2], ub) - max(b[0], ua) > 0:
        out.append(('back_wall', 'the back wall', None, 0.0, f'columns {ua:.0f}..{ub:.0f}: the box lies on it'))
    for k, f in enumerate(feats or []):
        if not (isinstance(f, dict) and f.get('type') == 'opening' and f.get('wall', 'back_wall') == 'back_wall'):
            continue
        m = features.box_m(cam, R, 'back_wall', f['box'])
        for side, x in (('left', m[0]), ('right', m[2])):
            col = cam.vx + x * cam.f / R['back']
            gap = max(b[0] - col, col - b[2], 0.0)
            if gap <= TOUCH_PX and not b[0] <= col <= b[2]:
                out.append(('back_wall', f"opening {k}'s {side} jamb", col, gap,
                            f'plane x {x:+.2f} m, column {col:.0f}, {gap:.0f} px from the box'))
    for side, col in (('left_wall', ua), ('right_wall', ub)):
        gap = max(b[0] - col, col - b[2], 0.0)
        if gap <= TOUCH_PX:
            out.append((side, f'the {side.replace("_", " ")} at the back corner', col, gap,
                        f'column {col:.0f}, {gap:.0f} px from the box'))
    return sorted(out, key=lambda c: c[3])


def default_depth(R, on):
    """the depth a back-wall cloth is built at without a place (parts.cloth): the wall's plane minus 0.3 m; None for a
    side wall (its depth follows from its plane)"""
    return R['back'] - 0.3 if on == 'back_wall' else None


def _answered(p, q):
    same = lambda x: x['step'] == q['step'] and all(x.get(k) == v for k, v in dict(q, q=str(q['q'])[:300]).items())
    return any(same(x) for x in p.d.get('answered', []))


# ---------------------------------------------------------------- the cards
def cards(p, spec, st, photo):
    """one round's fix cards from a replay `st` (replay()), the first open class first. Each card: dict(step, text,
    image, sig, kind, items, names (what its pairs are read over), cls, code, row (the gate row it answers, or None),
    apply(reply) -> the edit (ValueError on a bad reply), default() -> the edit or None)."""
    cam, R, lay, feats, rows = st['cam'], st['R'], st['lay'], st['feats'], st['rows']
    by = {it['id']: it for it in spec['items']}
    from blagent.smith import compare, parts
    out = []

    def image(name, boxes=(), lines=(), crop=None):
        return compare.annotate(photo, os.path.join(p.root, f'fix_{name}.jpg'), boxes, lines, crop)

    def card(step, task, schema, img, hint, kind, items, names, sig, apply, default=None, cls='placement', code=None, row=None):
        c = steps.card(step, task, schema, img, hint)
        c.update(kind=kind, items=items, names=names, sig=sig, apply=apply, default=default, cls=cls,
                 code=code or kind.upper(), row=row)
        return c

    # room: the harness's own questions (an unclear wall, the alcove), the backend before the human
    back_row = cam.vy + cam.z * cam.f / R['back']
    for q in list(st['questions']) + ([st['fq']] if st['fq'] else []):
        if _answered(p, q):
            continue
        name = q.get('wall') or q.get('feature')
        if q.get('wall'):
            v = st['V'][name]
            lines = []
            for l in v['lines']:
                if l.get('kept'):
                    a, b = (cam.pixel((l['x'], y_, l['z'])) for y_ in (Y_NEAR, R['back']))
                    lines.append(([a[0], a[1], b[0], b[1]], f"{'ceiling' if l['z'] else 'floor'} line {l['x']:+.2f} m"))
            pt = spec['room'].get(name)
            boxes = [([pt[0] - 6, pt[1] - 6, pt[0] + 6, pt[1] + 6], f'room card: {name} at {pt}')] if pt else []
            task = (f'{q["q"]} The lines the photo shows for this wall are drawn in magenta (their x in metres at '
                    'the back wall); the room card\'s point is the small box.')

            def apply(a, q=q, name=name, cam=cam, spec=spec):
                pt = steps.vec(a.get(name), 2, name)
                if pt[1] <= cam.vy + 5:
                    raise ValueError(f'{name} point must be on the floor (row > {cam.vy:.0f})')
                other = spec['room'].get('right_wall' if name == 'left_wall' else 'left_wall')
                if other and ((name == 'left_wall' and pt[0] >= other[0]) or (name == 'right_wall' and pt[0] <= other[0])):
                    raise ValueError('left_wall must be left of right_wall')
                spec['room'][name] = [pt[0], pt[1]]
                steps.answered(p, q)
                return dict(room={name: [pt[0], pt[1]]})
            out.append(card(f'fix:room:{name}', task, '{"%s": [u,v]}' % name, image(f'room_{name}', boxes, lines, [0, 0, cam.w, cam.h]),
                            steps.HINTS['WALL_UNCLEAR'], 'room', [], [name], sig_of(dict(kind='room', q=q)), apply,
                            cls='room', code='WALL_UNCLEAR'))
        else:                                        # the alcove question (features.derive)
            ua, ub = features.wall_cols(cam, R, 'back_wall', lay)
            task = (f'{q["q"]} The back wall\'s extent at its plane is columns {ua:.0f}..{ub:.0f}, its floor row '
                    f'{back_row:.0f}.')

            def apply(a, q=q, cam=cam, R=R, lay=lay, spec=spec):
                if a.get('none'):
                    steps.answered(p, q)
                    return dict(answered='none')
                fs = a.get('features')
                if not isinstance(fs, list) or not fs:
                    raise ValueError('reply {"features": [...]} or {"none": true}')
                rules = [r for r in features.validate(cam, R, list(feats) + list(fs), (), lay, defer=True)
                         if r.get('feature') is not None and r['feature'] >= len(feats)]
                if rules:
                    raise ValueError(rules[0]['msg'])
                spec['room'].setdefault('features', []).extend(fs)
                steps.answered(p, q)
                return dict(features=fs)
            out.append(card(f'fix:room:{name}', task, '{"features": [{"type":"opening","wall":"back_wall","box":[u0,v0,u1,v1]}]} or {"none": true}',
                            image(f'room_{name}', [([ua, 105, ub, back_row], 'the back wall')]), steps.HINTS['ALCOVE_UNCLEAR'],
                            'room', [], ['back_wall'], sig_of(dict(kind='room', q=q)), apply, cls='room', code='ALCOVE_UNCLEAR'))

    # geometry: the masonry proposals (a ledge / post the inventory listed as a loose item)
    for m in features.masonry(cam, R, feats, spec['items'], lay):
        it, k = by[m['item']], m['opening']
        o = feats[k]['box']
        task = (f'{it["id"]} (a {it["kind"]}) on the {m["wall"]}, box {m["box"]}: {m["why"]}. Is it built into the '
                'wall (a ledge cast into the jambs, a post), not a loose item? Reply its feature, or {"keep": true} '
                'if it stands free.')
        img = image(f'masonry_{it["id"]}', [(o, f'opening {k}'), (m['box'], it['id'])])

        def apply(a, m=m, cam=cam, R=R, lay=lay, spec=spec):
            if a.get('keep'):
                return dict(kept=True)
            t = a.get('type')
            if t not in features.MASONRY:
                raise ValueError(f'"type" must be one of {features.MASONRY}, or reply {{"keep": true}}')
            f = dict(type=t, wall=a.get('wall', m['wall']), box=list(steps.vec(a.get('box'), 4, 'box')))
            if 'proud' in a:
                f['proud'] = a['proud']
            rules = [r for r in features.validate(cam, R, list(feats) + [f], (), lay, defer=True) if r.get('feature') == len(feats)]
            if rules:
                raise ValueError(rules[0]['msg'])
            spec['room'].setdefault('features', []).append(f)
            return dict(feature=f)
        row = next((r for r in rows if r['item'] == it['id']), None)
        out.append(card(f'fix:masonry:{it["id"]}', task,
                        '{"type": "ledge"|"post", "wall": "back_wall", "box": [u0,v0,u1,v1], "proud": metres before the wall\'s face (optional)}',
                        img, 'A ledge or post cast into the wall is part of the room: its back may sit inside the jambs and the wall.',
                        'masonry', [it['id']], [it['id']], sig_of(dict(kind='masonry', **{k_: m[k_] for k_ in ('type', 'item', 'box')})),
                        apply, cls='geometry', code='MASONRY', row=row))

    # placement: the re-anchor rule (an item on a side wall whose pointed depth lies behind the back wall)
    for it in spec['items']:
        if it.get('on') not in ('left_wall', 'right_wall') or it['kind'] not in parts.PARTS or it.get('anchor'):
            continue
        if 'place' in it:                             # the solver placed it on its wall: only an UNPLACED side-wall item
            continue                                  # (NO_FIT) can have its pointed depth behind the back wall
        behind = behind_back(cam, R, it)
        if behind <= gates.SKIN:
            continue
        cands = anchor_candidates(cam, R, feats, it, lay)
        if not cands:
            continue
        b = place.decl(it)
        ua, ub = features.wall_cols(cam, R, 'back_wall', lay)
        far_row = cam.vy + cam.z * cam.f / max(gates.union(pointed_boxes(cam, R, it))[4], 1e-3)
        lines = [([c[2], 0, c[2], cam.h], c[1]) for c in cands if c[2] is not None]
        lines += [([0, far_row, cam.w, far_row], f'its pointed depth: floor row {far_row:.0f} (the back wall\'s floor row is {back_row:.0f})'),
                  ([ua, back_row, ub, back_row], 'the back wall meets the floor')]
        cand_txt = '; '.join(f'{c[1]} ({c[4]})' for c in cands)

        def apply(a, it=it, cands=cands, cam=cam, R=R):
            if 'on' in a:
                on = a['on']
                if on not in features.WALLS:
                    raise ValueError(f'"on" must be one of {features.WALLS}')
                tag, conf = 'ANCHORED', 1.0
            else:
                on, tag, conf = cands[0][0], 'ANCHORED_DEFAULT', 0.5
            it['on'] = on
            it['anchor'] = dict(on=on, tag=tag, conf=conf, against=on, candidates=[c[1] for c in cands])
            if 'depth' in a:
                d0 = default_depth(R, on)
                if d0 is None:
                    raise ValueError('a side wall\'s depth follows from its plane; give no "depth"')
                if not (steps.num(a['depth']) and 0.3 < a['depth'] < R['back']):
                    raise ValueError(f'"depth" must be metres from the camera, before the back wall ({R["back"]:.2f})')
                it['nudge'] = round(float(a['depth']) - d0, 4)
            return dict(on=on, depth=a.get('depth'), tag=tag)
        row = next((r for r in rows if r['item'] == it['id'] and r['code'] in ('PENETRATES', 'NO_FIT', 'OUTSIDE_ROOM')), None)
        task = (f'ANCHOR: {it["id"]} (a {it["kind"]}) is on the {it.get("on")} but its pointed depth puts it '
                f'{behind:.2f} m behind the back wall (box {b}). Candidates: {cand_txt}. Which wall does it hang on, '
                'and at which depth (metres from the camera, optional)?')
        out.append(card(f'fix:anchor:{it["id"]}', task, '{"on": "back_wall"|"left_wall"|"right_wall", "depth": metres (optional)}',
                        image(f'anchor_{it["id"]}', [(b, it['id'])], lines, [0, 0, cam.w, cam.h]),
                        'A cloth cannot hang beyond the wall the room ends at: name the wall it really hangs on.', 'anchor',
                        [it['id']], [it['id']],
                        sig_of(dict(kind='anchor', item=it['id'], box=b, behind=round(behind, 3), cands=[c[1] for c in cands])),
                        apply, default=lambda apply=apply: apply({}), cls='placement', code='ANCHOR', row=row))

    # placement: NO_SUPPORT (the bottom row misses the nearest support)
    for r in rows:
        if r['code'] != 'NO_SUPPORT' or r['item'] not in by:
            continue
        it = by[r['item']]
        ev = r['evidence']
        if 'depth' not in ev or 'nearest' not in ev or not (lay or ev['nearest'] == 'floor'):
            continue
        z = 0.0 if ev['nearest'] == 'floor' else int(ev['nearest'].split()[1]) * lay['h']
        srow = ev.get('row_support') or cam.vy + (cam.z - z) * cam.f / ev['depth']
        frow = ev.get('row_front') or cam.vy + (cam.z - z) * cam.f / ev['depth']
        b = place.decl(it)
        lines = [([b[0] - 60, ev['row'], b[2] + 60, ev['row']], f'bottom row {ev["row"]:.0f}'),
                 ([b[0] - 60, srow, b[2] + 60, srow], f'support row found: {ev["nearest"]} row {srow:.0f}'),
                 ([b[0] - 60, frow, b[2] + 60, frow], f"the tread's front edge: row {frow:.0f}")]

        def apply(a, it=it, p=p):
            if 'on' in a and a['on'] not in ['floor', 'left_wall', 'right_wall', 'back_wall'] + [i['id'] for i in p.spec['items']]:
                raise ValueError(f'"on": {a["on"]!r} is not a known anchor')
            box = list(steps.vec(a.get('box'), 4, 'box'))
            it2 = dict(it, box=box, **({'on': a['on']} if 'on' in a else {}))
            steps.check_item(p, it2, it['kind'])
            it['box'] = box
            it.pop('place', None)
            if 'on' in a:
                it['on'] = a['on']
            return dict(box=box, on=a.get('on'))
        task = (f'{it["id"]}: its bottom row {ev["row"]:.0f} misses {ev["nearest"]}\'s surface (support row {srow:.0f} at '
                f'depth {ev.get("depth_support", ev["depth"]):.2f} m; the tread\'s front edge is row {frow:.0f}) by '
                f'{ev["err_px"]:.1f} px; the limit is {ev["limit_px"]} px. '
                'Put the box bottom exactly on the edge it touches: reply its box with the bottom edge on support row '
                f'{srow:.0f}, or on the row of the surface it really stands on (then set "on" to it).')
        out.append(card(f'fix:NO_SUPPORT:{it["id"]}', task, '{"box": [u0,v0,u1,v1], "on": optional}',
                        image(f'support_{it["id"]}', [(b, it['id'])], lines), steps.HINTS['NO_SUPPORT'], 'support',
                        [it['id']], [it['id']], r['sig'], apply, cls='placement', code='NO_SUPPORT', row=r))

    # placement: SHIMMED and PENETRATES (an item on its shim meets something)
    shim = {r['item'] for r in rows if r['code'] == 'SHIMMED'}
    done = set()
    mas = features.masonry_boxes(cam, R, feats, lay)
    for r in rows:
        if r['code'] != 'PENETRATES' or r['item'] not in shim or r['item'] not in by or r['item'] in done:
            continue
        it, against = by[r['item']], r['against']
        done.add(it['id'])
        b = place.decl(it)
        boxes = [(b, it['id'])] if b else []
        if against in by and place.decl(by[against]):
            boxes.append((place.decl(by[against]), against))
        elif against in mas:
            f = next(f for f in feats if f.get('item') == against)
            boxes.append((f['box'], f'{against} (a {f["type"]} cast into the wall)'))
        z = next((x['value'] for x in rows if x['code'] == 'SHIMMED' and x['item'] == it['id']), 0.0)

        def apply(a, it=it, p=p):
            if a.get('keep'):
                return dict(kept=True)
            if not any(k in a for k in ('box', 'on', 'nudge', 'bottom', 'top_left', 'top_right', 'points')):
                raise ValueError('reply the corrected item (its fields) or {"keep": true}')
            it2 = dict(it, **{k: v for k, v in a.items() if k not in ('id', 'kind')})
            steps.check_item(p, it2, it['kind'])
            it.update(it2)
            it.pop('place', None)
            return dict({k: v for k, v in a.items() if k not in ('id', 'kind')})
        task = (f'{it["id"]} stands {z * 100:.0f} cm above the floor on nothing named (a brick? a step?) and meets '
                f'{against} by {r["value"] * 100:.1f} cm. Reply the item with its bottom edge where it touches what it '
                'stands on (or "on": that thing), or {"keep": true} if it stands that way.')
        out.append(card(f'fix:shim:{it["id"]}', task, 'the same object with corrected values, or {"keep": true}',
                        image(f'shim_{it["id"]}', boxes), steps.HINTS['SHIMMED'], 'shim', [it['id']], [it['id'], against],
                        sig_of(dict(kind='shim', item=it['id'], against=against,
                                    rows=sorted(x['sig'] for x in rows if x['item'] == it['id']))), apply,
                        cls='placement', code='SHIMMED', row=r))

    # placement: Q1's degenerate pairs (a cloth against its solid, a tray on its table)
    deg = []
    for r in rows:
        a, b_ = by.get(r['item']), by.get(r['against'])
        if r['code'] != 'PENETRATES' or not a or not b_ or r['value'] > gates.CONTACT:
            continue
        if a['kind'] == 'cloth' or (a['kind'] == 'slab' and a.get('on') == r['against']) or \
                (a['kind'] == 'rod' and b_['kind'] in ('block', 'panel', 'bucket', 'barrel')):   # a pipe into its box
            deg.append((r['item'], r['against'], r['value']))
    if deg:
        boxes = [x for x in ((place.decl(by[i]), i) for i, _, _ in deg) if x[0]] + \
                [x for x in ((place.decl(by[s]), s) for _, s, _ in deg) if x[0]]

        def apply(a, deg=deg, by=by):
            got = a.get('attached')
            if a.get('keep') or a.get('none'):
                return dict(kept=True)
            if not (isinstance(got, list) and got and all(isinstance(x, list) and len(x) == 2 for x in got)):
                raise ValueError('reply {"attached": [[item, solid], ...]} or {"keep": true}')
            for i, s in got:
                if [i, s] not in [[i2, s2] for i2, s2, _ in deg]:
                    raise ValueError(f'[{i!r}, {s!r}] is not one of the pairs on this card')
                prev = by[i].get('attached')                 # one target stays a string (R5); several become a list (26 Dec
                tgts = ([prev] if isinstance(prev, str) else list(prev or []))   # 2026: a cloth touches both its line and
                if s not in tgts:                             # what hangs under it; the second pair used to overwrite the first)
                    tgts.append(s)
                by[i]['attached'] = tgts[0] if len(tgts) == 1 else tgts
                by[i].pop('place', None)
            return dict(attached=got)
        task = ('These touch by under 2 cm: a cloth may hang against what it hangs on, a tray may sit on its table, a '
                f'pipe may enter its box (pairs {json.dumps([[i, s] for i, s, _ in deg])}). Reply '
                '{"attached": [[item, solid], ...]} for the ones that really touch, or {"keep": true} to leave them '
                'as penetrations.')
        out.append(card('fix:attached', task, '{"attached": [[item, solid], ...]} or {"keep": true}', image('attached', boxes),
                        'A cloth touching what it hangs on is attached, not penetrating.', 'attached',
                        sorted({i for i, s, _ in deg}), sorted({i for i, s, _ in deg}),   # its pairs: the touching items'
                        sig_of(dict(kind='attached', pairs=sorted([i, s, round(v, 4)] for i, s, v in deg))), apply,
                        cls='placement', code='ATTACHED', row=next(r for r in rows if (r['item'], r['against']) == deg[0][:2])))
    return out


# ---------------------------------------------------------------- the loop
def answer(c, model, tries=TRIES):
    """one card through the backend: the reply applied (c['apply'] raises ValueError on a bad one, retried with the
    reason); after `tries` rejections, an ask_human, or no backend, the card's default is applied -> (reply, edit)"""
    err = None
    for _ in range(tries if model else 0):
        try:
            a = model(c, err)
            if not isinstance(a, dict):
                raise ValueError('reply must be a JSON object')
            if 'ask_human' in a:
                break
            return a, c['apply'](a)
        except (ValueError, KeyError, TypeError) as e:
            err = f'missing field {e}' if isinstance(e, KeyError) else str(e) or type(e).__name__
    return None, (c['default']() if c['default'] else dict(default=None))


def run(p, rep, model, full, round_max=ROUND_MAX):
    """the recovery on a built project: `rep` the first build's report (full_build, recover=True), `model` card -> reply
    (None: no backend, every card takes its default), `full()` the Blender build of the current spec (full_build).
    Rounds of (the cards of a replay, the replies applied to the spec, a replay again), at most round_max, each card once
    per sig; then `full()` once more (when any fix was applied) so the report is the fixed spec's. -> the report with
    'fixes' (card, kind, reply, edit, before and after pairs, outcome), 'rebuilds' and 'replay_pairs' (the final spec's
    gate on the analytic boxes, for the record), the questions the backend answered left out, and one ledger row per fix
    appended to <project>/failures.jsonl."""
    spec, photo = p.spec, p.d['photo']
    sha = hashlib.sha256(open(photo, 'rb').read()).hexdigest()[:16]
    st = replay(spec, photo)
    fixes, tried, n = [], set(), 0
    for rnd in range(1, round_max + 1):
        cs = [c for c in cards(p, spec, st, photo) if c['sig'] not in tried]
        if not cs:
            break
        n += 1
        before = st['pairs']
        for c in cs:
            tried.add(c['sig'])
            t = time.time()
            a, edit = answer(c, model)
            fixes.append(dict(round=rnd, card=c['step'], kind=c['kind'], items=c['items'], names=c['names'], sig=c['sig'],
                              cls=c['cls'], code=c['code'], reply=a, edit=edit, image=c['image'],
                              seconds=round(time.time() - t, 2),
                              before=sorted(x for x in before if x[0] in c['names'] or x[1] in c['names'])))
        st = replay(spec, photo)                     # the rebuild (F7: the gate before any render)
        for fx in fixes:
            if fx['round'] == rnd:
                fx['after'] = sorted(x for x in st['pairs'] if x[0] in fx['names'] or x[1] in fx['names'])
                fx['outcome'] = 'fixed' if not fx['after'] else 'still'
    final = full() if fixes else rep
    if fixes:
        st = replay(spec, photo)                     # the final spec's gate on the analytic boxes, for the record
        final.update(fixes=fixes, rebuilds=n, replay_pairs=sorted(st['pairs']),
                     questions=[q for q in final.get('questions') or [] if not _answered(p, q)],
                     feature_questions=[q for q in final.get('feature_questions') or [] if not _answered(p, q)])
        with open(os.path.join(p.root, 'failures.jsonl'), 'a') as fh:   # the ledger (Q4): one row per fix
            for fx in fixes:
                fh.write(json.dumps(dict(run=time.strftime('%Y-%m-%dT%H:%M:%S'), photo_sha=sha, round=fx['round'],
                                         action=fx['kind'], card=fx['card'], sig=fx['sig'], items=fx['items'],
                                         cls=fx['cls'], code=fx['code'], reply=fx['reply'], edit=fx['edit'],
                                         seconds=fx['seconds'], outcome=fx['outcome'], before=fx['before'],
                                         after=fx['after'])) + '\n')
        json.dump(final, open(os.path.join(p.root, 'report.json'), 'w'), indent=1)
    return final


def line(fixes):
    """one line for do_build: the fixes of a build, their kinds and outcomes"""
    if not fixes:
        return 'fixes: none'
    return (f'fixes: {len(fixes)} in {max(f["round"] for f in fixes)} round(s): ' +
            ', '.join(f'{f["card"]} {f["outcome"]}' for f in fixes))
