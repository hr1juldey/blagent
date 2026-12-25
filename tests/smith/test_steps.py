import json, pytest
from blagent.smith import steps
PHOTO = "/home/riju279/Downloads/stairwell_photo.jpg"
def test_card_cycle_with_fixed_camera(tmp_path):
    p = steps.Project.new(str(tmp_path), PHOTO)
    p.spec['camera'] = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35); p.save()
    c = steps.next_card(p); assert c['step'] == 'room' and len(c['text']) <= 2400
    with pytest.raises(ValueError):                                   # R1: a ceiling is never null by omission
        steps.answer(p, 'room', dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling=None))
    steps.answer(p, 'room', dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none',
                                 wall_material='concrete'))
    c = steps.next_card(p); assert c['step'] == 'inventory'
    steps.answer(p, 'inventory', dict(objects=[dict(id='stairs', kind='stairs', about=[545, 780])]))
    for _ in range(5):  # tiles() is a fixed 2x3 grid, so 5 more inventory parts follow; answer each empty
        c = steps.next_card(p); assert c['step'] == 'inventory'
        steps.answer(p, 'inventory', dict(objects=[]))
    c = steps.next_card(p); assert c['step'].startswith('locate:')
    with pytest.raises(ValueError):
        steps.answer(p, c['step'], dict(first_step_box=[600, 756, 482, 806], steps=11))  # left must be < right
    steps.answer(p, c['step'], dict(first_step_box=[482, 756, 612, 806], steps=11))
    assert json.load(open(p.path))['spec']['items'][0]['id'] == 'stairs'
