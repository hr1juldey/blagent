"""save_as_mainfile with the scene cost law (owner, 29 Dec 2026): saves, measures, prints the table, and stops (SystemExit 2)
over the project ceiling. allow_over=True is the owner's 'not forbidden': it saves anyway and prints the warning in capitals,
and the commit has to say why. The card's VRAM budget is reported, never enforced here (it is the scene's, not the save's).
Use this in every build script instead of bpy.ops.wm.save_as_mainfile."""
import bpy
from blagent.scene import cost


def save(path, allow_over=False, vram_gb=None, scene=None):
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    c = cost.measure(scene); cost.report(c)
    rows = cost.cost_rows(c, vram_gb=vram_gb); bad = [r for r in rows if not r['ok']]
    for r in bad: print('FAIL', r['code'], r['item'], '|', r['why'][:220], flush=True)
    over = c['total_faces'] > cost.CEILING
    if over and not allow_over:
        print(f"REFUSED to leave {path} at {c['total_faces']:,} faces: over the {cost.CEILING:,} ceiling. "
              f"Fix the geometry, or pass allow_over=True and say why in the commit.", flush=True)
        raise SystemExit(2)
    if over: print(f"ALLOWED OVER BUDGET: {path} saved at {c['total_faces']:,} faces with allow_over=True. Say why in the commit.", flush=True)
    return c
