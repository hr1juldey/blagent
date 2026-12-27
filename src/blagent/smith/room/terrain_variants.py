"""Terrain variants with control (room C5; the owner, 28 Dec 2026: "variants and diversity of the terrain, with control").

A VARIANT is a named spec of the Terrain group's LANDSCAPE inputs: the landform controls (Tilt, TiltDir, Rise), the layers (MaxHeight,
MacroScale, MidScale, MidAmp, NearScale, NearAmp), the detail (NoiseAmp, NoiseScale, WarpStrength, DetailStrength, GullyErosion), the growth
(Margin, Blend) and the Seed. The house box, the extent and the resolution are never part of a variant: they follow the house.

CONTROL: every knob is explicit in the spec; the archetypes below are starting points a variant is DERIVED from (its seed and a few knobs
vary), so the owner can say "a basin, gentler, no gullies" and get exactly that. DIVERSITY: every candidate is measured on the real mesh
(the relief in rings around the house, the slope percentiles, the steep fraction, the direction of the highest ground), and a candidate
is accepted only if its measurement differs from every accepted variant's by at least MIN_GAP (each reading scaled by its range over the
pool): two seeds that produce the same hill in the same place are the same variant and the second is dropped.

    python -m blagent.smith.room.terrain_variants --n 12 --out out/room/terrain_variants.json     # 12 diverse variants, measured in the live Blender
    python -m blagent.smith.room.terrain_variants --sheet out/room/views/terrain_variants.png     # one wide look per variant, a contact sheet
    python -m blagent.smith.room.terrain_variants --apply basin_3                                   # the live terrain claim takes that variant
"""
import argparse, json, math, os, pathlib, sys, time
import numpy as np

_here = pathlib.Path(__file__).resolve()
ROOM = pathlib.Path(os.environ.get('BLAGENT_ROOM', (pathlib.Path.cwd() / 'out' / 'room') if (pathlib.Path.cwd() / 'out' / 'room').exists() else _here.parents[4] / 'out' / 'room'))
LANDSCAPE = ('Tilt', 'TiltDir', 'Rise', 'MaxHeight', 'MacroScale', 'MidScale', 'MidAmp', 'NearScale', 'NearAmp', 'NoiseAmp', 'NoiseScale',
             'WarpStrength', 'DetailStrength', 'GullyErosion', 'Margin', 'Blend', 'Seed')
ARCHETYPES = {                                                                                       # the landform knobs; the layers' scales stay the group's
    'plain':    dict(Tilt=0.0, Rise=0.0, MaxHeight=1.2, MidAmp=0.10, NearAmp=0.03, NoiseAmp=0.6, GullyErosion=0.2, DetailStrength=0.3),
    'rolling':  dict(Tilt=0.0, Rise=0.0, MaxHeight=4.0, MidAmp=0.30, NearAmp=0.08, NoiseAmp=1.2, GullyErosion=0.8, DetailStrength=0.8),
    'hills':    dict(Tilt=0.0, Rise=0.0, MaxHeight=7.5, MidAmp=0.25, NearAmp=0.06, NoiseAmp=1.5, GullyErosion=1.5, DetailStrength=1.2),
    'basin':    dict(Tilt=0.0, Rise=6.0, MaxHeight=3.0, MidAmp=0.20, NearAmp=0.05, NoiseAmp=1.0, GullyErosion=1.0, DetailStrength=0.8),
    'mound':    dict(Tilt=0.0, Rise=-4.0, MaxHeight=2.5, MidAmp=0.25, NearAmp=0.06, NoiseAmp=1.0, GullyErosion=0.6, DetailStrength=0.6),
    'hillside': dict(Tilt=0.10, Rise=0.0, MaxHeight=5.0, MidAmp=0.30, NearAmp=0.08, NoiseAmp=1.2, GullyErosion=1.2, DetailStrength=1.0),
    'hollow':   dict(Tilt=0.03, Rise=3.5, MaxHeight=3.5, MidAmp=0.20, NearAmp=0.05, NoiseAmp=0.8, GullyErosion=0.9, DetailStrength=0.7),
}
READINGS = ('relief_near', 'relief_mid', 'relief_far', 'slope_p90', 'steep_frac', 'tilt_fit', 'rise_fit', 'high_dir_x', 'high_dir_y', 'rugosity')
RINGS = ((8, 16), (16, 32), (32, 60))                                                               # metres from the house box, on the 120 m site


def variant(name, archetype, seed, **knobs):
    """a spec: the archetype's landform knobs, the seed, then the explicit knobs over them"""
    v = dict(ARCHETYPES[archetype]); v.update(knobs); v['Seed'] = int(seed); v['TiltDir'] = float(v.get('TiltDir', (seed * 137.5) % 360.0))
    return dict(id=name, archetype=archetype, inputs={k: (float(x) if k != 'Seed' else int(x)) for k, x in v.items()})


