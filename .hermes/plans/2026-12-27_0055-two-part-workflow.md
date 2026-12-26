# Plan, revised 27 Dec 2026 00:55: two parts, a part is a collection of cards, the small model takes the grunt work

Owner's words that bind this revision: "the workflow splits into two parts ... grey boxing and blockout where none
of the assets have to be accurate but most of the assets have to be placed accurately at their own place using
primitives and boxes ... later replaced with their own geometry node constructions ... one by one ... in a parallel
linked scene"; "the Ninifer repo that contains the ternary bonsai model takes up the whole grunt work ... that will
also prove that smaller models can work on this and if it doesn't work you take over"; "each part is not a card,
each part is a collection of cards because each part needs to be built properly, then only it can be managed";
"the stairwell is not retired ... it is just another scene ... what I want to see is: is it overfitting for that
specific scene, or can it solve for other scenes based on the data I input". Supersedes sections C and D of
2026-12-27_0040-asset-from-build-video.md; A and B stand.

## The question everything serves

Scene one is the stairwell (one photograph). Scene two is the medieval house (a 34 minute build video). The harness
is not overfit if the SAME path (cards, solver, gates, build, compare) produces both from the data alone, with no
scene-specific code: the stairwell's detectors (alcove, landing, flank opening) are features of a room and are
simply not asked of an asset. Whatever is written for scene two must be a parameter or a mode, never a special case.

## Part 1: the blockout (placement accurate, geometry approximate)

Output: every part of the house as a named primitive (box, cylinder, tube, stairs, panel) standing within about
0.1 to 0.25 m of where the video puts it, with the right size, in collections by assembly group (footings, deck,
frame, walls, roof, porch, chimney, props, ground), rendered beside the hero frame.

A part is a collection of cards. Each family has its card set, and a part is "managed" only when every card of
its set is answered:

1. post, footing, plate, stud, brace, panel (box family): WHERE (box in a hero frame), STANDS_ON, SIZE (from
   the grid or a detail frame), STAGE (which step of the video).
2. door, window (panel family): WHERE, IN_WHICH_WALL, SIZE, STAGE.
3. roof (new family or two rotated boxes): RIDGE line, EAVE lines, STANDS_ON (the plates), STAGE.
4. stairs (porch steps): WHERE, DIRECTION (down toward), RISERS (counted on a detail frame), STAGE.
5. barrel, crate, ladder (cylinder, box, tube): WHERE, COUNT, STANDS_ON, STAGE.

Who does what:

1. Code finds: the frame index (stage frames, hero frames, detail frames), each new part's pixels (the difference
   between a stage's before and after), its box, the grid's pixel-per-metre and the camera.
2. Bonsai (Ternary Bonsai 2.5 27B, served on 8188, image input verified tonight: it read the 23:00 frame right)
   answers the cards: on the crop, the kind, the name, what it stands on, the direction; over the card set, the
   grouping into parts. It is asked small typed questions only and never builds anything.
3. The harness checks every answer as it does for a human's: schema, the box inside the frame, the placement
   solved physically, the gates. A card Bonsai fails twice is mine, and the failure is recorded with its cause.
4. I verify by looking at the render beside the hero frame; numbers first, then the picture.

## Part 2: the constructions (geometry accurate), one part at a time, on demand

1. Each primitive of the blockout carries its measured box (position, size, stage, detail frames).
2. For a part chosen by the owner, its geometry-node construction is built from its detail frames (the truss from
   16:30, the door from 23:30, the chimney from 28:30, the barrel from 31:30), as a library asset with the
   blockout's numbers as its parameters.
3. In a parallel linked scene the construction is linked and swapped for its primitive at the same box; the
   render beside the detail frame is the check. One part per pass; the other parts stay primitives.
4. This part is mine (or a stronger model) with the harness's families and gates; Bonsai is not asked here.

## Order and times

1. B, the frame pack (about 30 min, no Blender): frames at 1080p, index with sources and pixel-per-metre, a page
   in the owner's Firefox. Index into docs, frames local.
2. Asset mode (small: no room solve, ground z = 0 at the grid's scale, camera from the hero's grid) and the card
   sets per family with the "part = collection" record. Bonsai wired as a card backend (openai-compatible on
   8188). About 60 min.
3. The blockout run with Bonsai answering: the house as primitives, one render beside the hero. About 30 min.
   This is the first reading on the overfitting question.
4. The owner looks. Then Part 2, one part at a time, as he chooses.

## Known facts and risks

1. Bonsai's server hung at model_loading on 25 Dec (unresolved then); tonight it serves. A bare text prompt came
   back empty once; image cards answer. If it falls silent mid-run, the run pauses at that card and says so.
2. The GPU is 12 GB and Bonsai holds 11.7 GB of it: nothing else goes on the card while it serves (no OptiX
   renders during the card loop; the blockout renders after, or on CPU).
3. The roof family does not exist; the first pass may build it as two rotated boxes if the builder allows a
   rotation, else as a flat slab marked "roof: shape pending" so the blockout is not held by it.
4. The floor grid is 1 m a cell: positions are good to about half a cell unless a detail frame gives better.
