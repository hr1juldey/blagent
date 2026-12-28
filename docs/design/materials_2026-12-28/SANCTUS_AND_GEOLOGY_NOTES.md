# Sanctus study and geology rules (28 Dec 2026)

## What the Sanctus masters actually are (dumped from the starter zip, ~/.hermes/cache/scratch/sl)

One material = 2 top nodes (one group → Material Output); the master is a node group with 12 to 24 exposed sockets.

- plaster_wall_01 (Buildings/plaster_wall.blend): master 123 nodes. Inputs: Paint Color, Plaster Color, Plaster AO,
  Damage, Cracks, Dents, Stains, Stains Scale, Stain Color 1/2/3, Leak, Leak Color, Leak Roughness, ...
  Noise scales measured in the tree: 20.2 (detail 5.8), 150 (3.9), 16 (5.0), 2.3 (5.6), 17.7 (1.0), 1.72 (6.9), 3.1 (5.2),
  92.7 (1.8); bump strength 1.0 distance 1.0; sub groups: dents_01, cracks_01, normal_bake.
- basic_stone_01 (Stones/basic_stone.blend): master only 19 nodes. Inputs: Color, Metallic, Roughness, Hue, Saturation,
  Value, Holes, Seed, Detail Scale, Overall Scale, Bump, vector. Noise 20 (detail 4); sub groups normal_bake,
  Region Variation. i.e. the stone master is THIN: most of its read comes from the normal bake (height → normal) and
  region (per-area) variation; the geometry does the rest.
- generic_wood_01 (Wood/generic_wood.blend): master 116 nodes. Inputs: Light Color, Dark Color, Roughness, Texture
  Rotation, Aspect Ratio, Knots, Knots Darker, Damage, Damage Color, Clearcoat, Coat Roughness, Coat Tint, Scale, Seed.
  Noise 29.5, 281.6, 122.5, 5.0, 3.7, 2.0; Voronoi F1 at 5 for knots (rings via N_SPHERE_RADIUS); sub groups
  normal_bake, cracks_01, FresnelToSpec.
- The library's reusable modules (lib/smodules): smart modules dirt_normal, rust_peeling_a, edge_wear, moss_ao;
  shaders metal_base, blank_base; masks edge_mask; textures cells_texture; stools: color_variation, combine_normal_maps,
  normal_bake. Categories: Buildings, Stones, Wood, Tiles, Metals, Water, Fabrics, ...
- Doctrine (skill sanctus-family-materials): 3 metric scales on Object coords (2.5 m stains, 10 cm texture, 3 cm grain)
  into colour AND roughness + normal; edge mask by Bevel; AO mask; normal-from-height; per-object colour variation;
  wear is LAYERS with a story (dirt rising from ground, grime in cavities AO x noise, scratches on up-facing flats,
  edge wear Bevel normal . True Normal, cracks Voronoi edge masked by a second F1 so only some remain); substrate
  must contrast in luminance; the edge band must be wider than a screen pixel (1-4 cm at a wide shot).

What we lack vs them: their masters layer 6-10 masks (dents, cracks, stains at three scales, leak, plaster AO) and
bake normal from a height field; ours have 2-4 masks and no leak/dent layers; and their stone read lives in
geometry (bevels, displacement) while our stone is a box with a texture.

## Geology read (what decides which material where)

Sources: Campbell & Twidale, Granite landforms (J. R. Soc. W. Aust. 1997); "Mineralogical controls on the weathering
characteristics of arid continental deposits of the Colorado Plateau" (hdl 1956/10407); "Influence of climate-dependent
variables on deformation and differential erosion of stratified sedimentary rocks" (SciDirect S0169555X22004111);
"Influence of rock properties and rock-controlled landforms" (JGS M58-2021-1); "Predicting sedimentary bedrock
subsurface weathering fronts" (PMC6868182).

1. Differential erosion is the first-order control. Mudstone/siltstone (soft) retreats fast -> low slopes and scree
   aprons; quartz-cemented sandstone -> steep faces, vertical joints, exfoliation slabs; carbonate-cemented sandstone
   -> rounded, spheroidal weathering; granite -> joint-bound blocks, corestones and boulders. On a stratified slope the
   hard beds stand out as LEDGES and the soft beds recede under them (cantilevers, overhangs).
2. Soft/weak beds = the dampest and the most vegetated (they hold water, fail fast); hard beds = bare, dry, fractured.
   So moss does not grow "on the ground": it follows water supply (channels, seep lines, hollows, base of slopes),
   shade (faces turned away from the sun, under rock overhangs, joint mouths), silt/soil accumulation (sediment mask),
   and must be killed by sun drying on exposed faces.
3. Fractures: joints run in SETS (two near-orthogonal vertical sets + bedding planes) and are unevenly spaced; a
   fracture zone weathers faster and becomes a hollow (etch form). No spacing regularity: vary the spacing with a
   low-frequency noise and let some joints die out.
4. Bedding: deposited flat, then tilted/folded/faulted. So strata are NOT horizontal concentric rings: they dip
   (5 to 60 degrees), undulate along strike (the layer thickness changes, beds pinch out), and are cut across by
   erosion. The material must warp coordinates by a low-frequency noise, tilt the layering, vary the layer
   thickness/phase, and break bands with a noise gate. A perfect wave = a coffee cup, not a rock.
5. Climate/aspect/elevation: poles + moisture + freeze-thaw dominate. Shaded faces are moister (moss, lichen, damp
   darkening); sun-baked faces are drier and paler; the weather side is cleaner, lee side mossy; high ground gets
   freeze-thaw blocky talus and thin soil; low ground gets deeper soil, alluvium, wet land, murky standing water.
6. Water: standing water is its own body (a surface at one level cutting the hollows), murky with suspended silt at
   the margins; the wet fringe (damp band, darkened soil, film) surrounds it. It cannot be a roughness value inside
   the ground shader.

## Rules adopted for our materials (v9 list)

- Geometry first (per the owner): bevel every block edge; displace the stone plinths/steps with rock-scale noise into
  real geometry; only then the material cells; no perfect box faces.
- Strata: domain-warped, dipped, variable frequency, noise-gated breaks (done in v8 pass 2 for the ground).
- Sand ripples: warped, not a wave.
- Wood: per-part grain direction + species; add scratches (anisotropic), chipped edges (Bevel + stronger wear),
  checks along the grain, sun-bleached vs sheltered faces.
- Plaster: lower albedo so it does not clip (#736a5e to #b3a794, done); add leak streaks under the eaves and stains at
  three scales over the v9 pass.
- Water: a separate object at a chosen level cutting the low hollows, murky (not clear), wet fringe on the ground.
- Moss: logic = water supply x shade x gentle slope x sediment; killed by sun on exposed faces; several green shades.
