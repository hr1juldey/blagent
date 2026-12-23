"""sand3d_ext on a fake module object: new names added, an existing name refused, upstream names untouched (no sand3d needed)."""
import math
import types

import pytest

from blagent.scene import sand3d_ext

UPSTREAM = ("box", "wire", "at", "cylinder", "cone", "merge", "group", "material", "torus", "attach")   # a few of the 96 upstream verbs


class FakeSand3d(types.ModuleType):
    """Records every verb call; any other attribute is absent, as an unknown verb would be on the real module."""

    def __init__(self):
        super().__init__("sand3d")
        self.calls = []
        self.__version__ = "1.8.0"

    def __getattr__(self, name):
        if name not in UPSTREAM:
            raise AttributeError(name)

        def verb(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            return f"<{name}:{args[0] if args else ''}>"
        self.__dict__[name] = verb                           # one function per verb, as on a real module
        return verb


def test_attach_adds_only_our_names_and_leaves_upstream_alone():
    s3d = FakeSand3d()
    before = {n: getattr(s3d, n) for n in UPSTREAM}
    assert sand3d_ext.attach(s3d) == sorted(sand3d_ext.ADDED)
    for name in sand3d_ext.ADDED:
        assert callable(getattr(s3d, name))
    assert all(getattr(s3d, n) is v for n, v in before.items())
    assert s3d.__version__ == "1.8.0"
    assert sand3d_ext.attach(s3d) == sorted(sand3d_ext.ADDED)        # idempotent: attaching again changes nothing


def test_attach_refuses_to_shadow_an_upstream_name_and_attaches_nothing():
    s3d = FakeSand3d()
    setattr(s3d, sand3d_ext.ADDED[0], "upstream")                    # a future upstream verb with our name
    with pytest.raises(RuntimeError, match="shadow"):
        sand3d_ext.attach(s3d)
    for name in sand3d_ext.ADDED[1:]:
        with pytest.raises(AttributeError):
            getattr(s3d, name)


def test_none_of_our_names_is_an_upstream_verb():
    from blagent.scene.sand3d_sync import read_lines, VERBS_FILE
    assert not set(sand3d_ext.ADDED) & set(read_lines(VERBS_FILE))    # the recorded upstream list (sand3d 1.8.0)


def test_bail_is_one_wire_over_two_lugs_standing_on_the_rim():
    s3d = FakeSand3d()
    sand3d_ext.attach(s3d)
    s3d.bail("bucket_bail", 300.0, 170.0, 5.0, drop=8.0)
    (name, args, kwargs), = [c for c in s3d.calls if c[0] == "wire"]
    pts = args[1]
    assert name == "wire" and args[0] == "bucket_bail" and args[2] == 5.0
    assert pts[0] == (-150.0, 0.0, -8.0) and pts[-1] == (150.0, 0.0, -8.0)          # the ends drop into the lugs
    assert max(p[2] for p in pts) == pytest.approx(170.0)                          # the apex: the handle's rise


def test_coil_is_a_conical_spiral_with_a_tangential_tail():
    s3d = FakeSand3d()
    sand3d_ext.attach(s3d)
    s3d.coil("hose", 18.0, 220.0, 480.0, 3.5, 22.0, tail=800.0, tail_r=520.0)
    (name, args, kwargs), = [c for c in s3d.calls if c[0] == "wire"]
    pts = args[1]
    assert kwargs == {"fillet": 0.0}
    radii = [math.hypot(p[0], p[1]) for p in pts[:253]]
    assert len(pts) == 252 + 1 + 48 and radii[0] == pytest.approx(110.0) and radii[252] == pytest.approx(240.0)
    assert pts[252][2] == pytest.approx(9.0 + 22.0) and pts[-1][2] == pytest.approx(9.0)   # the stack rises, the tail lies on the floor
    d_last = math.dist(pts[-1], pts[-2])
    d_first = math.dist(pts[254], pts[253])
    assert d_last == pytest.approx(d_first, rel=0.05)                              # the tail keeps the pitch: no jump at the join


def test_tangent_fit_puts_a_part_on_the_axis_along_the_tangent():
    s3d = FakeSand3d()
    sand3d_ext.attach(s3d)
    pts = [(0, 0, 100), (0, 0, 50), (0, 0, 0), (50, 0, 0), (100, 0, 0)]         # a path leaving upward, turning along +X
    s3d.tangent_fit("<cylinder:nozzle>", pts, offset=28.0)
    name, args, kwargs = s3d.calls[-1]
    assert name == "at" and args[0] == "<cylinder:nozzle>"
    assert (kwargs["x"], kwargs["y"], kwargs["z"]) == (128.0, 0.0, 0.0)          # the end point, then 28 along the tangent
    assert kwargs["ry"] == pytest.approx(90.0) and kwargs["rx"] == pytest.approx(0.0) and kwargs["rz"] == pytest.approx(0.0)
    s3d.tangent_fit("<cylinder:nut>", pts, end="first", offset=24.0)
    assert s3d.calls[-1][2]["z"] == 124.0 and s3d.calls[-1][2]["ry"] == pytest.approx(0.0)   # the start leaves along +Z: upright


def test_tangent_fits_euler_carries_z_onto_the_tangent():
    """The pure-math Euler (XYZ, Blender's order R = Rz Ry Rx) must carry +Z onto the tangent: the third column of R."""
    for t in [(1, 0, 0), (0, 1, 0), (0.6, 0.8, 0.0), (0.3, -0.4, 0.866), (-0.2, 0.3, -0.93), (0, 0, -1), (0, 0, 1)]:
        t = [c / math.sqrt(sum(q * q for q in t)) for c in t]
        rx, ry, rz = (math.radians(v) for v in sand3d_ext.euler_z_to(t))
        ca, sa, cb, sb, cc, sc = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
        image_of_z = [cc * sb * ca + sc * sa, sc * sb * ca - cc * sa, cb * ca]
        assert image_of_z == pytest.approx(t, abs=1e-9)
