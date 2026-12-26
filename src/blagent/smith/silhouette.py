"""R3 (docs/design/RECOVERY_DESIGN_2026-12-26.md, Q2 Geometry from pixels, side walls only): is each side wall where
the photo says it is? The port of docs/design/proto/silhouette.py (and lines.py, its sweep print) onto the real Camera
and the room dict R (build.room_dims): numpy plus cv2 on the photo's grey, no bpy.

A side wall meets the floor and the ceiling in two junction lines that run away from the camera. Each is projected
for a candidate plane x and read against the photo's edges: support = the share of the line's N samples with a
gradient ACROSS the line >= GRAD within +-TOL px (Sobel / 4, so a unit step reads 1.0). Sweeping x = x_model +- SPAN
by STEP, a line is KEPT only when its peak reaches max(p90 of the sweep, PEAK) (tile joints and beams parallel to a
junction make lower false peaks: the design's Degenerate cases) and it DISAGREES with the model when the support at
x_model is under RATIO x that peak. Two disagreeing lines peaking within AGREE m move the wall (conf 1 - gap / (2 AGREE),
0.5 .. 1); any other disagreement asks (conf ASK_CONF); a kept line that agrees is ok (conf = lines kept / lines
looked for); no line kept at all is no_opinion (conf 0: an occluded junction says nothing and must never read as
agreement). When both walls would move the SAME way in x the camera is the suspect, not the room (a wrong vanishing
point shifts every line together; a wider or narrower room moves them opposite ways): both ask for a re-calibration.

Two triggers that need no lines: OCCLUDED_CLICK, a wall point of the room card lying inside an item's box (the exam's
left wall point [75,800] sits inside grey_bucket [4,715,136,874], F1: the click was on the bucket, not on the wall),
and BLOCKED_BY_WALL, an item the solver could not place whose ONLY blockers are walls.

The recalibrate executor (a stub until R5 wires the loop): a WALL_MUST_MOVE at conf >= MOVE_CONF moves its wall in a
COPY of the room dict R for THIS build (Q4 Policy: under 0.5 only ask_human); the solver then runs on the moved wall
and shared_cause (R2) still reports a wall three items need further out. An unclear wall, and a move too unsure to
execute, become questions for the human (steps.ask queues them). The spec's room card is never edited here: the
human's answer, or the re-ask with the occluding boxes shaded, comes later.

Wiring (build.full_build, recover=True): walls -> apply_moves -> place.solve -> blocked_by_wall; the rows are cls
'room' (item = the surface), gates.Failure rows like the gate's: WALL_MUST_MOVE (value = |dx|), WALL_UNCLEAR (value =
how far apart the evidence is, bar AGREE), OCCLUDED_CLICK (value = how deep inside the box the point lies, in metres
at its floor depth), BLOCKED_BY_WALL (value = the largest move the wall needs); report['walls'], wall_line,
wall_moves, questions, room_m['<side>_adjusted'].
"""
import numpy as np
import cv2
from blagent.smith import gates

SPAN, STEP = 0.30, 0.01      # m: the sweep x_model +- SPAN by STEP
GRAD, TOL, N = 0.08, 2, 400  # a sample counts when a gradient across the line reaches GRAD within +-TOL px; N samples
MIN_SAMPLES = 40             # under this many samples in frame the line says nothing (0.0)
PEAK, RATIO = 0.4, 0.6       # a line is kept when its peak >= max(p90 of the sweep, PEAK); it disagrees when the
#                            # support at x_model < RATIO x peak
AGREE = 0.10                 # m: two lines of one wall must peak this close before the wall is moved (also WALL_UNCLEAR's bar)
ASK_CONF, MOVE_CONF = 0.3, 0.5   # an unclear wall's confidence; a move is executed only from this confidence (Q4)
Y_NEAR = 1.2                 # m: the junction lines are read from this depth to the back wall (nearer, the walls leave the frame)
SIDES = ('left_wall', 'right_wall')
CODES = ('WALL_MUST_MOVE', 'WALL_UNCLEAR', 'OCCLUDED_CLICK', 'BLOCKED_BY_WALL')
WALLS = ('left_wall', 'right_wall', 'back_wall', 'recess_wall', 'stair_end_wall', 'ceiling',
         'alcove_back')   # the half-space solids (the alcove's back wall among them, R4): what blocks an item is a wall
