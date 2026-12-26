"""Hand-read answers for the stairwell photo (what a careful human would click). Exercises every step."""
import re, sys, json
from blagent.smith import steps
CAL = {"lines": [[612,806,546,710], [60,202,168,278]]}
# R5, the outside review's measured corrections (26 Dec): the floor runs on under the table to row 625 (4.88 m: the back
# face under the ledge; row 660 was open floor among the shoes) and the back-left corner is column 155 (the shelf's right
# end and the hanging fabric's left edge both fall there), so the left wall is -0.98 m at that depth; the wall behind the
# sari stays assumed, f (850) is assumed (nothing in the photo fixes it). The provenance rides in the room card.
ROOM = {"back_floor_row": 625, "left_wall": [155,625], "right_wall": [640,838], "ceiling": [60,703],
        "back_floor_row_state": "measured", "corner": [155, "human"], "f_state": "assumed"}
I = lambda id, kind, **f: dict(id=id, kind=kind, **f)
ITEMS = [
 # owner 26 Dec 2026 19:00, the layers far to near: "the alcove, the lintel, two pieces of cloth covering the alcove
 # top part and bottom part, then a catenary rope hanging the sari and the other women's clothes, then the blue
 # drum, the table and the rest". The line itself is hidden behind the garment tops; the photo shows two heights:
 # tops at row 163 (sari, towel, peach cloth) and tops at row 340 in front of the lintel (orange, white). Each line is
 # declared 10 cm in front of the wall (nudge -0.10: nudge adds to depth, as the builders do); a cloth with
 # on=<the line> hangs 3 cm in front of it.
 # The two lines are declared FIRST: an item's anchor must be known when its tile is answered (the tiles interleave).
 I('clothesline_high','rod',points=[[228,164],[398,160]],thick=3,on='back_wall',nudge=-0.10),
 I('clothesline_low','rod',points=[[285,341],[352,338]],thick=3,on='back_wall',nudge=-0.10),
 I('stairs','stairs',first_step_box=[482,756,612,806],steps=11,rise=0.178),   # the nosings cross the horizon between 7 and 8: 0.178 m (measured, R5)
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
 I('red_sari','cloth',top_left=[232,163],top_right=[316,168],bottom=322,on='clothesline_high'),
 I('grey_towel','cloth',top_left=[300,172],top_right=[356,167],bottom=284,on='clothesline_high'),
 I('peach_cloth','cloth',top_left=[353,163],top_right=[385,161],bottom=287,on='clothesline_high'),
 I('orange_cloth','cloth',top_left=[287,343],top_right=[308,340],bottom=420,on='clothesline_low'),
 I('white_cloth','cloth',top_left=[306,338],top_right=[327,338],bottom=436,on='clothesline_low'),
 # owner 26 Dec 2026 18:52, on the audit's "wallpaper": "the room does not have a wallpaper at all: that is a cloth to
 # cover the alcove, 2 pieces of a torn saree". The brown print with red motifs across the back wall is one piece
 # hanging from up high down to the teal lintel; the same print inside the opening below the lintel is the other.
 I('alcove_sari_top','cloth',top_left=[197,150],top_right=[410,150],bottom=333,on='back_wall'),
 I('alcove_sari_low','cloth',top_left=[315,357],top_right=[372,357],bottom=383,on='back_wall'),
 I('ledge','slab',box=[55,338,424,362],on='back_wall',nudge=-0.12),
 I('pillar','slab',box=[406,150,424,500],on='back_wall',nudge=-0.12),
 I('shoes','shoes',box=[184,652,350,727],count=7),
 I('window_shutter','rod',points=[[578,252],[520,350]],thick=14,on='right_wall'),
 I('upper_door','panel',box=[424,135,484,315],on='back_wall'),
 I('bulb','bulb',box=[383,60,402,95],on='back_wall',nudge=-1.3),
 I('rope','rod',points=[[512,0],[392,196]],thick=4,on='back_wall',nudge=0),
 # owner 26 Dec 2026, fault 3: "there are two doors: one door's panel is shown, another 10 percent is shown. You did
 # not model that." Read on a 8x/12x gridded crop of cols 415..500, rows 150..320 and the pixel columns: the closed
 # leaf is upper_door's face (cols 433..475, two panels, a slot at rows 242..245), its jambs 428..430 and 478..480
 # (tan), the head at row 161 under the lintel. The SECOND leaf stands open into the room and shows as a dark wood
 # strip at cols 423..427 between the teal post (ends 422) and the left jamb, its mouldings at the closed leaf's
 # heights (rows 235..241 and 300..312), its bottom at the same floor row 313: 5 of 43 px, the owner's 10 percent.
 # PROBABLE the second leaf of a double door; a fixed architrave with matching mouldings cannot be ruled out at this
 # resolution. Its top is hidden behind the navy garment (rows 160..234) and is taken level with the closed leaf.
 # 26 Dec 21:55, MEASURED CONFLICT, open: the leaf opened 80 degrees into the room (32 cm deep, hinged at the left jamb,
 # the way a 5 px edge-on strip implies) runs into the peach cloth hanging 10 cm off the wall: upper_door_2 PENETRATES
 # peach_cloth 17 mm and the peach cloth goes NO_FIT (the exam bar, 3 rows over). One of the two readings is wrong:
 # the leaf opens less or the other way, or the cloths hang further into the room. Until the owner rules, it stays closed.
 I('upper_door_2','panel',box=[423,161,428,313],on='back_wall',frame=False),   # the main door's frame stands beside it; its own would be wider than the leaf
 # owner 26 Dec 2026, fault 6: "the plates and other assets on the table with corrugated sheet beside the blue drum
 # are not there, they are missing." Read on a 8x gridded crop of cols 200..330, rows 410..490 and the pixel columns:
 # the table top is the dark surface at rows 446..462 behind the tray's pink rim (rows 462..474); the teal above it
 # (rows 421..447) is the alcove's back under a pale shelf board (rows 410..421), not the table. The dark green band
 # at rows 456..463 (cols 233..312) is the tray's inside or the table top catching light: not an item of its own.
 # A plate or cup is round and shallow: the closest existing kind is bucket (an open round container built from the
 # pointed box's own proportions; slab is a 30 cm deep board); what cannot be told to be a vessel is a lump.
 I('white_cup','bucket',box=[208,445,218,459],on='table'),      # a white tapered cup or small pot, back left of the table top: PROBABLE; its left side may hide behind the dark cloth
 I('black_pot','lump',box=[212,437,240,459],on='table'),        # two black rounded tops (row 437, cols 213..221 and 229..237) merging into one dark mass: black pots or a crumpled black cloth: UNSURE
 I('brown_plate','bucket',box=[238,447,271,460],on='table'),    # a round brown plate or lid, lit tan on its right (cols 254..270): PROBABLE; the pale edge in front of it may be a second plate under it, not resolved
 I('grey_pot','lump',box=[270,447,300,460],on='table'),         # a dark grey mottled rounded mass right of the plate: an aluminium pot or a folded grey cloth: UNSURE
 I('steel_tumbler','bucket',box=[279,460,289,474],on='table'),  # a stainless steel tumbler standing in front of the tray's pink rim (it hides the rim at cols 280..288): SURE
]
MATS = {'ledge':'plaster','pillar':'plaster','broom':'wood','red_sari':'fabric_print','orange_print':'fabric_print',
        'alcove_sari_top':'fabric_print','alcove_sari_low':'fabric_print','steel_tumbler':'metal'}
