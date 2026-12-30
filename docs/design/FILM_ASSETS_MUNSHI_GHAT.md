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
