# I10: cost in seconds at the harness's camera (1080p, 8 samples)

CPU fixed at 8 of 16 threads; GPU OptiX (RTX 3060 12 GB). Seconds are the minimum of five
timed renders after a warmup (the least-contended run; this box is shared), the render
operator alone (the EXR write and read are excluded).

| cost | layers | CPU s | GPU s |
|---|---|---|---|
| 10 | 1 | 3.933 | 0.676 |
| 15 | 2 | 4.598 | 0.716 |
| 20 | 3 | 5.291 | 0.758 |
| 25 | 4 | 5.967 | 0.794 |
| 30 | 5 | 6.652 | 0.835 |
| 35 | 4 | 7.836 | 0.810 |
| 40 | 2 | 8.309 | 0.766 |

## cpu
- by COST: 0.1498 s per unit, intercept 2.3393 s, R2 = 0.9923
- by LAYERS: 0.5279 s per layer, intercept 4.5 s, R2 = 0.2113
- **40 units = 8.33 s** (10.8 budget-material frames per 90 s cycle)
- verdict: PASS: R2 above 0.8, the units predict time

## gpu
- by COST: 0.0038 s per unit, intercept 0.6696 s, R2 = 0.5635
- by LAYERS: 0.0366 s per layer, intercept 0.6551 s, R2 = 0.8898
- **40 units = 0.822 s** (109.5 budget-material frames per 90 s cycle)
- verdict: FALLS SHORT: the units do not predict time; the blend-group chain (the layer count) does, R2 0.8898 by layers against 0.5635 by cost
