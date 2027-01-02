"""Mirage as the segmenter at OSA's seam (the owner: the solution already sits in the computer)."""
import numpy as np
import pytest
from pathlib import Path
from hitch.smith import segment_mirage as sm

FIXTURE = Path(__file__).parent / 'fixtures' / 'church_00000.png'


def _rle(mask, order):
    flat = (mask.T if order == 'col' else mask).ravel()
    counts, prev, run = [], 0, 0
    for v in flat:
        if v == prev:
            run += 1
        else:
            counts.append(run); run = 1; prev = v
    counts.append(run)
    return {'size': list(mask.shape), 'counts': counts}


def test_rle_decodes_both_orders_and_mask_order_finds_the_right_one():
    m = np.zeros((20, 30), np.uint8); m[5:12, 10:25] = 1          # a block; column-major runs differ from row-major
    for order in ('col', 'row'):
        assert (sm.rle_decode(_rle(m, order), order) == m).all()
    bbox1000 = [333, 250, 833, 600]                                # x0 y0 x1 y1 on the 0..1000 scale
    assert sm.mask_order(_rle(m, 'col'), bbox1000, m.shape) == 'col'
    assert sm.mask_order(_rle(m, 'row'), bbox1000, m.shape) == 'row'


def test_objects_are_matched_to_the_vocabulary_by_name():
    prompts = [{'text': 'arched window'}, {'text': 'wooden bench'}, {'text': 'ceiling fan'}]
    assert sm.match_prompt('arched window', prompts) == 0
    assert sm.match_prompt('wooden benches', prompts) == 1
    assert sm.match_prompt('chandelier', prompts) == -1


@pytest.mark.slow
def test_mirage_names_and_masks_the_church_frame_in_osas_format(tmp_path):
    pytest.importorskip('cactus')
    root = tmp_path / 'run'; (root / 'frames').mkdir(parents=True)
    (root / 'frames' / '00000.png').write_bytes(FIXTURE.read_bytes())
    cams = {'views': [{'name': '00000.png'}]}
    import json
    r = sm.mirage_segment(root, cams, [{'text': 'arched window'}, {'text': 'wooden bench'}])
    assert r['frames'] == 1 and r['instances'] >= 3 and r['order'] == 'col'
    inst = json.loads((root / 'instances.json').read_text())
    assert {i['family'] for i in inst} >= {'window'} or len(inst) >= 3
    assert any((root / 'masks').glob('*/*.png')), 'OSA reads masks/<id>/<frame>.png'
