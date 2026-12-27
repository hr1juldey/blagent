# The room in Blender: the next pull request (plan, 27 Dec 2026)

## Goal
The interaction Nock3D proved today, inside an OPEN Blender file: the owner presses a part and writes what to change; an
agent (a model in the seat) changes only that; the viewport redraws at once; the parts are an indexed library of
parametric geometry-node assets; the reference (the camera from the grid, pixels to metres) stays Hitch's.

## What made it easy today (measured, not opinionated)
1. Declaration, not inference. A part SAYS where it is and how big; nothing solves it. Build 0.25 s (Nock3D) against
   3 min (a Blender solve plus a Cycles render). The metres came ONCE from the reference (Claude's 16 parts); everything
   after was expression.
2. The loop was seconds. Check 1 s; a save redrawn at once. Every fault today was found by the owner's eye and fixed in
   one line of one template: a tilt sign, a row's start offset, a stringer's turn axis, a rail's height.
3. The picture was the judge. No score, no gate in the loop; the owner looked, named the fault, the loop fixed that.
4. Templates with parameters. Once a tiled slope existed, a roof took 82 rows from four numbers (width, height, overlap,
   colour). Without a template the engine declined three times ("I do not have the geometry for the tiles").
5. Faults were local. A fault lived in one template line, never in a solver or a chain of refusals.
6. Materials by name or colour, from the frame (sampled medians), not from a library's look.
Honest ceiling: primitives with rounded edges (an indie look); the quality is part two, Blender's geometry nodes.

## The contract to carry over (none of it is three.js)
- The model is ONE small data file; every save is a version; the page redraws each save.
- The person is in the loop through files: a selection (the pressed part, where they stand) and a message.
- The agent's one command waits for the message, changes only what is named, hands the turn back with one line.
- A fast check (schema, sane bounds) in a child process; a broken model never stops the loop.
- Steps named by the person are ticked as their parts land; nobody looks at nothing.

## In Blender
1. EXECUTOR: the parts file -> Blender objects in the OPEN file through the socket bridge (skill blender-live), each part a
   geometry-node asset with metre parameters (Claude's nodes.py: mass, gable, roof slab, shingled roof, stair; plus the
   day's templates: tiled slope, planked deck, railing, framed opening, framed wall, pier). A save applies in under a
   second; the viewport is the room (no renders in the loop).
2. SELECTION AND MESSAGE: Blender's active object -> selection.json (part name, its box, the view); the person's line
   -> a message file (a small text block or the bridge's channel); the agent's `next` waits on it.
3. THE LIBRARY, INDEXED: a folder of assets, each with a manifest entry: name, kind, parameters with ranges, an envelope
   test, a card text for the engine (what to ask: parameters only). Retrieval = the pressed part's kind + the person's
   words -> the menu of templates. Built once by a strong model (Claude's 3 p.m. ask: the missing assets with envelope
   tests), grown one asset at a time.
4. THE ENGINE'S SEAT: the local model through the harness (models.OpenAI), asked for names and typed parameters from
   the part's own crop (the solved camera cuts it). Measured today: it names tight crops well (18 of 22), picks near
   corners of isolated parts (7 of 28 within 20 px), and DECLINES parameters from a picture (0 of 3); so the driver or
   code sets parameters until the engine is trained to the card (later, LoRA on the card language).
5. THE REFERENCE HALF stays Hitch's: gridcam (f, principal point, height per frame; proven on three frames), claims ->
   metres (massing), the silhouette score as the held-out check, never in the loop.

## Pass marks
- P1 Executor: a 145-part file applied to the open file in under 1 s; a one-part change under 1 s.
- P2 Room: pressed part -> selection.json with its box; message -> the agent's `next` returns it; versions kept.
- P3 Library: 10 assets with manifest entries and envelope tests green (mass, gable, roof slab, shingled roof, stair,
  tiled slope, planked deck, railing, framed opening, framed wall).
- P4 Engine: on 14 claims, names the part from the crop in 12; fills in-range parameters on 10 of 14 when the card
  offers the template menu and the crop (today 0 of 3 on a free ask).
- P5 The medieval house rebuilt in Blender from the same parts file, standing in the open file in under 30 s, the owner
  judging by eye; then the next subject (a city aerial) with NO engine edit.

## Order (one acceptance number each)
1. P1 the executor (nodes.py + the bridge). 2. P2 the room protocol. 3. P3 the library and its index. 4. P4 the engine's
   seat, measured. 5. P5 the house, then the city.

## Open questions for Claude at 3 p.m.
- The card language for parameters: ranges in the card, or a typed menu per kind (its marks 3 and 4)?
- Which assets first for a city aerial: masses by type, roofs, streets, trees, vehicles; and the envelope tests for each.
- The owner's ruling needed: whether a parameter the engine declines is set by the driver (today) or left as "assumed".

## Not in it
No renders in the loop; no LoRA yet; no engine edits for a subject; no GLB work (trivial later).
