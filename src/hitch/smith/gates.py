"""R1 (docs/design/RECOVERY_DESIGN_2026-12-26.md, Q4 Types + Ledger and Q6 task 1): the failure type, the ledger row and
honest, REPORT-ONLY geometry gates, run on the built scene BEFORE any render (F7: a retry costs a full build, 116.7 s;
these read in well under a second). Nothing here edits the scene or the spec: the rows go to report.json['gates'] and
to do_build's print; the recovery loop (R5) turns them into actions and appends Failure.row() to <project>/failures.jsonl.

Codes (class 'placement'; a room failure comes with the wall lines, R3). Values are metres; the bar is SKIN (5 mm).
  PENETRATES    the item's box enters a wall HALF-SPACE (F5: a box wholly behind a wall collides too; value = metres
                beyond the wall's plane), a stair PRISM (F4: one per step from the room spec, never the stairs'
                0.45 x 3.3 x 1.8 m AABB; value = the box overlap) or another item (value = the box overlap).
  OUTSIDE_ROOM  the item's box is wholly outside the room's interior (floor to ceiling, front wall to the back wall
                and, behind the flight, the recess); value = metres to the nearest interior.
  FLOATING      the item's bottom is above the top of what it rests on (the floor, its tread, the item it is on) by
                more than SKIN, with nothing under it (a solver's shim, R2's item['place']['z'], counts as support).

Box source: written for primitive boxes, one per Obj.box/cone/tube/blob/add (R2's builder diff: pass `boxes=`,
source 'prim'). Today's builders record none, so run() falls back to each object's EVALUATED MESH world box and
says so in every row (`source` 'mesh', with the detector's confidence MESH_CONF). The walls and the treads always
come from the spec through build.room_dims and parts.stairs_layout, the arithmetic build_room and the part build
from. The stairs is a SOLID, never a subject: build_room splits the back wall on the same layout (E2).
"""
import hashlib, json
from collections import Counter
from dataclasses import asdict, dataclass, field

SKIN = 0.005             # m: how far a box may enter a solid before the gate reads it = the bar
WALL_OFF_MAX = 0.10       # m: a wall item may stand this far off its wall (a hanger, a bracket, a cloth's 1..3 cm, a
#                        #    rod's radius) before the gate reads FLOATING against the wall (R6)
CONTACT = 0.02           # m: a DECLARED attachment (item['attached'], the fix card's reply, R5) may touch its solid this
CLOTH_DEPTH = 0.04       # m: two cloths hanging against the same wall layer into each other by a cloth's own depth
                         # (parts.cloth Depth 0.035): layered fabric, not a penetration
#                        #    far: a cloth against what it hangs on, a tray on its table (Q1's degenerate pairs)
FAR = 99.0               # m: how far a wall half-space reaches outward, so a box WHOLLY behind a wall collides too (F5)
CLASSES = ('room', 'placement', 'geometry', 'material')
CODES = ('PENETRATES', 'OUTSIDE_ROOM', 'FLOATING')
WALL_NAMES = ('floor', 'ceiling', 'left_wall', 'right_wall', 'back_wall', 'front_wall', 'recess_wall', 'stair_end_wall')


def is_wall(name):
    """a solid of the ROOM (a half-space wall, the recess walls behind the shallow openings: alcove_back, alcove_back_k)"""
    return name in WALL_NAMES or (isinstance(name, str) and name.startswith('alcove_back'))
MESH_CONF = dict(half=1.0, prism=0.9, item=0.8)   # the detector's confidence on evaluated-mesh boxes: a plane is exact,
#                                                 the prism is the spec's slab against a mesh box, two AABBs may only
#                                                 nearly touch; with primitive boxes every reading is 1.0


