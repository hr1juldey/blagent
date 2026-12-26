"""D2/D3/D4: organic damage on the staircase: plaster falls where the skin is EXPOSED. An exposure field (nosing proximity x riser
height, the lower steps, the open flank) times a domain-warped value noise selects patches on the skin's exposed faces (the
graph's Left X flank, the open seen one, and the risers); the patch faces become a thin shell, +cover outside to -depth
inside, that an Exact boolean subtracts from the stair so the bricks behind show. The cutter carries sx_dtype FALL (6) and
sx_part skin (0) as POINT attributes (EXACT carries neither off the cutter, so the graph types the pockets by proximity to it, D5). No
slot is placed anywhere: the layout is the field's and the seed decides it (D4's gates read it; D5: the stairs part builds the
cutter at a seed from the item id and sets it on the graph's Fall Cutter input, whose own EXACT boolean cuts it). The cutter is
always selected on the flight BEFORE any fall cut; everything is read from the evaluated mesh before to_mesh_clear; every sx_
attribute on it is POINT domain (C1, C2, C4). D7 (the owner's verdict on D5: the cut depth must be chiselled, not marble):
after Solidify the cutter's faces are subdivided once and its floor and walls displaced in depth by warped noise (chisel()),
the outer copy staying put; the chisel gate reads every pocket's floor depth std."""
import json
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

FALL = 6.0            # sx_dtype of a plaster fall pocket (stairs_graph's DAMAGE/LAYERS frames: 1 chip, 2 spall, 3 abrasion, 4 crack, 5 stone, 6 fall)
SKIN = 0.0            # sx_part of the plaster skin (1 slab, 2 bricks)
W_NOSE, W_LOW, W_FLANK = 0.65, 0.45, 0.03   # exposure weights (D4b tuning round 1 from D4's 0.85 / 0.55 / 0.03 with the 20 x 10 cm nosing footprint, see PITFALLS)
THRESH, MIN_FACES, SPACING = 0.66, 12, 3    # the cutter's selection threshold (D4: 0.62 -> 0.66), island minimum (faces) and merge spacing (faces)
MIN_AREA = 0.003      # a cutter island's outer footprint under this (a 6 cm disc, the size gate's floor) is not a patch
CHISEL_OCTAVES = ((0.06, 0.35), (0.03, 0.4), (0.015, 0.25))   # D7: the chisel's noise, 3 cm principal scale (finer than the selection field's 5 cm)
CHISEL_WALL = 0.003   # D7: the pocket walls' tangential displacement (along the wall's own normal), 3 mm at most
CHISEL_FLOOR = (-0.0013, 0.004)   # D7: the floor's displacement along the skin normal, shallower .. deeper; never above 19.7 mm behind the skin so the bricks (19 mm +- the jitter, 18.5..19.5) stay proud (brick gate)
CHISEL_FADE, CHISEL_CLIP = 0.005, 1.0   # the wall displacement fades to 0 over the first 5 mm below the skin (the rim stays clean); the walls' noise is clipped at CLIP sigma per pocket
CHISEL_TARGET = 0.75   # the floor: each pocket's floor FACES' depth std is designed at TARGET x half the CHISEL_FLOOR range (2.0 mm), whatever the field does there (chisel()'s bisection)
CHISEL_MIN_STD = 0.0015   # D7 gate: every pocket's floor depth std (the cut is chiselled, not a plane)
PHOTO = dict(camera=dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35),        # the flight the gates are proved on (test_stairs' spec)
             room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none'),
             items=[dict(id='stairs', kind='stairs', first_step_box=[482, 756, 612, 806], steps=11, on='floor')])
_STATS = {}           # fall_stats per (seed, spec) key (_key): the build (14 s), the cutter (12 s) and the pockets (33 s) run once per key


def _tag(id_):
    """build's tag, fetched lazily (build imports parts; a module-level import would be circular when build is imported first)."""
    from blagent.smith.build import _tag
    return _tag(id_)


def exposure(y, z, step_index, n_steps, rise, nosing_ys, open_flank):
    """how exposed a skin point is, 0..1, in the stair's frame (y along the flight from the first nosing, z up): nosing
    proximity (sigma 20 cm in y, 10 cm in z: a fall around a step corner spreads along the tread/riser junction; the
    plan's 9 x 5 cm was under a patch, D4b) x riser height (the step's top), the lower-step weight, the open flank,
    weighted W_NOSE / W_LOW / W_FLANK."""
    y, z, step_index = (np.asarray(a, float) for a in (y, z, step_index))
    e_nose = np.exp(-((y[:, None] - np.asarray(nosing_ys)[None, :]) ** 2) / (2 * 0.20 ** 2)).max(1) * np.exp(-(z - rise * (step_index + 1)) ** 2 / (2 * 0.10 ** 2))
    e_low = 1.0 - step_index / max(n_steps - 1, 1)
    e_flank = np.asarray(open_flank).astype(float)
    return W_NOSE * e_nose + W_LOW * e_low + W_FLANK * e_flank


