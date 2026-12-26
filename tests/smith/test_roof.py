"""The roof family (owner, 27 Dec 2026: the blockout's visible gap was a flat slab where the roof is): two slopes
meeting at a ridge along the width, the eave at the support's top, a ridge beam on top. Red first, on the analytic
boxes (no Blender)."""
import pytest
from blagent.smith import gates
from tests.smith.test_geometry_general import build_boxes_of, cam, CAM


def test_a_roof_is_two_slopes_meeting_at_a_ridge_on_its_wall():
    c = cam()
    spec = dict(camera=CAM, room=dict(back_floor_row=600, ceiling='none'), items=[
        dict(id='wall', kind='block', box=[200, 300, 420, 560], on='floor'),
        dict(id='roof', kind='roof', box=[190, 250, 430, 300], on='wall', depth=3.0)])
    spec, rows, bx = build_boxes_of(c, spec, dict(back=4.25, left_wall=-1.3, right_wall=1.3))
    assert 'roof' in bx, rows
    near, far, ridge = bx['roof']
    u = gates.union(bx['roof'])
    wall_top = gates.union(bx['wall'])[5]
    assert abs(u[2] - wall_top) < 0.03, (u, wall_top)                  # the slab's lowest corner sits exactly on the wall's top
    assert abs((u[5] - u[2]) - c.size(50, c.floor_depth(560)) - 0.12) < 0.25, u   # the pointed height at the wall's depth, plus the beam and the lift
    assert abs((u[4] - u[1]) - 3.0) < 0.2, u                          # the given depth, front eave to back eave
    assert near[4] <= far[1] + 0.25 and near[1] < far[1], (near, far)  # the near slope on the near half, the far on the far (their bounds meet at the ridge)
    assert ridge[2] > u[5] - 0.2 and abs((ridge[1] + ridge[4]) / 2 - (u[1] + u[4]) / 2) < 0.05   # the beam at the top, mid-depth
