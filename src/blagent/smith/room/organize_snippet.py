import bpy, json, os
from mathutils import Vector, Matrix
ROOM = '/home/riju279/Documents/code/blagent/out/room'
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
    # a mass with a construction on it shows as wireframe: the blockout stays as the skeleton (proportions, element IDs) and stops hiding what was built on it
    built = {o['on'].split('/')[0] for o in sc.objects if o.get('kind') == 'construction' and o.get('on')}
    for o in sc.objects:
        if o.name in owner: o.display_type = 'WIRE' if o.name in built else 'TEXTURED'
    return filed