def candidates(n, archetypes=None, seed0=1):
    """n specs spread over the archetypes, their seeds apart (a seed moves every noise and the lattice)"""
    names = list(archetypes or ARCHETYPES); out = []
    for i in range(n):
        a = names[i % len(names)]; out.append(variant('%s_%d' % (a, seed0 + i * 7), a, seed0 + i * 7, TiltDir=(seed0 * 31 + i * 137.5) % 360.0))
    return out


def measure(co, slope, centre, extent):
    """the readings of a terrain mesh: co (n, 3) world, slope (n,) 1 - N.up, centre the house box's world xy; a dict of floats"""
    r = np.hypot(co[:, 0] - centre[0], co[:, 1] - centre[1]); z = co[:, 2]; out = {}
    for key, (lo, hi) in zip(('relief_near', 'relief_mid', 'relief_far'), RINGS):
        s = (r >= lo) & (r < hi); out[key] = float(z[s].max() - z[s].min()) if s.any() else 0.0
    far = r >= RINGS[0][1]; sf = slope[far]; out['slope_p90'] = float(np.percentile(sf, 90)); out['steep_frac'] = float((sf > 0.3).mean())
    out['rugosity'] = float(np.abs(np.diff(z[np.argsort(r)])).mean()) if len(z) > 1 else 0.0
    A = np.c_[co[far, 0] - centre[0], co[far, 1] - centre[1]]; k, *_ = np.linalg.lstsq(A, z[far], rcond=None)   # the best plane far out
    out['tilt_fit'] = float(np.hypot(*k)); out['rise_fit'] = float(np.polyfit(r[far], z[far], 1)[0])
    top = np.argmax(z); d = np.array([co[top, 0] - centre[0], co[top, 1] - centre[1]]); d = d / (np.linalg.norm(d) or 1.0)
    out['high_dir_x'] = float(d[0]); out['high_dir_y'] = float(d[1])
    return out


def select(measured, min_gap=0.25):
    """the greedy diverse subset: a candidate is kept when its scaled reading vector is at least min_gap from every kept one (Euclidean,
    each reading scaled by its range over the pool); the order of the input is the priority"""
    if not measured: return []
    M = np.array([[m['readings'][k] for k in READINGS] for m in measured], float)
    span = M.max(0) - M.min(0); span[span < 1e-9] = 1.0; S = (M - M.min(0)) / span
    keep = [0]
    for i in range(1, len(measured)):
        if min(np.linalg.norm(S[i] - S[j]) for j in keep) >= min_gap: keep.append(i)
    return keep


def _live():
    """the live Blender's terrain object through the room harness (its rt bridge)"""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from blagent.smith.room.room_driver import rt, result
    return rt, result


def measure_live(spec):
    """apply a spec to the LIVE terrain modifier, read its evaluated mesh (every fourth point), restore the inputs (the owner sees the
    variant flash by in the viewport)"""
    rt, result = _live()
    code = 'SPEC = ' + json.dumps({k: (int(v) if k in ('Seed', 'Resolution') else float(v)) for k, v in spec['inputs'].items()}) + '\n' + r'''
import bpy, json, numpy as np
sc = bpy.data.scenes['Room']; o = sc.objects['P_terrain_ground']; mod = o.modifiers[0]; g = mod.node_group
ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
saved = {k: getattr(mod.properties.inputs, ids[k]).value for k in SPEC if k in ids}
try:
    for k, v in SPEC.items():
        if k in ids: getattr(mod.properties.inputs, ids[k]).value = v
    with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg); me = ev.to_mesh(); n = len(me.vertices)
        co = np.empty(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); co = co + np.array(o.matrix_world.translation)
        sl = np.empty(n); me.attributes['terrain_slope'].data.foreach_get('value', sl); loc = list(o.matrix_world.translation); ext = float(getattr(mod.properties.inputs, ids['Extent']).value)
        ev.to_mesh_clear()
finally:
    for k, v in saved.items(): getattr(mod.properties.inputs, ids[k]).value = v
print(json.dumps(dict(co=co[::4].round(3).tolist(), slope=sl[::4].round(4).tolist(), loc=loc, extent=ext)))
'''
    out = result(rt(code)); d = out.get('result', out) if isinstance(out, dict) else out
    return measure(np.array(d['co']), np.array(d['slope']), (d['loc'][0], d['loc'][1]), d['extent'])


