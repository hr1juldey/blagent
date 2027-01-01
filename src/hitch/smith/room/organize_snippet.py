import bpy, json, os
from mathutils import Vector, Matrix
import os
_HERE = globals().get('__file__')            # absent when a snippet is exec'd (lane.py, the tests): the repo root is the cwd then
_ROOT = os.environ.get('HITCH_ROOT') or (_HERE and os.path.join(os.path.dirname(os.path.abspath(_HERE)), '..', '..', '..', '..')) or os.getcwd()
ROOM = os.path.join(_ROOT, 'out', 'room')
"""The hierarchy (appended to the Blender-side code): assemblies -> masses -> the parts on each mass's elements. Every
object carries 'on' (the element it was placed on); organize() files each part into <House>/<assembly>/<mass>/<kind>,
by rule, so the outliner reads as the house is built. Room/House is the only child of the scene's collection."""

def organize():
    sc = bpy.data.scenes['Room']; tree = json.load(open(ROOM + '/tree.json'))
    owner = {m: (asm, m) for asm, masses in tree['House'].items() for m in masses}
    def coll(path, parent):
        c = bpy.data.collections.get(path)
        if c is None:
            c = bpy.data.collections.new(path); parent.children.link(c)
        return c
    root = coll('House', sc.collection)
    for old in [c for c in sc.collection.children if c != root]: sc.collection.children.unlink(old)
    filed = {}
    for ob in list(sc.objects):
        if ob.name in owner: asm, mass = owner[ob.name]; kind = 'mass'
        elif 'on' in ob.keys():
            mass = ob['on'].split('/')[0]; asm = owner.get(mass, ('House', mass))[0]; kind = ob.get('asset', 'part')
        else: asm, mass, kind = 'House', 'loose', 'part'
        c = coll(f'{mass}/{kind}', coll(mass, coll(asm, root)))
        for uc in list(ob.users_collection): uc.objects.unlink(ob)
        c.objects.link(ob); filed[c.name] = filed.get(c.name, 0) + 1
    # a mass shows as wireframe ONLY when a construction replaces its surface (the shingled roofs: the box was the roof's
    # envelope). A frame, planks or a railing are details added to a solid mass: that mass stays solid (27 Dec: the long
    # wall went to wire with a post skeleton on its face and one leg of the L vanished; the owner: "add details to the walls").
    # the ground goes to wire too when a Terrain covers its top (room C2): the plane stays as the audit's reference at z 0, but a solid
    # 60 m plane through the displaced ground read as blotches (the plane where the terrain dips under 0, the terrain where it rises)
    covers = {'shingle', 'terrain'}
    built = {o['on'].split('/')[0] for o in sc.objects if o.get('kind') == 'construction' and o.get('asset') in covers and o.get('on')}
    for o in sc.objects:
        if o.name in owner: o.display_type = 'WIRE' if o.name in built else 'TEXTURED'
    return filed
