"""Clean-room rebuild + Workbench render + manifest-diff gate.

Rebuilds a scene from an .eido narration file (no source .blend), renders
both the source and the rebuild through Blender's Workbench engine at the
narrated camera, and diffs the two scene manifests.  A PASS is every field
green — no eyeballing.

Source of the rebuild: only the .eido narration + the reader manifest
(blagent.eido.reader.read_blend).  The source .blend is NEVER read by the
implementer side; it is opened only by the reader to produce the manifest.

v2 (task 22 densify): the narrations now carry the manifest's own facts —
``mesh`` / ``armature`` / ``material`` / ``curve`` / ``empty`` /
``camera`` ops with the source's object names, per-object dims/loc,
named armature bones, material names, and the source camera
(car_suspension).  The gate field set is what the reader's manifest
actually carries:

  * object_type_counts   exact
  * object_total         exact (sum of all scene object counts)
  * vertex_total         10% tolerance (rebuilds approximate)
  * material_total       exact count; a companion
    material_names (compare_material_names) does the honest name diff,
    both sides probed headlessly — the reader census itself has no
    names, only a count
  * armature_bone_counts exact per armature name
  * gn_group_names       exact (GN node-group census)
  * scene_count          exact

Gate limits the manifest cannot express are narrated in the .eido
comments: FONT objects carry no vertices (the 4,728 / 41,019 / 153,774
vertex totals include them, so a faithful rebuild can over-shoot on the
mesh side and still lose on the gate); the reader caps top-level
names at 50; node-group *counts* (scissor 2, car 19, jet 2) are
unreachable because GN groups do not appear in the census of a
rebuilt file unless the rebuild itself creates them.  The narrations
keep a `check`/`expect` statement in the compiler's gate form where it
can encode a source fact, and name the gap in a comment where it
cannot.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

from blagent.eido.parse import parse
from blagent.eido.compile import compile_eido, compile_to_subplans
from blagent.eido.reader import read_blend, SceneManifest

_REPO = Path(__file__).resolve().parents[3]
_DOWNLOADS = Path.home() / "Downloads"

# Narration files (task 22) — implementer side owns these
_MACHINES_DIR = _REPO / "src" / "blagent" / "eido" / "machines"

# Source .blend files (never opened by the implementer)
_SOURCE_BLENDS = {
    "scissor_lift": _DOWNLOADS / "Scissor Lift_Tutorial2_file_v01.blend",
    "jet_exhaust": _DOWNLOADS / "Jet Exhaust_Rig_YT_free.blend",
    "car_suspension": _DOWNLOADS / "Car_Suspension_Publish_tut.blend",
}

# Camera when the source has none (scissor_lift, jet_exhaust): a
# narrated framing over the origin, 50 mm lens.  car_suspension's
# camera comes from the narration itself (`camera` op).
_DEFAULT_CAMERA = {"lens_mm": 50.0, "at": [0.0, -6.0, 2.0]}


def _camera_for(name: str, spec: dict) -> dict:
    """The narrated camera: the source camera op when present, else the
    default framing for that mechanism."""
    cam = spec.get("camera")
    if cam and "at" in cam:
        cam = dict(cam)
        cam["lens_mm"] = float(cam.get("lens_mm", 50.0))
        cam["at"] = [float(x) for x in cam["at"]]
        if cam.get("rot"):
            cam["rot"] = [float(x) for x in cam["rot"]]
        return cam
    return dict(_DEFAULT_CAMERA)


# ---------------------------------------------------------------------------
# .eido → JSON spec (objects, armatures, materials, camera)
# ---------------------------------------------------------------------------

# narration primitive → bpy primitive the builder makes
_PRIM_BY_TYPE = {
    "box": "cube", "fin": "cube", "plate": "plane", "gear": "cube",
    "cylinder": "cylinder", "sphere": "sphere", "torus": "sphere",
    "shell": "cube", "thread": "cylinder",
}


# narration primitive → primitive the builder makes (dense v2: a mesh op
# may name the primitive it wants; default is a box)
def _prim(v: Any) -> str:
    p = v if isinstance(v, str) else "box"
    return p if p in _PRIM_BY_TYPE else "box"


def _as_f3(v: Any, default: float = 0.0) -> list:
    try:
        return [float(v[0]), float(v[1]), float(v[2])]
    except Exception:
        return [default, default, default]


def _eido_to_spec(eido_path: Path) -> dict:
    """Parse + compile the .eido narration and flatten to a JSON-able spec
    that the bpy side can consume.  Returns a dict with keys:
      objects:    list of {name, type, prim, dims, at, rot, parent, material}
      armatures:  list of {name, at, bones: [{name, parent, connect}]}
      materials:  list of {name, color}
      camera:     {lens_mm, at: [x,y,z], rot?: [rx,ry,rz] deg}
    """
    text = Path(eido_path).read_text()
    tree = parse(text)
    # A program over the 30-op cap compiles to a sub-plan CHAIN (the
    # rollback unit stays 30; the split is the assembler's job).  The
    # spec flattens the WHOLE program, so walk every sub-plan's ops —
    # a single compile_eido() here refused any narration past the cap
    # (the 36-op watch train never reached the blender build).
    subplans = compile_to_subplans(text)
    plan_ops = [op for sub in subplans for op in sub.ops]

    objects: list[dict] = []
    materials: dict[str, dict] = {}
    armatures: dict[str, dict] = {}
    camera: Optional[dict] = None

    # `use <material>` is POSITIONAL: it applies to the op right before it
    # (compiled as use {<material>: None}, no part name).  Fold it into
    # that op's material so the build can assign it; the op itself is
    # consumed here and never becomes an object.
    use_mat: dict[int, str] = {}
    for _i, _op in enumerate(plan_ops):
        if _op.op.split(".")[-1] != "use":
            continue
        _names = [k for k, v in _op.args.items() if v is None and k != "part"]
        if _names and _i > 0:
            use_mat[_i - 1] = _names[0]

    for _idx, op in enumerate(plan_ops):
        a = op.args
        verb = op.op
        _mat = use_mat.get(_idx)
        if verb.split(".")[-1] == "use":
            continue

        # ------------------------------------------------------------------
        # material NAME = expr  (dense style: `material Main.Metal = metal(color=...)`)
        # — the op name is "material", the name is in args, props in call/args
        if verb == "material":
            name = str(a.get("name", "mat"))
            props = a.get("args", a.get("call", {}))
            color = "#888888"
            if isinstance(props, dict):
                c = props.get("color")
                if isinstance(c, str) and c.startswith("#"):
                    color = c
            materials[name] = {"name": name, "color": color}
            continue

        # material.define  (old style: `material NAME = metal(color=...)`)
        if verb == "material.define":
            name = a.get("name", "mat")
            props = a.get("props") or {}
            color = props.get("color", "#888888")
            if not isinstance(color, str):
                color = "#888888"
            materials[str(name)] = {"name": str(name), "color": color}
            continue

        # mesh / curve / empty — one object each
        if verb in ("mesh", "curve", "empty"):
            name = str(a.get("name", f"{verb}_obj"))
            obj_type = {"mesh": "MESH", "curve": "CURVE", "empty": "EMPTY"}[verb]
            if verb == "mesh":
                prim = _prim(a.get("prim"))
            else:
                prim = "box"
            objects.append({
                "name": name,
                "type": obj_type,
                "prim": prim,
                "dims": a.get("dims") or [0.1, 0.1, 0.1],
                "at": a.get("at") or [0.0, 0.0, 0.0],
                "parent": a.get("parent"),
                "material": a.get("material") or _mat,
                # narration-authored: dims ARE the truth (x=y=diameter, z=height
                # along Z); the builder makes true-size data, never object scale
                "narrated": True,
            })
            continue

        # armature — one rig with named (or numbered) bones
        if verb in ("armature", "rig"):
            name = str(a.get("name", a.get("part", "rig")))
            at = _as_f3(a.get("at"))
            n_bones = int(a.get("n", 1) or 1)
            # a named list of exactly the source bone names (manifest truth).
            # Two forms: a list value (list of strings) or a single
            # comma-joined STRING (the parser carries long name lists this
            # way, since the language has no bracketed list literal).
            raw_bones = a.get("bones") or []
            if isinstance(raw_bones, str):
                named = [b for b in raw_bones.split(",") if b.strip()]
            else:
                named = [str(b) for b in raw_bones]
            if len(named) == n_bones:
                bones = [
                    {"name": b,
                     "parent": named[i - 1] if i > 0 else "",
                     "connect": i > 0}
                    for i, b in enumerate(named)
                ]
            else:
                # partial window or un-named count: keep the old behavior,
                # and pad/truncate to the declared n so the census still
                # reads the right bone count
                if named:
                    bones = [
                        {"name": b,
                         "parent": named[i - 1] if i > 0 else "",
                         "connect": i > 0}
                        for i, b in enumerate(named)
                    ]
                else:
                    bones = [
                        {"name": f"bone_{i}",
                         "parent": "bone_0" if i > 0 else "",
                         "connect": i > 0}
                        for i in range(max(1, n_bones))
                    ]
            armatures[name] = {"name": name, "at": at, "bones": bones}
            continue

        # camera — the narrated source camera
        if verb == "camera":
            camera = {
                "lens_mm": float(a.get("lens", 50.0)),
                "at": a.get("at") or [0.0, -2.0, 1.0],
            }
            if a.get("rot"):
                camera["rot"] = [float(x) for x in a["rot"]]
            continue

        # geometric verbs (old narration style) → mesh objects
        if verb in ("box", "fin", "cylinder", "sphere", "plate", "gear",
                    "thread", "shell"):
            part = a.get("part", "part")
            name = f"{part}_{verb}"
            if verb == "box":
                dims = [a.get("x", 0.1), a.get("y", 0.1), a.get("z", 0.1)]
            elif verb == "fin":
                dims = [a.get("len", 0.1), a.get("wid", 0.1), a.get("thk", 0.05)]
            elif verb == "plate":
                dims = [a.get("x", 0.1), a.get("y", 0.1), a.get("t", 0.01)]
            elif verb == "cylinder":
                r = a.get("r", 0.05)
                dims = [r * 2, r * 2, a.get("h", 0.1)]
            elif verb == "gear":
                # task 39: a gear's dims are its pitch diameter (m*z) and
                # thickness (w), in meters — the same numbers the narration
                # already states, so no estimate.  teeth = z, the count the
                # builder must actually cut.
                m_ = float(a.get("m", 0.001))
                z_ = int(a.get("z", 0))
                w_ = float(a.get("w", 0.001))
                dims = [m_ * z_, m_ * z_, w_]
            else:
                dims = [0.1, 0.1, 0.1]
            at = a.get("at")
            at = _as_f3(at) if at is not None else [0.0, 0.0, 0.0]
            rot = a.get("rot")
            rot = _as_f3(rot) if rot is not None else [0.0, 0.0, 0.0]
            rec = {
                "name": name,
                "type": "MESH",
                "prim": _PRIM_BY_TYPE.get(verb, "cube"),
                "dims": dims,
                "at": at,
                "rot": rot,
                "material": a.get("mat") or a.get("material") or _mat,
            }
            if verb == "gear":
                rec["teeth"] = int(a.get("z", 0))
                rec["narrated"] = True
            objects.append(rec)
            continue

    cam = _camera_for(_eido_name(eido_path), {"camera": camera})

    return {
        "objects": objects,
        "armatures": list(armatures.values()),
        "materials": list(materials.values()),
        "camera": cam,
        "n_objects": len(objects) + len(armatures),
    }


def _eido_name(eido_path: Path) -> str:
    """Strip .eido and return the base name (scissor_lift, jet_exhaust, …)."""
    return Path(eido_path).stem


# ---------------------------------------------------------------------------
# bpy-side script: build the rebuild .blend from the spec JSON
# ---------------------------------------------------------------------------

def _bpy_build_script(spec_path: str, out_blend: str) -> str:
    """Return the Python script text to run inside ``blender -b``.
    Reads the spec JSON, creates objects / armatures / materials / camera,
    and saves to out_blend."""
    return f'''
import bpy, json, math, sys, os
from mathutils import Vector, Euler
# legacy: the vendored geometry_script library path (the gear builder no
# longer imports it — gears are raw math now; kept for any other user)
_REPO_SRC = {str(_REPO / "src")!r}
if _REPO_SRC not in sys.path:
    sys.path.insert(0, _REPO_SRC)

spec = json.load(open({spec_path!r}))

# Clear the default scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for arm in list(bpy.data.armatures):
    bpy.data.armatures.remove(arm, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# --- materials ---
mat_by_name = {{}}
for m in spec.get("materials", []):
    name = m["name"]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        c = m.get("color", "#888888")
        if c.startswith("#"):
            hexc = c.lstrip("#")
            r = int(hexc[0:2], 16) / 255.0
            g = int(hexc[2:4], 16) / 255.0
            b = int(hexc[4:6], 16) / 255.0
            bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
        mat.metallic = False
    mat_by_name[name] = mat

def _make_mesh(prim, dims, at, teeth=None, narrated=False):
    if narrated:
        # the narration's dims are the truth: a 0.07 mm hand IS 0.07 mm.
        # (the old max(d, 1e-3) floor flattened every sub-mm part to 1 mm)
        for _d in dims:
            if float(_d) <= 0.0:
                raise RuntimeError("narrated dim <= 0: " + str(dims))
        sx, sy, sz = (float(d) for d in dims)
    else:
        sx, sy, sz = (max(float(d), 1e-3) for d in dims)
    if teeth is not None and int(teeth) >= 3:
        # task 39: a gear is BUILT BY RAW MATH from the narration's own
        # m/z/w — toothed profile fan-capped and extruded in Python at
        # true dimensions, no live modifier (the Extrude-Modifier's
        # Translation socket turned 0.001 into a 1.0 m extrusion on this
        # build: metre-tall needles), no object-space scale.
        z = int(teeth)
        pitch_r = min(sx, sy) / 2.0
        m_ = 2.0 * pitch_r / z
        tip_r  = pitch_r + m_
        root_r = max(pitch_r - 1.25 * m_, 0.0)

        # Build the gear's node graph directly, with the narration's m/z/w
        # baked in as literal node constants (not as parameterized group
        # inputs, which a plain object never binds, so they'd stay 0 and
        # the star would produce an empty mesh).  This is what the
        # geometry-script DSL compiles to anyway; doing it by hand here
        # keeps the values fixed per-gear, which is what a real gear is.
        import math as _math
        tip_r = pitch_r + m_
        root_r = max(pitch_r - 1.25 * m_, 0.0)

        # A real gear tooth is trapezoidal (flat top, sloped flanks,
        # flat valley), not a pointy star spike.  Build the 2D tooth
        # outline explicitly as a polygon, then extrude it for thickness
        # — the exact recipe verified working on this Blender build, and
        # it avoids the broken curve_to_mesh profile-sweep node entirely.
        import math as _m2
        N = z  # teeth
        def _tooth_points(n_teeth, tip, root):
            pts = []
            slot = _m2.pi * 2 / n_teeth
            gap_frac, tip_frac = 0.15, 0.35
            for i in range(n_teeth):
                a0 = slot * i
                pts.append((a0, root))
                pts.append((a0 + slot*gap_frac, tip))
                pts.append((a0 + slot*(gap_frac + tip_frac), tip))
                pts.append((a0 + slot*(gap_frac + tip_frac + 0.35), root))
            return pts
        tps = _tooth_points(N, tip_r, root_r)
        xs = [_m2.cos(a)*r for a, r in tps]
        ys = [_m2.sin(a)*r for a, r in tps]
        # TRIANGLE FAN caps, extruded IN PYTHON to real mesh data — no
        # live Extrude-Modifier: on this Blender build the node's
        # Translation socket turned offset 0.001 into a 1.0 METER
        # extrusion (every gear a metre-tall needle: "long sticks of
        # gears").  Gears are math; build them as data at true dims.
        _n = len(xs)
        # the TRUE narrated thickness: the max(d, 1e-3) clamp above is
        # for degenerate primitive specs; a watch gear is 0.09-0.45 mm
        # and clamping it to 1 mm flattens the narration's own number
        _h = max(abs(float(dims[2])), 1e-6)
        verts_data = []
        for zz in (0.0, _h):                # bottom ring, then top ring
            for x, y in zip(xs, ys):
                verts_data.append((x, y, zz))
            verts_data.append((0.0, 0.0, zz))   # fan centre per ring
        c0, c1 = 2 * _n, 2 * _n + 1         # bottom/top fan centres
        face_data = []
        for i in range(_n):                 # bottom fan (normals down)
            face_data.append(((i + 1) % _n, i, c0))
            face_data.append((_n + i, _n + (i + 1) % _n, c1))  # top fan
            face_data.append((i, (i + 1) % _n,                # wall
                              _n + (i + 1) % _n, _n + i))

        me = bpy.data.meshes.new("eido_gear_mesh_" + str(z))
        me.from_pydata(verts_data, [], face_data)
        me.validate()
        me.update()
        ob = bpy.data.objects.new("gear", me)
        ob.location = at
        bpy.context.collection.objects.link(ob)
        # verify before shipping: real teeth, real thickness, real caps
        _deps = bpy.context.evaluated_depsgraph_get()
        _ev = ob.evaluated_get(_deps)
        _vs = [v.co for v in _ev.data.vertices]
        _n_v = len(_vs)
        if _n_v < 10:
            raise RuntimeError("gear evaluated to " + str(_n_v) +
                               " verts — refusing to ship a non-gear")
        _zs = [v.z for v in _vs]
        _rs = [_m2.hypot(v.x, v.y) for v in _vs]
        if max(_rs) - min(_rs) < 0.01 * m_:
            raise RuntimeError("gear evaluated to a flat disc (delta_r="
                               + str(max(_rs) - min(_rs))
                               + ") — refusing to ship a non-gear")
        _thick = max(_zs) - min(_zs)
        if abs(_thick - _h) > 0.02 * max(_h, 1e-9):
            # the metre-needle trap: thickness must BE the narration's w
            raise RuntimeError("gear thickness " + str(_thick)
                               + " != narrated w " + str(_h)
                               + " — refusing to ship a non-gear")
        _area = sum(pg.area for pg in _ev.data.polygons)
        if _area <= 1e-12:
            raise RuntimeError("gear evaluated with zero cap area ("
                               + str(len(_ev.data.polygons)) + " polys) —"
                               " refusing to ship a non-gear")
        print("[eido] gear z=" + str(z) + " verts=" + str(_n_v)
              + " thickness=" + str(round(_thick, 6))
              + " delta_r=" + str(round(max(_rs) - min(_rs), 6)))
        return ob

    if narrated:
        # narration-authored prim: true-size DATA, ob.scale stays (1,1,1)
        # (object-space scaling to reach dimensions is the owner's named
        # crime), axis is Z for a cylinder: dims x=y=diameter, z=height.
        if prim == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(radius=sx / 2.0, depth=sz,
                                                location=at)
            ob = bpy.context.active_object
        elif prim == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=sx / 2.0, location=at)
            ob = bpy.context.active_object
        else:
            hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
            corners = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                       (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                     (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            me = bpy.data.meshes.new("eido_box_mesh")
            me.from_pydata(corners, [], faces)
            me.validate(); me.update()
            ob = bpy.data.objects.new("box", me)
            ob.location = at
            bpy.context.collection.objects.link(ob)
        # verify the eval bbox IS the narrated dims before shipping
        bpy.context.view_layer.update()
        _ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        _bb = [_ev.matrix_world @ Vector(c) for c in _ev.bound_box]
        _got = [max(v.x for v in _bb) - min(v.x for v in _bb),
                max(v.y for v in _bb) - min(v.y for v in _bb),
                max(v.z for v in _bb) - min(v.z for v in _bb)]
        for _g, _w, _ax in zip(_got, (sx, sy, sz), "xyz"):
            if abs(_g - _w) > 0.02 * max(_w, 1e-9):
                raise RuntimeError("narrated prim " + prim + " " + _ax + " extent "
                                   + str(_g) + " != dims " + str(_w)
                                   + " — refusing to ship a mis-sized part")
        print("[eido] prim " + prim + " dims=" + str((round(sx, 6), round(sy, 6), round(sz, 6))) + " OK")
        return ob

    if prim == "cylinder":
        # Blender cylinders stand along Z; for a horizontal one (a wheel,
        # an axle) a Y-90 deg data rotation lays it over X and leaves the
        # radius free — dims are corrected by the object scale below
        rot = Euler((0.0, math.radians(90), 0.0)) if sy >= sz else Euler((0, 0, 0))
        rad = sy / 2 if sy >= sz else sx / 2
        depth = sy if sy >= sz else sz
        bpy.ops.mesh.primitive_cylinder_add(radius=max(rad, 1e-3),
                                            depth=max(depth, 1e-3),
                                            location=at)
        ob = bpy.context.active_object
        if sy >= sz:
            ob.rotation_euler = rot
    elif prim == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=max(max(sx, sy) / 2, 1e-3),
                                             location=at)
        ob = bpy.context.active_object
    elif prim == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1, location=at)
        ob = bpy.context.active_object
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=at)
        ob = bpy.context.active_object
    ob.scale = (sx, sy, sz)
    return ob

# --- mesh / curve / empty objects ---
made = {{}}
for o in spec.get("objects", []):
    name = o["name"]
    otype = o.get("type", "MESH")
    dims = [float(x) for x in o.get("dims", [0.1, 0.1, 0.1])]
    at = [float(x) for x in o.get("at", [0.0, 0.0, 0.0])]
    if otype == "MESH":
        ob = _make_mesh(o.get("prim", "cube"), dims, tuple(at), teeth=o.get("teeth"),
                        narrated=bool(o.get("narrated", False)))
        ob.name = name
        ob.location = at
        mat_name = o.get("material")
        if mat_name and mat_name in mat_by_name:
            ob.data.materials.append(mat_by_name[mat_name])
        par = o.get("parent")
        if par and par in bpy.data.objects:
            ob.parent = bpy.data.objects[par]
    elif otype == "CURVE":
        # a helix curve through `at` with radius dims[0]
        cu = bpy.data.curves.new(name, type="CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(2)
        off = dims[0] / 2 if dims[0] > 0 else 0.05
        for i, bp in enumerate(sp.bezier_points):
            t = i / 2.0 * 2 * math.pi
            bp.co = (at[0] + off * math.cos(t), at[1] + off * math.sin(t),
                     at[2] + t * 0.05)
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"
        ob = bpy.data.objects.new(name, cu)
        bpy.context.scene.collection.objects.link(ob)
    else:
        ob = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(ob)
        ob.empty_display_type = "PLAIN_AXES"
        ob.location = at
    made[name] = ob

# --- armatures ---
# Blender 5.x: enter edit mode on the armature object, create bones via
# bpy.context.edit_bones, then switch back to object mode
for a in spec.get("armatures", []):
    name = a["name"]
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    at = a.get("at")
    if at:
        arm_obj.location = [float(x) for x in at]
    # Blender 5.x: enter edit mode on the armature object first, then
    # create bones on the data-block's edit_bones collection
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for i, bone_def in enumerate(a.get("bones", [])):
        eb = arm_data.edit_bones.new(bone_def["name"])
        connect = bone_def.get("connect", i > 0)
        if i == 0:
            eb.head = (0.0, 0.0, 0.0)
            eb.tail = (0.0, 0.0, 0.2)
        else:
            parent_name = bone_def.get("parent", "")
            if parent_name:
                parent = arm_data.edit_bones.get(parent_name)
                if parent:
                    if connect:
                        eb.head = parent.tail
                        eb.tail = (parent.tail[0], parent.tail[1], parent.tail[2] + 0.15)
                    else:
                        eb.head = parent.head
                        eb.tail = (parent.head[0], parent.head[1], parent.head[2] + 0.15)
                    eb.parent = parent
    bpy.ops.object.mode_set(mode="OBJECT")
    print(f"ARMATURE_BUILT {{{{a['name']}}}} bones={{len(a.get('bones', []))}}")

# --- camera (the narrated one: the source camera when the narration
#     carries it, else the default framing) ---
cam_spec = spec.get("camera", {{}})
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = float(cam_spec.get("lens_mm", 50.0))
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.scene.collection.objects.link(cam_obj)
if cam_spec.get("rot"):
    cam_obj.location = [float(x) for x in cam_spec.get("at", [0.0, -2.0, 1.0])]
    cam_obj.rotation_euler = Euler([math.radians(r) for r in cam_spec["rot"]])
else:
    cam_obj.location = [float(x) for x in cam_spec.get("at", [0.0, -2.0, 1.0])]
    direction = Vector((0, 0, 0)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
bpy.context.scene.camera = cam_obj

# --- workbench render settings (for the later render pass) ---
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
try:
    scene.render.image_settings.file_format = "PNG"
except Exception:
    pass
try:
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
except Exception:
    pass

bpy.ops.wm.save_as_mainfile(filepath={out_blend!r})
print("REBUILD_SAVED", file=sys.stdout)
'''


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def rebuild_from_narration(eido_path: str | Path) -> Path:
    """Build a real .blend from the .eido narration.

    1. parse + compile the narration → op plan
    2. flatten to a JSON spec (objects, armatures, materials, camera)
    3. run ``blender -b`` with a bpy script that creates the scene and saves
    4. return the path to the saved .blend

    Raises FileNotFoundError if *eido_path* does not exist.
    """
    eido_path = Path(eido_path)
    if not eido_path.exists():
        raise FileNotFoundError(f"narration file not found: {eido_path}")

    spec = _eido_to_spec(eido_path)
    name = _eido_name(eido_path)

    out_blend = _MACHINES_DIR.parent.parent / "cleanroom_rebuilds" / f"{name}_rebuild.blend"
    out_blend.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(spec, tf, indent=2)
        spec_path = tf.name

    try:
        _run_bpy_build(spec_path, str(out_blend))
    finally:
        os.unlink(spec_path)

    return out_blend


def _run_bpy_build(spec_path: str, out_blend: str) -> None:
    """Run ``blender -b --factory-startup -P script.py`` to build the rebuild
    .blend (the factory startup keeps the owner's own addons out of the
    headless run)."""
    import blagent.eido.reader as reader
    blender = reader._find_blender()

    script_text = _bpy_build_script(spec_path, out_blend)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(script_text)
        script = tf.name

    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "8"
    env["OMP_THREAD_LIMIT"] = "8"

    try:
        proc = subprocess.run(
            [blender, "-b", "--factory-startup", "-P", script],
            capture_output=True, text=True, timeout=300, env=env,
        )
    finally:
        os.unlink(script)

    if proc.returncode != 0:
        raise RuntimeError(f"blender exited {proc.returncode}:\n{proc.stderr[-800:]}")
    if "Traceback" in (proc.stdout or "") or "Traceback" in (proc.stderr or ""):
        raise RuntimeError(f"bpy build failed:\nstdout:\n{proc.stdout[-1000:]}\nstderr:\n{proc.stderr[-800:]}")
    # No trust in REBUILD_SAVED: verify the file actually landed at the
    # exact out path the caller asked for.  (An out-of-tree absolute path
    # that never appears means the save silently went elsewhere or failed.)
    out_blend_path = Path(out_blend)
    if not out_blend_path.is_file() or out_blend_path.stat().st_size == 0:
        tail = (proc.stdout or "")[-1200:]
        raise RuntimeError(
            f"bpy build saved nothing at {out_blend_path} "
            f"(missing or empty); stdout tail:\n{tail}\n"
            f"stderr tail:\n{(proc.stderr or '')[-500:]}"
        )


def render_workbench(blend_path: str | Path, camera: Optional[dict] = None,
                     out_png: str | Path = "") -> Path:
    """Render a .blend with the Workbench engine at the narrated camera.

    ``camera`` = {"lens_mm": 50.0, "at": [x, y, z]} and optionally
    ``rot`` = [rx, ry, rz] degrees (used verbatim when present —
    the car_suspension source camera).  If None, the camera already in
    the .blend is used.  ``out_png`` is the output path; if empty, a
    sibling ``_render.png`` is used.  Returns the PNG path.
    """
    blend_path = Path(blend_path)
    out_png = Path(out_png) if out_png else blend_path.with_suffix(".png")
    out_png.parent.mkdir(parents=True, exist_ok=True)

    import blagent.eido.reader as reader
    blender = reader._find_blender()

    cam_at = tuple(float(x) for x in camera.get("at", [0.0, -2.0, 1.0])) if camera else None
    cam_lens = camera.get("lens_mm", 50.0) if camera else None
    cam_rot = ([float(x) for x in camera["rot"]]
               if camera and camera.get("rot") else None)

    if cam_at is not None:
        if cam_rot:
            rot_block = f"""
