"""The material claim, I7 and I6, measured:

I7 (material as data): a bare number is refused; a measured number without a source is an audit
refusal (written to the file first, refused from the file); a claim round-trips file -> material ->
file identically; rebuild() re-derives the material from the file alone, digest for digest, with the
datablock gone; the cost budget refuses; BL_Masks writes bl_edge / bl_cavity with the right signs;
the quantile calibration still makes "coverage 0.3" cover 30 percent; the audit line carries the
cost, the attributes read and the layers placed where measured.

I6 (attributes as fields): the Wood group stores wood_disp (its own displacement, checked against
WOOD_MATHEMATICS); the plank material's colour comes from the plank's earlywood attribute (halves
render in the claim's two colours, inverting the attribute swaps them — a noise material would not
move); its relief comes from the stored displacement (striping wood_disp changes the render); the
pattern follows the plank, not a seed noise (a different seed changes wood_disp, a different place
in the log changes the rings AND the render); the terrain attributes read the same way; the cost
stays inside the budget.

All Blender work is in process (bpy in the project venv) on throwaway scenes and objects; nothing
touches the owner's scene.
"""
import copy
import itertools
import pathlib
import tempfile

import bpy
import numpy as np
import pytest

from blagent.smith import matclaim
from blagent.smith import wood

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
FIX = pathlib.Path(__file__).parent / 'fixtures'
TMP = pathlib.Path(tempfile.mkdtemp(prefix='mc_shot_'))
_N = itertools.count()


def C(v, tag, src):
    """one claim: value, provenance tag, source"""
    return {"v": v, "tag": tag, "src": src}


# ---------------------------------------------------------------- the room's templates (Wood)

@pytest.fixture(scope='module')
def templates():
    ns = dict(TEMPLATES_SHA='under_test', __name__='templates_under_test')
    exec((CODE / 'templates_snippet.py').read_text(), ns)
    return ns


@pytest.fixture(scope='module')
def plank_claim():
    return matclaim.load(FIX / 'matclaim_plank_pine.json')


@pytest.fixture(scope='module')
def plank_mat(plank_claim):
    m = matclaim.compile_material(plank_claim)
    yield m
    bpy.data.materials.remove(m)
    g = bpy.data.node_groups.get('BL_Layer')
    if g is not None and g.users == 0:
        bpy.data.node_groups.remove(g)


# ---------------------------------------------------------------- plank plumbing (as test_wood_group)

def _box_mesh(name, L, W, T, k):
    """a plank-local box (x the length, y the THICKNESS, z the WIDTH) as k by k quads per face"""
    pts, faces = [], []
    half = (L, T, W)
    ext = {0: (T, W), 1: (L, W), 2: (L, T)}
    for axis, sign in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)):
        ext_a, ext_b = ext[axis]
        base = len(pts)
        for i in range(k + 1):
            for j in range(k + 1):
                p = [0.0, 0.0, 0.0]
                p[axis] = sign * half[axis] / 2
                others = [q for q in range(3) if q != axis]
                p[others[0]] = (i / k - 0.5) * ext_a
                p[others[1]] = (j / k - 0.5) * ext_b
                pts.append(p)
        for i in range(k):
            for j in range(k):
                a = base + i * (k + 1) + j
                q = (a, a + 1, a + k + 2, a + k + 1)
                faces.append(q if sign > 0 else q[::-1])
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], faces)
    me.update()
    return me


