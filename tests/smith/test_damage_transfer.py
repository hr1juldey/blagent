"""D6: the two tests beyond reproduction. variation: a third seed gives another layout and passes the gates; transfer: an
unseen flight (7 steps, a taller riser box, so another rise) builds through parts.stairs, fall_stats takes its spec, and
its gates pass. A red transfer test stays red with its numbers in PITFALLS ('D6 transfer:'); nothing is tuned by eye."""
from blagent.smith.damage import fall_stats, gates

STAIRS7 = dict(camera=dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35),
               room=dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none'),
               items=[dict(id='stairs7', kind='stairs', first_step_box=[482, 740, 612, 806], steps=7, on='floor')])   # 66 px riser, not 50


def test_variation():
    s3 = fall_stats(seed=3)
    assert s3['centroids'] != fall_stats(seed=1)['centroids']     # another seed, another layout
    assert gates(s3) == []


def test_transfer():
    s7 = fall_stats(seed=1, spec=STAIRS7)
    for key, val in s7.items(): print(f'{key} {val}')
    print('gates', gates(s7) or 'pass')
    assert gates(s7) == []
