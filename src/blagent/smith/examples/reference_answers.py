"""Hand-read answers for the stairwell photo (what a careful human would click). Exercises every step."""
import re, sys, json
from blagent.smith import steps
CAL = {"lines": [[612,806,546,710], [60,202,168,278]]}
ROOM = {"back_floor_row": 660, "left_wall": [75,800], "right_wall": [640,838], "ceiling": [60,703]}
I = lambda id, kind, **f: dict(id=id, kind=kind, **f)
ITEMS = [
 I('stairs','stairs',first_step_box=[482,756,612,806],steps=11),
 I('blue_drum','barrel',box=[314,482,425,677],label='ASTRA'),
 I('basin','bucket',box=[327,434,411,482],on='blue_drum'),
 I('table','table',box=[178,470,312,655]),
 I('tin_sheet','sheet',box=[178,473,312,566],on='table',waves=6),
 I('tray','slab',box=[212,461,318,474],on='table'),
 I('grey_bucket','bucket',box=[4,715,136,874]),
 I('pink_bin','bucket',box=[62,652,196,797]),
 I('pipe','rod',points=[[24,390],[92,720]],thick=27,on='grey_bucket'),
 I('white_bucket','bucket',box=[531,668,604,762],on='stairs'),
 I('broom','bristles',box=[542,540,592,685],on='white_bucket'),
 I('jerrycan','block',box=[511,580,558,648],on='stairs'),
 I('meter_box','block',box=[12,246,70,322],on='left_wall'),
 I('white_pipe','rod',points=[[30,136],[40,247]],thick=25,on='left_wall'),
 I('shelf','slab',box=[50,194,190,270],on='left_wall'),
 I('plastic_bag','lump',box=[50,110,158,196],on='shelf'),
 I('pink_scarf','cloth',top_left=[113,276],top_right=[149,292],bottom=520,on='left_wall'),
 I('orange_print','cloth',top_left=[148,291],top_right=[170,303],bottom=590,on='left_wall'),
 I('dark_cloth','cloth',top_left=[170,305],top_right=[210,322],bottom=497,on='left_wall'),
 I('red_sari','cloth',top_left=[232,163],top_right=[316,168],bottom=322,on='back_wall'),
 I('grey_towel','cloth',top_left=[300,172],top_right=[356,167],bottom=284,on='back_wall'),
 I('peach_cloth','cloth',top_left=[353,163],top_right=[385,161],bottom=287,on='back_wall'),
 I('orange_cloth','cloth',top_left=[287,343],top_right=[308,340],bottom=420,on='back_wall'),
 I('white_cloth','cloth',top_left=[306,338],top_right=[327,338],bottom=436,on='back_wall'),
 I('ledge','slab',box=[55,338,424,362],on='back_wall',nudge=-0.12),
 I('pillar','slab',box=[406,150,424,500],on='back_wall',nudge=-0.12),
 I('shoes','shoes',box=[184,652,350,727],count=7),
 I('window_shutter','rod',points=[[578,252],[520,350]],thick=14,on='right_wall'),
 I('upper_door','panel',box=[424,135,484,315],on='back_wall'),
 I('bulb','bulb',box=[383,60,402,95],on='back_wall',nudge=-1.3),
 I('rope','rod',points=[[512,0],[392,196]],thick=4,on='back_wall',nudge=0),
]
MATS = {'ledge':'plaster','pillar':'plaster','broom':'wood','red_sari':'fabric_print','orange_print':'fabric_print'}


def card_answer(step, text):
    """the expert's reply to ONE card: the same clicks as the __main__ driver below, read by models.Expert (the
    no model exam) and by tests/smith/expert_cli.sh (the cli: path), so every backend proves the same chain.
    The inventory card names its tile ('Part n of 6'); a fix card gets the expert's own fields again (there is no
    second reading of the photo), so the item keeps its place and the repair rounds run their course.
    A benchmark card (F4) is answered by its expected reply: benchmark.answer() keys it by its TASK / REQUEST lines."""
    from blagent.smith import benchmark
    keyed = benchmark.answer(step, text)
    if keyed is not None:
        return keyed
    if step == 'calibrate':
        return dict(CAL)
    if step == 'room':
        return dict(ROOM, back_wall_material='wallpaper')
    if step == 'inventory':
        part = int(re.search(r'Part (\d+) of', text).group(1)) - 1
        return {'objects': [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                                 i.get('top_left') or i['points'][0])[:2]) for i in ITEMS[part::6]]}
    if step.startswith('locate:'):
        it = next((i for i in ITEMS if i['id'] == step[7:]), None)
        if it is None:                     # R4b: a bare next() raised StopIteration, whose str is '' (a silent rejection)
            raise ValueError(f'the expert has no item {step[7:]!r}: the inventory reply named an item the clicks do not hold')
        a = {k: v for k, v in it.items() if k not in ('id', 'kind')}
        if it['id'] in MATS:
            a['material'] = MATS[it['id']]          # the driver sets it on the stored item; a reply may carry it
        return a
    if step == 'fix':
        fid = json.loads(re.search(r'Item (\{.*?\}) is wrong', text).group(1))['id']
        return card_answer('locate:' + fid, text)
    raise ValueError(f'the expert has no answer for a {step!r} card')


if __name__ == '__main__':
    p = steps.Project.new(sys.argv[1], sys.argv[2])
    steps.answer(p, 'calibrate', CAL); steps.answer(p, 'room', dict(ROOM))
    p.spec['room']['back_wall_material'] = 'wallpaper'
    for t in range(6):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ITEMS[t::6]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ITEMS:
        a = {k: v for k, v in i.items() if k not in ('id', 'kind')}
        steps.answer(p, 'locate:' + i['id'], a)
        if i['id'] in MATS:
            p.spec['items'][-1]['material'] = MATS[i['id']]
    p.save()
