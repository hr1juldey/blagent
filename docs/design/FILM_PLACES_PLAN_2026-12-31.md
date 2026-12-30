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
