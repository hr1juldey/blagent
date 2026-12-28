"""The validation loop on the harness's OWN templates: whatever stands in a window's hole is found and removed."""
import json
import subprocess
import sys

import pytest

pytest.importorskip('bpy')
from blagent.smith import validate  # noqa: E402

SCENE = '''
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.data.scenes.new('Room')
'''
BUILD = '''
def box(name, lo, hi, **props):
    (a, b, c), (d, e, f) = lo, hi
    me = bpy.data.meshes.new(name)
    me.from_pydata([(a, b, c), (d, b, c), (d, e, c), (a, e, c), (a, b, f), (d, b, f), (d, e, f), (a, e, f)], [],
                   [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    for k, v in props.items(): ob[k] = v
    return ob
box('wall', (0, 0, 0), (6, 0.2, 3))                                                     # a solid block, never cut
apply_constructions([
    dict(id='w1', asset='window', on='wall/f2', origin=[2, 0, 1.5], axes=[Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, -1))],
         inputs=dict(W=1.0, H=1.1, t=0.2, Frame=0.08, Mullions=1, PaneT=0.02), color='#15110c'),
    dict(id='boards', asset='plank', on='wall/f2', origin=[3, -0.002, 1.5], axes=[Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))],
         inputs=dict(L=6.0, W=3.0), color='#a89a82')])
box('rail', (0, -0.09, 1.45), (6, -0.03, 1.55))                                          # a beam straight across the window
box('clear', (4.5, -0.09, 0.2), (5.5, -0.03, 0.4))                                       # nowhere near: must stay whole
'''


def blender(code):
    """its own process: these scenes reset Blender, and other tests share one bpy"""
    boot = 'import sys\nfrom blagent.smith.room import lane\nprint(lane.LocalLane().run(sys.stdin.read()))'
    r = subprocess.run([sys.executable, '-c', boot], input=code, capture_output=True, text=True, timeout=200,
                       env=dict(__import__('os').environ, PYTHONPATH=str(validate.ROOM.parents[2])))
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def run(call):
    templates = (validate.ROOM / 'templates_snippet.py').read_text()
    return blender(SCENE + templates + '\n' + BUILD + validate.code(call))


def test_everything_in_the_hole_is_found_then_removed_and_nothing_else():
    res = run("validate('Room', fix=False)")
    assert not res['ok'] and {r['by'] for r in res['left']} == {'wall', 'P_boards', 'rail'}
    res = run("validate('Room', fix=True)")
    assert res['ok'] and res['carved'] == ['P_boards', 'rail', 'wall'], res


def test_running_it_again_changes_nothing_and_the_hole_follows_a_moved_window():
    again = ("[validate('Room', True), len(bpy.data.objects), validate('Room', True), len(bpy.data.objects), "
             "setattr(bpy.data.objects['P_w1'].location, 'x', 4.0), validate('Room', True)]")
    first, n1, second, n2, _, moved = run(again)
    assert first['ok'] and second['ok'] and n1 == n2 and moved['ok'], (first, second, moved)
    assert moved['carved'] == ['P_boards', 'rail', 'wall']


def test_a_hidden_helper_and_a_clean_cut_are_not_faults():
    res = run("[bpy.data.objects[n].__setitem__('kind', 'data') for n in ('wall', 'P_boards', 'rail')] and validate('Room')")
    assert res['ok'] and res['openings'] == 1


def test_the_walls_shell_cuts_the_claimed_size_even_when_the_asset_is_not_evaluated():
    """the Room scene is not the active one here, so the window asset has an empty bounding box while the cutters are made"""
    call = """
claim = dict(id='w9', asset='window', on='hall/f2', at=dict(u=0.3, v=0.55), size=dict(w=1.0, h=1.1))
box('hall', (0, 10, 0), (7, 15, 3.2))
apply_constructions([dict(id='w9', asset='window', on='hall/f2', origin=[2.1, 10, 1.76], axes=[Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))],
                          inputs=dict(W=1.0, H=1.1, t=0.2, Frame=0.08, Mullions=1, PaneT=0.02), color='#15110c')])
apply_shells([dict(on='hall/f2', asset='walls', inputs=dict(Cx=3.5, Cy=12.5, Cz=1.6, L=7, D=5, H=3.2))], [claim])
"""
    code = SCENE + (validate.ROOM / 'templates_snippet.py').read_text() + '\n' + BUILD + call + validate.code("validate('Room')")
    res = blender(code)
    assert not [r for r in res['left'] if r['void'] == 'P_w9'], res['left']
