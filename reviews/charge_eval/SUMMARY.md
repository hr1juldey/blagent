# Charge CC0 Evaluation — First 2 Assets (Task 28)

Source: https://cdn.extensions.blender.org/asset-libraries/charge/
Reader: `blagent.eido.reader.read_blend` (blender -b --factory-startup, OMP_NUM_THREADS=8)

## Expressibility Fraction

| Asset            | Expressible / Total | Fraction | Verb mapping                                    |
|------------------|:-------------------:|:--------:|-------------------------------------------------|
| water_tank.blend | 0 / 3               | 0.0%     | All 3 meshes are GN-driven (Auto Smooth + store_attributes + 12 node groups); catalog cannot express GN objects |
| wired_spool.blend| 0 / 2               | 0.0%     | Both meshes have GN modifiers (Auto Smooth / store_attributes.032); no plain primitives, curves, empties, armatures, cameras, or materials in the top-level object set |

**Finding:** Both hard-surface CC0 assets are 100% GN-driven. The current dense verb catalog (37-verb P0 + task-27 additions: mesh/curve/empty/armature/camera/material/box/cylinder/sphere) has zero coverage of Geometry Nodes objects. The expressibility fraction for production Blender extension library assets is 0% — task 32's 57-file sweep will build on this as the baseline.
