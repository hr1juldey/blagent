# Material realism: the research stops here until its spec exists

When to read: when modelling and layout are done and the render still reads as a game engine default. Read it before
touching a shader: nothing in a material is implemented before the research doc's spec names it.

## Where the research lives
1. The research doc is `docs/research/MATERIAL_REALISM_2026-12-23.md` in this repo (blagent), being written as its own
   campaign; it ends in a SPEC, not an opinion. This leaf only routes to it and holds the laws already known.
2. Every finding there cites a source or a measured number; a claim without one is a guess and does not go in a material.
3. The implementation (node groups, a `blagent mat` command, a gate) is the plan AFTER that doc; until then, no node group
   is written in the name of this pack.

## The three laws already known (to be cited by the research, not re-derived)
1. Real albedos are low and desaturated: no pure black, no pure white, few saturated colours outdoors and fewer indoors.
2. Variation lives at three scales, metres, centimetres and millimetres: a single-scale noise reads as "game" at once.
3. Wear follows gravity, touch and water: dirt in crevices, dust on up-facing surfaces, streaks under fixings, polish where
   hands and feet touch, rust where water stands.

## The questions the research must answer (each with the evidence it needs)
1. Albedo: the reflectance ranges and saturation of real materials, from tables (rendering texts), per material family.
2. Variation at three scales, and why single-scale noise reads as a game default.
3. Roughness as a story: correlated with the colour wear, never an independent noise map.
4. Edge wear from curvature or pointiness, broken by noise, revealing the layer beneath (primer, bare metal).
5. Dirt in crevices (AO driven), dust on up-facing surfaces (normal dot up), gravity streaks under fixings.
6. Bump and displacement discipline: subtle, multi-scale, displacement only where the silhouette needs it.
7. Lighting and view transform: the reference's own lights (one window, one bulb), AgX or Filmic, exposure from the
   reference histogram; why a studio HDRI reads as Unreal.
8. The tells of the Unreal default look, as a checklist a gate can test (at least eight).
9. The photo's own evidence: crops of the surfaces, with measured colour ranges and luminance p5/p95 (pixel metrics).

## The gate to come
1. The judge is pixel metrics against photo crops: luminance p5/p95, mean saturation, highlight area fraction, variance at
   three scales, at least four metrics with thresholds.
2. The spec names the node groups it implies (an ageing profile `{age, exposure, touch, moisture, dust}` per material family).
3. Proven on one painted metal and one tiled surface against the photo; the owner judges by eye, the metrics decide.

## What not to do meanwhile
1. No studio HDRIs, no default grey Principled values, no pure black or white, no single-scale noise as "dirt".
2. No model downloads, no GPU: the research is reading and pixel measurements on crops.
3. Do not edit a material in the owner's file; materials are applied in a copy (`04`).

## Verify
```
cd /home/riju279/Documents/code/blagent && ls docs/research/ | grep MATERIAL_REALISM      # the research doc is there before any material work
# after the spec: the Unreal-tell checklist (>= 8), the node groups (>= 5), the judge metrics (>= 4) each present in the doc
```
