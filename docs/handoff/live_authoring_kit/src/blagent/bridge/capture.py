"""bpy side: build digest entries, keep them by session_uid."""
import bpy

def entry(o):
    m = o.matrix_world
    return {"name": o.name, "sel": o.select_get(), "data": o.data.name if o.data else None,
            "m": tuple(round(m[r][c], 3 if c == 3 else 4) for r in range(3) for c in range(4))}

def digest():
    return {o.session_uid: entry(o) for o in bpy.context.view_layer.objects}
