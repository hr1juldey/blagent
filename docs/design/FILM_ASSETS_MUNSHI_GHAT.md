# Munshi Ghat: asset separation (scene 1), from frames r-000 (KF-01) and r-005 (KF-03)

Rule (owner, 31 Dec): every component starts as a Platonic solid, distorted, welded, assembled; then broken, deformed or weathered.
Small simple components, iterated after the blockout. One scene at a time. People are out of scope.

## A. Ground and water
1. landing_slab: box, 60 x 14 m, top at z 0. Weathering: wet sheen, puddles.
2. step_flight_unit: box 10 x 0.5 x 0.3, arrayed 8 down to the water (run 0.5, rise 0.3), with a 0.05 nosing lip (bevel).
3. step_rise_unit: box 20 x 0.5 x 0.3, arrayed 6 up to the palaces, two flights (left and right of the pavilion).
4. step_landings: a box every 8 steps (the ghat alternates flight and landing).
5. ghat_edge_wall: the river edge of the landing as a low wall with a rounded coping (box + cylinder), 0.6 m.
6. water_plane: plane, displaced (ripples, rain rings); reflects the facade.
7. far_bank_card: a long box with the far bank's massing, mist card in front.

## B. The pavilion on the landing (chhatri): the perpendicular-arch trap
1. plinth: box 9 x 9 x 1.0, moulded top (a smaller box on top).
2. pillar x4: box 0.6 x 0.6 x 3.2 with a base and a capital (two small boxes).
3. arch_wall_front: box 9 x 0.4 x 3.2, three scalloped arches cut (multifoil: cylinder cut + small spheres along the arc), faces the river (-Y).
4. arch_wall_side x2: box 0.4 x 9 x 3.2, two arches each, face ALONG the bank (+-X): perpendicular to the front.
5. roof_slab: box 10 x 10 x 0.5 with a cornice (a wider thin box under it).
6. drum: 16-gon cylinder r 1.8 h 1.0.
7. spire: 16-gon tapered cone r 1.5 to 0.15, h 4.5, with rings (amalaka rings as thin tori later).
8. finial: small tapered cone (kalasha).

## C. Palaces (two masses behind the landing)
1. palace_left_mass: box 26 x 12 x 16, storeys 4.
2. palace_left_corner_tower: 8-gon prism r 2.5 h 20 on a square base, dome (tapered 16-gon), spire.
3. palace_right_mass: box 24 x 12 x 14, storeys 4, with a long balcony (box 20 x 1.5 x 0.3) at each floor and oriel windows (boxes 1.2 x 1.0 x 1.8 projecting).
4. palace_right_tower: 8-gon prism r 2.2 h 22 with a small spire, at the river corner.
5. window_bay: a box 1.4 x 0.3 x 2.0 with a scalloped arch cut, arrayed along each facade (6 per storey per mass).
6. cornice_band: a thin box 0.3 thick at every floor line, arrayed; parapet with merlons (small boxes arrayed).
7. balcony_rail: thin vertical bars (one box instanced), along the balconies.

## D. Temple (nagara, further along the bank, +X)
1. temple_base: box 6 x 6 x 1.5.
2. shikhara: 8-gon tapered cone r 2.4 to 0.7, h 9, with horizontal ring mouldings (thin tori or arrayed thin boxes).
3. amalaka: 16-gon cylinder r 1.1 h 0.4; finial cone.
4. temple_porch: 4 small pillars and a roof slab in front (box + cylinders).
5. red_flags and flag_post: thin cylinder 6 m, flag as a flat box 0.9 x 0.02 x 0.6, lightning rod: a thin cone on top.

## E. Boats (moored at the foot of the flight)
1. hull: box 7 x 1.6 x 0.9, sheared at both ends (a distorted box), inner floor box, 3 thwarts (small boxes).
2. oar: thin cylinder 3 m, blade box.
3. canopy: 4 thin posts + a curved mat roof (a bent plane or a half cylinder) on one boat.

## F. Street furniture and the rain
1. lamp_post: cylinder r 0.07 h 4.5 + head (tapered cone) + arm.
2. plastic_shed: 4 posts + a sloped plane (blue/green tarp), 3 x 2.5 m, near the landing.
3. umbrella: a thin cylinder handle + an 8-gon cone r 0.6 h 0.25 (only as props, no people).
4. flower_shop: a table box 1.5 x 0.8 x 0.8 with baskets (short cylinders) and marigold garlands (torus).
5. wires: thin cylinders (bezier later) between poles, 3 runs along the facade.
6. posters: flat boxes 0.6 x 0.01 x 0.9 on the walls, 6 to 10, random slight rotation.
7. rain: not geometry; later a pass.

## Order of build
A (ground, water), then B (pavilion, both arch faces), then C (palaces), D (temple), E (boats), F (furniture). Blockout of each in
matcap and random colour against the camera backgrounds (KF-01, KF-03), then placement, then the geometry-nodes replacement.

## Street View evidence, Munshi Ghat (30 Dec 2026, his Firefox, computer-use-linux)
Method: the owner's Firefox window was already on Google Maps Street View at Munshi Ghat. Rotation was done by dragging the panorama
(2150,500 to 1350,500 turned about 70 degrees) and by pasting, into the address bar (Ctrl+L, Ctrl+V, Enter, clipboard through wl-copy),
the place URL with only the 75y,<heading>h,<tilt>t token changed. Each load lands on some capture of the spot: capture and photographer
differ per heading (Apr 2016 Eric Johnson, Sep 2017 Nishant Rai, Dec 2017 Pradeep Pal, Mar 2017 Dmitrij Siedluk). Evidence screenshots:
out/film/streetview/sv_035_ne.png, sv_090_e.jpg, sv_189_s.jpg, sv_199_ssw.jpg, sv_226_sw.jpg, sv_261_sw.jpg, sv_270_w.jpg.
What the views show (for the blockout check):
- The ghat is a broad flight of stone steps in roughly 3-4 flights broken by landings, rising to a tall plastered retaining wall; the
  wall carries painted lettering MUNSHI GHAT and Devanagari, pasted notices, and a red recessed doorway at one end.
