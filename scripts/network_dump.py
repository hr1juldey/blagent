"""C1 of the plan: the Wood and Planks networks, written out node by node with their links, so the per-plank work can be
moved onto one candidate and the instances kept (today Wood realizes and subdivides every plank: 928k faces for five floors).
`scripts/network_dump.py Wood Planks > out/room/lab/wood_network.txt`"""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'out/room/lab/materials_v44.blend'))
for name in sys.argv[1:] or ['Wood', 'Planks', 'Stair']:
    ng = bpy.data.node_groups.get(name)
    if not ng: print(f'{name}: no such group'); continue
    print(f'=== {name}: {len(ng.nodes)} nodes, {len(ng.links)} links; interface in: ' + ', '.join(f"{it.name}[{it.socket_type}]" for it in ng.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'))
    for nd in sorted(ng.nodes, key=lambda n: (n.location.y * -1, n.location.x)):      # top-left first, as laid out
        ins = []
        for i in nd.inputs:
            if i.is_linked:
                l = i.links[0]; ins.append(f"{i.name}<-{l.from_node.name}.{l.from_socket.name}")
            elif hasattr(i, 'default_value') and i.enabled:
                v = i.default_value
                try: v = tuple(round(x, 3) for x in v)
                except TypeError: v = round(v, 3) if isinstance(v, float) else v
                ins.append(f'{i.name}={v}')
        extra = ''
        if nd.bl_idname == 'GeometryNodeRealizeInstances': extra = '  <<< REALIZE'
        if nd.bl_idname in ('GeometryNodeSubdivisionSurface', 'GeometryNodeSubdivideMesh'): extra = '  <<< SUBDIVIDE'
        if nd.bl_idname == 'GeometryNodeInstanceOnPoints': extra = '  <<< INSTANCE'
        if nd.bl_idname == 'GeometryNodeGroup': extra = f"  group={nd.node_group.name if nd.node_group else None}"
        if nd.bl_idname == 'ShaderNodeTexNoise': extra = f"  dims={nd.noise_dimensions}"
        outs = [o.name for o in nd.outputs]
        print(f'  [{nd.name}] {nd.bl_idname.replace("GeometryNode", "GN:").replace("ShaderNode", "SH:")}{extra}  inputs: {"; ".join(ins)[:300]}  -> {outs}')