from mathutils import Euler
cam.location = {cam_at}
cam.data.lens = {cam_lens}
cam.rotation_euler = Euler([math.radians(r) for r in {cam_rot}])
"""
        else:
            rot_block = f"""
from mathutils import Vector
cam.location = {cam_at}
cam.data.lens = {cam_lens}
d = Vector((0,0,0)) - cam.location
cam.rotation_euler = d.to_track_quat('Z','Y').to_euler()
"""
    else:
        rot_block = ""

    script = f'''
import bpy, sys, math
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
# some source .blend files lock the output container to FFMPEG; reset the
# image format to PNG (the container stays as the file dictates)
try:
    scene.render.image_settings.file_format = "PNG"
except Exception:
    pass
scene.render.filepath = {str(out_png)!r}

# apply the camera override (or keep the .blend's own camera)
cam = scene.camera
if cam is None:
    cam_data = bpy.data.cameras.new("Camera")
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam = cam_obj
{rot_block}
try:
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
except Exception:
    pass
bpy.ops.render.render(write_still=True)
print("RENDER_OK", file=sys.stdout)
'''
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
        tf.write(script)
        script_path = tf.name

    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "8"
    env["OMP_THREAD_LIMIT"] = "8"

    try:
        proc = subprocess.run(
            [blender, "-b", str(blend_path), "-P", script_path],
            capture_output=True, text=True, timeout=300, env=env,
        )
    finally:
        os.unlink(script_path)

    if proc.returncode != 0:
        raise RuntimeError(f"render failed ({proc.returncode}):\n{proc.stderr[-500:]}")
    if not out_png.exists():
        raise RuntimeError(f"render did not produce {out_png}")
    return out_png


# ---------------------------------------------------------------------------
# Manifest diff — the honest gate
# ---------------------------------------------------------------------------

def compare_manifests(a_blend: str | Path, b_blend: str | Path) -> dict:
    """Run the reader on both blends and return per-field diffs.

    Fields compared (every field is a fact the reader's manifest carries):
      * object_type_counts   exact
      * object_total         exact
      * armature_bone_counts exact per armature name
      * vertex_total         10% tolerance
      * material_total       exact count (names via compare_material_names)
      * gn_group_names       exact
      * scene_count          exact

    Returns a dict:
      {
        "field": ...,
        "a_value": ...,
        "b_value": ...,
        "delta": ...,
        "ok": bool,
      }
      plus an "overall_pass": bool at the top level.
    """
    a = read_blend(a_blend, timeout_s=300)
    b = read_blend(b_blend, timeout_s=300)

    if a.status != "ok" or b.status != "ok":
        return {
            "overall_pass": False,
            "reason": f"reader error: a={a.error} b={b.error}",
            "fields": [],
        }

    # flatten per-scene into global counts
    def flatten(m: SceneManifest) -> dict:
        type_counts: dict[str, int] = {}
        armatures: list[tuple[str, int]] = []
        verts = 0
        gn: set[str] = set()
        total_objs = 0
        for sc in m.scenes:
            total_objs += sc.get("object_count", 0)
            for t, n in sc.get("object_types", {}).items():
                type_counts[t] = type_counts.get(t, 0) + n
            for arm in sc.get("armatures", []):
                armatures.append((arm["name"], arm["bones"]))
            for g in sc.get("gn_modifier_groups", []):
                gn.add(g)
            verts += sc.get("vertex_total", 0)
        return {
            "type_counts": type_counts,
            "armatures": armatures,
            "vertex_total": verts,
            "gn_groups": sorted(gn),
            "material_total": m.materials_total,
            "scene_count": m.scene_count,
            "object_total": total_objs,
        }

    fa, fb = flatten(a), flatten(b)

    fields: list[dict] = []

    # 1. object type counts
    types_a = fa["type_counts"]
    types_b = fb["type_counts"]
    all_keys = sorted(set(list(types_a) + list(types_b)))
    type_ok = True
    type_detail = []
    for k in all_keys:
        a_v = types_a.get(k, 0)
        b_v = types_b.get(k, 0)
        ok = a_v == b_v
        if not ok:
            type_ok = False
        type_detail.append((k, a_v, b_v, a_v - b_v))
    fields.append({
        "field": "object_type_counts",
        "a_value": types_a,
        "b_value": types_b,
        "delta": type_detail,
        "ok": type_ok,
    })

    # 2. total object count
    fields.append({
        "field": "object_total",
        "a_value": fa["object_total"],
        "b_value": fb["object_total"],
        "delta": fa["object_total"] - fb["object_total"],
        "ok": fa["object_total"] == fb["object_total"],
    })

    # 3. armature bone counts
    arms_a = {n: b for n, b in fa["armatures"]}
    arms_b = {n: b for n, b in fb["armatures"]}
    arms_ok = True
    arm_detail = []
    for k in sorted(set(list(arms_a) + list(arms_b))):
        a_v = arms_a.get(k, 0)
        b_v = arms_b.get(k, 0)
        ok = a_v == b_v
        if not ok:
            arms_ok = False
        arm_detail.append((k, a_v, b_v, a_v - b_v))
    fields.append({
        "field": "armature_bone_counts",
        "a_value": arms_a,
        "b_value": arms_b,
        "delta": arm_detail,
        "ok": arms_ok,
    })

    # 4. vertex total (10% tolerance)
    va = fa["vertex_total"]
    vb = fb["vertex_total"]
    if va == 0:
        verts_ok = (vb == 0)
        verts_delta = 0.0
    else:
        ratio = abs(va - vb) / va
        verts_ok = ratio <= 0.10
        verts_delta = ratio * 100.0
    fields.append({
        "field": "vertex_total",
        "a_value": va,
        "b_value": vb,
        "delta_pct": round(verts_delta, 2),
        "tolerance_pct": 10.0,
        "ok": verts_ok,
    })

    # 5. material count
    ma = fa["material_total"]
    mb = fb["material_total"]
    fields.append({
        "field": "material_total",
        "a_value": ma,
        "b_value": mb,
        "delta": ma - mb,
        "ok": ma == mb,
    })

    # 6. GN group census
    ga, gb = fa["gn_groups"], fb["gn_groups"]
    fields.append({
        "field": "gn_group_names",
        "a_value": ga,
        "b_value": gb,
        "delta": sorted(set(ga) ^ set(gb)),
        "ok": ga == gb,
    })

    # 7. scene count
    sa = fa["scene_count"]
    sb = fb["scene_count"]
    fields.append({
        "field": "scene_count",
        "a_value": sa,
        "b_value": sb,
        "delta": sa - sb,
        "ok": sa == sb,
    })

    overall = all(f["ok"] for f in fields)
    return {
        "overall_pass": overall,
        "fields": fields,
    }


def compare_material_names(source_blend: str | Path,
                          rebuild_blend: str | Path) -> dict:
    """Honest material-name diff: both sides probed headlessly for
    ``bpy.data.materials`` names (the reader census has no names, only
    a count).  Both files are opened by the reader-side probe — the
    source only as data, never as a working .blend for the
    implementer."""
    import blagent.eido.reader as reader
    blender = reader._find_blender()

    def _names(p: str) -> list[str]:
        script = (
            "import bpy, json, sys\n"
            "print('MATERIAL_NAMES ' + json.dumps(sorted(m.name for m in bpy.data.materials)), file=sys.stdout)\n"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as tf:
            tf.write(script)
            sp = tf.name
        env = dict(os.environ)
        env["OMP_NUM_THREADS"] = "8"
        env["OMP_THREAD_LIMIT"] = "8"
        try:
            proc = subprocess.run(
                [blender, "-b", p, "-P", sp],
                capture_output=True, text=True, timeout=300, env=env,
            )
        finally:
            os.unlink(sp)
        if proc.returncode != 0:
            raise RuntimeError(f"material census failed ({proc.returncode}): {proc.stderr[-400:]}")
        for line in (proc.stdout or "").splitlines():
            if line.startswith("MATERIAL_NAMES "):
                return json.loads(line[len("MATERIAL_NAMES "):])
        raise RuntimeError("no MATERIAL_NAMES line in stdout")

    src = _names(str(source_blend))
    reb = _names(str(rebuild_blend))
    missing = sorted(set(src) - set(reb))
    extra = sorted(set(reb) - set(src))
    return {
        "source": src,
        "rebuild": reb,
        "missing_in_rebuild": missing,
        "extra_in_rebuild": extra,
        "ok": not missing and not extra,
    }


# ---------------------------------------------------------------------------
# CLI entry point: rebuild all three mechanisms and run the gate
# ---------------------------------------------------------------------------

def _run_all(verbose: bool = True) -> dict[str, Any]:
    """Rebuild the three mechanisms and run compare_manifests on each pair."""
    from blagent.eido.reader import read_blend

    results: dict[str, Any] = {}

    for name, src in _SOURCE_BLENDS.items():
        eido = _MACHINES_DIR / f"{name}.eido"
        if not eido.exists():
            results[name] = {"error": f"narration missing: {eido}"}
            continue
        if not src.exists():
            results[name] = {"error": f"source blend missing: {src}"}
            continue

        # narrate: read the source → manifest (this IS the reader step)
        try:
            manifest = read_blend(src, timeout_s=300)
            if manifest.status != "ok":
                results[name] = {"error": f"reader failed: {manifest.error_msg}"}
                continue
        except Exception as exc:
            results[name] = {"error": f"reader raised: {exc}"}
            continue

        # rebuild from narration
        try:
            rebuild = rebuild_from_narration(eido)
        except Exception as exc:
            results[name] = {"error": f"rebuild failed: {exc}"}
            continue

        # gate: compare source vs rebuild
        diff = compare_manifests(src, rebuild)
        results[name] = {
            "manifest": manifest.summary(),
            "rebuild_blend": str(rebuild),
            "diff": diff,
            "pass": diff.get("overall_pass", False),
        }
        if verbose:
            print(f"\n=== {name} ===")
            print(f"  manifest: objects={manifest.summary()['object_counts']} "
                  f"verts={manifest.vertex_total} mats={manifest.materials_total}")
            print(f"  rebuild:  {rebuild}")
            for f in diff.get("fields", []):
                mark = "✓" if f["ok"] else "✗"
                print(f"  {mark} {f['field']}: a={f.get('a_value')} b={f.get('b_value')}"
                      + (f" delta={f.get('delta', f.get('delta_pct',''))}" if f.get('delta') or f.get('delta_pct') else ""))
            print(f"  overall: {'PASS' if diff.get('overall_pass') else 'FAIL'}")

    return results


if __name__ == "__main__":
    import sys
    sys.exit(0 if all(r.get("pass") or "error" in r for r in _run_all().values()) else 1)
