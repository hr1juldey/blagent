import bpy, json, os, sys
from mathutils import Vector, Matrix
ROOM = '/home/riju279/Documents/code/blagent/out/room'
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
        if i.is_instance and i.parent is not None and i.parent.name.startswith('P_'): inst[i.parent.name] = inst.get(i.parent.name, 0) + 1
    # overlaps in the REAL geometry: each instance's own box, a realized part's evaluated box (the owner: "check where mesh overlaps are evident")
    dg = bpy.context.evaluated_depsgraph_get(); inst = {}
    boxes = {}
    for i in dg.object_instances:
        if i.is_instance and i.parent is not None and i.parent.name.startswith('P_'):
            inst[i.parent.name] = inst.get(i.parent.name, 0) + 1
            o = i.object; m = i.matrix_world; pts = [m @ Vector(c) for c in o.bound_box]
            boxes[f'{i.parent.name}#{len(boxes)}'] = (i.parent.name, min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts), max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))
    for o in parts:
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
            ev.to_mesh_clear()
    overlaps = []
    agg = {}; internal = {}
    names = sorted(boxes); loft = {o.name for o in parts if o.get('asset') == 'shingle'}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = boxes[a], boxes[b]
            if A[1] < B[4] - 1e-6 and B[1] < A[4] - 1e-6 and A[2] < B[5] - 1e-6 and B[2] < A[5] - 1e-6 and A[3] < B[6] - 1e-6 and B[3] < A[6] - 1e-6:
                vol = (min(A[4], B[4]) - max(A[1], B[1])) * (min(A[5], B[5]) - max(A[2], B[2])) * (min(A[6], B[6]) - max(A[3], B[3]))
                if vol > 1e-6:
                    if A[0] == B[0]:
                        if A[0] not in loft: internal[A[0]] = internal.get(A[0], [0, 0.0]); internal[A[0]][0] += 1; internal[A[0]][1] += vol      # members of ONE construction inside each other (shingles loft by design: not counted)
                        continue
                    key = (A[0], B[0]); agg[key] = agg.get(key, [0, 0.0]); agg[key][0] += 1; agg[key][1] += vol
    overlaps = [[a, b, n, round(v, 5)] for (a, b), (n, v) in sorted(agg.items())]
    internal = [[a, n, round(v, 5)] for a, (n, v) in sorted(internal.items())]
    return dict(masses=len([o for o in sc.objects if o.name in masses]), parts=len(parts), constructions=len([o for o in parts if o.get('kind') == 'construction']), shells=sorted(shelled), instances=sum(inst.values()), instances_by_part=inst, overlaps=overlaps, internal=internal,
                loose=loose, orphan=orphan, missing=missing, unfiled=[o.name for o in sc.collection.objects], collections=len(_paths()), by_collection=by_coll)

def rebuild(claims, parts):
    """the whole scene from the files: the control mesh from the parts, every claim resolved on it and applied, filed by rule"""
    sc = bpy.data.scenes['Room']
    if 'long_wall' not in sc.objects: return dict(error='no control mesh in the scene: send room_blender.py first, then rebuild')
    for o in [o for o in sc.objects if o.name.startswith('P_')]: bpy.data.objects.remove(o, do_unlink=True)
    sys.path.insert(0, '/home/riju279/Documents/code/blagent/src')
    import numpy as np
    from blagent.smith import elements as E
    mesh = E.ControlMesh.from_parts(parts); placements = []; refused = []
    constructions = [c for c in claims if c.get('construction') and not c.get('shell')]; shells = [c for c in claims if c.get('shell')]
    solids = {}
    for c in constructions:                                            # the valley: each roof's solid prism, for the other roof's carve
        if c.get('carve'):
            m = mesh.masses[c['on'].split('/')[0]]; p = next((x for x in parts if x['id'] == c['on'].split('/')[0]), {})
            solids[c['on'].split('/')[0]] = roof_solid('roof_solid_' + c['on'].split('/')[0], [float(v) for v in m.lo], [float(v) for v in m.hi], p.get('yaw', 0))
    for c in claims:
        if c.get('construction'): continue
        p = mesh.resolve(c)
        if p.refused: refused.append(dict(id=c['id'], why=p.refused)); continue
        placements.append(dict(id=c['id'], kind=p.kind, on=c['on'], asset=c['id'].split('_')[0], position=[float(v) for v in p.position], normal=[float(v) for v in p.normal],
                               along=[float(v) for v in p.along] if p.along is not None else None, size=[float(v) for v in p.size], color=c.get('color', '#888888')))
    made = apply_placements(placements); made += apply_constructions(constructions)
    for c in constructions:
        if c.get('carve'): set_carve('P_' + c['id'], 'roof_solid_' + c['carve'])
    for s in shells: made.append(apply_shells([s], claims, parts)[0]['mass'])
    organize()
    return dict(applied=len(made), constructions=len(constructions), shells=len(shells), refused=refused)

def set_focus(path):
    """hide every collection outside the focus path (the eye icon; reversible); 'House' shows all"""
    n = 0
    for name, p in _paths():
        if p.split('/')[0] != 'House': continue
        inside = p == path or p.startswith(path + '/') or path == 'House' or path.startswith(p + '/')
        bpy.data.collections[name].hide_viewport = not inside; n += 1
    return dict(focus=path, collections=n)
