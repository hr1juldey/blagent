# Charge CC0 57-File Sweep — Expressibility Distribution (Task 32)

Source: https://cdn.extensions.blender.org/asset-libraries/charge/
Reader: `blagent.eido.reader.read_blend` (blender -b --factory-startup, OMP_NUM_THREADS=8)
Sweep driver: `census_dump.py` — per-object GN-modifier census in-process via bpy

## Summary

1. **28 of 57 files are 0% expressible** (21 with objects, all GN-driven; 7 with 0 objects — material-only or library files, denoted 0/0).
2. **Top-5 GN group names by file count** (the inventory task 19b must close): `Auto Smooth` (44 files), `store_attributes` (29 files), `store_attributes.001` (3 files), `store_attributes.004` (2 files), `FX-lightning_volume` (1 files).
3. **Two most-narratable files** (highest expressibility fraction): `Charge_Assets_Scrapyard_Metal_Chains.blend` (1/1 = 100%) and `Charge_Assets_Scrapyard_Metal_Corrugated_Panels.blend` (23/23 = 100%) — both 100% expressible, i.e. entirely plain meshes/empties with no GN modifiers.

## Spot-check vs Task 28

| File | Task-28 | Sweep | Match |
|------|---------|-------|-------|
| water_tank.blend | 0/3 | 0/3 | ✔ |
| wired_spool.blend | 0/2 | 0/2 | ✔ |

## Full 57-File Table

