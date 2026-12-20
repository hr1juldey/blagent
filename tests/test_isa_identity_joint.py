"""IDENTITY + LAYOUT TEST for the flange joint (20 Dec 2026).

Every `jo` is a pin through a bore at input 0: the joint transform T(o) R(axis, 0) T(-o) composed with the
compiler's own Frame math must be the IDENTITY, and the child's static pencil box carried through it must
equal its static box within 0.01 mm (the 20 Dec defect: the verb was identity but the FRAMES displaced the
gasket to (0,0,20) and flange B to (0,22,0)). The layout: gasket x 20..22 (centre (21,0,0)), flange_a
x 0..20, flange_b x 22..42 with the facing B raised faces at the gasket side (flange_a to x 20, flange_b
from x 22). The PRE-FLIP copy (hub rings x -4..0 and x 42..46 on the head / nut side) FAILS the layout.
"""
import numpy as np
import pytest

from blagent.isa import compile as C
from blagent.isa.notation import load_isa

PACK = "src/blagent/isa/packs/flange_joint.isa"
OLD = "tests/fixtures/flange_joint_pre_flip.isa"


def _rot(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def _T(m):
    return np.array(m, dtype=float)


@pytest.mark.parametrize("path,name", [(OLD, "pre-flip"), (PACK, "flipped")])
def test_joint_identity_and_layout(path, name):
    text = open(path).read()
    scene = load_isa(text)
    src, pencil = C.compile_pack(text, text)
    wf = C.world_frames(scene)
    worst = 0.0
    for j in scene.joints:
        m = _T(wf[j.frame]["m"])
        o = m[:3, 3]
        axis_world = m[:3, :3] @ np.asarray(j.axis, float)
        R = np.eye(4)
        R[:3, :3] = _rot(axis_world, 0.0)
        T = np.eye(4)
        T[:3, 3] = o
        Ti = np.eye(4)
        Ti[:3, 3] = -o
        comp = T @ R @ Ti
        worst = max(worst, float(np.abs(comp - np.eye(4)).max()))
        child = next(p for p in scene.parts if p.name == j.part_b)
        cb = pencil[child.name]
        corners = np.array([[x, y, z, 1.0] for x in cb["lo"] for y in cb["lo"] for z in cb["lo"]]) \
            + np.array([[x, y, z, 0.0] for x in cb["hi"] for y in cb["hi"] for z in cb["hi"]])
        moved = (comp @ corners.T).T[:, :3]
        static = corners[:, :3]
        worst = max(worst, float(np.abs(moved - static).max()) * 1000.0)
    print(f"\n[{name}] {len(scene.joints)} joints at input 0: worst |T(o) R(0) T(-o) - I| = {worst:.6f} mm")
    assert worst <= 0.01, "a joint at input 0 must be the identity on its child's static box"
    fa, fb, g = pencil["flange_a"], pencil["flange_b"], pencil["gasket"]
    rows = {"flange_a": (fa["lo"][0] * 1000, fa["hi"][0] * 1000), "flange_b": (fb["lo"][0] * 1000, fb["hi"][0] * 1000),
            "gasket": ((g["lo"][0] + g["hi"][0]) * 500, (g["lo"][1] + g["hi"][1]) * 500, (g["lo"][2] + g["hi"][2]) * 500)}
    print(f"[{name}] layout: flange_a x {rows['flange_a']} flange_b x {rows['flange_b']} gasket centre {rows['gasket']}")
    if name == "pre-flip":
        assert rows["flange_a"] != (0.0, 20.0) or rows["flange_b"] != (22.0, 42.0), "the pre-flip copy must FAIL the layout"
    else:
        assert rows["flange_a"] == (0.0, 20.0) and rows["flange_b"] == (22.0, 42.0)
        assert all(abs(v - e) <= 0.01 for v, e in zip(rows["gasket"], (21.0, 0.0, 0.0)))
