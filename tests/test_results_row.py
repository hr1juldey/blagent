"""A results row is generated from a run folder (OSA's report.json plus our ledger.jsonl), never typed by hand."""
import json
from hitch.smith import results


def test_row_from_run_folder(tmp_path):
    run = tmp_path / 'run'
    (run / 'output').mkdir(parents=True)
    (run / 'output' / 'report.json').write_text(json.dumps({
        'minutes': 9.1,
        'usage': {'owner': {'calls': 3, 'input_tokens': 9000, 'output_tokens': 1200},
                  'author': {'calls': 4, 'input_tokens': 4000, 'output_tokens': 800}},
        'history': [{'accepted': True}, {'accepted': False}],
        'proxies_left': ['far_wall'],
        'findings': {'support': [], 'interpenetration': [{'x': 1}]},
    }))
    (run / 'ledger.jsonl').write_text(json.dumps({'step': 'camera', 'value': 0.54}) + '\n'
                                      + json.dumps({'step': 'sun', 'value': [10, 4]}) + '\n')
    row = results.row(run, tier='T0', input='village', engine='osa-replay')
    assert row['minutes'] == 9.1
    assert row['output_tokens'] == 2000 and row['calls'] == 7
    assert row['accepted'] == 1 and row['kept'] == 1
    assert row['proxies_left'] == ['far_wall']
    assert row['findings_total'] == 1
    assert row['readings'] == {'camera': 0.54, 'sun': [10, 4]}
    assert row['evidence'] == str(run)


def test_row_survives_a_missing_ledger_and_markdown_appends_once(tmp_path):
    run = tmp_path / 'run'
    (run / 'output').mkdir(parents=True)
    (run / 'output' / 'report.json').write_text(json.dumps({'minutes': 1, 'history': []}))
    row = results.row(run, tier='T0', input='village', engine='osa-replay')
    assert row['readings'] == {} and row['accepted'] == 0 and row['output_tokens'] == 0
    table = tmp_path / 'RESULTS.md'
    results.append_markdown(row, table)
    results.append_markdown(row, table)
    text = table.read_text()
    assert text.count('| 2027') == 2 and text.startswith('| date |')
