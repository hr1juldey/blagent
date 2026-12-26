"""R7 (owner 26 Dec 2026: the landing door's material is wrong): a door is painted wood, beige, plain. It gets its
own material family by default; a card that names a material keeps it."""
import bpy
import pytest

from blagent.smith import build, materials, parts


def _group_materials(item_id):
    names = set()
    g = bpy.data.node_groups.get('GN_' + item_id)
    for n in (g.nodes if g else []):
        for inp in n.inputs:
            if inp.type == 'MATERIAL' and inp.default_value is not None:
                names.add(inp.default_value.name)
    return names


@pytest.fixture(scope='module')
def built():
    cam_d = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
    spec = dict(camera=cam_d,
                room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none'),
                items=[dict(id='door1', kind='panel', box=[424, 135, 484, 315], on='back_wall'),
                       dict(id='board', kind='panel', box=[300, 300, 340, 340], on='back_wall'),
                       dict(id='door2', kind='panel', box=[500, 200, 540, 400], on='back_wall', material='metal')])
    feats = [dict(type='opening', wall='back_wall', box=[420, 130, 490, 320], depth='to_stairs'),
             dict(type='door', wall='back_wall', item='door1'),
             dict(type='door', wall='back_wall', item='door2')]
    cam, R, errors = build.build(spec, reset=True, feats=feats)
    return spec, errors


def test_the_door_family_is_an_item_material_never_a_wall_recipe():
    assert 'painted_wood' in materials.REG
    assert 'painted_wood' not in materials.wall_menu()
    assert 'painted_wood' in materials.make_all()


def test_a_door_gets_painted_wood_by_default_and_keeps_a_named_material(built):
    spec, errors = built
    assert not errors, errors
    assert any(m.startswith('painted_wood') for m in _group_materials('door1')), _group_materials('door1')
    assert any(m.startswith('metal') for m in _group_materials('door2')), _group_materials('door2')
    assert not any(m.startswith('painted_wood') for m in _group_materials('board')), 'a plain panel is still wood'
