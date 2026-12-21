"""blagent make / plan: rounds against any nodekit assembly (owner law, 19 Dec 2026: numbers before eyes, one command per round).

    uv run blagent make <program> [--port 9841] [--sheet PATH] [--views door,kitchen,...] [--shell "x0,x1,y0,y1,z0,z1"]
    uv run blagent plan <program> --plan FILE [--jsonl PATH] [--shell ...] [--follow [FILE]] [--json]      # FILE '-' = stdin

`make` is one atomic round: build, census, report. `plan` is the Freefall shape: a planner writes ONE COMMAND PER
LINE (build | set K=V,K=V | watch t1,t2 | views v1,v2 | sheet /abs/path.png | failif outside|exact>N|exact<N|faces>N|faces<N | end)
and this executor runs each line THE MOMENT IT IS READ, appending one JSON row per line to --jsonl immediately, so a
planner can tail it and append the next line while we run (--follow tails the plan file every 0.5 s until `end`).
The heavy machinery (make_build / make_set / make_measure) is sent into the LIVE Blender once per session and kept
alive in bpy.app.driver_namespace["make_cache"], so each plan line is one tiny round-trip.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from blagent.plugins.geo import PRE, SCENE, _client

ROOT = Path(__file__).resolve().parents[2]
SCRATCH = Path.home() / ".hermes/cache/scratch/make"
VIEWS = {  # room-scale presets; a program may override with its own VIEWS dict {name: [location, target, lens]}
    "door": ([0.35, 0.35, 2.05], [3.6, 3.2, 0.6], 18), "kitchen": ([1.9, 2.3, 1.45], [3.2, 3.45, 0.95], 30),
    "hob": ([2.9, 2.45, 1.75], [2.95, 3.3, 0.9], 35), "desk": ([2.45, 1.45, 1.55], [3.95, 2.05, 0.55], 30),
    "bed": ([2.35, 1.75, 1.55], [0.55, 3.1, 0.55], 30), "lamp": ([1.0, 2.3, 1.3], [1.29, 3.35, 0.82], 45), "window": ([2.6, 2.0, 1.5], [4.3, 2.0, 1.5], 30), "top": ([2.1, -2.2, 5.2], [2.1, 2.0, 0.3], 28),
    "front": ([2.1, -3.2, 2.3], [2.1, 2.2, 0.9], 28), "shelf": ([2.0, 2.3, 1.25], [3.4, 0.15, 0.9], 28),
    "tap": ([1.95, 2.95, 1.42], [2.08, 3.45, 1.12], 55), "sink": ([1.75, 2.75, 1.6], [2.1, 3.3, 0.9], 35),
}

PASS_THROUGH = ("screw", "bolt", "pin", "hinge", "cable", "stem", "stand", "foot", "waste", "trap", "riser", "aerator", "cartridge",
                "handle", "kettle", "spider", "rail", "arm",          # parts whose job is to pass into another (joints, cables, prints)
                "weld bead", "shank", "washer", "hex nut", "piston rod")                 # fused metal, and the fastener parts that pass through a stack by design (heads stay judged)

# MEASURED-GAP CONSTANTS (20 Dec 2026, the flange_joint make round).
# CLASH_INSET_M: the exact-clash gate's touching tolerance - every polygon is inset this far along its own
# normal before the BVH overlap, so parts that sit face on face are not reported as clashes. ORIGIN: the
# owner's S1c rule "touching parts are not clashes" (0.6 mm = twice the hub-band chord sag of a 48-gon at
# r 100). It is NOT a contact tolerance: until 20 Dec the declared-contact loop ALSO subtracted 0.6 mm from a
# distance taken against this inset BVH, so a 1.0 mm radial clearance read 0.4 or 1.6. Measured gaps are now
# taken against the TRUE surface (inset 0) with nothing subtracted.
# CONTACT_MIN_POINTS: every part cloud fed to a measured gap keeps at least this many samples (every vertex
# of every polygon + every face centre, evenly subsampled, deterministic) - the old cloud was the first 250
# polys (one lathe band) and read a seated head as 29 mm off its flange.
CLASH_INSET_M = 0.0006
CONTACT_MIN_POINTS = 2000

# THE DECLARED-PAIR SAMPLER: one pure function, exec'd into the session library AND into the wrong-copy test
# (tests/test_make_declared_sampler.py) so both run the SAME code. `tree.find_nearest(p)` is the
# mathutils.bvhtree.BVHTree contract (co, normal, index, dist); `vec` builds the point (mathutils.Vector in
# the session, tuple in the test). Both directions are measured and the minimum is reported with its two points.
# THE FACE-SIDE PROOF's checker (owner 23:3x): the SAME source is exec'd into the session library
# (at __FACE__) and into tests/test_isa_face_side.py. Points in mm, world, at the pack's rest.
_FACE_SRC = '''
def face_side_check(pts_mm, r_lo_mm, r_hi_mm, axis, side, tol_mm):
    # A declared feature band r_lo..r_hi (radial about the part's lathe axis = the centre of its
    # realized extent) against the part's own extent along `axis`. The band must REACH the declared
    # end (its extreme there within tol_mm of the part's) and must STAND PROUD of everything beyond
    # r_hi (the witness band's extreme at least tol_mm short of the declared end). ok=False = violation.
    import numpy as np
    P = np.asarray(pts_mm, dtype=np.float64).reshape(-1, 3)
    i = "XYZ".index(axis)
    others = [k for k in range(3) if k != i]
    c = (P.min(0) + P.max(0)) / 2.0
    r = np.sqrt(((P[:, others] - c[others]) ** 2).sum(1))
    # the band's edges carry the tolerance as a margin: a lathe vertex ON r_hi never leaks into the witness
    band = P[(r >= r_lo_mm - tol_mm) & (r <= r_hi_mm + tol_mm)]
    wit = P[r > r_hi_mm + tol_mm]
    p_lo, p_hi = float(P[:, i].min()), float(P[:, i].max())
    end = p_hi if side == "+" else p_lo
    a = axis.lower()
    def ext(Q):
        if not len(Q):
            return None, None
        return float(Q[:, i].min()), float(Q[:, i].max())
    b_lo, b_hi = ext(band)
    w_lo, w_hi = ext(wit)
    res = {"part_ext_mm": [round(p_lo, 3), round(p_hi, 3)],
           "band_ext_mm": None if b_lo is None else [round(b_lo, 3), round(b_hi, 3)],
           "witness_ext_mm": None if w_lo is None else [round(w_lo, 3), round(w_hi, 3)],
           "n_band": int(len(band)), "n_witness": int(len(wit)), "ok": False, "why": None}
    if b_lo is None:
        res["why"] = "no realized band: no vertex or face centre at r %g..%g mm" % (r_lo_mm, r_hi_mm)
        return res
    b_end = b_hi if side == "+" else b_lo
    reach = abs(b_end - end)
    res["reach_mm"] = round(reach, 3)
    if reach > tol_mm:
        res["why"] = "the band reaches %s %.3f but the part's %s end is %s %.3f (%.3f mm short)" % (
            a, b_end, side, a, end, reach)
        return res
    if w_lo is None:
        res["why"] = "no material beyond r %g mm: the band is the whole disc, not a raised face" % r_hi_mm
        return res
    w_end = w_hi if side == "+" else w_lo
    step = (end - w_end) if side == "+" else (w_end - end)
    res["step_mm"] = round(step, 3)
    if step < tol_mm:
        res["why"] = ("the material beyond r %g mm also reaches the %s end (%s %.3f): flat face there, "
                      "the band is not raised at its declared end" % (r_hi_mm, side, a, w_end))
        return res
    res["ok"] = True
    return res
'''

_SAMPLER_SRC = '''
def declared_pair_gap(cloud_a, cloud_b, tree_a, tree_b, vec):
    """Nearest TRUE surface distance (m) between two part clouds, measured in BOTH directions.
    Returns (gap_m, point_on_a, point_on_b) or None when neither tree answers."""
    best = None
    for src, tree in ((cloud_a, tree_b), (cloud_b, tree_a)):
        for p in src:
            hit = tree.find_nearest(vec((float(p[0]), float(p[1]), float(p[2]))))   # mathutils.Vector takes ONE sequence
            if hit is None or hit[0] is None:
                continue
            d = float(hit[3])
            if best is None or d < best[0]:
                best = (d, (float(p[0]), float(p[1]), float(p[2])),
                        (float(hit[0][0]), float(hit[0][1]), float(hit[0][2])))
    return best
'''

# The session library: exec'd ONCE into bpy.app.driver_namespace["make_cache"] and kept alive in Blender for the
# whole session. make_build / make_set / make_measure are the reusable functions both commands are built on.
_LIB = '''
import bpy, importlib
from mathutils.bvhtree import BVHTree
SCENE = __SCENE__
PASS = __PASS__
__SAMPLER__
__FACE__

def _make_reload():
    import nodekit.graph
    importlib.reload(nodekit.graph)          # the base first: every changed module is reloaded, never a stale copy (the cache lives in nodekit.graph)
    import nodekit.assembly
    importlib.reload(nodekit.assembly)
    import nodekit.verbs
    importlib.reload(nodekit.verbs)          # the verb layer (SLICE 1) sits on the base and feeds the corpus
    import corpus
    importlib.reload(corpus)
    import corpus.room_lived_in as _room
    importlib.reload(_room)


def _make_chair_prog():
    """`chair` has no corpus module of its own: it is composed here from corpus.room_lived_in's verbs."""
    import corpus.room_lived_in as R
    from nodekit.graph import Graph
    from nodekit.assembly import Assembly
    R.ASSEMBLIES.clear()
    Assembly._counter = 1
    M = {"metal": R._mat("RK Brushed steel", (0.75, 0.75, 0.76), 0.35, metal=1.0),
         "wool": R._mat("RK Wool", (0.30, 0.36, 0.45), 0.95, bump=0.2),
         "dark": R._mat("RK Dark", (0.08, 0.08, 0.09), 0.5)}
    g = Graph("chair", modifier=True, description="a chair: four legs, rails, a seat on bracket plates and screws, two uprights, a backrest")
    a = Assembly("chair")
    leg, rail, plate, bolt = 0.03, (0.02, 0.03), (0.05, 0.05, 0.004), 0.005
    lx, ly, lh = 0.19, 0.19, 0.43
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.add("chair leg %s %s" % ("left" if sx < 0 else "right", "back" if sy < 0 else "front"), None, (leg, leg, lh), loc=(sx * lx, sy * ly, lh / 2))
    rz = lh / 2 - 0.015
    a.attach("chair rail back", None, (2 * lx - leg, rail[0], rail[1]), to="chair leg left back", face="right", offset=(0.0, rz))
    a.attach("chair rail front", None, (2 * lx - leg, rail[0], rail[1]), to="chair leg left front", face="right", offset=(0.0, rz))
    a.attach("chair rail left", None, (rail[0], 2 * ly - leg, rail[1]), to="chair leg left back", face="front", offset=(0.0, rz))
    a.attach("chair rail right", None, (rail[0], 2 * ly - leg, rail[1]), to="chair leg right back", face="front", offset=(0.0, rz))
    a.attach("chair seat", None, (0.44, 0.44, 0.03), to="chair rail back", face="top", offset=(0.0, ly))
    for sx in (-1, 1):
        for sy in (-1, 1):
            nm = "%s %s" % ("left" if sx < 0 else "right", "back" if sy < 0 else "front")
            a.attach("chair bracket " + nm, None, plate, to="chair seat", face="bottom",
                     offset=(sx * (lx - leg / 2 - plate[0] / 2), sy * (ly - leg / 2 - plate[1] / 2)))
            for bx in (-1, 1):
                for by in (-1, 1):
                    a.attach("chair bracket screw %s %+d%+d" % (nm, bx, by), None, (2 * bolt, 2 * bolt, 0.004),
                             to="chair bracket " + nm, face="bottom", offset=(bx * 0.015, by * 0.015))
    for sx in (-1, 1):
        nm = "left" if sx < 0 else "right"
        a.attach("chair upright base plate " + nm, None, (0.06, 0.06, 0.004), to="chair seat", face="top", offset=(sx * lx, ly))
        a.attach("chair upright " + nm, None, (leg, leg, 0.44), to="chair upright base plate " + nm, face="top")
        a.attach("chair upright end cap " + nm, None, (leg, leg, 0.004), to="chair upright " + nm, face="top")
    a.attach("chair backrest", None, (0.44, 0.03, 0.26), to="chair upright left", face="front", offset=(lx, 0.14))
    for i, sx in enumerate((-1, 1)):
        for j, dz in enumerate((-0.06, 0.06)):
            a.attach("chair backrest screw %d-%d" % (i, j), None, (2 * bolt, 0.004, 2 * bolt), to="chair backrest", face="front", offset=(sx * lx, dz))
    for prt in a.parts:                      # draw every part at the centre the assembly computed
        n, c = prt.name, tuple(prt.bbox.centre)
        if n.startswith("chair rail"):
            prt.geo = R.box(g, n, (2 * lx - leg, rail[0], rail[1]) if ("back" in n or "front" in n) else (rail[0], 2 * ly - leg, rail[1]), c, mat=M["metal"])
        elif n == "chair seat":
            prt.geo = R.box(g, n, (0.44, 0.44, 0.03), c, mat=M["wool"])
        elif "screw" in n:
            prt.geo = R.cyl(g, n, bolt, 0.004, c, rot=(90, 0, 0) if "backrest" in n else (0, 0, 0), mat=M["metal"], verts=10)
        elif "bracket" in n:
            prt.geo = R.box(g, n, plate, c, mat=M["metal"])
        elif "base plate" in n:
            prt.geo = R.box(g, n, (0.06, 0.06, 0.004), c, mat=M["metal"])
        elif "end cap" in n:
            prt.geo = R.box(g, n, (leg, leg, 0.004), c, mat=M["dark"])
        elif "upright" in n:
            prt.geo = R.box(g, n, (leg, leg, 0.44), c, mat=M["metal"])
        elif n == "chair backrest":
            prt.geo = R.box(g, n, (0.44, 0.03, 0.26), c, mat=M["wool"])
        else:
            prt.geo = R.box(g, n, (leg, leg, lh), c, mat=M["metal"])
    geo = a.geometry(g)                      # stamps the "part" INT attribute, join, place in the room, output
    placed = R._place(g, "chair placed", geo, loc=(2.0, 1.9, 0.02))
    g.output("Geometry", "GEOMETRY", placed)
    tree = g.finish()
    R.ASSEMBLIES.clear()
    return {"tree": tree, "mesh": None, "feed": None, "assembly": R._Report(a.check(), dict(a.part_index)), "views": None}


