"""Wall-clock benchmark of the blagent.run 4-touch loop (task 17b).

Times `blagent.run` on the clock narration four ways, each repeated
N=5 times, median recorded:

  (1) full + gates   — parse + compile + engine run + gate checks,
                       via `python -m blagent.run <file>` (exit 0,
                       all gates PASS).
  (2) no gates       — same run with the gate checks skipped.  There
                       is no no-gates flag in run.py, so the narration
                       is written to a scratch copy whose `check ...`
                       and `expect ...` lines are stripped (verified
                       below: the runner reports 0 gates), and that
                       copy is timed through the SAME 4-tuple of
                       seams (parse+compile / full+gates-off / blend).
                       The gate-phase cost of variant 1 is then the
                       full-run delta, full - (2).
  (3) parse+compile  — in-process seam in run.py's _run_one:
                       compile_to_subplans(text), i.e. everything up to
                       just before the engine run (parse + expand +
                       chunk + Plan validation).
  (4) blend end-to-end — `python -m blagent.run <file> --blend <out>`:
                       full run + gates + block-3 save (headless
                       `blender -b` build) + read-back verification.
                       The .blend lands in a SCRATCH dir, never in the
                       repo (test (c) of tests/test_eido_asset.py owns
                       the out-of-tree path contract; the runner also
                       refuses to write under /tmp, so the scratch dir
                       sits under this host's tmp area).

Machine: OMP_NUM_THREADS=8, this host's CPU (from /proc/cpuinfo),
recorded in the printed header.  The env scrub mirrors
tests/test_eido_asset.py: VIRTUAL_ENV/CONDA_PREFIX/PYTHONPATH unset,
OMP_NUM_THREADS=OMP_THREAD_LIMIT=8.

Re-runnable:  `uv run benchmarks/wallclock.py`
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

REPO = Path(__file__).resolve().parents[1]
CLOCK = REPO / "tests" / "fixtures" / "clock_moved.eido"
REPO_PY = REPO / ".venv" / "bin" / "python"
N = 5
SUITE_CMD = [
    REPO_PY, "-m", "pytest", "tests/", "-q",
    "--ignore=tests/test_blender_bridge.py",
]


# ---------------------------------------------------------------------------
# machine description
# ---------------------------------------------------------------------------

def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    import platform
    return platform.processor() or "unknown CPU"


def machine_info() -> dict:
    import platform
    return {
        "host": platform.node(),
        "cpu": _cpu_model(),
        "nproc": os.cpu_count(),
        "os": f"{platform.system()} {platform.release()}",
        "python": sys.version.split()[0],
        "omp_num_threads": "8",
        "repeats": N,
    }


# ---------------------------------------------------------------------------
# env + scratch helpers
# ---------------------------------------------------------------------------

def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ("VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONPATH")}
    env["OMP_NUM_THREADS"] = "8"
    env["OMP_THREAD_LIMIT"] = "8"
    return env


def _run_cli(args: list[str], env: dict) -> subprocess.CompletedProcess:
    return subprocess.run([REPO_PY, "-m", "blagent.run", *args],
                          cwd=REPO, capture_output=True, text=True,
                          timeout=600, env=env)


def _no_gate_copy(dst: Path) -> Path:
    """A scratch copy of the narration with all `check`/`expect` lines
    stripped — the honest no-gates variant."""
    lines = [ln for ln in CLOCK.read_text().splitlines()
             if not re.match(r"\s*(check|expect)\b", ln)]
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(lines) + "\n")
    return dst


# ---------------------------------------------------------------------------
# the four timings
# ---------------------------------------------------------------------------

def time_full_gates(env: dict) -> dict:
    """(1) full run + the 4-touch gate checks, subprocess, exit 0."""
    times = []
    last = None
    for _ in range(N):
        t0 = time.perf_counter()
        p = _run_cli([str(CLOCK)], env)
        dt = time.perf_counter() - t0
        assert p.returncode == 0, (
            f"full+gates run failed rc={p.returncode}\n"
            f"stdout: {p.stdout}\nstderr: {p.stderr[-500:]}")
        last = p.stdout
        times.append(dt)
    return {"times": times, "median": median(times), "stdout_last": last}


def time_no_gates(env: dict, scratch: Path) -> dict:
    """(2) the same run with gates stripped from a scratch copy."""
    ng = _no_gate_copy(scratch / "clock_moved_no_gates.eido")
    times = []
    last = None
    for _ in range(N):
        t0 = time.perf_counter()
        p = _run_cli([str(ng)], env)
        dt = time.perf_counter() - t0
        assert p.returncode == 0, (
            f"no-gates run failed rc={p.returncode}\n"
            f"stdout: {p.stdout}\nstderr: {p.stderr[-500:]}")
        assert "gates=0" in p.stdout, (
            f"expected 0 gates on the stripped narration, got:\n{p.stdout}")
        last = p.stdout
        times.append(dt)
    return {"times": times, "median": median(times),
            "no_gate_copy": str(ng), "stdout_last": last}


def time_parse_compile(env: dict) -> dict:
    """(3) parse + compile only: the seam in run._run_one, everything up
    to just before the engine run (compile_to_subplans).  Measured in a
    fresh subprocess so the Python import cost is not charged to any
    other variant, and the loop is real (5 timed iterations)."""
    code = "\n".join([
        "import json, time",
        "import blagent.eido.compile as C",
        "from pathlib import Path",
        f"text = Path({str(CLOCK)!r}).read_text()",
        "ts = []",
        f"for _ in range({N}):",
        "    t0 = time.perf_counter()",
        "    C.compile_to_subplans(text)",
        "    ts.append(time.perf_counter() - t0)",
        "print(json.dumps(ts))",
    ])
    p = subprocess.run([REPO_PY, "-c", code], cwd=REPO,
                       capture_output=True, text=True, timeout=300,
                       env=_clean_subprocess_env())
    assert p.returncode == 0, f"parse+compile probe failed:\n{p.stderr[-800:]}"
    times = json.loads(p.stdout.strip().splitlines()[-1])
    return {"times": times, "median": median(times), "method": "in-process"}


def _clean_subprocess_env() -> dict:
    env = dict(os.environ)
    env.pop("VIRTUAL_ENV", None)
    env.pop("CONDA_PREFIX", None)
    env.pop("PYTHONPATH", None)
    env["OMP_NUM_THREADS"] = "8"
    env["OMP_THREAD_LIMIT"] = "8"
    return env


def time_blend_e2e(env: dict, scratch: Path) -> dict:
    """(4) the saved-blend path, end-to-end, OUT path in scratch."""
    out = scratch / "clock_moved_bench.blend"
    times = []
    last = None
    for _ in range(N):
        if out.exists():
            out.unlink()
        t0 = time.perf_counter()
        p = _run_cli([str(CLOCK), "--blend", str(out)], env)
        dt = time.perf_counter() - t0
        assert p.returncode == 0, (
            f"blend end-to-end run failed rc={p.returncode}\n"
            f"stdout: {p.stdout}\nstderr: {p.stderr[-500:]}")
        assert out.exists() and out.stat().st_size > 0, \
            "blend missing on disk — the read-back should have caught this"
        last = p.stdout
        times.append(dt)
    return {"times": times, "median": median(times),
            "blend_out": str(out), "stdout_last": last}


# ---------------------------------------------------------------------------
# suite + report
# ---------------------------------------------------------------------------

def run_suite() -> str:
    p = subprocess.run(SUITE_CMD, cwd=REPO, capture_output=True, text=True,
                       timeout=3600, env=_clean_subprocess_env())
    tail = "\n".join((p.stdout or "").splitlines()[-3:])
    return f"rc={p.returncode}; {tail.strip()}"


def main() -> int:
    machine = machine_info()
    scratch = Path(tempfile.mkdtemp(prefix="blagent_bench_"))
    env = _env()

    print("== machine ==")
    for k, v in machine.items():
        print(f"  {k}: {v}")
    print(f"  scratch: {scratch}")

    r1 = time_full_gates(env)
    r2 = time_no_gates(env, scratch)
    r3 = time_parse_compile(env)
    r4 = time_blend_e2e(env, scratch)

    def fmt_ms(t: float) -> str:
        return f"{t*1000:.0f} ms"

    print("\n== medians (5 repeats each, subprocess wall-clock) ==")
    print(f"  (1) full + gates:      {fmt_ms(r1['median'])}   all: {[round(t, 2) for t in r1['times']]}")
    print(f"  (2) run, no gates:     {fmt_ms(r2['median'])}   all: {[round(t, 2) for t in r2['times']]}")
    print(f"      gate phase = (1)-(2) ~= {fmt_ms(r1['median'] - r2['median'])}")
    print(f"  (3) parse+compile only:{' ' * 5}{fmt_ms(r3['median'])}   all: {[round(t, 2) for t in r3['times']]}  (in-process, up to the engine seam)")
    print(f"  (4) blend end-to-end:  {fmt_ms(r4['median'])}   all: {[round(t, 2) for t in r4['times']]}   (build + read-back)")
    print("\n== last run lines ==")
    for name, r in (("1", r1), ("2", r2), ("4", r4)):
        print(f"  ({name}) {(r['stdout_last'] or '').strip() or '(in-process, no stdout)'}")

    print("\n== suite check ==")
    suite = run_suite()
    print(f"  {suite}")

    report = {
        "machine": machine,
        "variants": {
            "full_gates": r1,
            "no_gates": r2,
            "parse_compile": r3,
            "blend_e2e": r4,
        },
        "suite": suite,
    }
    report_path = scratch / "wallclock_report.json"
    report_path.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nreport: {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
