"""Weathering and realism pass v27 (28 Dec 2026): the Gemini consult's six faults (docs/design/
materials_2026-12-28/CONSULT_GEMINI_2026-12-28.md) on top of v26.

What changes (each from the consult's measured numbers):
1. matclaim compiler (already patched): two-stage Bump chain (meso 12 mm-height layer heights in mm at
   Distance .001 m; micro 1.5 mm at 45/m + 110/m detail 5/3 rough .65, Strength .45), 260/m gone;
   Sheen weight/rough and Coat roughness now claimable spec numbers; relief range to +-25 mm;
   soft down to .002; detail up to 8; field 'rough' (persistence) honoured; cause 'walllow' and
   placement axis 'wallz' read the attribute wall_z (metres above the wall's own base).
2. daub_wall_v27: limewash back to bright linear (consult: Y ~0.42..0.56, no x0.84 crush), detail 6-7
   at persistence .65, spalls 10 mm deep with 15 mm lips (soft .02) gated by walllow (upper storey
   now weathers), straw flecks in the daub core, cracks warped and narrower, algae layer with coat
   .35 and rough .5, streaks detail 5 stretch 3 (not periodic curtains), sheen .25 / sheen_rough .85,
   coat_rough .35.
3. stone_plinth_v27: bright stone face detail 5, brick-pattern mortar joints (15 mm), wet line with
   coat and rough .35, splash, lichen, chipped edges at soft .008 / relief -6.
4. BL_PanelLocal Geometry Nodes group appended to every wall carrying own_daub: stores wall_z
   (Position.z - bbox min z) and wall_h on POINT.
5. Wall subsurf level 3 -> 1 (consult fault 5e: 7.27M coplanar faces), two Displace modifiers stay.
6. Windows and doors recessed 0.09 m into the walls (world +y; every P_window/P_door is rot 180).
7. Light: sun_rotation raked (candidate 161 deg: |N.L| ~ .4 on the close-view hero wall),
   sun_intensity .70, background .09, exposure -0.9 (consult fault 6).

Builds out/room/lab/materials_v27.blend from materials_v26.blend.
Run: PYTHONPATH=src .venv/bin/python scripts/weather_v27.py
"""
import pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.smith import matclaim

LAB = ROOT / 'out' / 'room' / 'lab'; CLAIMS = LAB / 'claims'
S = 'consult 28 Dec (gemini-4-argon, CONSULT_GEMINI_2026-12-28.md)'


def C(v, src=S, tag='assumed'):
    return {'v': v, 'tag': tag, 'src': src}


def col(hexc):
    return {'v': hexc, 'tag': 'assumed', 'src': S + ' palette from measure / linear albedo advice'}


def noise(size, detail, stretch=(1.0, 1.0, 1.0), rough=None, **kw):
    f = {'kind': 'noise', 'size': C(size), 'detail': C(detail, S, 'assumed'), 'stretch': [C(s) for s in stretch]}
    if rough is not None:
        f['rough'] = C(rough)
    f.update(kw)
    return f


def daub_v27():
    layers = [
        dict(name='L1 sun-bleached limewash (bright slaked lime)', color=[col('#b0a898'), col('#cbc4b4')],
             field=noise(0.55, 7, rough=0.65), rough=C(0.80), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.30),
             coverage=C(1.0), soft=C(0.18), relief=C(1.2), thick=C(0.0)),
        dict(name='L2 lime render at chipped arrises', color=[col('#bdb5a4'), col('#d2c9b8')],
             field=noise(0.07, 3, rough=0.62), rough=C(0.84), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.14),
             coverage=C(0.60), soft=C(0.03), relief=C(-3.0),
             cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0)),
        dict(name='L3 daub core deep losses at the base', color=[col('#4c4030'), col('#77664e')],
             field=noise(0.28, 3, rough=0.6), rough=C(0.95), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.15),
             coverage=C(0.30), soft=C(0.02), relief=C(-10.0),
             cause='walllow', cause_lo=C(0.0), cause_hi=C(0.70), bias=C(1.0)),
        dict(name='L4 wattle sticks in the deepest losses', color=[col('#2a2219'), col('#3a2e20')],
             field=noise(0.025, 1, stretch=(1.0, 1.0, 4.0)), rough=C(0.92), metal=C(0.0, 'dielectric', 'adopted'),
             rvar=C(0.10), coverage=C(0.06), soft=C(0.012), relief=C(-14.0),
             cause='walllow', cause_lo=C(0.0), cause_hi=C(0.30), bias=C(1.0)),
        dict(name='L5 straw flecks in the daub', color=[col('#c2ab6e'), col('#d8c488')],
             field=noise(0.012, 1, stretch=(1.0, 1.0, 6.0)), rough=C(0.90), metal=C(0.0, 'dielectric', 'adopted'),
             rvar=C(0.10), coverage=C(0.05), soft=C(0.015), relief=C(1.0),
             cause='walllow', cause_lo=C(0.0), cause_hi=C(0.80), bias=C(1.0)),
        dict(name='L6 hairline cracks (warped, gated to the wind face)', color=[col('#5a5348'), col('#7a7364')],
             field={'kind': 'cracks', 'size': C(0.45), 'width': C(0.004), 'detail': C(2, S, 'assumed'),
                    'stretch': [C(1.0), C(1.0), C(1.5)]},
             rough=C(0.90), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10),
             coverage=C(0.05), soft=C(0.08), relief=C(-2.5),
             cause='facing', face=[C(-0.4), C(-0.9), C(0.0)], cause_lo=C(0.35), cause_hi=C(0.85), bias=C(0.5)),
        dict(name='L7 algae, damp and wet coat rising from the plinth', color=[col('#3d4431'), col('#5a5d45')],
             field=noise(0.55, 5, rough=0.65), rough=C(0.50), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.20),
             coverage=C(0.50), soft=C(0.22), relief=C(0.5), coat=C(0.35),
             cause='walllow', cause_lo=C(0.0), cause_hi=C(1.20), bias=C(1.0)),
        dict(name='L8 rain streaks and soot under the eave', color=[col('#5a5449'), col('#7a7263')],
             field=noise(0.35, 5, stretch=(1.0, 1.0, 3.0), rough=0.6), rough=C(0.82), metal=C(0.0, 'dielectric', 'adopted'),
             rvar=C(0.15), coverage=C(0.40), soft=C(0.20), relief=C(-0.5),
             placement={'axis': 'wallz', 'lo': C(1.10), 'hi': C(2.35)}),
    ]
    return dict(name='daub_wall_v27', layers=layers, macro=C(0.12), micro=C(0.6), warp=C(0.45), vary=C(0.08),
                sheen=C(0.25), sheen_rough=C(0.85), coat_rough=C(0.35))