SOURCE = 'photo'             # the room rows' source: their evidence is the photo's edges, not a box
# R5 (the owner's correction of R3's wall, 26 Dec): the back-left corner is column 155 and the left wall is the room
# card's -0.82; R3's move to -1.083 came from a floor line hidden behind the buckets and a ceiling line alone
VIS_MIN = 0.5               # a junction line under this visible share is hidden: no opinion
DARK_VIS = 0.18             # luminance under this is a dark cloth or its shadow: not a visible wall
LINTEL_Z = 1.60             # m: the corner's vertical edge is read from the ceiling beam down to the lintel's level
BEAM_PX = 10                # px: left out under the beam and above the lintel
CORNER_MIN = 0.5            # the corner column: the share of the band's rows that carry a vertical edge there
CORNER_AGREE = 0.15         # m: a sweep's move commits only this close to the corner; else it asks (A the sweep, B the card, C the corner)


def gray(photo_path):
    """the photo's luminance 0..1 as float32 (the prototype's lines.py reads it the same way)"""
    from PIL import Image
    return np.asarray(Image.open(photo_path).convert('L'), np.float32) / 255


def gradients(g):
    return cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 4, cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 4


def support(cam, gx, gy, x, z, y0, y1, n=N, th=GRAD, tol=TOL):
    """share of the n samples on the junction line (x, y0..y1, z) with a gradient ALONG THE LINE'S NORMAL >= th
    within +-tol px of it; 0.0 when under MIN_SAMPLES samples fall in the frame"""
    ys = np.linspace(y0, y1, n)
    u = cam.vx + x * cam.f / ys
    v = cam.vy - (z - cam.z) * cam.f / ys
    t = np.array([u[-1] - u[0], v[-1] - v[0]])
    t /= max(np.linalg.norm(t), 1e-9)
    nx, ny = -t[1], t[0]
    inside = (3 <= u) & (u < cam.w - 3) & (3 <= v) & (v < cam.h - 3)
    if int(inside.sum()) < MIN_SAMPLES:
        return 0.0
    best = np.zeros(n, np.float32)
    for k in range(-tol, tol + 1):                   # the edge may sit this far from the projected line
        a = np.clip(np.rint(u + k * nx).astype(int), 0, gx.shape[1] - 1)
        b = np.clip(np.rint(v + k * ny).astype(int), 0, gx.shape[0] - 1)
        best = np.maximum(best, np.abs(gx[b, a] * nx + gy[b, a] * ny))
    return float((best[inside] >= th).mean())


def visible(cam, g, x, z, y0, y1, boxes=(), n=N):
    """R5 (the owner's rule, an outside review): the share of a junction line's in-frame samples that can be SEEN: outside
    every item's declared box and not on a dark pixel (a hanging cloth's shadow, the alcove): a line under VIS_MIN is
    hidden and gives no opinion. `boxes`: the spec's declared pixel boxes (place.decl of every item)."""
    ys = np.linspace(y0, y1, n)
    u = np.rint(cam.vx + x * cam.f / ys).astype(int)
    v = np.rint(cam.vy - (z - cam.z) * cam.f / ys).astype(int)
    inside = (3 <= u) & (u < cam.w - 3) & (3 <= v) & (v < cam.h - 3)
    if int(inside.sum()) < MIN_SAMPLES:
        return 0.0
    ok = inside.copy()
    for b in boxes:
        ok &= ~((b[0] <= u) & (u <= b[2]) & (b[1] <= v) & (v <= b[3]))
    ok &= g[np.clip(v, 0, g.shape[0] - 1), np.clip(u, 0, g.shape[1] - 1)] >= DARK_VIS
    return float(ok.sum() / inside.sum())


