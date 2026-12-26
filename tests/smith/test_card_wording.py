"""The cards say both layers of a covered wall (owner, 26 Dec 2026, on the audit's "wallpaper": the room has no
wallpaper; it is plaster with two torn pieces of a sari hanging over the alcove): the wall's own material, and
that whatever covers it is an object. A model told only "name the wall surface" reads the print as wallpaper."""
import pytest

from blagent.smith import steps

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'


def test_the_room_and_inventory_cards_say_the_wall_beneath_what_hangs_on_it(tmp_path):
    p = steps.Project.new(str(tmp_path), PHOTO)
    p.spec['camera'] = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)
    p.save()
    room = steps.with_notes(p, steps.next_card(p))
    assert room['step'] == 'room' and len(room['text']) <= 2400
    assert 'under anything hanging on them' in room['text'] and 'is an object' in room['text']
    assert 'never the wall' in steps.HINTS['room'] and steps.HINTS['room'].index('under anything') < steps.HINTS['room'].index('plaster')
    steps.answer(p, 'room', dict(back_floor_row=660, left_wall=[75, 800], right_wall=[640, 838], ceiling='none',
                                 back_wall_material='plaster'))
    inv = steps.with_notes(p, steps.next_card(p))
    assert inv['step'] == 'inventory' and 'covering a wall is an item' in steps.HINTS['inventory']