- Above the wall is a continuous row of buff/ochre stone-and-plaster havelis, 3-4 storeys, with rectangular window bays, arched
  openings on some bays, jharokha balconies, cornice bands and flat parapets. One large cream block with rows of rectangular windows
  stands at the south end; a temple cluster at the north end has one rust-brown ribbed shikhara and 2-3 small pale chhatris.
- Chhatris on the haveli roofs are small pillared kiosks with domed eaves.
- The river lies east; 4-10 long wooden boats (red/white, green, dark hulls) are moored along the waterline, more near the south steps.
- Small vendor stalls with tarps/umbrellas (yellow, orange, magenta, white) sit on the steps; 3-6 small saffron flags on poles near the
  temple and boats; thin overhead wires near the temple/poles; a multi-arm lamp post on the upper terrace.
- Lighting: warm low sun from the south-west, hazy pale-blue sky, green-brown river.
Implications for the model: the retaining wall is the dominant element between steps and buildings (not a plain palace base); the palace
row has mixed bay types (rectangular + arched); the temple shikhara is separate from the haveli row; boats line the river edge.

## Turning a photo sphere programmatically (30 Dec 2026): scripts/streetview_turn.py
Drives the computer-use-linux MCP server over stdio (line JSON-RPC: initialize, notifications/initialized, tools/call
press_key / drag / screenshot): two modes, `--mode url` replaces the 75y,<h>h,<t>t token in a Maps URL pasted with wl-copy then Ctrl+L,
Ctrl+V, Enter; `--mode drag --steps N --snap-every K --dx D --x0 X --y0 Y` turns the sphere with pointer drags on the panorama and saves
a jpeg every K drags (screenshot_file_path must be ABSOLUTE; the call needs window_id of the Firefox window; activate_window first).
A 900 px drag turned about 30-60 degrees (not linear: the sphere keeps inertia), so use --snap-every 3 for 60-90 degree steps.
Captures of the Gaurav Joshi sphere (Feb 2019, pano CIHM0ogKEICAgICEp4rrLw, @25.3055326,83.0096973): out/film/streetview/ps1_h260.jpg,
ps1_h320.jpg, ps1_drag00..05.jpg, ps1_turn00..07.jpg. New facts from this sphere: a big cream sign with a teal border reads Namami Gange
with the sun-and-wave logo and "Kashi ki pawan Ganga tat par" welcome line on the retaining wall; a long bamboo ladder lies along the
wall foot; a red floral cloth with gold motifs spread on the paving; a teal litter bin by the steps; steps are slabs of irregular sizes
with dark damp seams; canopy boats (red, yellow, white-blue) moored in rows, dozens of small boats on the water.

## Reference vs real: what the Street View sweep changes in the asset list (30 Dec 2026)
Written so a context loss does not cost another sweep. "Reference" = the brief frames (r-000, r-005) and the asset list above.
1. ADD retaining_wall (section A/B): the real ghat has a tall plastered retaining wall between the steps and the palaces, about
   4 to 5 m high, running the whole front; plaster patches, painted MUNSHI GHAT letters + Devanagari, pasted notices, one red
   recessed doorway, the big cream Namami Gange sign (teal border, sun-and-wave logo, orange welcome line). The palaces stand
   back behind it on the upper terrace, not directly on the steps.
2. STEPS: real = 3 to 4 broad flights broken by landings, slabs of irregular sizes, dark damp seams, patchwork repairs. Keep the
   flight units but make slabs irregular, add damp seams and repair patches, more landings.
3. PALACES: real = 3 to 4 storeys, buff/ochre stone and plaster; bays mostly RECTANGULAR with only some arched; jharokha
   projecting balconies; cornice bands; flat parapets with merlons; a large plain cream block with rows of rectangular windows
   closes the south end. The 8-gon corner towers with domes and spires in the list are NOT visible in the views: demote to a
   light tower or drop unless the brief frames clearly show them.
4. ROOF CHHATRIS: 2 to 3 small pillared kiosks with domed eaves sit on the haveli roofs (the landing pavilion stays per brief).
5. TEMPLE: real = a separate cluster at the north end with ONE rust-brown ribbed (latina) shikhara and 2 to 3 small pale chhatris
   beside it. Make the shikhara ribbed and rust brown, not a smooth 8-gon.
6. BOATS: real = 4 to 10 long wooden boats moored along the waterline (red/white, green, dark hulls), a canopy-boat fleet (red,
   yellow, white-blue canopies), dozens of small skiffs out on the water. Raise the count, several canopies, add distant skiffs
   as low-poly instances.
7. STALLS: tarps/umbrellas on the steps in yellow, orange, magenta, white (replaces one plastic shed + one umbrella); a blue
   tarp canopy at the lower steps. Flower shop stays per brief.
8. FLAGS and WIRES: 3 to 6 small saffron triangular flags on poles near the temple and boats; thin overhead wires near the temple
   and poles; ONE multi-arm lamp post on the upper terrace; posters on the retaining wall.
9. NEW PROPS seen: a long bamboo ladder along the wall foot, a teal litter bin by the steps, a red floral cloth with gold motifs
   spread on the paving, a green chair/stool by the wall.
10. LIGHT: warm low sun from the south-west, hazy pale-blue sky, green-brown river.
