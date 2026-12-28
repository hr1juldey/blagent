# Material task list (from the owner's feedback, 28 Dec 2026)

Order of work: GEOMETRY first (bevels, displacement, damage), then TEXTURE (masks), then MATERIAL (shading).
Every pass is judged on a RENDER (EEVEE preview for speed; Cycles for the final), never the viewport.

## A. Geometry first
- A1 Bevel every block edge (1-4 cm at wide shot); no razor edges anywhere.
- A2 Real displacement into the mesh: stone plinths/piers/long base (rock noise, cm scale, strong enough to see);
  walls/gables undulate; posts warped; deck and floor boards cupped/warped; stair members worn.
- A3 Wear on stairs: worn tread centres, chipped nosing edges, scratches, dirt at the riser corners.
- A4 Damage on big wood: checks/splits along the grain, sagging, pegs proud, beam ends checked.
- A5 Painted shutters/windows: chipped paint, worn slats, real frames (not a perfect box), glass with dim reflection.
- A6 Daub damage: cracks, dents, patches missing exposing wattle/daub, repair patches.
- A7 Roof construction layers: shingle thickness and bevels, ridge caps; battens, nails, metal plates, joints, fixtures.
- A8 Water as its OWN geometry at chosen levels (puddle discs done); damp fringe on the ground is a material mask.

## B. Materials (layered PBR; think dielectric vs metal)
- B1 Ground: C6 masks (done); stronger normals; murky water; damp fringe stronger; moss 2 to 6 cm; puddles murky.
- B2 Stone: rock faces (displacement + bump), soft mortar, damp at base, moss patches, less graphic contrast,
  rock type varies by place (hard beds stand out, soft beds recede).
- B3 Wood per part: direction (posts/steps Z, beams/deck/floor X, window frames Z), species/age per group
  (posts dark weathered; deck grey sun-bleached; floor warm pine; door dark; windows warm), scratches, edge wear
  (raw wood on worn edges), checks, dirt rising, pegs, no uniform grain across the house.
- B4 Daub: trowel relief, stains 3 scales, leaks under eaves, cracks, dents, grime low, light albedo no clip
  (#736a5e..#b3a794), repair patches, gables not perfect.
- B5 Shingles: per-tile tone, grey weathering, moss in shade/joints, gaps, nail heads.
- B6 Windows/doors: paint layers chipping to wood; iron hinges/handles with rust (metal vs dielectric).
- B7 Metal elements: nails, straps, hinges, ridge flashings: rust, worn bright edges.
- B8 Water: murky (silt scum), rim thickens, reflection, IOR 1.33.
- B9 Vegetation logic sub-masks: water supply (wetness, nearby puddles), shade (normal vs sun vector), slope,
  sediment depth, sun-drying kill; multi-green ramp (done partly).
- B10 Break all perfect symmetries: warped strata (done), warped ripples (done), gated cracks (done), no concentric
  rings; vary scale with location; break at joints.

## C. Light and exposure
- C1 No clipped whites on sunlit daub; open the shadow side; keep a warm key and cool fill; judge by histogram.
- C2 Sun direction and framing chosen for the look (reverse key when it helps).

## D. Process
- D1 Every iteration: detached fast preview render (EEVEE, 3 views) → look → fix; final check in Cycles.
- D2 Keep materials_vN.blend snapshots; never touch the owner's file; commit each pass.
- D3 Later (owner): clouds and sky work come after the materials.
