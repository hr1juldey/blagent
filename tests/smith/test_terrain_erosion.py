"""the erosion layer (room C6): stream-power incision on a heightfield, its map, its tests"""
import numpy as np

from blagent.smith.room import terrain_erosion as ER


def cone(n=161, extent=80.0, rough=0.0, seed=7):
    """a cone hill of 8 m at the centre, 22 m radius, on a plain, with optional roughness on its flank; the grid spacing extent / (n - 1)"""
    g = np.linspace(-extent / 2, extent / 2, n); x, y = np.meshgrid(g, g); r = np.hypot(x, y)
    z = np.maximum(8.0 * (1 - r / 22.0), 0.0)
    if rough: z = z + np.random.default_rng(seed).normal(0, rough, z.shape) * (z > 0)
    return z, x, y, extent / (n - 1)


def test_the_flow_runs_downhill_and_accumulates():
    z, x, y, h = cone(); rec, acc = ER.flow(z)
    assert (acc >= 1).all() and acc.max() > 20                                                     # the paths merge on their way down: dozens of cells drain into one
    n = z.shape[0]; has = rec >= 0; ry, rx = np.divmod(rec[has], n)
    assert (z[has] > z[ry, rx]).all()                                                               # every receiver is strictly lower
    assert (rec[0, :] == -1).all() and (rec[:, 0] == -1).all()                                      # the border drains out of the domain


def test_the_incision_follows_the_accumulation_and_leaves_the_ridges_and_the_plain():
    z, x, y, h = cone(rough=0.04); rec, acc = ER.flow(z); dz = ER.erode(z, cell=h, k=0.04, m=0.7, n=1.0)
    r = np.hypot(x, y); flank = (r > 5) & (r < 20); plain = r > 24; loss = -dz
    assert (dz <= 1e-12).all() and loss[flank].mean() > 0.02 and np.abs(dz[plain]).max() < 1e-9     # incision only; the hill is cut, the plain is not
    corr = np.corrcoef(np.log(acc[flank]), loss[flank])[0, 1]; assert corr > 0.5                    # where the water goes, the ground goes
    channels = flank & (acc >= np.percentile(acc[flank], 95)); ridges = flank & (acc <= 2)
    assert loss[channels].mean() > 2 * loss[ridges].mean() and loss.max() < 2.0                     # the channels cut far more than the crests between them; within the map's range


def test_deterministic_and_the_map_round_trips(tmp_path):
    z, *_ = cone(rough=0.05); a = ER.erode(z, k=0.5); b = ER.erode(z, k=0.5); c = ER.erode(z, k=0.8)
    assert np.array_equal(a, b) and np.abs(c).max() > np.abs(a).max()                               # the law's k scales the cut
    p = tmp_path / 'erosion.png'; clipped = ER.write_map(str(p), a, 3.0); back = ER.read_map(str(p), 3.0)
    assert clipped == 0.0 and np.abs(back - a).max() <= 3.0 / 65535.0 + 1e-9                       # the 16 bit step
    big = np.array([[3.0, -3.0]]); assert ER.write_map(str(tmp_path / 'c.png'), big, 2.0) == 1.0 and np.abs(ER.read_map(str(tmp_path / 'c.png'), 2.0)).max() <= 2.0 + 1e-9


def test_a_flat_field_and_a_domes_top_are_left_alone():
    assert np.abs(ER.erode(np.zeros((64, 64)))).max() < 1e-9
    n = 64; g = np.linspace(-1, 1, n); x, y = np.meshgrid(g, g); dome = 1 - x * x - y * y; dz = ER.erode(dome, cell=2 / 63)
    assert np.abs(dz[dome > 0.99]).max() < 0.05                                                     # the dome's very top, where nothing drains, stays
