"""Item-only material families, added beside materials.py (26 Dec 2026, owner fault 9: "it is not transparent or
translucent to show what is inside"). materials.py holds the one registry every builder reads (REG, the @material
decorator, make_all): a family that is a THING's surface and never a wall's is item-only (ITEM_ONLY, built by
make_all, off the wall menu; painted_wood is materials.py's own). This file registers its families in that registry
at import and names them item-only; build.py imports it beside materials, so every Blender build carries them.
To add a family: APPEND a new decorated function at the END of this file and add its name to ITEM_ONLY_NAMES."""
from blagent.smith import materials
from blagent.smith.materials import material

ITEM_ONLY_NAMES = ('plastic_clear',)


BAG_ALPHA = 0.30         # the film's Principled Alpha: a packet is two shells (the body and its bulge), so a ray to what
                         # is behind it crosses four films and keeps (1 - 0.30) ** 4 = 24 percent of it; what is INSIDE
                         # (seen through two films) keeps 49 percent. 0.45 kept 9 percent: the packet read opaque white
                         # (26 Dec 2026, the scratch render of a bag over a red block)


@material
def plastic_clear(s):
    """translucent plastic: a bag, a packet, a pouch, a film. The Principled Alpha sits below 1, so whatever is
    behind (the packet's contents, the shelf, the wall) shows through, mixed with the packet's own colour; glossy,
    with the card's tint (col / col2) as its base"""
    s.finish(s.col, 0.3)
    s.put(s.b.inputs['Alpha'], BAG_ALPHA)
    s.m.surface_render_method = 'BLENDED'          # EEVEE's view of the same alpha (Cycles reads the socket itself)


materials.ITEM_ONLY = materials.ITEM_ONLY + tuple(n for n in ITEM_ONLY_NAMES if n not in materials.ITEM_ONLY)
