# Piya film: the places (Hitch build plan)

Brief: ~/Downloads/concept.pdf (39 pages, 46 reference frames extracted to ~/.hermes/cache/scratch/concept/img/r-00..45.png).
Film 5:40, two locked places; characters are out of scope here.

## Places and what must be modelled (L0 hero 3D, from the brief)
1. Munshi Ghat (Varanasi): one arrayed sandstone stair flight, two arched palace bays with a balcony, one wooden boat hull, one displaced water plane.
2. Millennium Park (Kolkata): 15 m of Strand Road balustrade and a wet paver strip, one colonnade bay (the Prinsep Ghat cheat), one brass lamp.
3. Owner's warning: in one reference two arches stand in the same view and one is PERPENDICULAR to the other, not coplanar. Read the frame before building the facade.

## Order of work (owner, 31 Dec)
camera solve from the reference (Hitch method: focal length, horizon row, camera height) -> perspective -> blockout with matcap and random object colours (no EEVEE, no Cycles) -> blockout faithful 100 percent -> replace blockouts with real geometry-nodes objects one by one -> scene by scene.

## File
out/film/hitch_film.blend with scenes: MASTER (every asset lives here, in collections Assets/Ghat, Assets/Park, Assets/Water, Assets/Sky), Munshi_Ghat, Millennium_Park. Scenes link or instance the MASTER collections; nothing is built twice. Outliner stays clean: MASTER / Assets / <family> / <object>; a scene holds only its camera, its lights and its linked collections.

Cost law: no 800 cylinders in a scene; stairs are one arrayed unit, the colonnade one bay instanced, the balustrade one unit instanced. Work headless in ONE bpy process (scripts/film_session.py keeps it alive); never open and close Blender per step.

## Scripts
scripts/film_build.py builds the file and the blockouts. scripts/film_session.py the persistent session. References: docs/design/FILM_REFERENCES.md (per frame: place, view, geometry notes).

## Shot list (the brief's KF table, scene frame: river toward -Y, steps rising toward +Y, palace at +Y; bank along X)
Munshi_Ghat: KF-01 (0,0,12) high wide 24 mm; KF-02 (0.5,2,0.25) step-level macro 85 mm; KF-03 (4,0,1.1) low oblique 50 mm, landing framed
under distant arches; KF-04 (-2,-3,0.4) water-level boat profile 35 mm; KF-07 (0,8,3.8) through-arch OTS 50 mm, pull back; KF-09 (0.8,1.5,1.5);
KF-10 (-5,-2,2.5) wide riverside 35 mm; KF-13 (2,4,10.5) straight down 50 mm; KF-15 (0,10,6.2) balcony, interior to exterior 35 mm, push +Y;
KF-17 (-1.5,-2.5,0.5) oar; KF-19 (1.0,2.0,0.8) diya; KF-20 (0.6,1.2,0.45); KF-21 (6,-1,2.2); KF-23 (0,-4,0.25) water chase; KF-26 (0,-3.5,0.8)
reverse up at the bays 24 mm; KF-27 (2.2,6.0,3.2) arch soffit 135 mm; KF-29 (-4,-1,3.5); KF-31 (2,1,..) high oblique.
Millennium_Park: KF-05 (0,0,1.6) along the rail 28 mm; KF-06 (1.2,3,2.2) puddle top-down; KF-08 (6,1,0.7) colonnade tilt-up 24 mm; KF-11 (3,-2,5.0);
KF-12 (8,4,1.0) lamp 135 mm; KF-14 (0.4,2.2,1.25) rail droplets 85 mm; KF-16 (0,0.5,1.4) bridge telephoto 135 mm; KF-18 (5,0,1.5) bench 28 mm;
KF-22 (2,1,0.3); KF-24 (6.5,2.5,1.8) colonnade edge 85 mm; KF-25 (0.5,0.8,1.55) OTS river 50 mm; KF-28 (4,-3,2.0) dusk wide 28 mm; KF-30 (0,1.0,1.5).

## Camera solves done (31 Dec)
- Munshi_Ghat, KF-01 (frame r-000): 24 mm = 896 px; the far bank sits at row 0.47, so the camera is LEVEL (pitch +1.4 deg), not the brief's -22:
  the reference wins. Bank (+X) vanishes right of centre, so yaw 10 deg toward the palace; river right (-Y), palace left (+Y). Camera (-7,-11,9),
  rotation (88.6, 0, -80). Frame set as the camera background at 50 percent for the overlay check.
- Millennium_Park, KF-25 (frame r-003): 50 mm = 1867 px; far bank at row 0.45 -> pitch +1.2; eye 1.55 m on the pavers, yaw 15 deg to the river.
  Camera (-5,-0.4,1.55), rotation (88.8, 0, -75).
- Read from r-000 for the ghat layout: the palace runs ALONG the bank on the left, two storeys of arches (tall scalloped arches below, a small-arch
  arcade above with a balcony parapet), a corner tower with a spire; boats moored along the foot of the flight; a temple spire on the far bank.
- Still to read: the frame with the two arches where one is perpendicular to the other (KF-03, KF-07 or KF-26) before the facade is rebuilt.

