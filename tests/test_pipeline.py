"""Phase 1.4: OSA's pipeline under the keeper (src/hitch/smith/pipeline.py): the wrapper's job by rule, with a fake
keeper and a fake osa package (no OSA, no GPU)."""
import json
import sys
import types

import numpy as np
import pytest

from hitch.smith import ledger, pipeline


class FakeKeeper:
    def __init__(self, safe=None):
        self.calls = []
        self.safe_result = safe or {'safe': True, 'free_mb': 11700, 'magnitude_ready_s': 3.0}

    def acquire(self, tenant, mb, need='gpu', timeout=180):
        self.calls.append(('acquire', tenant, mb, need))
        return types.SimpleNamespace(tenant=tenant, pid=1, since='t', mb=mb, gpu=True, dict=dict)

    def release(self, lease):
        self.calls.append(('release', lease.tenant))

    def safe(self):
        self.calls.append(('safe',))
        return self.safe_result

    def say(self, text):
        self.calls.append(('say', text))


def _osa_fake(monkeypatch, fail=None):
    """a fake osa package: segment.sam3 (writes instances.json or raises) and cli.main (calls segment.sam3)"""
    osa = types.ModuleType('osa')
    seg = types.ModuleType('osa.segment')
    cli = types.ModuleType('osa.cli')
    seen = {}

    def sam3(root, cams, prompts):
        seen['root'] = root
        if fail:
            raise fail
        (root / 'instances.json').write_text(json.dumps([{'id': 'a'}, {'id': 'b'}]))
    seg.sam3 = sam3

    def main(argv=None):
        argv = sys.argv[1:] if argv is None else argv
        seen['argv'] = argv
        seg.sam3(seen.setdefault('root', __import__('pathlib').Path(argv[argv.index('-o') + 1])),
                 {'views': [{'name': f'{i}.png'} for i in range(16)]}, [])
        return 0
    cli.main = main
    osa.segment, osa.cli = seg, cli
    monkeypatch.setenv('HITCH_SEGMENTER', 'sam3')            # these tests drive OSA's own sam3 seam; Mirage is tested apart
    monkeypatch.setitem(sys.modules, 'osa', osa)
    monkeypatch.setitem(sys.modules, 'osa.segment', seg)
    monkeypatch.setitem(sys.modules, 'osa.cli', cli)
    return seg, seen


def test_run_dir_is_the_parent_of_the_output_folder():
    assert pipeline.run_dir_of(['v.mp4', '-o', '/x/y/osa', '--provider', 'openai']) == pipeline.Path('/x/y')
    assert pipeline.run_dir_of(['v.mp4', '--out=/a/b']) == pipeline.Path('/a')
    assert pipeline.run_dir_of(['v.mp4']) == pipeline.Path.cwd()


def test_a_passing_sam3_step_takes_the_card_writes_instances_and_safe(tmp_path, monkeypatch):
    k = FakeKeeper()
    seg, seen = _osa_fake(monkeypatch)
    run = tmp_path / '2027-01-02-T3-room-osa'
    (run / 'osa').mkdir(parents=True)
    code = pipeline.main(['v.mp4', '-o', str(run / 'osa'), '--provider', 'openai'], keeper=k)
    assert code == 0
    acq = [c for c in k.calls if c[0] == 'acquire']
    assert acq == [('acquire', 'magnitude', None, 'gpu'), ('acquire', 'sam3', 9000, 'gpu'),
                   ('acquire', 'magnitude', None, 'gpu')], 'the card: magnitude for the run, sam3 for its step, back'
    assert k.calls[-2:] == [('safe',), ('release', 'magnitude')], 'the stance, then the release at the end'
    rows = ledger.rows(run / 'ledger.jsonl', strict=True)
    assert [r['step'] for r in rows] == ['observe.sam3', 'pipeline.osa']
    r = rows[0]
    assert r['actor'] == 'hitch' and r['kind'] == 'sam3' and r['status'] == 'ok' and r['gpu'] is True
    assert r['readings']['frames'] == 16 and r['readings']['instances'] == 2 and r['readings']['safe']['safe'] is True
    assert rows[1]['actor'] == 'osa' and rows[1]['status'] == 'ok'