ITEMS_BY = {i['id']: i for i in ITEMS}


def _tiles(k=6):
    """the inventory tiles. An item's tile is never before its anchor's: round robin by list position, moved up to
    the anchor's tile when needed (26 Dec 2026: two clotheslines at the head of the list shifted every tile and
    'table' stopped being a known anchor). Within a tile the list order holds: the anchor comes first."""
    out, tile = [[] for _ in range(k)], {}
    for i, it in enumerate(ITEMS):
        t, on = i % k, it.get('on')
        if on in ITEMS_BY and tile.get(on, 0) > t:
            t = tile[on]
        tile[it['id']] = t
        out[t].append(it)
    return out


TILES = _tiles()
# R5: the expert's ledge and pillar are MASONRY of the alcove's frame (a slab cast into the jambs, a post in the right
# jamb), declared as room features with the expert's boxes, cast in flush (features.PROUD). The blind exam's ROOM reply
# carries them; ITEMS still lists both (the inventory names what
# is visible, the locate cards give the boxes) and derive() links each feature to its item. ra.ROOM itself stays the bare
# clicks the tests build their specs from, so the detector's proposals (features.masonry) are exercised there.
MASONRY = {'ledge': dict(type='ledge', wall='back_wall', box=[55,338,424,362]),
           'pillar': dict(type='post', wall='back_wall', box=[406,150,424,500])}