def _plank(templates, **over):
    """a 2 m x 16 cm x 4 cm board through the Wood group (Level 5, the room's level): returns the live
    object, the Wood group and the EVALUATED geometry as a plain mesh with the grain attributes"""
    g = templates['gn_wood']()
    me = _box_mesh('mc_plank', 2.0, 0.16, 0.04, 2)
    P = wood.Plank(log_bend=0.0)
    inputs = dict(LogPith=P.log_pith, LogAxis=P.log_axis, RingW=P.ring_w, RingPhase0=P.ring_phase0,
                  SawAngle=0.0, GrainTilt=P.grain_tilt, A_Ring=0.0012, A_Fibre=0.0006, A_Check=0.0,
                  QuarterEvery=0, Level=5, Length=P.L, Thick=P.T)
    inputs.update(over)
    ob = bpy.data.objects.new('mc_plank_ob', me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('Wood', 'NODES')
    mod.node_group = g
    items = {it.name: it for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    for k, v in inputs.items():
        kind = items[k].socket_type
        getattr(mod.properties.inputs, items[k].identifier).value = \
            tuple(float(x) for x in v) if kind == 'NodeSocketVector' else (int(v) if kind == 'NodeSocketInt' else float(v))
    ob.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m = ev.to_mesh()
    co = np.array([v.co[:] for v in m.vertices])
    faces = [list(p.vertices) for p in m.polygons]
    attrs = {a.name: np.array([d.value for d in a.data]) for a in m.attributes
             if a.data_type == 'FLOAT' and a.domain == 'POINT'}
    ev.to_mesh_clear()
    me2 = bpy.data.meshes.new('mc_static')
    me2.from_pydata([tuple(x) for x in co], [], faces)
    me2.update()
    for name, vals in attrs.items():
        a = me2.attributes.new(name, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(vals, dtype=np.float32))
    return dict(ob=ob, me=me, g=g, static=me2, co=co, attrs=attrs, P=P)


def _plank_clean(p):
    bpy.data.objects.remove(p['ob'], do_unlink=True)
    bpy.data.meshes.remove(p['me'])
    bpy.data.meshes.remove(p['static'])
    if p['g'].users == 0:
        bpy.data.node_groups.remove(p['g'])


def _static_ob(me, mat, name):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def _set_attr(me, name, values):
    a = me.attributes.get(name)
    if a is None:
        a = me.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', np.ascontiguousarray(np.asarray(values, np.float64), dtype=np.float32))
    me.update()


# ---------------------------------------------------------------- the render (orthographic, white world)

def _shot(ob, res=96, samples=16, scale=0.24, axis='y'):
    """an orthographic shot of the plank's wide face (+y) under a white world: image right = +z,
    image up = +x; linear RGB pixels. A throwaway scene; the object survives."""
    from mathutils import Matrix, Vector
    sc = bpy.data.scenes.new('mc_shot')
    sc.collection.objects.link(ob)
    cam = bpy.data.cameras.new('mc_cam')
    cam.type = 'ORTHO'
    cam.ortho_scale = scale
    co = bpy.data.objects.new('mc_cam', cam)
    R = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))       # columns: image right +z, image up +x, view +y
    eye = Vector((0, 1.0, 0)) if axis == 'y' else Vector((0, 0, 1.0))
    if axis == 'z':
        R = Matrix(((1, 0, 0), (0, 1, 0), (0, 0, 1)))   # top view: image right +x, image up +y, view +z
    co.matrix_world = Matrix.Translation(eye) @ R.to_4x4()
    w = bpy.data.worlds.new('mc_w')
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (1, 1, 1, 1)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.world = w
    r = sc.render
    r.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    r.resolution_x = r.resolution_y = res
    r.image_settings.file_format = 'OPEN_EXR'
    path = str(TMP / ('s%d.exr' % next(_N)))
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    img = bpy.data.images.load(path)
    px = np.array(img.pixels[:], np.float32).reshape(res, res, 4)[..., :3]
    bpy.data.images.remove(img)
    sc.collection.objects.unlink(ob)
    for coll, x in ((bpy.data.objects, co), (bpy.data.cameras, cam), (bpy.data.worlds, w), (bpy.data.scenes, sc)):
        coll.remove(x)
    return px


def _band(px, c0, c1):
    """the mean colour of a column band: [c0, c1) of the image width (the plank's halves sit in
    columns 6..44 (z < 0) and 52..90 (z > 0) at scale 0.24)"""
    return px[:, c0:c1, :].reshape(-1, 3).mean(0)


