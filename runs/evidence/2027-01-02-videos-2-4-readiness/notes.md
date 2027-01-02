# Videos 2-4 readiness vs the observation gate (2 Jan 2027, run of card t_95363993)

No GPU run here: the footage does not exist yet (checked 22:20 IST — no video 2-4 on disk;
the walk-named files in the Hermes attachment cache are 32-byte name stubs). This note is
the readiness reading the card asked for, against the gate as it stands in HEAD c70dc2b.
Verified in HEAD: tests/smith/test_observe.py + test_observe_learned.py, 22 passed, fake
model, no GPU.

## The gate the one command emits (observe.py, named constants, provisional 2 Jan)

- residual max per chunk <= 0.05 m (worst chunk's median over the shared frames' points)
- loop gap after closing <= 0.10 m
- jumps = 0 (a step over 6x the median AND over 0.5 m; any one fails)

These are TIGHTER than the internal stitch diagnostics in observe_learned.gates()
(0.10 m / 0.50 m / 2% share) — two layers on purpose: the internal gate reads the stitch,
the one-command gate reads the path the owner walks away with. The room video (video 1)
PASSES the internal gate (median-of-medians 7.6 mm, jumps 1.65%) and FAILS the one-command
gate on its two seam chunks (0.278 m, 0.238 m) and on jumps (36). Both readings are the
designed state: thresholds are provisional and a threshold moves only with a measured run
beside it.

## Lake readiness, item by item

1. Loop closure (the main gate on a closed loop) — READY. close=True is the default;
   the loop is first/last frame image match (7f7e175) and close_loop spreads the
   correction over the path by arc length. The owner's shooting note (start and end at
   the same spot facing the same way) is exactly what the pass needs. CAVEAT: a None loop
   gap does not fail the gate — correct for an open path, wrong for the lake. The runbook
   carries the operational rule: on the lake, "loop None" is read as BROKE.
2. Featureless water and sky — nothing in the code keys on scene content; the gates stay
   geometric, as the owner ruled. The chunk alignment matches by SHARED-FRAME points and
   the loop by image match, so the shoreline, path and trees carry everything. Risk sits
   in the residuals, not in a code change: a stretch where only water and sky are in view
   gives weak points and a larger per-chunk residual. Slow turns (owner's note) keep the
   far shore in view, which is the mitigation.
3. Size — no size constant anywhere in the observe path (verified: chunk/overlap are the
   only scale-like numbers and they are frame counts, not metres).
4. Runtime — 30 min at 10 fps = 18,000 frames = 900 chunks (24/4) x 5.5-7.5 s measured =
   82.5-112.5 min. The card's "about 1.7 h" holds; overnight material confirmed.
5. VRAM — 6.7 GiB per 32-frame chunk measured on the room's 576x1280 portrait frames,
   inside the 7000 MB mapanything tenant with ~0.3 GiB headroom. A different lake
   resolution (e.g. 1080p landscape) changes the per-chunk footprint; if the first chunk
   OOMs, out/chunks/manifest.json shows where and `--chunk 16` is the lever. Per-chunk
   peaks survive a cached rerun.
6. Disk — 18,000 JPEG frames at q2 is a few GB; 499 GB free. No concern.
7. The room's seam-residual failure (chunks 45/48) is the known open fault (card
   t_5451ac95 holds the OSA apply_world end to end; the seam repair itself is the next
   videos' tuning material). Expect the first lake read to FAIL somewhere; the failure is
   the measurement the threshold moves are bought with.

## Verdict

READY TO RUN the moment the lake clip lands. Command is one line, gate is geometric, the
loop pass is the main gate and works by construction on a properly shot closed loop. First
read expected to fail on residual or jumps at the provisional thresholds; each move of a
threshold happens only beside its measured run.