def warped_noise(p, seed, octaves=((0.30, 0.5), (0.12, 0.3), (0.05, 0.2))):
    """fBm value noise at 0.30 / 0.12 / 0.05 m with a 0.20 m domain warp of 0.08 m; p: (N, 3) metres. Returns (N, 3), one value
    per axis per point (standard-normal lattices, trilinear, smoothstep). The lattices are sized by the points' bounds (the
    plan's 4 m cube cannot reach y 6), so one call must carry every point that has to agree: build_fall_cutter passes the
    face centres and the candidate faces' vertices together. `octaves` ((scale m, weight) ...) overrides the three scales
    (D7's chisel uses a 3 cm field; the selection keeps the default, a D4 knob)."""
    p = np.asarray(p, float); rng = np.random.default_rng(seed)
    def lattice(q, scale):                                    # a standard-normal value per cell the points touch, 3 axes
        lo = np.floor(q.min(0) / scale).astype(int) - 1; hi = np.floor(q.max(0) / scale).astype(int) + 1
        return rng.standard_normal(tuple(hi - lo + 1) + (3,)), lo
    def smooth(q, scale, g, lo):                              # trilinear interpolation of g at q, cell indices offset by lo
        s = q / scale; i = np.floor(s).astype(int) - lo; t = s - np.floor(s); t = t * t * (3 - 2 * t)
        out = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                    out = out + w[:, None] * g[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
        return out
    g, lo = lattice(p, 0.20)                                  # the warp: three independent 0.20 m fields, one per axis
    q = p + 0.08 * smooth(p, 0.20, g, lo)                     # every octave is evaluated at the warped points
    out = np.zeros_like(p)
    for scale, w in octaves:
        g, lo = lattice(q, scale); out += w * smooth(q, scale, g, lo)
    return out


def _fg(coll, attr, n, k=1, dtype=np.float64):
    a = np.zeros(n * k, dtype); coll.foreach_get(attr, a); return a.reshape(n, k) if k > 1 else a


def _read(me):
    """numpy copies of everything damage needs from an evaluated mesh (taken before to_mesh_clear kills it)."""
    V, F, L, E = len(me.vertices), len(me.polygons), len(me.loops), len(me.edges)
    r = dict(co=_fg(me.vertices, 'co', V, 3), vn=_fg(me.vertex_normals, 'vector', V, 3), fc=_fg(me.polygons, 'center', F, 3),
             fn=_fg(me.polygons, 'normal', F, 3), fa=_fg(me.polygons, 'area', F), ls=_fg(me.polygons, 'loop_start', F, dtype=np.int64),
             lt=_fg(me.polygons, 'loop_total', F, dtype=np.int64), lv=_fg(me.loops, 'vertex_index', L, dtype=np.int64),
             ed=_fg(me.edges, 'vertices', E, 2, np.int64))
    for nm in ('sx_part', 'sx_dtype'):
        r[nm] = _fg(me.attributes[nm].data, 'value', V)
    return r


def _slot(md, key):
    """the modifier's value slot of the group input socket whose snake_case name is `key`: bpy 5.3.1 keeps the values on
    md.properties.inputs.<identifier>.value (ATTRIBUTE access by identifier). md[identifier] raises TypeError "this type
    doesn't support IDProperties" and the string-key form md.properties.inputs[identifier] is a bare IDPropertyGroup with
    no .value, so D3/D4's _inputs silently read the interface defaults (build_graph's **rest writes those, so nothing broke)."""
    for item in md.node_group.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name.replace(' ', '_').lower() == key:
            return getattr(md.properties.inputs, item.identifier), item
    raise KeyError(key)


def _nodes_modifier(ob):
    return next(m for m in ob.modifiers if m.type == 'NODES' and m.node_group)


def _inputs(ob):
    """the stair's node group socket values read through its NODES modifier, keyed like build_graph's **rest: the value the
    modifier holds, else the socket's interface default."""
    md = _nodes_modifier(ob)
    out = {}
    for item in md.node_group.interface.items_tree:
        if item.item_type != 'SOCKET' or item.in_out != 'INPUT' or item.bl_socket_idname in ('NodeSocketGeometry', 'NodeSocketObject'): continue
        try: out[item.name.replace(' ', '_').lower()] = getattr(md.properties.inputs, item.identifier).value   # the value the modifier holds
        except AttributeError: out[item.name.replace(' ', '_').lower()] = item.default_value
    return out


def set_fall_cutter(stair_obj, cutter):
    """the graph's Fall Cutter (object) and Has Cutter (bool) inputs on the stair's NODES modifier (_slot: bpy 5.3.1 writes
    them as md.properties.inputs.<identifier>.value). None takes the no-cutter path. The stairs part calls this with
    damage.build_fall_cutter's shell; the cutter stays hidden and tagged, so purge() removes it."""
    md = _nodes_modifier(stair_obj)
    _slot(md, 'fall_cutter')[0].value = cutter; _slot(md, 'has_cutter')[0].value = cutter is not None


def strip_fall_cutter(stair_obj):
    """take the part's own fall cutter off the stair (the object is removed; the modifier takes the no-cutter path) and return
    it. fall_stats needs this: the part builds its cutter at a seed from the item id and sets it, while the cutter for
    another seed must be selected on the flight as the part itself saw it, BEFORE any fall cut (a cutter built on an already
    cut flight would lose candidate faces to the earlier pockets, which read as typed skin)."""
    slot, _ = _slot(_nodes_modifier(stair_obj), 'fall_cutter'); cutter = slot.value
    set_fall_cutter(stair_obj, None)
    if cutter is not None: bpy.data.objects.remove(cutter)
    return cutter


def _loops_of(faces, ls, lt):
    """(face position, loop index) for every loop of `faces`."""
    faces = np.asarray(faces); tot = lt[faces]
    pos = np.repeat(np.arange(len(faces)), tot)
    loop = ls[faces][pos] + np.arange(int(tot.sum())) - np.repeat(np.cumsum(tot) - tot, tot)
    return pos, loop


def _pairs(faces, ls, lt, lv):
    """pairs of positions in `faces` whose faces share a vertex (sorted by vertex, equal vertices are contiguous)."""
    pos, loop = _loops_of(faces, ls, lt); v = lv[loop]
    o = np.argsort(v, kind='stable'); v, pos = v[o], pos[o]
    a, b = [], []
    for d in range(1, int(np.unique(v, return_counts=True)[1].max())):
        m = v[d:] == v[:-d]
        if m.any(): a.append(pos[:-d][m]); b.append(pos[d:][m])
    return np.concatenate(a), np.concatenate(b)


def _union(n, a, b):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for i, j in zip(a, b):
        ri, rj = find(int(i)), find(int(j))
        if ri != rj: parent[ri] = rj
    return np.array([find(i) for i in range(n)])


def components(faces, ls, lt, lv):
    """connected components (through shared vertices) among `faces`: a label per face, 0..k-1 in first-seen order."""
    a, b = _pairs(faces, ls, lt, lv)
    root = _union(len(faces), a, b) if len(a) else np.arange(len(faces))
    return np.unique(root, return_inverse=True)[1]


def islands(me):
    """the connected components of a whole mesh (each cutter patch is one closed shell after Solidify): a label per face."""
    F, L = len(me.polygons), len(me.loops)
    return components(np.arange(F), _fg(me.polygons, 'loop_start', F, dtype=np.int64), _fg(me.polygons, 'loop_total', F, dtype=np.int64),
                      _fg(me.loops, 'vertex_index', L, dtype=np.int64))


def _exposed(dg, centres, normals, reach=0.03):
    """True where a ray from `reach` outside along the normal hits the face itself (nothing in front: a lip, a wall, a part)."""
    out = np.ones(len(centres), bool)
    for i, (c, n) in enumerate(zip(centres, normals)):
        o = Vector(c) + Vector(n) * reach
        hit, loc, _, _, _, _ = bpy.context.scene.ray_cast(dg, o, -Vector(n), distance=2 * reach)
        if hit and (Vector(loc) - o).length < reach - 0.002: out[i] = False
    return out


def _bm_islands(bm):
    """connected components of a bmesh's faces through shared edges: a label per face in first-seen order (the shells are
    manifold, so this is islands()' grouping; only the LABEL ORDER differs, which is why chisel_depth() re-reads the final
    mesh with islands())."""
    lab = np.full(len(bm.faces), -1, int); k = 0
    for f0 in bm.faces:
        if lab[f0.index] >= 0: continue
        lab[f0.index] = k; stack = [f0]
        while stack:
            f = stack.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if lab[g.index] < 0: lab[g.index] = k; stack.append(g)
        k += 1
    return lab


def chisel_depth(me, cls, skin):
    """per island (islands()' order, the order _patches uses): the depth of the pocket's floor faces behind the skin they
    were cut from (the signed distance to the nearest skin face, which is a plane for a flat patch): n, mean, std, min, max.
    cls: the face classes chisel() found (0 outer, 1 floor, 2 wall); skin: (verts, polys, normals)."""
    bvh = BVHTree.FromPolygons(skin[0], skin[1]); lab = islands(me)
    F = len(me.polygons); fc = _fg(me.polygons, 'center', F, 3)
    res = []
    for i in range(int(lab.max()) + 1):
        m = np.nonzero((lab == i) & (cls == 1))[0]
        d = []
        for c in fc[m]:
            loc, _, idx, _ = bvh.find_nearest(Vector(c)); d.append(-(Vector(c) - loc).dot(Vector(skin[2][idx])))
        d = np.array(d) if d else np.zeros(1)
        res.append(dict(n=int(len(m)), mean=float(d.mean()), std=float(d.std()), min=float(d.min()), max=float(d.max())))
    return res


def chisel(me, skin, seed, depth, cover, wall=CHISEL_WALL, floor=CHISEL_FLOOR, fade=CHISEL_FADE, clip=CHISEL_CLIP, target=CHISEL_TARGET, octaves=CHISEL_OCTAVES):
    """D7, the owner's verdict on D5 (the pocket walls read as marble: a cut plane): the cutter's faces are subdivided once
    (every edge, grid fill) and its vertices displaced in DEPTH so no cut face is a clean plane, position based so the shell
    stays closed (the vertices are shared: a wall's inner edge IS the floor's border). `me` is the solidified cutter (closed
    shells), `skin` the faces it was made from ((verts, polys, normals), before Solidify). Classes against the skin face
    each face came from: the OUTER copy (the skin, +cover outside) does not move, so the rim's outline stays the clean
    plane the owner allowed; the FLOOR (the inner copy, -depth inside) moves along the skin normal over floor[0] ..
    floor[1] (shallower .. deeper: never above 19.7 mm behind the skin, or the bricks at 19 mm +- their jitter would hide
    and the brick gate fail); the WALLS (the rims) move along their own normal, in the skin's tangent plane, +-wall, fading
    from 0 at the skin to full `fade` below it. A vertex shared by a wall and the floor takes both. The offsets are warped_noise
    at 3 cm (the same seed, one call for every vertex), about each pocket's mean and clipped at +-1 PER POCKET: the walls at
    `clip` sigma of the pocket's wall vertices; the floor's vertex noise is scaled (a bisection) so that the pocket's FLOOR
    FACES' clipped means have the std `target` x half the range, the very number the chisel gate reads, so every pocket gets
    the designed depth spread whatever the field's correlation there (normalised on the vertex std alone, the face centres
    came out at 1.40..2.61 mm over seeds 1 and 3 and the 7 step flight, under the 1.5 gate).
    Where the field is flat the clipping terraces the floor at the two extremes (chisel bites). Writes the mesh in place;
    returns dict(pockets=chisel_depth(), moved=vertices moved, edges=the edges per face count after [loose, boundary,
    manifold, 3 faces, 4+], nonmanifold_before); raises when the shell opened (a loose or boundary edge) or the subdivide
    made non-manifold edges where there were none (edges on 3+ faces that the selection left, two shells touching along an
    edge, are reported, not an error: the EXACT boolean took them before D7)."""
    bm = bmesh.new(); bm.from_mesh(me)
    def edge_counts():
        c = np.zeros(5, int)
        for e in bm.edges: c[min(len(e.link_faces), 4)] += 1
        return c                                                  # [loose, boundary, manifold, 3 faces, 4+ faces]
    before = edge_counts()
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.normal_update()
    bvh = BVHTree.FromPolygons(skin[0], skin[1])
    V = [v.co.copy() for v in bm.verts]; N = len(V)
    near = [bvh.find_nearest(p) for p in V]; nq = [Vector(skin[2][r[2]]) for r in near]
    h = np.array([(p - r[0]).dot(n) for p, r, n in zip(V, near, nq)])          # signed distance to the skin: + cover outside, - inside
    cls = np.zeros(len(bm.faces), int)                                          # 0 outer, 1 floor, 2 wall
    for f in bm.faces:
        d = f.normal.dot(Vector(skin[2][bvh.find_nearest(f.calc_center_median())[2]]))
        cls[f.index] = 0 if d > 0.75 else (1 if d < -0.75 else 2)
    lab = _bm_islands(bm)
    Fl, Wl = np.zeros(N, bool), np.zeros(N, bool); vlab = np.full(N, -1, int); wdir = [Vector((0.0, 0.0, 0.0)) for _ in bm.verts]
    for f in bm.faces:
        for v in f.verts:
            vlab[v.index] = lab[f.index]
            if cls[f.index] == 1: Fl[v.index] = True
            elif cls[f.index] == 2: Wl[v.index] = True; wdir[v.index] += f.normal
    nz = warped_noise(np.array([tuple(p) for p in V]), seed, octaves=octaves)
    cf, cw = nz[:, 0], nz[:, 1]
    uf, uw = np.zeros(N), np.zeros(N)
    f_fl = np.concatenate([np.full(len(f.verts), f.index) for f in bm.faces if cls[f.index] == 1])      # the floor faces' loops: face, vertex
    f_v = np.concatenate([[v.index for v in f.verts] for f in bm.faces if cls[f.index] == 1])
    for k in range(int(lab.max()) + 1):
        mk = vlab == k
        mw = Wl & mk; sd = cw[mw].std() if mw.any() else 0.0                  # the walls: +-wall about the pocket's mean, clipped at `clip` sigma of its wall vertices
        if sd > 1e-9: uw[mw] = np.clip((cw[mw] - cw[mw].mean()) / (clip * sd), -1.0, 1.0)
        m = lab[f_fl] == k
        if m.any():                                                          # the floor: the vertex noise about the pocket's mean, scaled so the FLOOR FACES' clipped means have std target
            mf = Fl & mk; base = cf[mf].mean()
            lf, lv = f_fl[m], f_v[m]; lf, nf = np.unique(lf, return_inverse=True)[1], int(len(np.unique(f_fl[m])))
            cnt = np.bincount(lf, minlength=nf)
            def face_std(s): return (np.bincount(lf, weights=np.clip((cf[lv] - base) / s, -1.0, 1.0), minlength=nf) / cnt).std()
            a, b = 1e-4, 1e3                                                 # face_std falls with the scale: all vertices clipped at a, nothing clipped at b
            if face_std(a) <= target: s = a
            else:
                for _ in range(40):
                    s = np.sqrt(a * b)
                    if face_std(s) > target: a = s
                    else: b = s
            uf[mf] = np.clip((cf[mf] - base) / s, -1.0, 1.0)
    t = np.clip((-h - cover) / fade, 0.0, 1.0)                                  # the wall's fade: 0 at the rim, 1 from `fade` below the skin
    lo, hi = floor; mid, half = (lo + hi) / 2, (hi - lo) / 2; moved = 0
    for v in bm.verts:
        i = v.index; d = Vector((0.0, 0.0, 0.0))
        if Fl[i]: d -= nq[i] * (mid + half * uf[i])
        if Wl[i]:
            wd = wdir[i] - wdir[i].dot(nq[i]) * nq[i]
            if wd.length > 1e-9: d += wd.normalized() * (wall * t[i] * uw[i])
        if d.length > 1e-9: v.co += d; moved += 1
    after = edge_counts()
    if after[0] or after[1]: raise RuntimeError(f'chisel: the cutter shell opened: edges per face count before {before.tolist()} after {after.tolist()} (loose, boundary, manifold, 3 faces, 4+ faces)')
    if (before[3:] == 0).all() and after[3:].any(): raise RuntimeError(f'chisel: the subdivide made non-manifold edges: before {before.tolist()} after {after.tolist()}')
    bm.to_mesh(me); bm.free(); me.update()
    return dict(pockets=chisel_depth(me, cls, skin), moved=int(moved), edges=after.tolist(), nonmanifold_before=int(before[3:].sum()))


def build_fall_cutter(stair_obj, seed, depth=0.021, cover=0.002, thresh=THRESH, min_faces=MIN_FACES, spacing=SPACING, min_area=MIN_AREA) -> bpy.types.Object:
    """the plaster fall cutter for a stairs part object. (1) the stair is evaluated as it is and its mesh read; (2) intact
    skin faces: sx_part reads 0 on every vertex (1 slab, 2 bricks) and sx_dtype 0 (stones, chip/spall/crack floors and the
    graph's slot fall floors are not intact skin); (3) among them the open flank (the graph's Left X, normal away from
    the flight body) and the risers (normal -y) above 2 cm, where warped_noise + 0.9 * exposure > thresh and nothing
    stands in front; (4) islands under min_faces faces go, and an island with at most `spacing` faces between it and a
    larger one goes too; (5) the border vertices move 6 mm along the surface by the same noise; (6) the selected faces
    become a new mesh solidified from +cover outside to -depth inside; (7) sx_dtype FALL and sx_part skin on it, POINT
    domain. The cutter sits in the stair's collection and frame, tagged and hidden; the stairs part sets it on the graph's
    Fall Cutter input (set_fall_cutter; D5)."""
    name = f'fall_cutter_{seed}'
    dg = bpy.context.evaluated_depsgraph_get(); ev = stair_obj.evaluated_get(dg); me = ev.to_mesh()
    try:
        M = _read(me); F = len(M['fa'])
        bm = bmesh.new(); bm.from_mesh(me); bm.verts.index_update(); bm.verts.ensure_lookup_table(); bm.faces.index_update()
    finally:
        ev.to_mesh_clear()
    p = _inputs(stair_obj); n = int(p['step_count']); rise = float(p['rise']); tread = float(p['tread']); first = float(p['first_nosing_y'])
    pmax = np.maximum.reduceat(M['sx_part'][M['lv']], M['ls']); dtmax = np.maximum.reduceat(M['sx_dtype'][M['lv']], M['ls'])
    # intact plaster skin only: sx_part reads 0 on every vertex (1 slab, 2 bricks) and no damage type yet (a boolean cut
    # floor of a chip or crack still reads sx_part < 0.5 but carries sx_dtype 1/4 and is a sliver on the nosing, not skin)
    skin = (pmax < 0.5) & (dtmax < 0.5)
    s = np.sign(float(p['left_x_bottom']) - float(p['right_x']))   # the open flank is Left X (the smaller |x|): outward is away from the body
    flank = M['fn'][:, 0] * s > 0.7; riser = M['fn'][:, 1] < -0.7
    # the step a face belongs to is the step whose tread it sits under (panel k spans y0_k + Inset .. y0_k+1 + Inset; a riser is
    # that panel's front), NOT floor(z / rise): the tall lower panels would otherwise read as low steps and every rise line
    # would light up as a ghost nosing band, a lattice (D4's gate) where no nosing exists
    k_all = np.clip(np.floor((M['fc'][:, 1] - first - float(p.get('inset', 0.012))) / tread + 1e-5).astype(int), 0, n - 1)
    # a riser is only exposed above the previous step's slab (its block runs from the floor up, touching the step below at
    # the same plane, so a ray from the front cannot tell the covered part: it would cut pockets inside the solid)
    riser &= M['fc'][:, 2] > rise * k_all
    cand = np.nonzero(skin & (flank | riser) & (M['fc'][:, 2] > 0.02))[0]
    k = k_all[cand]
    # ONE noise call for the face centres and every vertex they touch, so the border jitter rides the same field
    _, cloops = _loops_of(cand, M['ls'], M['lt']); vidx = np.unique(M['lv'][cloops])
    noise = warped_noise(np.vstack([M['fc'][cand], M['co'][vidx]]), seed)
    n_face, n_vert = noise[:len(cand)], noise[len(cand):]
    e = exposure(M['fc'][cand, 1], M['fc'][cand, 2], k, n, rise, first + tread * np.arange(n), flank[cand])
    sel_c = n_face.mean(1) + 0.9 * e > thresh
    sel_c[sel_c] = _exposed(dg, M['fc'][cand][sel_c], M['fn'][cand][sel_c])
    # (4) islands: under min_faces faces go; an island with at most `spacing` faces between it and a larger one goes too (keep the larger)
    chosen = np.nonzero(sel_c)[0]
    if not len(chosen): raise ValueError(f'build_fall_cutter: seed {seed} selects no skin face at thresh {thresh}')
    lab = components(chosen, M['ls'], M['lt'], M['lv']); k_isl = int(lab.max()) + 1; sizes = np.bincount(lab, minlength=k_isl)
    drop = sizes < min_faces
    if k_isl > 1:
        lab_c = np.full(len(cand), -1, int); lab_c[chosen] = lab
        a, b = _pairs(cand, M['ls'], M['lt'], M['lv']); aa = np.concatenate([a, b]); bb = np.concatenate([b, a])
        dist = np.full((k_isl, k_isl), 99, int); l = lab_c.copy(); hop = np.zeros(len(cand), int)
        for rnd in range(1, spacing + 2):                   # fronts meet: dist[i, j] = hop distance between islands i and j
            la, lb = l[aa], l[bb]; mm = (la >= 0) & (lb >= 0) & (la != lb)
            if mm.any(): np.minimum.at(dist, (la[mm], lb[mm]), hop[aa[mm]] + hop[bb[mm]] + 1)
            mp = (la >= 0) & (lb < 0); l[bb[mp]] = la[mp]; hop[bb[mp]] = rnd
        for i in range(k_isl):
            drop[i] |= any((sizes[j] > sizes[i] or (sizes[j] == sizes[i] and j < i)) and dist[i, j] <= spacing + 1 for j in range(k_isl) if j != i)
    sel_c[chosen[drop[lab]]] = False
    sel_faces = cand[sel_c]
    sel = np.zeros(F, bool); sel[sel_faces] = True
    # (5) border vertices: used by a selected face and by an unselected one; 0.006 x the same noise on the tangent plane,
    # never more than 9 mm or half the shortest edge at the vertex (the low steps' flank faces are 2.5 mm tall)
    _, sloops = _loops_of(sel_faces, M['ls'], M['lt'])
    n_all = np.bincount(M['lv'], minlength=len(M['co'])); n_sel = np.bincount(M['lv'][sloops], minlength=len(M['co']))
    border = np.nonzero((n_sel > 0) & (n_sel < n_all))[0]
    d = 0.006 * n_vert[np.searchsorted(vidx, border)]; nv = M['vn'][border]
    d = d - (d * nv).sum(1, keepdims=True) * nv
    el = np.linalg.norm(M['co'][M['ed'][:, 0]] - M['co'][M['ed'][:, 1]], axis=1)
    short = np.full(len(M['co']), np.inf); np.minimum.at(short, M['ed'].ravel(), np.repeat(el, 2))
    cap = np.minimum(0.009, 0.5 * short[border]); mag = np.linalg.norm(d, axis=1)
    d *= np.where(mag > cap, cap / np.maximum(mag, 1e-12), 1.0)[:, None]
    moves = [(bm.verts[int(i)], Vector(map(float, dj))) for i, dj in zip(border, d) if dj.any()]
    # (6) the cutter: only the selected faces survive, borders jittered, then one Solidify: +cover outside to -depth inside
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not sel[f.index]], context='FACES')
    for v, dj in moves: v.co += dj
    bm.normal_update(); bm.verts.index_update(); skin = ([tuple(v.co) for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], [tuple(f.normal) for f in bm.faces])   # the chisel's reference (6c)
    me2 = bpy.data.meshes.new(name); bm.to_mesh(me2); bm.free()
    ob = _tag(bpy.data.objects.new(name, _tag(me2))); stair_obj.users_collection[0].objects.link(ob); ob.matrix_world = stair_obj.matrix_world.copy()
    ob['smith_item'] = stair_obj.get('smith_item', stair_obj.name); ob['smith_seed'] = int(seed)
    sm = ob.modifiers.new('Solidify', 'SOLIDIFY'); sm.thickness = depth + cover; sm.offset = -(depth - cover) / (depth + cover)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    me3 = _tag(bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg))
    ob.modifiers.remove(sm); ob.data = me3; bpy.data.meshes.remove(me2)
    # (6b) Solidify gives faces that touched only at a vertex a shell of their own, so a selected island of 12 faces can
    # come out as 2-, 5- and 7-face shells, and the low panels' 2.5 mm faces make 12 faces 0.001 m2: the island minimum is
    # enforced again on the cutter's own islands, as faces (a shell carries two per selected face plus its rim) and as
    # outer area (the skin faces of the shell: flank along s x, risers along -y)
    lab = islands(me3); F3 = len(me3.polygons); fn3 = _fg(me3.polygons, 'normal', F3, 3); fa3 = _fg(me3.polygons, 'area', F3)
    k3 = int(lab.max()) + 1; outer3 = (fn3[:, 0] * s > 0.7) | (fn3[:, 1] < -0.7)
    keep = (np.bincount(lab, minlength=k3) >= 2 * min_faces) & (np.bincount(lab, weights=outer3 * fa3, minlength=k3) >= min_area)
    if not keep.all():
        bm = bmesh.new(); bm.from_mesh(me3); bm.faces.ensure_lookup_table(); drop = set(np.nonzero(~keep)[0].tolist())
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if lab[f.index] in drop], context='FACES')
        bm.to_mesh(me3); bm.free()
    # (6c) D7, the owner's verdict on D5 (the pocket walls read as marble): the chisel. Every face is subdivided once and the
    # vertices move in depth by warped noise at 3 cm (the same seed): the floor -1.3 .. +4 mm along the skin normal, the walls
    # +-3 mm in the skin's tangent plane (fading to 0 at the rim, which stays clean), the outer copy not at all. The shell
    # stays closed (chisel() raises on a loose or boundary edge). The floor faces' depth per pocket is kept on the
    # object for fall_stats (chisel_std gate); the outer copy does not move, so the layout gates read the same patch set (the
    # D4 'outer' area also counts rim faces that face -y, so the areas move by a few percent, see PITFALLS 'D7:')
    ch = chisel(me3, skin, seed, depth, cover); ob['chisel'] = ch['pockets']; ob['chisel_moved'] = ch['moved']; ob['chisel_edges'] = ch['edges']
    # (7) the type rides on the cutter: a boolean hands sx_dtype FALL and sx_part skin to the pocket floors. The shell carries
    # copies of every stair attribute (the bmesh came from the evaluated mesh), so they are overwritten or stripped, not added
    # (attributes.new on an existing name makes a .001 twin and the boolean would still read the old one)
    for at in [a for a in me3.attributes if a.name.startswith('sx_') and a.name not in ('sx_dtype', 'sx_part')]: me3.attributes.remove(at)
    for nm, val in (('sx_dtype', FALL), ('sx_part', SKIN)):
        at = me3.attributes.get(nm)
        if at is None or at.domain != 'POINT' or at.data_type != 'FLOAT':
            if at is not None: me3.attributes.remove(at)
            at = me3.attributes.new(nm, 'FLOAT', 'POINT')
        at.data.foreach_set('value', np.full(len(me3.vertices), val, np.float32))
    ob.hide_render = True                                    # never in a render; still evaluated as a boolean operand
    try: ob.hide_set(True)
    except RuntimeError: pass
    return ob


