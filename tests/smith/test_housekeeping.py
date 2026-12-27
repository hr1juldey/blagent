"""The room's housekeeping standard: the context lives in files, scoped by the focus."""
import json, pathlib, pytest
from blagent.smith import housekeeping as H

TREE = {'House': {'Long wing': ['long_base', 'long_wall'], 'Porch': ['porch_deck', 'post1']}}

def room(tmp_path):
    tmp_path = pathlib.Path(tmp_path); (tmp_path / 'code').mkdir()
    for f in ('room_blender.py', 'room_driver.py', 'apply_snippet.py', 'organize_snippet.py', 'housekeeping_snippet.py'): (tmp_path / 'code' / f).write_text('import bpy\n')
    (tmp_path / 'tree.json').write_text(json.dumps(TREE)); (tmp_path / 'model_parts.json').write_text('{"parts": []}')
    return tmp_path

def test_claims_are_appended_and_read_once_by_id():
    r = room(tmp_path := __import__('tempfile').mkdtemp())
    H.append_claim(r, dict(id='w1', on='long_wall/f2', at=dict(u=0.2, v=0.5))); H.append_claim(r, dict(id='w1', on='long_wall/f2', at=dict(u=0.3, v=0.5)))
    c = H.read_claims(r); assert len(c) == 1 and c[0]['at']['u'] == 0.3 and c[0]['line'] == 2
    (r / 'claims.jsonl').write_text('{"id": "x"}\n'); 
    with pytest.raises(ValueError, match='no element'): H.read_claims(r)
    (r / 'claims.jsonl').write_text('{not json}\n')
    with pytest.raises(ValueError, match='line 1 is not JSON'): H.read_claims(r)

def test_the_tree_and_its_focus_subtree():
    assert H.tree_paths(TREE)[:3] == ['House', 'House/Long wing', 'House/Long wing/long_base']
    assert H.subtree_masses(TREE, 'House') == ['long_base', 'long_wall', 'porch_deck', 'post1']
    assert H.subtree_masses(TREE, 'House/Porch') == ['porch_deck', 'post1'] and H.subtree_masses(TREE, 'long_wall') == ['long_wall']
    with pytest.raises(ValueError): H.subtree_masses(TREE, 'Garage')
    claims = [dict(id='a', on='long_wall/f2'), dict(id='b', on='porch_deck/f5'), dict(id='c', on='post1/e8')]
    assert [c['id'] for c in H.scope(claims, H.subtree_masses(TREE, 'House/Porch'))] == ['b', 'c']

def test_a_snippet_that_uses_a_name_it_does_not_carry_is_caught():
    r = room(__import__('tempfile').mkdtemp())
    (r / 'code' / 'apply_snippet.py').write_text('import bpy, json\nfrom mathutils import Vector\ndef f(p):\n    return Vector(p) + OTHER\n')
    problems = H.check_snippets(r / 'code'); assert problems and "loads 'OTHER'" in problems[0]
    (r / 'code' / 'apply_snippet.py').write_text('import bpy, json\nfrom mathutils import Vector\ndef f(p):\n    v = Vector(p)\n    return [x for x in v] + [n for n in range(3)]\n')
    assert H.check_snippets(r / 'code') == []

def test_a_claim_is_retired_by_a_superseded_line():
    r = room(__import__('tempfile').mkdtemp())
    H.append_claim(r, dict(id='f1', on='long_wall/f2')); H.append_claim(r, dict(id='w1', on='long_wall/f2'))
    H.append_claim(r, dict(id='f1', superseded=True))
    assert [c['id'] for c in H.read_claims(r)] == ['w1']

def test_state_written_after_a_message_and_check_passes():
    r = room(__import__('tempfile').mkdtemp())
    H.append_claim(r, dict(id='a', on='long_wall/f2')); H.append_claim(r, dict(id='b', on='porch_deck/f5'))
    (r / 'message.json').write_text('{"text": "window"}'); (r / 'say.txt').write_text('done')
    c = H.check(r, code=r / 'code'); assert not c['ok'] and any('older than the last message' in p for p in c['problems'])
    st = H.write_state(r, vocabulary=('window', 'door'), last=dict(text='window'))
    assert st['claims_total'] == 2 and st['claims_in_focus'] == 2 and st['parts_by_mass'] == {'long_wall': ['a'], 'porch_deck': ['b']} and st['focus'] == 'House'
    (r / 'focus.json').write_text(json.dumps(dict(focus='House/Porch'))); st = H.write_state(r)
    assert st['focus'] == 'House/Porch' and st['masses_in_focus'] == ['porch_deck', 'post1'] and st['parts_by_mass'] == {'porch_deck': ['b']}
    assert H.check(r, code=r / 'code')['ok']
