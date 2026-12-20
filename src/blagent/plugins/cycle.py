"""blagent cycle: the owner's five-minute law as ONE command.

    uv run blagent cycle packs/station_pack.isa [--golden wheel_unit] [--live] [--json]

One iteration = assemble (load_isa, wrong-copy refusals stay) -> compile to a
make program in the skill corpus -> one atomic make round on the worker 9843
(exact census, floating, declared contacts, axis/profile/chain gates, pencil
containment) -> the independent float probe -> the shape delta against a
GOLDEN built object read in the same worker (per part: bounds delta mm per
axis, volume ratio, contact pairs present) -> the contact sheet -> the
optional live post on 9841 (only when it already listens) -> ONE JSON and a
12-line human summary. No hand steps.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = Path.home() / ".hermes/cache/scratch/make"
PROBE = Path.home() / ".hermes/cache/scratch/float_probe.py"
CORPUS = Path.home() / ".agents/skills/procedural-blender-nodes/templates/corpus"
WORKER_PORT = 9843
SHELL = "-1.0,2.0,-0.75,0.75,-1.2,2.8"   # covers the realized station census: drum x -0.84, fork/block to x 1.915, drum bottom z -1.123 (the old z -0.6 floor cut 660 mm of drum outside the window)
VIEWS = "unit,hubpin,abpin,bcpin,forkpin,pad"
GAP_MM = 2.0
MATCH_MAX = 0.6          # greedy match score cap: sizes/volume within ~factor 1.5

# The GOLDEN DELTA runs in the WORKER (one bridge script): evaluate built and
# golden objects, per-part relative bounds + true mesh volume + BVH contacts,
# all placement-independent (coordinates are relative to each object's own
# bounding-box minimum). Bridge rule: try/except, result assigned.
_DELTA = r'''
import bpy, json
from mathutils.bvhtree import BVHTree
gap = %(gap)r / 1000.0
built_name = %(built)r; golden_name = %(golden)r; gpath = %(gpath)r


def _idx_map(ob, name):
    m = None
    try:
        ns = bpy.app.driver_namespace.get("make_cache", {})
        for k, v in ns.items():
            if isinstance(v, dict) and v.get("obj") == name and v.get("idx_map"):
                m = v["idx_map"]; break
    except Exception:
        pass
    if m is None:
        for k in ob.keys():
            v = ob[k]
            if isinstance(v, str) and "idx_map" in v:
                try:
                    m = json.loads(v).get("idx_map"); break
                except Exception:
                    pass
            elif isinstance(v, dict) and "idx_map" in v:
                m = v["idx_map"]; break
    return {int(k): str(nm) for k, nm in (m or {}).items()}


def _stats(name):
    ob = bpy.data.objects[name]
    rt = bpy.data.node_groups.get("measure realize")
    if rt is None:
        rt = bpy.data.node_groups.new("measure realize", "GeometryNodeTree")
        rt.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        rt.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        gi = rt.nodes.new("NodeGroupInput"); go = rt.nodes.new("NodeGroupOutput")
        ri = rt.nodes.new("GeometryNodeRealizeInstances")
        rt.links.new(gi.outputs[0], ri.inputs[0]); rt.links.new(ri.outputs[0], go.inputs[0])
    mr = ob.modifiers.new("measure realize", "NODES"); mr.node_group = rt
    bpy.context.scene.frame_set(1)
    vl = next((v for v in bpy.context.scene.view_layers if ob.name in v.objects),
              bpy.context.scene.view_layers[0])
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(vl.depsgraph))
    ob.modifiers.remove(mr)
    imap = _idx_map(ob, name)
    a = me.attributes.get("part")
    if a is None or a.domain != 'POINT' or len(a.data) != len(me.vertices):
        raise RuntimeError("no point part attribute on %%s (attrs %%s)" %% (name, sorted(x.name for x in me.attributes)))
    pa = [0] * len(me.vertices); a.data.foreach_get("value", pa)
    groups = {}
    for i, v in enumerate(pa):
        groups.setdefault(imap.get(int(v), "part_%%d" %% int(v)), []).append(i)
    minc = [min(me.vertices[i].co[k] for i in range(len(me.vertices))) for k in range(3)]
    parts = {}; verts_of = {}; faces_of = {}
    for g, idx in groups.items():
        idx = sorted(set(idx)); remap = {old: new for new, old in enumerate(idx)}
        verts = [tuple(me.vertices[i].co[k] - minc[k] for k in range(3)) for i in idx]
        faces = []
        for p in me.polygons:
            vs = [me.loops[li].vertex_index for li in range(p.loop_start, p.loop_start + p.loop_total)]
            if all(v in remap for v in vs):
                faces.append([remap[v] for v in vs])
        if not faces:
            continue
        vol = 0.0
        for f in faces:
            v0, v1, v2 = verts[f[0]], verts[f[1]], verts[f[2]]
            vol += (v0[0] * (v1[1] * v2[2] - v1[2] * v2[1]) - v0[1] * (v1[0] * v2[2] - v1[2] * v2[0])
                    + v0[2] * (v1[0] * v2[1] - v1[1] * v2[0])) / 6.0
        lo = [min(v[k] for v in verts) for k in range(3)]
        hi = [max(v[k] for v in verts) for k in range(3)]
        parts[g] = {"lo": lo, "hi": hi,
                    "size_mm": [round((hi[k] - lo[k]) * 1000.0, 2) for k in range(3)],
                    "centre_mm": [round((hi[k] + lo[k]) / 2.0 * 1000.0, 2) for k in range(3)],
                    "vol_mm3": round(abs(vol) * 1e9, 1)}
        verts_of[g] = verts; faces_of[g] = faces
    names = sorted(parts)
    bvhs = {n: BVHTree.FromPolygons(verts_of[n], faces_of[n]) for n in names}
    contacts = {n: set() for n in names}
    for i, n in enumerate(names):
        A = parts[n]
        for m in names[i + 1:]:
            B = parts[m]
            if not all(A["lo"][k] - gap <= B["hi"][k] and B["lo"][k] - gap <= A["hi"][k] for k in range(3)):
                continue
            va = verts_of[n][::max(1, len(verts_of[n]) // 200)]
            vb = verts_of[m][::max(1, len(verts_of[m]) // 200)]
            d = [x[3] for x in (bvhs[m].find_nearest(tuple(v)) for v in va) if x[3] is not None]
            d += [x[3] for x in (bvhs[n].find_nearest(tuple(v)) for v in vb) if x[3] is not None]
            if d and min(d) <= gap:
                contacts[n].add(m); contacts[m].add(n)
    for g in parts:
        parts[g].pop("lo"); parts[g].pop("hi")
    return {"parts": parts, "contacts": {n: sorted(c) for n, c in contacts.items()},
            "min_mm": [round(x * 1000.0, 2) for x in minc]}


try:
    out = {"built": _stats(built_name)}
    gobj = bpy.data.objects.get(golden_name)
    if gobj is not None:
        bpy.data.objects.remove(gobj, do_unlink=True)
    with bpy.data.libraries.load(gpath, link=False) as (src, dst):
        dst.objects = [golden_name]
    loaded = [o for o in dst.objects if o is not None]
    scene = bpy.data.scenes.get('NK Corpus') or bpy.context.scene
    for o in loaded:
        scene.collection.objects.link(o)
    try:
        out["golden"] = _stats(golden_name)
    finally:
        for o in loaded:
            try:
                bpy.data.objects.remove(o, do_unlink=True)
            except Exception:
                pass
    result = out
except Exception as e:
    result = {"error": repr(e)[:500]}
'''


def _program_name(pack: Path) -> str:
    stem = pack.stem
    base = stem[:-5] if stem.endswith("_pack") else stem
    return "isa_" + base


def _listening(port: int) -> bool:
    import socket
    s = socket.socket(); s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _run_script(port: int, code: str) -> dict:
    from blagent.plugins.make import _run_script as _rs
    return _rs(port, code)


def _float_probe(program: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "CONDA_PREFIX")}
    r = subprocess.run(["uv", "run", "python", str(PROBE), str(WORKER_PORT), program,
                        str(GAP_MM)], cwd=str(ROOT), capture_output=True, text=True,
                       timeout=180, env=env)
    p = SCRATCH / f"float_probe_{program}.json"
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            pass
    return {"error": (r.stdout + r.stderr)[-400:]}


POS_MAX_MM = 20.0       # a pair is MATCHED only if its centre lies within this of the golden after the datum shift


def _golden_shift(pack: Path, golden: str) -> tuple:
    """The declared placement shift (<pack>.golden.json, with its source) or None when undeclared."""
    side = pack.with_suffix(".golden.json")
    if side.exists():
        try:
            d = json.loads(side.read_text()).get(golden) or {}
            sh = d.get("shift_mm")
            if sh and len(sh) == 3:
                return [float(x) for x in sh], d.get("source", "declared")
        except (ValueError, OSError):
            pass
    return None, None


def _datum_shift(pairs: list, built: dict, golden: dict) -> list:
    """The rigid translation that puts the build on the golden's placement: the per-axis MEDIAN of
    (golden centre - built centre) over the size-matched pairs. The two are built in different
    placements (the station's hub pin: built (355, 0, -520) mm, golden (810, 602.8, 1122.8)); the
    median takes the dominant datum and lets the odd parts show their own offset."""
    rows = [[golden["parts"][gn]["centre_mm"][k] - built["parts"][bn]["centre_mm"][k] for k in range(3)]
            for bn, gn in pairs if gn is not None]
    if not rows:
        return [0.0, 0.0, 0.0]
    return [sorted(r[k] for r in rows)[len(rows) // 2] for k in range(3)]


def _match(built: dict, golden: dict) -> tuple[list, list]:
    """Greedy nearest-shape match of built parts to golden parts (size + volume), then a PLACE test:
    after the median datum shift a pair counts as matched only within POS_MAX_MM. Until 21 Dec the
    matcher compared sizes alone: a lathe cap 600 mm from the golden's part read as 'matched'."""
    pairs0, used = [], set()
    for bn, bp in built["parts"].items():
        best, bs = None, None
        for gn, gp in golden["parts"].items():
            if gn in used:
                continue
            try:
                s = sum(abs(math.log(max(bp["size_mm"][k], 0.01) / max(gp["size_mm"][k], 0.01)))
                        for k in range(3))
                s += abs(math.log(max(bp["vol_mm3"], 1.0) / max(gp["vol_mm3"], 1.0)))
            except ValueError:
                continue
            if bs is None or s < bs:
                best, bs = gn, s
        if best is not None and bs <= MATCH_MAX:
            used.add(best)
            pairs0.append((bn, best))
        else:
            pairs0.append((bn, None))
    shift = list(getattr(_match, "shift", None) or _datum_shift(pairs0, built, golden))
    pairs, misplaced = [], []
    for bn, gn in pairs0:
        if gn is None:
            pairs.append((bn, None))
            continue
        off = [built["parts"][bn]["centre_mm"][k] + shift[k] - golden["parts"][gn]["centre_mm"][k]
               for k in range(3)]
        if max(abs(x) for x in off) <= POS_MAX_MM:
            pairs.append((bn, gn))
        else:
            pairs.append((bn, None))
            misplaced.append([bn, gn, [round(x, 1) for x in off]])
    unmatched = [g for g in golden["parts"] if g not in used]
    _match.last = {"shift_mm": [round(x, 1) for x in shift], "misplaced": misplaced}
    return pairs, unmatched


def _delta_table(pairs: list, built: dict, golden: dict) -> list:
    rows = []
    for bn, gn in pairs:
        bp, gp = built["parts"][bn], (golden["parts"][gn] if gn else None)
        if gp is None:
            rows.append({"part": bn, "golden": None, "delta_mm": None,
                         "vol_ratio": None,
                         "contacts": [len(built["contacts"].get(bn, [])), None]})
            continue
        d = [round(bp["size_mm"][k] - gp["size_mm"][k], 2) for k in range(3)]
        vr = round(bp["vol_mm3"] / max(gp["vol_mm3"], 1e-9), 4)
        sh = getattr(_match, "last", {}).get("shift_mm", [0.0, 0.0, 0.0])
        off = [round(bp["centre_mm"][k] + sh[k] - gp["centre_mm"][k], 1) for k in range(3)]
        rows.append({"part": bn, "golden": gn, "delta_mm": d, "vol_ratio": vr, "centre_off_mm": off,
                     "contacts": [len(built["contacts"].get(bn, [])),
                                  len(golden["contacts"].get(gn, []))]})
    worst = sorted((r for r in rows if r["delta_mm"] is not None),
                   key=lambda r: -max(abs(x) for x in r["delta_mm"]))
    return worst


def cycle(pack_path: str, golden: str | None = None, live: bool = False,
          as_json: bool = False, port: int = WORKER_PORT) -> int:
    t0 = time.time()
    T = {}
    pack = Path(pack_path).expanduser()
    if not pack.exists():
        pack = ROOT / "src/blagent/isa/packs" / pack.name
    pack = pack.resolve()
    program = _program_name(pack)
    report: dict = {"command": f"blagent cycle {pack_path}"
                              + (f" --golden {golden}" if golden else "")
                              + (" --live" if live else ""),
                    "pack": str(pack), "program": program, "golden": golden}

    def fail(msg: str) -> int:
        report["refused"] = msg
        report["stage_timings_s"] = T
        report["total_s"] = round(time.time() - t0, 2)
        print(json.dumps(report))
        return 1

    # 1 assemble (wrong-copy refusals stay: load_isa raises)
    s = time.time()
    try:
        from blagent.isa.notation import load_isa
        from blagent.isa.compile import compile_pack
        text = pack.read_text()
        scene = load_isa(text)
    except Exception as e:
        T["assemble_s"] = round(time.time() - s, 2)
        return fail(f"assemble refused: {e}")
    T["assemble_s"] = round(time.time() - s, 2)

    # 2 compile -> the corpus program the worker imports
    s = time.time()
    try:
        src, pencil = compile_pack(scene, pack_text=text)
        CORPUS.mkdir(parents=True, exist_ok=True)
        (CORPUS / f"{program}.py").write_text(src)
        SCRATCH.mkdir(parents=True, exist_ok=True)
        (SCRATCH / f"{program}_pencil.json").write_text(json.dumps(pencil, indent=1))
    except Exception as e:
        T["compile_s"] = round(time.time() - s, 2)
        return fail(f"compile refused: {e}")
    T["compile_s"] = round(time.time() - s, 2)

    # 3 the make round (all gates inside), blend saved for sheet + live post
    from blagent.plugins.make import make, _baku_sheet, VIEWS as ROOM_VIEWS
    s = time.time()
    blend = SCRATCH / f"{program}_worker.blend"
    rep = make(program, port=port, sheet=None, views=VIEWS, shell=SHELL,
               save=str(blend))
    T["make_s"] = round(time.time() - s, 2)
    if "refused" in rep:
        return fail(f"make refused: {rep['refused']}")
    report["faces"] = rep["faces"]
    report["nodes"] = rep["nodes"]
    report["round"] = rep["round"]
    report["gate_failures"] = rep["gate_failures"]
    report["chain_axis"] = rep["chain_axis"]
    report["exact"] = len(rep.get("exact", []))
    report["floating_make"] = sorted(rep.get("floating", {}))
    report["outside_shell"] = rep.get("outside")

    # 4 gates: the independent float probe + the gate aggregate
    s = time.time()
    probe = _float_probe(program)
    report["float_probe"] = {"parts": probe.get("parts"),
                             "floating": sorted(probe.get("floating", {})),
                             "error": probe.get("error")}
    declared = rep.get("contacts") or []
    report["contacts"] = declared                      # per declared pair: gap_mm, nearest_mm, seat, tol (the table)
    report["contact_tol_mm"] = rep.get("contact_tol_mm")
    report["face_proof"] = rep.get("face_proof")       # .proof face: band vs part extent per part
    report["census"] = rep.get("census")               # every realized part box (m): two runs must match
    report["declared_contact_failures"] = rep.get("contact_failures")
    report["seats"] = rep.get("seats") or {}
    report["seat_failures"] = rep.get("seat_failures")
    T["gates_s"] = round(time.time() - s, 2)

    # 5 the golden delta, read in the same worker
    delta = None
    if golden:
        s = time.time()
        gpath = next((p for p in (SCRATCH / f"{golden}_worker.blend",
                                  SCRATCH / f"{golden}.blend") if p.exists()), None)
        if gpath is None:
            delta = {"error": f"no golden blend for {golden} in {SCRATCH}"}
        else:
            try:
                code = (_DELTA % {"gap": GAP_MM, "built": program, "golden": golden,
                                  "gpath": str(gpath)})
                out = _run_script(port, code)
                if isinstance(out, str):
                    out = json.loads(out)
                if "error" in out:
                    delta = out
                else:
                    _match.shift, _match.shift_src = _golden_shift(pack, golden)
                    pairs, unmatched = _match(out["built"], out["golden"])
                    worst = _delta_table(pairs, out["built"], out["golden"])
                    delta = {"matched": sum(1 for _, g in pairs if g),
                             "built_parts": len(pairs), "golden_parts": len(out["golden"]["parts"]),
                             "unmatched_golden": unmatched, "rows": worst, "top5": worst[:5],
                             "datum_shift_mm": getattr(_match, "last", {}).get("shift_mm"),
                             "datum_shift_source": getattr(_match, "shift_src", None) or "estimated: median of size-matched pairs",
                             "misplaced": getattr(_match, "last", {}).get("misplaced", [])}
            except Exception as e:
                delta = {"error": repr(e)[:400]}
        T["delta_s"] = round(time.time() - s, 2)
    report["delta"] = delta

    # 6 the contact sheet from the saved blend
    s = time.time()
    sheet_path = SCRATCH / f"{program}_sheet.png"
    want = [v.strip() for v in VIEWS.split(",")]
    own = rep.get("views") or {}
    vdict = {k: (own[k] if k in own else ROOM_VIEWS.get(k)) for k in want}
    vdict = {k: v for k, v in vdict.items() if v}
    report["sheet"] = _baku_sheet(program, blend, vdict, sheet_path)
    T["sheet_s"] = round(time.time() - s, 2)

    # 7 the optional live post: ONLY when 9841 already listens
    s = time.time()
    if live and _listening(9841):
        try:
            from blagent.plugins.geo import PRE, _client
            c = _client(9841)
            c._sock.settimeout(120)
            code = (PRE + "import bpy\npath = %r\nname = %r\n"
                    "old = bpy.data.objects.get(name)\n"
                    "if old is not None:\n    bpy.data.objects.remove(old, do_unlink=True)\n"
                    "with bpy.data.libraries.load(path, link=False) as (src, dst):\n"
                    "    dst.objects = [name]\n"
                    "ob = bpy.data.objects.get(name)\n"
                    "coll = bpy.data.scenes.get('NK Corpus') or bpy.context.scene\n"
                    "if ob.collection is None:\n    coll.collection.objects.link(ob)\n"
                    "bpy.context.view_layer.update()\n"
                    "bpy.ops.wm.save_mainfile()\n"
                    "result = {'ok': ob is not None, 'object': name, 'saved': bpy.data.filepath}\n"
                    % (str(blend), program))
            r = c.request("act", {"ops": [{"op": "script.run",
                                           "args": {"code": code, "rollback": 0}}]})
            ops = r.get("result", {}).get("ops", [])
            res = ops[0].get("result") if ops else {"error": "no result"}
            if isinstance(res, str):
                res = {"result": res}
            report["post"] = res
            c.close()
        except Exception as e:
            report["post"] = {"error": repr(e)[:300]}
    else:
        report["post"] = {"skipped": "9841 not listening (or --live not given)"}
    T["post_s"] = round(time.time() - s, 2)

    # the 12-line summary
    st = report["stage_timings_s"] = T
    total = round(time.time() - t0, 2)
    report["total_s"] = total
    probe_fl = len(report["float_probe"].get("floating", []) or [])
    gf = report["gate_failures"]
    ax_ok = len(rep.get("axis") or {}) - len(gf["axis"])
    pr_ok = len(rep.get("profile") or {}) - len(gf["profile"])
    lines = [
        "cycle %s -> %s  round %s  faces %d  nodes %d" % (pack.name, program, report["round"],
                                                          report["faces"], report["nodes"]),
        "exact %d clashes, floating %d of %d census + %d probe-float (gap %.1f mm), outside shell %d"
        % (report["exact"], len(report["floating_make"]), len(rep.get("census") or {}), probe_fl,
           GAP_MM, sum((report["outside_shell"] or {}).values())),
        "declared contacts: %d failures of %d declared pairs, seats %d failures of %d"
        % (len(report["declared_contact_failures"] or []), len(declared),
           len(report["seat_failures"] or []), len(report["seats"] or {})),
        "gates axis %d/%d profile %d/%d chain %s (top z %s mm, x span %s mm)"
        % (ax_ok, len(rep.get("axis") or {}), pr_ok, len(rep.get("profile") or {}),
           ("not declared" if report["chain_axis"].get("declared") is False else "ok") if not gf["chain_axis"] else "FAIL",
           report["chain_axis"].get("chain_top_z_mm", 0), report["chain_axis"].get("station_x_span_mm", 0)),
    ]
    if delta and "error" not in delta:
        lines.append("delta vs golden %s: %d of %d built parts matched, %d misplaced (> %d mm after the datum shift %s)"
                     " (%d golden parts, %d unmatched golden)"
                     % (golden, delta["matched"], delta["built_parts"], len(delta.get("misplaced") or []),
                        POS_MAX_MM, delta.get("datum_shift_mm"), delta["golden_parts"],
                        len(delta["unmatched_golden"])))
        for bn, gn, off in (delta.get("misplaced") or [])[:6]:
            lines.append("  MISPLACED %s -> %s  centre off %s mm" % (bn, gn, off))
        for r in delta["top5"]:
            lines.append("  %s -> %s  d %+0.2f %+0.2f %+0.2f mm  vol x%0.3f  contacts %s->%s"
                         % (r["part"], r["golden"], r["delta_mm"][0], r["delta_mm"][1],
                            r["delta_mm"][2], r["vol_ratio"], r["contacts"][0], r["contacts"][1]))
    else:
        why = (delta or {}).get("error", "no golden given")
        lines.append("delta: none (%s)" % why)
    while len(lines) < 11:
        lines.append("")
    sh = report["sheet"]
    if "error" in sh:
        lines.append("sheet ERROR %s" % str(sh["error"])[:120])
    else:
        lines.append("sheet %s  %d ms  luma %0.2f  lint %d errors %d warnings"
                     % (sh["sheet"]["path"], sh["sheet"]["ms"], sh["sheet"]["mean_luma"],
                        sh["lint"]["errors"], sh["lint"]["warnings"]))
    lines.append("seconds per stage: assemble %s compile %s make %s gates %s delta %s sheet %s post %s total %s"
                 % (T.get("assemble_s"), T.get("compile_s"), T.get("make_s"), T.get("gates_s"),
                    T.get("delta_s"), T.get("sheet_s"), T.get("post_s"), total))
    while len(lines) > 12:      # keep the contract at exactly 12 lines
        del lines[6]
    report["summary"] = lines

    (SCRATCH / f"{program}_cycle.json").write_text(json.dumps(report, indent=1))
    if as_json:
        print(json.dumps(report))
    else:
        print("\n".join(lines))
    return 0 if report["round"] == "PASS" else 1


def add_parser(p):
    p.add_argument("pack", help="ISA pack path (packs/<name>_pack.isa)")
    p.add_argument("--golden", help="golden built object name read in the same worker (e.g. wheel_unit)")
    p.add_argument("--live", action="store_true", help="post the built object to the live Blender 9841 (only if it listens)")
    p.add_argument("--json", action="store_true", help="print the full report as one JSON")
    p.add_argument("--port", type=int, default=WORKER_PORT)


def run_cli(a) -> int:
    return cycle(a.pack, a.golden, a.live, a.json, a.port)


def register() -> None:
    from blagent import extensions
    extensions.register_command("cycle", add_parser, run_cli,
                                help="one iteration: assemble -> compile -> make round (all gates) -> golden delta -> sheet -> optional live post; ONE JSON + a 12-line summary")
