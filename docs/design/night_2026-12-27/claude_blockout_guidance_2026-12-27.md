# Claude's guidance on the asset blockout (Sonnet 5.6, 27 Dec 2026), and its reproduction here

The brief: claude_brief_2026-12-27.md in this folder. The answer came as a patch (hitch-asset-mode.patch, 9 files,
723 lines) applied as commit 9210388 on harness, plus the text below. Its rule is now THE asset path; the box-pointing
asset path of the night (the room card's asset flag, scripts/engine_blockout.py, the spec files under out/night) is
retired in the commit after it.

## Why the night's blockout failed (Claude)
The camera. The facts file said f = 633 px at the frame centre. The floor grid says about 771 px at 23:00 and 1100 px
at 16:00, centred on the 3D viewport, which is off centre in a screen recording. So the camera is solved per frame from
the grid; it takes no model. (Reproduced here: f 769.8, principal point (791.75, 527.5), height 5.41 m, cells square
to 1.001.)

## How a small model handles geometry nodes (Claude)
It does not write them. A strong model writes each asset once, with metre parameters and an envelope test. The small
model only picks points and assets, and code does all the metres. Swapping a roof slab for shingles keeps the same
parameters, so detail goes in one part at a time. That is where the saving is.

## The five verdicts
1. Engine or data: the engine converts pixels to metres and loads assets; assets are node groups; a project is a
   claims file. Anything that names a subject is data. Footprint polygons are not needed yet.
2. Loop: calibrate on frames with the grid visible, then build supports first. One retry using the refusal message,
   then hand over to the driver. Stop if the overlap does not improve.
3. Small model: it chooses numbered points and types from a list. It never estimates coordinates or metres.
4. Depth: supports and relations ("same as", "flush with", "meets"); hidden sizes marked assumed. If a small pointing
   error moves a part a lot, get a second view.
5. Order, with a pass mark each: the small model picks the points (12 of 14 claims accepted); merge a second view
   (its overlap above 0.85 as a held-out check); add one detail asset at a time (overlap does not drop).

## Not solved (Claude's own list)
Numbered points: only 18 of its 28 had a candidate within 10 px (corner detection before Bonsai can rely on it).
The long wing's roof is shaky and its overhang looks too wide. Coverage: one detail asset (shingles), no chimney,
railing, windows or barrels, no angled wings, no merging of views, no concept art. The 07:35 frame did not solve.

## Reproduction here (27 Dec, 10:20)
The fourteen fixture claims on the real 23:00 frame through Claude's own pipeline: 16 parts, none refused, shaky
long_wall 3.51, tall_roof 0.53, long_roof 0.53. Laid over the frame, the walls, deck, posts and stair sit on the
house. The score against a fair mask (everything not the background's two greys) is 0.49: the render's silhouette is
408 thousand pixels against the house's 229 thousand, because the two roof slabs are nearly twice the house's roofs
(spans 8.9 and 8.1 m over walls 5 and 6 m deep). Claude's 0.91 was against its own mask; the fault is in the two roof
claims, exactly where Claude flagged it. Evidence: out/night/claude_asset/{camera.json, report.json, side.jpg}.

## The rule, for every subject (house or city)
1. Solve the camera per frame from the floor grid; never assume the lens or the frame centre.
2. Claims name pixels and relations only; metres are computed; hidden sizes are marked assumed.
3. Supports first, roofs last; a shaky part gets a second view, not a re-pointed pixel.
4. Three builds fixing different symptoms with the plan still wrong means the method is wrong: stop.
5. The engine is not edited for a subject. A missing capability is a library asset or a claims relation, argued
   on its own, once, for all subjects.