def generate(n=12, min_gap=0.25, out=None, log=print):
    """n diverse measured variants from the archetypes, written to out/room/terrain_variants.json"""
    pool = candidates(max(n * 3, 24)); measured = []
    for c in pool:
        try: r = measure_live(c)
        except Exception as e: log('  %s: not measured (%s)' % (c['id'], str(e)[:80])); continue
        measured.append(dict(id=c['id'], archetype=c['archetype'], inputs=c['inputs'], readings=r)); log('  %s: relief near %.2f mid %.2f far %.2f, slope p90 %.3f, steep %.3f' % (c['id'], r['relief_near'], r['relief_mid'], r['relief_far'], r['slope_p90'], r['steep_frac']))
        if len(select(measured, min_gap)) >= n and len(measured) >= n * 2: break
    keep = select(measured, min_gap); chosen = [measured[i] for i in keep][:n]
    doc = dict(note='terrain variants with control (room C5): each a spec of the landscape inputs; readings from the live mesh; kept %d of %d measured, min gap %.2f' % (len(chosen), len(measured), min_gap),
               readings=list(READINGS), variants=chosen)
    p = pathlib.Path(out or ROOM / 'terrain_variants.json'); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(doc, indent=1)); log('wrote %s: %d variants' % (p, len(chosen)))
    return doc


def sheet(path, doc=None, cols=4):
    """one wide look per variant, a contact sheet (PIL): the live terrain takes each spec in turn, the shot is taken, the inputs restored"""
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
    from blagent.smith.room import looks
    doc = doc or json.loads(pathlib.Path(ROOM / 'terrain_variants.json').read_text()); tiles = []
    saved = apply_inputs(doc['variants'][0]['inputs'], restore=False) or ''
    for v in doc['variants']:
        apply_inputs(v['inputs'], restore=False); looks.view((10.2, 13.2, 3.0), 105.0, 325, 30)
        p = pathlib.Path(ROOM / 'views' / ('variant_%s.png' % v['id'])); looks.shot(str(p)); looks.restore(); tiles.append((v['id'], p))
    restore_inputs(saved)
    w, h = Image.open(tiles[0][1]).size; sw = w // 2; sh = h // 2; rows = math.ceil(len(tiles) / cols)
    S = Image.new('RGB', (cols * sw, rows * (sh + 28)), (30, 30, 30)); dr = ImageDraw.Draw(S)
    for i, (name, p) in enumerate(tiles):
        S.paste(Image.open(p).resize((sw, sh)), ((i % cols) * sw, (i // cols) * (sh + 28) + 28)); dr.text(((i % cols) * sw + 6, (i // cols) * (sh + 28) + 6), name, fill=(230, 230, 230))
    S.save(path); return tiles


def apply_inputs(inputs, restore=True):
    """the live terrain modifier takes a spec's landscape inputs (restore: give them back after; the claim is the truth between cycles)"""
    rt, result = _live()
    code = 'SPEC = ' + json.dumps({k: (int(v) if k in ('Seed', 'Resolution') else float(v)) for k, v in inputs.items()}) + '\n' + r'''
import bpy, json
o = bpy.data.scenes['Room'].objects['P_terrain_ground']; mod = o.modifiers[0]; g = mod.node_group
ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
SAVED = json.dumps({k: getattr(mod.properties.inputs, ids[k]).value for k in SPEC if k in ids}) if RESTORE else ''
for k, v in SPEC.items():
    if k in ids: getattr(mod.properties.inputs, ids[k]).value = v
print(json.dumps(dict(saved=SAVED)))
'''
    code = 'RESTORE = %s\n' % bool(restore) + code
    out = result(rt(code)); return json.loads(out['saved']) if isinstance(out, dict) and out.get('saved') else None


def restore_inputs(saved):
    """give the saved inputs back after a sheet"""
    if saved: apply_inputs({k: v for k, v in json.loads(saved).items()} if isinstance(saved, str) else dict(saved))


def apply(name, room=None):
    """the terrain CLAIM takes the variant: the next cycle builds it (the owner's word made durable)"""
    room = pathlib.Path(room or ROOM); doc = json.loads((room / 'terrain_variants.json').read_text())
    v = next(x for x in doc['variants'] if x['id'] == name); from blagent.smith import housekeeping as H
    act = {c['id']: c for c in (json.loads(l) for l in open(room / 'claims.jsonl') if l.strip()) if not c.get('superseded')}
    c = dict(act['terrain_ground']); c['inputs'].update(v['inputs']); H.append_claim(room, c); return v


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--n', type=int, default=12); ap.add_argument('--gap', type=float, default=0.25); ap.add_argument('--out', default=None)
    ap.add_argument('--sheet', default=None); ap.add_argument('--apply', default=None); ap.add_argument('--room', default=None)
    a = ap.parse_args(argv)
    if a.apply: v = apply(a.apply, a.room); print('applied', v['id'], json.dumps(v['inputs'])); return
    if a.sheet: print('sheet', a.sheet, len(sheet(a.sheet)), 'tiles'); return
    generate(a.n, a.gap, a.out)


if __name__ == '__main__':
    main()
