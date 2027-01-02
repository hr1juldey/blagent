# Perspective grid assets

Prepared offline, overlaid on a picture with no writing on it (owner, 2 January 2027: a dark, cluttered picture with orange text on it cannot be read).

## Which grid fits which scene
1. One point: a wall or a room faces the camera straight on. One vanishing point on the horizon; the depth lines run to it; the front faces keep their shape. Fits the stairwell photograph (the camera looks along the room, the far wall faces us).
2. Two points: a corner faces the camera (a box, a house seen from its corner). Two vanishing points on the horizon, far apart, often beyond the frame; verticals stay parallel. Fits the house in the wide frames of the film.
3. Three points: the view looks steeply up or down (a tall facade from below). A third vanishing point above or below. Fits the shots under the floor looking up.

## Construction (one point, from the run's calibration)
Horizon at the vanishing point's row. Radials every 15 degrees from the vanishing point, clipped by the frame. The floor's rows are not evenly spaced: a row is the floor at a depth z, at v = vy + f * h / z (f the focal length in pixels, h the camera height, vy the horizon's row). For the stairwell: f 850, h 1.35 m, vy 390, so the floor at 2.5 m is row 849, at 4 m row 677, at 8 m row 533, at 12 m row 486. The spacing tightens toward the horizon; that is the depth reading itself.

## Files
one-point-stairwell.svg: the grid of /brand/photo.jpg (675 x 899), the same drawing the Home page's toggle shows.
two-point-generic.svg: a 16:9 two-point grid (horizon at y 300, vanishing points at x -700 and 1660). Before it is laid on a house frame, the two vanishing points must be read from that frame's own lines (the roof's eaves on each side of the corner) so the grid belongs to the shot.
