"""Input-validation general tests: inventory `about` points must lie inside the photo, and crops never have 0 size."""
import pytest
from PIL import Image

from blagent.smith import steps


def _proj(tmp_path):
    photo = tmp_path / 'synthetic.png'
    Image.new('RGB', (200, 120), (120, 130, 140)).save(photo)
    return steps.Project.new(str(tmp_path / 'proj'), str(photo))


def test_inventory_rejects_about_outside_photo(tmp_path):
    p = _proj(tmp_path)
    with pytest.raises(ValueError, match='outside'):
        steps.answer(p, 'inventory', {'objects': [{'id': 'ghost_drum', 'kind': 'barrel', 'about': [245, 50]}]})
    with pytest.raises(ValueError, match='outside'):
        steps.answer(p, 'inventory', {'objects': [{'id': 'negative_box', 'kind': 'block', 'about': [50, -4]}]})
    # valid point inside photo still accepted
    steps.answer(p, 'inventory', {'objects': [{'id': 'real_drum', 'kind': 'barrel', 'about': [80, 60]}]})
    assert [t['id'] for t in p.d['todo']] == ['real_drum']


def test_crop_and_locate_card_never_zero_size_outside_bounds(tmp_path):
    p = _proj(tmp_path)
    # crop box entirely beyond right edge must still produce a valid image, never 0 width/height
    out = steps.crop(p, [500, 20, 600, 80], 'outside_right')
    with Image.open(out) as im:
        assert im.size[0] > 0 and im.size[1] > 0
    out2 = steps.crop(p, [-100, 300, -50, 400], 'outside_left')
    with Image.open(out2) as im:
        assert im.size[0] > 0 and im.size[1] > 0
    # even a legacy saved todo item with an out-of-frame `about` must not crash locate_card
    t = dict(id='legacy_item', kind='rod', about=[250, 130])
    c = steps.locate_card(p, t)
    with Image.open(c['image']) as im:
        assert im.size[0] > 0 and im.size[1] > 0
