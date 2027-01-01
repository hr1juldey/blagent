import bpy, json, os, sys, math
from mathutils import Vector, Matrix
import os
_HERE = globals().get('__file__')            # absent when a snippet is exec'd (lane.py, the tests): the repo root is the cwd then
_ROOT = os.environ.get('HITCH_ROOT') or (_HERE and os.path.join(os.path.dirname(os.path.abspath(_HERE)), '..', '..', '..', '..')) or os.getcwd()
ROOM = os.path.join(_ROOT, 'out', 'room')
"""The scene's half of the housekeeping standard: audit (rule 3), rebuild from the files (rule 5), focus (rule 7). Uses
apply_placements (apply_snippet.py) and organize (organize_snippet.py), which come before it in the order."""

def _paths():
    """every collection under Room/House as (name, path)"""
    out = []
    def walk(c, path):
        out.append((c.name, path + c.name))
        for ch in c.children: walk(ch, path + c.name + '/')
    root = bpy.data.collections.get('House')
    if root: walk(root, '')
    return out

def audit(claims):
    """masses, parts, loose parts (no element, or an element of a mass not in the tree), claims without a part"""
    sc = bpy.data.scenes['Room']; tree = json.load(open(ROOM + '/tree.json'))
    masses = {m for ms in tree['House'].values() for m in ms}; parts = [o for o in sc.objects if o.name.startswith('P_')]
    data = [o for o in sc.objects if o.get('kind') == 'data']
    shelled = {o.name for o in sc.objects if (o.modifiers and getattr(o.modifiers[0], 'node_group', None) and o.modifiers[0].node_group.name in ('Walls', 'Stair')) or o.get('asset') in ('gable',)}
    loose = [o.name for o in sc.objects if o.name not in masses and o.name not in [p.name for p in parts] and o not in data]
    orphan = [o.name for o in parts if not o.get('on') or o['on'].split('/')[0] not in masses]
    have = {o.name[2:] for o in parts}
    missing = [c['id'] for c in claims if c['id'] not in have and not (c.get('shell') and c['on'].split('/')[0] in shelled)]
    by_coll = {}
    for o in sc.objects:
        for c in o.users_collection: by_coll[c.name] = by_coll.get(c.name, 0) + 1
    dg = bpy.context.evaluated_depsgraph_get(); inst = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent is not None and i.parent.name.startswith('P_') and not i.parent.name.startswith('P_terrain'): inst[i.parent.name] = inst.get(i.parent.name, 0) + 1   # the terrain's debris and vegetation instances are decoration, never parts (room C6)
    # overlaps in the REAL geometry: each instance's own box, a realized part's evaluated box (the owner: "check where mesh overlaps are evident")
    dg = bpy.context.evaluated_depsgraph_get(); inst = {}
    boxes = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent is not None and i.parent.name.startswith('P_') and not i.parent.name.startswith('P_terrain'):   # the terrain's debris and vegetation instances are decoration, never parts (room C6)
            inst[i.parent.name] = inst.get(i.parent.name, 0) + 1
            o = i.object; m = i.matrix_world; pts = [m @ Vector(c) for c in o.bound_box]; bb = [Vector(c) for c in o.bound_box]
            hd = [(max(c[k] for c in bb) - min(c[k] for c in bb)) / 2 for k in range(3)]          # the instance is an ORIENTED box: its axes, centre and half sizes travel with it
            boxes[f'{i.parent.name}#{len(boxes)}'] = (i.parent.name, min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts), max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts),
                                                      [[m[k][r] for k in range(3)] for r in range(3)], [m[r][3] for r in range(3)], hd)   # the COLUMNS: the images of the basis vectors (rows would be the transpose)
    def separated(A, B):                                           # two ORIENTED boxes by separating axes (a tilted tile's AABB is 26 cm tall against its real 3.5 cm: the AABB lies)
        RA, TA, HA, RB, TB, HB = A[7], A[8], A[9], B[7], B[8], B[9]
        def dot(u, v): return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]
        def proj(u, R, H): return sum(H[k] * abs(dot(u, R[k])) for k in range(3))          # R[k] is the k-th axis (a column of the matrix)
        tv = [TA[r] - TB[r] for r in range(3)]; axes = RA + RB
        for ra in range(3):
            for rb in range(3): axes.append([RA[ra][(k + 1) % 3] * RB[rb][(k + 2) % 3] - RA[ra][(k + 2) % 3] * RB[rb][(k + 1) % 3] for k in range(3)])
        for L in axes:
            ln = math.sqrt(dot(L, L))
            if ln < 1e-9: continue
            L = [x / ln for x in L]
            if abs(dot(tv, L)) > proj(L, RA, HA) + proj(L, RB, HB): return True
        return False
    terrains = {}
    import numpy as np
    for o in parts:
        if o.get('asset') == 'terrain':                                                  # the ground (room C2): the house stands IN its box, so it is never an overlap; read on its own
            ev = o.evaluated_get(dg); me = ev.to_mesh(); names_ = {a.name for a in me.attributes}; nv = len(me.vertices)
            co = np.empty(nv * 3); me.vertices.foreach_get('co', co); z = co.reshape(-1, 3)[:, 2] + o.matrix_world.translation.z      # the world z of every point
            def attr(nm):
                a = me.attributes.get(nm); v = np.empty(nv)
                if a is None or a.data_type != 'FLOAT': return None
                a.data.foreach_get('value', v); return v
            mask, wild, slope = attr('terrain_mask'), attr('terrain_wild'), attr('terrain_slope')
            def rng(sel): return [round(float(z[sel].min()), 4), round(float(z[sel].max()), 4)] if sel.any() else None
            far = wild > 0.999 if wild is not None else np.zeros(nv, bool)
            terrains[o.name] = dict(name=o.name, has_mask='terrain_mask' in names_, has_curv='terrain_curv' in names_, has_height='terrain_height' in names_, has_slope='terrain_slope' in names_, faces=len(me.polygons),
                                    z_in=rng(mask >= 1.0) if mask is not None else None,                        # under the box and out to the margin (the gate is 0): the waves a centimetre down
                                    z_far=[rng(far), int(far.sum())] if wild is not None else None,             # the far field (growth 1): the macro relief's range and its points
                                    slope_far=round(float(slope[far].max()), 4) if slope is not None and far.any() else None,   # 1 - N.up: 0 flat, 0.29 at 45 degrees
                                    z_all=rng(np.ones(nv, bool)))
            ev.to_mesh_clear()
            continue
        if o.get('asset') in ('window', 'door', 'plank') or not o.name in inst:
            ev = o.evaluated_get(dg); me = ev.to_mesh()
            if len(me.vertices):
                mw = o.matrix_world; pts = [mw @ v.co for v in me.vertices]; nv = len(pts)
                # connected islands by vertex adjacency (a realized construction is several members joined: one box each)
                parent = list(range(nv))
                def find(x):
                    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
                    return x
                for e in me.edges:
                    a, b = find(e.vertices[0]), find(e.vertices[1])
                    if a != b: parent[a] = b
                isl = {}
                for k in range(nv): isl.setdefault(find(k), []).append(pts[k])
                if len(isl) > 1:
                    for k, ps in enumerate(isl.values()):
                        boxes[f'{o.name}#i{k}'] = (o.name, min(p.x for p in ps), min(p.y for p in ps), min(p.z for p in ps), max(p.x for p in ps), max(p.y for p in ps), max(p.z for p in ps))
                else:
                    boxes[f'{o.name}#real'] = (o.name, min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts), max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
                    if o.get('asset') == 'strip':                       # a strip is one oriented box: its object frame, its centre and its local half sizes (its AABB lies as much as a tile's)
                        lo_ = [min(v.co[k] for v in me.vertices) for k in range(3)]; hi_ = [max(v.co[k] for v in me.vertices) for k in range(3)]; cl = [(lo_[k] + hi_[k]) / 2 for k in range(3)]
                        boxes[f'{o.name}#real'] = boxes[f'{o.name}#real'][:7] + ([[mw[k][r] for k in range(3)] for r in range(3)], [sum(mw[r][k] * cl[k] for k in range(3)) + mw[r][3] for r in range(3)], [(hi_[k] - lo_[k]) / 2 for k in range(3)])
            ev.to_mesh_clear()
    mirrored = sorted(o.name for o in parts if o.matrix_world.to_3x3().determinant() < 0)   # a reflected frame (scale -1): never a placement, always a bug (27 Dec)
    overlaps = []
    agg = {}; internal = {}; contacts = []; worst = [0.0]
    CONTACT_TOL = 0.0005   # TOL['contact'] of the templates: an overlap shallower than this in every axis is a contact, not a collision
    names = sorted(boxes); loft = {o.name for o in parts if o.get('asset') == 'shingle'}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = boxes[a], boxes[b]
            if A[1] < B[4] - 1e-6 and B[1] < A[4] - 1e-6 and A[2] < B[5] - 1e-6 and B[2] < A[5] - 1e-6 and A[3] < B[6] - 1e-6 and B[3] < A[6] - 1e-6:
                vol = (min(A[4], B[4]) - max(A[1], B[1])) * (min(A[5], B[5]) - max(A[2], B[2])) * (min(A[6], B[6]) - max(A[3], B[3]))
                if vol > 1e-6 and (len(A) < 10 or len(B) < 10 or not separated(A, B)):
                    depth = float(min(min(A[4], B[4]) - max(A[1], B[1]), min(A[5], B[5]) - max(A[2], B[2]), min(A[6], B[6]) - max(A[3], B[3])))   # the shallowest axis of the overlap
                    contact = depth <= CONTACT_TOL                                                                                    # a contact (within half a millimetre in every axis) is not a collision
                    if A[0] == B[0]:
                        if A[0] not in loft:
                            internal[A[0]] = internal.get(A[0], [0, 0.0, 0.0]); internal[A[0]][0] += 1; internal[A[0]][1] += vol; internal[A[0]][2] = max(internal[A[0]][2], depth)
                            if contact: internal[A[0]][0] -= 1; internal[A[0]][1] -= vol; contacts.append([A[0], a, b, round(depth, 5)])
                            elif depth > worst[0]: worst[:] = [depth, A[0], B[0], [round(v, 4) for v in A[1:]], [round(v, 4) for v in B[1:]]]
                        continue
                    if contact: contacts.append([A[0], B[0], round(depth, 5)]); continue                 # two legs of one flashing meet at the fold: a contact
                    key = (A[0], B[0]); agg[key] = agg.get(key, [0, 0.0]); agg[key][0] += 1; agg[key][1] += vol
    overlaps = [[a, b, n, round(v, 5)] for (a, b), (n, v) in sorted(agg.items())]
    internal = [[a, n, round(v, 5), round(d, 5)] for a, (n, v, d) in sorted(internal.items(), key=lambda kv: -kv[1][1])]
    # openings: common sense as rules (the owner, 27 Dec): every window and door has its cut in its wall; a cutter lies inside one face,
    # two wall thicknesses from every edge and from any corner where a wall, roof or base meets it; no two cutters on one face overlap
    openings_bad = []
    FR = ((-1, 0, 0, 0, 1, 0, 0, 0, 1), (1, 0, 0, 0, 1, 0, 0, 0, 1), (0, -1, 0, 1, 0, 0, 0, 0, 1), (0, 1, 0, 1, 0, 0, 0, 0, 1), (0, 0, -1, 1, 0, 0, 0, 1, 0), (0, 0, 1, 1, 0, 0, 0, 1, 0))
    def face_frame(lo, hi, N):
        n, tu, tv = [Vector(FR[N][i:i + 3]) for i in (0, 3, 6)]; d = hi - lo
        W, H = (d.x, d.z) if abs(n.y) else ((d.y, d.z) if abs(n.x) else (d.x, d.y))
        return (lo + hi) / 2 + n * d / 2, n, tu, tv, W, H
    walls = {o.name: o for o in sc.objects if 'lo' in o.keys() and any(k in o.name for k in ('wall', 'roof', 'gable', 'base'))}
    slabs = {o.name: o for o in sc.objects if 'lo' in o.keys() and any(k in o.name for k in ('floor', 'deck', 'beam'))}; slabs.update(walls)   # what may rest over an opening as its lintel
    for o in parts:
        if o.get('asset') not in ('window', 'door'): continue
        mass = o['on'].split('/')[0]; face = int(o['on'].split('/f')[1].split('/')[0]); mo = bpy.data.objects.get(mass)
        om = bpy.data.objects.get('openings_' + mass)
        if mo is None or 'lo' not in mo.keys() or om is None or not len(om.data.vertices): openings_bad.append([o.name, 'no cut in its wall']); continue
        u, v, w, h, fa = [om.data.attributes.get(n) for n in ('u', 'v', 'w', 'h', 'face')]
        if not (u and v and w and h and fa): openings_bad.append([o.name, 'cut mesh without attributes']); continue
        ids = {it.name: it.identifier for it in o.modifiers[0].node_group.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'} if o.modifiers else {}
        t = float(getattr(o.modifiers[0].properties.inputs, ids['t']).value) if 't' in ids else 0.2
        origin = o.matrix_world.translation; lo, hi = Vector(mo['lo']), Vector(mo['hi']); found = False
        for k in range(len(om.data.vertices)):
            if int(fa.data[k].value) != face: continue
            cu, cv, cw, ch = float(u.data[k].value), float(v.data[k].value), float(w.data[k].value), float(h.data[k].value)
            c, n, tu, tv, W, H = face_frame(lo, hi, face); centre = c + tu * ((cu - 0.5) * W) + tv * ((cv - 0.5) * H)
            if (centre - origin).length > 0.06: continue
            found = True
            # how an opening sits in a wall: two thicknesses clear of each side (a corner where another wall meets counts), a lintel of one
            # thickness above, and a door reaches its floor (its bottom is exempt); a window keeps one thickness of sill below it
            is_door = o.get('asset') == 'door'; ms, mt, mb = 2 * t, t, (0.0 if is_door else t)
            for label, pos, size, ext, need in (('u-', cu, W, cw, ms), ('u+', 1 - cu, W, cw, ms), ('v-', cv, H, ch, mb)):
                if pos * size - ext / 2 < need - 1e-6: openings_bad.append([o.name, 'cutter too close to a face edge (sides two wall thicknesses; a door reaches its floor)', label, round(pos * size - ext / 2, 3), 'need', round(need, 3)])
            # above the opening: a lintel of one wall thickness, OR a slab or beam of another mass resting within 2 cm over the head (it is the lintel)
            above = (1 - cv) * H - ch / 2; head_top = hi.z - above
            if above < t - 1e-6 and not any(wn != mass and 'lo' in wo.keys() and abs(float(wo['lo'][2]) - head_top) <= 0.05 and float(wo['lo'][0]) <= centre.x and float(wo['hi'][0]) >= centre.x and float(wo['lo'][1]) <= centre.y and float(wo['hi'][1]) >= centre.y for wn, wo in slabs.items()):
                openings_bad.append([o.name, 'no lintel: less than one wall thickness above the opening and no slab resting over it', round(above, 3)])
            if is_door and (float(ids and getattr(o.modifiers[0].properties.inputs, ids['H']).value) - float(getattr(o.modifiers[0].properties.inputs, ids['Frame']).value)) < 1.8 - 1e-6:
                openings_bad.append([o.name, 'a door under 1.8 m of clear height (everyone hits their head)'])
            # a wall, roof or base of another mass meeting the wall beside the cutter (along the face only: above and below are stacking, not corners)
            ch0 = ch - 0.006                                                                                                                    # the opening's own height (without the cut's clearance): a wall stacked above is not a corner
            box_lo = centre - tu * (cw / 2 + ms) - tv * (ch0 / 2) - n * (t + 0.01); box_hi = centre + tu * (cw / 2 + ms) + tv * (ch0 / 2) + n * 0.01
            blo, bhi = Vector([min(box_lo[i], box_hi[i]) for i in range(3)]), Vector([max(box_lo[i], box_hi[i]) for i in range(3)])
            for wn, wo in walls.items():
                if wn == mass or 'lo' not in wo.keys(): continue
                wlo, whi = Vector(wo['lo']), Vector(wo['hi'])
                if all(blo[i] < whi[i] - 1e-6 and wlo[i] < bhi[i] - 1e-6 for i in range(3)): openings_bad.append([o.name, 'another mass meets the wall at the cutter (a corner or an abutting wall)', wn])
        if not found: openings_bad.append([o.name, 'no cut at its position'])
        # the truth test of a cut: a ray through the opening's centre against the wall's OWN geometry passes, the wall beside it stops
        try:
            wo = mo.evaluated_get(dg); inv = wo.matrix_world.inverted(); R = o.matrix_world.to_3x3(); nn = (R @ Vector((0, 1, 0))).normalized(); sd = (R @ Vector((1, 0, 0))).normalized()
            def wall_hit(pw):
                oo = inv @ pw; dd = (inv.to_3x3() @ nn).normalized(); h = wo.ray_cast(oo, dd, distance=3.0); return bool(h[0])
            c0 = o.matrix_world.translation - nn * 0.6
            if found and wall_hit(c0): openings_bad.append([o.name, 'the wall is still solid behind the opening (no hole)'])
            if found and not wall_hit(c0 + sd * 0.75): openings_bad.append([o.name, 'the wall beside the opening is not solid'])
        except Exception as e: openings_bad.append([o.name, 'hole test failed: ' + str(e)[:80]])
    for mass in {o['on'].split('/')[0] for o in parts if o.get('asset') in ('window', 'door')}:
        om = bpy.data.objects.get('openings_' + mass)
        if om is None: continue
        fa, u, v, w, h = [om.data.attributes.get(n) for n in ('face', 'u', 'v', 'w', 'h')]
        if not (fa and u and v and w and h): continue
        for i in range(len(om.data.vertices)):
            for j in range(i + 1, len(om.data.vertices)):
                if fa.data[i].value != fa.data[j].value: continue
                if abs(u.data[i].value - u.data[j].value) * 1.0 < 1e-6: pass
                omass = bpy.data.objects.get(mass)
                if omass and 'lo' in omass.keys():
                    W, H = face_frame(Vector(omass['lo']), Vector(omass['hi']), int(fa.data[i].value))[4:6]
                    if abs((u.data[i].value - u.data[j].value) * W) < (w.data[i].value + w.data[j].value) / 2 - 1e-6 and abs((v.data[i].value - v.data[j].value) * H) < (h.data[i].value + h.data[j].value) / 2 - 1e-6:
                        openings_bad.append(['openings_' + mass, 'two cutters overlap on face ' + str(fa.data[i].value), i, j])
    return dict(masses=len([o for o in sc.objects if o.name in masses]), parts=len(parts), constructions=len([o for o in parts if o.get('kind') == 'construction']), shells=sorted(shelled), instances=sum(inst.values()), instances_by_part=inst, overlaps=overlaps, internal=internal, contacts=len(contacts), worst_pair=worst[1:] if worst[0] else None, mirrored=mirrored, openings=openings_bad,
                loose=loose, orphan=orphan, missing=missing, shelves=roof_shelf(dg, sc, [o.name for o in sc.objects if o.get('asset') == 'roof_slab'])[0], form=form_rules(dg, sc, wood_audit()), terrain=(terrains[min(terrains)] if terrains else None), terrains=len(terrains), unfiled=[o.name for o in sc.collection.objects], collections=len(_paths()), by_collection=by_coll, wood=wood_audit())


WOOD_ATTRS = ('ring_phase', 'ring_radius', 'earlywood', 'end_grain', 'grain_dir', 'log_rho')

def wood_audit(parts=None):
    """the Wood stage on every plank object (a Wood modifier) and every walls shell (the Wood stage inside its Walls group, on the frame's
    beams): the six grain attributes present on the EVALUATED mesh, and the displacement as the max |offset| of the evaluated mesh against
    the same mesh with the three amplitudes zeroed (the undeformed boards), in metres; bounds 0 to 2.5 mm. On a shell the mesh is the
    whole wall (panel, frame, cuts): the attributes count when the frame's points carry them (any point with grain_dir set), and the
    displacement is the max over the mesh (the panel does not move: its points have no member axis and a zero amplitude path... it moves
    by the same ring field, so the shell's reading is the panel's and the beams' together). The values are saved and restored."""
    sc = bpy.data.scenes['Room']
    rows = {}
    targets = []
    def wood_nodes(tree, depth=0):
        """every Wood group node in a tree, through its sub-groups (the Walls group holds WallPanel, which holds the Wood stage)"""
        found = []
        if tree is None or depth > 6: return found
        for n in tree.nodes:
            if n.bl_idname == 'GeometryNodeGroup' and getattr(n, 'node_tree', None):
                if n.node_tree.name == 'Wood': found.append(n)
                else: found += wood_nodes(n.node_tree, depth + 1)
        return found
    for ob in sc.objects:
        mods = [m for m in ob.modifiers if m.name == 'Wood' and getattr(m, 'node_group', None)]
        if mods and (ob.name.startswith('P_plank_') or ob.name.startswith('P_frame_')): targets.append((ob, ('modifier', mods[0]))); continue
        for m in ob.modifiers:
            if m.type != 'NODES' or not getattr(m, 'node_group', None) or ob.name.startswith('P_'): continue
            wn = wood_nodes(m.node_group)
            if wn: targets.append((ob, ('shell', wn)))
    for ob, (kind, handles) in targets:
        g = handles.node_group if kind == 'modifier' else handles[0].node_tree
        ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
        names = {it.identifier: it.name for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
        amps = ('A_Ring', 'A_Fibre', 'A_Check')
        if kind == 'modifier':
            mod = handles; saved = {k: getattr(mod.properties.inputs, ids[k]).value for k in amps}
            def set_amp(k, v): setattr(getattr(mod.properties.inputs, ids[k]), 'value', v)
        else:
            node = handles[0]; saved = {k: node.inputs[k].default_value for k in amps}
            def set_amp(k, v): node.inputs[k].default_value = v
        def evaluated():
            ob.update_tag(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
            attrs = sorted(a.name for a in me.attributes if a.name in WOOD_ATTRS and a.domain == 'POINT')
            co = [v.co.copy() for v in me.vertices]; n = len(co); has = {a.name: (a.data_type, a.domain) for a in me.attributes if a.name in WOOD_ATTRS}
            ev.to_mesh_clear(); return attrs, co, n, has
        try:
            attrs, co1, n1, has = evaluated()
            for k in saved: set_amp(k, 0.0)
            _, co0, n0, _ = evaluated()
            if n0 == 0 or n1 == 0:
                rows[ob.name] = dict(attrs=attrs, displaced=None, error=f'empty evaluated mesh: {n1} against {n0}')
            elif n0 != n1 or kind == 'shell':
                # a shell's EXACT boolean re-triangulates its cut faces when the frame moves by a hair (the vertex count itself changes), so
                # the undeformed points are paired with their NEAREST deformed point within 5 mm: a pair is the same point moved by the
                # displacement; the rest are the re-cut faces, reported as unmatched
                import mathutils
                # a pair can be a displacement only up to the sum of the three amplitudes (D is bounded by them by construction); a nearer
                # pair beyond it is a re-cut face's vertex that landed elsewhere, counted as recut and left out of the reading
                bound = float(sum(saved.values())) + 0.0005
                kd = mathutils.kdtree.KDTree(n1)
                for i in range(n1): kd.insert(co1[i], i)
                kd.balance()
                near_rows = []; unmatched = 0; recut = 0
                for i in range(n0):
                    hit, _, dist = kd.find(co0[i])
                    if hit is None or dist >= 0.005: unmatched += 1
                    elif dist > bound: recut += 1
                    else: near_rows.append(dist)
                rows[ob.name] = dict(attrs=attrs, displaced=round(max(near_rows) if near_rows else 0.0, 6), verts=n1, verts_undeformed=n0, unmatched=unmatched, recut=recut, bound=round(bound, 6), stage=kind,
                                     note='a shell: the panel and the frame together; pairs by nearest point within 5 mm and the amplitudes bound; re-cut faces left out' if kind == 'shell' else None,
                                     types={k: list(v) for k, v in has.items()})
            else:
                dz = [(co1[i] - co0[i]).length for i in range(n1)]
                rows[ob.name] = dict(attrs=attrs, displaced=round(max(dz), 6), verts=n1, unmatched=0, stage=kind, types={k: list(v) for k, v in has.items()})
        except Exception as e:
            rows[ob.name] = dict(attrs=[], displaced=None, error=str(e)[:120])
        finally:
            for k, v in saved.items(): set_amp(k, v)
        ob.update_tag()
    return rows


def purge_empty():
    """empty kind-leaves of former builds leave the outliner (a part's kind-collection with nothing in it reads as untidy); names first, removal by name"""
    names = sorted((c.name for c in bpy.data.collections if '/' in c.name and not c.objects and not c.children), key=lambda n: -len(n))
    for n in names:
        c = bpy.data.collections.get(n)
        if c is not None and not c.objects and not c.children: bpy.data.collections.remove(c)
    return dict(purged=names)

def _roof_box(part):
    a, q, yaw = part['at'], part['params'], part.get('yaw', 0); L, S = q['length'], q['span']; w, d = (L, S) if yaw == 0 else (S, L)
    return (a[0] - w / 2, a[1] - d / 2, a[2], a[0] + w / 2, a[1] + d / 2, a[2] + q['rise'])

def _slope_lines(part, slope):
    """one slope of a roof in its cross-section: (eave (c, z), ridge (c, z), outward normal (not unit), the extrusion axis 0|1, its range).
    yaw 90 (the ridge along y): A the west slope, B the east; yaw 0 (the ridge along x): A the -y slope, B the +y"""
    x0, y0, z0, x1, y1, z1 = _roof_box(part); k = 2 * (z1 - z0) / part['params']['span']
    if part.get('yaw', 0) == 90:
        cx = (x0 + x1) / 2; n = (-k, 0.0, 1.0) if slope == 'A' else (k, 0.0, 1.0)
        return ((x0, z0) if slope == 'A' else (x1, z0)), (cx, z1), n, 1, (y0, y1)
    cy = (y0 + y1) / 2; n = (0.0, -k, 1.0) if slope == 'A' else (0.0, k, 1.0)
    return ((y0, z0) if slope == 'A' else (y1, z0)), (cy, z1), n, 0, (x0, x1)

def _outward(verts, faces):
    """every face wound away from the solid's centroid (the EXACT solver reads the winding)"""
    c = [sum(v[i] for v in verts) / len(verts) for i in range(3)]; out = []
    for f in faces:
        p0, p1, p2 = verts[f[0]], verts[f[1]], verts[f[2]]; u = [p1[i] - p0[i] for i in range(3)]; w = [p2[i] - p0[i] for i in range(3)]
        nrm = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]); fc = [sum(verts[k][i] for k in f) / len(f) - c[i] for i in range(3)]
        out.append(f if sum(nrm[i] * fc[i] for i in range(3)) > 0 else tuple(reversed(f)))
    return out

def _extrude(poly, axis, a0, a1):
    """a cross-section polygon [(c, z)] extruded over [a0, a1] along the other horizontal axis -> 2n verts, n + 2 faces, wound outward"""
    verts = [(a, c, z) if axis == 0 else (c, a, z) for a in (a0, a1) for c, z in poly]; n = len(poly)
    faces = [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return verts, _outward(verts, faces)

def meet_cutter_verts(part, slope, T, over=False):
    """room V: the cutter UNDER one slope of a roof, a slab T thick perpendicular under its surface from the eave to the ridge over the
    roof's whole length (8 vertices, 6 faces). over=True, the higher roof's cutter applied to the lower roof whose ridge stands over this
    eave: the wedge ABOVE the slab's floor up to the block's top, so the lower roof loses what pokes out through the surface.
    -> (verts, faces) in world coordinates"""
    eave, ridge, n, axis, (a0, a1) = _slope_lines(part, slope); L = math.sqrt(sum(c * c for c in n)); n = tuple(c / L for c in n)   # unit normal; L = sqrt(1 + k^2)
    foot = lambda p: (p[0] - T * n[1 - axis], p[1] - T * n[2])           # the point T perpendicular under p (the ridge's foot R)
    line = lambda p: (p[0], p[1] - T * L)                                 # the floor line (parallel to the surface, T perpendicular below it) at p's cross coordinate
    poly = [line(eave), (eave[0], ridge[1]), ridge, foot(ridge)] if over else [eave, ridge, foot(ridge), line(eave)]   # over: the wedge above the floor up to the block's top
    return _extrude(poly, axis, a0, a1)

def meet_cutters(parts, sc):
    """room V: two roofs whose boxes intersect meet by their SLOPE SLABS, never by their boxes (the box cut left a bare shelf at the tall
    eave). Under each slope of each roof a slab cutter (meet_cutter_verts; the higher roof's grows up when the lower ridge stands over its
    eave) is a hidden data object filed under its own roof; the partner roof gets a Boolean difference (EXACT) per cutter. Repeatable:
    every call rebuilds the cutters; a roof gone from the parts takes its cutters and the modifiers that used them away. -> the modifiers"""
    roofs = [p for p in parts if p.get('asset') == 'roof_slab' and p['id'] in sc.objects]
    want, pairs = {}, []
    for x in roofs:
        for y in roofs:
            if x['id'] == y['id']: continue
            A, B = _roof_box(x), _roof_box(y)
            if not all(A[k] < B[k + 3] - 1e-6 and B[k] < A[k + 3] - 1e-6 for k in range(3)): continue
            up = A[5] < B[5] - 1e-6 and A[5] > B[2] + 1e-6            # x is the lower roof and its ridge stands over y's eave: y's cutter takes what pokes out through y's slope
            for s in ('A', 'B'):
                name = 'MeetCut_' + y['id'] + '_' + s + ('_up' if up else '')
                if name not in want: want[name] = meet_cutter_verts(y, s, 0.35, over=up) + (y['id'],)
                pairs.append((x['id'], name))
    for o in [o for o in sc.objects if o.name.startswith('MeetCut_')]:
        me = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if me.users == 0: bpy.data.meshes.remove(me)
    for name, (verts, faces, owner) in sorted(want.items()):
        me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
        ob = bpy.data.objects.new(name, me); host = sc.objects[owner]
        (host.users_collection[0] if host.users_collection else sc.collection).objects.link(ob)
        ob.hide_viewport = True; ob.hide_render = True; ob['kind'] = 'data'; ob['on'] = owner + '/f5'; ob['asset'] = 'meet_cutter'   # hidden: the Boolean still reads it
    mods = {}
    for r, name in pairs: mods.setdefault(r, {})['Meet_' + name[len('MeetCut_'):]] = name
    met = []
    for p in roofs:
        ob = sc.objects[p['id']]
        for m in [m for m in ob.modifiers if m.name.startswith('Meet_') and m.name not in mods.get(p['id'], {})]:
            ob.modifiers.remove(m)                                     # a partner gone from the parts: its modifiers go
        for nm, cn in sorted(mods.get(p['id'], {}).items()):
            m = ob.modifiers.get(nm)
            if m is None: m = ob.modifiers.new(nm, 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.solver = 'EXACT'
            m.object = sc.objects[cn]; met.append(nm)
    return met

def roof_shelf(dg, sc, names, min_z=None):
    """room V's audit line: each roof block's BARE horizontal top faces (normal up) with no tile within 0.4 m of the face's centre; the
    base and the sides never count; a face under min_z[name] (the eave plane plus a centimetre) never counts either (room AF).
    -> ({roof: bare m2}, {roof: [(centre, normal, polygon, area)]})"""
    tiles = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent and i.parent.original.get('asset') in ('shingle', 'tile'):
            tiles.setdefault((i.parent.original.get('on') or '').split('/')[0], []).append(i.matrix_world.translation.copy())
    shelf, faces = {}, {}
    for n in names:
        ob = sc.objects.get(n)
        if ob is None or ob.type != 'MESH': continue
        ev = ob.evaluated_get(dg); me = ev.to_mesh(); M = ev.matrix_world; area, found = 0.0, []
        for p in me.polygons:
            nrm = (M.to_3x3() @ p.normal).normalized()
            if nrm.z < 0.999: continue
            c = M @ p.center
            if min_z and c.z < min_z.get(n, -1e9): continue
            if any((t - c).length < 0.4 for t in tiles.get(n, [])): continue
            area += p.area; found.append((c.copy(), nrm.copy(), p.index, p.area))
        ev.to_mesh_clear(); shelf[n] = round(area, 4)
        if found: faces[n] = found
    return shelf, faces

WOOD_SIX = ('ring_phase', 'ring_radius', 'earlywood', 'end_grain', 'grain_dir', 'log_rho')

def form_rules(dg, sc, wood):
    """room AF (the owner, 27 Dec: the audit must know what each thing IS): FORM checks on the built geometry, each able to fail, every
    threshold from the parts' own numbers. gable: a triangular prism (6 vertices, 5 faces on the base mesh), its ridge at the eave plus
    the rise, nothing above the roof's slopes (1 mm). roof: bare upward faces over the eave plane with no tile within 0.4 m (m2, 0 to
    pass). tiles: the widest gap between neighbouring tiles in a row (3 mm to pass). terrain: the relief outside the house box (3 m to
    pass) and the z range inside it (a centimetre down, three up). wood: the six grain attributes on every plank, frame and stair."""
    import numpy as np
    form = dict(gable=[], bare_roof={}, tile_gap={}, terrain=None, wood=None, faults=[])
    for ob in sc.objects:
        if ob.get('asset') != 'gable' or ob.type != 'MESH' or 'lo' not in ob: continue
        lo, hi = ob['lo'], ob['hi']; cross = 1 if (hi[1] - lo[1]) > (hi[0] - lo[0]) else 0; span = hi[cross] - lo[cross]; rise = hi[2] - lo[2]; mid = (lo[cross] + hi[cross]) / 2   # the cross-section's axis is the WIDE one (the ridge runs along the thin one)
        me = ob.data; verts = [v.co for v in me.vertices]                     # the base mesh, in world coordinates (the Wood stage subdivides and displaces the evaluated one)
        ridge = max((v.z for v in verts), default=-1e9); above = max((v.z - (lo[2] + rise * (1 - abs(v[cross] - mid) / (span / 2)))) for v in verts) if verts else 0.0
        g = dict(name=ob.name, verts=len(me.vertices), faces=len(me.polygons), ridge_err_mm=round((ridge - hi[2]) * 1000, 2), above_mm=round(max(above, 0.0) * 1000, 2))
        g['ok'] = len(me.vertices) == 6 and len(me.polygons) == 5 and abs(ridge - hi[2]) <= 0.001 and above <= 0.001
        form['gable'].append(g)
        if not g['ok']: form['faults'].append(f"gable {ob.name}: {g['verts']} verts, {g['faces']} faces, ridge off {g['ridge_err_mm']} mm, {g['above_mm']} mm above the slopes")
    roofs = [o for o in sc.objects if o.get('asset') == 'roof_slab' and o.type == 'MESH']
    shelf, _ = roof_shelf(dg, sc, [o.name for o in roofs], min_z={o.name: float(o['lo'][2]) + 0.01 for o in roofs if 'lo' in o})
    form['bare_roof'] = shelf
    form['faults'] += [f"bare roof {n}: {a} m2" for n, a in shelf.items() if a > 0.0]
    rows = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent and i.parent.original.get('asset') in ('shingle', 'tile'):
            ax = i.parent.matrix_world.to_3x3() @ Vector((1, 0, 0)); ay = i.parent.matrix_world.to_3x3() @ Vector((0, 1, 0))   # the shingle's own frame: x along the ridge (the columns), y up the slope (the rows)
            p = i.matrix_world.translation; bb = [i.matrix_world @ Vector(c) for c in i.object.bound_box]
            xs = [b.dot(ax) for b in bb]; w = max(xs) - min(xs)
            rows.setdefault(i.parent.original.name, {}).setdefault(round(p.dot(ay), 3), []).append((p.dot(ax), w))
    for name, rws in rows.items():
        worst = 0.0
        for r in rws.values():
            r.sort()
            worst = max(worst, max((b[0] - a[0]) - (a[1] + b[1]) / 2 for a, b in zip(r, r[1:])) if len(r) > 1 else 0.0, 0.0)
        form['tile_gap'][name] = round(worst, 4)
        if worst > 0.003: form['faults'].append(f"tile gap {name}: {worst * 1000:.0f} mm")
    terr = [o for o in sc.objects if o.get('asset') == 'terrain' and o.type == 'MESH']
    for o in terr:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); nv = len(me.vertices); nfaces = len(me.polygons)
        co = np.empty(nv * 3); me.vertices.foreach_get('co', co); z = co.reshape(-1, 3)[:, 2] + o.matrix_world.translation.z
        a = me.attributes.get('terrain_mask'); m = np.zeros(nv)
        if a is not None and a.data_type == 'FLOAT': a.data.foreach_get('value', m)
        a = me.attributes.get('terrain_incision'); inc = np.zeros(nv)                                                           # room C6: the erosion layer's own reading (the group stores it)
        if a is not None and a.data_type == 'FLOAT': a.data.foreach_get('value', inc)
        ev.to_mesh_clear(); far, inn = z[m < 0.01], z[m >= 0.99]
        relief = float(far.max() - far.min()) if len(far) else 0.0; z_in = [round(float(inn.min()), 4), round(float(inn.max()), 4)] if len(inn) else None
        ok = relief >= 3.0 and z_in is not None and z_in[0] >= -0.011 and z_in[1] <= 0.03
        form['terrain'] = dict(name=o.name, relief=round(relief, 3), z_in=z_in, far_points=int(len(far)), ok=ok, faces=int(nfaces),
                               grid=json.loads(o['grid']) if o.get('grid') else None, grid_issues=json.loads(o['grid_issues']) if o.get('grid_issues') else [])
        if relief < 3.0: form['faults'].append(f"terrain relief {relief:.2f} m under 3")
        if z_in is None or z_in[0] < -0.011 or z_in[1] > 0.03: form['faults'].append(f"terrain inside the house z {z_in}")
        if form['terrain']['grid_issues']: form['faults'].append(f"terrain grid: {'; '.join(form['terrain']['grid_issues'])}")   # room C4b: the adaptive grid's own audit (quads, T-junctions)
        eon = next((float(getattr(o.modifiers[0].properties.inputs, it.identifier).value) for it in o.modifiers[0].node_group.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == 'Erosion'), 0.0)
        er = dict(cut_max=round(float(inc.max()), 3), cut_mean_far=round(float(inc[m < 0.01].mean()), 4) if (m < 0.01).any() else 0.0, channels=int((inc > 4 * max(inc[m < 0.01].mean(), 1e-6)).sum()) if (m < 0.01).any() else 0)   # room C6: the erosion layer's readings off the mesh
        er.update(stage=json.loads(o['erosion']) if o.get('erosion') else None); form['terrain']['erosion'] = er if eon > 0 else None
        if eon > 0 and (er['stage'] is None or int(bpy.context.scene.frame_current) != int(er['stage'].get('stage', -1))): form['faults'].append(f"terrain erosion stage {er['stage'] and er['stage'].get('stage')} not the scene's frame {bpy.context.scene.frame_current}: the look is not locked")
        if eon > 0 and er['cut_max'] < 0.05: form['faults'].append(f"terrain erosion on but cuts nothing (max {er['cut_max']:.3f} m)")
    missing = [n for n, r in (wood or {}).items() if len(r.get('attrs') or []) < 6 or r.get('displaced') is None]
    form['wood'] = dict(objects=sorted((wood or {}).keys()), missing=missing, ok=not missing)
    form['faults'] += [f"wood missing on {n}" for n in missing]
    # every harness group's links are valid (28 Dec: a field into the Cube's Size is an invalid link in Blender 5.3; the stair's treads fell
    # away on the first rebuild and nothing said so): a harness group is a GeometryNodeTree that carries the templates sha
    bad = {g.name: [f"{l.from_node.name}.{l.from_socket.name} -> {l.to_node.name}.{l.to_socket.name}" for l in g.links if not l.is_valid]
           for g in bpy.data.node_groups if g.bl_idname == 'GeometryNodeTree' and g.get('sha')}
    bad = {k: v for k, v in bad.items() if v}
    form['gn'] = dict(groups=sorted(g.name for g in bpy.data.node_groups if g.bl_idname == 'GeometryNodeTree' and g.get('sha')), invalid=bad, ok=not bad)
    form['faults'] += [f"gn link invalid in {k}: {v[0]}" + (f" (+{len(v) - 1})" if len(v) > 1 else '') for k, v in bad.items()]
    return form

def _claim_sha(c):
    """what a claim IS, without its bookkeeping: its inputs, origin, axes, construction and relations"""
    import hashlib
    return hashlib.sha1(json.dumps({k: v for k, v in c.items() if k not in ('at', 'time', 'adopted', 'superseded')}, sort_keys=True, default=float).encode()).hexdigest()[:16]


def _group_sig(ob):
    """the signature of an object's node group INTERFACE: a knob added or renamed changes it, a node rewired behind the same knobs does not"""
    sig = []
    for m in ob.modifiers:
        if m.type == 'NODES' and m.node_group is not None: sig.append(m.node_group.name + ':' + ','.join(it.name for it in m.node_group.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'))
    return '|'.join(sig)


def rebuild(claims, parts, only=None):
    """the whole scene from the files: the control mesh from the parts, every claim resolved on it and applied, filed by rule.
    INCREMENTAL (the owner, 28 Dec: "why are you rebuilding from scratch every time? only change the parts that actually need
    changing"): only='auto' rebuilds just the claims whose stamp changed (their inputs, origin, axes or construction, or the
    interface of their node group) and leaves every other object exactly as it stands; a list of ids rebuilds those; None is the
    whole scene. A template rewritten behind the same knobs needs no object rebuilt: the group renews itself in place. An aborted
    rebuild can no longer take the whole scene apart: the objects it did not touch never moved."""
    sc = bpy.data.scenes['Room']
    if 'long_wall' not in sc.objects: return dict(error='no control mesh in the scene: send room_blender.py first, then rebuild')
    shas = {c['id']: _claim_sha(c) for c in claims}; kept = []
    if only == 'auto':
        only = []
        for c in claims:
            sh = bool(c.get('shell')); ob = sc.objects.get(c['on'].split('/')[0]) if sh else sc.objects.get('P_' + c['id'])   # a shell lives on its MASS, under its own keys
            key = ('shell_sha_' + c['id']) if sh else 'claim_sha'; gkey = ('group_sig_' + c['id']) if sh else 'group_sig'
            if ob is not None and ob.get(key) == shas[c['id']] and ob.get(gkey) == _group_sig(ob): kept.append(c['id'])
            else: only.append(c['id'])
    if only is None:
        for o in [o for o in sc.objects if o.name.startswith('P_')]: bpy.data.objects.remove(o, do_unlink=True)
    else:
        for cid in only:
            for o in [o for o in sc.objects if o.name == 'P_' + cid or o.name.startswith('P_' + cid + '.')]: bpy.data.objects.remove(o, do_unlink=True)
    sys.path.insert(0, os.path.join(_ROOT, 'src'))
    import numpy as np
    from hitch.smith import elements as E
    mesh = E.ControlMesh.from_parts(parts); placements = []; refused = []
    # the control mesh's BLOCKS follow the file (hand edits are adopted into the file before any rebuild): an existing block is re-placed and
    # re-sized, a missing one created; the live box, the roof solids and the audit then agree with the file (27 Dec: the ground wall's block
    # stayed 1.89 m in the scene while its shell had grown to 1.93)
    parts_by_id = {p['id']: p for p in parts}
    for m in mesh.masses.values():
        lo, hi = m.lo, m.hi; size = hi - lo; c = (lo + hi) / 2
        ob = sc.objects.get(m.name)
        if ob is None:
            ob = bpy.data.objects.new(m.name, bpy.data.meshes.new(m.name)); sc.collection.objects.link(ob); ob['asset'] = 'mass'
        if ob.data.users > 1: ob.data = ob.data.copy()                               # a hand duplicate shares its mesh (the back gable was a linked copy of the front one): every block writes its own
        # the block's origin stays at the world origin and its mesh IS the box in world coordinates (the shells are built in world
        # coordinates inside the object: a moved origin would displace every wall)
        me = ob.data; me.clear_geometry()
        part = parts_by_id.get(m.name)
        if part is not None and part.get('asset') == 'gable':                        # a gable part is a TRIANGULAR PRISM over its own box, never a box (room G2: the owner's "triangle proper")
            make_gable(m.name, [float(v) for v in lo], [float(v) for v in hi], part.get('yaw', 0))
        else:
            me.from_pydata([(float(lo[0]), float(lo[1]), float(lo[2])), (float(hi[0]), float(lo[1]), float(lo[2])), (float(hi[0]), float(hi[1]), float(lo[2])), (float(lo[0]), float(hi[1]), float(lo[2])),
                            (float(lo[0]), float(lo[1]), float(hi[2])), (float(hi[0]), float(lo[1]), float(hi[2])), (float(hi[0]), float(hi[1]), float(hi[2])), (float(lo[0]), float(hi[1]), float(hi[2]))], [],
                           [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.update()
        if not me.materials: me.materials.append(bpy.data.materials.get('Room_#888888') or bpy.data.materials.new('Room_#888888'))
        ob.matrix_world = Matrix.Identity(4); ob['lo'] = lo.tolist(); ob['hi'] = hi.tolist(); ob['kind'] = 'block'
    constructions = [c for c in claims if c.get('construction') and not c.get('shell')]; shells = [c for c in claims if c.get('shell')]
    solids = {}
    for c in constructions:                                            # the valley: each roof's solid prism, for the other roof's carve
        if c.get('carve'):
            m = mesh.masses[c['on'].split('/')[0]]; p = next((x for x in parts if x['id'] == c['on'].split('/')[0]), {})
            solids[c['on'].split('/')[0]] = roof_solid('roof_solid_' + c['on'].split('/')[0], [float(v) for v in m.lo], [float(v) for v in m.hi], p.get('yaw', 0))
    for c in claims:
        if c.get('construction'): continue
        if only is not None and c['id'] not in only: continue
        p = mesh.resolve(c)
        if p.refused: refused.append(dict(id=c['id'], why=p.refused)); continue
        placements.append(dict(id=c['id'], kind=p.kind, on=c['on'], asset=c['id'].split('_')[0], position=[float(v) for v in p.position], normal=[float(v) for v in p.normal],
                               along=[float(v) for v in p.along] if p.along is not None else None, size=[float(v) for v in p.size], color=c.get('color', '#888888')))
    if only is not None: constructions = [c for c in constructions if c['id'] in only]
    made = apply_placements(placements); made += apply_constructions(constructions)
    for c in constructions:
        if c.get('carve'): set_carve('P_' + c['id'], 'roof_solid_' + c['carve'])
    for c in claims:                                                                                                     # the stamp an incremental rebuild reads next time
        ob = sc.objects.get('P_' + c['id'])
        if ob is not None: ob['claim_sha'] = shas[c['id']]; ob['group_sig'] = _group_sig(ob)
    # ROOFS MEET BY THEIR SLOPE SLABS (room V; the owner, 27 Dec: the box cut left a bare shelf at the tall eave and the long ridge
    # poked through the tall slope): a slab cutter under each slope, a Boolean per cutter; the tiles' carve then clears the survivors
    met = meet_cutters(parts, sc)
    for s in shells:
        if only is not None and s['id'] not in only: continue
        mass = apply_shells([s], claims, parts)[0]['mass']; made.append(mass)
        mob = sc.objects.get(mass) if isinstance(mass, str) else mass
        if mob is not None: mob['shell_sha_' + s['id']] = shas[s['id']]; mob['group_sig_' + s['id']] = _group_sig(mob)
    organize(); purge_empty()
    return dict(applied=len(made), constructions=len(constructions), shells=len(shells), refused=refused, roofs_met=met, rebuilt=(only if only is not None else 'all'), kept=len(kept))

def set_focus(path):
    """hide every collection outside the focus path (the eye icon; reversible); 'House' shows all"""
    n = 0
    for name, p in _paths():
        if p.split('/')[0] != 'House': continue
        inside = p == path or p.startswith(path + '/') or path == 'House' or path.startswith(p + '/')
        bpy.data.collections[name].hide_viewport = not inside; n += 1
    return dict(focus=path, collections=n)
