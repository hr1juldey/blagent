# What stands across the models (27 Dec 2026, 01:40): Bonsai 2.5 27B (the harness's engine) against GLM (the driver)

Same twelve key frames of the medieval house video, one question each (the part worked on, the stage, the view,
the grid, whether the whole house is visible, what is new). No pointing in the question.

| t | Bonsai | the driver | stands? |
|---|--------|-----------|---------|
| 5:30 | roof/walls, texture stage, "applied medieval wood and stone texture" | first block: a cube with the atlas texture | yes (stage), part loose |
| 9:00 | wood post / stone wall, walls, "duplicated wood post" | plank deck on stone footings, posts | yes |
| 11:00 | porch floor / porch beam, texture, "UV mapping for porch elements" | wall frame: posts, plates, a beam | part yes, stage differs |
| 16:00 | roof / walls, roof, "added roof beams" | gable truss | yes |
| 18:30 | roof beams / plaster, roof, "added roof beam" | roof boards on the rafters | yes |
| 19:30 | roof / plaster, roof, "roof shingles and plaster texture" | shingled roof planes | yes |
| 23:00 | roof / porch, roof, three-quarter, whole house visible | HERO: the whole house, three-quarter | yes |
| 27:30 | chimney / roof, "stone texture to chimney" | chimney raised through the roof | yes |
| 31:00 | roof / staircase, "wooden staircase added to roof" | ladder leaning on the roof | near (a ladder read as a staircase) |
| 32:30 | barrels, props, "placed a barrel" | barrels and a crate | yes |
| 33:00 | ladder / door, props, close-up, "ladder placed against wall" | ladder close-up | yes |
| 33:30 | ground / porch, ground, "ground texture applied" | ground patch | yes |

Reading: 11 of 12 agree on the part and the stage at the blockout's level of detail; views right in 12 of 12.
Bonsai answered in 15 s a frame. Pointing is where it fails (the other session's benchmark on the harness's own
cards: 3 of 6, the pixel-pointing cards off by 36 to 415 px, reasoning does not repair it). So the division that
stands: code points (the before-and-after difference, or the driver), the engine names and relates, the harness
checks the schema and the placement.

Also measured tonight: the before-and-after difference isolates a part only in the solid-mode viewport (the first
twelve minutes: boxes of 300 to 500 px at 5:45, 6:55, 7:35); once the viewport is path-traced (from 12:00) the
progressive renderer re-noises the whole frame and the difference finds the frame, not the part (33 of 48 stages
also have the camera moved). For the rendered-mode stages the boxes come from the driver or from the stage's own
camera.

## The engine's kinds on the driver's loose boxes (02:40, through the harness's own model class, models.OpenAI)

Each of the eight pointed boxes of the hero-frame blockout cropped with a 30 px margin and offered the harness's real
family names (block, roof, slab, panel, drum, stairs, rod, tube, sheet, table) with their meanings.

| item | the driver | the engine | its name | confidence |
|------|-----------|------------|----------|------------|
| deck | block | stairs | wooden staircase | 0.95 |
| front_wall | block | panel | wooden door | 0.95 |
| left_wall | block | panel | door panel | 0.65 |
| gable_wall | block | roof | gabled roof | 0.95 |
| porch_wall | block | stairs | stone staircase | 0.95 |
| post_near | block | stairs | stone staircase | 0.95 |
| post_far | block | panel | wooden door panel | 0.65 |
| roof | roof | roof | shingled roof | 0.95 |

Agreement on the family: 1 of 8, at 1.0 to 1.6 s a card, and overconfident while wrong. On the 22 tight code-found
crops (the before-and-after difference of the solid-mode stages) the same engine named the kinds right in about 18.
The reading: the crop's tightness decides the engine's reliability, not its knowledge. A loose box holds several
things (the deck with the porch steps, the wall with its windows) and the engine picks the most salient one with
confidence 0.95. So the engine's cards must be pointed by code, tightly; the driver's boxes are for the driver.