def _box(ob, cutter):
    """the cutter's bounding box in ob's local frame, grown by a millimetre."""
    m = ob.matrix_world.inverted() @ cutter.matrix_world
    c = np.array([(m @ Vector(b))[:] for b in cutter.bound_box])
    return c.min(0) - 0.001, c.max(0) + 0.001


def _typed(me, name, lo_code):
    """per face: the attribute reads above lo_code on every vertex (min over the face's vertices)."""
    F, V, L = len(me.polygons), len(me.vertices), len(me.loops)
    v = _fg(me.attributes[name].data, 'value', V)
    return np.minimum.reduceat(v[_fg(me.loops, 'vertex_index', L, dtype=np.int64)], _fg(me.polygons, 'loop_start', F, dtype=np.int64)) > lo_code


def _fall_faces(ob, dg, lo, hi):
    """faces typed FALL on every vertex with their centre in the box: (count, centres, areas)."""
    ev = ob.evaluated_get(dg); me = ev.to_mesh()
    try:
        F = len(me.polygons); fc = _fg(me.polygons, 'center', F, 3); fa = _fg(me.polygons, 'area', F)
        m = _typed(me, 'sx_dtype', 5.5) & (fc > lo).all(1) & (fc < hi).all(1)
        return int(m.sum()), fc[m], fa[m]
    finally:
        ev.to_mesh_clear()


