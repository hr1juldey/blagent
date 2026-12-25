"""D2/D3: organic damage on the staircase: plaster falls where the skin is EXPOSED. An exposure field (nosing proximity x riser
height, the lower steps, the open flank) times a domain-warped value noise selects patches on the skin's exposed faces (the
graph's Left X flank, the open seen one, and the risers); the patch faces become a thin shell, +cover outside to -depth
inside, that an Exact boolean subtracts from the stair so the bricks behind show. The cutter carries sx_dtype FALL (6) and
sx_part skin (0) as POINT attributes, so the boolean hands the type to the pocket floors. No slot is placed anywhere: the
layout is the field's and the seed decides it (D4's gates read it; D5 wires the cutter into the graph's boolean). The
boolean lives INSIDE the node graph (no Boolean modifier to disable), so the stair is evaluated as it is and everything is
read from that mesh before to_mesh_clear; every sx_ attribute on it is POINT domain (C1, C2, C4)."""
import bpy, bmesh
import numpy as np
from mathutils import Vector

FALL = 6.0            # sx_dtype of a plaster fall pocket (stairs_graph's DAMAGE/LAYERS frames: 1 chip, 2 spall, 3 abrasion, 4 crack, 5 stone, 6 fall)
SKIN = 0.0            # sx_part of the plaster skin (1 slab, 2 bricks)


def _tag(id_):
    """build's tag, fetched lazily (build imports parts; a module-level import would be circular when build is imported first)."""
    from .build import _tag
    return _tag(id_)


def exposure(y, z, step_index, n_steps, rise, nosing_ys, open_flank):
    """how exposed a skin point is, 0..1, in the stair's frame (y along the flight from the first nosing, z up): 0.45 nosing
    proximity (9 cm in y) x riser height (5 cm under the step's top), 0.35 lower-step weight, 0.20 the open flank."""
    y, z, step_index = (np.asarray(a, float) for a in (y, z, step_index))
    e_nose = np.exp(-((y[:, None] - np.asarray(nosing_ys)[None, :]) ** 2) / (2 * 0.09 ** 2)).max(1) * np.exp(-(z - rise * (step_index + 1)) ** 2 / (2 * 0.05 ** 2))
    e_low = 1.0 - step_index / max(n_steps - 1, 1)
    e_flank = np.asarray(open_flank).astype(float)
    return 0.45 * e_nose + 0.35 * e_low + 0.20 * e_flank


def warped_noise(p, seed):
    """fBm value noise at 0.30 / 0.12 / 0.05 m with a 0.20 m domain warp of 0.08 m; p: (N, 3) metres. Returns (N, 3), one value
    per axis per point (standard-normal lattices, trilinear, smoothstep). The lattices are sized by the points' bounds (the
    plan's 4 m cube cannot reach y 6), so one call must carry every point that has to agree: build_fall_cutter passes the
    face centres and the candidate faces' vertices together."""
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
    for scale, w in ((0.30, 0.5), (0.12, 0.3), (0.05, 0.2)):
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


def _inputs(ob):
    """the stair's node group socket values read through its NODES modifier (by identifier), keyed like build_graph's **rest."""
    md = next(m for m in ob.modifiers if m.type == 'NODES' and m.node_group)
    out = {}
    for item in md.node_group.interface.items_tree:
        if item.item_type != 'SOCKET' or item.in_out != 'INPUT' or item.bl_socket_idname == 'NodeSocketGeometry': continue
        key = item.name.replace(' ', '_').lower()
        try: out[key] = md[item.identifier]                 # the value the modifier holds (bpy 5.3: no .value on properties.inputs)
        except (KeyError, TypeError): out[key] = item.default_value
    return out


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


def build_fall_cutter(stair_obj, seed, depth=0.021, cover=0.002, thresh=0.62) -> bpy.types.Object:
    """the plaster fall cutter for a stairs part object. (1) the stair is evaluated as it is and its mesh read; (2) intact
    skin faces: sx_part reads 0 on every vertex (1 slab, 2 bricks) and sx_dtype 0 (stones, chip/spall/crack floors and the
    graph's slot fall floors are not intact skin); (3) among them the open flank (the graph's Left X, normal away from
    the flight body) and the risers (normal -y) above 2 cm, where warped_noise + 0.9 * exposure > thresh and nothing
    stands in front; (4) islands under 12 faces go, and an island with at most 3 faces between it and a larger one goes
    too; (5) the border vertices move 6 mm along the surface by the same noise; (6) the selected faces become a new mesh
    solidified from +cover outside to -depth inside; (7) sx_dtype FALL and sx_part skin on it, POINT domain. The cutter
    sits in the stair's collection and frame, tagged and hidden; nothing is wired into the graph (D5 does that)."""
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
    # (4) islands: under 12 faces go; an island with at most 3 faces between it and a larger one goes too (keep the larger)
    chosen = np.nonzero(sel_c)[0]
    if not len(chosen): raise ValueError(f'build_fall_cutter: seed {seed} selects no skin face at thresh {thresh}')
    lab = components(chosen, M['ls'], M['lt'], M['lv']); k_isl = int(lab.max()) + 1; sizes = np.bincount(lab, minlength=k_isl)
    drop = sizes < 12
    if k_isl > 1:
        lab_c = np.full(len(cand), -1, int); lab_c[chosen] = lab
        a, b = _pairs(cand, M['ls'], M['lt'], M['lv']); aa = np.concatenate([a, b]); bb = np.concatenate([b, a])
        dist = np.full((k_isl, k_isl), 99, int); l = lab_c.copy(); hop = np.zeros(len(cand), int)
        for rnd in range(1, 5):                               # fronts meet: dist[i, j] = hop distance between islands i and j
            la, lb = l[aa], l[bb]; mm = (la >= 0) & (lb >= 0) & (la != lb)
            if mm.any(): np.minimum.at(dist, (la[mm], lb[mm]), hop[aa[mm]] + hop[bb[mm]] + 1)
            mp = (la >= 0) & (lb < 0); l[bb[mp]] = la[mp]; hop[bb[mp]] = rnd
        for i in range(k_isl):
            drop[i] |= any((sizes[j] > sizes[i] or (sizes[j] == sizes[i] and j < i)) and dist[i, j] <= 4 for j in range(k_isl) if j != i)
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
    me2 = bpy.data.meshes.new(name); bm.to_mesh(me2); bm.free()
    ob = _tag(bpy.data.objects.new(name, _tag(me2))); stair_obj.users_collection[0].objects.link(ob); ob.matrix_world = stair_obj.matrix_world.copy()
    ob['smith_item'] = stair_obj.get('smith_item', stair_obj.name); ob['smith_seed'] = int(seed)
    sm = ob.modifiers.new('Solidify', 'SOLIDIFY'); sm.thickness = depth + cover; sm.offset = -(depth - cover) / (depth + cover)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    me3 = _tag(bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg))
    ob.modifiers.remove(sm); ob.data = me3; bpy.data.meshes.remove(me2)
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
    before / after = faces typed FALL inside the cutter's box without and with the cut (the graph's own slot fall floors
    are typed the same, so `after - before` is what the cut added); on_cutter = faces lying on the cutter's surface (the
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
