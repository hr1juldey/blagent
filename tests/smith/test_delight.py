"""R7 first rule (owner, 26 Dec 2026: when does the sari come off the wall?): a SHELL object's colour (a wall, the
floor, the ceiling) is read off the photo's pixels OUTSIDE every item's declared box dilated 6 px, so a hanging
cloth's print never enters the wall it hangs on. build.delight is pure numpy: no Blender here."""
import numpy as np
import pytest
from PIL import Image

from blagent.smith import build


def _lin_srgb(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


@pytest.fixture
def pair(tmp_path):
    """a 48 x 48 photo: a grey wall with a red printed cloth in its middle; the ID pass labels the cloth's pixels
    'back_wall' too (the built cloth does not cover them); a flat clay render at linear 0.5"""
    photo = np.full((48, 48, 3), 0.6, np.float32)
    photo[16:32, 16:32] = (0.8, 0.2, 0.2)
    clay = np.full((48, 48, 3), 0.735, np.float32)            # 0.5 linear
    for name, arr in (('photo.png', photo), ('clay.png', clay)):
        Image.fromarray((arr * 255).astype(np.uint8)).save(tmp_path / name)
    grid = np.zeros((48, 48), np.int32)                      # every pixel reads 'back_wall'
    exclude = np.zeros((48, 48), bool)
    exclude[16:32, 16:32] = True
    return tmp_path, grid, exclude


def test_a_wall_takes_its_colour_from_outside_the_items_boxes(pair):
    root, grid, exclude = pair
    polluted = build.delight(root / 'photo.png', root / 'clay.png', ['back_wall'], grid, step=1)
    a, b = polluted['back_wall']
    assert max(abs(x - y) for x, y in zip(a[:3], b[:3])) > 0.1, 'the cloth print splits the wall into two tones'
    clean = build.delight(root / 'photo.png', root / 'clay.png', ['back_wall'], grid, step=1, exclude=exclude)
    a, b = clean['back_wall']
    assert max(abs(x - y) for x, y in zip(a[:3], b[:3])) < 0.02, (a, b)
    assert a[0] == pytest.approx(float(_lin_srgb(0.6)) / 0.5 * 0.5, abs=0.01), a     # albedo = 0.5 x photo / clay


def test_the_exclude_never_touches_an_items_own_colour_and_is_dilated_from_its_box(pair):
    root, grid, exclude = pair
    grid[16:32, 16:32] = 1                                      # the cloth is seen as itself here
    out = build.delight(root / 'photo.png', root / 'clay.png', ['back_wall', 'sari'], grid, step=1,
                        exclude=exclude, items={'sari'})
    assert out['sari'][0][0] > out['sari'][0][1] + 0.2, 'the cloth keeps its own print'
    m = build.item_mask(dict(items=[dict(id='sari', kind='cloth', top_left=[18, 18], top_right=[30, 18], bottom=30)]), (48, 48))
    ys, xs = np.nonzero(m)
    assert m[12, 12] and m[36, 36] and not m[5, 5] and not m[40, 40]      # the box 18..30 grown by 6 px
    assert not m[12, 40]