def junction(cam, gx, gy, x_model, z, back, span=SPAN, step=STEP, boxes=(), g=None):
    """one junction line (at height z) swept over x_model +- span: where its support peaks, whether the peak is a line
    at all, whether enough of it is VISIBLE (R5: a hidden line is no opinion) and whether the line disagrees with the
    model's plane"""
    xs = x_model + np.arange(-span, span + step / 2, step)
    sc = np.array([support(cam, gx, gy, x, z, Y_NEAR, back) for x in xs])
    i = int(sc.argmax())
    peak, here = float(sc[i]), support(cam, gx, gy, x_model, z, Y_NEAR, back)
    vis = visible(cam, g, float(xs[i]), z, Y_NEAR, back, boxes) if g is not None else 1.0
    kept = peak >= max(float(np.percentile(sc, 90)), PEAK) and vis >= VIS_MIN   # a real, VISIBLE peak
    return dict(z=round(float(z), 4), x_model=round(float(x_model), 4), at=round(here, 3), x=round(float(xs[i]), 4),
                peak=round(peak, 3), visible=round(vis, 3), kept=bool(kept),
                hidden=bool(peak >= max(float(np.percentile(sc, 90)), PEAK) and vis < VIS_MIN),
                disagrees=bool(kept and here < RATIO * peak))


def corner(cam, g, room, which='left_wall', rows=None, cols=None, boxes=()):
    """R5, the corner reader (the owner's correction of R3's wall): the back corner of a side wall is a VERTICAL edge in
    the photo, running from the ceiling beam down to the lintel; the strongest sustained column in that band (the share of
    its rows with a gradient across the column >= GRAD within +-TOL px) is where the corner is, in metres at the back
    plane. `rows` defaults to (the ceiling's row at the back plane + BEAM_PX, the lintel's row - BEAM_PX); `cols` to
    the model's corner column -100..+140; the items' declared boxes are masked (a hanging cloth's edge is not the
    corner). -> dict(col, share, x, rows, cols) or None when no column is sustained."""
    gx, _ = gradients(g)
    back = room['back']
    x0 = room[which]
    top = room.get('ceiling')
    r0 = int(cam.vy - ((top if top is not None else cam.z + 1.45) - cam.z) * cam.f / back) + BEAM_PX
    r1 = int(cam.vy - (LINTEL_Z - cam.z) * cam.f / back) - BEAM_PX
    rows = rows or (r0, r1)
    uc = int(round(cam.vx + x0 * cam.f / back))
    cols = cols or (max(0, uc - 100), min(cam.w - 1, uc + 140))
    k = np.ones((2 * TOL + 1, 1), np.uint8)
    ev = cv2.dilate((np.abs(gx) >= GRAD).astype(np.uint8), k) > 0           # a vertical edge within +-TOL px
    for b in boxes:                                                         # not inside what hangs or stands there
        ev[max(0, int(b[1]) - TOL - 1):int(b[3]) + TOL + 2, max(0, int(b[0]) - TOL - 1):int(b[2]) + TOL + 2] = False
    band = ev[max(0, rows[0]):max(rows[0] + 1, rows[1]), max(0, cols[0]):max(cols[0] + 1, cols[1])]
    if band.size == 0:
        return None
    share = band.mean(0)
    j = int(share.argmax())
    if share[j] < CORNER_MIN:
        return None
    col = max(0, cols[0]) + j
    return dict(col=col, share=round(float(share[j]), 3), x=round((col - cam.vx) * back / cam.f, 4),
                rows=[int(rows[0]), int(rows[1])], cols=[int(cols[0]), int(cols[1])])


