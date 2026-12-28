"""BlenderKit procedural-concrete study and the plaster rebuilt in that pattern (28 Dec 2026).
The BK material (procedural-concrete_*.blend, group NodeGroup.001, 60 nodes) is:
  3 noise (scale 8 detail 6; scale 6.1 DETAIL 15; scale 9 detail 15 distortion 0.2) + 1 voronoi (scale 5 detail 3.2)
  -> 3 colour ramps with TIGHT thresholds (0.77, 0.29, 0.25) = three masks (fine speckles, blots, per-cell patches)
  -> the masks mix 4 colours AND 4 roughness values AND the height (add + exclusion) -> one Bump, Distance = 1.0,
     Strength 0.25 -> Principled.
So: every mask drives colour, roughness and height together, the ramps are near-binary (sharp speckles/blots, not
soft clouds), the noise detail is 6 to 15, and the Bump distance is large (1.0, not 0.02).
daub9() rebuilds our plaster that way (4 colours, 4 roughnesses, speckle/blot/cell masks, cracks, leaks, grime low,
edge wear), with the masks gating height. Saves materials_v13.blend, assigns to the walls and gables.
Run: PYTHONPATH=src .venv/bin/python scripts/plaster9.py"""
import sys, pathlib, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
LAB = ROOT / 'out' / 'room' / 'lab'
from own_materials import NB, new_mat, hexlin     # noqa: E402
from own_materials2 import NB2                   # noqa: E402


def hard(b, fac, lo, hi):
    """tight 0..1 threshold mask (BK's near-binary ramps)"""
    r = b.node('ShaderNodeValToRGB')
    cr = r.color_ramp
    cr.elements[0].position = lo; cr.elements[0].color = (0, 0, 0, 1)
    cr.elements[1].position = hi; cr.elements[1].color = (1, 1, 1, 1)
    b.link(fac, r.inputs['Fac'])
    return r.outputs['Color']


def daub9():
    m = new_mat('own_daub'); b = NB2(m)
    P = b.wpos(); x, y, z = b.sep(P)
    # the three masks (BK pattern: high detail noises, tight thresholds)
    n_fine = b.noise(P, 55.0, 15.0, 0.66)
    n_blot = b.noise(P, 2.4, 15.0, 0.6, 0.25)
    v_cell = b.voronoi(P, 3.2, 'F1').outputs['Color']
    m_speck = hard(b, n_fine, 0.53, 0.57)            # pits / speckle
    m_blot = hard(b, n_blot, 0.40, 0.46)             # damp blotches
    m_cell = hard(b, v_cell, 0.48, 0.54)             # per-cell patches / repair tone
    # four colours switched by the masks (BK: 4 colours)
    col = b.mixc(m_blot, '#8f8573', '#a99e8a')       # light daub -> paler blotch
    col = b.mixc(m_speck, col, '#544d41')            # speckle darker
    col = b.mixc(m_cell, col, '#756b5d')             # per-cell patch tone
    # cracks + leak streaks + grime low + edge wear
    ved = b.voronoi(P, 1.2, 'DISTANCE_TO_EDGE').outputs['Distance']
    cgate = hard(b, b.noise(P, 1.3, 6, 0.55), 0.55, 0.62)
    cracks = b.m('MULTIPLY', b.ss(b.m('SUBTRACT', 0.028, ved), 0.0, 0.010), b.m('MULTIPLY', cgate, 0.85))
    col = b.mixc(cracks, col, '#332e27')
    streak = b.noise(b.comb(b.m('MULTIPLY', x, 3.2), b.m('MULTIPLY', y, 3.2), b.m('MULTIPLY', z, 0.28)), 1.0, 5, 0.6)
    m_streak = hard(b, streak, 0.62, 0.68)
    col = b.mixc(b.m('MULTIPLY', m_streak, 0.65), col, '#4a443a')    # leaks under the eaves / rain streaks
    low = b.m('SUBTRACT', 1.0, b.ss(z, 0.05, 1.1), True)
    dmask = b.m('MULTIPLY', low, b.m('ADD', 0.45, b.m('MULTIPLY', n_blot, 0.55)))
    col = b.mixc(b.m('MULTIPLY', dmask, 0.72), col, '#3f3a31')       # grime rising from the ground
    ao = b.ao(0.6)
    col = b.mixc(b.m('MULTIPLY', b.m('SUBTRACT', 1.0, ao, True), 0.45), col, '#4a4339')
    ew = b.edge_wear(0.025, 0.45)
    col = b.mixc(b.m('MULTIPLY', ew, 0.45), col, '#b3a894')
    # four roughnesses switched by the same masks
    rough = b.mixf(m_blot, 0.86, 0.8)
    rough = b.mixf(m_speck, rough, 0.95)
    rough = b.mixf(m_cell, rough, 0.9)
    rough = b.mixf(cracks, rough, 0.97)
    rough = b.mixf(b.ss(m_streak, 0.0, 1.0), rough, 0.7)
    # height = mask sum (add + exclusion), then cracks pushed in, then bump with a large distance (BK: 1.0, 0.25)
    h1 = b.m('ADD', m_speck, m_cell)
    h = b.m('SUBTRACT', h1, b.m('MULTIPLY', b.m('MULTIPLY', h1, m_cell), 2.0))       # exclusion
    h = b.m('ADD', h, b.m('MULTIPLY', n_fine, 0.6))
    h = b.m('ADD', h, b.m('MULTIPLY', trowel(b, P), 1.6))                          # trowel undulation
    h = b.m('SUBTRACT', h, b.m('MULTIPLY', cracks, 3.5))
    nrm = b.bump(h, 0.45, 0.22, normal=b.bevel(0.015, 2))
    b.bsdf(col, rough, nrm)
    m.diffuse_color = (*hexlin('#b3a791')[:3], 1)
    return m


def trowel(b, P):
    return b.noise(P, 2.8, 5, 0.6, 0.6)


def main():
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v12.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)
    m = daub9(); m.use_fake_user = True
    n = 0
    for o in sc.objects:
        if o.type == 'MESH' and ('wall' in o.name or 'gable' in o.name):
            if o.data.materials:
                o.data.materials[0] = m
            else:
                o.data.materials.append(m)
            n += 1
    print('daub9 on', n, 'objects')
    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v13.blend'), compress=True)
    print('saved', LAB / 'materials_v13.blend')


if __name__ == '__main__':
    main()