def _on_cutter_group(cutter):
    """a tiny node group storing sx_on_cutter = (distance to the cutter's faces < 0.5 mm) per vertex: how the graph itself
    types its cut faces (Geometry Proximity), and the only typing that survives the EXACT solver (see fall_pockets)."""
    g = _tag(bpy.data.node_groups.new('SX_on_cutter', 'GeometryNodeTree'))
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = g.nodes.new('NodeGroupInput'); go = g.nodes.new('NodeGroupOutput')
    oi = g.nodes.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = cutter; oi.transform_space = 'RELATIVE'
    pr = g.nodes.new('GeometryNodeProximity'); pr.target_element = 'FACES'; g.links.new(oi.outputs['Geometry'], pr.inputs['Geometry'])
    g.links.new(g.nodes.new('GeometryNodeInputPosition').outputs['Position'], pr.inputs['Sample Position'])
    cmp = g.nodes.new('FunctionNodeCompare'); cmp.data_type = 'FLOAT'; cmp.operation = 'LESS_THAN'; cmp.inputs['B'].default_value = 0.0005
    g.links.new(pr.outputs['Distance'], cmp.inputs['A'])
    st = g.nodes.new('GeometryNodeStoreNamedAttribute'); st.data_type = 'FLOAT'; st.domain = 'POINT'; st.inputs['Name'].default_value = 'sx_on_cutter'
    g.links.new(gi.outputs['Geometry'], st.inputs['Geometry']); g.links.new(cmp.outputs['Result'], st.inputs['Value']); g.links.new(st.outputs['Geometry'], go.inputs['Geometry'])
    return g