def verdict(x_model, lines, wanted):
    """ok | move | ask | no_opinion from the swept lines (on the KEPT, i.e. visible, ones; `wanted` = lines looked
    for): none kept -> no_opinion; kept lines that all agree -> ok (conf = kept / wanted); TWO disagreeing within AGREE
    -> move (conf 1 - gap / (2 AGREE)): one line alone never moves a wall (R5); any other disagreement -> ask"""
    kept = [l for l in lines if l['kept']]
    bad = [l for l in kept if l['disagrees']]
    if not kept:
        return dict(verdict='no_opinion', x=x_model, dx=0.0, conf=0.0)     # an occluded junction is no agreement
    if not bad:
        return dict(verdict='ok', x=x_model, dx=0.0, conf=round(len(kept) / wanted, 3))
    xs = [l['x'] for l in bad]
    if len(bad) == 2 and abs(xs[0] - xs[1]) <= AGREE:
        x = float(np.mean(xs))
        return dict(verdict='move', x=x, dx=x - x_model, conf=1 - abs(xs[0] - xs[1]) / (2 * AGREE))
    return dict(verdict='ask', x=x_model, dx=0.0, conf=ASK_CONF)


def read(cam, g, room, which, boxes=()):
    """the verdict for one side wall from the photo's grey: room = the room dict R in metres (build.room_dims), which
    'left_wall' | 'right_wall'. The floor line always; the ceiling line when the room has a ceiling (open sky: none); a
    line's visible share (R5) decides whether it is kept; the corner reader (R5) reads where the back corner is."""
    gx, gy = gradients(g)
    x0, back, top = room[which], room['back'], room.get('ceiling')
    zs = [0.0] + ([top] if top is not None else [])
    lines = [junction(cam, gx, gy, x0, z, back, boxes=boxes, g=g) for z in zs]
    v = verdict(x0, lines, len(zs))
    v.update(side=which, lines=lines, x=round(v['x'], 4), dx=round(v['dx'], 4), conf=round(v['conf'], 3), moved=False,
             corner=corner(cam, g, room, which, boxes=boxes))
    return v


def wall(cam, photo_path, room, which):
    """one side wall's verdict from the photo file -> dict(verdict, x, dx, conf, side, lines, moved)"""
    return read(cam, gray(photo_path), room, which)


def walls(cam, photo_path, room, items=()):
    """both side walls from one read of the photo -> {side: verdict}. `items`: the spec's, for the lines' visible share
    (R5: their declared boxes hide what stands in front of the wall). The camera rule (Q2 Degenerate cases): when both
    walls would move the SAME way in x (both towards +x or both towards -x), a wrong vanishing point shifted every
    line, so neither moves: both ask (conf ASK_CONF) for a re-run of calibrate."""
    from blagent.smith.place import decl
    g = gray(photo_path)
    boxes = [b for b in (decl(it) for it in items) if b]
    V = {s: read(cam, g, room, s, boxes) for s in SIDES}
    if all(V[s]['verdict'] == 'move' for s in SIDES) and V[SIDES[0]]['dx'] * V[SIDES[1]]['dx'] > 0:
        for s in SIDES:
            V[s].update(verdict='ask', x=room[s], dx=0.0, conf=ASK_CONF,
                        camera='both walls shift one way in x: the vanishing point is the suspect, re-run calibrate')
    return V