def make_wipe():
    """S1c: the worker scene is wiped of previous programs before each build, so the sheets
    frame ONLY the current object (cameras/lights kept for the render)."""
    keep = {"CAMERA", "LIGHT"}
    gone = 0
    for ob in list(bpy.data.objects):
        if ob.type not in keep:
            bpy.data.objects.remove(ob, do_unlink=True)
            gone += 1
    try:
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive_all=True)
    except Exception:
        pass
    return gone


def make_build(program):
    """Reload every module a round may have changed, build, replace the object in place, cache the round."""
    ns = bpy.app.driver_namespace.setdefault("make_cache", {})
    wiped = make_wipe()
    _make_reload()
    try:
        mod = importlib.import_module("corpus." + program)
        importlib.reload(mod)
        prog = mod.build()
        views = getattr(mod, "VIEWS", None)
    except ModuleNotFoundError:
        if program != "chair":
            raise
        prog = _make_chair_prog()            # the chair lives in corpus.room_lived_in
        views = prog.get("views")
    scene = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scene
    tree = prog["tree"]
    old = bpy.data.objects.get(program)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    if hasattr(tree, "is_modifier"):
        tree.is_modifier = True
    host = prog.get("mesh")
    ob = bpy.data.objects.new(program, host if host is not None else bpy.data.meshes.new(program))
    scene.collection.objects.link(ob)
    ob.modifiers.new(program, "NODES").node_group = tree
    scene.frame_set(1)
    asm = prog.get("assembly")
    merged = {}
    import corpus.room_lived_in as _room_
    for _a in getattr(_room_, "ASSEMBLIES", []):          # every assembly of the program, not only the top one: the shared families are stamped in their own
        merged.update(getattr(_a, "part_index", {}) or {})
    if asm is not None:
        merged.update(getattr(asm, "part_index", {}) or {})
    ns[program] = {"idx_map": merged, "assembly": asm,
                   "declared_contacts": prog.get("declared_contacts") or [],
                   "views": views, "tree": tree.name, "nodes": len(tree.nodes), "obj": program,
                   "declared_floats": prog.get("declared_floats") or [],
                   "chain_x_max": prog.get("chain_x_max"),
                   "chain_gate": prog.get("chain_gate") or {},
                   "declared_axis": prog.get("declared_axis") or {},
                   "bore_frames": prog.get("bore_frames") or {},
                   "pin_frames": prog.get("pin_frames") or [],
                   "profile_gate": prog.get("profile_gate") or {},
                   "face_proofs": prog.get("face_proofs") or {},
                   "contact_tol_mm": float(prog.get("contact_tol_mm") or 0.1),
                   "wiped": wiped}
    ns["current"] = program
    return {"tree": tree.name, "nodes": len(tree.nodes), "views": views, "obj": program,
            "wiped": wiped}