def fall_pockets(stair_obj, cutter, solver='EXACT'):
    """the proof (D3) and the stats source (D4): a tagged duplicate of the stair with a Boolean DIFFERENCE against the cutter
    after its NODES modifier, then a proximity marker (sx_on_cutter: on the cutter's surface), evaluated. Returns a dict:
    before / after = faces typed FALL inside the cutter's box without and with the cut (the graph's own pockets, typed 6 by
    proximity, count the same, so `after - before` is what the cut added); on_cutter = faces lying on the cutter's surface (the
    pockets, whatever the typing), with their centres and areas; typed = of those, the ones reading sx_dtype FALL. bpy 5.3.1
    fact: the EXACT solver (node and modifier) never carries a POINT attribute off the cutter, so typed is 0 under EXACT and
    the pockets must be typed by proximity as the graph does; FLOAT and MANIFOLD carry them. The duplicate stays in the
    scene, tagged, so purge() removes it with the rest."""
    old = bpy.data.objects.get(stair_obj.name + '_fall_test')
    if old: bpy.data.objects.remove(old)
    dup = _tag(stair_obj.copy()); dup.data = _tag(stair_obj.data.copy()); dup.name = stair_obj.name + '_fall_test'
    stair_obj.users_collection[0].objects.link(dup)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = _box(dup, cutter); n_before = _fall_faces(dup, dg, lo, hi)[0]
    bo = dup.modifiers.new('fall_cutter', 'BOOLEAN'); bo.operation = 'DIFFERENCE'; bo.solver = solver; bo.object = cutter
    bo.use_self = True; bo.use_hole_tolerant = True            # the graph's own boolean settings (nested shells, bricks inside)
    mk = dup.modifiers.new('on_cutter', 'NODES'); mk.node_group = _on_cutter_group(cutter)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    ev = dup.evaluated_get(dg); me = ev.to_mesh()
    try:
        F = len(me.polygons); fc = _fg(me.polygons, 'center', F, 3); fa = _fg(me.polygons, 'area', F)
        inbox = (fc > lo).all(1) & (fc < hi).all(1); fall = _typed(me, 'sx_dtype', 5.5); on = _typed(me, 'sx_on_cutter', 0.5)
        return dict(solver=solver, before=n_before, after=int((fall & inbox).sum()), on_cutter=int(on.sum()), typed=int((on & fall).sum()),
                    centres=fc[on], areas=fa[on], dup=dup)
    finally:
        ev.to_mesh_clear()


