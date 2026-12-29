# Weathered outdoor wood: the rules, from the owner's reference video (29 Dec 2026)

Source: "Outside Stairs - Restoration part 2" (Manor Wood, https://www.youtube.com/watch?v=n0EvDvbshPc, 2:14), 33 frames taken
from the owner's Firefox about every 3 s of playback (sheets in `~/.hermes/cache/scratch/frames/sheet_*.png`). The owner's word:
this is not only for the staircase; ALL the woodwork is missing these details. Colours may vary, placement may vary, the
physics does not: the same things happen in the same places for the same reasons. This file is the translation.

## What the video shows (evidence)

| frames | what happens |
|---|---|
| a00, a01, a09, c08 | tread faces at 10 to 20 cm: silver-grey earlywood worn down, the latewood standing in ridges 1 to 2 mm proud, dark grey-brown in the valleys; broad dark stains where water sat |
| a02 | a board end: a long shallow split along the grain at the end (end check), grain opened |
| a06 | a hand on a tread: a round dark NAIL HOLE, edges slightly crushed, a check running from it |
| a07 | a hand lifting a tread: the underside and the fibres CRUSHED AND SPLIT along the nail line |
| a08, c04, c05 | treads from below and the side: nosings rounded by feet, sides dark grey, up faces green with algae, old nail heads dark with rust stains |
| a10, b00, b01 | knots with splits running out of them; a check 3 to 5 mm wide along the grain, dark inside, lips rounded by rain |
| b02, b03, b04, b05 | a handrail and stringers planed FRESH (pale, sharp arrises) beside weathered grey boards; green algae on every up-facing weathered surface |
| b08, b09, b10, b11, c00, c03, c06, c07 | the whole flight: half the treads fresh, half weathered; stringers and posts dark grey; the brick wall behind; a blue tarp under |
| b06 | under the stair: dark, damp, shadowed wood, darker than anything in the sun |

## The physics, in words

1. Sun and rain remove the earlywood first (it is softer): the surface becomes ridges along the grain. Every weathered face
   has them, at 1 to 4 mm spacing; the colour is silver-grey on top, dark grey-brown in the valleys.
2. Water sits on up faces and runs off edges: algae (green, a thin film) on the up faces, the driest and most sun-bleached
   silver on the top arris of a rail, the darkest on the undersides and in the sheltered joints.
3. Checks run ALONG the grain: at board ends (end checks), out of knots, and where a board is held (at nails). A check is
   dark inside, its lips rounded, 1 to 5 mm wide, up to the board's depth.
4. Nailing: two nails a board end, over the bearing. Around each: a shallow crushed ring, the fibres split along the grain
   from the head; the head sits dark with a rust stain bleeding a few cm down the grain; old holes are round, dark, slightly
   crushed at the rim. Lifting a board tears the fibres along the nail line.
5. Wear by use: nosings and hand-height arrises rounded and slightly polished (darker, smoother); everything out of reach
   keeps its weathering sharp.
6. Damp: wood within 30 cm of the ground or under a stair is darker, greyer-brown, with rot at the ground contact; the
   splash line is a hard edge.
7. Fresh wood is the exception: pale, sharp, clean, and it is what makes the weathered wood read as old.

## Translated to our house (every wood element)

| element | what happened to it | rule |
|---|---|---|
| stair treads (`steps`, Stair GN) | feet, rain, two nails at each end over the stringers | nosings rounded (a 5 to 10 mm worn bevel on the front arris); algae green on the up faces only (world normal z > 0.5); latewood ridges along the run; two nail heads at each end (dark, rust stain 3 cm down the grain, a crushed ring); end checks from both ends, 1 to 3 mm, along the grain; the lowest treads darker with the splash band |
| stringers, posts (`post1-3`, the Stair stringers) | vertical weathering, hand contact on posts | vertical silvering with ridges along z; algae on the up-facing tops; the ground contact (z < 0.3) dark brown with rot; the arris at hand height (z 0.9 to 1.2) rounded and polished darker |
| handrails | hands and sun | the top arris rounded and darker-polished; checks along the run; the underside dark |
| deck planks (`P_plank_side_deck_f5`, `P_plank_porch_deck_f5`, `Planks` + `Wood`) | rain and sun, screwed at each joist | ridges along the plank; algae in the gaps and the low spots; a screw pair at every joist crossing (crushed ring, rust); end checks; the plank ends silvered and split; the deck edge rounded by feet |
| floor planks indoors (`P_plank_floor_*`) | feet only, sheltered | no algae, no silvering: the latewood ridges remain, a soft polish on the walk line, nail heads dark without rust, a few end checks |
| beams, ridge (`P_ridge_*`, `own_wood_x`) | sun above, damp below | the top silvered, the underside dark; checks along the length, deep at the ends; knots with splits; nail heads where two members meet |
| timber in the gables (`Wood` on `*_roof_gable`) | sun and rain | as the beams; arrises at the eave rounded |

## Where each rule lives (cost law: no added faces unless they are the silhouette)

1. Geometry, once, on the candidates: the worn nosing and arris (a bevel with noise, applied), the end checks (a shallow
   boolean groove or a displaced seam at the ends), the nail ring (a 4 mm dent). These are silhouettes and contact shadows.
2. Geometry nodes, on the existing vertices (Set Position): the latewood ridges (a noise stretched along the grain, 1 mm),
   the sag of old boards.
3. Shader: the silver-grey with dark valleys (the ridge pattern drives the colour), algae on up faces, rust stains, the
   damp darkening, the polish at hand height, the checks' dark interiors (a voronoi seam mask along the grain).
4. Candidates and instances: a dozen weathered variants and two fresh ones, instanced with the field, so no two treads match.

Numbers: ridges 1 to 4 mm apart, 0.5 to 1.5 mm deep; checks 1 to 5 mm wide; nosing wear 5 to 10 mm radius; algae only
where world normal z > 0.5 and within 1.5 m of the ground or in shade; rust stain 3 cm; hand polish between 0.9 and 1.2 m;
splash band the lowest 0.3 m.