# ---------------------------------------------------------------- the executor and the rows
def apply_moves(R, V, min_conf=MOVE_CONF):
    """the recalibrate executor (a stub): every 'move' at conf >= min_conf whose corner agrees (R5: |x_corner - x_move|
    <= CORNER_AGREE) moves its wall in a COPY of R for THIS build and its verdict records moved=True; a move the corner
    refutes asks instead, with the candidates (A the sweep, B the card, C the corner); under min_conf the wall stays
    and asks (Q4: an unsure detector never edits). -> (R, moves) with moves = {side: the verdict}"""
    R2, moves = dict(R), {}
    for s, v in V.items():
        c = v.get('corner')
        if v['verdict'] == 'move' and c and abs(c['x'] - v['x']) > CORNER_AGREE:
            v.update(verdict='ask', dx=0.0, conf=ASK_CONF, candidates=dict(A_sweep=v['x'], B_card=v['lines'][0]['x_model'],
                                                                           C_corner=c['x']),
                     camera='the corner reader refutes the sweep: the back corner is at column %d' % c['col'])
            v['x'] = v['lines'][0]['x_model']
        v['moved'] = v['verdict'] == 'move' and v['conf'] >= min_conf
        if v['moved']:
            R2[s] = v['x']
            moves[s] = v
    return R2, moves


def _ev(v):
    return dict(against=v['side'], source=SOURCE, method='junction_sweep', x_model=v['lines'][0]['x_model'],
                x_photo=v['x'], dx=v['dx'], lines=v['lines'], span=SPAN, step=STEP, moved=v['moved'],
                **({'corner': v['corner']} if v.get('corner') else {}),
                **({'candidates': v['candidates']} if 'candidates' in v else {}),
                **({'camera': v['camera']} if 'camera' in v else {}))


def verdict_rows(V):
    """the wall verdicts as gates.Failure rows (cls 'room', item = the surface): WALL_MUST_MOVE for a move (value =
    |dx|, bar SKIN), WALL_UNCLEAR for an ask (value = how far apart the evidence is: the two lines' gap, or the one
    line's offset; bar AGREE). ok and no_opinion are not failures."""
    out = []
    for s, v in V.items():
        if v['verdict'] == 'move':
            out.append(gates.Failure('room', s, 'WALL_MUST_MOVE', round(abs(v['dx']), 4), gates.SKIN, v['conf'], _ev(v)).report())
        elif v['verdict'] == 'ask':
            xs = [l['x'] for l in v['lines'] if l['disagrees']] + [v['lines'][0]['x_model']]
            out.append(gates.Failure('room', s, 'WALL_UNCLEAR', round(max(xs) - min(xs), 4), AGREE, v['conf'], _ev(v)).report())
    return out


def questions(V):
    """one question per wall that asks (an unclear wall, or a move too unsure to execute): the human's to answer
    later (steps.ask queues it; for the blind exam it stays a listed question)"""
    out = []
    for s, v in V.items():
        if v['verdict'] == 'ask' or (v['verdict'] == 'move' and not v['moved']):
            name = s.replace('_', ' ')
            lines = ', '.join(f"its {'ceiling' if l['z'] else 'floor'} line reads {l['x']:+.2f} m"
                              for l in v['lines'] if l['kept']) or 'no junction line is visible'
            hidden = ', '.join(f"its {'ceiling' if l['z'] else 'floor'} line is hidden ({l['visible']:.0%} visible)"
                               for l in v['lines'] if l.get('hidden')) or ''
            c = v.get('corner')
            cands = v.get('candidates')
            q = (f'The {name} is unclear in the photo: the room card puts it at x {v["lines"][0]["x_model"]:+.2f} m, '
                 f'{lines}{"; " + hidden if hidden else ""}'
                 + (f'; the back corner reads column {c["col"]} (x {c["x"]:+.2f} m)' if c else '')
                 + (f'; candidates: A the sweep {cands["A_sweep"]:+.2f} m, B the card {cands["B_card"]:+.2f} m, '
                    f'C the corner {cands["C_corner"]:+.2f} m' if cands else '')
                 + f'. Where does the {name} meet the floor? Answer with one point [u,v] on its floor line, '
                   'clear of the objects in front of it.')
            out.append(dict(step='room', wall=s, q=q[:300]))
    return out