def make_set(values):
    """Set the GN modifier's inputs BY NAME; unknown names are reported, not refused."""
    ns = bpy.app.driver_namespace.setdefault("make_cache", {})
    ob = bpy.data.objects.get(ns[ns["current"]]["obj"])
    ng = ob.modifiers[0].node_group
    done = {}
    for item in ng.interface.items_tree:
        if getattr(item, "in_out", None) == "INPUT" and item.name in values:
            val = float(values[item.name])
            try:                                   # Blender 5.3: modifier inputs live in modifier.properties.inputs.<identifier>.value
                sock = getattr(ob.modifiers[0].properties.inputs, item.identifier)
                sock.value = val
            except AttributeError:                # Blender 4.x: modifier["Socket_N"]
                ob.modifiers[0][item.identifier] = val
            done[item.name] = val
    bpy.context.view_layer.update()
    return {"set": done, "missing": sorted(k for k in values if k not in done)}


def make_measure(shell=None, watch=None, sector=None):
    """Census of the evaluated mesh per part (+ outside-shell and exact BVH clash); watch = None or name tokens.
    sector = "x0,x1,y0,y1,z0,z1": the exact clash test runs ONLY on the polygons inside that box (one sector of a
    repeated assembly: every part type meets every other there once), while the census counts everything. Instances
    stay instances in the live scene and are realized HERE, in the measurement copy. The census is vectorized
    (numpy foreach_get): 300k faces in tens of milliseconds instead of a per-polygon Python loop."""
    import numpy as np, time as _time
    T = {"n_poly": 0}
    _t = _time.time()
    ns = bpy.app.driver_namespace.setdefault("make_cache", {})
    ent = ns[ns["current"]]
    ob = bpy.data.objects.get(ent["obj"])
    scene = bpy.data.scenes.get(SCENE) or bpy.context.scene
    scene.frame_set(1)
    vl = next((v for v in scene.view_layers if ob.name in v.objects), scene.view_layers[0])   # the depsgraph of the layer that HOLDS the object
    # Instances are realized by Blender itself through a temporary Realize Instances modifier: in a headless worker
    # new_from_object(..., depsgraph=) returns only the realized faces and drops every instance (measured, 5.3).
    rt = bpy.data.node_groups.get("measure realize")
    if rt is None:
        rt = bpy.data.node_groups.new("measure realize", "GeometryNodeTree")
        rt.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        rt.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        gi = rt.nodes.new("NodeGroupInput"); go = rt.nodes.new("NodeGroupOutput"); ri = rt.nodes.new("GeometryNodeRealizeInstances")
        rt.links.new(gi.outputs[0], ri.inputs[0]); rt.links.new(ri.outputs[0], go.inputs[0])
    mr = ob.modifiers.new("measure realize", "NODES"); mr.node_group = rt
    scene.frame_set(1)
    dg = vl.depsgraph
    ev = ob.evaluated_get(dg)
    made = None
    try:
        made = bpy.data.meshes.new_from_object(ev)
    except Exception:
        made = None
    ob.modifiers.remove(mr)
    me = made if (made is not None and len(made.polygons)) else ev.to_mesh()
    T["realize_s"] = round(_time.time() - _t, 2); _t = _time.time()
    mats = [m.name if m else "" for m in ev.data.materials]
    part_attr = me.attributes.get("part")
    idx_map = ent["idx_map"]
    want = [t.lower() for t in watch] if watch else None
    sec = [float(x) for x in sector.split(",")] if sector else None
    n_poly, n_vert, n_loop = len(me.polygons), len(me.vertices), len(me.loops)
    census, outside, exact = {}, {}, []
    tm = None
    if n_poly:
        co = np.empty(n_vert * 3, dtype=np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        ls = np.empty(n_poly, dtype=np.int32); me.polygons.foreach_get("loop_start", ls)
        lt = np.empty(n_poly, dtype=np.int32); me.polygons.foreach_get("loop_total", lt)
        mi = np.empty(n_poly, dtype=np.int32); me.polygons.foreach_get("material_index", mi)
        lv = np.empty(n_loop, dtype=np.int32); me.loops.foreach_get("vertex_index", lv)
        first_v = lv[ls]
        _loop_verts = co[lv]; _ends = np.append(ls[1:], n_loop)          # per polygon: min / max over ALL its vertices (DEFECT 5)
        poly_min = np.minimum.reduceat(_loop_verts, ls, axis=0) if n_poly else np.zeros((0, 3))
        poly_max = np.maximum.reduceat(_loop_verts, ls, axis=0) if n_poly else np.zeros((0, 3))
        # THE GATE TRIANGLES: Blender's own loop_triangles (ear-clip tessellation). A bmesh fan
        # across an annulus ngon cuts across the hole and phantoms rays and clashes; loop_triangles
        # is hole-safe and is the exact tessellation the gates must see.
        me.calc_loop_triangles()
        n_tri = len(me.loop_triangles)
        T["tris"] = n_tri
        co2 = co
        twin_ok = True
        lt_loops = np.empty(n_tri * 3, dtype=np.int32); me.loop_triangles.foreach_get("loops", lt_loops)
        tri_v = lv[lt_loops].reshape(n_tri, 3)          # vertex indices per triangle
        fv2 = tri_v[:, 0]
        pa2 = np.empty(n_vert, dtype=np.int32)
        part_attr2 = me.attributes.get("part")
        if part_attr2 is not None and len(part_attr2.data) == n_vert:
            part_attr2.data.foreach_get("value", pa2)
        else:
            pa2[:] = 0
        pv2 = pa2[fv2]
        if part_attr is not None and len(part_attr.data) == n_vert:
            pa = np.empty(n_vert, dtype=np.int32); part_attr.data.foreach_get("value", pa)
            pv = pa[first_v]
            known = np.isin(pv, list(idx_map.keys()))
            keys_idx = np.where(known, pv, -1)              # -1 = unlabelled: falls back to the material name
        else:
            pv = np.zeros(n_poly, dtype=np.int32); keys_idx = np.full(n_poly, -1)
        names = {}
        for k, name in idx_map.items():
            names[k] = name
        mat_of = np.array([mats[i] if i < len(mats) else "?" for i in mi])
        combos = {}
        for j in range(n_poly):
            key = names.get(int(keys_idx[j])) if keys_idx[j] >= 0 else mat_of[j]
            combos.setdefault(key, []).append(j)
        known2 = np.isin(pv2, list(idx_map.keys()))
        tri_key = np.array([names.get(int(k)) if int(k) >= 0 else "?" for k in np.where(known2, pv2, -1)], dtype=object)
        poly_of_loop = np.repeat(np.arange(n_poly, dtype=np.int32), lt)
        loop_verts = co[lv]
        inside = None
        inside2 = None
        if sec is not None:
            vx = co[first_v]
            inside = (vx[:, 0] >= sec[0]) & (vx[:, 0] <= sec[1]) & (vx[:, 1] >= sec[2]) & (vx[:, 1] <= sec[3]) & (vx[:, 2] >= sec[4]) & (vx[:, 2] <= sec[5])
            vx2 = co2[fv2]
            inside2 = (vx2[:, 0] >= sec[0]) & (vx2[:, 0] <= sec[1]) & (vx2[:, 1] >= sec[2]) & (vx2[:, 1] <= sec[3]) & (vx2[:, 2] >= sec[4]) & (vx2[:, 2] <= sec[5])
        if shell is not None:
            ok = (co[:, 0] >= shell[0] - 1e-4) & (co[:, 0] <= shell[1] + 1e-4) & (co[:, 1] >= shell[2] - 1e-4) & (co[:, 1] <= shell[3] + 1e-4) & (co[:, 2] >= shell[4] - 1e-4) & (co[:, 2] <= shell[5] + 1e-4)
            vout = ~ok
            poly_out = np.zeros(n_poly, dtype=np.int64)
            np.add.at(poly_out, poly_of_loop, vout[lv].astype(np.int64))
        census_geo = {}
        cos = {}
        for key, js in combos.items():
            if want is not None and not any(t in key.lower() for t in want):
                continue
            jsa = np.array(js)
            d = census.setdefault(key, [0, 9, -9, 9, -9, 9, -9])
            d[0] += int(len(jsa))
            # DEFECT 5 (21 Dec): the bounds read each polygon's FIRST vertex only, so a slanted band whose
            # foot vertices are never first (a plate's foot ring) measured 4 mm high and failed the floor
            # gate. Every vertex of every polygon counts now.
            pmin = poly_min[jsa]; pmax = poly_max[jsa]
            d[1], d[2] = min(d[1], float(pmin[:, 0].min())), max(d[2], float(pmax[:, 0].max()))
            d[3], d[4] = min(d[3], float(pmin[:, 1].min())), max(d[4], float(pmax[:, 1].max()))
            d[5], d[6] = min(d[5], float(pmin[:, 2].min())), max(d[6], float(pmax[:, 2].max()))
            if shell is not None:
                n_out = int(poly_out[jsa].sum())
                if n_out:
                    outside[key] = n_out
            if key and key != "?" and not key.startswith("RK ") and twin_ok:   # the gates judge TRIANGLES
                sel2 = np.where(tri_key == key)[0]
                if inside2 is not None:
                    sel2 = sel2[inside2[sel2]]
                if len(sel2):
                    census_geo[key] = tri_v[sel2].tolist()
                    cos[key] = co   # world vertex array kept alive for the profile rays
    T["census_s"] = round(_time.time() - _t, 2); _t = _time.time()
    keys = [k for k in census_geo if census_geo[k] and not any(t in k.lower() for t in PASS)]   # PASS = the lib's name (the host module calls it PASS_THROUGH)
    T["keys"] = len(keys); T["sector_polys"] = int(sum(len(v) for v in census_geo.values()))
    bvhs = {}

    def bvh(k, inset=__CLASH_INSET__):
        if (k, inset) not in bvhs:
            verts = []
            tris = []
            face_of = []
            for fi, p in enumerate(census_geo[k]):    # every polygon inset along its own normal (the clash
                vs = [me.vertices[i].co.copy() for i in p]   # gate's CLASH_INSET_M: touching parts are not
                n = (vs[1] - vs[0]).cross(vs[2] - vs[0]).normalized() if len(vs) >= 3 else None   # clashes). NGONs are
                base = len(verts)
                verts.extend([v - n * inset for v in vs] if n is not None else vs)
                for t in range(1, len(vs) - 1):          # FAN triangulated: FromPolygons with raw ngons
                    tris.append([base, base + t, base + t + 1])  # reports bbox false positives (a 48-gon
                    face_of.append(fi)                   # lathe band spans the whole hub)
            bvhs[(k, inset)] = (BVHTree.FromPolygons(verts, tris, all_triangles=True), face_of)
        return bvhs[(k, inset)]

    for i, ka in enumerate(keys):
        a = census[ka][1:7]
        for kb in keys[i + 1:]:
            b = census[kb][1:7]
            d = [min(a[1 + 2 * j], b[1 + 2 * j]) - max(a[2 * j], b[2 * j]) for j in range(3)]
            if min(d) <= 0.0005:
                continue
            # (20 Dec 2026: the former "nested boxes are skipped" rule is gone: a part buried inside another is
            #  BVH-tested like any other; it hid pins inside blocks.)
            dc = ent.get("declared_contacts") or []   # contact-by-construction pairs: the mating
            clr = {frozenset((str(a), str(b))) for a, b, g in (ent.get("declared_floats") or []) if float(g) > 0.0}
            bases = {ka.split(": ", 1)[-1], kb.split(": ", 1)[-1]}   # surfaces coincide by design; their
            if any(bases == pair for pair in dc) and bases not in clr:   # contact is proven by the float probe; a
                continue                      # CLEARANCE pair (declared gap > 0) is never exempt: it is BVH-tested
            bva, face_of_a = bvh(ka)
            bvb, face_of_b = bvh(kb)
            pairs = bva.overlap(bvb)
            n = len(pairs)
            T["overlaps"] = T.get("overlaps", 0) + 1
            if n:                                  # the centroid of the clashing faces of the first part: WHERE it pierces
                import mathutils
                c = mathutils.Vector((0.0, 0.0, 0.0))
                for i, _ in pairs[:400]:
                    c += me.vertices[census_geo[ka][face_of_a[i]][0]].co
                c /= max(1, len(pairs[:400]))
                samples = []
                for i, _ in pairs:                 # where the first few clashing faces of the first part are (one per instance, deduplicated by 2 cm)
                    p0 = me.vertices[census_geo[ka][face_of_a[i]][0]].co
                    if all((p0 - q).length > 0.02 for q in samples):
                        samples.append(p0.copy())
                    if len(samples) >= 4:
                        break
                exact.append([ka, kb, n, [round(c.x, 3), round(c.y, 3), round(c.z, 3)], [[round(q.x, 3), round(q.y, 3), round(q.z, 3)] for q in samples]])
    T["pairs_s"] = round(_time.time() - _t, 2); _t = _time.time()
    # THE FLOATING GATE (numpy port of float_probe.py): per part, the minimum distance to the nearest OTHER
    # part - sampled loop vertices (<=400) + face centres (<=800), cKDTree where scipy exists, else the same
    # kernel as one batched numpy distance sweep. gap > 1 mm = floating, declared seat pairs exempted.
    floating = {}
    near = {}
    declared = ent.get("declared_floats") or []
    try:
        from scipy.spatial import cKDTree as _KD
        kernel = "ckdtree"
    except Exception:
        _KD = None
        kernel = "numpy"
    import mathutils as _mu
    pts = {}
    for k, polys in census_geo.items():
        if not polys:
            continue
        box = census.get(k)
        arr = np.asarray(polys, dtype=np.int64)
        idx = np.unique(arr.reshape(-1))            # EVERY vertex of the part (all of its polys), sorted = deterministic
        ctr = co[arr].mean(axis=1)                  # EVERY face centre
        cloud = np.vstack([co[idx], ctr])
        if len(cloud) > __MIN_POINTS:               # even subsample: every k-th sample so >= __MIN_POINTS remain
            cloud = cloud[::max(1, len(cloud) // __MIN_POINTS)]
        if box is not None and len(box) >= 7:      # EVERY sample (verts AND face centres) must sit inside
            lo = np.array([box[1], box[3], box[5]]) - 0.002   # the part's own census box: a sample outside
            hi = np.array([box[2], box[4], box[6]]) + 0.002   # it was mis-attributed to this part
            cloud = cloud[(cloud >= lo).all(1) & (cloud <= hi).all(1)]
        if len(cloud):
            pts[k] = cloud
    names = sorted(pts)
    for a in names:                                # ONE vectorized sweep per part: min distance to the UNION
        others = [pts[b] for b in names if b != a] # of the other clouds via |x-y|^2 = |x|^2+|y|^2-2x.y
        bnd = np.cumsum([0] + [len(o) for o in others])   # (one GEMM per part - no per-pair Python loops)
        if not len(bnd) or bnd[-1] == 0:
            # DEFECT 4 (21 Dec): a lone part is held by the FLOOR, which the floor gate measures; calling it
            # floating because there is no other part made every single-part asset fail the round.
            near[a] = {"nearest": None, "gap_mm": 9999.0, "lone": True}
            continue
        ob = np.vstack(others)
        d2 = np.maximum((ob * ob).sum(1)[None, :] - 2.0 * (pts[a] @ ob.T) + (pts[a] * pts[a]).sum(1)[:, None], 0.0)
        r, c = np.unravel_index(int(np.argmin(d2)), d2.shape)
        ia = int(np.searchsorted(bnd, int(c), "right") - 1)
        near[a] = {"nearest": [b for b in names if b != a][ia], "gap_mm": round(float(np.sqrt(d2[r, c])) * 1000.0, 2)}

    def _box_gap(ka, kb):                          # min box-to-box distance (m): a lower bound on any surface gap
        a, b = census[ka][1:7], census[kb][1:7]
        return float(np.sqrt(sum(max(0.0, a[2 * j] - b[1 + 2 * j], b[2 * j] - a[1 + 2 * j]) ** 2 for j in range(3))))
    for a, rec in near.items():
        if rec.get("lone"):
            continue                               # DEFECT 4: held by the floor, judged by the floor gate
        dec = next((dg for da, db, dg in declared
                    if {da, db} == {a.split(": ", 1)[-1], rec["nearest"].split(": ", 1)[-1]}
                    and rec["gap_mm"] <= dg * 1000.0 + 1.0), None)
        if rec["gap_mm"] > 1.0 and dec is None:   # the cloud sweep is a SAMPLE: before calling a part floating,
            best = None                           # re-measure it against every part whose census box lies within
            for b in names:                       # its coarse gap: TRUE surface distance, both directions
                if b == a or _box_gap(a, b) * 1000.0 > rec["gap_mm"] + 1.0:
                    continue
                m = declared_pair_gap(pts[a], pts[b], bvh(a, 0.0)[0], bvh(b, 0.0)[0], _mu.Vector)
                if m is not None and (best is None or m[0] < best[0]):
                    best = (m[0], b)
            if best is not None:
                rec = near[a] = {"nearest": best[1], "gap_mm": round(best[0] * 1000.0, 2)}
            if rec["gap_mm"] > 1.0:              # declared CONTACT pairs are measured below, not skipped:
                floating[a] = rec                 # a claim that does not touch FAILS
    # S1c OWNER RULE: a declared contact is a CLAIM that must be MEASURED - every declared pair
    # reports its realized gap and FAILS the round if gap > 1 mm (a declared seat keeps its own
    # tolerance: gap <= declared_mm + 1.0). Skipping is forbidden. The gap is the TRUE surface
    # distance (BVH find_nearest over the partner's samples): a pin sitting in its bore measures
    # ~0 even where the coarse polygon phases differ (a cloud-to-cloud GEMM would report the
    # 24-gon chord, not the contact).
    contacts_rep = {}
    contact_failures = []
    pin_frames = set(ent.get("pin_frames") or [])
    bare = {k.split(": ", 1)[-1]: k for k in pts}
    for pair in ent.get("declared_contacts") or []:
        a, b = sorted(pair)
        ka, kb = bare.get(a), bare.get(b)
        if ka is None or kb is None or ka not in census_geo or kb not in census_geo:
            contacts_rep[a + "|" + b] = {"gap_mm": None, "ok": False, "why": "no realized cloud"}
            contact_failures.append([a, b, None])
            continue
        # the TRUE surface distance (no inset, no subtraction): whole clouds of both parts, both directions
        bva, _fa = bvh(ka, 0.0)
        bvb, _fb = bvh(kb, 0.0)
        m = declared_pair_gap(pts[ka], pts[kb], bva, bvb, _mu.Vector)
        g = None if m is None else round(m[0] * 1000.0, 3)
        near_mm = None if m is None else [[round(float(x) * 1000.0, 3) for x in m[1]],
                                          [round(float(x) * 1000.0, 3) for x in m[2]]]
        dg = next((float(dgn) for da, db, dgn in declared if {da, db} == {a, b}), None)
        # the tolerance is PACK-DECLARED (nm clr_tol, default 0.1 mm): a declared seat must read its
        # gap within +-tol; a contact-by-construction pair (no seat number) must read <= tol
        ctol = float(ent.get("contact_tol_mm") or 0.1)
        ok = (g is not None and (abs(g - dg) <= ctol if dg is not None else g <= ctol))
        # a pin-mediated pair (both parts bored at a frame that carries a synthesized pin) proves
        # its contact THROUGH the pin: the pin<->part pairs are the measured claims; the pair's own
        # clearance is the joint's designed play, reported, not failed.
        bf = ent.get("bore_frames") or {}
        mediated = bool(pin_frames) and bool(
            set(bf.get(a, [])) & set(bf.get(b, [])) & pin_frames)
        contacts_rep[a + "|" + b] = {"gap_mm": g, "ok": bool(ok or mediated), "declared_seat_mm": dg,
                                     "nearest_mm": near_mm, "tol_mm": ctol,
                                     "pin_mediated": bool(mediated and not ok)}
        if not ok and not mediated:
            contact_failures.append([a, b, g])
    # THE SEATS (owner 20 Dec law: a declared contact is a CLAIM that must be MEASURED): every `fl A B gap`
    # seat pair reports its realized gap (whole clouds, both directions, true surface) and FAILS when it reads
    # more than 0.5 mm off its declared seat. Until 20 Dec a seat only exempted a part from the floating gate.
    seats = {}
    seat_failures = []
    for da, db, dgn in declared:
        ka, kb = bare.get(da), bare.get(db)
        key = da + "|" + db
        if ka is None or kb is None or ka not in census_geo or kb not in census_geo:
            seats[key] = {"gap_mm": None, "seat_mm": dgn, "ok": False, "why": "no realized cloud"}
            seat_failures.append([da, db, None])
            continue
        m = declared_pair_gap(pts[ka], pts[kb], bvh(ka, 0.0)[0], bvh(kb, 0.0)[0], _mu.Vector)
        g = None if m is None else round(m[0] * 1000.0, 3)
        ok = g is not None and abs(g - float(dgn)) <= 0.5
        seats[key] = {"gap_mm": g, "seat_mm": dgn, "ok": bool(ok)}
        if not ok:
            seat_failures.append([da, db, g])
    T["float_s"] = round(_time.time() - _t, 2)
    T["float_kernel"] = kernel
    T["cloud_z"] = {k: [round(float(pts[k][:, 2].min()), 3), round(float(pts[k][:, 2].max()), 3)] for k in names}
    T["float_declared"] = len(declared)
    if tm is not None:
        bpy.data.meshes.remove(tm)
    if made is not None and me is made:
        bpy.data.meshes.remove(me)
    else:
        ev.to_mesh_clear()
    asm = ent["assembly"]
    # THE AXIS GATE (S1c): per declared-axis part, the realized census extents must show the
    # longest symmetric extent pair ABOUT the declared axis (a hub about +X: y/z spans equal
    # and larger than the x span). Reported per state; ok=False = a violation.
    axis = {}
    dax = ent.get("declared_axis") or {}
    bare_keys = {k.split(": ", 1)[-1]: k for k in census}
    for part, axname in dax.items():
        box = census.get(bare_keys.get(part))
        if box is None or len(box) < 7:
            axis[part] = {"declared": axname, "ok": False, "why": "no realized census row"}
            continue
        ext = [box[2] - box[1], box[4] - box[3], box[6] - box[5]]
        i = "XYZ".index(axname[1])
        others = [e for k, e in enumerate(ext) if k != i]
        axis[part] = {"declared": axname, "extents_mm": [round(e * 1000.0, 1) for e in ext],
                      "ok": bool(ext[i] <= min(others) + 1e-6 and min(others) > 1e-6)}
    # THE PROFILE GATE (S1c): realized axial extent per radial band vs the pack's profile (2 mm)
    profile = {}
    pgate = ent.get("profile_gate") or {}
    if pgate:
        import mathutils
        for part, pg in pgate.items():
            tris = census_geo.get(bare_keys.get(part)) or []
            rows = []
            if tris:
                p0 = mathutils.Vector(pg["p0"])
                di = "XYZ".index(pg["axis"][1])
                dv = [0.0, 0.0, 0.0]
                dv[di] = 1.0 if pg["axis"][0] == "+" else -1.0
                d = mathutils.Vector(dv)
                side = mathutils.Vector((0.0, 0.0, 1.0)) if abs(dv[2]) < 0.9 else mathutils.Vector((1.0, 0.0, 0.0))
                rdir = d.cross(side).normalized()
                # exact ray-triangle intersections (Moller-Trumbore, vectorized) against the part's
                # own realized triangles: at each probe radius the axial crossings of the outline
                # are a SET, compared elementwise against the pack's declared crossings (2 mm)
                vco = cos.get(bare_keys.get(part))
                tris_idx = census_geo[k]
                tri = np.array([[vco[i] for i in p] for p in tris_idx], dtype=np.float64)  # (n,3,3)
                e1 = tri[:, 1] - tri[:, 0]
                e2 = tri[:, 2] - tri[:, 0]
                pv = np.cross(np.array(dv), e2)
                det = (e1 * pv).sum(1)
                okd = np.abs(det) > 1e-12
                for b in pg["bands"]:
                    r = b["r_mm"] / 1000.0
                    o = np.array(p0) + np.array(rdir) * r - np.array(dv) * 10.0
                    tv = o - tri[:, 0]
                    u = (tv * pv).sum(1) / np.where(okd, det, 1.0)
                    qv = np.cross(tv, e1)
                    v = (np.array(dv) * qv).sum(1) / np.where(okd, det, 1.0)
                    t = (e2 * qv).sum(1) / np.where(okd, det, 1.0)
                    hit = okd & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-6) & (t < 20.0)
                    oc = np.array(p0) + np.array(rdir) * r - np.array(dv) * 10.0
                    hs = sorted(set(round(float((oc + t[i] * np.array(dv) - np.array(p0)).dot(np.array(dv))) * 1000.0, 1)
                                    for i in np.where(hit)[0]))
                    real = []
                    for z in hs:
                        if not real or abs(z - real[-1]) > 2.0:
                            real.append(z)
                    dl = b["declared_ax_mm"]
                    # the OWNER's probe reads the OUTBOARD surface (first hit from +X, the axis
                    # direction): it must equal the outline's outermost declared crossing (2 mm).
                    # The inboard crossings are still reported for transparency.
                    ok = bool(hs) and abs(max(hs) - dl[-1]) <= 2.0
                    dbg = []
                    if not ok:
                        for i in np.where(hit)[0][:3]:
                            dbg.append([[round(float(x), 3) for x in vtx] for vtx in tri[i]])
                    rows.append({"r_mm": b["r_mm"], "declared": dl,
                                 "realized": real, "outboard_mm": max(hs) if hs else None,
                                 "ok": bool(ok), "hit_tris": dbg})
            profile[part] = {"bands": rows, "ok": bool(rows) and all(r["ok"] for r in rows)}
    # THE FACE-SIDE PROOF (owner 23:3x): a declared band (.proof face PART R_LO R_HI AXIS SIDE) is measured
    # on the part's WHOLE realized cloud (every vertex + every face centre, mm, world) by face_side_check
    # (_FACE_SRC): the band must reach the declared end of the part and stand proud of everything beyond
    # r_hi (tol 0.5 mm). Undeclared = not declared (no row, not applied).
    faces = {}
    for part, fp in (ent.get("face_proofs") or {}).items():
        k = bare_keys.get(part)
        tris_idx = census_geo.get(k)
        vco = cos.get(k)
        if not tris_idx or vco is None:
            faces[part] = {"declared": fp, "tol_mm": 0.5, "ok": False, "why": "no realized census row"}
            continue
        arr = np.asarray(tris_idx, dtype=np.int64)
        cloud = np.vstack([vco[np.unique(arr.reshape(-1))], vco[arr].mean(axis=1)]) * 1000.0
        res = face_side_check(cloud, float(fp["r_lo_mm"]), float(fp["r_hi_mm"]), fp["axis"], fp["side"], 0.5)
        res["declared"] = fp
        res["tol_mm"] = 0.5
        faces[part] = res
    return {"exact": exact, "floating": floating, "near": near, "tree": ent["tree"], "nodes": ent["nodes"], "faces": n_poly,
            "chain_x_max": ent.get("chain_x_max"),
            "chain_gate": ent.get("chain_gate") or {},
            "axis": axis,
            "profile": profile,
            "face_proof": faces,
            "contacts": contacts_rep, "contact_failures": contact_failures,
            "seats": seats, "seat_failures": seat_failures,
            "contact_tol_mm": float(ent.get("contact_tol_mm") or 0.1),
            "census": {k: [d[0]] + [round(x, 3) for x in d[1:]] for k, d in sorted(census.items())},
            "outside": outside, "assembly": asm.check() if asm is not None else None, "sector": sector, "timing": T}


def make_round(program, shell=None, watch=None, sector=None):
    """One atomic make: build, then measure, in a single bridge script."""
    ns = bpy.app.driver_namespace.setdefault("make_cache", {})
    b = make_build(program)
    m = make_measure(shell, watch, sector)
    m["views"] = b["views"]
    return m
'''.replace("__SCENE__", repr(SCENE)).replace("__PASS__", repr(PASS_THROUGH)) \
   .replace("__CLASH_INSET__", repr(CLASH_INSET_M)).replace("__MIN_POINTS", repr(CONTACT_MIN_POINTS)) \
   .replace("__SAMPLER__", _SAMPLER_SRC).replace("__FACE__", _FACE_SRC)

_LIB_VERSION = 56  # bump to re-send the library to a live session after editing _LIB


class _Refused(Exception):
    pass


def _run_script(port: int, code: str):
    c = _client(port)
    r = c.request("act", {"ops": [{"op": "script.run", "args": {"code": code, "rollback": 0}}]})
    c.close()
    res = r.get("result", {})
    ops = res.get("ops", [])
    if not r.get("ok") or not ops or not ops[0].get("ok"):
        raise _Refused(json.dumps(res.get("refusal") or (ops[0] if ops else r))[:800])
    return ops[0]["result"]


def _ensure_lib(port: int) -> dict:
    """Send the session library once; it stays alive in the driver namespace for the whole Blender session."""
    code = (PRE + "ns = bpy.app.driver_namespace.setdefault('make_cache', {})\n"
            + "if ns.get('make_lib_version') != %d:\n    exec(compile(%r, '<make_lib>', 'exec'), ns)\n    ns['make_lib_version'] = %d\n" % (_LIB_VERSION, _LIB, _LIB_VERSION)
            + "result = {'ready': 'make_measure' in ns, 'version': ns.get('make_lib_version')}")
    return _run_script(port, code)


def _call(port: int, expr: str):
    return _run_script(port, PRE + "ns = bpy.app.driver_namespace.setdefault('make_cache', {})\nresult = " + expr)


def _baku_sheet(program: str, blend: Path, views: dict, out: Path) -> dict:
    session = f"make-{program}"
    subprocess.run(["ba", "--session", session, "session.open", "--json", json.dumps({"path": str(blend)})], capture_output=True, text=True, timeout=120)
    js = ["const views = [" + ",".join(json.dumps({"label": k, "location": v[0], "target": v[1], "lens": v[2]}) for k, v in views.items()) + "];",
          "const sheet = await ba.render.contact_sheet({path:%r, cols:3, preset:\"workbench\", views, tile_width:480, tile_height:360});" % str(out),
          "const lint = await ba.scene.lint({frames:\"1:1\", step:1});",
          "return {sheet: {path: sheet.path, ms: sheet.elapsed_ms, mean_luma: sheet.stats.mean_luma, blank: sheet.stats.is_blank}, lint: {errors: lint.errors, warnings: lint.warnings, findings: lint.findings.slice(0, 6)}};"]
    r = subprocess.run(["ba", "--session", session, "script.run", "--root", str(out.parent), "--code", "\n".join(js), "--json", "{}"], capture_output=True, text=True, timeout=240)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])["result"]
    except Exception:
        return {"error": (r.stdout + r.stderr)[-600:]}


def classify(census: dict, tol: float = 0.0015) -> dict:
    """Every pair of parts by their EVALUATED world boxes: contained (one inside the other: soil in a pot, a basin in
    its cut), touching (joined), or intersecting (a real clash). Unlabelled geometry ("?") is ignored."""
    items = [(k, v[1:7]) for k, v in census.items() if k and k != "?" and not k.startswith("RK ")]   # material groups span many pieces: excluded
    contained, touching, clashing = [], 0, []
    for i, (ka, a) in enumerate(items):
        for kb, b in items[i + 1:]:
            d = [min(a[1 + 2 * j], b[1 + 2 * j]) - max(a[2 * j], b[2 * j]) for j in range(3)]
            if min(d) <= tol:
                if max(d) > -tol:
                    touching += 1
                continue
            inside_a = all(a[2 * j] <= b[2 * j] + tol and b[1 + 2 * j] <= a[1 + 2 * j] + tol for j in range(3))
            inside_b = all(b[2 * j] <= a[2 * j] + tol and a[1 + 2 * j] <= b[1 + 2 * j] + tol for j in range(3))
            if inside_a or inside_b:
                contained.append([ka, kb])
            else:
                clashing.append([ka, kb, [round(x, 4) for x in d]])
    return {"contained": len(contained), "touching": touching, "clashes": clashing}


def make(program: str, port: int = 9841, sheet: str | None = None, views=None, shell=None, save: str | None = None, sector=None) -> dict:
    t0 = time.time()
    shell_py = repr([float(x) for x in shell.split(",")] if shell else None)
    try:
        _ensure_lib(port)
        out = _call(port, "ns['make_round'](%r, %s, None, %r)" % (program, shell_py, sector))
    except _Refused as e:
        return {"refused": e.args[0]}
    out["classes"] = classify(out["census"])
    # THE CHAIN-AXIS GATE (owner 20:49 rule, measured): the joint chain must rise
    # radially - the chain parts reach z >= 2.0 m above the axle (pad face at the
    # wheel radius) and the whole station stays under 0.9 m wide along X (the hub
    # axis). A chain that grows along the hub axis (the chimney defect) fails here.
    # PACK-DRIVEN (owner ruling): the gate applies only when the pack declares it (nm station_x_max +
    # nm chain_top_min); its part list is the pack's own jointed parts. Undeclared -> reported, never FAIL.
    cs = out.get("census") or {}
    cg = out.get("chain_gate") or {}
    if not cg.get("declared"):
        out["chain_axis"] = {"declared": False, "ok": True, "note": "not declared"}
        chain_ok = True
    else:
        bare = {k.split(": ", 1)[-1].lower(): k for k in cs}
        chain_hi = -1e9
        for p in cg.get("parts") or []:
            box = cs.get(bare.get(p.lower()))
            if box:
                chain_hi = max(chain_hi, box[6])
        x_lo = min((box[1] for box in cs.values()), default=0.0)
        x_hi = max((box[2] for box in cs.values()), default=0.0)
        thr = float(cg.get("x_max_m") or 0.9)
        top = float(cg.get("top_min_m") or 1.7)
        chain_ok = chain_hi >= top and (x_hi - x_lo) < thr
        out["chain_axis"] = {"declared": True, "chain_top_z_mm": round(chain_hi * 1000.0, 1),
                             "station_x_span_mm": round((x_hi - x_lo) * 1000.0, 1),
                             "threshold_mm": round(thr * 1000.0, 1), "ok": chain_ok}
    # DEFECT 1 (ledger 21 Dec 2026, found by the gearbox dry run on a chair): the verdict ignored
    # interpenetration and floating parts. A part touching nothing fails unless a declared contact
    # (a pin-mediated pair, a joint) holds it; any exact clash fails.
    held = {name.lower() for pair in (out.get("contacts") or {}) for name in str(pair).split("|")}
    out["floating_unheld"] = [f for f in (out.get("floating") or []) if f.split(": ", 1)[-1].lower() not in held]
    gates_ok = (not out.get("contact_failures") and not out.get("seat_failures")
                and all(v.get("ok") for v in (out.get("axis") or {}).values())
                and all(v.get("ok") for v in (out.get("profile") or {}).values()) and chain_ok
                and all(v.get("ok") for v in (out.get("face_proof") or {}).values())
                and not out["floating_unheld"] and not out.get("exact"))
    out["round"] = "PASS" if gates_ok else "FAIL"
    out["gate_failures"] = {"contacts": out.get("contact_failures"), "seats": out.get("seat_failures"),
                            "axis": [k for k, v in (out.get("axis") or {}).items() if not v.get("ok")],
                            "profile": [k for k, v in (out.get("profile") or {}).items() if not v.get("ok")],
                            "face_proof": [k for k, v in (out.get("face_proof") or {}).items() if not v.get("ok")],
                            "chain_axis": [] if chain_ok else
                            ["chain top z %s mm, station x span %s mm (owner rule: the chain rises radially, pad face at the wheel radius, station < %s m along the axle; threshold = the pack's nm station_x_max)"
                             % (out["chain_axis"]["chain_top_z_mm"], out["chain_axis"]["station_x_span_mm"], thr)]}
    out["build_ms"] = round((time.time() - t0) * 1000)
    if sheet or save:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        blend = Path(save) if save else SCRATCH / f"{program}.blend"
        c = _client(port)
        c.request("act", {"ops": [{"op": "file.save_as", "args": {"path": str(blend)}}]})
        c.close()
        if sheet:
            want = [v.strip() for v in (views or "door,kitchen,hob,desk,bed,top").split(",") if v.strip()]
            own = out.get("views") or {}
            vdict = {k: (own[k] if k in own else VIEWS.get(k)) for k in want}
            vdict = {k: v for k, v in vdict.items() if v}
            out["sheet"] = _baku_sheet(program, blend, vdict, Path(sheet).expanduser().resolve())
    out["total_ms"] = round((time.time() - t0) * 1000)
    return out


# --------------------------------------------------------------------------- the plan runner (Freefall shape)


def _plan_failif(st: dict, arg: str) -> dict:
    arg = arg.strip()
    m = _call(st["port"], "ns['make_measure'](%r, %r, %r)" % (st["shell"], st["watch"], st.get("sector")))
    row = {"expr": arg, "faces": m["faces"], "exact": len(m["exact"]),
           "outside": sum(m["outside"].values()), "census": m["census"]}
    if arg == "outside":
        row["value"] = row["outside"]
        trip = row["value"] > 0
    else:
        mm = re.fullmatch(r"(exact|faces)\s*(>=|<=|>|<)\s*(-?\d+)", arg)
        if not mm:
            row.update(ok=False, error="bad failif: use outside | exact>N | exact<N | faces>N | faces<N")
            return row
        metric, op, thr = mm.group(1), mm.group(2), float(mm.group(3))
        val = float(m["faces"] if metric == "faces" else len(m["exact"]))
        row["value"] = val
        never = (op == "<" and thr <= 0) or (op == "<=" and thr < 0)
        if never:                        # a count is >= 0: a gate asserting it below zero can never hold -> FAIL
            row["verdict"] = "FAIL"
            row["why"] = "unsatisfiable: %s is a count >= 0, the gate '%s' can never hold" % (metric, arg)
            return row
        trip = {"<": val < thr, "<=": val <= thr, ">": val > thr, ">=": val >= thr}[op]
    row["verdict"] = "FAIL" if trip else "PASS"
    return row


def _plan_sheet(st: dict, path: str) -> dict:
    out = Path(path).expanduser().resolve()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    blend = SCRATCH / ("plan-%s.blend" % st["program"])
    c = _client(st["port"])
    c.request("act", {"ops": [{"op": "file.save_as", "args": {"path": str(blend)}}]})
    c.close()
    want = st["views"] or ["door", "kitchen", "hob", "desk", "bed", "top"]
    own = _call(st["port"], "ns[ns['current']]['views'] or {}")
    vdict = {k: (own.get(k) or VIEWS.get(k)) for k in want}
    vdict = {k: v for k, v in vdict.items() if v}
    res = _baku_sheet(st["program"], blend, vdict, out)
    ok = "error" not in res
    return {"path": str(out), "ok": ok, "sheet": res.get("sheet") if ok else res["error"], "views": want}


def _plan_line(raw: str, st: dict, step: int) -> dict:
    t0 = time.time()
    cmd, _, arg = raw.strip().partition(" ")
    arg = arg.strip()
    row = {"step": step, "cmd": cmd, "ok": True}
    try:
        if cmd == "build":
            b = _call(st["port"], "ns['make_build'](%r)" % st["program"])
            row.update(tree=b["tree"], nodes=b["nodes"])
        elif cmd == "set":
            vals = {}
            for kv in arg.split(","):
                k, _, v = kv.partition("=")
                vals[k.strip()] = float(v)
            s = _call(st["port"], "ns['make_set'](%r)" % (vals,))
            m = _call(st["port"], "ns['make_measure'](%r, %r, %r)" % (st["shell"], st["watch"], st.get("sector")))
            row.update(set=s["set"], missing=s["missing"], faces=m["faces"], exact=len(m["exact"]),
                       outside=m["outside"], census=m["census"])
            row["ok"] = bool(s["set"])
        elif cmd == "watch":
            row["watch"] = None if arg in ("", "none") else [x.strip() for x in arg.split(",") if x.strip()]
            st["watch"] = row["watch"]
        elif cmd == "views":
            row["views"] = [x.strip() for x in arg.split(",") if x.strip()]
            st["views"] = row["views"]
        elif cmd == "sheet":
            row.update(_plan_sheet(st, arg))
        elif cmd == "failif":
            row.update(_plan_failif(st, arg))
        elif cmd == "end":
            row["end"] = True
        else:
            row.update(ok=False, error="unknown command")
    except _Refused as e:
        row.update(ok=False, error=e.args[0])
    row.setdefault("verdict", "PASS" if row["ok"] else "FAIL")
    row["ms"] = round((time.time() - t0) * 1000)
    return row


def _plan_follow(path: str, offset: int):
    """Freefall executor: the planner appends lines while we run; re-read FILE every 0.5 s until `end`."""
    while True:
        time.sleep(0.5)
        try:
            data = Path(path).read_bytes()
        except OSError:
            continue
        if len(data) <= offset:
            continue
        chunk = data[offset:]
        nl = chunk.rfind(b"\n")
        if nl < 0:
            continue                          # a half-written line: wait for its newline
        offset += nl + 1
        yield from chunk[:nl].decode("utf-8", "replace").splitlines()


def _plan_lines(a):
    if a.plan == "-":
        yield from sys.stdin
        if a.follow:
            yield from _plan_follow(a.follow, 0)
        return
    try:
        data = Path(a.plan).read_bytes()
    except OSError:
        data = b""
    nl = data.rfind(b"\n")
    if nl >= 0:
        yield from data[:nl].decode("utf-8", "replace").splitlines()
        offset = nl + 1
    else:
        offset = 0
    if a.follow is not None:
        yield from _plan_follow(a.follow or a.plan, offset)


def add_plan_parser(p):
    p.add_argument("program", help="corpus program name (templates/corpus/<program>.py)")
    p.add_argument("--plan", required=True, help="plan file, ONE COMMAND PER LINE; '-' = stdin")
    p.add_argument("--jsonl", help="append one JSON row per executed line here, immediately (tail me)")
    p.add_argument("--shell", help='shell bounds "x0,x1,y0,y1,z0,z1" (same parsing as make)')
    p.add_argument("--follow", nargs="?", const="", help="after the existing lines, keep re-reading the plan file every 0.5 s until an `end` line (default file: the --plan file)")
    p.add_argument("--port", type=int, default=9841)
    p.add_argument("--json", action="store_true", help="print the whole result as one JSON object")
    p.add_argument("--sector", help='exact clash test only inside "x0,x1,y0,y1,z0,z1" (one sector of a repeated assembly; the census still counts all)')


def run_plan_cli(a) -> int:
    t0 = time.time()
    shell = a.shell or "-0.12,4.32,-0.13,3.72,-0.05,2.76"
    st = {"program": a.program, "port": a.port, "shell": [float(x) for x in shell.split(",")], "watch": None, "views": None, "sector": getattr(a, "sector", None)}
    rows = []

    def emit(row):
        rows.append(row)
        if a.jsonl:
            with open(a.jsonl, "a") as f:
                f.write(json.dumps(row) + "\n")   # one row per line, on disk the moment it is executed

    try:
        _ensure_lib(st["port"])
        if a.plan != "-" and a.follow is None and not Path(a.plan).exists():
            raise _Refused("plan file not found: %s" % a.plan)
        for raw in _plan_lines(a):
            if not raw.strip() or raw.strip().startswith("#"):
                continue
            row = _plan_line(raw, st, len(rows) + 1)
            emit(row)
            if not a.json:
                print(json.dumps(row), flush=True)
            if row["cmd"] == "end":
                break
    except _Refused as e:
        emit({"step": len(rows) + 1, "cmd": "bridge", "ok": False, "error": e.args[0]})
    p = sum(1 for r in rows if r.get("verdict") == "PASS")
    f = sum(1 for r in rows if r.get("verdict") == "FAIL")
    ms = round((time.time() - t0) * 1000)
    code = 1 if any(r["cmd"] == "failif" and r.get("verdict") == "FAIL" for r in rows) else 0
    summary = "plan %s: %d steps, %d PASS, %d FAIL, %d ms" % (a.program, len(rows), p, f, ms)
    if a.json:
        print(json.dumps({"program": a.program, "plan": a.plan, "steps": len(rows), "pass": p, "fail": f,
                          "exit": code, "ms": ms, "summary": summary, "rows": rows}))
    else:
        print(summary)
    return code


def add_parser(p):
    p.add_argument("program", help="corpus program name (templates/corpus/<program>.py)")
    p.add_argument("--port", type=int, default=9841)
    p.add_argument("--sheet", help="contact sheet PNG path (Baku)")
    p.add_argument("--views", help="comma-separated view names (door,kitchen,hob,desk,bed,top,front,shelf)")
    p.add_argument("--shell", help='shell bounds "x0,x1,y0,y1,z0,z1": vertices outside are counted per part')
    p.add_argument("--save", help="save the live file here before the sheet (default: a scratch copy)")
    p.add_argument("--json", action="store_true", help="print the full report as JSON")
    p.add_argument("--sector", help='exact clash test only inside "x0,x1,y0,y1,z0,z1" (one sector of a repeated assembly; the census still counts all)')


def run_cli(a) -> int:
    shell = a.shell or "-0.12,4.32,-0.13,3.72,-0.05,2.76"
    out = make(a.program, a.port, a.sheet, a.views, shell, a.save, getattr(a, "sector", None))
    if a.json:
        print(json.dumps(out))
        return 0
    if "refused" in out:
        print("REFUSED:", json.dumps(out["refused"])[:800])
        return 1
    print(f"{out['tree']}  {out['nodes']} nodes  {out['faces']} faces  build {out['build_ms']} ms")
    for k, v in out["census"].items():
        print(f"  {k:24} {v[0]:6} f  x {v[1]:6.2f}..{v[2]:5.2f}  y {v[3]:6.2f}..{v[4]:5.2f}  z {v[5]:5.2f}..{v[6]:5.2f}")
    if out["outside"]:
        print("  OUTSIDE SHELL:", out["outside"])
    if out.get("assembly"):
        asm = out["assembly"]
        print(f"  assembly: {asm['parts']} parts, {len(asm['overlaps'])} overlaps, floating {asm['floating']}, bounds {asm['bounds']}")
        for o in asm["overlaps"][:12]:
            print("    overlap", o)
    cl = out.get("classes", {})
    ex = out.get("exact", [])
    print(f"  room: {cl.get('touching', 0)} touching pairs (joined), {len(ex)} EXACT clashes (triangles piercing, pass-through parts excepted)")
    for c in ex[:24]:
        print("    clash", c)
    if out.get("sheet"):
        s = out["sheet"]
        if "error" in s:
            print("  sheet ERROR", s["error"][:300])
        else:
            print(f"  sheet {s['sheet']['path']}  {s['sheet']['ms']} ms  luma {s['sheet']['mean_luma']:.2f}  lint {s['lint']['errors']} errors {s['lint']['warnings']} warnings")
    print(f"total {out['total_ms']} ms")
    return 0


def register() -> None:
    from blagent import extensions

    extensions.register_command("make", add_parser, run_cli, help="one round: build a corpus program in the live Blender, census per part, assembly overlaps, Baku contact sheet")
    extensions.register_command("plan", add_plan_parser, run_plan_cli, help="Freefall plan runner: execute build/set/watch/views/sheet/failif lines one at a time against the live Blender, streaming one JSON row per line to --jsonl")
