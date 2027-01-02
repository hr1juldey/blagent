"""One step is probed alone by lever; the ladder stops at the first lever that fits."""
import json
from hitch.smith import probe


def test_the_ladder_stops_at_the_first_lever_that_fits(tmp_path):
    calls = []
    def run_lever(lever):
        calls.append(lever); return 'ok' if lever == 'six-prompts' else 'failed'
    log = []
    got = probe.ladder(tmp_path, run_lever, log=log.append)
    assert got == 'six-prompts' and calls == ['allocator', 'half-frames', 'six-prompts']
    rec = json.loads((tmp_path / 'sam3_lever.json').read_text())
    assert rec['lever'] == 'six-prompts' and rec['env']['PYTORCH_CUDA_ALLOC_CONF'] == 'expandable_segments:True'
    assert any('fits' in l for l in log)


def test_when_no_lever_fits_the_ladder_says_needs_decision(tmp_path):
    calls = []
    got = probe.ladder(tmp_path, lambda lever: calls.append(lever) or 'failed')
    assert got is None and calls == list(probe.LEVERS)
    assert json.loads((tmp_path / 'sam3_lever.json').read_text()) == {'lever': None, 'env': {}}


def test_the_levers_environments_and_limits():
    assert probe.env_for('cpu')['CUDA_VISIBLE_DEVICES'] == '' and 'CUDA_VISIBLE_DEVICES' not in probe.env_for('allocator')
    assert probe.limits_for('half-frames')[0] == 0.5 and probe.limits_for('allocator') == (1.0, 6)
    assert probe.env_for('allocator')['PROBE_LEVER'] == 'allocator'


def test_vocabulary_comes_from_the_reply_that_holds_prompts(tmp_path):
    (tmp_path / 'agent' / '0001-owner').mkdir(parents=True)
    (tmp_path / 'agent' / '0002-owner').mkdir()
    (tmp_path / 'agent' / '0001-owner' / 'response.md').write_text('```json\n{"refs": []}\n```')
    (tmp_path / 'agent' / '0002-owner' / 'response.md').write_text('prose\n```json\n{"prompts": [{"text": "pew", "family": "furniture"}]}\n```\n')
    assert probe.vocabulary(tmp_path) == [{'text': 'pew', 'family': 'furniture'}]
