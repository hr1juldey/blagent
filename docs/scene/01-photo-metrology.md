# Photo metrology: the camera, the pixel boxes, the scale, the depth

When to read: when a photo must become geometry: before any object is measured, scaled or placed.

## The camera, solved once
1. Solve the camera once from three or more known photo points: lens, shift_x, shift_y, position. Check it in PIXELS
   against those points; under 3 px or it is not solved.
2. Worked example: `/home/riju279/Documents/code/sketch-bpy/rebuild_greybox.py`, a greybox whose camera came out at lens
   38.4 mm, shift_x -0.0333, shift_y -0.0289, errors 0.0, 1.6, 0.6 px.
3. Set the portrait aspect BEFORE projecting: a projection on the wrong aspect puts every point off.
4. `world_to_camera_view` returns a 3-vector (x, y, z): take x and y in 0..1, never treat it as a pair.
5. Blender measures shift in sensor-WIDTH units: `shift_y` divides by the width, not the height.
6. Pixel intrinsics from Blender's lens: `camera_from_shift(lens_mm, sensor_mm, width_px, height_px, shift_x, shift_y)`
   in `src/blagent/scene/metrology.py` gives f, cx, cy in pixels (38.4 mm over 36 mm at 675 px wide: f = 720 px).

## Measuring an object
1. Measure objects with colour masks on the photo, never by eye: the drum's width is 110 px of blue. Record the pixel box
   (u0, v0, u1, v1) beside every asset in the scene document.
2. A printed or labelled dimension is the AUTHORITY for the overall size; a trace or a mask gives the shape, never the scale.
3. Convert a pixel length to metres only through the solved camera at the object's own depth: the same pixel is a different
   length at the wall and at the entrance.

## Scale from rulers (MAGE, arXiv 2612.17342)
1. Scale comes from rulers, not from guessing: `ruler_scale_gate` in `src/blagent/eido/ruler_scale.py`, records
   `{"name", "L", "y", "family": "known_size"}` (L the known size, y its measured size in relative units).
2. Verdict law: PASS when sigma_log <= 0.03 and the outlier ratio <= 0.34 and no coherent-error flag; WARN to 0.05; else FAIL.
3. Fewer than 4 rulers means no RANSAC: the gate cannot fit a scale; get more rulers or admit the scale is a prior.
4. Rulers that agree because they share one wrong assumption (all read off the same wall) trip the coherent-error flag:
   that is a FAIL, never a clean PASS (the paper's own Fig. S6).

## Depth: where a pixel meets the floor
1. Depth of an object comes from its FOOT pixel through the solved camera onto the floor plane; the command prints
   forward_m, right_m, range_m: `blagent scene floor U V --f F --cx CX --cy CY --h H --pitch P [--roll R]`.
2. It is the pinhole in `src/blagent/scene/metrology.py`: a camera at height H above the floor, pitched down by P degrees.
3. The camera's height and pitch are read from the solve, never guessed; write them into the scene document.
4. A pixel at or above the horizon never meets the floor: the command says so (ok false); such a pixel is a wall or the
   roof, not a floor point.
5. Lower in the picture means nearer (a check the tests hold): if a placement breaks this, the camera is wrong.
6. The forward distance lands the object; the solved camera then gives its pixel box back (step 1) as the cross-check.

## What a photo cannot give
1. A silhouette gives no depth (Experiment B, 23 Dec): rebuilding from the silhouette alone saturates by 32 px and the depth
   stays flat across sizes. Stop spending on resolution; get depth elsewhere (the foot pixel, rulers, a second photo).
2. A single-image depth model can come back flat (VGGT on one indoor photo: depth within 9 percent from the floor to the back
   wall, CPU and GPU alike): check the depth RANGE on a known far and near point before trusting any depth model.
3. When the photo hides a side, generate the labelled orthographic sheet (the reference-tiles chain) and trace it; never
   invent a profile. A tile's own proportions are 80 to 90 percent: trust its shape, scale by the print.

## Verify
```
cd /home/riju279/Documents/code/blagent && env -u VIRTUAL_ENV -u CONDA_PREFIX uv run pytest tests/scene/test_metrology.py -q
# the camera's pixel errors (from the greybox rebuild's report): under 3 px
# the worked example's camera: level, 1.35 m high (pitch 0), f 720 px, cx 360, cy 430. The stairs' base pixel lands at 2.66 m,
# the greybox's own solve says 2.66; the drum's foot pixel lands at 3.95 m against the drum axis at 3.84 m (2.9 percent):
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene floor 368 796 --f 720 --cx 360 --cy 430 --h 1.35 --pitch 0
env -u VIRTUAL_ENV -u CONDA_PREFIX uv run blagent scene floor 368 676 --f 720 --cx 360 --cy 430 --h 1.35 --pitch 0
# the ruler gate verdict printed: PASS, WARN or FAIL, with sigma_log
```