def _patches(me, s):
    """the cutter's islands as patches: per island (one closed shell per patch) its OUTER skin faces (the flank's point
    along s x, the risers' along -y; the shell's inner copy points the other way and its rim sideways), their total area
    (the plaster footprint), the area-weighted (y, z) centre, whether the patch lies on the open flank (else on a riser)
    and, for a flank patch, its flank outer faces (where the brick rays start; a flank patch usually wraps a step's
    corner and carries a few riser faces too)."""
    F = len(me.polygons); lab = islands(me)
    fn = _fg(me.polygons, 'normal', F, 3); fc = _fg(me.polygons, 'center', F, 3); fa = _fg(me.polygons, 'area', F)
    fl = fn[:, 0] * s > 0.7; ri = fn[:, 1] < -0.7; out = fl | ri
    res = []
    for i in range(int(lab.max()) + 1):
        m = (lab == i) & out
        if not m.any(): continue
        a = fa[m]; c = (fc[m] * a[:, None]).sum(0) / a.sum(); flank = fl[m].sum() > ri[m].sum()
        res.append(dict(flank=bool(flank), area=float(a.sum()), centre=(float(c[1]), float(c[2])), faces=np.nonzero((lab == i) & (fl if flank else ri))[0]))
    return res


def _sample(me, faces, npts, seed):
    """npts points spread uniformly over the area of the cutter's `faces` (area-weighted face, a triangle of its fan,
    barycentric), in the cutter's frame: (npts, 3)."""
    F, L, V = len(me.polygons), len(me.loops), len(me.vertices)
    co = _fg(me.vertices, 'co', V, 3); lv = _fg(me.loops, 'vertex_index', L, dtype=np.int64)
    ls = _fg(me.polygons, 'loop_start', F, dtype=np.int64); lt = _fg(me.polygons, 'loop_total', F, dtype=np.int64)
    fa = _fg(me.polygons, 'area', F)
    rng = np.random.default_rng(seed + 1000); pts = []
    for f in rng.choice(faces, size=npts, p=fa[faces] / fa[faces].sum()):
        vs = co[lv[ls[f]:ls[f] + lt[f]]]; tri = np.array([[vs[0], vs[j], vs[j + 1]] for j in range(1, len(vs) - 1)])
        ta = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        t = tri[rng.choice(len(tri), p=ta / ta.sum())]; u, v = rng.random(2)
        if u + v > 1: u, v = 1 - u, 1 - v
        pts.append(t[0] + u * (t[1] - t[0]) + v * (t[2] - t[0]))
    return np.array(pts)


