"""Contract test for every part (run after adding one). No model, no render."""
from blagent.smith import build, parts

CAM = dict(w=800, h=800, f=900, vx=400, vy=360, height=1.4)
SAMPLE = {'box': [330, 480, 470, 660], 'top_left': [300, 250], 'top_right': [420, 250], 'bottom': 440,
          'points': [[200, 300], [320, 600]], 'thick': 20, 'first_step_box': [440, 640, 600, 700], 'steps': 5}


def check():
    bad = 0
    for name, p in parts.PARTS.items():
        it = dict({k: SAMPLE[k] for k in p['needs']}, id='probe', kind=name)
        if name == 'shoes':
            it.update(box=[280, 590, 520, 660], count=4)
        spec = dict(camera=CAM, room=dict(back_floor_row=560, left_wall=[60, 700], right_wall=[740, 700]),
                    items=[it])
        cam, _, errors = build.build(spec)
        msg = errors.get('probe')
        if not msg:
            got, want = build.projected_box(cam, 'probe'), build.declared_box(it)
            if got is None:
                msg = 'made no geometry'
            elif want and build.iou(want, got) < 0.4:
                msg = f'overlap {build.iou(want, got):.2f}: drawn {[round(x) for x in got]} for {want}'
        bad += bool(msg)
        print(f'{name:10s}', 'FAIL ' + msg if msg else 'ok')
    return int(bool(bad))