def stone_v27():
    layers = [
        dict(name='L1 stone face (bright weathered rubble)', color=[col('#7d7768'), col('#a39a86')],
             field=noise(0.30, 5, rough=0.65), rough=C(0.80), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.25),
             coverage=C(1.0), soft=C(0.18), relief=C(2.0)),
        dict(name='L2 lime mortar joints', color=[col('#6a6457'), col('#807a69')],
             field={'kind': 'bricks', 'size': C(0.22), 'detail': C(2, S, 'assumed'), 'stretch': [C(1.0), C(1.0), C(1.0)]},
             rough=C(0.92), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10), relief=C(-10.0), soft=C(0.03)),
        dict(name='L3 wet line and rising damp', color=[col('#34352c'), col('#4c4a3a')],
             field=noise(0.12, 5, rough=0.65), rough=C(0.35), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.20),
             coverage=C(0.55), soft=C(0.15), relief=C(-0.8), coat=C(0.30),
             cause='low', cause_lo=C(0.0), cause_hi=C(0.70), bias=C(1.0)),
        dict(name='L4 splash mud from the yard', color=[col('#7b6f58'), col('#9a8e73')],
             field=noise(0.08, 4, rough=0.6), rough=C(0.92), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10),
             coverage=C(0.45), soft=C(0.12), relief=C(1.5),
             cause='low', cause_lo=C(0.0), cause_hi=C(0.35), bias=C(1.0)),
        dict(name='L5 lichen on the shade face', color=[col('#8f8c66'), col('#a9a67c')],
             field=noise(0.20, 4, rough=0.6), rough=C(0.95), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10),
             coverage=C(0.35), soft=C(0.12), relief=C(1.0),
             cause='facing', face=[C(0.3), C(0.95), C(0.0)], cause_lo=C(0.4), cause_hi=C(0.9), bias=C(1.0)),
        dict(name='L6 chipped edges and corners', color=[col('#5a5548'), col('#7d7666')],
             field=noise(0.08, 3, rough=0.6), rough=C(0.90), metal=C(0.0, 'dielectric', 'adopted'), rvar=C(0.10),
             coverage=C(0.60), soft=C(0.008), relief=C(-6.0),
             cause='corner', cause_lo=C(0.80), cause_hi=C(0.99), bias=C(1.0)),
    ]
    return dict(name='stone_plinth_v27', layers=layers, macro=C(0.25), micro=C(0.5), warp=C(0.40), vary=C(0.10),
                sheen=C(0.20), sheen_rough=C(0.85), coat_rough=C(0.30))


# ---------------------------------------------------------------- geometry

