"""relations.read: who drives what, who touches what. Constraints, drivers,
modifiers, parenting, rigid body groups. All data, no render."""
from __future__ import annotations

import json


def relations(code: str) -> dict:
    """Run inside Blender (via script.run), return the relations dict.
    Called from the host side with c.act({'ops':[{'op':'script.run','args':{'code': code}}]})."""
    return None  # placeholder: the host builds code and passes it in


RELATIONS_CODE = '''
import bpy, json
out = {"parents": [], "constraints": [], "drivers": [], "modifiers": [], "rigids": []}
for o in bpy.data.objects:
    if o.parent:
        out["parents"].append({"name": o.name, "parent": o.parent.name})
    for c in o.constraints:
        tgt = c.sub_target if c.sub_target else ""
        out["constraints"].append({"name": o.name, "type": c.type, "target": c.target.name if c.target else "", "sub": tgt})
# drivers: in Blender 5.3 an FCurve keeps its expressions in its data dict
for o in bpy.data.objects:
    ad = o.animation_data
    if ad is None:
        continue
    for fc in (ad.drivers or []):
        for v in (getattr(fc, "variables", None) or []):
            out["drivers"].append({"name": o.name, "path": fc.data_path,
                                  "expr": v.expression or "",
                                  "vars": [vv.name for vv in v.variables]})
for o in bpy.data.objects:
    if o.type == "MESH" and o.modifiers:
        out["modifiers"].append({"name": o.name, "kinds": [m.type for m in o.modifiers]})
for o in bpy.data.objects:
    for rbg in (o.rigid_body_object.groups if hasattr(o, "rigid_body_object") else []):
        pass
    rb = getattr(o, "rigid_body_object", None)
    if rb is not None:
        out["rigids"].append({"name": o.name, "kinds": [g.name for g in (getattr(rb, "groups", None) or [])]})
result = out
'''


def extract(client, rid="x") -> dict:
    d = client.act({"ops": [{"op": "script.run", "args": {"code": RELATIONS_CODE}}]})
    if d["result"]["status"] != "passed":
        raise RuntimeError(json.dumps(d.get("refusal")))
    return d["result"]["ops"][0]["result"]
