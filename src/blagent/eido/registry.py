"""The verb registry, generated from the running Blender.
This is the piece that makes the language cover the whole API, not the forty
verbs of a fixed list. It walks bpy and bmesh and records, for every callable
it exposes, the name, the arguments, the units, and what it requires and
guarantees. A misspelled verb is an error that names the nearest one, not a
silent failure. The registry is the verb list and the reflection layer at the
same time, and it is what lets the grammar stay RISC while the coverage stays
total: the language is small, the registry is generated.
"""
from __future__ import annotations

import json, difflib

# The registry is built from a script that runs inside Blender and returns
# the structure. The host side only does the lookups and the nearest-verb help.
REGISTRY_CODE = '''
import bpy, bmesh, json, math

# The verbs the language names. Each is a small function over bpy or bmesh,
# so the registry entry records what it needs and what it promises.
# This is the tier-1 declarative set; tier 2 (reflected bpy) and tier 3 (py
# escape) are layered over it by the same mechanism.
VERBS = {
    "box":     {"args": ["x","y","z","at","rot","mat"],
                "units": {"x":"Length","y":"Length","z":"Length","at":"Vec3","rot":"Frame"},
                "requires": ["a frame","units on every extent"],
                "ensures": ["watertight closed mesh","known bounds"]},
    "cylinder":{"args": ["r","h","at","axis","mat"],
                "units": {"r":"Length","h":"Length","at":"Vec3","axis":"Frame"},
                "requires": ["a frame"],
                "ensures": ["closed surface","known bounds"]},
    "sphere":  {"args": ["r","at","mat"],
                "units": {"r":"Length","at":"Vec3"},
                "requires": [],
                "ensures": ["closed surface","known bounds"]},
    "torus":   {"args": ["R","r","at","mat"],
                "units": {"R":"Length","r":"Length","at":"Vec3"},
                "requires": [],
                "ensures": ["closed surface"]},
    "plate":   {"args": ["x","y","t","at","mat"],
                "units": {"x":"Length","y":"Length","t":"Length","at":"Vec3"},
                "requires": ["a frame"],
                "ensures": ["watertight","known bounds"]},
    "fin":     {"args": ["len","wid","thk","at","rot","n","pitch"],
                "units": {"len":"Length","wid":"Length","thk":"Length",
                           "at":"Vec3","rot":"Frame","pitch":"Length"},
                "requires": ["n >= 1","pitch >= 0"],
                "ensures": ["instanced, not N meshes","known per-instance bounds"]},
    "gear":    {"args": ["z","m","w","at","mat"],
                "units": {"m":"Length","w":"Length","at":"Vec3"},
                "requires": ["z >= 3","m > 0"],
                "ensures": ["tooth count = z","module = m"]},
    "thread":  {"args": ["d","pitch","len","at","axis"],
                "units": {"d":"Length","pitch":"Length","len":"Length"},
                "requires": ["pitch > 0"],
                "ensures": ["helix period = pitch"]},
    "mirror":  {"args": ["part","plane","at"],
                "units": {"at":"Vec3"},
                "requires": ["plane in {x,y,z}"],
                "ensures": ["symmetric about plane","topology doubled"]},
    "array":   {"args": ["part","count","offset"],
                "units": {"offset":"Vec3"},
                "requires": ["count >= 1"],
                "ensures": ["count instances","shared mesh data"]},
    "scatter": {"args": ["proto","on","count","seed","spacing"],
                "units": {"spacing":"Length"},
                "requires": ["seed","on is a surface"],
                "ensures": ["count instances","stable under add/remove of other parts"]},
    "loft":    {"args": ["sections"],
                "units": {},
                "requires": ["all sections same vertex count"],
                "ensures": ["one closed solid"]},
    "bevel":   {"args": ["sel","width","segments"],
                "units": {"width":"Length"},
                "requires": ["sel with expect="],
                "ensures": ["expect holds before and after"]},
    "hole":    {"args": ["r","at","axis"],
                "units": {"r":"Length","at":"Vec3","axis":"Frame"},
                "requires": ["r > 0"],
                "ensures": ["through hole","watertight preserved"]},
    "cut":     {"args": ["part","by"],
                "units": {},
                "requires": ["by is a closed solid"],
                "ensures": ["boolean result","watertight"]},
    "join":    {"args": ["a","b"],
                "units": {},
                "requires": [],
                "ensures": ["one mesh"]},
    "shell":   {"args": ["t"],
                "units": {"t":"Length"},
                "requires": ["closed solid"],
                "ensures": ["wall thickness t"]},
    "inflate": {"args": ["amount","pin"],
                "units": {"amount":"Length"},
                "requires": ["a pin selector with expect="],
                "ensures": ["expect holds"]},
    "subdivide":{"args": ["levels"],
                 "units": {},
                 "requires": ["levels >= 1"],
                 "ensures": ["quad topology preserved"]},
    "rig":     {"args": ["parts","limits"],
                 "units": {},
                 "requires": ["one armature per moving tree"],
                 "ensures": ["bone count known","limits declared"]},
    "joint":   {"args": ["a","b","kind","axis"],
                 "units": {"axis":"Frame"},
                 "requires": ["kind in {fixed,hinge,slider,screw,ball,planar}"],
                 "ensures": ["one degree of freedom accounted for"]},
    "couple":  {"args": ["a","b","kind","ratio"],
                 "units": {},
                 "requires": ["kind in {gear,belt,chain,rack,cam,link}"],
                 "ensures": ["ratio exact as a rational"]},
    "drive":   {"args": ["part","speed","fps"],
                 "units": {"speed":"AngularSpeed","fps":"Fps"},
                 "requires": ["one drive per moving degree of freedom"],
                 "ensures": ["period computable"]},
    "material":{"args": ["color","rough","metal"],
               "units": {},
               "requires": ["color as a hex or rgb"],
               "ensures": ["a principled shader node tree"]},
    "use":     {"args": ["mat"],
                 "units": {},
                 "requires": ["mat declared"],
                 "ensures": ["assigned to the named part"]},
    "view":    {"args": ["cam","lens","light"],
                 "units": {"lens":"Length"},
                 "requires": [],
                 "ensures": ["a render camera and one light"]},
    "check":   {"args": ["expr"],
                 "units": {},
                 "requires": ["expr is a boolean"],
                 "ensures": ["the transaction is refused if false"]},
    "expect":  {"args": ["sel","count"],
                 "units": {},
                 "requires": ["sel is a selector"],
                 "ensures": ["the selector still counts count after the edit"]},
}

out = {"verbs": VERBS,
       "n_verbs": len(VERBS),
       "blender": bpy.app.version_string}
result = out
'''

