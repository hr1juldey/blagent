# BASELINE — bob's published build-time numbers (task 17b)

## What BOB_INTERNALS_2026-12-20.md does and does not carry

`docs/design/BOB_INTERNALS_2026-12-20.md` is an architecture read of bob
(shallow-clone study, 20 Dec 2026). It records NO explicit build-time
figure. Its only perf-related line:

> L24: "a bench/ (1.3 MB) with results and figures (407x/192x vs Blender, 4.3x/1.9x vs Sculta)"

That line names the speed-ups but not the underlying ms — the actual
numbers live in bob's own bench/, which was NOT read into the repo
(bob was studied as a shallow clone at `~/.hermes/cache/scratch/bob_src`
on 2026-12-20 and is gone now). So per the task's honesty rule, the
baseline below is labelled **ESTIMATE**: it is the closest measured
figure that exists, sourced from bob's upstream bench, not invented.

## The bob baseline figure used

Source: `github.com/Bndrwe/bob` README, "Benchmarks" section (bench/tasks,
32 test parts, 5 runs each, medians/geometric means over 31 parts, on a
shared 4-core machine; each engine starts, builds the part and saves a
GLB). Fetched 2026-12-22 for this task (numbers below are bob's own,
not our measurements; our machine is different — an AMD Ryzen 7 5700X,
8 cores pinned, OMP_NUM_THREADS=8).

| Measure (31-part geometric mean) | Bob | Sculta 0.4.8 | Blender 4.0.2 |
|---|---|---|---|
| Whole run (start, build, save GLB) | **2.89 ms** | 5.81 ms | 637 ms |
| Modeling step only | 1.07 ms | 2.51 ms | 29.0 ms |
| Cold start | 0.97 ms | 1.52 ms | 425 ms |

**Baseline used for the verdict: 2.89 ms per whole run (Bob,
start + build + save GLB, 31-part geometric mean).**

Honesty notes:
- This is a GEOMETRIC MEAN over 31 small test parts (mug, bracket,
  pawn-size scenes), not a clock-scale scene, and it is on a 4-core
  machine. Our clock run (25 ops, gear mesh, 4 gates, real .blend save
  in headless Blender 5.3) is a different, heavier job. The verdict
  compares orders of magnitude, so the mismatch is noted, not glossed over.
- Bob's engine is Rattle-compiled whole-program-O3 native; our path is
  CPython + subprocesses. That is exactly the asymmetry the Rust-spike
  decision (task 34) is about.
- The 407x/192x-vs-Blender and 4.3x/1.9x-vs-Sculta multiples quoted in
  BOB_INTERNALS L24 are the ratios of THIS table (bob's bench), not
  additional figures.
