# Weathering causality in the part's own frame: wall_z, panel_v, h_above_sill, d_frame, d_under_beam

Water, rot and loss have causes relative to the part they sit on: the sill beam above, the frame around, the ground
below. A world-Z band is blind to that. Measured evidence: a house whose upper storey stood on stilts with its surface
beginning at 2.4 m, above every world band 1.40..2.30 m, so the base-loss, wattle and damp layers evaluated to zero there
while the streaks (placed at world 2.45..3.70 m) painted the middle of its wall. The frame must come from the part itself.
The rule holds for any part that is repeated or elevated: an upper storey, a stilt, a footing on a slope, a rail.

## Rules

1. **A height band is written in the part's own frame: cause `walllow` (the attribute `wall_z`, metres above the part's
   own base) and placement axis `wallz`; never cause `low` (world z) and never a placement on x, y or z.** Fault: a part
   above or below the band never weathers (measured: an upper storey with zero base losses). Gate `G_CAUSALITY_FRAME`
   (WORLD_Z_BAND; the row lists every offending layer). Apply: `cause='walllow', cause_lo=0.0, cause_hi=0.70` for
   base losses, `placement={'axis': 'wallz', 'lo': 1.10, 'hi': 2.35}` for the under-edge streaks of a 2.3 m part.
2. **Every part that wears a height-banded material carries the POINT attributes `wall_z` and `wall_h`** (metres;
   `wall_z` = Position.z - the geometry's bounding-box min z, `wall_h` = max - min; the frame group appended after the
   part's own nodes). Fault: `walllow` reads 0 everywhere and the claim does nothing, silently. Gate `G_WALL_FRAME`
   (`WALL_FRAME_ATTRS`; scene `{'walls': [{'name', 'attrs': ['wall_z', 'wall_h'], ...}]}`; no parts: not applicable).
3. **Test every band against the worst part: the share of the band that lands on each part must be above 0.** A world
   band 1.40..1.95 m against a part at 2.40..4.70 m lands on 0 percent. Gate `G_CAUSE_REACH` (CAUSE_BLIND; the scene's
   parts carry `base_z` and `height`; a part-local band is read against 0..height).
4. **Four panel attributes carry the mechanics: `panel_v` in 0..1 (0 at the sill beam top, 1 at the top plate),
   `h_above_sill` in metres (z - z_sill_top), `d_frame` in metres (Geometry Proximity to the surrounding frame and the
   opening frames, on a panel subdivided to 15..20 mm first), `d_under_beam` in metres (a raycast +Z from the panel
   point + 0.015 m along the normal against the members above, max 1.2 m).** Fault: streaks and rot with no drip line.
   Gate `G_UPPER_STOREY` reads the result on an elevated part: min `h_above_sill` < 0.02 m (NO_SILL_FRAME) and the
   share of its area under a perimeter/sill weathering mask > 0.5 inside 0.08..0.22 (UPPER_STOREY_BLIND; it was 0.000).
5. **The perimeter shrinkage gap: `M_perim = smoothstep(0.018, 0.002, d_frame + 0.008 x (noise(p x 18, d 3) - 0.5))`
   drives height -6 mm, colour #1e1914 (linear Y 0.012), roughness 0.95.** Fault: a clean CG seam where a skin meets
   its frame. Gate `G_UPPER_STOREY` (the weathered share counts it).
6. **Sill splash and standing-water rot above EVERY horizontal member, upper parts included:
   `M_sill_rot = exp(-h_above_sill / 0.14 m) x smoothstep(0.42, 0.58, F_fracture(p))`.** Fault: base losses only at
   the literal base. Gate `G_CAUSALITY_FRAME` (the band is `walllow`, not `low`).
7. **Drip streaks hang under edges, not in a Z band: nucleation `W_drip(u) = pow(noise_1D(u x 4.5, d 4, r 0.7), 2.2)`
   along the edge (about 20 percent duty), decay length `L_drip = 0.12 + 0.65 x W_drip` m, mask
   `M_streak = smoothstep(0.35, 0.75, exp(-d_under_beam / L_drip) x (0.6 + 0.4 x noise((u x 22, d_under_beam x 2.5), d 4,
   r 0.65)))`.** Fault: comb teeth along the whole surface (lesson 06 measures them). Gate `G_STREAK_PERIODICITY`.

## How to apply

- A claim with a height band goes through `sg.run_claim(claim, scene)` where `scene['walls']` lists the parts that
  wear it with their `base_z`, `height` and `attrs`; `G_CAUSALITY_FRAME` names the layers to rewrite, `G_CAUSE_REACH`
  names the part each band misses, `G_WALL_FRAME` names the parts missing the attributes.
- Building a storey, a stilt or a footing: append the frame group to the part before its material reads `wall_z`, then
  probe the evaluated mesh (`min h_above_sill`, the weathered share) into `sg.upper_storey(stats)`.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_CAUSALITY_FRAME or G_CAUSE_REACH or G_WALL_FRAME or G_UPPER_STOREY"

## Sources

- The consult on the lime renders, fault 4 and section 2B (panel-local coordinates, the timber-proximity field, the drip mask).
- The v27 weathering pass (weather_v27, materials-lab line): cause `walllow`, placement `wallz`, the BL_PanelLocal group.
