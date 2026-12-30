# Kolkata places: Millennium Park and Prinsep Ghat 1 (photosphere reference, 30 Dec 2026)

Source: 5 Google Maps photo spheres sent by the owner (his Firefox, computer-use-linux MCP).
Sweep: scripts/streetview_turn.py --mode url, headings 0/90/180/270 at tilts 60 (down), 90 (level), 112 (up), 12 shots a sphere.
Shots: out/film/streetview/kol/{kp1,mpA,mpB,mpC,mpD}_h<HHH>_t<TTT>.jpg; contact sheets {prefix}_sheet.jpg (scripts/streetview_sheet.py).
Caveat (owner's rule): these are hand-stitched photospheres, fisheye-warped, cameras not professional. Do NOT solve the camera from
them. Use them to ESTIMATE the asset list and rough proportions only. Some cells repeat or are blank (Maps caching / slow load):
trust a cell only when it differs from its neighbours. Sphere mpA: the 197 degrees level cell is the real pano (colonnade);
its 0/90/180 cells repeated the same riverfront view and 0/60, 90/60 were blank. mpB: the whole down row repeated one ground view.
mpC and mpD turned cleanly in all 12 cells. kp1 turned cleanly in all 12.

## Millennium Park (spheres mpA, mpB, mpC, mpD) - assets seen
1. RIVERSIDE BALUSTRADE: white/cream classical balustrade along the river edge; turned vase-shaped balusters (2 per panel), chunky square
   piers every few balusters with moulded caps, flat white coping. Estimate (eye level 1.7 m): coping about 1.0 to 1.1 m high, baluster
   about 0.65 m tall, 0.14 m at the belly, panel about 1.5 to 1.8 m wide; pier about 0.35 m square.
2. PROMENADE PAVING: grey precast interlocking pavers (small block pattern) with a red-brick band running along the walk; brick-red
   paved plaza sectors; cracks and damp stains near the river edge.
3. BENCHES: green slatted park benches (wood slats, dark frame, back + arm rest) facing the river; also white benches near the
   balustrade; plus CURVED RED-BRICK STEPPED SEATING (amphitheatre rings, 3 to 4 steps high, radius about 4 to 6 m) in the lawn.
4. LAMP POSTS: (a) slim pale-blue/grey poles about 4 to 5 m with a small head; (b) traditional LANTERN posts: dark post about 3.5 m
   with a cross-arm and a hanging four-sided lantern.
5. GARDEN: lawns, clipped beds and flower shrubs, FAN PALMS and broadleaf trees (coconut-style palm crowns), white PICKET garden
   fence about 0.9 m, low red-brick seat walls / planters.
6. FAR SIDE: a tall slender high-rise with a patterned facade beyond the garden (visible at 90 degrees level in mpD); one or two
   distant buildings across the river.
7. RIVER (Hooghly): muddy grey-green water, floating green vegetation near the bank, a landing JETTY/PONTOON with passenger
   launches moored (blue-white hulls, canopy roofs), small rowing boats; sunset over the river in mpC 270.
8. SIGN/SKY: broken cloud sky; no legible park sign in the spheres.
9. mpA 197 level: a PALE CLASSICAL COLONNADE / PAVILION of square columns with a flat entablature stands on a lawn below the cable-stayed
   bridge (Vidyasagar Setu, tall tower + fan of cables). That is the Prinsep Ghat colonnade (the brief's "colonnade bay").

## Prinsep Ghat 1 (sphere kp1) - assets seen
1. RED Ghat STEPS/terraces: terracotta-red stone (not grey), broad steps and landings, green moss/algae streaks in the joints;
   low red stone side walls / parapets with rounded copings; a small red item on a step.
2. TREES: dense green trees overhanging the steps and closing the inland side (the colonnade is hidden/out of frame in this sphere).
3. RIVER + BRIDGE: river on the open side; VIDYASAGAR SETU cable-stayed bridge (tall tower, fans of cables) fills the downriver view
   at 0/270; low hazy far bank with small buildings; blue sky with cumulus clouds.

## What this means for the brief's park assets (do not over-add)
The brief's park list (balustrade, wet paver strip, one colonnade bay, one brass lamp) matches: the real balustrade is classical
white, the pavers are grey with a red-brick band, the lamp can be the lantern post or the slim pole, the colonnade is the Prinsep
Ghat one. Extra background assets worth having as low-poly instances: green slat bench, lantern lamp post, fan palm + broadleaf
tree, white picket fence, red-brick circular step seating, jetty/pontoon with launches, bridge silhouette, high-rise block.

## Bhuvan 2D 2.0 (ISRO/NRSC) measurement session, 30 Dec 2026
Portal: https://bhuvan-app1.nrsc.gov.in/bhuvan2d2.0/ (his Firefox window). URL parameters do not work on this site: type the place in
the on-page search (it had "Princep Ghat, Kolkata District"). The UI is reachable through the accessibility tree (Draw Tool, Draw a
polyline, Measure Area Tool, links "Draw a polyline" etc.; section text "Click to start drawing line."), but the MAP is a canvas:
clicks are by coordinate and the distance labels only exist in the picture.
How to measure (owner's method, works): click Draw Tool -> "Draw a polyline", click the first point, then click (or hover) the second
point: a label with the distance appears at the last vertex ("Click last point to finish line."). The label shows the CUMULATIVE length
of what is drawn so far, one leg = one distance. Take a screenshot and read the label; also read the scale bar (bottom left).
Reading taken (zoom with the 50 m scale bar; 1000-px preview of the 2188-px window: 50 m ~ 39 px, ~ 1.28 m per preview px):
- Hooghly river from the Prinsep Ghat east bank to the Howrah side: first leg 370 preview px -> about 470 m; second leg (upstream
  along the west side) 361 px -> about 460 m; the tool printed 834 m for the two-leg polyline (2 legs = 653 px at 1.28 = 836 m,
  consistent). So the river is about 470 m wide at Prinsep Ghat.
Not yet measured (session left at Kolkata after the search field change to Munshi Ghat was rejected by the site): the Munshi Ghat
river width, the ghat frontage length, the palace footprint, the park promenade width and the bridge distance. Do them in one later
session and log the numbers here; do not trust pixel arithmetic beyond a sanity check, trust the printed label.
