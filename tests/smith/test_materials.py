"""E1: the cement material has ONE definition, materials.cement (stairs_graph.cement_material is a thin wrapper over it): a
fresh tagged SX_cement_v3 whose Attribute nodes read sx_part and sx_dtype, assigned by build_graph's Set Material (a plain
slot evaluates empty on a GN object). It is registered in REG under 'cement' but stays off the wall menu: make_all never
builds it and wall_material refuses it by name."""
import bpy
import pytest
from blagent.smith import build, materials, stairs_graph, steps

CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)


def test_cement_lives_in_materials_and_stays_off_the_wall_menu():
    assert materials.REG['cement'] is materials.cement            # the registry exposes the one definition
    build.purge()
    m = stairs_graph.cement_material()                             # the wrapper: a fresh material every call
    assert m is bpy.data.materials['SX_cement_v3'] and build.TAG in m.keys()
    reads = {n.attribute_name for n in m.node_tree.nodes if n.type == 'ATTRIBUTE' and n.outputs['Fac'].links}
    assert {'sx_part', 'sx_dtype'} <= reads                       # the graph's typing is read, not assumed
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    assert bsdf.inputs['Base Color'].links and bsdf.inputs['Roughness'].links
    g = stairs_graph.build_graph(step_count=3)                     # the graph assigns it on the geometry, last before the output
    setm = next(n for n in g.nodes if n.type == 'SET_MATERIAL')
    out = next(n for n in g.nodes if n.type == 'GROUP_OUTPUT')
    assert setm.inputs['Material'].default_value.name.startswith('SX_cement_v3')
    assert out.inputs['Geometry'].links[0].from_node == setm
    menu = steps.wall_menu()
    assert 'cement' not in menu and set(menu) == set(materials.REG) - {'cement'} - set(materials.ITEM_ONLY)   # R7: a door family is item-only
    assert build.wall_material({'wall_material': 'concrete'}, 'left') == 'concrete'
    for room, name in (({'wall_material': 'cement'}, None), ({'wall_material': 'plaster', 'left_material': 'cement'}, 'left')):
        with pytest.raises(ValueError, match='cement'):
            build.wall_material(room, name)                       # refused by name, never a silent plaster wall
    room = dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none', wall_material='concrete')
    cam, R, errors = build.build(dict(camera=CAM, room=room, items=[]))
    assert errors == {}
    assert [x.name for x in bpy.data.materials if build.TAG in x.keys() and 'cement' in x.name] == []   # make_all builds no twin