# The BEAM the owner named ("the beam that is integrated inside the right/left side wall is missing") is NOT declared:
# he has not said which band it is. The two candidates on the right wall stay commented out until he does (the rows
# are the owner's candidates as given; the columns were not read and stay open):
#   'beam_right_low':  dict(type='beam', wall='right_wall', box=[<col0>, 325, <col1>, 370]),
#   'beam_right_high': dict(type='beam', wall='right_wall', box=[<col0>, 150, <col1>, 170]),
# the expert's second reading when a card shows an anchor is wrong: the dark cloth hangs in front of the back wall's
# left part (the alcove's left jamb), not on the left wall 1.5 m behind it
ANCHORS = {'dark_cloth': dict(on='back_wall')}
# the window on the right wall is a WINDOW of the shell (a closed shutter: a leaf with its frame on the wall's face),
# declared with the shutter rod's declared box; the blind exam's ROOM reply carries it beside the masonry (R5)
WINDOW = dict(type='window', wall='right_wall', box=[513, 245, 585, 357])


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
        # the back wall is PAINTED PLASTER (owner 26 Dec 2026: no wallpaper; the print is two torn sari pieces, items)
        return dict(ROOM, back_wall_material='plaster', features=[dict(f) for f in list(MASONRY.values()) + [WINDOW]])   # R5
    if step == 'inventory':
        part = int(re.search(r'Part (\d+) of', text).group(1)) - 1
        return {'objects': [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                                 i.get('top_left') or i['points'][0])[:2]) for i in TILES[part]]}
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
    # R5, the recovery's fix cards (recover.py): one per failure class, each answered from the expert's own reading
    if step.startswith('fix:masonry:'):
        return dict(MASONRY[step.split(':')[2]])
    if step.startswith('fix:anchor:'):
        return dict(ANCHORS[step.split(':')[2]])
    if step.startswith('fix:NO_SUPPORT:'):
        fid = step.split(':')[2]
        row = int(re.search(r'support row (\d+)', text).group(1))     # the harness measured the edge: the bottom goes there
        return {k: v for k, v in dict(ITEMS_BY[fid], box=list(ITEMS_BY[fid]['box'][:3]) + [row]).items() if k not in ('id', 'kind')}
    if step.startswith('fix:shim:'):
        return dict(keep=True)                 # the photo shows the drum on a brick, touching the post: no second reading
    if step == 'fix:attached':
        return dict(attached=json.loads(re.search(r'\(pairs (\[\[.*?\]\])\)', text).group(1)))
    if step.startswith('fix:room:'):
        name = step.split(':')[2]
        return {name: list(ROOM[name])} if name in ROOM else dict(none=True)
    raise ValueError(f'the expert has no answer for a {step!r} card')


if __name__ == '__main__':
    p = steps.Project.new(sys.argv[1], sys.argv[2])
    steps.answer(p, 'calibrate', CAL); steps.answer(p, 'room', dict(ROOM))
    p.spec['room']['back_wall_material'] = 'plaster'          # owner 26 Dec 2026: the wall is painted plaster, no wallpaper
    for part in range(len(TILES)):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in TILES[part]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ITEMS:
        a = {k: v for k, v in i.items() if k not in ('id', 'kind')}
        steps.answer(p, 'locate:' + i['id'], a)
        if i['id'] in MATS:
            p.spec['items'][-1]['material'] = MATS[i['id']]
    p.save()
