"""materials_v39c -> materials_v44, step 1 (29 Dec 2026, the scene cost law): the stacks after the networks go.
For every mesh object: remove every SUBSURF and DISPLACE that sits after a geometry nodes network (and the v38
BL_StoneRelief), keep the BEVEL, and give the network's OWN vertices the same relief with one GN group, BL_Relief
(Set Position along the normal by a noise, no subdivision: the Walls network already makes 1.6 cm cells). The mortar
cores (long_base, footings) lose everything but BL_PanelLocal; the instanced stones and BL_Inset come in stones_v44.
Relief as it was: the walls undulate +-12 mm over 0.7 m and +-3.5 mm over 0.2 m; today as geometry it cost 456k faces a
wall, as a Set Position on the existing vertices it costs nothing."""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.scene import save as safe_save
LAB = ROOT / 'out' / 'room' / 'lab'
CORES = ('long_base', 'footing', 'side_footing')


def relief_group(s1, k1, s2, k2):
    """One group per configuration, the values baked into the interface (Blender 5.3: the modifier's per-input values moved
    behind GeometryNodesModifierInterface; a group a configuration needs none of that)."""
    name = 'BL_Relief_%d_%d_%d_%d' % (round(s1 * 100), round(k1 * 10000), round(s2 * 100), round(k2 * 10000))
    ng = bpy.data.node_groups.get(name)
    if ng: return ng
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for nm, v in (('Scale 1', s1), ('Strength 1', k1), ('Scale 2', s2), ('Strength 2', k2)):
        s = ng.interface.new_socket(nm, in_out='INPUT', socket_type='NodeSocketFloat'); s.default_value = v
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n, L = ng.nodes, ng.links
    gi, go = n.new('NodeGroupInput'), n.new('NodeGroupOutput')
    geo = gi.outputs['Geometry']
    for i in ('1', '2'):
        pos, nrm = n.new('GeometryNodeInputPosition'), n.new('GeometryNodeInputNormal')
        nz = n.new('ShaderNodeTexNoise'); nz.noise_dimensions = '3D'; nz.inputs['Detail'].default_value = 2.0
        L.new(gi.outputs[f'Scale {i}'], nz.inputs['Scale']); L.new(pos.outputs['Position'], nz.inputs['Vector'])
        sub = n.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = 0.5      # the noise is centred at 0.5: +-strength/2, as the DISPLACE's mid_level 0.5
        L.new(nz.outputs['Fac'], sub.inputs[0])
        mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L.new(sub.outputs[0], mul.inputs[0]); L.new(gi.outputs[f'Strength {i}'], mul.inputs[1])
        sc = n.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; L.new(nrm.outputs[0], sc.inputs[0]); L.new(mul.outputs[0], sc.inputs['Scale'])
        sp = n.new('GeometryNodeSetPosition'); L.new(geo, sp.inputs['Geometry']); L.new(sc.outputs[0], sp.inputs['Offset']); geo = sp.outputs['Geometry']
    L.new(geo, go.inputs['Geometry'])
    return ng


def main():
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v39c.blend'))
    scn = bpy.data.scenes['Room']; bpy.context.window.scene = scn; scn.frame_set(60)
    log = []
    for o in list(scn.objects):
        if o.type != 'MESH': continue
        if o.name in CORES or o.name.startswith(CORES):                       # the mortar cores: only BL_PanelLocal stays
            for m in list(o.modifiers):
                if not (m.type == 'NODES' and m.node_group and m.node_group.name == 'BL_PanelLocal'): o.modifiers.remove(m)
            log.append((o.name, 'core: only BL_PanelLocal')); continue
        mods = list(o.modifiers); net_idx = next((i for i, m in enumerate(mods) if m.type == 'NODES' and m.node_group and m.node_group.name != 'BL_StoneRelief'), None)
        if net_idx is None: continue
        pairs = []; removed = 0
        for m in mods:
            if m.type == 'NODES' and m.node_group and m.node_group.name == 'BL_StoneRelief':
                o.modifiers.remove(m); removed += 1
            elif mods.index(m) > net_idx and m.type in ('SUBSURF', 'DISPLACE'):
                if m.type == 'DISPLACE' and m.texture: pairs.append((m.texture.noise_scale, m.strength))
                o.modifiers.remove(m); removed += 1
        if removed:
            p = (pairs + pairs[:1] + [(0.7, 0.024)])[:2]                       # one pair: it twice; none: the wall's
            s1, k1, s2, k2 = 1.0 / p[0][0], p[0][1], 1.0 / p[1][0], (p[1][1] if len(pairs) > 1 else 0.0)
            mr = o.modifiers.new('BL_Relief', 'NODES'); mr.node_group = relief_group(s1, k1, s2, k2)
            bpy.context.view_layer.objects.active = o
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):   # BL_Relief sits right after the network, before the bevel
                bpy.ops.object.modifier_move_to_index(modifier='BL_Relief', index=net_idx + 1)
            log.append((o.name, f'{removed} removed, relief {[(round(1 / (1 / a), 2), round(b, 3)) for a, b in p]}'))
    for name, what in log: print(f'{name}: {what}')
    safe_save.save(LAB / 'materials_v44.blend')
    print('saved materials_v44.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
