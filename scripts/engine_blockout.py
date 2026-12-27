"""engine_blockout.py: the engine decides the kinds, the driver has pointed the boxes (27 Dec 2026, owner: "you drive
the harness as the driver, it drives the harness as an engine").

    PYTHONPATH=src python scripts/engine_blockout.py SPEC_IN SPEC_OUT PHOTO

For every item in SPEC_IN (boxes the driver pointed on the photo), the crop of its box goes to the engine through the
harness's own model class (models.OpenAI, the --backend openai:URL:MODEL form) with the harness's REAL family names and
their one-line meanings from parts.PARTS; the engine's kind becomes the item's kind in SPEC_OUT. Nothing is pointed by
the engine (its pixel cards fail by 36 to 415 px, the other session's benchmark); a kind the engine does not choose
from the list is the driver's: the item keeps its kind and the miss is recorded. Prints the table: the driver's kind,
the engine's kind, the engine's name and confidence.
"""
import json, os, sys, time
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from blagent.smith import models, parts

ENGINE_URL = os.environ.get('ENGINE_URL', 'http://127.0.0.1:8188/v1'); ENGINE_MODEL = os.environ.get('ENGINE_MODEL', 'bonsai2.5-27b')


def main():
    src, dst, photo = sys.argv[1:4]; spec = json.load(open(src)); im = Image.open(photo)
    engine = models.OpenAI(ENGINE_URL, ENGINE_MODEL, vision=True)
    families = {k: v['help'] for k, v in parts.PARTS.items() if k in ('block', 'roof', 'slab', 'panel', 'drum', 'stairs', 'rod', 'tube', 'sheet', 'table')}
    listed = '; '.join('%s = %s' % (k, h.split(',')[0][:60]) for k, h in sorted(families.items()))
    out = json.loads(json.dumps(spec)); rows = []; tmp = os.path.join(os.path.dirname(dst), 'engine_crops'); os.makedirs(tmp, exist_ok=True)
    for it in out['items']:
        if 'box' not in it:                                           # a stairs has a first step, not a box: the driver's
            rows.append((it['id'], it['kind'], '(no box: the driver\'s)', '', '', 0.0)); continue
        u0, v0, u1, v1 = it['box']; m = 30
        crop = os.path.join(tmp, '%s.jpg' % it['id']); im.crop((max(0, u0 - m), max(0, v0 - m), min(im.width, u1 + m), min(im.height, v1 + m))).save(crop)
        card = dict(image=crop, text='This crop is ONE part of a medieval house, pointed out in a photograph (with some margin). '
                    'Which family of thing is it, for a grey-box blockout? Choose exactly one of: %s. Reply with ONE JSON object only: '
                    '{"kind": "<one family name from the list>", "name": "<two or three words>", "confidence": <0.0 to 1.0>}' % listed)
        t0 = time.time(); got = None
        try:
            got = engine(card)
        except Exception as e:
            got = dict(kind=None, name='error: %s' % str(e)[:60], confidence=0.0)
        kind = (got or {}).get('kind'); ok = kind in families
        rows.append((it['id'], it['kind'], kind if ok else '(not a family: %s)' % kind, (got or {}).get('name'), (got or {}).get('confidence'), round(time.time() - t0, 1)))
        if ok: it['kind'] = kind; it.setdefault('driver_kind', rows[-1][1])
    json.dump(out, open(dst, 'w'), indent=1)
    agree = sum(1 for r in rows if r[1] == r[2] or (r[1] == 'block' and r[2] == 'block'))
    print('%-12s %-8s %-10s %-26s %-5s %s' % ('item', 'driver', 'engine', 'engine name', 'conf', 's'))
    for r in rows: print('%-12s %-8s %-10s %-26s %-5s %s' % r)
    print('agreement on the family: %d of %d; spec with the engine\'s kinds -> %s' % (agree, len(rows), dst))


if __name__ == '__main__':
    main()