@dataclass
class Failure:
    cls: str                 # room | placement | geometry | material
    item: str                # item id (a surface name for class room)
    code: str
    value: float             # the gate's number, metres
    bar: float = SKIN        # what it had to reach (a finding needs value > bar)
    conf: float = 1.0        # how sure the DETECTOR is (0..1), not the model; under 0.5 the policy only asks a human
    evidence: dict = field(default_factory=dict)   # the gate's inputs; their hash is the sig

    def __post_init__(s):
        if s.cls not in CLASSES:
            raise ValueError(f'cls {s.cls!r} is not one of {CLASSES}')

    def key(s):
        return f'{s.cls}:{s.item}:{s.code}'

    def sig(s):
        """same evidence -> same sig: an action is never repeated on an unchanged input (the ledger's rule)"""
        return hashlib.sha1(json.dumps(s.evidence, sort_keys=True).encode()).hexdigest()[:10]

    def excess(s):
        return abs(s.value - s.bar) / max(abs(s.bar), 1e-9)

    def row(s, **more):
        """the ledger row (Q4 'Ledger'): the failure without its evidence, plus its sig and target; `more` adds run,
        photo_sha, round, action, tokens, seconds, outcome, after"""
        d = asdict(s)
        d.pop('evidence')
        return dict(d, sig=s.sig(), against=s.evidence.get('against'), source=s.evidence.get('source'), **more)

    def report(s):
        """the report.json row: row() plus the evidence (boxes in metres, rounded to 0.1 mm)"""
        return dict(s.row(), evidence=s.evidence)


# ---------------------------------------------------------------- boxes
def r4(xs):
    return [round(float(x), 4) for x in xs]


def union(boxes):
    return [min(b[i] for b in boxes) for i in range(3)] + [max(b[i + 3] for b in boxes) for i in range(3)]


def overlap(a, b):
    """min-axis overlap of two boxes (their penetration depth); <= 0 when apart"""
    return min(min(a[3 + i], b[3 + i]) - max(a[i], b[i]) for i in range(3))


def pen(A, B, OA=None, OB=None):
    """deepest overlap of a box of A with a box of B -> (depth, i, j); (-1, 0, 0) when apart. OA / OB: {index: (loc, size,
    rot)} of the ORIENTED boxes behind A's / B's AABB hulls (a leaning primitive, R6): such a pair is read as oriented
    boxes (evidence.obb_overlap, the separating axis test), never through its hull"""
    from hitch.smith.evidence import obb_overlap
    best = (-1.0, 0, 0)
    for i, a in enumerate(A):
        for j, b in enumerate(B):
            oa, ob = (OA or {}).get(i), (OB or {}).get(j)
            d = obb_overlap(oa or a, ob or b) if (oa or ob) else overlap(a, b)
            if d > best[0]:
                best = (d, i, j)
    return best


def touches(it, other):
    """whether `it` declares `other` as something it may touch within CONTACT: "attached" is one item id or, since 26
    Dec 2026, a list of them (a cloth hangs from its line and dips into what stands under it)"""
    a = it.get('attached')
    return a == other or (isinstance(a, (list, tuple, set)) and other in a)


def _beyond(box, e, a, plane, sign):
    for i in range(3):
        if i != a and min(box[i + 3], e[i + 3]) - max(box[i], e[i]) <= SKIN:
            return 0.0
    return max(0.0, plane - box[a] if sign > 0 else box[a + 3] - plane)


def beyond(box, s):
    """metres a box reaches past a wall HALF-SPACE's plane (0 when it stays inside), read only when the box also
    overlaps the wall's extent on the other two axes by more than SKIN (a box right of the stair split is not in
    the back wall). A cut wall (features.py, R4) has several extents (its jambs, lintel and sill): the deepest
    reading over them; a box inside an opening overlaps none and reads 0."""
    e = s.get('boxes', [s['box']])
    return max(_beyond(box, x, s['axis'], s['plane'], s['sign']) for x in e)


def outside_by(box, rooms):
    """how far `box` is from the room's interior: 0 when any part of it is inside, else the smallest move (along one
    axis) that makes it touch the interior"""
    return min(max(max(r[i] - box[i + 3], box[i] - r[i + 3], 0.0) for i in range(3)) for r in rooms)


