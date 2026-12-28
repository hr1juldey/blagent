"""probe_edge_angle: what Claude's BL_Masks group and 'low' cause really do, measured in Blender 5.3 (the bpy module).

Run from the repo root:  taskset -c 0-7 .venv/bin/python docs/design/materials_2026-12-28/probe_edge_angle.py
No GUI, nothing of the owner's scene: a throwaway file, three meshes, the module's own mask_group()/add_masks()/
compile_material()/_render(), the attributes and pixels read back. Also times ONE render of the fit loop on CPU,
against the claim "27 to 51 seconds per material".
"""
import sys, os, time
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blagent_matlab as M                       # noqa: E402

S = 1.5                                           # a 3 m cube


def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def read(ob, attr):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    a = me.attributes.get(attr)
    v = np.array([d.value for d in a.data]) if a else np.full(len(me.vertices), np.nan)
    co = np.array([list(p.co) for p in me.vertices])
    ev.to_mesh_clear()
    return co, v


cube = mesh_obj("cube", [(x, y, z) for z in (-S, S) for y in (-S, S) for x in (-S, S)],
                [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)])
corner = mesh_obj("corner", [(0, 0, 0), (3, 0, 0), (3, 3, 0), (0, 3, 0), (0, 0, 3), (0, 3, 3)],
                  [(0, 1, 2, 3), (0, 3, 5, 4)])   # floor (normal +z) meets wall (normal +x): a concave edge along y at x = 0, z = 0

print("== A. the sign of Edge Angle through Claude's group (it wants bl_edge HIGH on convex edges, bl_cavity HIGH in concave ones) ==")
M.add_masks(cube, 1)
co, e = read(cube, "bl_edge"); _, c = read(cube, "bl_cavity")
ax = np.abs(co)
on_edge = (ax.max(1) > S - .01) & ((ax < .01).sum(1) == 0)          # on a cube edge, not a corner
in_face = (ax > S - .01).sum(1) == 1                                 # inside a face
print(f"  cube, Subdivide 1: bl_edge on the edges  max {e[on_edge].max():.3f}  mean {e[on_edge].mean():.3f};  inside the faces max {e[in_face].max():.3f}")
print(f"                    bl_cavity on the edges max {c[on_edge].max():.3f};  inside the faces max {c[in_face].max():.3f}")
M.add_masks(corner, 1)
co, e = read(corner, "bl_edge"); _, c = read(corner, "bl_cavity")
on_concave = (co[:, 0] < .01) & (co[:, 2] < .01) & (co[:, 1] > .01) & (co[:, 1] < 2.99)
print(f"  concave floor/wall edge, Subdivide 1: bl_edge max {e[on_concave].max():.3f};  bl_cavity max {c[on_concave].max():.3f}")

print("== B. the width of the wear band in METRES on the 3 m cube ==")
for lvl in (1, 3):
    M.add_masks(cube, lvl)
    co, e = read(cube, "bl_edge")
    face = co[:, 0] > S - .01                                        # the +x face
    d = np.minimum(S - np.abs(co[face][:, 1]), S - np.abs(co[face][:, 2]))   # distance to the nearest cube edge
    ys = np.unique(np.round(co[face][:, 1], 3)); cell = ys[1] - ys[0]
    band = np.unique(np.round(d[e[face] > .05], 3))
    print(f"  Subdivide {lvl}: cell {cell:.3f} m; bl_edge > 0.05 only at {band.tolist()} m from the edge (band width = one cell); max bl_edge {e.max():.3f}")

print("== C. the cost of the fit loop's ONE render (M._render: 160 px, 8 samples, Cycles CPU) and of compile_material's probe renders ==")
spec = {"name": "probe", "layers": [{"preset": "concrete"}, {"preset": "moss", "coverage": .3, "cause": "low", "bias": .3}]}
t0 = time.time(); mat = M.compile_material(spec); t1 = time.time()
print(f"  compile_material (two quantile probe renders included): {t1 - t0:.2f} s; cost {mat['bl_cost']} of {M.BUDGET}")
for i in range(3):
    t0 = time.time(); px = M._render(mat, 160, 1.0, wall=True)
    print(f"  render {i + 1}: {time.time() - t0:.2f} s; mean linear rgb {px.reshape(-1, 3).mean(0).round(4)}")

print("== D. coverage is calibrated on the field alone; a cause with a bias moves it (moss made red, coverage 0.3, plane 1 m) ==")
def moss_fraction(cause, bias):
    m = M.compile_material({"name": f"cov_{cause}_{bias}", "layers": [{"preset": "concrete"},
                              {"preset": "moss", "color": ["#ff0000", "#ff0000"], "coverage": .3, "soft": .05, "cause": cause, "bias": bias}]})
    px = M._render(m, 160, 1.0, wall=True)
    return float(((px[..., 0] - px[..., 1]) > .1).mean())
print(f"  red pixels: cause none {moss_fraction('none', 0):.0%} (asked 30%);  cause low, bias 0 {moss_fraction('low', 0):.0%};  cause low, bias 0.3 {moss_fraction('low', .3):.0%};  cause up, bias 0.3 {moss_fraction('up', .3):.0%}")
print("  ('low' reads Texture Coordinate > Generated: 0..1 over the OBJECT's own bounding box, so on a window sill it is the whole sill; the harness keeps objects at the origin with world-coordinate vertices, so only a floor-to-eave wall object gets a ground-referenced band)")