def test_an_oom_in_sam3_is_classed_released_and_the_card_made_safe_before_the_raise(tmp_path, monkeypatch):
    k = FakeKeeper(safe={'safe': True, 'free_mb': 11000, 'magnitude_ready_s': 48.5})
    err = RuntimeError('CUDA out of memory. Tried to allocate 770.00 MiB. GPU 0 has a total capacity of 11.62 GiB')
    _osa_fake(monkeypatch, fail=err)
    run = tmp_path / 'church'
    (run / 'osa').mkdir(parents=True)
    with pytest.raises(RuntimeError):
        pipeline.main(['v.mp4', '-o', str(run / 'osa')], keeper=k)
    assert [c[0] for c in k.calls] == ['acquire', 'acquire', 'say', 'release', 'safe', 'release'], k.calls
    rows = ledger.rows(run / 'ledger.jsonl', strict=True)
    assert rows[0]['step'] == 'observe.sam3' and rows[0]['status'] == 'failed'
    assert rows[0]['error'].startswith('oom: RuntimeError: CUDA out of memory')
    assert rows[0]['readings']['safe']['magnitude_ready_s'] == 48.5 and 'instances' not in rows[0]['readings']
    assert rows[1]['step'] == 'pipeline.osa' and rows[1]['status'] == 'failed' and rows[1]['error'].startswith('oom')


def test_a_card_busy_refusal_is_a_crash_class_row_and_no_safe(tmp_path, monkeypatch):
    from hitch.smith import card
    k = FakeKeeper()
    k.acquire = lambda *a, **kw: (_ for _ in ()).throw(card.CardBusy('blender-owner holds the card'))
    k.calls = []
    _osa_fake(monkeypatch)
    run = tmp_path / 'r'
    (run / 'osa').mkdir(parents=True)
    with pytest.raises(card.CardBusy):
        pipeline.main(['v.mp4', '-o', str(run / 'osa')], keeper=k)
    assert k.calls == [], 'refused before anything ran: nothing to make safe'
    row = ledger.rows(run / 'ledger.jsonl', strict=True)[0]
    assert row['step'] == 'card.acquire' and row['status'] == 'needs-decision' and 'blender-owner' in row['error']
    assert ledger.needs_decision(run / 'ledger.jsonl') is True
    wrapped = pipeline.sam3_under_keeper(k, lambda root, cams, prompts: None, run)
    with pytest.raises(card.CardBusy):
        wrapped(run / 'osa', {'views': []}, [])
    assert len(ledger.rows(run / 'ledger.jsonl')) == 1, 'the step itself writes no row when refused the card'


def test_text_prompts_are_added_in_chunks_of_six_on_the_same_session(tmp_path):
    calls = []

    class Proc:
        def add_text_prompt(self, sess, text):
            calls.append(list(text) if isinstance(text, list) else [text])

    original = Proc.add_text_prompt
    pipeline.chunk_text_prompts(Proc, size=6)
    try:
        p, s = Proc(), object()
        texts = [f'prompt {i}' for i in range(24)]
        p.add_text_prompt(s, texts)
        assert [len(c) for c in calls] == [6, 6, 6, 6]
        assert sum(calls, []) == texts
        p.add_text_prompt(s, 'one')
        assert calls[-1] == ['one']
    finally:
        Proc.add_text_prompt = original


def test_sam3_under_keeper_merges_extra_readings_into_its_row(tmp_path, monkeypatch):
    import time as _t
    from hitch.smith import card

    class K:
        def __init__(self): self.rows = []
        def say(self, t): pass
        def acquire(self, tenant, mb=None, need='gpu'):
            return card.Lease(tenant=tenant, pid=1, since='2027-01-02T00:00:00Z', mb=mb or 0, gpu=(need == 'gpu'),
                              path=tmp_path / 'lease.json')
        def release(self, lease): pass
        def safe(self): return {'safe': True}

    def ok(root, cams, prompts, *a, **kw):
        pass
    run_dir = tmp_path / 'run'; run_dir.mkdir()
    w = pipeline.sam3_under_keeper(K(), ok, run_dir, attempt=2, extra={'lever': 'allocator', 'prompt_chunk': 6})
    w(tmp_path, {'views': []}, [])
    row = json.loads((run_dir / 'ledger.jsonl').read_text().splitlines()[-1])
    assert row['step'] == 'observe.sam3' and row['status'] == 'ok' and row['attempt'] == 2
    assert row['readings']['lever'] == 'allocator' and row['readings']['prompt_chunk'] == 6