def mesh_boxes(items):
    """each item's EVALUATED MESH world box, one per object (GN geometry lives in the node group until the depsgraph
    runs: ob.dimensions reads 0, PITFALLS R1). The stairs is left out: its geometry is its prisms."""
    import bpy
    import numpy as np
    dg, out = bpy.context.evaluated_depsgraph_get(), {}
    for it in items:
        if it['kind'] == 'stairs':
            continue
        ob = bpy.data.objects.get(it['id'])
        if not ob or ob.type != 'MESH':
            continue
        e = ob.evaluated_get(dg)
        me = e.to_mesh()
        if len(me.vertices):
            a = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', a)
            a = a.reshape(-1, 3)
            m = np.array([list(row) for row in ob.matrix_world])
            w = a @ m[:3, :3].T + m[:3, 3]
            out[it['id']] = [[float(w[:, i].min()) for i in range(3)] + [float(w[:, i].max()) for i in range(3)]]
        e.to_mesh_clear()
    return out


# ---------------------------------------------------------------- the room as the gate reads it
def solids(R, lay=None, stairs_id=None, feats=None, cam=None, masonry=True):
    """the room's solids from room_dims and the stairs layout alone (never the walls' meshes). The side walls, the
    floor and the ceiling are HALF-SPACES (F5); the back wall is a half-space in y over the x range it occupies
    (left of the stair split; behind the flight the recess wall stands RECESS_GAP past its reach; a flight that ends
    before `back` keeps the port's stair_end_wall); the stairs is ONE PRISM PER STEP (F4) from parts.stairs_layout.
    With the room's FEATURES (features.py, R4; `feats`, or derived from the layout when only `cam` is given) the
    walls are CUT: each wall's extents are its pieces around its openings (a box inside an opening overlaps none),
    and a shallow opening gets its recess's back wall (a half-space 'alcove_back' at back + depth; the jambs, lintel
    and sill are its other sides, running back from the plane). A ledge / post feature (R5) is a PRISM (its box:
    proud before the wall, its back inside it), named by the item it is; `masonry=False` leaves them out (the
    placement solver's world: their proud depth is a reading, so the solver places against the walls and the GATE
    reports what meets the masonry, recover.py asks).
    -> {name: dict(kind='half', box=extent (FAR outward), boxes=[extents], axis, plane, sign) | dict(kind='prism', boxes, labels)}
    sign +1: the room lies at larger coordinates on `axis` (the floor, the left wall)."""
    from hitch.smith.build import FRONT, RECESS_GAP
    from hitch.smith import features
    xl, xr, back, top = R['left_wall'], R['right_wall'], R['back'], R.get('ceiling', 3.2)
    recess = bool(lay) and lay['reach'] > back
    far = lay['reach'] + RECESS_GAP if recess else back
    split = lay['split'] if recess else (lay['x0'] if lay else xr)
    y0 = FRONT - 0.12                                  # the side walls run from the front wall's far side to the back one
    C = features.cut(cam, R, feats, lay) if (feats is not None and cam is not None) else None
    S = {'left_wall': dict(kind='half', box=[-FAR, y0, 0.0, xl, far, top], axis=0, plane=xl, sign=1),
         'right_wall': dict(kind='half', box=[xr, y0, 0.0, FAR, far, top], axis=0, plane=xr, sign=-1),
         'floor': dict(kind='half', box=[xl, FRONT, -FAR, xr, far, 0.0], axis=2, plane=0.0, sign=1),
         'back_wall': dict(kind='half', box=[xl - 0.01, back, 0.0, split + 0.01, FAR, top], axis=1, plane=back, sign=-1)}
    if C:
        for wall in ('left_wall', 'right_wall', 'back_wall'):
            ex = []
            for a0, z0, a1, z1 in C[wall]['pieces']:
                if wall == 'back_wall':                # a is x: the piece's y runs from the plane outward (FAR)
                    ex.append([a0 - (0.01 if abs(a0 - xl) < 1e-6 else 0.0), back, z0,
                               a1 + (0.01 if abs(a1 - split) < 1e-6 else 0.0), FAR, z1])
                else:                                  # a is the depth y; the piece's x runs from the plane outward
                    lo_, hi_ = (-FAR, xl) if wall == 'left_wall' else (xr, FAR)
                    ex.append([lo_, a0 - (0.12 if abs(a0 - FRONT) < 1e-6 else 0.0), z0, hi_, a1, z1])
                    if recess and abs(a1 - back) < 1e-6:   # the side walls run on to the recess wall behind the back plane
                        ex.append([lo_, back, 0.0, hi_, far, top])
            if ex:
                S[wall] = dict(S[wall], box=ex[0], boxes=ex)
    if 'ceiling' in R:                                # open sky (the room card's 'none') has no ceiling to pierce
        S['ceiling'] = dict(kind='half', box=[xl, y0, top, xr, far, FAR], axis=2, plane=top, sign=-1)
    if recess:
        S['recess_wall'] = dict(kind='half', box=[xl - 0.16, far, 0.0, xr + 0.16, FAR, top], axis=1, plane=far, sign=-1)
    elif split < xr:
        S['stair_end_wall'] = dict(kind='prism', boxes=[[split, back + 1.10, 0.0, xr, back + 1.20, top]],
                                   labels=['stair_end_wall'])
    if C:
        for k, (x0, z0, x1, z1, d) in enumerate(C['back_wall']['openings']):
            if d:                                   # each recess's back wall: a half-space (the jambs, lintel and sill
                S[f'alcove_back_{k}'] = dict(kind='half', box=[x0, back + d, z0, x1, FAR, z1], axis=1, plane=back + d, sign=-1)
                S.setdefault('alcove_back', S[f'alcove_back_{k}'])   # are its other sides; the first keeps the old name
        if masonry:                                # R5: a ledge / post cast into the wall is a solid of the room
            for name, b in features.masonry_boxes(cam, R, feats, lay).items():
                S[name] = dict(kind='prism', boxes=[b], labels=[name])
    if lay:
        boxes, labels = [], []
        for k in range(1, lay['n'] + 1):
            x0 = lay['x0'] + (lay['xt'] - lay['x0']) * (k - 1) / max(lay['n'] - 1, 1)
            y0k = lay['d'] + (k - 1) * lay['tread']
            boxes.append([x0, y0k, 0.0, lay['x1'], y0k + lay['tread'] + (lay['landing'] if k == lay['n'] else 0.0),
                          k * lay['h']])
            labels.append(f'{stairs_id}:tread {k}')
        S[stairs_id] = dict(kind='prism', boxes=boxes, labels=labels)
    return S


