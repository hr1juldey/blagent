# Hitch / smith: the next turn (27 Dec 2026). Read-only. Answer into a file, verdicts first.

You reviewed this harness on 26 Dec (the council verdict is at
/home/riju279/.hermes/skills/autonomous-ai-agents/model-council/references/hitch-council-verdict-2026-12-26.md).
Repo: /home/riju279/Documents/code/blagent, branch harness, src/blagent/smith/ (parts.py the families,
build.py the build, steps.py the cards, gates.py, place.py, grid.py, gizmo.py). Read what you need, at most 6 files.

## The owner's doctrine (settled, do not reopen)
1. Two parts: BLOCKOUT first (every part of the subject placed accurately as primitives and boxes; the parts
   themselves need not be accurate), THEN geometry-node assets bury the details into the boxes, part by part.
2. A new project is DATA plus library assets. The engine is never edited to fit a project ("you do not edit
   Blender's code to make a project"). Parts are parametric Geometry Nodes builders; a model sets parameters
   and writes node networks in Python, never vertex data.
3. A small local model (Bonsai, 27B) drives the harness as its engine; the larger model (me) is the driver only
   when it hitches. Subjects come as videos of a Blender build (many frames), not one photo.

## What happened since your review (measured)
- A camera from the viewport: focal length from the gizmo's 50 mm lens and pixel size (633 px at 1080p), height from
  a standing human's feet and eye rows; 2.5 percent depth error on a known 3.33 m stair.
- The floor grid's vanishing points and metric cell (grid.py), 8 real-data tests.
- Asset mode: a room card with asset true and an open field given by rows and columns (no walls, no ceiling).
- A roof family (depth and overhang in metres) and, today, nearly a yaw for an angled wing: reverted.
- The subject: an L-shaped medieval timber house (a long low wing, a taller wing turning back at the right end,
  a porch in front of the tall wing, stone footings, a stair). Blockout built from 18 pointed boxes: 0 gate
  findings after the field was enlarged, and the plan WRONG: no bend, no depth, two roof boxes side by side.

## The owner's corrections today, in order
"You model part by part; blockout first." "The house is L-shaped, yours is not." "You edit the engine to fit a new
project; Blender is not edited to make a project." "Your blockout has no depth; a tall L with a bend is the
easiest thing, and you are placing blocks randomly." "You brute-force; get advice from Claude on how to use your
own harness better."

## The gap, precisely
A block's depth is 0.8 times its silhouette width (a photo-derived rule for rooms); no family carries metre
dimensions, and nothing turns in plan. So a wing that runs back from the end of another wing cannot be said as data.

## Asks (answer each; say which decision it feeds)
1. ENGINE OR DATA: where does a plan-level mass belong: (a) a general engine primitive (w, d, h in metres, a yaw,
   one pointed anchor pixel on the floor), (b) a library geometry-node asset with those parameters, or (c) a
   footprint polygon in the spec, extruded? Give the rule that separates "engine work" from "project data" so a
   new scene never edits the engine. A wrong answer costs another retrofit.
2. THE BLOCKOUT LOOP from a build video: which frames calibrate (the hero frame, the solid-mode stages), who points
   what (code by frame differencing, the small model, the driver), the pass criterion per part and for the whole
   (silhouette overlap, gates, a plan check), and the STOP rule that keeps a driver from looping on one frame.
3. THE SMALL MODEL'S CARDS: it points badly (36 to 415 px off, tolerance 8) and names kinds wrong on noisy
   path-traced frames (1 of 18, confidence 0.95) but right on clean solid-mode frames (18 of 22). What exactly
   should it be asked (tight crops from code-found boxes, typed choices, confidence), and what stays code's?
4. DEPTH WITHOUT A ROOM: on the floor grid, H and the cell give depth from rows for things on the floor; parts off
   the floor (roofs, beams) ride a support chain. Is "every part anchored through supports to the floor" the right
   contract for a blockout, or should masses carry metre dimensions from a plan and the frame only place them?
5. THE ORDER OF WORK for the next session, one acceptance number per step.

## Deliverable
Write /home/riju279/Documents/code/blagent/docs/design/claude_blockout_guidance_2026-12-27.md: verdicts first
(one line each), then the asks numbered, at most 1200 words. Read-only otherwise: no edits, no builds, no git.