def _brick_share(dup, pts, toward, reach=0.05):
    """the share of `pts` whose ray from `reach` outside along `toward` (unit vector, into the flight from the open flank)
    hits, on the boolean-evaluated duplicate, a face with a vertex reading sx_part brick (2). MAX over the face's
    vertices: under EXACT the cutter's own vertices of a pocket floor read 0 by default (D3), only the vertices the
    boolean placed on brick edges carry the 2, so the min would call a brick floor plaster."""
    dg = bpy.context.evaluated_depsgraph_get(); ev = dup.evaluated_get(dg); me = ev.to_mesh()
    try:
        F, V, L = len(me.polygons), len(me.vertices), len(me.loops)
        sp = _fg(me.attributes['sx_part'].data, 'value', V); lv = _fg(me.loops, 'vertex_index', L, dtype=np.int64)
        mx = np.maximum.reduceat(sp[lv], _fg(me.polygons, 'loop_start', F, dtype=np.int64)); hit = 0
        for q in pts:
            ok, _, _, idx = ev.ray_cast(Vector(q.tolist()) - toward * reach, toward, distance=0.3)
            hit += bool(ok and idx < len(mx) and mx[idx] > 1.5)
        return hit / len(pts)
    finally:
        ev.to_mesh_clear()


def _key(seed, spec):
    """the fall_stats cache key: the seed and the spec, canonical JSON (the stairs item's id, first_step_box and steps,
    with the camera and the room, decide the flight), None being the photo's. D6: the photo flight and a transfer flight
    at one seed are two rows, never one another's cache hit."""
    return seed, json.dumps(PHOTO if spec is None else spec, sort_keys=True, default=str)


def _layout(seed, reset=False, spec=None):
    """the flight of `spec` (the photo's by default) built through parts.stairs (from the factory file when `reset`) and
    cut at `seed` with the module's knobs: (stair, cutter, inputs, all patches). The part's own cutter (seed from the item
    id) comes off first (strip_fall_cutter) so the seed N cutter is selected on the uncut flight (D5)."""
    spec = PHOTO if spec is None else spec
    from blagent.smith.build import build
    _, _, errors = build(spec, reset=reset)
    if errors: raise RuntimeError(f'fall_stats: the flight did not build: {errors}')
    name = next(it['id'] for it in spec['items'] if it['kind'] == 'stairs')
    stair = bpy.data.objects[name]; strip_fall_cutter(stair)
    cutter = build_fall_cutter(stair, seed, thresh=THRESH, min_faces=MIN_FACES, spacing=SPACING, min_area=MIN_AREA)
    s = np.sign(float(_inputs(stair)['left_x_bottom']) - float(_inputs(stair)['right_x']))
    return stair, cutter, _inputs(stair), _patches(cutter.data, s)


