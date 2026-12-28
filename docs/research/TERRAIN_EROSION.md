# Terrain erosion: how the real tools do it, and the harness's system (room C6, 28 Dec 2026)

## What the tools do (measured from their documentation)

| tool | hydraulic | thermal | wind | cracks / joints | scale |
|---|---|---|---|---|---|
| Houdini HeightField Erode 3.0 | RAIN DROPLETS: precipitation with a density (droplet spacing = channel spacing), inertia, particle life, erosion rate, deposition rate, removal rate; "Grid Bias" is a knob for the lattice-direction artefact | WEATHERING AGAINST A BLURRED HEIGHT: a cell higher than the blurred heightfield is exposed and erodes (a relaxation), down to a Cut Angle; debris piles below the Repose Angle | Wind Removal Rate: a fraction of the thermal debris is carried away instead of deposited | via masks (Erodability: initial and slope factors) | cascade of erosion nodes at Feature Size 12 then 5 |
| Gaea Erosion_2 + Thermal_2 | hydraulic solver with Duration, Downcutting, Erosion Scale, Rock Softness, Shape (sharp ridges or rolling); outputs Flow, Wear, Deposits | talus at a Talus angle with Anisotropy (a directional bias: wind or gravity), Feature Scale in metres, Sediment Removal | through the anisotropy | Mudcrack, Crumble nodes (the plates) | a node per scale |
| World Creator | droplet erosion, real time | thermal erosion | a wind erosion filter (streaks, dunes) | rock filters | layer stack |
| Blender A.N.T. Landscape | Hans Beyer's droplet erosion (pure Python, one pass, baked into the mesh) | thermal erosion in the same script | none | none | not modular, not cached (the owner: good but not modular, not scalable) |
| papers | Musgrave 1989 (the synthesis: weathering + hydraulic + aeolian ripples by saltation and creep), Mei 2007 (virtual pipes), Stava 2008 (pipes + thermal), Cordonnier 2016 (stream power + thermal + uplift, large scale) | talus relaxation | Onoue and Nishita (sand by saltation and creep) | | |

## The pattern the owner asked for

Hydraulic and wind erosion MIX with thermal cracking: steep edges first (ridges form easily on steep flanks), the
freeze-thaw joint set (a weakness network), water and wind entering the joints, the plates rounding off into ridges
between channels that branch downhill (not rills all one way: that reads as wind erosion on a plane).

## The harness's system (the TerrainErosion group, modular)

A geometry-node group of its own, reusable on any heightfield, holding the simulation zone (the frame is the stage,
the bake the cache). Inputs: the lattice (a grid mesh whose vertex z is the height), the knobs. Outputs: the eroded lattice
with `er_wear` (all the erosion so far), `er_deposit` (all the deposition), `er_flow` (droplet traffic), `er_inctot`
(wear minus deposit). Per frame, on a lattice FINER than the terrain mesh (ErosionRes), applied to the mesh by
BILINEAR sampling (simulate higher, apply lower: no jaggies):

1. HYDRAULIC, droplets (Houdini's precipitation, Hans Beyer's method): each droplet has a position, a velocity with
   inertia, water, sediment; capacity = Capacity x speed x (1 + Joint x joint); it erodes Rate x (capacity - sediment)
   along its path through a brush of Brush metres and deposits Deposit x (sediment - capacity); water evaporates
   (Evaporation) and the droplet dies in a pit, at the border, or of age, then rains again at a random place. The
   droplets follow the lattice gradient, so there is no lattice direction (Houdini's Grid Bias stays at zero here).
2. THERMAL weathering (Houdini's rule): the lattice height is brushed into a volume and mean-filtered at Feature
   Size metres; a cell higher than that blur by more than the Repose angle moves Weather x the excess downslope; the
   debris lands DOWNHILL of the cell (the deposit sampled at the position shifted along the gradient), less the Wind
   Removal fraction the wind carries off. The wind also biases the exposure (Gaea's anisotropy): the blur is sampled
   shifted upwind by Wind x Feature Size, so windward faces weather more and streaks run with the wind.
3. JOINTS (freeze-thaw cracks): a Voronoi edge distance at JointScale metres is the weakness map; erosion, weathering
   and capacity multiply by (1 + Joint x joint), so water enters the cracks, the plates round off and separate.
4. The droplets' deposits are brushed onto the lattice through a volume (Points to Volume, Sample Grid trilinear): the
   anti-aliased application. A Grid Mean pass on the deposition is the sediment creep.

The Terrain group builds the lattice from its own field, calls the group, and takes `er_inctot` off its mesh by the gate,
capped at ErosionRange. Steep edges come from the landform (MaxHeight 14 at MacroScale 0.02, 28 Dec).

## Open

- Multi-scale passes (Houdini's cascade of feature sizes 12 then 5): a second call of the group at a coarser lattice,
  its result added. Not built yet.
- Wind as saltation and creep (sand physics, Onoue and Nishita): the wind here is a bias and a removal, not a transport.

## Rocks, their erosion, and vegetation (the owner, 28 Dec: fake the secondary erosion, never realize the instances)

Rocks made by different erosions differ (geomorphology, faked here by class, not by simulating each stone):

| class | made by | look (the prototype) | where it lands | size |
|---|---|---|---|---|
| scree, angular | frost shattering on steep jointed rock (thermal) | ico subdivision 1, strong noise displacement, flat facets | talus under steep slopes where the thermal wear dominates | 0.1 to 0.6 m |
| water-worn | fluvial abrasion, roundness grows with transport | ico subdivision 2, low noise, smooth | channel beds and valley floors, where flow ran | gravel in slow water, boulders to 1.3 m where the flow's energy was high |
| ventifact | wind sand-blasting | flattened, faceted, one wind-aligned face | exposed windward faces with little joint cover | 0.08 to 0.3 m |
| boulder | a water-worn stone the flow could not move far | rounded, large | high-energy channels | 0.6 to 1.5 m |

The class is chosen per instance from the lattice's readings at the place (thermal share, flow energy, wind exposure),
the prototype picked by index from a small set; everything stays INSTANCES (Instance on Points), so ten thousand stones
cost ten thousand transforms, not polygons. The secondary erosion of a stone is the class and its size, nothing more.

Vegetation (standing proxies, faked coupling): grass where sediment lies on gentle slopes (deposit over 2 cm, slope
under 25 degrees, not bare bedrock); trees where sediment is thicker and water passes moderately (deposit over 5 cm,
flow 0.2 to 3, slope under 30 degrees), with a bonus along the joints (water holds in cracks). The roots BIND the ground:
the erosion's rate at a cell multiplies by (1 - 0.6 x vegetation) the next frame, so vegetated ground erodes less and the
pattern bends around it (the known vegetation-erosion feedback). The proxies: a trunk and a canopy (two primitives) and a
tuft of crossed triangles, instanced on the final terrain mesh from its own attributes, behind a switch.

Substeps: 4 a frame (the owner's ruling), the droplet chain in a repeat zone, its speed a quarter per step.
