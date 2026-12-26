# Plan: finish the alpha, then an asset from its build video (27 Dec 2026, 00:40)

Owner's words that bind this plan: "don't code, first think and plan"; "why are you always going 40 minutes of
more testing"; "I will give you the whole building process of a new asset ... figure out how to grab specific
images out of it and build it"; "structure them as a pack, as assets will need different frames for different
parts at different stages"; "the stairwell is saturated".

## A. Finish the alpha (one pass, no loops)

State: the re-measurement of the exam's numbers is running (started 00:19, ends about 00:42). README written and
its commands proven. Working tree carries: door builder fixes, the alcove ruling, two test premises corrected,
the new pins, README and figure.

1. 00:42 the re-measurement ends. Read its result: which of the six tests pass on their own assertions.
2. Three test expectations that hard-code old counts become recorded values (one line each): the stale pair name in
   test_recovery, the coverage average over non-ropes in test_placement, the unexplained-pairs bar in
   test_silhouette. One targeted Blender run of those three tests (about 5 minutes). Nothing else is run.
3. Two commits with the messages already written (out/msg_b3b.txt, out/msg_c1.txt). Fast suite (3 s) green.
4. Push, clean the two worktrees, open the pull request with an honest body: last full suite 92 passed / 8 failed at
   23:21; since then 6 of the 8 verified individually, 1 reverted, 3 expectations recorded; the full suite is NOT
   re-run tonight (owner's word) and is the first check after merge.
5. Stop. The stairwell is NOT retired (owner, 27 Dec): it is scene one among several, and stays as the regression exam; the question is whether the same path solves other scenes from the data given.

## B. The frame pack (what to grab, why, how it is structured)

What the video has, verified by reading 69 frames: 1280x720 and 1920x1080, 30 fps, 34 min. A texture atlas painted
0 to 5.5 min; the house raised from 5.5 min; the viewport floor grid (1 m a cell) visible in most frames; the house
shown from several directions; close-ups of single parts; lighting last.

Five classes of frame, each with one job:

1. STAGE frames: the before and after of each operation. The after is taken at the END of the stage (the part
   complete, before the next begins), the sharpest frame in that window (no orbit blur). Gives: what the part is,
   and the assembly order, which is the same as "what stands on what".
2. HERO frames: the whole asset with the grid, from three or more directions (three-quarter, front, side, top if
   shown). Gives: scale (grid cells to metres), the camera (the grid's two directions are the vanishing points,
   so the camera solver's four numbers come straight from the frame), and every part's plan position and height.
   A second hero from another direction is the cross-check the single photo never had.
3. DETAIL frames: close-ups of one part (door, window, truss, chimney, barrel). Gives: that part's proportions.
4. ATLAS frames: the texture atlas while it is painted. Gives: textures cut as they are, no colour fitting.
5. PROCESS: the ordered stage list with times. Gives: attachments and the build sequence.

The method, the same for any asset video (code finds, vision names, code measures):

1. Identity (ffprobe). Sample one frame per 5 s at low resolution.
2. Change between consecutive samples, spaced at least 20 s apart, gives stage candidates (48 found tonight).
3. Overview sheets, one vision read each, give the stage table: start, end, part, view direction, grid visible.
4. Per stage, three full-resolution frames from the end of the stage; keep the sharpest with the grid in view.
5. Hero windows: one frame per second over 20 s around the whole-asset stages; keep the sharpest per direction.
6. Atlas: the sharpest full-atlas frame per texture.
7. Measurements on hero frames only: grid lines give pixel-per-metre and the camera; part footprints in cells give
   plan positions; top rows give heights. Every number carries its source frame and its pixel-per-metre.
8. One page (pack.html) shows every frame with its time, class, view and numbers; it goes into the owner's Firefox.

The pack's shape (follows the installed asset skills: a folder per asset, true proportions, every field with its
source):

    out/packs/medieval_house/          (local, not in git; the index is copied into docs)
      frames/hero/     threequarter.jpg front.jpg side.jpg top.jpg
      frames/stage/    01_footings.jpg 02_deck.jpg ... (before and after)
      frames/detail/   door.jpg window.jpg truss.jpg chimney.jpg barrel.jpg
      frames/atlas/    planks.jpg stone.jpg plaster.jpg normal.jpg
      index.json       frames: t, class, view, grid, px_per_m; parts: order, frames, footprint cells, height,
                      attachments; each field with its source
      pack.html

Time: about 30 minutes, mostly the download and the vision reads. No Blender.

## C. How the harness builds from the pack (one pass)

1. Asset mode, new and small: `--asset` skips the room solve and the stairwell's feature detectors; the ground is
   the plane z = 0 with the grid's scale; the camera comes from the hero frame's grid (the existing --calib input).
2. The cards come from index.json, not from a model: each part is a card (kind and box in the hero frame), the
   attachments come from the stage order. The pack plays the recorded expert; `run --backend blind` replays it.
3. Families that already cover the parts: box (timbers, plaster panels, deck, crate, chimney), panel (door),
   cylinder (barrels), stairs (porch steps), tube (ladder rails). One gap: the sloped roof planes; either rotated
   boxes if the builder allows a rotation, or a small roof family (two sloped planes and two gable triangles).
4. One build, one render through the hero frame's camera, laid beside it. The owner looks. That is the end of the
   first pass; what he sees decides the next (roof, textures from the atlas, the second hero as the check).

Time: about 90 minutes including the asset mode and its tests, one pass.

## D. Order

1. A (00:42 to 00:55). 2. B (to about 01:30). 3. C (to about 03:00). 4. The owner's look.

## Open for the owner

1. The pack lives locally, its index in docs: agreed?
2. First pass = a measured blockout of every part in the process (about 60 pieces), textures after: agreed?
3. No public or installed skill is called "blender everything" (searched twice); the pack follows the installed
   asset tile chain and the tile tracer instead. If a specific skill was meant, its name or link.
