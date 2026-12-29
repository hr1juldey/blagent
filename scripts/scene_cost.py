"""Print the scene cost of a .blend (the owner's scene cost law, 29 Dec 2026):
`scripts/scene_cost.py out/room/lab/materials_v43.blend [--vram-gb 12]` -> the table, the G_SCENE_COST failures, exit 2 if any."""
import argparse, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / 'src'))
import bpy
from blagent.scene import cost
ap = argparse.ArgumentParser(); ap.add_argument('blend', nargs='?', default=str(ROOT / 'out/room/lab/materials_v43.blend'))
ap.add_argument('--vram-gb', type=float, default=None, help='the card to budget against (default: BLAGENT_VRAM_GB, then nvidia-smi)')
a = ap.parse_args()
bpy.ops.wm.open_mainfile(filepath=a.blend)
c = cost.measure(); cost.report(c, )
rows = cost.cost_rows(c, vram_gb=a.vram_gb)
for r in rows:
    if not r['ok']: print('FAIL', r['code'], r['item'], '|', r['why'][:220])
print('fits:', {gb: cost.fits(c['total_faces'], gb) for gb in (4, 8, 12, 24)}, '(GB cards, half the card for geometry)')
sys.exit(2 if any(not r['ok'] for r in rows) else 0)
