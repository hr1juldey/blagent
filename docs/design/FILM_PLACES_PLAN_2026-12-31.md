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
