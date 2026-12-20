"""WRONG-COPY TEST for the FACE-SIDE PROOF (owner 23:3x, 20 Dec 2026).

`.proof face PART R_LO R_HI AXIS SIDE` declares the end of a revolved part a feature band sits at. The
make round measures the realized band against the part's own extent with make._FACE_SRC face_side_check
(exec'd here from the SAME source). The clouds here are the pack's own rv lathes, revolved analytically
about the placement frame (no Blender in a test): every profile edge sampled, every sample revolved.

The PRE-FLIP copy (tests/fixtures/flange_joint_pre_flip.isa: hub rings on the head / nut side, the gasket
between two flat faces) must FAIL both proofs; the pack on disk (EN 1092-1 facing B raised faces at the
gasket side) must PASS both. The band is declared from the pack's own numbers (bore_r .. d4/2).
"""
import numpy as np
import pytest

from blagent.isa import compile as C
from blagent.isa.notation import load_isa
from blagent.plugins import make as M

PACK = "src/blagent/isa/packs/flange_joint.isa"
OLD = "tests/fixtures/flange_joint_pre_flip.isa"


def _checker():
    ns = {}
    exec(M._FACE_SRC, ns)
    return ns["face_side_check"]


def _lathe_cloud(part, wf, spec, n_ang=48, n_edge=12):
    """The part's realized lathe in world mm: the rv profile (r, z_local) revolved about the frame's +Z."""
    m = np.array(wf[part.frame]["m"], dtype=float)
    pts = []
    prof = spec["rv"]
    for k in range(len(prof)):
        r1, z1 = prof[k]
        r2, z2 = prof[(k + 1) % len(prof)]
        for t in np.linspace(0.0, 1.0, n_edge, endpoint=False):
            r, z = r1 + t * (r2 - r1), z1 + t * (z2 - z1)
            ang = np.linspace(0.0, 2.0 * np.pi, n_ang, endpoint=False)
            local = np.stack([r * np.cos(ang), r * np.sin(ang), np.full(n_ang, z)], axis=1)
            pts.append((local @ m[:3, :3].T) + m[:3, 3])
    return np.vstack(pts) * 1000.0


def _proofs(path):
    text = open(path).read()
    scene = load_isa(text)
    src, pencil = C.compile_pack(text, text)
    return scene, C.world_frames(scene), pencil


@pytest.mark.parametrize("path,name", [(OLD, "pre-flip"), (PACK, "flipped")])
def test_face_side(path, name):
    scene, wf, pencil = _proofs(path)
    chk = _checker()
    rows = []
    for fp in scene.faces:
        cloud = _lathe_cloud(next(p for p in scene.parts if p.name == fp.part), wf, pencil[fp.part])
        rows.append((fp.part, chk(cloud, fp.r_lo_mm, fp.r_hi_mm, fp.axis, fp.side, 0.5)))
    for part, res in rows:
        print(f"\n[{name}] face {part} r {dict((f.part, f) for f in scene.faces)[part].r_lo_mm}.."
              f"{dict((f.part, f) for f in scene.faces)[part].r_hi_mm} {dict((f.part, f) for f in scene.faces)[part].axis} "
              f"{dict((f.part, f) for f in scene.faces)[part].side}: part x {res['part_ext_mm']} band {res['band_ext_mm']} "
              f"witness {res['witness_ext_mm']} reach {res.get('reach_mm')} step {res.get('step_mm')} -> "
              f"{'PASS' if res['ok'] else 'FAIL: ' + res['why']}")
    oks = [res["ok"] for _, res in rows]
    assert len(rows) == 2, "both flanges must carry a face proof"
    if name == "pre-flip":
        assert not any(oks), "the pre-flip copy (hub rings on the head/nut side) must FAIL the face proof"
    else:
        assert all(oks), "the flipped pack must PASS the face proof"


def test_holes_miss_the_raised_face():
    """bcd_r - hole_r > d4 / 2: the EN 18 holes (r 71..89 on K 160) cut no raised face (r 44.45..69)."""
    scene, wf, pencil = _proofs(PACK)
    regs = {s.name: None for s in scene.sources}
    text = open(PACK).read()
    nm = {}
    for line in text.splitlines():
        line = line.split(";")[0].strip()
        if line.startswith("nm "):
            parts = line.split()
            try:
                nm[parts[1]] = float(parts[2])
            except ValueError:
                pass
    assert nm["bcd_r"] - nm["hole_r"] > nm["d4"] / 2.0, "the bolt holes would cut the raised face"
    assert nm["gasket_or"] <= nm["d4"] / 2.0 and 2 * nm["gasket_ir"] >= nm["d_bore"], "gasket OD <= d4, ID covers the bore"
    print(f"\n[holes] hole inner radius {nm['bcd_r'] - nm['hole_r']} > d4/2 {nm['d4'] / 2.0}; gasket r {nm['gasket_ir']}..{nm['gasket_or']}")
