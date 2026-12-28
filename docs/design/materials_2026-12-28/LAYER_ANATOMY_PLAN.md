# Layer anatomy of every material: what shows when the surface is cut (28 Dec 2026)

The rule (owner): a wall is a construction, not a coat. Damage goes in depth; what appears at each
depth is a different physical layer with its own material, own channels and own roughness. For every
construction material list the layers from outside in, what damage exposes each one, which
orientation it shows on, and how it degrades in the open. Every layer is a full material (albedo,
roughness, height/normal, metal, coat, sheen) in a reusable node group; the masks of ONE family
combine n causes (n of them), not n-squared across the scene (families are independent), so cost
stays linear per material.

## 1. Timber-framed daub wall (lime render over daub over wattle over frame)

From outside in:
 L1 limewash coat (0.3-1 mm): pale warm off-white, rough 0.84, chalky, sheen 0.25. Fails by flaking
    in small scales (5-20 mm) on the damp/sun-exposed side; flakes lift at the rim (lighter edge).
 L2 lime+sand render (10-25 mm): light buff-grey #a89f8e..#c0b6a2, rough 0.78, fine sand grain
    (0.5-1 mm), trowel ridges 3-6 mm, hairline shrinkage cracks. Exposed where L1 is gone; the rim
    shows the render thickness (a 1-3 mm step).
 L3 daub core (clay + straw + silt, 60-120 mm): ochre-brown #6e5e48..#8a795c, rough 0.92, soft,
    straw fibres 1-3 mm sticking out, drying cracks 2-8 mm wide, crumbs. Exposed in deep losses.
 L4 wattle / lath (hazel rods or split lath, 15-30 mm): dark brown #3a2f22, vertical rods or
    horizontal lath, a 2-5 cm recess behind the daub face. Exposed only in the deepest losses.
 L5 timber frame (oak) own material: see 2.

Where (causes): loss starts at the plinth (rising damp 0-0.6 m), at the corners (two exposed
arrises), under the eave drip line, around opening jambs/sills. Deepest losses only where two or
three causes overlap (base x corner, base x opening).
Orientation: sun faces keep L1 longest; the north face carries moss at L2/L3; chips show fresh,
less bleached, slightly darker material on the cut face; the cut's vertical lip is lighter.

## 2. Oak frame (posts, beams, braces, lintels, pegs)

From outside in:
 L1 weather shell, silver-grey #8a8578..#a39c8c, rough 0.82, 10-20 mm deep (UV + rain + wind).
 L2 raw wood beneath, warm grey-brown #6b5b45..#8a7558, rough 0.70, exposed where the shell is
    chipped/rubbed (edges, arrises, peg holes).
 L3 checks and splits along the grain (5-15 mm deep, 1-4 mm wide): dark interior #2e261c.
 L4 end grain at cut ends: absorbent, darker, rot at the wet ends, cracks radial.
 L5 iron pegs/nails: rust bloom (oxide staining around the peg) and dark streaks running DOWN.
Where: top faces bleached grey, undersides and joints damp dark (rot and fungus in the joint
crevices), beam ends at the wall checked, bottom 0.3 m of posts wet and chipped, pegs at joints.
Orientation: checks always along the grain axis; end grain only on cut faces; drip stains run down.

## 3. Stone plinth and rubble wall

Layers: L1 stone face (hard vs soft beds: hard stands proud, soft recedes), rough 0.78-0.86;
 L2 fresh fracture inside a stone: lighter/darker fresh surface, sharp facets, rough 0.88;
 L3 mortar (lime+sand 10-20 mm joints): pale grey #b0a999, soft, erodes recessed first;
 L4 earth/void behind missing mortar: dark void or packed dirt, moss roots.
Damage: arris chips and spalls (5-30 mm) on corners and bottom 0.4 m, mortar eroded deepest low,
lichen on the shade face, wet line low. Orientation: spalls show a fresh facet at a different
angle, brighter; wet line horizontal at the capillary height; lichen on faces away from the sun.

## 4. Roof shakes / shingles

Upper face sun-bleached grey, rough 0.85, checks along the grain; underside damp; edges torn and
thinned at the course line; moss and litter in the gaps and along the eave course; where a shake is
worn through, the raw wood (L2) shows. Orientation: whole weathering follows the slope: upper ends
bleached, lower ends wet and mossy.

## 5. Painted frames, shutters, doors (painted timber)

Layers: paint (2-3 coats, colour; the coat chips first on arrises and slat edges showing primer,
then bare wood #8a7558); primer (dark grey undercoat); wood (grain along the stile);
iron hinges/handles (rust, bright worn edges at the swing line).

## 6. Ground and water

Soil (L1) -> sand/gravel (L2, exposed in channels and scoured ruts) -> bedrock (L3, hard beds only
where erosion stripped the cover); sediment in hollows; water: one plane per basin level;
weed roots and moss where wetness 0.06-0.12; ripples only in wet sand near the puddles.

## 7. Masks and channels (both ways)

- Material nodes: each family is a node group (Wall_Daub, Frame_Timber, Plinth_Stone,
  Roof_Shake, Frame_Painted, Ground, Water) with inputs: Position, Normal, the two UV maps
  (Default, Mask), and a cause set (low, corner, edge, facing, under, cavity); outputs: Base Color,
  Roughness, Height (mm), Normal, Metal, Coat, Sheen, AO. Every family carries ALL channels;
  a family without height or roughness does not compile into the scene.
- Variations: each family has 2-3 instances (same graph, different constants: limewash rough
  0.76/0.84/0.90 and value; stone damp/dry; timber bleached/wet) picked by broad cells at 1-1.5 m.
- Composition rule: per family, masks enter as a SUM of causes (n); across families there is no
  interaction (each wall part has its material slot), so the system is n, not n-squared.

## 8. Order of work

1. Wall_Daub group with L1..L4 (height per layer in mm), chip attribute from geometry cutters.
2. Frame_Timber with checks/end-grain/pegs.
3. Plinth_Stone with spalls.
4. Roof_Shake, Frame_Painted, Ground, Water.
5. Boolean cutter pass inside WallPanel (before bevel/subsurf) writing the chip attribute.
6. Four-light shoot script (rake, high, opposite sun, sky) per material to judge.
