"""The materials lab (28 Dec 2026): a COPY of the room, built from the files in-process (no lane, no owner's Blender), for the material
research. Step 1: the room itself (room_blender.build_scene + the housekeeping rebuild from the claims and the parts) saved to
out/room/lab/materials_base.blend. Run: PYTHONPATH=src .venv/bin/python scripts/materials_lab.py base"""
import sys, json, time, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROOM = ROOT / 'out' / 'room'; LAB = ROOM / 'lab'; LAB.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / 'src'))


def build_room():
    import bpy
    parts = json.load(open(ROOM / 'model_parts.json'))['parts']
    from blagent.smith import housekeeping as H
    ns = {'__name__': 'room_blender'}
    try:
        exec((ROOT / 'src/blagent/smith/room/room_blender.py').read_text(), ns)
    except Exception as e:
        print('room_blender exec:', type(e).__name__, str(e)[:120])
    ns['build_scene'](parts)
    print('control mesh built:', len(bpy.data.scenes['Room'].objects), 'objects')
    import hashlib
    t = (ROOT / 'src/blagent/smith/room/templates_snippet.py').read_text()
    code = ''.join((ROOT / 'src/blagent/smith/room' / s).read_text() + '\n' for s in ('apply_snippet.py', 'organize_snippet.py'))
    code += "TEMPLATES_SHA = '%s'\n" % hashlib.sha1(t.encode()).hexdigest() + t + '\n' + (ROOT / 'src/blagent/smith/room/housekeeping_snippet.py').read_text()
    hns = {'__name__': 'housekeeping_lab'}
    exec(compile(code, 'housekeeping_snippet.py', 'exec'), hns)
    claims = H.read_claims(ROOM)
    t0 = time.time()
    r = hns['rebuild'](claims, parts)
    print('rebuild', round(time.time() - t0, 1), 's', {k: (v if k != 'rebuilt' else (v if isinstance(v, str) else len(v))) for k, v in r.items() if k != 'refused'}, 'refused', len(r.get('refused') or []))
    return r


if __name__ == '__main__':
    import bpy
    what = sys.argv[1] if len(sys.argv) > 1 else 'base'
    if what == 'base':
        build_room()
        bpy.ops.wm.save_as_mainfile(filepath=str(LAB / 'materials_base.blend'), compress=True)
        print('saved', LAB / 'materials_base.blend')
