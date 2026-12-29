# The house file: controls, in one page (30 Dec 2026)

File: `out/room/lab/materials_v45.blend` (the lab; the one to open). Scene `Room`. Frame 120 is the held state.
Blender 5.3 (the modifier inputs are typed properties: `mod.properties.inputs.<identifier>.value`).

## The ground (object `Terrain_Erosion`, Geometry Nodes)
Four inputs, all on the modifier:
- `Freeze Sim` (tick): on = the erosion is frozen at `Hold Frame`; off = the simulation runs on the timeline.
  Leave it ON for any camera or lighting work: nothing on the ground moves with the frame.
- `Hold Frame` (int): the erosion state you want. Change it, then step one frame forward and back (or scrub): the
  handler saved in this .blend re-takes the two snapshots at that frame. That is the whole operation.
- `Frozen State` (mesh object): the terrain mesh at `Hold Frame` (3,721 vertices). `Frozen Droplets` (points object):
  the 20,000 droplet points at that frame. Both proxies are hidden in the outliner; do not delete them.
- The scatter (pebbles, stones, grass) stays live instances on the frozen points: 0.13M faces instead of 2.1M.
Proven: `out/room/gate/hold_proof2/` (frames 1, 30, 150: mesh, faces and all 41,361 instance positions identical).
Baking: the viewport bakes when you press Bake on the Simulation zone; a background render never bakes, it only steps
frame by frame. So bake in the viewport once, then hold.

## The wood (20 members: steps, posts, decks, floors, beams, door, rails)
Each member carries three modifiers at the end of its stack: `WW sub` (simple subdivision), `WW bev` (6 to 8 mm
arris), `WW wear` (the group `BL_WoodWear`). The wear group's inputs, per member, on its modifier:
- `Amp mm` (1.2 to 2): fine grain ridges. `Warp mm` (6 to 12) and `Warp Scale` (3 to 8): the cup and twist.
- `Grain` (0 x, 1 y, 2 z): the fibre direction. Checks open across it at the ends.
- `End Zone m` (0.06): how far from a fibre end the checks and tears live. `End Amp mm` (0 to 4): the check depth.
- `Splinters` (1) and `Splinter Len mm` (30): the fibre wedges standing at the tear-outs.
- `Material`: the member's own material, given to the wedges and the torn caps.
The torn ends are static: no Scene Time, no simulation, nothing of the timeline. Cost: 56k faces for the whole pass.
Materials: `own_wood_v`, `own_wood_x`, `own_deck_grey`, each with the frame `grounding: bleach, valleys, algae, checks,
damp, polish, colour patches, roughness, coat`. Every modifier input edit in Python needs `obj.update_tag()`.

## Cost law (owner, 29 Dec)
Every pass reports evaluated faces and object count before any render; ceiling 1M for the house. The file stands at
1.44M evaluated faces (warn over 10M, fail over 30M in `scripts/visual_gate.py`). Stones are GN instances of at most 20
candidate meshes; relief goes in the shader or on the GN's existing vertices, never subdivision on a GN output.

## Renders
`PYTHONPATH=src .venv/bin/python scripts/visual_gate.py --variants materials_v45 --views stairs_close,stairs_detail,stairs_rail --spp 64 --res 1280x720 --res2x --device CUDA --keep-model --no-llm`
Views: `stairs_close` (4 m, front left), `stairs_detail` (standing before the flight, eyes 1.55 m, 1.8 m from the first
step, looking down 29 deg: a close-up is taken by walking closer, never from under or inside the stair), `stairs_rail`
(beside the rail side, 1.4 m). Outputs under `out/room/gate/_batch_*/<variant>/`.

## Backups (minimum)
`~/.hermes/cache/scratch/keep/lab_cheap_hold.blend` (before the wear), `keep/lab_before_colours.blend` (wear and hold,
before the colour pass). Nothing else is kept.