def interior(R, lay=None, feats=None, cam=None):
    """the room's interior as boxes: the main volume, plus (with the stair recess) the volume behind the back wall's
    plane right of the split, plus (with a shallow opening, R4) its recess"""
    from hitch.smith.build import FRONT, RECESS_GAP
    from hitch.smith import features
    out = [[R['left_wall'], FRONT, 0.0, R['right_wall'], R['back'], R.get('ceiling', 3.2)]]
    if lay and lay['reach'] > R['back']:
        out.append([lay['split'], R['back'], 0.0, R['right_wall'], lay['reach'] + RECESS_GAP, R.get('ceiling', 3.2)])
    if feats is not None and cam is not None:
        C = features.cut(cam, R, feats, lay)
        for x0, z0, x1, z1, d in C['back_wall']['openings']:
            if d:
                out.append([x0, R['back'], z0, x1, R['back'] + d, z1])
        for wall, sg in (('left_wall', 1), ('right_wall', -1)):   # R6: a side wall's opening extends the interior too
            for d0, z0, d1, z1, d in C[wall]['openings']:
                if d:
                    x = R[wall]
                    out.append([min(x, x + sg * d), d0, z0, max(x, x + sg * d), d1, z1])
    return out


def support(it, by, bx, S, stairs_id):
    """(what the item rests on, the top of it) from `on`: the floor (z = item['place']['z'] when a solver lifted it
    on a shim, R2), the tread under its footprint (the highest one at or below its bottom; the floor when none) or
    the item it is anchored on when their footprints overlap (the highest tread at or below its bottom: one sunk
    into every tread under it or standing beside the flight reads None, its PENETRATES row says it). None for a
    wall item (its support is the wall, vertical) or a child that hangs beside its parent (the design's 'in_front':
    the support is not modelled)."""
    if it['id'] not in bx:
        return None
    u, on = union(bx[it['id']]), it.get('on', 'floor')
    if on == 'floor':
        return 'floor', float(it.get('place', {}).get('z', 0.0))
    if on == stairs_id and on in S:
        best = None
        for b, lab in zip(S[on]['boxes'], S[on]['labels']):          # the treads ascend: the last match is the highest
            if (min(u[3], b[3]) - max(u[0], b[0]) > 0 and min(u[4], b[4]) - max(u[1], b[1]) > 0
                    and b[5] <= u[2] + SKIN):
                best = (lab, b[5])
        return best                    # sunk into every tread under it (PENETRATES says it) or beside the flight: None
    if on in by and on in bx:
        p = union(bx[on])
        if min(u[3], p[3]) - max(u[0], p[0]) > 0 and min(u[4], p[4]) - max(u[1], p[1]) > 0:
            return on, p[5]
    return None