def fall_stats(seed, reset=False, spec=None):
    """the D4 numbers for the flight of `spec` at `seed` (spec None = the photo flight; any spec whose items hold a stairs
    part builds through parts.stairs, D6's transfer test hands a 7 step flight with a taller riser box), built once per
    (seed, spec) (cache, _key). centroids / areas: ALL patches, flank
    and riser (the risers are frontally seen plaster; D4b) = the cutter's islands (area and area-weighted (y, z) of each
    shell's outer faces); flank_centroids: the open flank's patches (a patch whose flank outer faces outnumber its riser
    ones), the lattice rule's input. cv: the coefficient of variation of the patch areas, reported only (D6b: the spread
    gate reads the largest / smallest area ratio). near_exposure: the share of the total patch area whose centre lies within 0.15 m of
    a nosing corner (nosing y, the top of its riser) or on the lower third of the flight (exposure's inputs: step count,
    rise, tread, first nosing y, the panel rule for a point's step). brick_share: of 40 random points on the flank
    patches' flank faces, the share whose ray from outside toward the flight first hits a brick face of the
    boolean-evaluated stair (fall_pockets' duplicate, EXACT). chisel: per pocket (the same order as areas), the std of
    its floor faces' depth behind the skin (D7, build_fall_cutter step 6c); chisel_std: the minimum over the pockets."""
    key = _key(seed, spec)
    if key in _STATS: return _STATS[key]
    stair, cutter, p, allp = _layout(seed, reset=reset, spec=spec)
    rows = [r for r in allp if r['flank']]
    if not rows: raise ValueError(f'fall_stats: seed {seed} leaves no patch on the open flank')
    cen = np.array([r['centre'] for r in allp]); areas = np.array([r['area'] for r in allp])
    n = int(p['step_count']); rise = float(p['rise']); tread = float(p['tread']); first = float(p['first_nosing_y'])
    k = np.clip(np.floor((cen[:, 0] - first - float(p.get('inset', 0.012))) / tread + 1e-5).astype(int), 0, n - 1)
    d_nose = np.hypot(cen[:, 0:1] - (first + tread * np.arange(n))[None, :], cen[:, 1:2] - (rise * (np.arange(n) + 1))[None, :]).min(1)
    near = (d_nose <= 0.15) | (k <= (n - 1) / 3)
    near_exposure = float((areas * near).sum() / areas.sum())
    pts = _sample(cutter.data, np.concatenate([r['faces'] for r in rows]), 40, seed)
    s = np.sign(float(p['left_x_bottom']) - float(p['right_x']))
    brick_share = _brick_share(fall_pockets(stair, cutter, 'EXACT')['dup'], pts, Vector((-float(s), 0.0, 0.0)))
    chisel = [c['std'] for c in cutter.get('chisel', [])]            # D7: per pocket, the floor faces' depth std (6c; islands() order = allp's)
    if len(chisel) != len(allp): raise RuntimeError(f'fall_stats: {len(chisel)} chisel rows for {len(allp)} patches')
    _STATS[key] = dict(centroids=[(round(float(c[0]), 4), round(float(c[1]), 4)) for c in cen],
                       areas=[round(float(a), 5) for a in areas], cv=round(float(areas.std() / areas.mean()), 4), near_exposure=round(near_exposure, 4),
                       brick_share=round(brick_share, 4), flank_count=len(rows), riser_count=len(allp) - len(rows),
                       flank_centroids=[(round(float(c[0]), 4), round(float(c[1]), 4)) for c in (r['centre'] for r in rows)],
                       chisel=[round(float(x), 5) for x in chisel], chisel_std=round(float(min(chisel)), 5) if chisel else None)
    return _STATS[key]


def _lattice(cen):
    """the lattice rule over the flank centroids in (y, z): nearest neighbour vectors, more than 60 percent of them
    within 10 degrees of the y or the z axis; or the std of z within any sorted row (3 or more centroids, rows split
    at 4 cm gaps) under 1.5 cm."""
    if len(cen) < 3: return []
    dist = np.linalg.norm(cen[:, None, :] - cen[None, :, :], axis=2); np.fill_diagonal(dist, np.inf)
    v = cen[dist.argmin(1)] - cen; ay = np.degrees(np.arctan2(np.abs(v[:, 1]), np.abs(v[:, 0]))); az = np.degrees(np.arctan2(np.abs(v[:, 0]), np.abs(v[:, 1])))
    g = []
    if ((ay <= 10) | (az <= 10)).mean() > 0.6:
        g.append(f'lattice: {100 * ((ay <= 10) | (az <= 10)).mean():.0f} percent of the nearest neighbour vectors lie within 10 degrees of the y or z axis (want at most 60)')
    zs = np.sort(cen[:, 1])
    for r in np.split(zs, np.nonzero(np.diff(zs) > 0.04)[0] + 1):
        if len(r) >= 3 and r.std() < 0.015:
            g.append(f'lattice: {len(r)} patch centres in one row with z std {r.std():.4f} m (want 0.015 or more)')
    return g


def gates(stats):
    """the plan's six damage gates over a fall_stats dict; one message per failed rule, naming it; [] when all pass.
    count, spread and size read ALL patches, flank and riser (D4b: the risers are frontally seen plaster), with at least
    2 patches on the flank; spread is the size ratio, largest / smallest patch area (D6b, the orchestrator's ruling: the
    CV of the areas depends on how many patches there are, so it was the wrong statistic for a short flight; the CV is
    reported in the stats as cv, not gated); the lattice rule reads flank_centroids (centroids when absent); exposure
    and brick read near_exposure and brick_share; chisel reads chisel_std (D7: every pocket's floor depth std, the
    minimum over the pockets, CHISEL_MIN_STD or more). A rule whose number the dict does not carry is not judged (the
    lattice fixture carries centroids and areas only)."""
    g = []
    cen = np.asarray(stats.get('centroids') or [], float).reshape(-1, 2); areas = np.asarray(stats.get('areas') or [], float)
    n_flank = int(stats.get('flank_count', len(cen))); n_riser = int(stats.get('riser_count', 0)); n = n_flank + n_riser
    if not 6 <= n <= 14 or n_flank < 2:
        g.append(f'count: {n} patches (flank {n_flank}, riser {n_riser}), want 6..14 with at least 2 on the flank')
    if len(areas) >= 2 and areas.min() > 0 and areas.max() / areas.min() < 2.5:
        g.append(f'spread: largest/smallest patch area ratio {areas.max() / areas.min():.2f}, want 2.5 or more')
    d = 2 * np.sqrt(areas / np.pi); bad = np.nonzero((d < 0.06) | (d > 0.22))[0]
    if len(bad): g.append(f'size: {len(bad)} patch(es) outside 0.06..0.22 m equivalent diameter (patch {bad[0]}: {d[bad[0]]:.3f} m)')
    g += _lattice(np.asarray(stats.get('flank_centroids', stats.get('centroids')) or [], float).reshape(-1, 2))
    if stats.get('near_exposure') is not None and stats['near_exposure'] < 0.7:
        g.append(f'exposure: near_exposure {stats["near_exposure"]:.2f} of the patch area near a nosing or on the lower third, want 0.7 or more')
    if stats.get('brick_share') is not None and stats['brick_share'] < 0.8:
        g.append(f'brick: brick_share {stats["brick_share"]:.2f} of the pocket floor samples show brick, want 0.8 or more')
    if stats.get('chisel_std') is not None and stats['chisel_std'] < CHISEL_MIN_STD:
        g.append(f'chisel: chisel_std {stats["chisel_std"] * 1000:.2f} mm, the smallest pocket floor depth std, want {CHISEL_MIN_STD * 1000:.1f} mm or more (a clean cut plane)')
    return g