| File | Total Objects | Expressible | Fraction | GN Groups (distinct) |
|------|:------------:|:-----------:|:--------:|---------------------|
| `Charge_Assets_FX.blend` | 36 | 6 | 16.7% | Auto Smooth;FX-lightning_volume;GE-projectile_trajectories;GE-projectile_trajectories.001;GE-projectile_trajectories.... |
| `Charge_Assets_Geometry_Nodes.blend` | 4 | 0 | 0.0% | GN-grated_floor;GN-pipe_generator;GN-wooden_floor;Smooth by Angle;cable_ceiling |
| `Charge_Assets_Industrial.blend` | 116 | 84 | 72.4% | Auto Smooth;Geometry Nodes.001;Geometry Nodes.002;store_attributes.017;store_attributes.021 |
| `Charge_Assets_Industrial_Factory.blend` | 124 | 56 | 45.2% | Auto Smooth;radial_bolts;store_attributes;store_attributes.008;store_attributes.015 |
| `Charge_Assets_Industrial_Factory_Bots.blend` | 251 | 124 | 49.4% | Auto Smooth;store_attributes.011;store_attributes.012;store_attributes.013;store_attributes.014 |
| `Charge_Assets_Industrial_Factory_Conveyor.blend` | 107 | 49 | 45.8% | Auto Smooth;store_attributes.006;store_attributes.009;store_attributes.010 |
| `Charge_Assets_Industrial_Factory_Tech_Panels.blend` | 9 | 5 | 55.6% | Auto Smooth |
| `Charge_Assets_Industrial_Factory_Walkways.blend` | 68 | 39 | 57.4% | Auto Smooth;store_attributes.005 |
| `Charge_Assets_Industrial_Infrastructure_Assembled_Infrastructure.blend` | 176 | 97 | 55.1% | Auto Smooth;Auto Smooth.002;store_attributes;store_attributes.026 |
| `Charge_Assets_Industrial_Infrastructure_Metal_Liquids_Large.blend` | 27 | 15 | 55.6% | Auto Smooth;store_attributes |
| `Charge_Assets_Industrial_Infrastructure_Metal_Liquids_Medium.blend` | 27 | 15 | 55.6% | Auto Smooth;store_attributes |
| `Charge_Assets_Industrial_Infrastructure_Metal_Liquids_Small.blend` | 26 | 14 | 53.8% | Auto Smooth;store_attributes |
| `Charge_Assets_Industrial_Infrastructure_Metal_Liquids_Valves.blend` | 31 | 7 | 22.6% | Auto Smooth;store_attributes |
| `Charge_Assets_Industrial_Infrastructure_Metal_Ventilation.blend` | 36 | 11 | 30.6% | Auto Smooth |
| `Charge_Assets_Materials.blend` | 0 | 0 | 0/0 | (none) |
| `Charge_Assets_Materials_Concrete.blend` | 0 | 0 | 0/0 | (none) |
| `Charge_Assets_Materials_Metals.blend` | 0 | 0 | 0/0 | (none) |
| `Charge_Assets_Materials_Plastic.blend` | 0 | 0 | 0/0 | (none) |
| `Charge_Assets_Materials_Wood.blend` | 0 | 0 | 0/0 | (none) |
| `Charge_Assets_Scrapyard.blend` | 20 | 4 | 20.0% | Auto Smooth;store_attributes;store_attributes.018 |
| `Charge_Assets_Scrapyard_Assembled.blend` | 205 | 153 | 74.6% | Auto Smooth;store_attributes;store_attributes.002;store_attributes.019 |
| `Charge_Assets_Scrapyard_Assembled_Exterior.blend` | 741 | 564 | 76.1% | Auto Smooth;Auto Smooth.001;noise_displacement.002;store_attributes;store_attributes.004;store_attributes.020;store_a... |
| `Charge_Assets_Scrapyard_Assembled_Interior.blend` | 132 | 65 | 49.2% | Auto Smooth;store_attributes;store_attributes.004;store_attributes.007;store_attributes.025;store_attributes.034 |
| `Charge_Assets_Scrapyard_Cardboard.blend` | 2 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Cloth.blend` | 3 | 1 | 33.3% | store_attributes |
| `Charge_Assets_Scrapyard_Concrete.blend` | 158 | 13 | 8.2% | Auto Smooth |
| `Charge_Assets_Scrapyard_Metal.blend` | 21 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Metal_Buckets.blend` | 4 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Metal_Chains.blend` | 1 | 1 | 100.0% | (none) |
| `Charge_Assets_Scrapyard_Metal_Container_Panels.blend` | 6 | 0 | 0.0% | Auto Smooth |
| `Charge_Assets_Scrapyard_Metal_Corrugated_Panels.blend` | 23 | 23 | 100.0% | (none) |
| `Charge_Assets_Scrapyard_Metal_Drums.blend` | 6 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Metal_Girders.blend` | 10 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Metal_Junk.blend` | 29 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Metal_Silo_Panels.blend` | 9 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Organic.blend` | 82 | 71 | 86.6% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Plastic.blend` | 2 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Plastic_Barrels.blend` | 28 | 0 | 0.0% | Auto Smooth |
| `Charge_Assets_Scrapyard_Plastic_Bottles.blend` | 10 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Plastic_Container.blend` | 6 | 2 | 33.3% | store_attributes |
| `Charge_Assets_Scrapyard_Plastic_Crates.blend` | 10 | 1 | 10.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Plastic_Shelf.blend` | 2 | 0 | 0.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Plastic_Tarp.blend` | 5 | 0 | 0.0% | store_attributes |
| `Charge_Assets_Scrapyard_Wheels.blend` | 20 | 5 | 25.0% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Wood_Beams.blend` | 6 | 0 | 0.0% | Auto Smooth |
| `Charge_Assets_Scrapyard_Wood_Decor.blend` | 12 | 4 | 33.3% | Auto Smooth;store_attributes |
| `Charge_Assets_Scrapyard_Wood_Pallets.blend` | 265 | 237 | 89.4% | Auto Smooth |
| `Charge_Assets_Scrapyard_Wood_Plywood_Panels.blend` | 6 | 0 | 0.0% | Auto Smooth |
| `Charge_Assets_Scrapyard_Wood_Sticks.blend` | 6 | 0 | 0.0% | Auto Smooth |
| `Charge_Assets_Tools.blend` | 179 | 60 | 33.5% | Auto Smooth;Geometry Nodes.003;hair_thickness;noise_displacement;store_attributes;store_attributes.001;store_attribut... |
| `Charge_Assets_Tools_Hammers.blend` | 7 | 0 | 0.0% | Auto Smooth;store_attributes.001 |
| `Charge_Assets_Tools_Screwdrivers.blend` | 5 | 0 | 0.0% | Auto Smooth;store_attributes.001 |
| `M-guards_chair_meshing.blend` | 0 | 0 | 0/0 | (none) |
| `cardboard.blend` | 0 | 0 | 0/0 | (none) |
| `drying_rack.blend` | 18 | 13 | 72.2% | Auto Smooth |
| `water_tank.blend` | 3 | 0 | 0.0% | Auto Smooth;store_attributes |
| `wired_spool.blend` | 2 | 0 | 0.0% | Auto Smooth;store_attributes.032 |

## Notes

- `Fraction` column shows 0/0 for files with no objects (material-only libraries); these are included in the 0%-expressible count.
- GN group names are deduplicated per file; `;`-joined in the table column.
- The 5 `Charge_Assets_Materials*` files and `M-guards_chair_meshing.blend` and `cardboard.blend` have 0 objects — they carry only materials/node-groups, not meshes/curves/empties.
- `Charge_Assets_Scrapyard_Metal_Chains.blend` has a single MESH object with no GN modifiers (the 4 node_groups_total are orphaned/unassigned groups).
- Schema: manifests match task-28 exactly; `expressibility.total_top_level_objects` = total object count (all objects, not just top-level), matching task-28's convention.
- CRASH rows: 0 — all 57 files processed successfully on first attempt.
- Suite state as found: 214 passed, 0 failed (confirmed before writing any manifest).