# ---------------------------------------------------------------- the gates
def contained(by, items):
    """{child id: parent id} of the CONTAINMENT relations the spec declares (R6): a rod or bristles on= a bucket / barrel,
    or an attach stands_on.. stands_in entry: the child's box lies inside its container's hull by design, so the gate never
    reads that pair as PENETRATES (containment is not penetration)"""
    out = {}
    for it in items:
        on = it.get('on', 'floor')
        tgt = next((a.get('target') for a in it.get('attach', []) if isinstance(a, dict) and a.get('rel') == 'stands_in'), None)
        if tgt and tgt != it['id']:
            out[it['id']] = tgt
        elif on in {x['id'] for x in items} and it['kind'] in ('rod', 'bristles'):
            out[it['id']] = on
    return out


def run(cam, spec, R, skip=(), boxes=None, feats=None, obb=None, shell=None):
    """the gates on a BUILT scene -> [Failure.report() rows], largest excess first. `skip`: ids that failed to build.
    `boxes`: {item id: [box, ...]} analytic primitive boxes (R2's Obj.boxes; source 'prim'); None -> each object's
    evaluated-mesh world box (source 'mesh'). `obb`: {item id: {index: (loc, size, rot)}} of the leaning primitives
    (R6): those pairs read as oriented boxes. The stairs is never a box or a subject: it enters as its prisms.
    `feats`: the room's features (features.py, R4; the walls are read cut around the openings); None -> derived
    from the layout (the landing and the flank opening; no photo here).
    R6: every row's evidence carries `state`, the state of the solid it is against (a wall's or a feature's: assumed /
    measured / human from the shell's evidence, else 'item'), so a finding against an ASSUMED surface routes to a
    question and never to a fix card (recover.cards); a CONTAINED child (contained()) is no pair against its container;
    a wall item FLOATS when it stands off its wall by more than CONTACT    with nothing it is attached to; one the solver HUNG from the ceiling (place tag 'hang', its top at the ceiling's
    underside) is not standing off a wall."""
    from hitch.smith import parts, features
    mas = features.masonry_items(feats) if feats is not None else set()   # R5: masonry is a solid, never a subject
    items = [it for it in spec['items'] if it['id'] not in skip and it['id'] not in mas]
    by = {it['id']: it for it in items}
    st = next((it for it in items if it['kind'] == 'stairs'), None)
    lay = parts.stairs_layout(cam, st, R) if st else None
    sid = st['id'] if st else None
    if feats is None:
        feats, _ = features.derive(cam, R, dict(items=items, room=spec.get('room') or {}), lay)
    S = solids(R, lay, sid, feats, cam)
    rooms = interior(R, lay, feats, cam)
    src = 'mesh' if boxes is None else 'prim'
    conf = MESH_CONF if boxes is None else dict(half=1.0, prism=1.0, item=1.0)
    bx = (mesh_boxes(items) if boxes is None
          else {k: [list(map(float, b)) for b in v] for k, v in boxes.items() if k in by})
    ob = {k: v for k, v in (obb or {}).items() if k in by}
    if sid:
        bx[sid] = S[sid]['boxes']
    out = []
    inside = contained(by, items)

    def state(name):
        if shell is not None:
            from hitch.smith.evidence import state_of
            return state_of(shell, name)
        return 'assumed' if is_wall(name) else 'item'

    def add(item, code, value, against, solid, c, bar=SKIN, **ev):
        f = Failure('placement', item, code, round(float(value), 4), bar, c,
                    dict(against=against, solid=solid, source='prism' if item == sid else src, state=state(against), **ev))
        out.append(f.report())

    def pen_boxes(a, b):
        return pen(bx[a], bx[b], ob.get(a), ob.get(b))

    for it in items:                                           # 1. every item against the room and its support
        i = it['id']
        if i == sid or i not in bx:
            continue
        u = union(bx[i])
        for name, s in S.items():
            if s['kind'] == 'half':
                v = beyond(u, s)
                if v > SKIN:
                    add(i, 'PENETRATES', v, name, 'half_space', conf['half'], box=r4(u), plane=s['plane'],
                        axis='xyz'[s['axis']])
            else:
                d, p, q = pen(bx[i], s['boxes'], ob.get(i))
                if d > SKIN:
                    add(i, 'PENETRATES', d, s['labels'][q], 'prism', conf['prism'], box=r4(bx[i][p]),
                        solid_box=r4(s['boxes'][q]))
        d = outside_by(u, rooms)
        if d > SKIN:
            add(i, 'OUTSIDE_ROOM', d, 'room', 'interior', 1.0, box=r4(u), room=[r4(r) for r in rooms])
        sup = support(it, by, bx, S, sid)
        if sup and u[2] - sup[1] > SKIN:
            add(i, 'FLOATING', u[2] - sup[1], sup[0], 'support', conf['item'] if sup[0] in by else 1.0, box=r4(u),
                support_z=round(float(sup[1]), 4))
        elif sup is None and it.get('on') in ('left_wall', 'right_wall', 'back_wall') \
                and (it.get('place') or {}).get('tag') != 'hang' and not any(     # hung from the ceiling by the solver:
                isinstance(a, dict) and a.get('rel') in ('hangs_from', 'leans_on', 'rests_on', 'in_front_of', 'stands_in')   # not off a wall
                for a in it.get('attach', [])):
            w = it['on']                                    # R6: a wall item stands OFF its wall: it floats before it
            off = (u[0] - R[w] if w == 'left_wall' else R[w] - u[3] if w == 'right_wall'
                   else max(R['back'] - u[4], 0.0) if u[4] <= R['back'] + SKIN else 0.0)   # in a recess: on the wall
            off = max(0.0, off + (it.get('nudge') or 0.0))    # a rod or cloth DECLARES how far off its wall it hangs
            if off > WALL_OFF_MAX:                           # (nudge adds to depth as the builders do: 26 Dec 2026)
                add(i, 'FLOATING', off, w, 'wall', 1.0, bar=SKIN, box=r4(u),
                    note='it stands off its wall by more than a hanger or a bracket would hold it')
    order = [it['id'] for it in items if it['id'] in bx and it['id'] != sid]
    for n, a in enumerate(order):                              # 2. item against item: the finding's item is the
        for b in order[n + 1:]:                                #    child when one rests on the other, else the later built
            if inside.get(a) == b or inside.get(b) == a:
                continue                                       # R6: containment (a rod inside its bucket) is no penetration
            d, p, q = pen_boxes(a, b)
            bar = CONTACT if (touches(by[a], b) or touches(by[b], a)) else SKIN   # R5: a declared
            if by[a]['kind'] == by[b]['kind'] == 'cloth' and by[a].get('on') == by[b].get('on'):   # attachment may touch
                bar = max(bar, CLOTH_DEPTH)                      # cloths layered on one wall (26 Dec)
            if d <= bar:                                       #    within CONTACT
                continue
            child, other = (b, a) if by[b].get('on') == a else (a, b) if by[a].get('on') == b else (b, a)
            cp, co = (q, p) if child == b else (p, q)
            add(child, 'PENETRATES', d, other, 'item', conf['item'], bar=bar, box=r4(bx[child][cp]), other_box=r4(bx[other][co]),
                **(dict(attached=other) if bar > SKIN else {}))
    if st and lay is not None and lay.get('run_derived'):
        # (26 Dec generalisation) the flight's own overruns: the run was measured (a pointed end) or wall-constrained,
        # so the built flight must fit what it was pointed at. Before this, a flight 29 cm too deep with a run of
        # 0.31 against 0.25 passed silently (the stair_R bug): a flight crossing a bare wall by more than SKIN, or
        # built at a run that disagrees with the pointed geometry, is a gate row now.
        fu = [lay['x0'], lay['d'], 0.0, lay['x1'], lay['reach'], lay['n'] * lay['h']]
        for name, s in S.items():
            if s['kind'] == 'half':
                v = beyond(fu, s)
                if v > SKIN:
                    add(sid, 'FLIGHT_OVERRUNS', v, name, 'half_space', conf['half'], box=r4(fu), plane=s['plane'],
                        axis='xyz'[s['axis']], note='the built flight crosses a wall past where it was pointed')
        if lay.get('end') is not None and lay['n'] > 1:
            prun = (lay['end'] - lay['d']) / (lay['n'] - 1)
            if 0.12 <= prun <= 0.45 and abs(lay['tread'] - prun) > 0.10 * prun:
                add(sid, 'WRONG_RUN', abs(lay['tread'] - prun), 'pointed_end', 'prism', 1.0, bar=0.10 * prun,
                    box=r4(fu), pointed_run=round(prun, 4), built_run=round(lay['tread'], 4))
    out.sort(key=lambda r: -r['value'])
    return out

