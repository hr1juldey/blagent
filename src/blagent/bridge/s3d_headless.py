"""Headless entry: build sand3d programs in a FRESH Blender and print their digests.

    blender -b --python s3d_headless.py -- PROGRAM:CALL [PROGRAM:CALL ...] [--reverse]

Each program starts from an empty scene (the previous one's objects are
removed), so what one program leaves behind cannot feed the next. One JSON
line is printed with the mark ``@@blagent-s3d ``; the process exits through
os._exit because bpy can hang at shutdown once a boolean has run.
"""
import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s3d_run  # noqa: E402

MARK = "@@blagent-s3d "


def _key(path: str) -> str:
    """A program's name in the record: its path under the sand3d checkout, else its file name."""
    root = os.environ.get("SAND3D_ROOT")
    if root:
        try:
            return os.path.relpath(os.path.abspath(path), root)
        except ValueError:
            pass
    return os.path.basename(path)


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    reverse = "--reverse" in args
    jobs = [a for a in args if a != "--reverse" and a]
    jobs = [j.split(":", 1) if ":" in j else (j, None) for j in jobs]
    if reverse:
        jobs = jobs[::-1]
    out = {"bpy": bpy.app.version_string, "pythonhashseed": os.environ.get("PYTHONHASHSEED"), "digests": {}, "solid": {}}
    for path, call in jobs:
        # every program from an empty scene
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        try:
            r = s3d_run.run_program(path, call, keep=False)
            key = f"{_key(path)}:{r['call']}"
            out["digests"][key] = r["digest"]
            out["solid"][key] = r["solid"]
        except Exception as e:  # noqa: BLE001 - the digest record says the error
            out["digests"][f"{_key(path)}:{call}"] = f"error:{type(e).__name__}:{str(e)[:120]}"
    print(MARK + json.dumps(out, ensure_ascii=False))
    sys.stdout.flush()
    os._exit(0)


main()