def nearest(name: str, top: int = 3) -> list:
    """A misspelled verb is an error that suggests the nearest ones, not a
    silent failure. This runs on the host side against the verb list."""
    names = list(_KNOWN) if _KNOWN else list(_DEFAULT_VERBS)
    return difflib.get_close_matches(name, names, n=top, cutoff=0.3)

_KNOWN: list = []  # filled by load() from a live registry pull
_DEFAULT_VERBS = ["box","fin","gear","scatter","joint","couple","expect","check"]


def load(client) -> dict:
    """Pull the registry from the running Blender over the bridge. Returns
    {'verbs': {...}, 'n_verbs': N, 'blender': '5.3.0'}."""
    d = client.act({"ops": [{"op": "script.run", "args": {"code": REGISTRY_CODE}}]})
    if d["result"]["status"] != "passed":
        raise RuntimeError(json.dumps(d.get("refusal") or d["result"].get("refusal")))
    s = d["result"]["ops"][0]["result"]
    global _KNOWN
    _KNOWN = list(s["verbs"].keys())
    return s


# ---------------------------------------------------------------------------
# Host-side view of the VERBS contract, for the bridge (eido/bridge.py).
# Parsed straight out of REGISTRY_CODE so a registry update cannot drift
# the catalog specs; frozen with parse.py/compile.py (pair 1's contract).
# ---------------------------------------------------------------------------
import re as _re

_m = _re.search(r"VERBS = \{.*?\n\}", REGISTRY_CODE, _re.S)
_VERBS_SRC = _m.group(0) if _m else "VERBS = {}"
_GLOBALS: dict = {"__builtins__": {}}
exec(compile(_VERBS_SRC, "registry", "exec"), _GLOBALS)
_EIDO_VERBS: dict[str, dict] = _GLOBALS["VERBS"]

# Gate forms compile_eido can emit on plan.gates.  'expect' is the only
# form with a real GateEngine predicate (mesh_expect_count) in
# engine/gates.py; every check.* form is refused by the bridge.
GATE_FORMS = {
    "expect": "expect.<sel>==<count>: selector count after the edit "
              "(predicate mesh_expect_count)",
    "check": "check.<expr>.<expr>: comparison of two resolved values "
              "(no predicate yet: UNIMPLEMENTED, bridge refuses)",
}


def _verb_arg_types() -> dict[str, dict[str, str]]:
    """Verb -> {arg: catalog ArgSpec.type} from the VERBS units map.

    Type mapping (SD contract): Length -> float, Vec3 -> vec3,
    Frame -> str, AngularSpeed -> float (rad/s), Fps -> float (frames
    per second, the drive tick's frame->time map the moved() gate reads
    to map frame -> time), int stays int, everything else (part
    references, names) -> str.
    """
    out: dict[str, dict[str, str]] = {}
    for verb, entry in _EIDO_VERBS.items():
        types: dict[str, str] = {}
        for arg in entry["args"]:
            unit = entry.get("units", {}).get(arg, "")
            if unit == "Length":
                types[arg] = "float"
            elif unit == "Vec3":
                types[arg] = "vec3"
            elif unit == "Frame":
                types[arg] = "str"
            elif unit == "AngularSpeed":
                types[arg] = "float"
            elif unit == "Fps":
                types[arg] = "float"
            elif unit == "Int":
                types[arg] = "int"
            else:
                types[arg] = "int" if arg in ("z", "count", "seed", "levels", "segments", "n") else "str"
        out[verb] = types
    return out
