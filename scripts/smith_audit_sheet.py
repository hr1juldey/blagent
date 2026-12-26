"""X1's audit sheet: the exam photo over the harness's render, the whole frame and one crop per GROUP of items
(the groups are the plan's: the buckets and bin at the left wall, the table and tray in the alcove, the things
on the stairs, the cloths on the left wall, the hanging clothes and the sari on the back wall).

    python scripts/smith_audit_sheet.py PROJECT [--render PATH] [--tile 420]

Each crop is the union of its items' declared boxes (a cloth's or rod's points) padded 20 px, scaled to the tile
width, the photo above and the render below, labelled. Writes PROJECT/audit_sheet.png and prints the boxes.
"""
import argparse
import json
import os
import sys

from PIL import Image, ImageDraw

GROUPS = [
    ('whole', None),
    ('buckets, left wall', ('grey_bucket', 'blue_drum', 'pink_bin', 'white_bucket', 'dustpan')),
    ('table, alcove', ('table', 'tray', 'basin', 'tin_sheet', 'orange_print')),
    ('on the stairs', ('stairs', 'jerrycan', 'shoes', 'broom')),
    ('cloths, left wall', ('dark_cloth', 'orange_print', 'pink_scarf')),
    ('hanging clothes, back wall', ('red_sari', 'grey_towel', 'peach_cloth', 'white_cloth', 'orange_cloth', 'rope', 'bulb')),
]
PAD = 20


def decl_box(it):
    if it.get('box'):
        return list(it['box'])
    pts = list(it.get('points') or []) + [it[k] for k in ('top_left', 'top_right') if it.get(k)]
    if it.get('bottom') is not None and it.get('top_left'):
        pts += [[it['top_left'][0], it['bottom']], [it['top_right'][0], it['bottom']]]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def region(spec, ids, size):
    if ids is None:
        return [0, 0, size[0], size[1]]
    bs = [decl_box(it) for it in spec['items'] if it['id'] in ids]
    bs = [b for b in bs if b]
    if not bs:
        return None
    x0, y0 = max(min(b[0] for b in bs) - PAD, 0), max(min(b[1] for b in bs) - PAD, 0)
    x1, y1 = min(max(b[2] for b in bs) + PAD, size[0]), min(max(b[3] for b in bs) + PAD, size[1])
    return [int(x0), int(y0), int(x1), int(y1)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--render', default=None)
    ap.add_argument('--tile', type=int, default=420)
    a = ap.parse_args(argv)
    p = json.load(open(os.path.join(a.project, 'project.json')))
    photo = Image.open(p['photo']).convert('RGB')
    render_path = a.render or os.path.join(a.project, 'render.png')
    render = Image.open(render_path).convert('RGB')
    if render.size != photo.size:
        render = render.resize(photo.size, Image.LANCZOS)
    tiles, boxes = [], {}
    for name, ids in GROUPS:
        r = region(dict(p['spec']), ids, photo.size)
        if r is None:
            continue
        boxes[name] = r
        k = a.tile / max(r[2] - r[0], r[3] - r[1])
        size = (max(1, round((r[2] - r[0]) * k)), max(1, round((r[3] - r[1]) * k)))
        tiles.append((name, photo.crop(r).resize(size, Image.LANCZOS), render.crop(r).resize(size, Image.LANCZOS)))
    w = sum(t[1].width for t in tiles) + 8 * (len(tiles) + 1)
    h = max(t[1].height for t in tiles) * 2 + 8 * 3 + 16
    sheet = Image.new('RGB', (w, h), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    x = 8
    for name, pc, rc in tiles:
        sheet.paste(pc, (x, 8))
        sheet.paste(rc, (x, 8 + pc.height + 8))
        d.text((x + 4, 8 + pc.height + 8 + rc.height + 1), name[:48], fill=(230, 230, 230))
        x += pc.width + 8
    out = os.path.join(a.project, 'audit_sheet.png')
    sheet.save(out)
    for k, v in boxes.items():
        print(f'{k}: {v}')
    print(f'wrote {out} ({w}x{h}); photo above, {os.path.basename(render_path)} below')
    return 0


if __name__ == '__main__':
    sys.exit(main())