## Blockout v2 and the frame check (31 Dec, CPU projection only, no render)
Builder scripts/film_build_v2.py (one bpy process, then execs scripts/film_cameras_v2.py in the same process); check scripts/film_check.py
projects each object's box into the frame as image fractions. Asset separation: docs/design/FILM_ASSETS_MUNSHI_GHAT.md.
Assets carry the A_ prefix in MASTER (35 objects); scenes link the meshes: Munshi_Ghat 40 objects, Millennium_Park 23.
Cameras after the check (the frames rule over the brief's coordinates):
- Munshi_Ghat KF-01 (-45,-40,12) yaw -60, 24 mm: pavilion 0.28..0.33 wide at rows 0.57..0.67, palaces left (x -0.45..0.13), temple 0.48..0.52,
  boats 0.42..0.47 at rows 0.82..0.89, river right: the reference composition.
- Munshi_Ghat KF-03 (-40,0,1.6) yaw -90, 50 mm: pavilion 0.24..0.66 (reference ~0.25..0.55: still a little close), spire top above the frame;
  the temple reads left of centre, it must move toward the river edge (+X, y about 0) to sit right of the pavilion as in the frame.
- Millennium_Park: the Hooghly is on +Y in this scene (both park frames look along the bank with the bridge ahead). KF-05 (-9.5,-0.6,1.6)
  yaw -90, 28 mm: rail and river left, lamps right. KF-25 (-5,-0.8,1.55) yaw -18, 50 mm: facing the river, bridge at x 150 crossing +Y.
The pavilion has arches on its river face (-Y) and on both side faces (+-X): the perpendicular pair the owner warned about.
Next: nudge the pavilion and the temple to the frame, then the palace facades (window bays, cornices, balconies) as arrayed units, then the
geometry-nodes replacement asset by asset; park after the ghat is faithful.

## Facades (31 Dec): arrayed units, never one object per window
MASTER units window_bay (1.4 x 0.35 x 2.0), cornice_band, balcony_slab, balcony_bar, parapet_merlon. facade() in film_build_v2.py places
them on each palace's river face: 4 storeys of bays (2 m pitch), a cornice under each floor, merlons on the parapet; the right palace gets
balcony slabs and bars. Pavilion moved to (-2, 1) and the temple to the river edge (62, -0.5): in KF-03 the temple now sits right of the
pavilion (x 0.47..0.54 against the pavilion 0.27..0.65); in KF-01 temple 0.60..0.63, pavilion 0.31..0.36, palaces left.
MASTER 40 assets. Next: the pavilion closer to the frame (plinth 9 m reads 0.38 wide, the frame has about 0.3), scalloped arches as
multifoil cuts, the temple porch and flag post, boats' shear, then the park after the ghat reads right in both cameras.

## Ghat blockout v4 (31 Dec): multifoil arches, sheared hulls, temple porch and flag, rain furniture
MASTER 51 assets (525 faces). New: scallop_arch (a prism whose profile is a 7-lobe scalloped semicircle on legs, 61 faces) as the pavilion
cutters on the river face and, turned 90 degrees, on both side faces; hull_mesh (a box with raised, narrowed ends); thwart; shed post and
tarp roof; poster; wire and wire pole; temple pillar, porch roof, flag post, flag, lightning rod. Placed: porch and flag at the temple,
a plastic shed on the landing, 6 posters arrayed on the left palace, 3 wires between two poles along the facade, thwarts in both boats.
Cost (evaluated, per scene with a scene depsgraph): Munshi_Ghat 92 objects 6,413 faces (heaviest palace_right_bar_0 576), Millennium_Park 483,
MASTER 525. Frame check unchanged in composition (KF-03 pavilion 0.27..0.65, temple 0.47..0.54; KF-01 pavilion 0.32..0.36, temple 0.60..0.63).
Scripts: film_cost.py (cost read), film_check.py now evaluates each scene's depsgraph so arrays count.
Next: the park against its two frames, then the GN replacement (stairs as a GN flight, facades as GN bays), then detail passes.

## Park checked against its frames (31 Dec, CPU projection, in-front-of-lens only)
KF-05 (r-001): rail left (x -0.55..0.43), lamps right (0.31..0.49), bridge deck across the left-centre at row 0.30, near pylon at x 0.2 rising
from row 0.52 to the top, water at row 0.52: the frame's composition. KF-25 (r-003): deck ahead right (x 0.65..2.06, rows 0.02..0.40),
far pylon at x 0.71. Object names are global in a .blend: the park's water and deck are park_water and park_bridge_deck (the ghat keeps water).
film_check.py now clips to points in front of the lens, so objects running past the camera no longer flood the numbers.
Blockout level reached in both scenes; the GN replacement starts next with the ghat stair flight and the facade bays.

## GN replacement, step 1 (31 Dec): scripts/film_gn.py (one bpy process on the saved file)
GN_Flight (Step object, Landing object, Count, Run, Rise, Landing Every, Landing Depth): a Mesh Line of steps instanced from the MASTER step
unit, a landing slab every N steps. GN_Facade (Bay, Cornice, Balcony, Bars objects; Count, Pitch, Storeys, Floor Height, Bars Per Bay): bays on a
count x storeys grid, one cornice band per storey stretched to the facade width, balcony slabs offset forward and down.
Swapped in the ghat: flight_down (8 steps, y -3.2..-6.8, z -0.2..-2.3), flight_up_0/1 (6 steps each), facade_left (56 instances: 52 bays and
4 cornices, x -39..-15, z 2.5..14.4), facade_right (100: 48 bays, 4 cornices, 48 slabs). Ghat 68 objects, 1,313 mesh faces plus 1,056
instance faces (was 6,413 realized). Instance counts read with the scene depsgraph inside temp_override (the iterator dies outside it).
Not yet in GN: the balcony bars, the pavilion (booleans), merlons, temple, boats, furniture. Next: GN_Arch (the scalloped cutter and the
pavilion as one group), GN_Balustrade for the park, then detail and weathering.

## GN replacement, step 2 (31 Dec): GN_Pavilion and GN_Run (scripts/film_gn.py)
GN_Pavilion (Cutter, Pillar, Plinth, Roof, Drum, Spire, Finial objects; Arch Front Count 3, Arch Side Count 2, pitches, Half, Wall Base,
Wall Height, Wall Thick): four walls as cubes joined, cutters instanced on three lines (the river face straight, both side faces rotated
90 degrees: the perpendicular pair), realized, Mesh Boolean DIFFERENCE EXACT, joined with 9 instances (4 pillars, plinth, roof, drum,
spire, finial). GN_Run (Unit A, Unit B, Count, Pitch, Z A, Z B, B Offset, Along Y): two instanced lines, used for the parapet merlons
(26 and 24 per palace) and the park's balustrade (12 rail units and 13 piers) and lamps (4 posts and heads).
The ghat is 52 objects, the park 22; groups GN_Flight, GN_Facade, GN_Pavilion, GN_Run. KF-03 pavilion x 0.27..0.64, y 0.24..0.47.
OPEN CHECK: the GN pavilion's walls carry 156 verts for 7 openings (about 18 an opening), where the modifier version kept about 120 an
opening for the same scalloped cutter: the GN boolean is simplifying the lobes. Verify the solver socket on GeometryNodeMeshBoolean in
this Blender, or cut the walls with the modifier path and instance the result, before trusting the pavilion's arches.
Next: that check, then GN_Temple (shikhara rings, porch), GN_Boat, the furniture, then detail and weathering.

## Build v3 (30 Dec): real-place additions from the Street View sweeps (scripts/film_build_v2.py)
New MASTER assets (A_ prefix, Ghat family unless noted): retaining_wall (72 x 0.6 x 3.2, placed at y 13.7 with its base on the top
terrace z 1.95 so it screens the palace ground floor), wall_sign (cream, 7 x 2), wall_notice (arrayed 9), ladder, litter_bin,
red_cloth, stall_tarp (3 on the landing), roof_chhatri + roof_chhatri_dome (3 on the palace roofs), jharokha (6 on the facades),
boat_canopy (3), skiff_hull (4 on the water). Park family: bench_green (4 facing the river), bench_white (2), lantern_post +
lantern (4), picket_fence (13 arrayed), planter_wall (6), palm_trunk + palm_crown (4), brick_ring_step (3 tiers), red_brick_band
(12 arrayed), jetty_pontoon, launch + launch_roof (2), highrise (park).
Checked: film_build_v2.py one process OK (cameras printed), film_gn.py OK (ghat 81 objects, park 56, MASTER 77; four GN groups),
film_cost: MASTER 701 faces, Munshi_Ghat 670 mesh faces, Millennium_Park 665 mesh faces (blockout, instances not counted).
Still to do from the reference: irregular step slabs + damp seams; mostly rectangular bays (an arched variant 1 in 5); ribbed
rust-brown shikhara; corners towers gated off (not visible in Street View); lantern vs pole lamp split in the park is in.

## Camera check against the reference frames (30 Dec, CPU projection, no render)
film_check.py now reads GN instances too (bbox corners of every instance from the depsgraph), so facades, flights, ba, er..., balustrade,
lamps and merlons are measured; the four probes run with no missing names.
KF-03 (r-005, 50 mm, camera (-40, 0, 1.6), yaw -90, horizon row 0.57, pitch -1.6):
  element            reference (centre x, y)   blockout (bbox x, y)       verdict
  pavilion           0.38, 0.45                0.08..0.67 / 0.24..0.69    centre 0.37, 0.46 OK
  boats              0.88, 0.63                0.82..0.96 / 0.59..0.68    OK (skiff 0.87..0.92 / 0.59..0.63)
  flight down        0.69, 0.74                0.59..0.78 / 0.52..0.71    ~0.05 high
  far bank row       0.53                      0.41..0.49                 ~0.06 high
  temple shikhara    0.70, 0.39                0.47..0.54 / 0.25..0.47    0.20 too far LEFT
  palace facades     0.12, 0.20 (L) 0.56, 0.30 (R)  (bbox corner clips, not comparable)
Tried horizon row 0.57 -> 0.53 (pitch -0.7) to drop the bank rows: it moved the pavilion centre 0.46 -> 0.50 away from the
reference, so it was reverted. Judgement: the camera is close; the mismatches are PLACEMENT facts, not lens facts:
the temple belongs further along the bank toward the river side (it reads at 0.70 in the frame, our bank is straight so the
temple at y -0.5 can never land there; move the temple cluster to y about -8..-12 at x 95+ or accept the bend), and the far bank
object sits too high in the frame (drop it / move it out in -Y). Next: move those two objects, re-run check, then the remaining
shot cameras through place_cam.

## Camera check round 2 (30 Dec): temple moved to fit r-005
Moved the temple cluster (shikhara, amalaka, finial, four porch pillars, porch roof, flag post, flag, lightning rod) from (62, -0.5)
to TX, TY = (95, -19.4) in film_build_v2.py: at x 95 the KF-03 angle of 15.6 deg right needs y -19.4. Re-ran build, GN swap, check:
KF-03 temple_shikhara x 0.67..0.72 (centre 0.695) against the reference 0.70; y 0.29..0.46 against 0.39. Pavilion untouched:
x 0.08..0.67, y 0.24..0.69 (centre 0.37, 0.46) against 0.38, 0.45. Wide camera now reads the shikhara at x 0.75..0.78 (was 0.60..0.63);
check r-000 for where the spire sits there before accepting.
Open from the check: the far bank rows (0.41..0.49) against the reference line 0.53; the horizon of the reference frame sits lower
(bottom-up row 0.47) than our place_cam row 0.57, but the pitch trial that matched the bank pushed the pavilion off by 0.04. Read r-005
again for the actual horizon before touching pitch; do not guess.

## Wide-camera check vs r-000 (30 Dec, after the temple moved)
r-000 readings (fractions from top-left): horizon line y 0.44; temple shikhara (0.51, 0.29); palace left edge 0.00; palace right
0.46; pavilion (0.42, 0.17); boats 0.57..0.75 by 0.47..0.62; distant boats 0.80..0.91 by 0.44..0.46; near waterline 0.84.
Trial: horizon row 0.47 -> 0.56 and yaw -60 -> -82: temple lands x 0.48..0.51 (ref 0.51 OK), but the pavilion goes to x -0.12..0.14
(ref 0.42) and the boats to 0.15..0.20 (ref 0.57..0.75); the original yaw -60 puts temple 0.75..0.78 and pavilion 0.24..0.42.
Neither fits. The angular gap pavilion-to-temple is 0.32 in KF-03 (23.6 deg) but only 0.09 in r-000 (6.6 deg) at the same temple
position, so the wide camera must be much further back (over 150 m) than the palace scale in r-000 allows; the r-000 fractions are
read from a misty crane still by eye and may be off, and the wide camera position itself (-45, -40, 12) was guessed. Trial reverted
(no camera change committed). Next proper move: overlay the projected blockout on r-000 and r-005 at 50 percent (the camera
backgrounds are already set), or read the frames at higher zoom, before moving anything else.

## r-000 two-point camera solve fails (30 Dec): the 0.51 'temple' reading must be re-checked
Grid search (24 mm, frame 1344x756, horizon top-down 0.44 -> pitch 2.9 deg down, cz 5..12) over camera (cx, cy) and yaw, fitting
pavilion (-2, 1) x 0.42 and temple (95, -19.4) x 0.51 with y 0.29 and pavilion y 0.17: best error 0.38 of the frame; the best fit puts
the temple at x 0.85 whenever the pavilion sits at 0.35, for every cz. No camera on the straight bank can show the temple (moved to
(95,-19.4) for KF-03) at 0.51 while the pavilion sits at 0.42. Consequence: the r-000 (0.51, 0.29) reading, taken off a misty crane
frame by eye and where several small shrines stand around the shikhara, most likely names a different shrine. Do not move the temple
or the wide camera on that reading: crop r-000 around x 0.4..0.6 at full resolution, identify which shrine is at 0.51, and only then
re-solve the wide camera (or accept the KF-03-fitted temple and solve the wide camera camera against the palace and boats alone).

## r-000 read on a 0.1 grid (30 Dec, out/film/refcrop/r-000_grid.jpg, crop r-000_mid.png)
Gridded read confirms: horizon 0.44; temple tower x 0.50..0.54, top 0.23, mid 0.32; pavilion TOWER TOP (0.42, 0.13); palace mass right edge
0.45; nearest boats (0.64, 0.59); near waterline 0.80. The 'pavilion 0.42, 0.17' figure earlier was the tower top, not the arch arcade.
Camera model verified against film_check (same conventions: psi = 0 looks +X, yaw_blender = psi_deg - 90, right = -Y).
Searches: (a) pav + temple x only, cz 5..12: best err 0.38; (b) cz 2..16, temple top/mid: best C (-30, 0, 2.0), yaw 5, err 0.084, pavilion
(0.42, 0.42), temple (0.55, 0.40) BUT the palace row then projects off-frame left (x -1.45). So no single straight-bank camera fits the
palace scale, the pavilion tower-top and the temple at once. Decision for the next pass: solve the wide camera on the NEAR-FIELD
constraints only (pavilion tower x 0.42 and its top y 0.13, palace right edge 0.45, boats 0.64, 0.59, horizon 0.44 -> pitch), accept the
far temple residual and note it; the misty far shrines cannot fix a camera.

## Near-field wide-camera fit (30 Dec): also fails; structural conflict found
Constrained fit (pavilion tower top (-2,1,11) at 0.42, 0.13; palace-right left corner (4,16,10) at x 0.45; nearest boat (-2,-10.5,-1) at
0.64, 0.59; horizon pitch 2.9 deg down), cz 3..16, cx -120..10, cy -60..30, yaw -130..20: best err 0.20 at C (-48, 0, 3.0), yaw -2:
pavilion top 0.51, 0.23 (ref 0.42, 0.13), palace right edge 0.31 (ref 0.45), boat 0.67, 0.54 (ref 0.64, 0.59), temple mid 0.61, 0.42.
Diagnosis: with the pavilion at y 1 and the palace front at y 16, a camera on the straight bank at eye height sees the palace right corner
17 deg left of the pavilion, never at 0.45 (nearly the pavilion's own azimuth). Either the palace right block stands nearer the river
than y 16 (facade less set back) or the reference's 'palace right edge' is the block's far (right, +X) end not its left corner (r-000
the bank recedes to the right, so the 0.45 edge could be the right-hand END of the right palace, i.e. x 28 not x 4). Flag: next pass
must read r-000 with the block's END corner (x 28, y 16) tested at 0.45 before concluding anything about the camera. No camera or
placement changed this round.

## Wide camera solved on the near field (30 Dec): (-34, -18, 4), 24 mm, horizon row 0.56, yaw -64
Fit with the palace END corner at 0.45 (not the near corner): C (-34, -18, 4), psi -26 deg (computed heading), error 0.059. Convention
found: place_cam yaw = -90 - psi (psi turned toward +Y is the left); the first run with yaw -116 flipped the view (pavilion at
x -1.34), yaw -64 is the mirror. film_check after the build: pavilion x 0.28..0.56 (tower at 0.40; ref 0.42), palace_right 0.19..0.47
(ref edge 0.45), palace_left runs off the left edge, boat_0 0.64..0.66 by 0.61 (ref 0.64, 0.59), bank_far rows 0.44..0.50 (horizon 0.44),
flight_down 0.48..0.62, retaining_wall from the left edge to 0.52. Temple shikhara 0.82..0.85 (the disputed r-000 0.51 reading stays
a residual; the KF-03 fit of the temple stands). Camera written into film_cameras_v2.py through the existing place_cam call.

## Shot cameras placed as blockout (30 Dec)
film_cameras_v2.py now calls place_cam for 25 more shots from the shot list (positions and lenses from the KF table; yaw and horizon
row are blockout guesses): ghat KF-02, 04, 07, 09, 10, 15, 17, 19, 20, 21, 23, 26, 27, 29, 31; park KF-06 (horizon row 0.08, steep
down), 08, 11, 12, 14, 16, 18, 22, 24, 28, 30. KF-13 (straight down at (2, 4, 10.5), 50 mm) is NOT placed: place_cam cannot pitch to
-90 deg; needs a dedicated top-down camera later. Every guessed camera is marked in the file as a blockout guess; film_check must be
run against its own reference frame before a shot is called solved. Cameras placed: 31 logged in the build (4 solved + the rest).

## Park KF-05 check: the union-bbox reading breaks on long arrays (30 Dec)
film_check on Millennium_Park KF-05 (camera (-9.5, -0.6, 1.6), 28 mm, yaw -90, horizon 0.49) after the v3 additions: balustrade
x -3.75..-0.45 y 1.71..9.72; lamps -0.11..4.30; bench_0 -0.30..0.31 y 1.08..2.37; pavers -0.51..3.27; bridge deck -1.18..0.17 y 0.29..0.32;
pylon_60 0.19..0.22; column_0 0.76..0.81 y 0.10..0.68; water y 0.52. The balustrade / lamps / lantern-post ranges are meaningless: the
check unions the bbox corners of every instance, and for an array running past the camera the near corners sit behind the lens and are
dropped, leaving a lopsided hull (e.g. balustrade reading off-screen left when its run spans the frame). Fix needed in film_check:
project a few representative points per object (e.g. each instance origin plus its top) instead of the union bbox, or compute the
on-screen convex hull per instance. Until then read only single-instance objects (bench_0, column_0, pylon_60) and the water line.
Gridded r-001 and r-003 saved: out/film/refcrop/r-001_grid.jpg, r-003_grid.jpg (not yet read against the park cameras).

## film_check per-group projection (30 Dec)
film_check.py now keeps each object's evaluated mesh and each GN instance as separate point groups; a group is projected only when ALL its
points are in front of the lens, and the line prints how many groups were kept (e.g. flight_down 8/9, facade_left 49/57). Effect: long
objects that straddle the camera (pavers, water, bank_far, balustrade run, retaining wall at close range) now honestly read 'behind the
camera' or partial instead of a lopsided hull; single objects (temple_shikhara, boat_0, bench_0, column_0, pylon_60) read the same as
before. Remaining limitation: a single long mesh (one group, e.g. the pavers array or the water plane) is skipped whole when its near
corner is behind the lens; next fix is to clip per point (project only the points in front, report the fraction).
Ghat numbers unchanged: KF-03 pavilion 0.08..0.67 / 0.24..0.69; temple 0.67..0.72 / 0.29..0.46; wide cam pavement etc.
Park KF-05 still reads wrong (bench_0 y 1.08..2.37 below the frame at 2 m; lamps only 2/9 in front; bridge deck -1.18..0.17): the park
camera (-9.5, -0.6, 1.6, yaw -90) is too close to the rail and too low for r-001; re-fit it against out/film/refcrop/r-001_grid.jpg next.

## Park KF-05 camera re-fit (30 Dec)
r-001 grid read: rail top at the left edge y 0.69; rail vanishes (VP) at x 0.80; horizon y 0.46; lamp post x 0.93; pavers lower edge 0.94.
New KF-05 camera (-9.5, -1.68, 1.6), 28 mm, horizon row 0.54 (pitch 1.66 down), yaw -69 (psi -21 deg toward the river; VP of +X at
0.80). Checked analytically: rail top at x -8..7.5 lands x -0.3..0.69 with the far end at y 0.49 (near the horizon 0.46), lamp heads at
x 0.67..0.75. film_check on the GN balustrade still reads 2/25 groups (its per-instance bbox corners are skipped when any corner is behind,
and the run starts behind the lens) so it cannot confirm the rail line yet; trust the analytic numbers for now.

## r-003 read (KF-25, 50 mm): before re-fitting, decide the look direction
Grid read of r-003: horizon/far bank y 0.48; the cable-stayed bridge deck spans x 0.18..1.00 at y 0.40 (its pylons right of centre);
the ornate balustrade rail runs from (0.97, 0.86) near the right edge up-left to (0.39, 0.60) where the person/trees hide it; the wet
promenade with a row of old-fashioned lamp posts recedes on the LEFT (lamp at 0.17, 0.13); dark water fills the lower-RIGHT half.
Conflict to resolve before setting the camera: in our scene the river and the balustrade (y 1.0) are on +Y and the bridge is at x=150
along +Y. Looking +X puts the river/rail on the LEFT (yaw -90 family); r-003 shows the rail near the RIGHT edge and receding left with
water on the right -> that is the view looking -X (yaw +90 family), in which case our bridge at x=150 would be BEHIND the camera. Either
the park bridge/pylon placement must move (-X side), or the r-003 'bridge spans 0.18..1.00' reading is the far part of a bridge we
stand under (the reference is called 'OTS River Overlook'). Decide from the frame (zoom the bridge region) before moving KF-25.
No camera change made this round.

## Park KF-25 re-fit and the bridge moved to -X (30 Dec)
r-003 bridge zoom: the bridge deck and pylons lie BEHIND the balustrade and lamps; the camera looks along the river toward the bridge
with the promenade receding left; pylon at x about 0.81, apex above 0.28, waterline y 0.46. With the river +Y, 'rail right, water
right, look along the river' means looking -X. Changes: park bridge deck moved from (150, 200, 25) to (-150, 175, 13) and lengthened
310 (was 260) so it spans left; pylons from (150, 60/300) to (-150, 60/300); KF-25 camera yaw -18 -> 80 (measured: pylon x 0.815),
horizon row 0.45 -> 0.52 (pitch -0.5); shot guesses KF-16 and KF-28 yaw -90 -> 90 (same direction flip).
film_check after build: pylon_60 x 0.79..0.84 (ref 0.81); deck x 0.45..2.67 y 0.26..0.36 (ref 0.18..1.00 y 0.40) -> length/offset still
short on the left; deck height reads 0.26..0.36 (ref 0.40) so drop the deck a little more (13 -> about 10) next.
Note: KF-05 (r-001) looks +X while KF-25 (r-003) looks -X: the two park frames face opposite ways along the promenade.

## Park bridge deck tuned (30 Dec): spans the left, sits lower
Deck length 340 centred (-150, 160), z 10 (was 310 at y 175, z 13): film_check KF-25 now reads park_bridge_deck x 0.16..2.67
y 0.31..0.39 (reference: spans from 0.18 to past the right edge, deck line at 0.40) and pylon_60 x 0.79..0.84 (reference 0.81).
Park KF-25 solved; KF-05 solved earlier. Next: the shot-list cameras for the other frames.

## Frame captions read in two contact sheets -> KF map, lenses, frames (30 Dec)
out/film/refcrop/captions_0.jpg / captions_1.jpg (bottom strip of every frame r-000..r-045): r-000 KF-01 24 ghat; r-001 KF-05 28 park;
r-002 KF-20 85 ghat; r-003 KF-25 50 park; r-004 KF-02 85; r-005 KF-03 50; r-006 KF-04 35; r-007 KF-06 50 park; r-008 KF-07 50;
r-009 KF-01 dup; r-010 KF-05 dup; r-011 KF-08 24 PRINSEP GHAT colonnade tilt; r-012 KF-09 85; r-013 KF-10 35; r-014 KF-11 24;
r-015 KF-12 135; r-016 KF-13 50; r-017 KF-14 85; r-018 KF-15 35; r-019 KF-16 135; r-020 KF-17 50; r-021 KF-18 28; r-022 KF-19 50;
r-023 KF-20 85; r-024 KF-21 35; r-025 KF-22 35; r-026 KF-23 50; r-027 KF-24 85; r-028 KF-25 50; r-029 KF-26 24; r-030 KF-27 135;
r-031 KF-28 28; r-032 KF-29 35; r-033 KF-30 28; r-034 KF-31 35; r-035 KF-32 85 (ghat, Water Reflection); r-036 KF-33 24 (park, Horizon Hold);
r-037 KF-34 24 (park, Fade to Black); r-038..045 are character close-ups (no caption). So the film has 34 KF shots, not 31.
film_cameras_v2.py SHOTS rewritten with the captions' lenses and the matching frame per camera; added KF-32 (ghat), KF-33, KF-34 (park).
Lens corrections: KF-06 28->50, KF-09 50->85, KF-11 28->24, KF-17 35->50, KF-19 35->50, KF-20 35->85, KF-23 24->50, KF-30 35->28.

## Shot-camera framing check: scripts/film_seen.py + place_cam pitch override (30 Dec)
New script film_seen.py: for every *_cam lists the scene objects with at least one point-group inside the frame (same per-group rule as
film_check). First run: the blockout cameras frame sensible things (wide cam 63 objects; KF-03 50; park KF-05 28) but several pointed at
too little: KF-02 (step macro) framed only the pavilion, KF-32 only the far bank, KF-12 no lamp, KF-14 no rail (the rail groups straddle
the lens and are skipped, so KF-14's reading is a known false negative).
Fix: place_cam gained an optional pitch override (deg, same sign as pitch_deg: NEGATIVE = down) because the horizon-row range reaches only
about 11 deg down at 85 mm. KF-02 re-placed at (-1.0, -4.2, 0.1), 85 mm, yaw 185, pitch -35 (frames flight_down, the step macro);
KF-13 at (2.0, 4.0, 10.5), 50 mm, yaw -90, pitch -89 (straight down; frames landing, water, pavilion). film_seen confirms both.

## Yaw convention fixed in the notes; KF-12 and KF-32 re-aimed (30 Dec)
Exact convention of place_cam (measured from the blend): forward at pitch 0 is (-sin(yaw), cos(yaw)); so yaw = heading_deg - 90 where
heading is CCW from +X (yaw -90 = +X, 0 = +Y, 90 = -X, 180 = -Y). My quick hand model had the forward vector wrong for general yaw
(it only matched at yaw = -90); all numbers taken from film_check / film_seen stay valid because they use Blender's own camera matrix.
KF-12 (lamp halo 135): camera (6.0, 1.2, 3.6), yaw 117, horizon 0.49 -> film_seen sees lantern_post_2 + lantern_2 (+ trees).
KF-32 (water reflection 85): camera (-3.0, -9.0, 0.6), pitch -20 (override), yaw 190 -> sees boat_canopy_0 (water plane is skipped by
the group rule). Rebuilt (37 cameras), GN swap OK.

## GN_Pavilion arch bug found and fixed (30 Dec): a dropped constant in math_node
film_gn.py's math_node(ng, op, a, b, v) ignored v when a socket was passed as a (the elif was skipped), so
'translate the socket by v' nodes kept the math node's default second input 0.5. The cutter-line start was
(count-1)*(pitch*0.5) = +2.9 instead of -2.9: one front arch landed on the wall and the other cutters missed.
Diagnosis route: replicated the walls and cutters in a throwaway group -> 3 cutters cut 3 arches (402 verts);
duplicated GN_Pavilion with the output re-hung on interim sockets -> realized cutters 826 verts (7 cutters OK in
count) and walls 32 verts, yet the boolean had 134 -> contradiction pointed at the cutter POSITIONS. Fix: v goes to
inputs[1] when a is a socket. Re-run: pavilion walls 370 verts, 189 faces (was 134 / 65). Side cutters still to be
confirmed on the render/side faces (370 vs 402 for 3 front cutters suggests the side cutters cut little or nothing;
check the rotated line placement next).

## GN_Pavilion side arches fixed (30 Dec): the two side cutters overlapped each other
Cutter mesh bbox: x -1.21..1.21 (2.42 wide), y 0..1 (extrudes +Y), z -0.60..1.21; placed at Wall Base. With Side Pitch 2.2 the two side
cutters sat at y = +-1.1 and overlapped by 0.22 m in the middle; the EXACT boolean dropped them (pavilion 370 verts, 189 faces,
4 faces facing +-Y). Side Pitch 2.9 -> arches at y = +-1.45, 0.48 gap: pavilion 874 verts, 445 faces, 82 faces facing +-Y and 67 facing
+-X (arches on the river face and both perpendicular side faces). Re-run film_gn.py only.

## Overlay render pipeline + first fit attempts (30 Dec): scripts/film_overlay.py
film_overlay.py renders the chosen *_cam camera in its scene (Cycles CPU, 8 threads, 480x270, 12 samples) and writes a side-by-side
sheet against the caption's reference frame to out/film/overlays/<KF>_overlay.jpg.
KF-26 (24 mm palace look up): render shows geometry - a tall mass left, a rounded tower-like form, terraces and a sky band - usable
for fitting.
KF-07 (50 mm archway framing): both the old (0,8,3.8) and the new inside-the-pavilion (-2,1.5,1.8) positions render a blank grey
surface. The expected view through the pavilion's middle front arch (world x -2, wall y -3.3, opening z 1.0..2.21) is NOT what the
camera sees, so before any archway shot can be fitted: check the pavilion object transform (rotation would put the local -Y wall on
another side) and the arch opening height against the camera height (camera 1.8 sits only 0.4 below the 2.21 apex).

## Pavilion roofs/plinth/spire/finial were stacked at the pavilion origin (30 Dec)
Chasing the blank KF-07 render: raycast from (-2,1.5,z) hit 'pavilion' 0.1 m from the lens; dumping the pavilion's GN instances showed the
Plinth, Roof, Drum, Spire and Finial all at the pavilion origin (-2,1,0) with only the 4 pillars at their corners. Cause: single_at() put the
Z into a Set Position node's Position default, which did nothing (points stayed at 0). Fix: put z into the GeometryNodePoints node's own
Position input. Instance dump after the fix: finial 10.6, spire 7.95, drum 5.2, roof 4.45, plinth 0.5, pillars at the four corners z 2.6.
Gotcha for future probes: object.matrix_world is stale in background mode until the depsgraph is evaluated - read .location/.rotation_euler
instead (the camera had NOT moved to the origin; only matrix_world read as zero).
KF-07 (inside pavilion, (-2,1.5,1.3), 50 mm, yaw 180, horizon 0.50) still not verified against the reference; next: re-render the overlay
and judge the arch opening against r-008, then walk the rest of the shot list with film_overlay.

## KF-07 placed to match the reference arch framing; overlay renders still hard to read (30 Dec)
Reference r-008: partial arch at the left edge, a pier at x 0.15..0.38, the main arch opening x 0.40..0.95 (centre 0.68), centre y 0.48.
Numeric predictions from the pavilion (arch centres local x -2.9, 0, 2.9; half-width 1.21; wall y -3.1; camera FOV 50 mm at 4.6 m gives
half-width 1.66 m): camera x -2.6, y 1.5, z 1.3, yaw 180, horizon 0.52 puts the main opening at x 0.32..1.04, the partial arch at
0..0.17 and the pier at 0.17..0.32 - matching the reference layout. Verified by world_to_camera_view on the wall corners.
film_overlay.py now takes OVERLAY_SPP (default 48). Even at 48 samples the plain default-material Cycles render is a noisy grey mass;
the VLM reads the arch openings as "jagged skyline over a pale slab" (x 0.45 and 0.97) - provisionally consistent but not a reliable
judge. Next: give blockout objects flat emission colours (wall dark, ground mid, water blue, sky light) so overlays read cleanly, or
judge alignments numerically from the projections rather than by VLM.

## Flat-colour overlays; KF-07 now matches the reference layout (30 Dec)
film_overlay.py now assigns flat emission materials per object category (water blue, far bank/trees green, boats brown, masonry taupe,
steps/park grey) and a light-blue world; default 16 samples. The render finally reads clearly (no noise).
Screen x = 0.5 - dx / (2 * half_width_at_wall), dx = world_x - cam_x (a camera looking -Y has screen right = -X), half width 1.66 m at 4.6 m.
KF-07 final: (-1.4, 1.5, 1.6), 50 mm, yaw 180, horizon 0.50. Render: partial opening at x 0..0.12, pier 0.12..0.27, main opening 0.27..0.95,
openings y 0.20..0.76 with green/blue visible through them. Reference: partial 0..0.08, pier 0.15..0.38, main 0.40..0.95, y 0.08..0.85.
Remaining mismatch is in the ARCH ASSET, not the camera: the cutter opening is 2.42 wide by only 1.13 clear high (z 1.08..2.21)
against a reference arch much taller than wide. Next: make the arch cutter taller (e.g. 2.0 m clear) before re-fitting the archway shots
(KF-07, KF-27).

## Tall arch: Arch Stretch input on GN_Pavilion; KF-07 fitted (30 Dec)
GN_Pavilion gained 'Arch Stretch' (default 1.65) - a Transform scaling the cutter in Z about its origin before instancing, so the clear
opening rises from 1.21 m to about 2.0 m (2.42 wide). KF-07 re-fitted to sit 6.4 m back from the wall: (-1.17, 3.3, 2.0), 50 mm, yaw 180,
horizon 0.50 (the 6.4 m distance comes from the reference opening height 0.77 of the frame at 50 mm: 0.77 * 2 * D * 0.2025 = 2.0 m).
Overlay read: main opening x 0.35..0.96, y 0.06..0.87 vs reference 0.40..0.95, y 0.08..0.85; partial left opening 0..0.21 (ref 0..0.08) and
pier 0.21..0.35 (ref 0.15..0.38). The remaining look difference is the cutter's cusped profile, not placement.

## KF-27 (135 mm archway dripping) placed and checked (30 Dec)
Reference r-030: cusped arch lip at y 0.32..0.38, opening x 0.14..0.82 continuing to the bottom edge; through it an amber-lit stone and a
blue night void. Placed KF-27 at (-2.0, 4.9, 2.82), 135 mm, yaw 180, horizon 0.50 (level camera, 8.0 m from the river wall - the deepest
the pavilion interior allows, back wall at y 5.1; z chosen so the stretched 3.0 m arch lip lands at 0.35).
Overlay: lip 0.34..0.36 and opening x 0.09..0.90 vs reference 0.32..0.38 / 0.14..0.82. Lip height matches; the opening is ~0.13 wider because
the 135 mm compression needs more than 8 m of depth - the interior back wall limits it. Recorded as a blockout limitation, not a camera error.

## KF-26 moved to the landing edge; overlay reads by VLM are not reliable (30 Dec)
Layout from the blend: landing y 1..15 (top z -1), retaining wall y 13..14 (z 2..5), palace_left x -39..-13 y 14..26 z 0..16, tower_left
x -17..-12 z 0..20, palace_right x 4..28 y 16..28 z 0..14, tower_right x 25..30 z 1..21, pavilion x -6..2 y -4..6 z 1..4, water z -2.
KF-26 is now (-15, -3, -1.4), 24 mm, yaw 16, horizon 0.0 (= pitch up 22.9 deg, the full half-angle of 24 mm, matching the look-up).
The first placement (-8,-3) put the pavilion right in front of the lens (it spans x -6.5..2.5) and the VLM read its wall as "palace mass".
Two VLM reads of the new overlay disagreed on which side the mass rises; the 480x270 flat-colour sheet is too coarse for that judgement.
Decision: stop fitting wide shots by VLM. Compare programmatically instead: segment the reference frame into sky/stone/water by colour at
the same 480x270, and compare the per-column skyline height profile (first row where stone starts) with the render's taupe mask.

## Numeric skyline check: scripts/film_skyline.py (30 Dec)
Renders the camera in flat colours at 480x270 (8 samples), classifies sky in both images (reference: bright low-saturation or blue-hue;
render: light-blue world colour), and prints: sky IoU, sky area fractions, mean |skyline row difference|, and the left/right mean signed
difference (+ = render skyline lower = render buildings lower than reference). Writes out/film/overlays/<KF>_masks.jpg (red = ref sky only,
cyan = render sky only, yellow = both).
First run: KF-07 IoU 0.22 (ref sky 0.29, render 0.19; left -2 px, right -56 px: right side skyline 56 px too high);
KF-15 IoU 0.12 (left +89, right -125: the two halves pull opposite ways - the skyline slopes the wrong way);
KF-26 and KF-20: render sky 0.00 (ref 0.05 / 0.11) - either the camera has no sky in view (KF-26: palace fills the pitched-up frame) or
the night-frame classifier counts lamps/haze as sky (KF-20). Classifier needs a night branch before night shots can be judged by it.

## Skyline check: night branch + 8-band sky profile (30 Dec)
film_skyline.py now detects night frames (mean V < 0.30) and classifies night sky as blue-hue (190..265 deg), V < 0.45, B > R (lamps and warm
haze no longer counted), and prints the sky area in 8 column bands. Numbers: KF-26 ref sky per band 0 0 .13 .15 .15 .23 .31 .50 (sky grows
rightward, upper right) vs render 0 everywhere - the pitched-up 24 mm frame at (-15,-3) is filled by palace_left (x -39..-13, z to 16) and
the facade fills the gap; pull back / move right. KF-20 ref 0.50 0.37 .07 .06 .01 .01 .03 .03 vs render 0 - same class of error.
KF-15: reference sky reads 0 in every band (night frame, no sky in the shot) - the skyline metric does not apply; judge that shot on object
positions instead. KF-07 (daytime, the one verified by eye): ref 0.56 0 0 0.42 0.67 0.59 0.09 0 vs render 0.28 0.27 0.06 0.08 0.28 0.28 0.25 0.04 -
the render has sky where the reference has the wall (bands 1-2) and the reference's sky through the arch (bands 4-6) is smaller in the render.

## KF-26 fitted by sky-band sweep (30 Dec): IoU 0.00 -> 0.25
Ran 14 candidate cameras through the skyline metric (render 4 spp, 480x270, sky band areas vs the reference's 8 bands) in three sweeps.
Reference bands (night): 0 0 .13 .15 .15 .23 .31 .50. Best: (-9, -7, -0.5), 24 mm, yaw 4, horizon 0.10 -> render 0.04 .04 .04 .04 .04 .09 .35 .31,
IoU 0.25 (was 0.00 at (-15,-3, -1.4) and stay-at-0.00 at (-10,-6) etc.). Left bands still 0.04 where the reference has 0 (a sliver of sky over
palace_left's top) and the reference's mid bands .13-.15 are not sky in the model (likely bright wet stone/rain haze classified as sky).
Kept: (-9.0, -7.0, -0.5), horizon 0.10, yaw 4. Same sweep method applies to KF-20 and the remaining ghat wide shots.

## KF-20 (85 mm Amber Diya, night close-up) placed as a blockout placeholder (30 Dec)
Reference r-002: a two-flame brass pedestal diya on a wet carved ledge centre (x 0.44..0.56, y 0.42..0.63); soft background: river and
moored boats left/upper-left, blurred steps/walls/bokeh upper centre-right. Our blockout has NO diya prop yet (asset list item for the
blockout-to-asset pass: small pedestal lamp + flame). Camera placed low at the landing edge looking along the shore: (6.0, 1.6, -0.6),
85 mm, yaw 90 (forward -X, screen right +Y = landing/buildings, river on the left), horizon 0.50. film_seen: shed posts, red cloth, stall
tarp, facade_left, pavilion, merlons_left - the market side is in the 85 mm field; the river sits at the left edge as in the reference.
Skyline metric not applicable to this close-up.

## All 40 camera overlays rendered + 4 review sheets (30 Dec)
Ran film_overlay.py over every *_cam camera (40 renders) and stacked reference|render pairs into out/film/overlays/sheet_0..3.jpg
(9 rows each, yellow KF label). Triage of sheet_0 (KF-02..KF-10) by eye: ok KF-03, KF-07 (the verified ones); wrong:
KF-02 (blank sky + plane, no step/flower macro), KF-04 (uniform beige wall, no boat), KF-06 (empty pale surface, no railing/puddle),
KF-08 (blank wall over stubby columns, no tall colonnade perspective), KF-09 (oversized foreground blocks, no subject), KF-10 (oversized
wall/arch blocks the wide ghat view). KF-05 read uncertain (labelled 28 mm park shot; reference read as a ghat wide - frame mapping to check).
Sheets 1..3 (KF-11..KF-34) not yet triaged. These are blockout-level cameras: several "wrong" rows are missing props (flower, diya, person
silhouette) rather than camera error; separate the two before moving cameras.

## Frame-map bug fixed + triage of all four overlay sheets (30 Dec)
Bug: FRAME in film_overlay.py / film_skyline.py had no entry for KF-01, KF-03, KF-05, KF-25 (the four solved cameras), so they fell back
to r-000; that is why KF-05's sheet row looked like a ghat wide. Added KF-01 r-000, KF-03 r-005, KF-05 r-001, KF-25 r-003 and re-rendered the
four overlays; sheets rebuilt.
Triage (VLM read of the flat-colour renders; "wrong" = gross framing only):
ok: KF-03, KF-07, KF-11, KF-14, KF-20, KF-22, KF-32.
wrong: KF-02 (no step macro), KF-04 (wall, no boat), KF-06 (empty), KF-08 (columns too short), KF-09 (foreground blocks), KF-10 (wall blocks),
KF-12 (lantern too small/block big), KF-13 (blank wall, no steps), KF-15 (opening too large), KF-16 (foreground pier, bridge lost),
KF-17 (blank), KF-18 (mirrored: trees/water sides), KF-19 (blank), KF-21 (inside geometry), KF-23 (wall hides boat), KF-24 (blank, no arch),
KF-26 (foreground wall), KF-27 (opening distorted - conflicts with the numeric check earlier), KF-28 (oversized tree wrong side),
KF-29 (blank), KF-30 (wrong bank), KF-31 (empty, shrine tiny), KF-33 (wrong side), KF-34 (foreground where ref is near-black).
Caveats: many are missing props/lighting not camera error (flower, diya, bowl, oar, hand, person); KF-34 is a fade-to-black frame so no
framing target; the 480x270 VLM read disagrees with the numeric KF-27 check - trust the numbers where both exist.
Note: the KF-01 and KF-25 shots are the two solved wide cameras (Munshi_Ghat_cam = KF-01, Millennium_Park_cam = KF-25), so their
overlays are Munshi_Ghat_cam_overlay.jpg and Millennium_Park_cam_overlay.jpg, not KF-01/KF-25 named. 32 KF-* overlays + 2 wide = the 34 shot cameras.

## "Blank wall" shots were cameras inside the pavilion; 5 re-placed (30 Dec)
Raycast from each flagged camera (centre + 4 half-frame rays): KF-04, KF-13, KF-17, KF-19, KF-29 all hit 'pavilion' at 0.5-6 m - the pavilion
(x -6.5..2.5, y -3.5..5.5, walls z 1.0-4.2, roof/drum/spire above) now covers the landing centre where those cameras had been placed before it
was built. KF-13's straight-down camera at (2,4,10.5) was looking at the pavilion's own finial (z 10.6).
Re-placed: KF-04 boat prow -> (-1.0, -14.0, 0.0), 35 mm, yaw 0 (over the water behind boat_0's canopy; rays now hit boat_0 and the façade).
KF-17 oar dip -> (5.5, -12.0, -1.5), 50 mm, yaw 69. KF-19 pre-diya -> (8.0, 2.5, -0.7), 50 mm, yaw 180, horizon 1.0 (looking down to the ledge edge).
KF-29 -> (-14.0, 1.5, 0.3), 35 mm, yaw -90, horizon 0.52 (along the landing, pavilion at 7.5 m ahead). KF-13 -> (6.0, 1.2, -0.5), 50 mm, yaw 180, horizon 0.62.
Overlay verdicts after the move: KF-04 ok, KF-29 ok; KF-13 still reads as bands (needs a diagonal look along the flight: yaw ~135 from the
stair head), KF-17 still fills the frame with the hull at 2-4 m (water must be on the left: move out to ~(7,-13,-1.5) yaw ~60, the hull on the
right third), KF-19 reads almost all water (the ledge is at the very bottom; camera needs to be ~1 m back from the edge or lower).
Boat layout for these placements: boat_0 x -5.5..1.5 y -11.5..-9.5 z -2..-1.1; boat_1 12.5..19.5; boat_2 26.6..33.4; skiff_0 4..8 y -13.2..-12.8;
stall_tarp 6.7..9.3 y 4.5..6.5; shed posts -15.3..-12.7 y 5..7; landing y 1..15 top z -1; water z -2.

## KF-13, KF-17, KF-19 second pass (30 Dec)
KF-13 -> (8.0, 1.2, -0.3), 50 mm, yaw 135 (diagonal down the flight), horizon 0.62: overlay reads ok (ground mass, water wedge lower right).
KF-19 -> (8.0, 3.2, -0.7), 50 mm, yaw 180, horizon 0.85: overlay reads ok (bottom ledge strip, water, boat bar beyond).
KF-17 -> (14.0, -13.5, -1.4), 50 mm, yaw 90 (looking -X along the hull from the river side; right = +Y = the boat). Raycast: right ray hits
boat_0 at 14 m, lower-right hits water at 13 m, centre/left clear to the horizon - hull on the right third, open water left, as r-020.
Raycast sweep of the other flagged ghat/park cameras (KF-02,06,08,09,10,12,15,16,18,21,23,24,26,28,30,31,33): none blocked (nearest hits 3-13 m,
most rays clear sky/water); those rows are composition or missing-prop issues, not cameras inside geometry.

## Park layout bboxes + three park cameras re-placed (30 Dec)
Millennium_Park: pavers x -9.8..8.2 y -5..1 z -0.2..0; picket_fence y -4.4 (z 0..0.9); benches y 0.1..0.6, bench_white y 0.6..1.2;
lanterns at x -9,-3,3,9 y -0.3 z 0..4; colonnade x 3..9 y -10..-5 columns at (4,-5.5),(8,-5.5),(4,-9.5),(8,-9.5) z 0..5.5, ceiling z 5.5..5.8,
backwall y -10.4..-10 z 0..6.2; trees x -10,-2,10 (canopy z 3.5..7.5, y -8..-3); palms x -8,18,22,26; bridge deck x -157..-143 y -10..330 z 9..11,
pylons at y 57..63 and 297..303 z 0..60; park_water z -1.4; highrise x 37..47 y -45..-35 z 40; launches x 16..33 y 9..13.
Re-placed (raycast-confirmed): KF-06 puddle mirror -> (0, -1.5, 0.25), 50 mm, yaw 180 (fence 3 m ahead, pavers below, low over the wet floor).
KF-08 colonnade tilt -> (6, -1.5, 1.2), 24 mm, yaw 180, horizon 0.15 (up-tilt; column_0 right and column_1 left at 4 m, ceiling at 9 m).
KF-16 distant bridge -> (-2, -2, 1.5), 135 mm, yaw 67, horizon 0.42 (centre ray on pylon_60 at 158 m, bridge deck 153 m).

## Park outset cameras from the refs (30 Dec)
Read r-021/027/031/033/036 (KF-18, 24, 28, 30, 33): KF-18 lone bench x~0.23, water/balustrade left, trees+path right, slight down tilt;
KF-24 85 mm classical stone arch left two-thirds, warm flare right (no arch asset in the park blockout - missing prop/architecture);
KF-28 lamp at centre, indigo river+bridge left, promenade receding right, level; KF-30 lit bridge centred, river sheen, railing bottom-right,
level; KF-33 river left, railing diagonal bottom-left to right-centre, promenade + lamp row vanishing right-centre, level.
Re-placed (screen right = (cos yaw, sin yaw); water/fence at -Y = LEFT when looking -X, i.e. yaw 90):
KF-18 (2.0, 1.6, 1.5), 28, horizon 0.52, yaw 90 - benches sit at y 0..1.2 so from y 1.6 they are on the left, water further left (raycast: lantern_post_1 at 5 m, water 200 m).
KF-28 (6.0, 0.0, 1.6), 28, horizon 0.50, yaw 80 - lamp line and bridge ahead (158 m to the deck, above the level ray), wat.
KF-30 (-4.0, -5.2, 1.5), 28, horizon 0.50, yaw 90 - from the water side of the fence looking -X: railing on the right of the lens (fence at y -4.4), bridge centred 146 m.
KF-33 (8.0, -2.5, 1.6), 24, horizon 0.50, yaw 90 - raycast: centre clear, right-lower rays hit lantern_post_2 at 5 m and picket_fence at 5 m (railing + lamp row on the right).
Note: park_water is an infinite plane at z -1.4, so the land side reads as water too in renders; the park asset pass needs the water clipped to the river side.

## Ghat batch 2 from the refs (30 Dec): KF-02, 09, 10, 21, 23, 31
Reference facts: KF-02 marigold/puddle macro x 0.38, low, tilted down; KF-09 woman from behind x 0.48, steps+buildings left, river/boats right,
normal, level; KF-10 wide ghat/temple x 0.33, buildings left, open teal river right, high vantage, tilted down; KF-15 balcony/window framing river
(normal, level) - no balcony/window asset in the blockout, still open; KF-21 warm-lit steps with umbrellas x 0.44, buildings left, river right,
normal, slightly down; KF-23 floating diya x 0.62 over water, dark boat behind, low water level, slightly down; KF-31 lone umbrella figure on
steps x 0.72, steps left, river+boat right, high, tilted down.
Placed (along-shore views use yaw -57: forward (+0.84,-0.54), screen right (+0.54,-0.84) = river side, left = the ghat):
KF-09 (-8,-9,0.2), 85, yaw -57, horizon 0.50 (raycast pavilion 9 m left, flight_down 9 m);
KF-10 (-12,-6,6.0), 35, yaw -57, horizon 0.65 (high, tilted down; pavilion 6-10 m, water right);
KF-21 (-12,2.0,0.2), 35, yaw -57, horizon 0.53 (landing 7 m, pavilion 6 m);
KF-23 (-3,-7.5,-1.6), 50, yaw 180, horizon 0.55 (boat_0 at 3 m, water 6 m below);
KF-31 (-16,6.0,2.5), 35, yaw -57, horizon 0.68 (facade_right 13 m, landing 14 m, water 50 m right);
KF-02 (0,1.6,-0.55), 85, yaw 180, pitch -35 override (raycast now hits water 3.2 m ahead - the landing surface reads as water here, fine for a wet macro).
KF-12 unchanged (lantern_2 at 3 m, verified earlier). KF-15 waits on the balcony/window asset.

## Blockout props the references need: scripts/film_props.py (30 Dec)
Adds simple boxes to Munshi_Ghat (run after film_build + film_gn; it replaces its own objects by name):
prop_diya_foot/bowl/flame at (3.5, 1.6, -0.97/-0.90/-0.80) - KF-20 (camera moved to (6,1.6,-0.85) so the diya sits 0.15 m below the axis at 2.5 m;
raycast: centre ray hits prop_diya_flame at 2.5 m, lower rays hit bowl/foot);
prop_bowl at (8.0, 1.0, -0.95) - KF-19 (centre ray hits it at 2.1 m);
prop_marigold at (0.0, -1.04, -2.33) - KF-02 (water plane near the landing edge measures z -2.4, not -2; rays from the -35 deg camera hit water
at (0,-1.04,-2.4) so the flower box sits just above that; centre ray now hits prop_marigold);
prop_oar (7.0 x 0.06 x 0.06 box, pitched -14 deg, yawed 6 deg) at (5.0,-11.9,-1.45) - KF-17 (thin, so the 5-ray probe misses it; judged by the overlay);
prop_window_l/r/b/t: a 0.4 m thick wall at y 12.6 (x -4..4, z 2..10) with an opening x -1.5..1.5, z 4.5..8.0 - KF-15 window/balcony frame.
KF-15 camera moved to (-0.4, 16.2, 6.2), 35 mm, yaw 180 (3.6 m behind the wall): rays pass through the opening (centre clear, left-lower
hits pavilion at 14.3 m, right-lower water at 101 m) - balcony frame + river + pavilion as in r-018.

## Post-fix overlay triage (30 Dec, after the camera + prop pass; sheets 0 and 1 read)
sheet_0 (KF-02..KF-10): ok KF-03, 04, 05, 07, 08, 10. wrong: KF-02 (reads blue water + one tan square: the camera looks at water, not a step
tread with the flower), KF-06 (grey planes + two bars, no diagonal railing/puddle: needs a low diagonal view along the fence), KF-09 (no person -
needs a person silhouette prop).
sheet_1 (KF-11..KF-19): ok KF-11, 12, 13, 16, 17 (KF-13 and KF-17 now accepted, props/along-shore work reads). wrong: KF-14 (hand prop missing),
KF-15 (window wall not reading as a frame: the opening fills the lens, the wall jambs are outside the frame -> move back or narrow the opening),
KF-18 (reads mirrored: tree left / water right -> yaw should be -90 side with water right? verify against the convention), KF-19 (bowl/boat interswapped
vs ref; bowl should be centre-left on the ledge, boat beyond upper left).
Not yet re-triaged: sheet_2 (KF-20..KF-29) and sheet_3 (KF-30..KF-34).

## Honest comparison against /home/riju279/Downloads/blagent_film.blend (owner's note, 30 Dec)
Owner: the reference blend's blockout is "not even good enough" and ours is far below it. Measured both with blend_study / bpy:
REFERENCE blend: 23459 objects, 5979 meshes, 103 materials (procedural nodes: noise/voronoi/map-range + bump, wet roughness), 211 lights
(177 point + 34 sun, one sun per shot), 3918 GN modifiers (2 kits: KIT_array - instances between points A and B with random scale/rotation -
and KIT_scatter), 17704 shared-mesh instances, 15.9 M verts / 8.4 M tris, 34 cameras (KF01..KF33), one scene PER KEYFRAME (36 scenes).
Parts are parametric meshes with the parameters baked into the name ('arch', w, h, ...; families: tube 1042, lathe 704, box 152, arch 98,
leaves 53, boat 12).
OUR blend (hitch_film.blend): 254 objects, 218 meshes, 0 materials, 2 lights, 10 GN modifiers, 285 instances, 3914 evaluated verts,
3 scenes (MASTER, Munshi_Ghat, Millennium_Park), box-only assets, flat colours only in the overlay renders.
Gap: x4000 verts, no materials, no lights, no part families, no per-shot scenes. The blockout has to be rebuilt at that level:
1) parametric part families (lathe/tube/slab/arch/leaves) with baked names - started in scripts/film_parts.py (smoke test OK:
baluster 168 v, rail 36 v, slab 24 v, leaf clump 24 v; stone_material with noise colour/bump/wetness);
2) procedural materials per family (stone, wet stone, plaster, wood, metal);
3) lights per shot (sun + point lamps), one scene per keyframe like the reference;
4) KIT_array / KIT_scatter for steps, balusters, lamp rows, leaf clumps;
5) cameras re-solved in the rebuilt scenes.
