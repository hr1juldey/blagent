"""the exam's ground truth and its pins, in one place (owner, 26 Dec 2026: "why can't these be config driven?").

- exam_project(): the Expert's exam project, built from the clicks in examples.reference_answers (the room card,
  the inventory tiles, every locate card). The five exam tests used to rebuild it by hand with the wall material and
  the item counts typed in, so every correction broke them one by one.
- pin(): a measured number of the exam build. The numbers live in pins_exam.json, never inside an assertion:
  SMITH_RECORD_PINS=1 pytest ...  records what a run measures into the file (re-pinning is a recorded run, reviewed
  in the diff); without it a test demands the recorded value and says both values when they differ.
  Acceptance bars (a count that must stay under a limit, a rule that must hold) stay plain asserts.
"""
import copy
import json
import os
import pathlib

import pytest

from blagent.smith import steps
from blagent.smith.examples import reference_answers as ra

PHOTO = '/home/riju279/Downloads/stairwell_photo.jpg'
CAM = dict(w=675, h=899, f=850.0, vx=325.0, vy=390.0, height=1.35)      # the exam's fixed camera (--calib)
WALL = 'plaster'                                                        # owner 26 Dec 2026: painted plaster, no wallpaper
PINS_FILE = pathlib.Path(__file__).with_name('pins_exam.json')
RECORD = os.environ.get('SMITH_RECORD_PINS') == '1'
PINS = json.loads(PINS_FILE.read_text()) if PINS_FILE.exists() else {}


def _plain(v, nd=4):
    """json-able and stable: tuples -> lists, floats rounded, sets sorted"""
    if isinstance(v, (set, frozenset)):
        return sorted(_plain(x, nd) for x in v)
    if isinstance(v, (list, tuple)):
        return [_plain(x, nd) for x in v]
    if isinstance(v, dict):
        return {str(k): _plain(x, nd) for k, x in v.items()}
    if isinstance(v, bool) or v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, float):
        return round(v, nd)
    return str(v)


def pin(key, measured):
    """record (SMITH_RECORD_PINS=1) or demand one measured value of the exam build"""
    m = _plain(measured)
    if RECORD:
        PINS[key] = m
        PINS_FILE.write_text(json.dumps(PINS, indent=1, sort_keys=True) + '\n')
        return measured
    assert key in PINS, f'{key}: no recorded value; run with SMITH_RECORD_PINS=1'
    assert PINS[key] == m, f'{key}: recorded {json.dumps(PINS[key])[:400]}\n           measured {json.dumps(m)[:400]}'
    return measured


def pin_close(key, measured, tol):
    """the same for one number that may move within a tolerance"""
    if RECORD:
        return pin(key, round(float(measured), 4))
    assert key in PINS, f'{key}: no recorded value; run with SMITH_RECORD_PINS=1'
    assert abs(PINS[key] - measured) <= tol, f'{key}: recorded {PINS[key]}, measured {measured} (tolerance {tol})'
    return measured


def exam_project(tmp_path, calib=None, wall=WALL, photo=PHOTO):
    """the Expert's exam project. calib: the calibrate card's reply (the camera comes from it); else the fixed CAM"""
    p = steps.Project.new(str(tmp_path / 'exam'), photo)
    if calib is not None:
        steps.answer(p, 'calibrate', dict(calib))
    else:
        p.spec['camera'] = dict(CAM)
    p.save()
    steps.answer(p, 'room', dict(ra.ROOM, back_wall_material=wall))
    for part in range(len(ra.TILES)):
        objs = [dict(id=i['id'], kind=i['kind'], about=(i.get('box') or i.get('first_step_box') or
                 i.get('top_left') or i['points'][0])[:2]) for i in ra.TILES[part]]
        steps.answer(p, 'inventory', {'objects': objs})
    for i in ra.ITEMS:
        steps.answer(p, 'locate:' + i['id'], {k: v for k, v in i.items() if k not in ('id', 'kind')})
        if i['id'] in ra.MATS:
            p.spec['items'][-1]['material'] = ra.MATS[i['id']]
    return p


def exam_spec(tmp_path, calib=None, wall=WALL):
    return copy.deepcopy(exam_project(tmp_path, calib=calib, wall=wall).spec)


SCORED = [i['id'] for i in ra.ITEMS if 'box' in i or 'top_left' in i or 'first_step_box' in i]   # items with a box to score


@pytest.fixture
def exam(tmp_path):
    return exam_project(tmp_path)


@pytest.fixture
def exam_spec_fixture(tmp_path):
    return exam_spec(tmp_path)
