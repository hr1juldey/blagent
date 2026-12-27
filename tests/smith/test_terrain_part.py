"""Room C2: the Terrain part as data, and its pre-flight. The claim is DERIVED from the parts (the bounding box of every mass except
the ground, half a metre added in plan, the object's origin at the box centre on z 0, identity axes) and appended only when it is
missing or changed; the node catalog names every node the Terrain group uses, so the pre-flight is green before any build."""
import importlib
import json
import pathlib

import pytest

from blagent.smith import housekeeping as H

CODE = pathlib.Path(__file__).parent.parent.parent / 'src' / 'blagent' / 'smith' / 'room'
PARTS = [dict(id='ground', asset='mass', at=[0.0, 0.0, -0.02], params=dict(w=60.0, d=60.0, h=0.02)),        # the reference plane: never in the box
         dict(id='wall', asset='mass', at=[3.0, 4.0, 0.0], params=dict(w=6.0, d=4.0, h=3.0)),               # x 0..6, y 2..6
         dict(id='roof', asset='roof_slab', at=[3.0, 4.0, 3.0], params=dict(length=8.0, span=6.0, rise=2.0), yaw=90),   # ridge along y: x 0..6, y 0..8, top z 5
         dict(id='steps', asset='stair', at=[7.0, 2.0, 0.0], params=dict(run=2.0, width=1.2, rise=1.0, steps=6))]        # x 6..8, y 1.4..2.6


@pytest.fixture
def driver(tmp_path, monkeypatch):
    """the driver under a state folder of its own (its module reads model_parts.json from ROOM at import)"""
    monkeypatch.setenv('ROOM', str(tmp_path)); (tmp_path / 'model_parts.json').write_text(json.dumps(dict(parts=PARTS)))
    return importlib.import_module('blagent.smith.room.room_driver')


def test_the_catalog_names_the_terrain_nodes_and_the_pre_flight_is_green():
    cat = json.loads((CODE / 'node_catalog.json').read_text())
    for typ, names in (('ShaderNodeMapRange', ['Value', 'From Min', 'From Max', 'To Min', 'To Max']),
                       ('ShaderNodeTexNoise', ['Vector', 'W', 'Scale', 'Detail', 'Roughness']),
                       ('GeometryNodeStoreNamedAttribute', ['Geometry', 'Selection', 'Name', 'Value'])):
        ins = {i[0] for k in cat[typ].values() for i in k['inputs']}
        assert set(names) <= ins, (typ, sorted(set(names) - ins))
    assert 'Result' in {o[0] for k in cat['ShaderNodeMapRange'].values() for o in k['outputs']}
    assert 'Factor' in {o[0] for k in cat['ShaderNodeTexNoise'].values() for o in k['outputs']}
    assert 'Geometry' in {o[0] for k in cat['GeometryNodeStoreNamedAttribute'].values() for o in k['outputs']}
    text = (CODE / 'templates_snippet.py').read_text()
    assert 'def gn_terrain(' in text and "node_groups.new('Terrain'" in text
    assert H.check_nodes(text, CODE / 'node_catalog.json') == []
    assert H.check_snippets(CODE) == []


def test_the_terrain_claim_is_the_house_box_with_the_origin_at_its_centre(driver):
    c = driver.terrain_claim([], PARTS)
    assert c['id'] == 'terrain_ground' and c['asset'] == 'terrain' and c['on'] == 'ground/f5'
    assert c['construction'] is True and not c.get('shell')
    i = c['inputs']
    assert (i['Extent'], i['Resolution'], i['Margin'], i['Blend'], i['WaveAmp'], i['NoiseAmp'], i['NoiseScale'], i['Seed']) == (120, 241, 4, 12, 0.0, 1.5, 18, 7)   # the ground under the house flat as a floor (room AF's bound)
    assert (i['MidScale'], i['MidAmp'], i['NearScale'], i['NearAmp']) == (0.038, 0.22, 0.11, 0.06)                                 # room C3's layers: 26 m waves at 22 percent of MaxHeight, 9 m waves at 6 percent
    assert i['BoxMin'] == [-0.5, -0.5, 0.0] and i['BoxMax'] == [8.5, 8.5, 5.0]      # every mass but the ground: x 0..8, y 0..8, z 0..5; half a metre added in plan
    assert c['origin'] == [4.0, 4.0, 0.0] and c['axes'] == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    assert driver.terrain_claim([dict(c, line=1)], PARTS) is None                   # unchanged: nothing to append


def test_the_landscape_inputs_persist_while_the_box_follows_the_house(driver):
    """the box follows the house every cycle; the landscape inputs are the owner's: a tuned WaveAmp, a layer's amplitude or the growth
    survives the regeneration (28 Dec: the regenerated claim wiped every tuned input each cycle)"""
    old = driver.terrain_claim([], PARTS); old['inputs'].update(WaveAmp=0.031, NearAmp=0.2, MaxHeight=9.0, Blend=20.0)
    assert driver.terrain_claim([old], PARTS) is None                                                 # the same house: nothing to append, the tuned claim stands
    wider = PARTS + [dict(id='wing', asset='mass', at=[12.0, 4.0, 0.0], params=dict(w=4.0, d=4.0, h=3.0))]   # x 10..14: the box grows to the east
    c = driver.terrain_claim([old], wider)
    assert c is not None and (c['inputs']['WaveAmp'], c['inputs']['NearAmp'], c['inputs']['MaxHeight'], c['inputs']['Blend']) == (0.031, 0.2, 9.0, 20.0)
    assert c['inputs']['BoxMax'] != old['inputs']['BoxMax'] and c['origin'] != old['origin']            # a wider house: the box and the origin move, the landscape stays
    assert c['axes'] == [[1, 0, 0], [0, 1, 0], [0, 0, 1]]


def test_the_terrain_claim_is_re_claimed_when_the_house_moves_or_grows(driver):
    c = driver.terrain_claim([], PARTS); have = [dict(c, line=1)]
    moved = [dict(p, at=[9.0, 4.0, 0.0]) if p['id'] == 'wall' else p for p in PARTS]            # the wall past the roof: x to 12
    m = driver.terrain_claim(have, moved); assert m['inputs']['BoxMax'] == [12.5, 8.5, 5.0] and m['origin'] == [6.0, 4.0, 0.0]
    taller = [dict(p, params=dict(p['params'], rise=3.0)) if p['id'] == 'roof' else p for p in PARTS]
    t = driver.terrain_claim(have, taller); assert t['inputs']['BoxMax'] == [8.5, 8.5, 6.0] and t['origin'] == c['origin']
    ground_only = [PARTS[0]]
    assert driver.terrain_claim(have, ground_only) is None                              # no house above the ground: no terrain to derive


def test_rederive_appends_the_terrain_claim_once(driver):
    assert 'terrain_ground' in driver.rederive_claims([], PARTS)
    claims = H.read_claims(driver.ROOM); assert [c['id'] for c in claims] == ['terrain_ground']
    assert driver.rederive_claims(claims, PARTS) == []                                   # the same house: the same claim, no new line
    assert len((driver.ROOM / 'claims.jsonl').read_text().splitlines()) == 1
