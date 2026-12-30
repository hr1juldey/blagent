"""Blockout props the shot references need, as simple boxes. Run after film_build + film_gn.
Adds to Munshi_Ghat: prop_diya (KF-20), prop_bowl (KF-19), prop_marigold (KF-02), prop_oar (KF-17), prop_window_* (KF-15 window wall with opening)."""
import bpy, os, math
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'out', 'film', 'hitch_film.blend'))
bpy.ops.wm.open_mainfile(filepath=OUT)
sc = bpy.data.scenes['Munshi_Ghat']

def box(name, size, loc, rot=(0, 0, 0)):
    o = bpy.data.objects.get(name)
    if o: bpy.data.objects.remove(o, do_unlink=True)
    sx, sy, sz = size
    v = [(x * sx / 2, y * sy / 2, z * sz / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.location = loc; ob.rotation_euler = rot
    return ob

# KF-20 diya: foot + bowl + flame, 2.5 m ahead of the camera at (6,1.6,-0.6) looking -X
box('prop_diya_foot', (0.16, 0.16, 0.06), (3.5, 1.6, -0.97))
box('prop_diya_bowl', (0.26, 0.26, 0.08), (3.5, 1.6, -0.90))
box('prop_diya_flame', (0.05, 0.05, 0.12), (3.5, 1.6, -0.80))
# KF-19 brass bowl on the landing edge, 2.2 m ahead of the camera at (8,3.2,-0.7) looking -Y
box('prop_bowl', (0.28, 0.28, 0.10), (8.0, 1.0, -0.95))
# KF-02 marigold floating on the water at the foot of the descending camera (0,1.6,-0.55) pitch -35
box('prop_marigold', (0.22, 0.22, 0.08), (0.0, -1.04, -2.33))
# KF-17 oar: long thin box from the boat side down into the water (camera at (14,-13.5,-1.4) looking -X)
box('prop_oar', (7.0, 0.06, 0.06), (5.0, -11.9, -1.45), (0, math.radians(-14), math.radians(6)))
# KF-15 balcony window wall at y 12.6: opening x -1.5..1.5, z 4.5..8.0 in a wall x -4..4, z 2..10, 0.4 thick
for nm, size, loc in (('prop_window_l', (2.5, 0.4, 8.0), (-2.75, 12.6, 6.0)), ('prop_window_r', (2.5, 0.4, 8.0), (2.75, 12.6, 6.0)),
                      ('prop_window_b', (3.0, 0.4, 2.5), (0.0, 12.6, 3.25)), ('prop_window_t', (3.0, 0.4, 2.0), (0.0, 12.6, 9.0))):
    box(nm, size, loc)
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print('PROPS added', [o.name for o in sc.objects if o.name.startswith('prop_')])