def _lin(hexc):
    c = np.array([int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- I7: the claim, the file, the audit

def test_a_bare_number_is_refused(plank_claim):
    bad = copy.deepcopy(plank_claim)
    bad['layers'][0]['rough'] = 0.55
    errs = matclaim.validate(bad)
    assert any('bare number' in e for e in errs), errs
    with pytest.raises(matclaim.MatClaimError, match='bare number'):
        matclaim.compile_material(bad)


def test_the_audit_refuses_measured_without_a_source(plank_claim, tmp_path):
    """the state-document way: the bad claim is written to its FILE first, then refused from the file"""
    bad = copy.deepcopy(plank_claim)
    bad['layers'][0]['color'][0] = {"v": "#6b4526", "tag": "measured", "src": ""}
    p = tmp_path / 'bad_claim.json'
    matclaim.save(bad, p)
    a = matclaim.audit(matclaim.load(p))
    assert not a['ok']
    assert any('measured without a source' in f for f in a['faults']), a['faults']
    with pytest.raises(matclaim.MatClaimError, match='measured without a source'):
        matclaim.compile_material(matclaim.load(p))


def test_the_claim_roundtrips_file_material_file(plank_claim, tmp_path):
    m = matclaim.compile_material(plank_claim)
    assert m['bl_claim'] and m['bl_cost'] == matclaim.cost(plank_claim)
    back = matclaim.read_claim(m)
    p1, p2 = tmp_path / 'a.json', tmp_path / 'b.json'
    matclaim.save(plank_claim, p1)
    matclaim.save(back, p2)
    assert p1.read_text() == p2.read_text()
    bpy.data.materials.remove(m)


def test_rebuild_re_derives_the_material_from_the_file(plank_claim, tmp_path):
    p = tmp_path / 'plank.json'
    matclaim.save(plank_claim, p)
    m1 = matclaim.compile_material(matclaim.load(p))
    d1 = matclaim.digest(m1)
    name = m1.name
    assert m1['bl_claim'] == p.read_text()
    bpy.data.materials.remove(m1)
    assert bpy.data.materials.get(name) is None          # the datablock is gone; only the file remains
    m2 = matclaim.rebuild(p)
    assert matclaim.digest(m2) == d1 and len(d1) == 64
    assert m2.name == name
    bpy.data.materials.remove(m2)


def test_cost_budget_refuses(plank_claim):
    assert 0 < matclaim.cost(plank_claim) <= matclaim.BUDGET
    heavy = {"name": "heavy", "layers": [
        {"color": [C("#55524e", "measured", "the fixture"), C("#6a6762", "measured", "the fixture")],
         "rough": C(0.5, "assumed", "a cost probe, not a material"),
         "metal": C(0.0, "assumed", "a cost probe, not a material"),
         "field": {"kind": "cells", "size": C(0.015, "measured", "the pores' spacing"),
                   "detail": C(6, "measured", "the pores' depth: 9*(6+1)=63, over the 64-unit budget"),
                   "stretch": [C(1.0, "adopted", "isotropic"), C(1.0, "adopted", "isotropic"), C(1.0, "adopted", "isotropic")]}}]}
    assert matclaim.cost(heavy) > matclaim.BUDGET
    with pytest.raises(matclaim.MatClaimError, match='cost'):
        matclaim.compile_material(heavy)


def _grime_claim():
    return {"name": "wall_grime", "layers": [
        {"name": "plaster",
         "color": [C("#8c8a85", "measured", "the patch's light k-means cluster"),
                   C("#a5a29c", "measured", "the patch's light k-means cluster")],
         "rough": C(0.75, "assumed", "aged painted plaster, matte; one photo cannot give roughness"),
         "metal": C(0.0, "assumed", "substance dielectric (the sheet's word: painted plaster)"),
         "field": {"kind": "noise", "size": C(0.25, "measured", "the autocorrelation's 0.4 crossing"),
                   "detail": C(4, "measured", "the radial spectrum's slope")}},
        {"name": "grime",
         "color": [C("#2a241c", "measured", "the patch's dark k-means cluster"),
                   C("#3a3228", "measured", "the patch's dark k-means cluster")],
         "rough": C(0.8, "assumed", "grime is matte; no feedback in the fit"),
         "metal": C(0.0, "assumed", "substance dielectric (grime is soot and damp)"),
         "coverage": C(0.2, "measured", "the dark cluster's share of the patch"),
         "cause": "cavity", "bias": C(0.5, "assumed", "cavities collect grime"),
         "cause_lo": C(0.0, "measured", "the concave corner's edge itself (distance 0)"),
         "cause_hi": C(0.18, "measured", "the grime reaches 18 cm out of the corner (the patch, the camera solve)"),
         "placement": {"axis": "z", "lo": C(0.9, "measured", "the streaks' tops, patch rows 30-34"),
                       "hi": C(1.8, "measured", "the streaks' bottoms, patch rows 52-60")},
         "field": {"kind": "noise", "size": C(0.15, "measured", "the streaks' width"),
                   "detail": C(3, "measured", "the streaks' edge softness")}}]}


def test_the_audit_line(plank_claim):
    a = matclaim.audit(plank_claim)
    assert a['ok'], a['faults']
    line = a['line']
    assert 'plank_pine' in line and 'cost' in line
    assert 'earlywood' in line and 'wood_disp' in line           # the attributes read
    a2 = matclaim.audit(_grime_claim())
    assert a2['ok'], a2['faults']
    assert 'bl_cavity_dist' in a2['line']                       # a cause reads a distance attribute
    assert 'cavity 0.0..0.18 m of the edge' in a2['line']       # the band named in metres (I8)
    assert 'grime placed z 0.9..1.8 m (measured)' in a2['line']  # layers placed where measured
    assert 'measured' in a2['line'] and 'defaults' in a2['line']  # the provenance census
    m = matclaim.compile_material(_grime_claim())                # the placement path builds
    bpy.data.materials.remove(m)


def test_bl_masks_signs():
    me = bpy.data.meshes.new('mc_cube')
    s = 1.0
    me.from_pydata([(x, y, z) for x in (-s, s) for y in (-s, s) for z in (-s, s)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.update()
    ob = bpy.data.objects.new('mc_cube_ob', me)
    bpy.context.scene.collection.objects.link(ob)
    matclaim.add_masks(ob, cell=0.5)
    ob.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m = ev.to_mesh()
    edge = np.array([d.value for d in m.attributes['bl_edge'].data])
    cav = np.array([d.value for d in m.attributes['bl_cavity'].data])
    co = np.array([v.co[:] for v in m.vertices])
    ev.to_mesh_clear()
    # a corner has no zero coordinate, an edge midpoint exactly one, a face centre two
    assert edge.max() > 0.95 and cav.max() < 1e-6            # a cube: convex only, signs as measured
    assert edge[(np.abs(co) < 1e-6).sum(1) >= 2].max() < 1e-6  # the attribute is 1 ON the edges, 0 inside
    # an L prism: the inner corner is concave
    cs = [(0, 0), (1, 0), (1, 0.4), (0.4, 0.4), (0.4, 1), (0, 1)]
    pts, faces = [], []
    for z in (0, 1):
        pts += [(x, y, z) for x, y in cs]
    for i in range(6):
        j = (i + 1) % 6
        faces.append((i, j, j + 6, i + 6))
    faces.append((5, 4, 3, 2, 1, 0))
    faces.append((6, 7, 8, 9, 10, 11))
    me2 = bpy.data.meshes.new('mc_L')
    me2.from_pydata(pts, [], faces)
    me2.update()
    ob2 = bpy.data.objects.new('mc_L_ob', me2)
    bpy.context.scene.collection.objects.link(ob2)
    matclaim.add_masks(ob2, cell=0.25)
    ob2.update_tag()
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev2 = ob2.evaluated_get(dg)
    m2 = ev2.to_mesh()
    edge2 = np.array([d.value for d in m2.attributes['bl_edge'].data])
    cav2 = np.array([d.value for d in m2.attributes['bl_cavity'].data])
    ev2.to_mesh_clear()
    assert cav2.max() > 0.5 and edge2.max() > 0.9
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.objects.remove(ob2, do_unlink=True)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(me2)
    g = bpy.data.node_groups.get('BL_Masks')
    if g is not None and g.users == 0:
        bpy.data.node_groups.remove(g)


def test_quantile_calibration_keeps_coverage_honest():
    """coverage 0.3 really covers 30 percent (STUDY 3.D): red over grey, counted per pixel"""
    claim = {"name": "mc_calib", "layers": [
        {"name": "base", "color": [C("#808080", "measured", "the neutral grey of the probe"),
                                   C("#909090", "measured", "the neutral grey of the probe")],
         "rough": C(0.5, "assumed", "a calibration probe, not a material"),
         "metal": C(0.0, "assumed", "a calibration probe, not a material"),
         "field": {"kind": "noise", "size": C(1.0, "adopted", "the calibration probe's size"),
                   "detail": C(2, "adopted", "the calibration probe's detail")}},
        {"name": "red", "color": [C("#ff0000", "measured", "the marker"), C("#ff0000", "measured", "the marker")],
         "rough": C(0.5, "assumed", "flat for the count"),
         "metal": C(0.0, "assumed", "a calibration probe, not a material"),
         "coverage": C(0.3, "measured", "the share the study asked for"),
         "field": {"kind": "noise", "size": C(1.0, "adopted", "the calibration probe's size"),
                   "detail": C(2, "adopted", "the calibration probe's detail")}}]}
    m = matclaim.compile_material(claim)
    px = matclaim.probe_render(m, 128, 8.0)
    frac = float((px[..., 0] - px[..., 1] > 0.5).mean())
    bpy.data.materials.remove(m)
    assert 0.24 < frac < 0.36, frac


# ---------------------------------------------------------------- I6: the attribute field kind

def test_the_plank_carries_the_stored_displacement(templates):
    """the Wood group now stores D itself (wood_disp): with the fibre and checks off, it is exactly
    A_Ring times the centred latewood profile of the stored ring phase (WOOD_MATHEMATICS 5)"""
    p = _plank(templates, A_Fibre=0.0, A_Check=0.0)
    try:
        a = p['attrs']
        for name in ('ring_phase', 'ring_radius', 'earlywood', 'end_grain', 'log_rho', 'wood_disp'):
            assert name in a, name
        want = 0.0012 * wood.latewood_profile(a['ring_phase'], p['P'])
        assert np.allclose(a['wood_disp'], want, atol=2e-5), float(np.abs(a['wood_disp'] - want).max())
        assert a['wood_disp'].min() > -0.0013 and a['wood_disp'].max() < 0.0013
    finally:
        _plank_clean(p)


def _colour_follows(plank_mat, p, earlywood, wood_disp):
    """a static copy of the evaluated plank with the two grain attributes REPLACED by hand, rendered:
    proves the render is a function of the attribute values, never of noise or position"""
    me = p['static'].copy()
    _set_attr(me, 'earlywood', earlywood)
    _set_attr(me, 'wood_disp', wood_disp)
    ob = _static_ob(me, plank_mat, 'mc_static_ob')
    px = _shot(ob)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return px


def test_the_colour_comes_from_the_earlywood_attribute(templates, plank_mat, plank_claim):
    """halves: earlywood 0 below z 0, 1 above: the two halves of the render come out in the claim's
    two colours, and inverting the attribute swaps them (noise would render the same image)"""
    p = _plank(templates, A_Fibre=0.0)
    try:
        z = p['co'][:, 2]
        dark, light = (_lin(c['v']) for c in plank_claim['layers'][0]['color'])
        px = _colour_follows(plank_mat, p, (z > 0).astype(float), np.zeros(len(z)))
        left, right = _band(px, 20, 45), _band(px, 52, 76)
        assert np.abs(left - dark).max() < 0.08, (left, dark)
        assert np.abs(right - light).max() < 0.08, (right, light)
        px2 = _colour_follows(plank_mat, p, (z <= 0).astype(float), np.zeros(len(z)))
        left2, right2 = _band(px2, 20, 45), _band(px2, 52, 76)
        assert np.abs(left2 - light).max() < 0.08 and np.abs(right2 - dark).max() < 0.08
    finally:
        _plank_clean(p)


def test_the_relief_comes_from_the_stored_displacement(templates, plank_mat):
    """with the colour held uniform, striping wood_disp changes the render: the bump reads the stored
    displacement, not a pattern re-derived from the colour field"""
    p = _plank(templates, A_Fibre=0.0)
    try:
        x = p['co'][:, 0]
        stripes = ((np.floor(x / 0.12) % 2) * 0.05).astype(float)      # 8 bands along the length, 0 or 50 mm
        flat = _colour_follows(plank_mat, p, np.full(len(x), 0.5), np.zeros(len(x)))
        strip = _colour_follows(plank_mat, p, np.full(len(x), 0.5), stripes)
        assert float(np.abs(strip - flat).mean()) > 0.01, float(np.abs(strip - flat).mean())
    finally:
        _plank_clean(p)


def test_the_pattern_follows_the_plank_not_the_seed(templates, plank_mat):
    """a different seed moves the plank's own fibre noise (wood_disp) — the attribute the material's
    relief reads; the rings (earlywood) stay, as they must: the seed never touches the ring field"""
    a = _plank(templates, A_Fibre=0.004, Seed=0)
    b = _plank(templates, A_Fibre=0.004, Seed=5)
    try:
        assert float(np.abs(a['attrs']['wood_disp'] - b['attrs']['wood_disp']).mean()) > 1e-4
        assert float(np.abs(a['attrs']['earlywood'] - b['attrs']['earlywood']).mean()) < 1e-9
        px = _colour_follows(plank_mat, a, a['attrs']['earlywood'], a['attrs']['wood_disp'])
        py = _colour_follows(plank_mat, b, b['attrs']['earlywood'], b['attrs']['wood_disp'])
        assert float(np.abs(px - py).mean()) > 0.005, float(np.abs(px - py).mean())
    finally:
        _plank_clean(a)
        _plank_clean(b)


def test_the_pattern_follows_the_planks_place_in_the_log(templates, plank_mat):
    """a plank cut elsewhere in the log (the ring phase half a ring over): the ring field moves, the
    earlywood moves, and the RENDER moves with them — the material reads the plank, it does not paint
    its own pattern"""
    a = _plank(templates, A_Fibre=0.0, RingPhase0=0.0)
    b = _plank(templates, A_Fibre=0.0, RingPhase0=0.5)
    try:
        assert float(np.abs(a['attrs']['ring_phase'] - b['attrs']['ring_phase']).mean()) > 0.1
        assert float(np.abs(a['attrs']['earlywood'] - b['attrs']['earlywood']).mean()) > 0.05
        px = _colour_follows(plank_mat, a, a['attrs']['earlywood'], a['attrs']['wood_disp'])
        py = _colour_follows(plank_mat, b, b['attrs']['earlywood'], b['attrs']['wood_disp'])
        assert float(np.abs(px - py).mean()) > 0.02, float(np.abs(px - py).mean())
    finally:
        _plank_clean(a)
        _plank_clean(b)


def test_the_material_reads_the_attributes_it_claims(plank_mat):
    """structurally: the earlywood Attribute node reaches the BSDF's Base Color and Roughness, the
    wood_disp Attribute node reaches the Bump (the Normal input)"""
    t = plank_mat.node_tree
    bsdf = next(n for n in t.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    attrs = {n.attribute_name: n for n in t.nodes if n.bl_idname == 'ShaderNodeAttribute'}
    assert 'earlywood' in attrs and 'wood_disp' in attrs

    def reaches(src, input_name):
        seen, frontier = {src}, [src]
        while frontier:
            n = frontier.pop()
            for l in t.links:
                if l.from_node == n:
                    if l.to_node == bsdf and l.to_socket.name == input_name:
                        return True
                    if l.to_node not in seen:
                        seen.add(l.to_node)
                        frontier.append(l.to_node)
        return False

    assert reaches(attrs['earlywood'], 'Base Color')
    assert reaches(attrs['earlywood'], 'Roughness')
    assert reaches(attrs['wood_disp'], 'Normal')


def test_the_terrain_attributes_read_the_same_way(plank_mat):
    """a claim whose field is terrain_slope (room C3): the colour follows the mesh's own attribute —
    flipping the attribute flips the image's left-right difference"""
    claim = {"name": "mc_terrain", "layers": [
        {"name": "ground",
         "color": [C("#3a3a36", "measured", "the flat ground's cluster"),
                   C("#8b857a", "measured", "the steep ground's cluster")],
         "rough": C(0.9, "assumed", "bare earth"),
         "metal": C(0.0, "assumed", "substance dielectric (bare earth)"),
         "field": {"kind": "attribute", "name": "terrain_slope",
                   "scale": C(1.0, "derived", "terrain_slope is already 0..1 (room C3)")}}]}
    assert matclaim.cost(claim) <= matclaim.BUDGET
    m = matclaim.compile_material(claim)
    me = bpy.data.meshes.new('mc_ground')
    h = 0.5
    me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    me.update()
    xs = np.array([-h, h, h, -h])
    results = []
    for values in (0.5 + xs, 0.5 - xs):
        me2 = me.copy()
        _set_attr(me2, 'terrain_slope', values)
        ob = _static_ob(me2, m, 'mc_ground_ob')
        px = _shot(ob, axis='z', scale=1.1)
        results.append((_band(px, 8, 44)[0], _band(px, 52, 88)[0]))
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me2)
    (l1, r1), (l2, r2) = results
    assert (r1 - l1) * (r2 - l2) < 0 and abs(r1 - l1) > 0.05 and abs(r2 - l2) > 0.05
    bpy.data.meshes.remove(me)
    bpy.data.materials.remove(m)


def test_the_plank_cost_stays_within_the_budget(plank_claim):
    assert matclaim.cost(plank_claim) <= matclaim.BUDGET
    a = matclaim.audit(plank_claim)
    assert a['ok'] and 'cost %d of %d' % (matclaim.cost(plank_claim), matclaim.BUDGET) in a['line']


def test_gain_stretches_a_fields_patches_and_costs_one():
    """gain (29 Dec): a thin wash shows its substrate in broad patches; the field's own spread is
    stretched around .5 instead of widening the palette. Range 1..6, a cost unit above 1."""
    c = _grime_claim()
    base = matclaim.cost(c)
    c['layers'][0]['field']['gain'] = C(3.0, 'measured', 'limewash thin/thick patch share')
    assert not matclaim.validate(c), matclaim.validate(c)
    assert matclaim.cost(c) == base + 1
    m = matclaim.compile_material(c); bpy.data.materials.remove(m)      # the stretch nodes build
    c['layers'][0]['field']['gain'] = C(7.0, 'assumed', 'x')
    e = matclaim.validate(c)
    assert any('gain' in x and 'outside' in x for x in e), e


def test_blocks_is_a_per_block_value_on_the_mortar_lattice():
    """kind blocks (29 Dec): a random 0..1 per stone on the same brick lattice the joints use
    (size = course height); cost 2 like bricks."""
    c = _grime_claim()
    c['layers'].append({"name": "blocks", "color": [C("#7a7466", "measured", "darkest block"),
                                                     C("#b3ab94", "measured", "lightest block")],
                        "rough": C(0.75, "assumed", "stone matte"), "metal": C(0.0, "adopted", "dielectric"),
                        "field": {"kind": "blocks", "size": C(0.20, "measured", "course height 200 mm"),
                                  "detail": C(2, "assumed", "unused by the lattice")},
                        "relief": C(4.0, "measured", "faces out of plane +-2 mm")})
    base = matclaim.cost(_grime_claim())
    assert not matclaim.validate(c), matclaim.validate(c)
    assert matclaim.cost(c) == base + 2 + 1                   # the field + the layer
    m = matclaim.compile_material(c); bpy.data.materials.remove(m)
