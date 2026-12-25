"""D7: the cut is chiselled, not marble (the owner's verdict on the D5 renders). For seed 1 every pocket's floor depth std is
at least CHISEL_MIN_STD (the chisel gate's number, printed per pocket), and the evaluated stair carries sx_bj, the bricks' per
instance random id (POINT or FACE domain, one id per brick). fall_stats caches per (seed, spec): test_damage's seed 1 row is
this build."""
import bpy, numpy as np
from blagent.smith import build, damage
from blagent.smith.damage import fall_stats, gates, CHISEL_MIN_STD


def test_chisel():
    s1 = fall_stats(seed=1)
    assert len(s1['chisel']) == len(s1['areas'])
    for i, (a, sd) in enumerate(zip(s1['areas'], s1['chisel'])):
        print(f'pocket {i}: area {a:.4f} m2, floor depth std {sd * 1000:.2f} mm')
    print(f"chisel_std {s1['chisel_std'] * 1000:.2f} mm (gate {CHISEL_MIN_STD * 1000:.1f} mm), gates {gates(s1) or 'pass'}")
    assert all(sd >= CHISEL_MIN_STD for sd in s1['chisel'])          # every pocket's floor is rough, no clean cut plane
    assert s1['chisel_std'] >= CHISEL_MIN_STD and not any(g.startswith('chisel') for g in gates(s1))
    cam, R, errors = build.build(damage.PHOTO)                        # the bricks' jitter id on the evaluated stair
    assert errors == {}, errors
    ob = bpy.data.objects['stairs']
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
    try:
        assert 'sx_bj' in me.attributes, 'sx_bj (the per brick random id) is missing on the evaluated stair'
        at = me.attributes['sx_bj']; assert at.domain in ('POINT', 'FACE'), at.domain
        v = np.empty(len(me.vertices) if at.domain == 'POINT' else len(me.polygons), np.float32); at.data.foreach_get('value', v)
        brick = np.empty(len(me.vertices), np.float32); me.attributes['sx_part'].data.foreach_get('value', brick)
        ids = np.unique(np.round(v[brick > 1.5] if at.domain == 'POINT' else v, 3))
        print(f"sx_bj {at.domain} {at.data_type}: {len(ids)} distinct ids over {int((brick > 1.5).sum())} brick vertices")
        assert len(ids) > 20 and v.min() >= 0.0 and v.max() <= 1.0     # one id per brick, not one for all
    finally:
        ev.to_mesh_clear()