def line(V):
    """one line for do_build and the exam: each side wall's verdict, its confidence and its kept lines"""
    parts = []
    for s, v in V.items():
        ls = ' '.join(f"{'ceiling' if l['z'] else 'floor'} {l['x']:+.3f} ({l['peak']:.2f}, {l['visible']:.0%} visible)"
                      for l in v['lines'] if l['kept'])
        if v['verdict'] == 'move':
            tail = (f"move {v['lines'][0]['x_model']:+.3f} -> {v['x']:+.3f} (dx {v['dx']:+.3f}, conf {v['conf']:.2f}; {ls}; "
                    f"{'moved for this build' if v['moved'] else 'too unsure to move: asked'})")
        elif v['verdict'] == 'ask':
            tail = f"ask (conf {v['conf']:.2f}; {ls}{'; the camera is the suspect' if 'camera' in v else ''})"
        else:
            tail = f"{v['verdict']} (conf {v['conf']:.2f}; {ls or 'no line kept'})"
        parts.append(f'{s} {tail}')
    return 'walls: ' + '; '.join(parts)


def occluded_click(room, items, cam=None):
    """a room-card wall point that lies inside an item's box: the wall's junction is hidden there (F1: the exam's
    left wall point [75,800] sits inside grey_bucket [4,715,136,874]). -> one OCCLUDED_CLICK row per such point (cls
    'room', item = the wall, against = the first item whose box holds it, value = how deep inside that box the point
    lies: in metres at the point's floor depth when `cam` is given, else in px (evidence unit says which); bar SKIN).
    Items without a declared box (the stairs) are skipped."""
    from blagent.smith.place import decl
    out = []
    for s in SIDES:
        pt = room.get(s)
        if not pt:
            continue
        u, v = pt
        inside = [(it['id'], b) for it in items for b in [decl(it)] if b and b[0] <= u <= b[2] and b[1] <= v <= b[3]]
        if not inside:
            continue
        name, b = inside[0]
        px = min(u - b[0], b[2] - u, v - b[1], b[3] - v)     # how far the point lies inside the box, in px
        depth = round(cam.floor_depth(v), 4) if cam else None
        val = px * depth / cam.f if cam else px
        out.append(gates.Failure('room', s, 'OCCLUDED_CLICK', round(float(val), 4), gates.SKIN, 1.0,
                                 dict(against=name, source=SOURCE, click=[u, v], box=[round(float(c), 1) for c in b],
                                      inside_px=round(float(px), 1), floor_depth=depth, unit='m' if cam else 'px',
                                      items=[i for i, _ in inside],
                                      note='the point is on the item, not on the wall: re-ask the room with these boxes shaded')).report())
    return out


def blocked_by_wall(spec, R, rows=None):
    """the second trigger (Q2): items the solver could not place (NO_FIT) whose ONLY blockers are walls -> one
    BLOCKED_BY_WALL row per wall (cls 'room', item = the wall, value = the largest move it needs, evidence items =
    {item: m}). `rows`: place.solve's rows; None -> the solver runs here on the spec (it is idempotent: a stale
    'place' is popped first). R is the room the solver ran on."""
    if rows is None:
        from blagent.smith import place
        from blagent.smith.camera import Camera
        _, rows = place.solve(Camera(**spec['camera']), R, spec)
    by = {}
    for r in rows:
        b = (r.get('evidence') or {}).get('blockers') or {}
        if r['code'] == 'NO_FIT' and b and all(k in WALLS for k in b):
            for k, m in b.items():
                by.setdefault(k, []).append((r['item'], float(m)))
    out = []
    for wall, ids in by.items():
        out.append(gates.Failure('room', wall, 'BLOCKED_BY_WALL', round(max(m for _, m in ids), 4), gates.SKIN, 1.0,
                                 dict(against=wall, source='prim', items={i: round(m, 4) for i, m in ids},
                                      plane=round(float(R[wall]), 4) if wall in R else None)).report())
    return out