def line(rows):
    """one line for do_build and the exam: the count by code (the gate's, then the placement solver's, then the room's:
    silhouette.py's, the features' (features.py, R4) and shared_cause's), the box source"""
    c = Counter(r['code'] for r in rows)
    from hitch.smith import place, silhouette, features
    extra = ', '.join(f'{k} {c[k]}' for k in place.CODES if c[k])
    room = ', '.join(f'{k} {c[k]}' for k in silhouette.CODES + features.CODES if c[k])
    return (f'{len(rows)} gate findings: ' + (', '.join(f'{k} {c[k]}' for k in CODES if c[k]) or 'none')
            + (f'; placement {extra}' if extra else '') + (f'; room {room}' if room else '')
            + f' (box source {", ".join(sorted({r["source"] for r in rows})) or "-"}; bar {SKIN * 1000:.0f} mm)')


# ---- comparative checks (SceneAnything, arXiv 2611.25340 l. 1007-1020): a candidate may not have more findings
# of a kind than its parent; tracked-mask IoU may fall by at most MOTION_DROP; physical corrections are retained
# with their findings (the judge's lost view groups are applied by the caller, not here).
MOTION_DROP = 0.005


def _kind(row):
    return f"{row.get('cls')}:{row.get('code')}"


def compare(parent, cand, motion=None, physical=False):
    """parent, cand: lists of finding rows (Failure.row() dicts or anything with cls and code).
    motion: (parent IoU, candidate IoU) of the tracked masks, if measured. physical: every defect in this
    revision was declared a physical correction by the owner. Pure function; it edits nothing."""
    from collections import Counter
    cp, cc = Counter(_kind(r) for r in parent), Counter(_kind(r) for r in cand)
    kinds = {k: [cp.get(k, 0), cc.get(k, 0)] for k in sorted(set(cp) | set(cc))}
    worse = {k: v for k, v in kinds.items() if v[1] > v[0]}
    drop = None
    if motion is not None:
        drop = round(float(motion[0]) - float(motion[1]), 6)
    blocked_findings = bool(worse)
    blocked_motion = drop is not None and drop > MOTION_DROP
    blocked = blocked_motion or (blocked_findings and not physical)
    return dict(blocked=blocked, blocked_by_findings=blocked_findings, blocked_by_motion=blocked_motion,
                worse=worse, kinds=kinds, motion_drop=drop,
                retained='physical' if (physical and blocked_findings and not blocked) else None)
