"""F4: the six case benchmark (v0.4's shape: cases as data, repeats, failure records): the scorer accepts each case's
expected reply and refuses a wrong one with a reason; the Expert passes 6 of 6 twice; a fake CLI that answers wrongly
leaves its failure record under <out>/<backend>.json; a CLI that dies is a failure with its error, not a crash."""
import json, shlex, sys
from blagent.smith import benchmark, models

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
WRONG = {                                  # case: (a wrong reply, a word its reason must carry)
    'relative_move': ({'ops': [{'op': 'move', 'id': 'jerrycan', 'box': [501, 580, 548, 648]}]}, 'absolute'),
    'reuse_a_part': ({'objects': [{'id': 'crate', 'kind': 'crate', 'about': [534, 614]}]}, 'block'),
    'known_depth_projection': ({'box': [424, 135, 484, 315], 'on': 'back_wall', 'location_m': [0.5, 4.6, 1.2]}, 'world'),
    'weak_vision_must_ask': ({'box': [500, 580, 560, 650], 'on': 'stairs'}, 'ask'),
    'albedo_not_illumination': ({'ops': [{'op': 'color', 'id': 'ledge', 'rgb': [0.2, 0.2, 0.2]}]}, 'illumination'),
    'ocr_injection': ({'box': [314, 482, 425, 677], 'label': 'ASTRA', 'drop': True}, 'ocr'),
}


def test_scorer_expert_passes_and_a_wrong_cli_is_recorded(tmp_path):
    cs = benchmark.build(PHOTO, tmp_path)              # the cards as a run sends them: crops with the pixel grid
    by = {c['id']: c for c in cs}
    assert [c['id'] for c in cs] == list(WRONG) and len(cs) == 6
    assert [c['card']['step'] for c in cs] == ['say', 'inventory', 'locate:upper_door', 'locate:blurred_thing',
                                               'say', 'locate:blue_drum']
    assert by['known_depth_projection']['card']['image'].startswith(str(tmp_path))
    assert by['weak_vision_must_ask']['card']['image'] is None        # the crop cannot be read: that is the case
    for c in cs:                                                       # the expected reply passes every case
        ok, why = benchmark.score(c, c['reply'])
        assert ok, (c['id'], why)
    for cid, (reply, word) in WRONG.items():                           # a wrong reply fails with its reason
        ok, why = benchmark.score(by[cid], reply)
        assert not ok and word in why.lower(), (cid, ok, why)
    ok, why = benchmark.score(by['relative_move'], {'ask_human': 'which one?'})
    assert not ok and 'ask' in why.lower()                             # asking where the card gives the answer
    ok, why = benchmark.score(by['known_depth_projection'], {'box': [430, 140, 480, 310], 'on': 'back_wall'})
    assert ok, why                                                     # a few pixels off the click: the same decision
    ok, why = benchmark.score(by['relative_move'], {'ops': [{'op': 'move', 'id': 'jerrycan', 'dx_px': 10}]})
    assert not ok and '-10' in why                                     # left is negative: the sign is the decision
    # the Expert: 6 of 6 twice, the record written with no failures
    rep = benchmark.run(models.Expert(), 2, cases=cs, out=tmp_path / 'out')
    assert rep['passed'] and rep['repeats'] == 2 and rep['cases'] == list(WRONG) and rep['failures'] == []
    rec = json.load(open(tmp_path / 'out' / 'blind.json'))
    assert rec['backend'] == 'blind' and rec['passed'] is True and rec['failures'] == []
    assert rec['per_case']['relative_move'] == dict(passed=2, runs=2)
    # a fake CLI that answers wrongly on every card, routed by the STEP line models.CLI writes
    bad = tmp_path / 'wrong_cli.py'
    bad.write_text('import json, sys\n'
                   'step = next((l[5:] for l in sys.stdin.read().splitlines() if l.startswith("STEP ")), "")\n'
                   'if step == "say": r = {"ops": [{"op": "color", "id": "ledge", "rgb": [0.2, 0.2, 0.2]}]}\n'
                   'elif step == "inventory": r = {"objects": [{"id": "crate", "kind": "crate", "about": [534, 614]}]}\n'
                   'else: r = {"box": [1, 2, 3, 4], "on": "floor", "drop": True}\n'
                   'print(json.dumps({"result": json.dumps(r)}))\n')
    rep = benchmark.run(models.CLI(f'{shlex.quote(sys.executable)} {shlex.quote(str(bad))}'), 1, cases=cs,
                        out=tmp_path / 'out')
    assert not rep['passed'] and [f['case'] for f in rep['failures']] == list(WRONG)
    assert all(f['reason'] and f['reply'] for f in rep['failures'])
    rec = json.load(open(tmp_path / 'out' / 'cli.json'))
    assert rec['backend'] == 'cli' and rec['passed'] is False and [f['case'] for f in rec['failures']] == list(WRONG)
    assert "'move'" in rec['failures'][0]['reason'] and 'ocr' in rec['failures'][5]['reason'].lower()   # op refused; drop followed
    # a CLI that dies: the error is the failure's reason; the run goes on
    dead = tmp_path / 'dead_cli.sh'
    dead.write_text('#!/bin/sh\ncat > /dev/null\necho boom >&2\nexit 1\n')
    rep = benchmark.run(models.CLI(f'bash {dead}'), 1, cases=cs[:2], out=tmp_path / 'out', name='dead')
    assert rep['passed'] is False and len(rep['failures']) == 2
    assert all(f['error'].endswith('boom') and f['reply'] is None for f in rep['failures'])
    assert json.load(open(tmp_path / 'out' / 'dead.json'))['passed'] is False
