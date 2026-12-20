"""Material census of an evaluated object in the live Blender: faces, bounds per material, and anything outside the shell.

usage: uv run python mat_census.py <object> [x_min x_max y_min y_max z_min z_max]
"""
import json
import sys

sys.path.insert(0, "/home/riju279/Documents/code/blagent/src")
from blagent.plugins import geo  # noqa: E402

ob_name = sys.argv[1]
shell = [float(x) for x in sys.argv[2:8]] if len(sys.argv) >= 8 else None
code = f"""
ob = bpy.data.objects[{ob_name!r}]
dg = bpy.context.evaluated_depsgraph_get()
ev = ob.evaluated_get(dg)
me = ev.to_mesh()
mats = [m.name if m else "" for m in ev.data.materials]
census = {{}}
outside = {{}}
for p in me.polygons:
    mn = mats[p.material_index] if p.material_index < len(mats) else "?"
    d = census.setdefault(mn, [0, 9, -9, 9, -9, 9, -9])
    d[0] += 1
    for v in p.vertices:
        co = me.vertices[v].co
        d[1], d[2], d[3], d[4], d[5], d[6] = min(d[1], co.x), max(d[2], co.x), min(d[3], co.y), max(d[4], co.y), min(d[5], co.z), max(d[6], co.z)
        if {shell!r} and not ({shell[0] if shell else 0} <= co.x <= {shell[1] if shell else 0} and {shell[2] if shell else 0} <= co.y <= {shell[3] if shell else 0} and {shell[4] if shell else 0} <= co.z <= {shell[5] if shell else 0}):
            o = outside.setdefault(mn, 0)
            outside[mn] = o + 1
ev.to_mesh_clear()
result = {{"faces": len(me.polygons) if False else sum(d[0] for d in census.values()), "materials": {{k: [d[0]] + [round(x, 3) for x in d[1:]] for k, d in sorted(census.items())}}, "outside_shell_vertices": outside}}
"""
c = geo._client(9841)
r = c.request("act", {"ops": [{"op": "script.run", "args": {"code": geo.PRE + code, "rollback": 0}}]})
res = r.get("result", {}).get("ops", [{}])
print(json.dumps(res[0].get("result") if res and res[0].get("ok") else r.get("result", {}).get("refusal") or r)[:4000])