def panel_local_group():
    """BL_PanelLocal: Geometry in -> wall_z (metres above the geometry's own bbox min z), wall_h on POINT."""
    g = bpy.data.node_groups.get('BL_PanelLocal')
    if g:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new('BL_PanelLocal', 'GeometryNodeTree')
    g.is_modifier = True
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = g.nodes.new; gi = n('NodeGroupInput'); go = n('NodeGroupOutput')
    bb = n('GeometryNodeBoundBox'); g.links.new(gi.outputs[0], bb.inputs['Geometry'])
    pos = n('GeometryNodeInputPosition')
    sepm = n('ShaderNodeSeparateXYZ'); g.links.new(bb.outputs['Min'], sepm.inputs[0])
    sepmax = n('ShaderNodeSeparateXYZ'); g.links.new(bb.outputs['Max'], sepmax.inputs[0])
    sep = n('ShaderNodeSeparateXYZ'); g.links.new(pos.outputs[0], sep.inputs[0])
    m = n('ShaderNodeMath'); m.operation = 'SUBTRACT'
    g.links.new(sep.outputs[2], m.inputs[0]); g.links.new(sepm.outputs[2], m.inputs[1])
    h = n('ShaderNodeMath'); h.operation = 'SUBTRACT'
    g.links.new(sepmax.outputs[2], h.inputs[0]); g.links.new(sepm.outputs[2], h.inputs[1])
    geo = gi.outputs[0]
    for nm, v in (('wall_z', m.outputs[0]), ('wall_h', h.outputs[0])):
        st = n('GeometryNodeStoreNamedAttribute'); st.data_type = 'FLOAT'; st.domain = 'POINT'
        st.inputs['Name'].default_value = nm
        g.links.new(geo, st.inputs['Geometry']); g.links.new(v, st.inputs['Value'])
        geo = st.outputs['Geometry']
    g.links.new(geo, go.inputs[0])
    return g


def add_panel_local(obj, grp):
    for m in list(obj.modifiers):
        if m.type == 'NODES' and m.node_group == grp:
            return
    mod = obj.modifiers.new('BL_PanelLocal', 'NODES')
    mod.node_group = grp


# ---------------------------------------------------------------- main

def main():
    t0 = time.time()
    for claim, fn in ((daub_v27(), 'daub_wall_v27.json'), (stone_v27(), 'stone_plinth_v27.json')):
        errs = matclaim.validate(claim); a = matclaim.audit(claim)
        print(claim['name'], 'validate', errs[:3] or 'OK', '| cost', matclaim.cost(claim), 'of', matclaim.BUDGET,
              '| audit', a['ok'])
        assert not errs and a['ok'], (errs, a)
        matclaim.save(claim, str(CLAIMS / fn))

    bpy.ops.wm.open_mainfile(filepath=str(LAB / 'materials_v26.blend'))
    sc = bpy.data.scenes['Room']; bpy.context.window.scene = sc; sc.frame_set(60)

    md = matclaim.compile_material(matclaim.load(str(CLAIMS / 'daub_wall_v27.json')))
    wp = bpy.data.node_groups['WallPanel']
    for nm in ('Set Material Panel', 'Set Material Cut'):
        wp.nodes[nm].inputs['Material'].default_value = md
    print('WallPanel panel+cut ->', md.name)

    ms = matclaim.compile_material(matclaim.load(str(CLAIMS / 'stone_plinth_v27.json')))
    # every slot using the old stone claim material now points at the new one
    old = {m.name for m in bpy.data.materials if m.name.startswith('stone_plinth_v2') and m is not ms}
    for o in sc.objects:
        for slot in o.material_slots:
            if slot.material and slot.material.name in old:
                slot.material = ms
    # also the node-group Set Material nodes (footing objects get their material from a group)
    for g in bpy.data.node_groups:
        if g.bl_idname != 'GeometryNodeTree':
            continue
        for nd in g.nodes:
            if nd.bl_idname == 'GeometryNodeSetMaterial' and nd.inputs['Material'].default_value in [bpy.data.materials.get(x) for x in old]:
                nd.inputs['Material'].default_value = ms
    print('stone ->', ms.name, 'replaced', sorted(old))

    grp = panel_local_group()
    sub = 0
    for o in list(sc.objects):
        if o.type != 'MESH':
            continue
        mats = [s.material.name for s in o.material_slots if s.material]
        if 'own_daub' in mats or (o.data.materials and o.data.materials[0] and o.data.materials[0].name == 'own_daub'):
            add_panel_local(o, grp)
        for m in o.modifiers:
            if m.type == 'SUBSURF' and m.levels == 3 and any(x.type == 'DISPLACE' for x in o.modifiers):
                m.levels = 1; m.render_levels = 1; sub += 1
    print('BL_PanelLocal appended; subsurf 3->1 on', sub, 'objects')

    nrec = 0
    for o in sc.objects:
        if o.name.startswith('P_window') or o.name.startswith('P_door'):
            o.location.y += 0.09; nrec += 1
    print('recessed windows/doors +0.09 m y:', nrec)

    nt = sc.world.node_tree
    sky = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeTexSky')
    bg = next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeBackground')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_intensity = 0.70
    sky.sun_rotation = 161.0 * 3.14159265 / 180.0
    bg.inputs['Strength'].default_value = 0.09
    sc.view_settings.exposure = -0.9
    print('light: sun_intensity %.2f sun_rot %.0f bg %.2f exposure %.2f' % (
        sky.sun_intensity, sky.sun_rotation * 57.2958, bg.inputs['Strength'].default_value, sc.view_settings.exposure))

    bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_v27.blend'), compress=True)
    print('saved materials_v27.blend %.1fs' % (time.time() - t0))


if __name__ == '__main__':
    main()
