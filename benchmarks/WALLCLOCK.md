# WALLCLOCK — task 17b: the 4-touch loop vs the bob baseline

Machine: this host (pop-os, AMD Ryzen 7 5700X 8-Core, Linux
7.2.6-76070206-generic), OMP_NUM_THREADS=8, Python 3.12.16.
Scene: `tests/fixtures/clock_moved.eido` (25 ops, 4 gates, 8 meshes).
Each variant repeated 5x; medians of subprocess wall-clock
(`benchmarks/wallclock.py`, re-runnable via `uv run
benchmarks/wallclock.py`).

## Our four medians

| # | Variant | Median |
|---|---|---|
| 1 | full run + gates (`blagent.run`, the 4-touch loop: parse+compile -> run -> gate -> save on pass) | **0.16 s (164 ms)** |
| 2 | run, no gates (no flag exists in run.py, so the narration's `check`/`expect` lines are stripped into a scratch copy; gate phase = (1)-(2) ≈ 0 ms, within noise) | **0.17 s (166 ms)** |
| 3 | parse + compile only, up to just before the engine run (the `compile_to_subplans` seam in `run._run_one`, in-process) | **≈1 ms** |
| 4 | saved-blend path end-to-end (`--blend` out to a scratch path, headless Blender 5.3 build + read-back) | **4.22 s (4219 ms)** |

## The bob baseline

**ESTIMATE** — `docs/design/BOB_INTERNALS_2026-12-20.md` carries no
explicit build-time (its L24 names only the 407x/192x-vs-Blender and
4.3x/1.9x-vs-Sculta multiples). The closest measured figure is bob's
own published bench: **2.89 ms per whole run (start + build + save
GLB, 31-part geometric mean)**, from the `github.com/Bndrwe/bob`
README Benchmarks section (bob's upstream `bench/tasks`, shared
4-core machine, fetched 2026-12-22). See `BASELINE.md` for the full
figure table and honesty notes.

## Verdict

Rust spike (task 34) is justified ONLY if our full-run+gate median is
>5x the bob baseline. 5 x 2.89 ms = 14.45 ms; our full-run+gate
median is 164 ms.

**NOT JUSTIFIED (164 ms is not > 14.45 ms).** Task 34 stays parked.
Honest read: Python's pure engine path (parse+compile+run+gates,
variant 1) is ~57x the bob baseline, but it is still only ~0.16 s
total — the cost of a whole `blagent.run` invocation, not the inner
loop a Rust port would rescue. And when the product's real deliverable
counts (variant 4, the saved .blend), the 4.2 s is dominated by
spawning headless Blender (build + read-back), which no Rust port of
the orchestrator removes. No Rust spike on this evidence.
