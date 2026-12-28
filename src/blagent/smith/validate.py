"""python -m blagent.smith.validate [--scene Room] [--fix] [--collisions]      (the owner's open Blender, through the add-on)
python -m blagent.smith.validate --blend file.blend [--fix]                    (headless, with the bpy module)
The rule and the loop are in room/validate_snippet.py. Prints one line per intrusion and a verdict; exit 1 when not clean."""
import argparse
import json
import pathlib
import sys

from blagent.smith.room import lane

ROOM = pathlib.Path(__file__).parent / 'room'


def code(call):
    return '\n'.join((ROOM / f).read_text() for f in ('geom.py', 'validate_snippet.py')) + f'\nprint(json.dumps({call}))\n'


def run(where, scene='Room', fix=False, collisions=False):
    out = where.run(code(f'validate({scene!r}, {fix}, {collisions})'))
    return json.loads(out.strip().splitlines()[-1])


def lines(res):
    out = [f'{"CLEAN" if res["ok"] else "FAULTS"}: {res["openings"]} openings, {len(res["before"])} intrusions found, '
           f'{len(res["carved"])} objects carved, {len(res["left"])} left']
    for r in res['left'][:8]:
        what = 'overlaps the opening' if r['overlapping_opening'] else 'is inside the hole of'
        out.append(f'  {r["by"]} {what} {r["void"]} by {r["mm"]} mm ({r["islands"]} piece(s))')
    out += [f'  {r["a"]} runs {-r["gap_mm"]} mm into {r["b"]}' for r in res.get('collisions', [])[:8]]
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--scene', default='Room')
    ap.add_argument('--fix', action='store_true')
    ap.add_argument('--collisions', action='store_true', help='also every object pair that runs into another')
    ap.add_argument('--blend')
    ap.add_argument('--save', action='store_true', help='with --blend and --fix: write the file back')
    a = ap.parse_args(argv)
    if a.blend:
        import bpy
        bpy.ops.wm.open_mainfile(filepath=str(pathlib.Path(a.blend).resolve()))
        res = run(lane.LocalLane(), a.scene, a.fix, a.collisions)
        if a.save and a.fix:
            bpy.ops.wm.save_mainfile()
    else:
        res = run(lane.SocketLane(), a.scene, a.fix, a.collisions)
    print(lines(res))
    sys.exit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()
