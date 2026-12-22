"""Run cloth_drape_nedo.py inside Blender through the cli-anything backend (user config, background).

  A) a full job (one rope, several cloths folded over it, two passes):
     env -u VIRTUAL_ENV -u CONDA_PREFIX uv run --no-project python scripts/cloth_drape_run.py --job=JOB.json
     JOB.json = {"out_dir": DIR, "name": "a070_line", "rope": {"span": 1.8, "z1": 1.5, "z2": 1.55}, "frames": 60, "passes": 2,
                 "cloths": [{"name": "red", "x": -0.5, "width": 0.7, "height": 1.1, "colour": [0.72, 0.08, 0.10]}, ...]}
  B) one cloth folded over a rope (shortcut):
     ... cloth_drape_run.py OUTDIR NAME WIDTH HEIGHT LINE_Z R,G,B --rope=SPAN [--x=-0.3] [--passes=2]
Prints the DRAPE line (rope sag, per-cloth slide and folds, render checks).
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.expanduser("~/.cache/cli-anything-blender")


def main(argv):
    pos = [a for a in argv if not a.startswith("--")]
    opts = {a.split("=")[0]: a.split("=")[1] for a in argv if a.startswith("--") and "=" in a}
    if "--job" in opts:
        job = json.load(open(os.path.expanduser(opts["--job"])))
    else:
        out_dir, name, w, h, z, colour = pos[0], pos[1], float(pos[2]), float(pos[3]), float(pos[4]), [float(c) for c in pos[5].split(",")]
        job = {"out_dir": os.path.abspath(out_dir), "name": name, "frames": int(opts.get("--frames", 60)), "passes": int(opts.get("--passes", 2)),
               "cell": float(opts.get("--cell", 0.012)), "perturb": float(opts.get("--perturb", 0.005)), "stretch": float(opts.get("--stretch", 60.0)),
               "bending": float(opts.get("--bending", 0.0015)), "friction": float(opts.get("--friction", 0.9)),
               "rope": {"span": float(opts.get("--rope", 1.6)), "z1": z, "z2": float(opts.get("--rope_z2", z)), "frames": int(opts.get("--rope_frames", 40))},
               "cloths": [{"name": "main", "x": float(opts.get("--x", 0.0)), "width": w, "height": h, "colour": colour, "fullness": float(opts.get("--fullness", 0.15))}]}
    job.setdefault("out_dir", os.path.abspath("."))
    os.makedirs(WORK, exist_ok=True)
    json.dump(job, open(os.path.join(WORK, "drape_job.json"), "w"))
    script = os.path.join(WORK, "cloth_drape.py")
    shutil.copyfile(os.path.join(HERE, opts.get("--script", "cloth_drape_nedo.py")), script)
    try:
        from cli_anything.blender.utils import blender_backend
    except ImportError:
        launcher = shutil.which("cli-anything-blender")
        with open(launcher) as f:
            py = f.readline().strip()[2:].split()[0]
        os.execv(py, [py, os.path.abspath(__file__)] + argv)
    r = blender_backend.render_script(script, timeout=1800)
    out = r["stdout"]
    line = [l for l in out.splitlines() if l.startswith("=== DRAPE")]
    if r["returncode"] != 0 or not line:
        sys.stderr.write("FAILED exit %s\n%s\n%s\n" % (r["returncode"], r["stderr"][-3000:], out[-3000:]))
        return 1
    print(line[-1][9:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
