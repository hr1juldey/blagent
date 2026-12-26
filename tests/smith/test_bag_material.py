"""The bag's material family (owner 26 Dec 2026, fault 9: "it is not transparent or translucent to show what is
inside"): a family of its own, plastic_clear (materials_clear.py), registered in materials.REG, item-only (built by
make_all, never a wall recipe), and its builder sets the Principled Alpha below 1. A built bag wears it on its body,
its bulge and its neck while its contents stay opaque; a built cabinet is five walls around a cavity the camera can
see into. Blender (bpy) tests: the material builders need nodes."""
import bpy
import pytest
from mathutils import Vector

from blagent.smith import build, materials, parts
from test_geometry_general import CAM

FAM = parts.PARTS['bag']['mat']
MOUTH = (52, 277)                       # the exam's recess centre (column, row), read on a 12x gridded crop


def materials_of(item_id):
    """the material names a built item's GN primitives carry"""
    names = set()
    g = bpy.data.node_groups.get('GN_' + item_id)
    for n in (g.nodes if g else []):
        for inp in n.inputs:
            if inp.type == 'MATERIAL' and inp.default_value is not None:
                names.add(inp.default_value.name)
    return names


def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def translucent(m):
    b = bsdf_of(m)
    return b.inputs['Alpha'].default_value < 1.0 or b.inputs['Transmission Weight'].default_value > 0.0


def test_the_bag_family_is_registered_item_only_and_translucent():
    assert FAM == 'plastic_clear' and FAM in materials.REG
    assert FAM in materials.ITEM_ONLY and FAM not in materials.wall_menu()      # a thing's surface, never a wall recipe
    build.purge()
    made = materials.make_all()
    assert FAM in made and made[FAM].name.startswith(FAM)
    assert translucent(made[FAM])
    assert bsdf_of(made[FAM]).inputs['Base Color'].links, 'the family reads the card\'s tint (col), like every other family'
    for opaque in ('plastic', 'fabric'):
        assert not translucent(made[opaque]), opaque


@pytest.fixture(scope='module')
def built():
    """the exam's shelf, bag and meter box, placed by the solver as full_build places them, then built"""
    spec = dict(camera=CAM, room=dict(back_floor_row=625, left_wall=[155, 625], right_wall=[640, 838], ceiling=[60, 703]),
                items=[dict(id='shelf', kind='slab', box=[50, 194, 190, 270], on='left_wall'),
                       dict(id='plastic_bag', kind='bag', box=[50, 110, 158, 196], on='shelf', contents=3),
                       dict(id='meter_box', kind='cabinet', box=[12, 246, 70, 322], inset=[42, 249, 63, 306],
                            on='left_wall')])
    pre = build.pregate(spec, None)
    cam, R, errors = build.build(spec, reset=True, feats=pre['feats'], room_m=pre['R'])
    return spec, cam, errors


def test_a_built_bag_wears_the_translucent_family_and_its_contents_stay_opaque(built):
    spec, cam, errors = built
    assert errors == {}, errors
    fam = {m for m in materials_of('plastic_bag') if m.startswith(FAM)}
    opaque = {m for m in materials_of('plastic_bag') if m.startswith('plastic') and not m.startswith(FAM)}
    assert len(fam) == 1 and len(opaque) == 1, materials_of('plastic_bag')     # the packet's film; the contents' plastic
    assert all(translucent(bpy.data.materials[m]) for m in fam)
    assert not any(translucent(bpy.data.materials[m]) for m in opaque)
    kinds = sorted(n.node_tree.name for n in bpy.data.node_groups['GN_plastic_bag'].nodes if n.type == 'GROUP')
    assert kinds.count('GN_RoundedBox') == 1 and kinds.count('GN_Blob') == 1 and kinds.count('GN_Frustum') == 4, kinds


def test_a_built_cabinet_is_five_walls_the_camera_sees_into(built):
    """five rounded boxes; a ray from the camera through the pointed recess's centre passes the front plane (the
    mouth is open) and stops inside the box (its back or a side), never on a face over the mouth"""
    spec, cam, errors = built
    assert errors == {}, errors
    prims = [n for n in bpy.data.node_groups['GN_meter_box'].nodes if n.type == 'GROUP']
    assert len(prims) == 5 and all(n.node_tree.name == 'GN_RoundedBox' for n in prims)
    it = next(i for i in spec['items'] if i['id'] == 'meter_box')
    assert 'place' in it, 'the solver did not place the meter box'
    d = it['place']['d']                                   # the front face's depth
    x, _, z = cam.world(MOUTH[0], MOUTH[1], d)
    origin = Vector((0.0, 0.0, cam.z))
    hit, loc, _n, _i, ob, _m = bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(), origin,
                                                          (Vector((x, d, z)) - origin).normalized())
    assert hit and ob.name == 'meter_box', (hit, ob.name if ob else None)
    assert d + 0.02 < loc.y <= it['place']['far'] + 1e-3, (loc.y, d, it['place']['far'])
