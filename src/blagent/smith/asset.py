"""Asset mode, one command per step. A new subject is a claims file; nothing here changes.

  uv run python -m blagent.smith.asset camera OUT frame.jpg --viewport x0,y0,x1,y1 [--cell 1.0]
  uv run python -m blagent.smith.asset card   OUT --box x0,y0,x1,y1          numbered points for a small model
  uv run python -m blagent.smith.asset build  OUT claims.json [--mask m.png] [--detail roof_slab=roof_shingled]"""
import argparse
import json
import pathlib

import cv2

from blagent.smith import assemble, gridcam, marks, massing


def _ints(text):
    return [int(v) for v in text.split(',')]


def main(argv=None):
    ap = argparse.ArgumentParser(prog='blagent.smith.asset', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['camera', 'card', 'build'])
    ap.add_argument('out', type=pathlib.Path)
    ap.add_argument('file', nargs='?')
    ap.add_argument('--viewport', type=_ints)
    ap.add_argument('--box', type=_ints)
    ap.add_argument('--cell', type=float, default=1.0)
    ap.add_argument('--mask')
    ap.add_argument('--detail', action='append', default=[])
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    state = a.out / 'camera.json'
    if a.cmd == 'camera':
        image = cv2.imread(a.file)
        cam, report = gridcam.solve(image, a.viewport, a.cell)
        state.write_text(json.dumps(dict(frame=str(pathlib.Path(a.file).resolve()),
                                         size=[image.shape[1], image.shape[0]], camera=cam.dict(), report=report), indent=1))
        print(json.dumps(report))
        return
    d = json.loads(state.read_text())
    if a.cmd == 'card':
        image = cv2.imread(d['frame'])
        points = marks.candidates(image, a.box)
        cv2.imwrite(str(a.out / 'card.png'), marks.card(image, a.box, points))
        (a.out / 'marks.json').write_text(json.dumps(points))
        print(f'{len(points)} marks in {a.out / "card.png"}; a claim points with {{"mark": n}}')
        return
    claims = json.loads(pathlib.Path(a.file).read_text())
    points_file = a.out / 'marks.json'
    if points_file.exists():
        claims = [marks.resolve(c, json.loads(points_file.read_text())) for c in claims]
    cam = gridcam.GridCam(**d['camera'])
    parts, refused = massing.solve(cam, claims)
    assemble.build(parts, dict(x.split('=') for x in a.detail))
    assemble.render(cam, d['size'], (a.out / 'render.png').resolve())
    report = dict(parts=parts, refused=refused, shaky=massing.shaky(cam, claims, parts))
    if a.mask:
        report['silhouette'] = assemble.silhouette(a.out / 'render.png', a.mask)
    assemble.bpy.ops.wm.save_as_mainfile(filepath=str((a.out / 'scene.blend').resolve()))
    (a.out / 'report.json').write_text(json.dumps(report, indent=1))
    print(json.dumps(dict(parts=len(parts), refused=refused, shaky=report['shaky'], silhouette=report.get('silhouette'))))


if __name__ == '__main__':
    main()