def test_an_inline_json_config_reaches_osa_as_a_file(tmp_path, monkeypatch):
    """attempt ma-1 of 2027-01-02-T3-room-osa died on it: OSA's --config takes a JSON FILE path, and the
    one-command law records the config inline. The launcher writes an inline JSON object beside the run's
    ledger (config.inline.json) and hands OSA the path; a real path passes through untouched."""
    _osa_fake(monkeypatch)
    run = tmp_path / 'room'
    (run / 'osa').mkdir(parents=True)
    inline = '{"fps": 10, "max_frames": 3000, "width": 576}'
    code = pipeline.main(['v.mp4', '-o', str(run / 'osa'), '--config', inline, '--provider', 'openai'], keeper=FakeKeeper())
    assert code == 0
    cfg = run / 'config.inline.json'
    assert cfg.exists() and json.loads(cfg.read_text()) == json.loads(inline), 'the inline config lands in the run folder'


def test_the_learned_observation_takes_the_card_writes_osa_files_and_a_row(tmp_path, monkeypatch):
    """the owner's ruling of 2 Jan 2027: COLMAP retired; the learned observation is osa.cameras.solve under the keeper."""
    from hitch.smith import observe_learned as ol
    k = FakeKeeper()
    seen = {}

    def fake_run(root, frames, weights=None, log=None, **kw):
        seen['frames'], seen['weights'] = frames, weights
        return {'W': 4, 'H': 4, 'K': np.eye(3).tolist(), 'views': [], 'metric': True,
                'diagnostics': {'registered': 3, 'trajectory_jumps': ['b'],
                                'chunk_alignment': [{'median': 0.01, 'max': 0.2}, {'median': 0.02, 'max': 0.1}],
                                'loop': {'before_m': None}}}
    monkeypatch.setattr(ol, 'run', fake_run)
    run = tmp_path / '2027-01-02-T3-room-osa'; run.mkdir()
    (run / 'osa' / 'raw').mkdir(parents=True)
    wrapped = pipeline.learned_under_keeper(k, lambda *a, **kw: 'colmap', run, weights='/w')
    out = wrapped(run / 'osa', [{'name': '00000.png', 't': 0.0}, {'name': '00001.png', 't': 0.1}, {'name': '00002.png', 't': 0.2}])
    assert out['diagnostics']['registered'] == 3
    assert ('acquire', 'mapanything', 8000, 'gpu') in k.calls and ('release', 'mapanything') in k.calls
    assert seen['weights'] == '/w' and seen['frames'][1]['path'].endswith('raw/00001.png') and seen['frames'][1]['t'] == 0.1
    rows = ledger.rows(run / 'ledger.jsonl', strict=True)
    assert [r['step'] for r in rows] == ['observe.learned'] and rows[0]['status'] == 'ok' and rows[0]['gpu'] is True
    rd = rows[0]['readings']
    assert rd['frames'] == 3 and rd['registered'] == 3 and rd['residual_median_m'] == 0.02 and rd['residual_max_m'] == 0.2
    assert rd['jumps'] == 1 and rd['loop'] == {'before_m': None}


def test_a_failing_learned_observation_is_classed_and_released(tmp_path, monkeypatch):
    from hitch.smith import observe_learned as ol
    k = FakeKeeper()
    run = tmp_path / 'run'; run.mkdir()

    def boom(*a, **kw):
        raise RuntimeError('CUDA out of memory')
    monkeypatch.setattr(ol, 'run', boom)
    wrapped = pipeline.learned_under_keeper(k, lambda *a, **kw: 'colmap', run)
    with pytest.raises(RuntimeError):
        wrapped(run / 'osa', [{'name': 'x.png', 't': 0.0}])
    assert ('release', 'mapanything') in k.calls
    rows = ledger.rows(run / 'ledger.jsonl', strict=True)
    assert rows[0]['status'] == 'failed' and 'oom' in rows[0]['error']
