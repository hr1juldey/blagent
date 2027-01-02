"""Phase 1.1: the line (docs/design/HITCH_HERMES_SPEC.md sections 1 and 3): every ledger row and results row carries
its actor; a row without an actor is invalid."""
import json
import re

import pytest

from hitch.smith import ledger, results


def test_a_row_has_every_field_of_section_3_and_its_actor():
    r = ledger.row('2027-01-02-T3-room-osa', 'observe.sam3', 'sam3', seconds=63.0, gpu=True, readings={'instances': 14})
    assert list(r) == list(ledger.FIELDS)
    assert r['actor'] == 'hitch' and r['status'] == 'ok' and r['gpu'] is True and r['threads'] == 8
    assert r['tokens'] == {'prompt': 0, 'completion': 0} and r['readings'] == {'instances': 14} and r['error'] is None
    assert re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', r['t']), r['t']


@pytest.mark.parametrize('bad', [
    {'step': 'observe.sam3', 'status': 'ok'},                       # no actor at all
    {'step': 'observe.sam3', 'status': 'ok', 'actor': 'nobody'},    # outside the line
    {'step': 'observe.sam3', 'status': 'fine', 'actor': 'hitch'},   # outside the four statuses
    ['not', 'an', 'object'],
])
def test_a_row_without_an_actor_is_invalid(bad):
    with pytest.raises(ledger.LedgerError):
        ledger.validate(bad)
    with pytest.raises(ledger.LedgerError):
        ledger.append('/tmp/never-written.jsonl', bad)


def test_append_writes_one_line_and_rows_reads_it_back(tmp_path):
    p = tmp_path / 'runs' / 'r' / 'ledger.jsonl'
    a = ledger.append(p, ledger.row('r', 'observe.colmap', 'colmap', actor='hitch', readings={'frames': 16}))
    b = ledger.append(p, ledger.row('r', 'model.owner', 'owner', actor='qwen4-local', gpu=True, status='failed',
                                    error='503 service is starting', attempt=1))
    assert [json.loads(l) for l in p.read_text().splitlines()] == [a, b]
    assert ledger.rows(p) == [a, b]
    assert ledger.needs_decision(p) is False
    ledger.append(p, ledger.row('r', 'model.owner', 'owner', actor='hitch', status='needs-decision', attempt=2,
                                error='the same class twice: 503'))
    assert ledger.needs_decision(p) is True
    assert [r['status'] for r in ledger.rows(p)] == ['ok', 'failed', 'needs-decision']


def test_rows_strict_refuses_a_row_without_an_actor_but_skips_broken_lines(tmp_path):
    p = tmp_path / 'ledger.jsonl'
    p.write_text(json.dumps({'step': 'old', 'value': 1}) + '\n' + '{not json\n'
                 + json.dumps({'step': 's', 'actor': 'hitch', 'status': 'ok'}) + '\n')
    assert [r['step'] for r in ledger.rows(p)] == ['old', 's']
    with pytest.raises(ledger.LedgerError):
        ledger.rows(p, strict=True)


def test_the_results_row_carries_actor_and_needs_decision(tmp_path):
    run = tmp_path / '2027-01-02-T3-room-osa'
    (run / 'output').mkdir(parents=True)
    (run / 'output' / 'report.json').write_text(json.dumps({'minutes': 12, 'history': []}))
    ledger.append(run / 'ledger.jsonl', ledger.row(run.name, 'observe.sam3', 'sam3', readings={'instances': 14, 'seconds': 63.0}))
    ledger.append(run / 'ledger.jsonl', ledger.row(run.name, 'observe.colmap', 'colmap', actor='hitch', readings={'frames': 16}))
    r = results.row(run, tier='T3', input='room', engine='osa', actor='osa')
    assert r['actor'] == 'osa' and r['needs_decision'] is False
    assert r['readings'] == {'instances': 14, 'seconds': 63.0, 'frames': 16}      # named readings, last wins
    with pytest.raises(ledger.LedgerError):
        results.row(run, tier='T3', input='room', engine='osa', actor='claude')
    ledger.append(run / 'ledger.jsonl', ledger.row(run.name, 'model.owner', 'owner', actor='qwen4-local',
                                                   status='needs-decision', error='the same class twice'))
    assert results.row(run, tier='T3', input='room', engine='osa')['needs_decision'] is True


def test_the_table_line_shows_the_actor_and_the_needs_decision_flag(tmp_path):
    run = tmp_path / 'run'
    (run / 'output').mkdir(parents=True)
    (run / 'output' / 'report.json').write_text(json.dumps({'minutes': 1, 'history': []}))
    ledger.append(run / 'ledger.jsonl', ledger.row('run', 'observe.sam3', 'sam3', readings={'instances': 14}))
    table = tmp_path / 'RESULTS.md'
    results.append_markdown(results.row(run, tier='T3', input='room', engine='osa', actor='osa'), table)
    text = table.read_text()
    assert text.startswith('| date | tier | input | engine | minutes | out tokens | readings | accepted | kept | '
                           'proxies left | findings | evidence | actor | needs decision |')
    line = text.splitlines()[1]
    assert line.endswith('| osa | false |') and 'instances=14' in line
    assert [c.strip() for c in line.split('|')[1:-1]][12:14] == ['osa', 'false']


def test_old_reading_rows_still_read_and_new_reading_rows_carry_the_actor(tmp_path):
    run = tmp_path / 'run'
    (run / 'output').mkdir(parents=True)
    (run / 'output' / 'report.json').write_text('{}')
    (run / 'ledger.jsonl').write_text(json.dumps({'step': 'camera', 'value': 0.54}) + '\n')
    assert results.row(run, tier='T0', input='v', engine='e')['readings'] == {'camera': 0.54}
    r = results.reading(run, 'sun', [215, 42], actor='hermes-agent')
    assert r['actor'] == 'hermes-agent' and r['readings'] == {'sun': [215, 42]}
    assert results.row(run, tier='T0', input='v', engine='e')['readings'] == {'camera': 0.54, 'sun': [215, 42]}


def test_the_output_folder_can_be_named(tmp_path):
    run = tmp_path / '2027-01-02-T2-osa-church-local'           # an evidence folder before the spec: osa/ not output/
    (run / 'osa').mkdir(parents=True)
    (run / 'osa' / 'report.json').write_text(json.dumps({'minutes': 3.5, 'history': []}))
    assert results.row(run, tier='T2', input='church', engine='osa', output='osa')['minutes'] == 3.5
    assert results.row(run, tier='T2', input='church', engine='osa')['minutes'] is None


def test_the_program_step_row_carries_its_actor(tmp_path):
    from hitch.smith import programs
    prog = tmp_path / 'p.py'
    prog.write_text('raise SystemExit(3)\n')
    (tmp_path / 'frames').mkdir()
    row = programs.step('trajectory', prog, footage=tmp_path / 'frames', out=tmp_path / 'o', timeout=5)
    ledger.validate(row)
    assert row['actor'] == 'qwen4-local' and row['status'] == 'failed'
