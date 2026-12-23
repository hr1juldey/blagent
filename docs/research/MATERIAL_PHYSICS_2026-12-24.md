# The physics under the judge: light transport, the microfacet BSDF, Principled sockets, and what a pixel can tell

24 Dec 2026. Read before changing a slider rule in `mat_metrics.py` or a family in `mat_groups.py`.
Owner's question that this answers: the match "has to come from computational accuracy", colours and roughness
"don't match", lighting direction matters, the object's material and use and the place's conditions matter. Every
statement below is from the cited source; the consequences for our judge are marked **Judge:**.

## 1. What a pixel is

Kajiya's rendering equation (Immel et al. and Kajiya 1986; the form below from the Wikipedia article, which is the
textbook statement):

    L_o(x, w_o, lambda) = L_e(x, w_o, lambda) + integral over the hemisphere of  f_r(x, w_i, w_o, lambda) L_i(x, w_i, lambda) (w_i . n) dw_i

[W: Rendering equation]. `L_o` is the spectral radiance leaving the point toward the camera, `L_e` emitted light,
`f_r` the BRDF (material), `L_i` the incoming radiance (light), `(w_i . n)` the cosine falloff.

1. A pixel is LINEAR in the BRDF for a fixed light field. So for every continuous material parameter theta the
   derivative `dL_o/dtheta = integral (df_r/dtheta) L_i cos dw_i` exists: gradient descent on continuous sliders
   is legitimate. It is NOT defined across the discrete structure (metal or dielectric, transmission or not,
   subsurface or not): those change which terms exist. **Judge:** the lobe structure is a decision by material
   class (section 5), the sliders are identified by the loop. Never "search" the structure by gradient.
2. The pixel entangles material and light: `f_r . L_i` appears only as a product. One photo under one light cannot
   separate albedo from irradiance by itself. **Judge:** the rig is calibrated first on a neutral object (we do),
   and the light's COLOUR must be known too (section 4, change 1).
3. The equation is a Fredholm integral of the second kind: the light arriving at the drum includes light bounced
   off the walls. In the judge scene the object is alone under a grey world, so this term is small and known.

## 2. The microfacet BSDF (what Roughness, IOR and Metallic actually are)

Walter, Marschner, Li, Torrance 2007 [W07], equations 8 and 15-23; Heitz 2014 [H14]; Burley 2012 [B12].

    f_r(i, o) = diffuse  +  D(m) F(i, m) G(i, o, m) / (4 (i.n)(o.n))         (B12 section 2; W07 eq. 8)

- `D` the distribution of micronormals: GGX, `D(m) proportional to (1 + tan^2(theta_m) / alpha^2)^(-2)` [OpenPBR,
  Microfacet model]. `alpha` in [0,1]; **`alpha = r^2`** where `r` is the user-facing roughness, "as this produces
  a more perceptually linear resulting change in apparent roughness" [OpenPBR, following Burley 2012]. In Cycles:
  `float alpha_x = sqr(roughness);` (intern/cycles/kernel/svm/closure.h, line 313, main, 24 Dec 2026).
  **Judge:** roughness 0.3 is alpha 0.09, a lobe about 17 degrees wide; roughness 0.6 is alpha 0.36, about
  36 degrees. The slider's resolution near 0 is worth far more than near 1; a step of 0.1 at r = 0.2 changes the
  lobe by 7 degrees, at r = 0.8 by 3 degrees. Steps in alpha, not in r.
- `G` the masking-shadowing: the fraction of microfacets with normal m visible from both directions. Smith's model
  is the physically based one (height-correlated form, [H14] eq. 131); the V-cavity model "yields incorrect glossy
  highlights at grazing view angles" [H14]. The constraint that defines it is the conservation of projected area,
  [H14] eq. 14. **Judge:** nothing to tune; it is fixed by the model. It matters at grazing angles (the drum's
  rim in our crop), where it "keeps the grazing reflectance in check" [B12 4.3].
- `F` the Fresnel term. Dielectrics: `F_0 = ((n - 1)/(n + 1))^2`; for n = 1.5, F_0 = 0.04, "the most common 0 to 8
  percent range" [Blender manual, Principled, Specular]. The reflection is white for non-metals; only metals tint
  it (their F_0 is the measured reflectance colour, [OpenPBR, Metal]). Cycles: `f0 = F0_from_ior(eta); if
  (specular_ior_level != 0.5f) f0 *= 2.0f * specular_ior_level` (closure.h 439-441). **Judge:** for plastic,
  rubber, cloth, concrete, paint: F_0 = 0.04 fixed, never searched. For metals: the colour IS the parameter, read
  from the photo (section 4).
- Multiple scattering: single-scatter GGX loses energy at high roughness ("visible as excessive darkening"); Cycles'
  default distribution on the Principled node is `SHD_GLOSSY_MULTI_GGX` (node_shader_bsdf_principled.cc line 350),
  the energy-conserving one [Blender manual, Specular, Distribution]. **Judge:** keep the default; a rough drum
  rendered in plain GGX would be darker than the real one, and the loop would charge that to albedo.
- The diffuse is NOT Lambert for real materials: "very few materials exhibit a Lambertian response"; rough
  surfaces show a retroreflective peak at grazing, smooth ones a shadowed edge, "strongly correlated to roughness"
  [B12 4.1]. OpenPBR's diffuse is energy-preserving Oren-Nayar (Fujii's version plus a compensation term)
  [OpenPBR, Glossy-diffuse]; Cycles: `bsdf_oren_nayar_setup(sd, N, diffuse_weight, diffuse_roughness, base_color)`
  (closure.h 528). **Judge:** Diffuse Roughness is a real slider for plaster, concrete, cloth (0.3 to 0.6), near 0
  for plastic.
- Measured albedos are low: "few materials having an albedo above 0.3" over the MERL 100 [B12 4.4]; white paint is
  the exception (0.7 to 0.85 by measurement tables). **Judge:** a converged base colour value above 0.5 for a
  coloured object is a wrong light, not a bright material. The exposure absorbs brightness, never the albedo.
- Specular tails are long: GGX "has a much longer tail than other distributions" [B12 4.2]. **Judge:** the glow
  around a highlight on the drum is the tail, not grime; the millimetre texture band must be measured away from
  the highlight, or the tail is counted as texture.

## 3. The Principled BSDF as layered slabs (the order Cycles composes them)

Blender 5.3 manual: "based on the OpenPBR Surface shading model" [B-manual]. OpenPBR defines the ground truth as
"the BSDF obtained by physical light transport through the whole structure of component slabs"; layering is
`f_layer = f_coat + (1 - E_coat(w_o)) f_sub`, "a straightforward approximation ... which does not take into account
the effect of multiple light bounces back and forth between the interfaces" [OpenPBR, Layering]. The node builds
the stack in this order (node_shader_bsdf_principled.cc 702-735, MaterialX path, identical to the SVM order in
closure.h: sheen first at line 120):

    base = mix(diffuse Oren-Nayar [base_color, diffuse_roughness], subsurface, subsurface_weight)
    -> layer(sheen_bsdf[sheen weight, tint, roughness], base)
    -> mix(that, transmission BSDF, transmission_weight)
    -> layer(specular GGX dielectric [roughness, ior, tint, anisotropy], that)
    -> mix(that, metal GGX conductor [base_color as F_0], metallic)
    -> layer(thin film, that)
    -> layer(coat GGX [coat weight, roughness, ior, tint], that * coat_tint)

One line a socket, with the physics:

1. Base Color: the diffuse albedo rho (for dielectrics), the metal F_0 (for metals), the transmission tint.
2. Roughness: GGX alpha = r^2 of the specular lobe (and of transmission).
3. Metallic: 1 = conductor, no diffuse, F_0 = Base Color; 0 = dielectric, F_0 = 0.04 from IOR.
4. IOR: n of the dielectric; 1.5 is glass and most plastics; Specular IOR Level scales F_0 (0.5 = unchanged).
5. Diffuse Roughness: Oren-Nayar sigma, 0 = Lambert.
6. Subsurface Weight / Radius / Scale: light scattering below the surface, Random Walk; for plastic drums, cloth,
   rubber: 0 unless the drum is translucent (open question Q4).
7. Transmission Weight: refraction through the surface (glass jar, bottles): 1 with IOR 1.5; the BTDF uses the
   generalized half vector of [W07] eq. 16.
8. Coat: a second, smoother GGX dielectric on top (lacquer, car paint, varnished wood): its own roughness and IOR.
9. Sheen: the fuzz layer, "micro-fibers ... cloth ... dust" [B-manual]; Cycles uses an LTC lobe (bsdf_sheen.h);
   in OpenPBR it is the microflake model (Heitz 2015). Retroreflective: strongest at grazing.
10. Anisotropy: the NDF stretched along a tangent (brushed metal, hair); alpha_x / aspect, alpha_y * aspect with
    aspect = sqrt(1 - 0.9 anisotropy) (closure.h 317-319).
11. Specular Tint: "in reality non-metallic specular reflection is fully white" [B-manual]; a tint is a fake.

## 4. What a pixel can and cannot tell (identifiability)

Given a calibrated light (known E, known colour) and a crop of one object:

1. Diffuse albedo: identifiable from the lit, colour-carrying pixels (saturation above 0.35, mid luminance). This is
   `hsv_median`. The albedo is a scene-linear quantity: measure in Standard (sRGB inverse) or EXR, never through
   AgX (a tone map that "bleaches" saturated colour; the saturation band pinned under it tonight).
2. Light colour: identifiable only from a known neutral in the same photo (white paint, a white label, white
   plastic). Its RGB in the photo is `illuminant x camera white balance`; the judge's key must carry that colour so
   a neutral albedo renders as that neutral. **Change 1:** measure the photo's neutral (the white bucket, the
   drum's white label band, the white paint at the doorway) and set the key colour from it. Then the albedo's hue
   measured from the drum IS the drum's hue; the hue slider stops compensating for a warm key.
3. Roughness (alpha): identifiable from the highlight's SIZE and PEAK together. The specular lobe is white
   (dielectric): its pixels are bright and desaturated. **Change 2:** a band `spec_frac`, the fraction of crop
   pixels with saturation below half the crop's median and luminance above the median (the highlight's area),
   paired with `lum_p95` (its peak). Rougher: area up, peak down. Both must move the same way or the band
   disagreement is the light's fault (key size), not the material's.
4. The shadow side (p5) is the ambient-to-key ratio, fixed by the rig; grime can lower it, but a p5 that is off
   with grime at 0 is a rig error, not a material one. **Judge:** do not let grime chase p5 below its start.
5. What is NOT identifiable from one crop: F_0 (fixed by class), IOR (fixed), anisotropy (needs a brushed
   surface and a known tangent), the tail separately from the peak (same alpha), subsurface versus transmission
   (needs a back-lit view). These are decided by class and reported as "not identified by this photo".
6. Sensitivity, measured not assumed: the shader wall gives 49 renders; finite differences on it give
   `d(band)/d(slider)` per slider. A slider with no effect on any band under this crop cannot be identified here.
   **Change 3:** report the sensitivity table with every converged profile; the unidentifiable sliders stay at the
   class prior and are named.

## 5. Structure by material class (decided, not searched)

Class decides the lobes; the class is read from the object (what it is, how it was used):

1. Plastic drum, bucket, jerry can, crocs (HDPE, PP): dielectric. Diffuse Oren-Nayar sigma ~0, GGX specular
   F_0 0.04 with alpha 0.05 to 0.3 (glossy when new, chalky when sun-faded: fade raises alpha, lowers saturation),
   Sheen only where dust sits, no coat, no transmission unless translucent (Q4).
2. Painted metal (drum with paint, stair rail, sheet roof painted): dielectric diffuse (the paint albedo) + GGX
   specular alpha 0.1 to 0.4 + where the paint is gone: metallic 1 with the metal's F_0 and alpha 0.3 to 0.6.
   Two materials mixed by the paint mask (edge wear, Blender Guru's peel logic).
3. Galvanised steel (roof sheet, conduit): metallic 1, F_0 grey 0.56 to 0.68 (zinc), alpha 0.3 to 0.6, spangle
   pattern from a Voronoi at the cm scale in roughness only.
4. Concrete, plaster: dielectric diffuse Oren-Nayar sigma 0.3 to 0.5, GGX alpha 0.6 to 1.0 (nearly no highlight),
   bump from the mm band, no sheen, no coat.
5. Glazed tile: diffuse dark or coloured + GGX alpha 0.05 to 0.2, grout is class 4. The highlight on the floor
   tiles is the one place the floor's roughness is identifiable.
6. Cloth (sari, rags, sack): diffuse + Sheen weight 0.3 to 0.8 with roughness 0.3 to 0.6 (the fuzz layer), no
   specular highlight to speak of (alpha 0.8), grime in the folds (AO).
7. Rubber (chappal, tyre): diffuse dark, alpha 0.7 to 0.9, no sheen.
8. Glass (jar, bottle, bulb): transmission 1, IOR 1.5, alpha 0.0 to 0.15 (fingerprints in roughness only, aumission's
   channel doctrine), dirt as a dielectric layer with alpha in the mask.
9. Wood (door, table): diffuse with grain at the cm scale along one axis + GGX alpha 0.2 to 0.5 + coat if varnished.

## 6. Context is the prior, the photo is the likelihood, the profile is the posterior

The owner: what the object is made of, how it was used, the economic and environmental condition of the place all
matter. They matter as PRIORS on the sliders and the masks, and the photo then narrows them:

1. Kolkata stairwell, outdoors under a roof, monsoon: moisture streaks below every fixing (MR_Streaks), algae low on
   the shaded walls, rust on every unpainted steel, chalk fade on the sun side (the doorway side of the drum),
   dust only in the dry season and only on up faces.
2. Use: handles, rims, stair rails get touch polish (roughness down, grime down in the touched band 0.9 to 1.2 m);
   bottoms of walls and drums get foot scuffs (bottom 30 cm); floors get wear paths (roughness down where feet fall).
3. Economic condition: repair quality. Mismatched paint patches, labels half torn, more repair and less replacement
   on old objects: the wear masks are larger and patchier, not uniformly "dirty".
4. These set the START values and the where-masks (section 5 of MATERIAL_REALISM, the ageing profile). The loop
   then moves only what the photo can identify (section 4). The converged profile records which sliders the photo
   moved and which stayed at the prior. That record is the honest "match": it says what was measured and what was
   assumed.

## 7. Validation beyond the one light

The owner: it can look the same under this light and not under another. Checks that do not need a second photo:

1. Physical range: albedo within the class's measured range (section 2), F_0 by class, alpha within the class band.
   A profile outside the range is rejected whatever its bands.
2. Lit-to-shadow consistency: p5/p50 of the crop must be explained by the rig's ambient-to-key ratio and the
   albedo alone; if the fit needs grime to reach p5, the rig is wrong (section 4.4).
3. A second and third key (from the right, from above) rendered after convergence: the eye check that the material
   is a material and not a picture of this light. Numbers across lights need a second photo; we have none.
4. The one VLM look (ours, or the offered glimmer endpoint when it answers) is a semantic veto only: it names a
   tell (too clean, chalky, wrong wear pattern) or says none. It never measures the match. Endpoint status 24 Dec
   02:40: `cachyos.tail4d094c.ts.net` resolves outside the tailnet (public 2a00:dd80:3e:: addresses, no Tailscale
   node of that name) and cuts the TLS handshake; `cachyos-x8664.tail4d094c.ts.net` answers TLS but has no `/v1`
   (404 from the NAS web server). Needs the right host or port from the friend.

## 8. Changes to the judge, in order

1. Key colour from the photo's known neutral (section 4.2). One measurement, every material benefits.
2. `spec_frac` band paired with `lum_p95`, both owned by roughness (section 4.3); roughness steps in alpha.
3. Sensitivity report from the shader wall; unidentifiable sliders named in the profile (section 4.6).
4. Measure in linear: Standard view plus the exact sRGB inverse in numpy (or EXR when a reader is in the venv).
5. Family tables per class (section 5) with the class prior, the where-masks (section 6) and the range checks (7.1).
6. Keep the hue slider for the albedo (it is a real property), but after change 1 it must not need to move for a
   correct albedo; if it moves more than 0.02, the light colour is wrong, say so.

Two more, read on 24 Dec after the owner's word that the new sky model "lights fully realistically":

- Technouveau, "Teaching you my secret shader tricks" (24:47), a painterly grime shader on metal: (1) dust in the
  crevices from an AO node (distance set by the object's size, "inside" and "only local" OFF so neighbouring objects
  count, samples 8) through a stretched ColorRamp, mixed OVERLAY in a dusty orange, and a touch of BLUE added to the
  ramp's falloff before the white, "it almost feels like sun damage" (1:21 to 4:39); (2) edge wear from Bevel dot
  Geometry normal through Difference and a ColorRamp, with the SCRATCH MAP plugged into the bevel RADIUS so the chips
  follow the scratches, mixed LIGHTEN over a base dark enough to show them (6:58 to 8:26); (3) a swirly noise (scale
  15, detail 3) through a ramp as the OVERLAY's factor makes the grime look airbrushed, mapped from ONE object's
  coordinates so every part shares the pattern (9:54 to 11:50); (4) a dark brushy halo under the chips: the inverted
  bevel mask with a larger radius, dark brown, DARKEN ("more linear" than multiply) before the lighten (12:39 to
  14:40); (5) roughness from a ramp of the wear mask, worn metal reflective and paint medium, plus a small bevel to
  soften every edge (17:29 to 18:01); (6) wear never in the inner crevices: the AO mask erases the edge wear
  (20:17 to 21:32); (7) a scratch map that is too uniform is masked on and off by the swirly noise (21:48 to 24:15);
  (8) the layer order: base, AO dust by overlay, darkening under the scratches by darken, chipping by lighten;
  "we erase our effects with other effects".
- Extra 3d, "Realistic Product Lighting" (8:02): a strong back light for highlights, a sharp side light (small
  spread) for hard shadows, a soft light on the other side for the fill (1:45 to 3:53); glossy and glass: emission
  PLANES with a gradient (spline ramp, soft fade, bright side to the back) instead of area lights, hidden from the
  camera by visibility (4:06 to 6:29); light linking to keep the lights off the ground (6:44).

**Judge:** items 1, 4, 5, 6, 7, 8 of the grime shader go into the v2 node list (AO dust by overlay with the blue
falloff, the darken halo under the chips, wear erased from crevices by AO, wear switched on and off by the cm
field, the overlay/darken/lighten order). The product lighting scheme does not apply to a photo-matched room under
the sky, except one thing: if the sky's sun enters the doorway harder than the photo's light, a soft gradient
emission plane in the doorway, hidden from camera, stands in for the sky through the opening.

## 9b. Two more Extra 3d videos (read 24 Dec 2026)

Two more Extra 3d videos, read in full as transcripts on 24 Dec (the owner's "photorealism check"):

- "Photorealistic Textures In Blender" (20:45): (1) object coordinates plus box projection for every map (5:40 to
  6:15); (2) repetition broken for random materials by a Voronoi driving the texture's rotation (8:30), for patterned
  ones by colour variation: a 4D noise through a ColorRamp, mixed SCREEN (a lighter copy, 9:35), then broken with
  COLOR BURN against the base colour so the variation follows the pattern (10:05); (3) moss and plaster grow where
  the surface is deep: the HEIGHT map through a strong ColorRamp is the factor that gates a noise mask (11:38 to
  12:39); (4) a gradient mask placed by an EMPTY through a mapping node, scaled to sharpen its edge (13:11 to 14:07),
  its seam broken by color burn with noise (15:34) or with the height map (15:13); (5) two materials' displacement
  blended by mix colour with the shader's own mask, because mix shader does not blend displacement (14:27 to 14:59);
  (6) vertex paint masks read back through an Attribute node, geometry based, no UVs (16:05); (7) a Hue/Saturation
  node driven by a mask, color burn at 1.0 for light grunge, 0.1 for dark (17:15); (8) decals: alpha CLIP, object
  coordinates with an empty at location 0.5, the decal's alpha broken by the height map through a ColorRamp for
  corrosion (17:54 to 18:56); micro particles without clip or empty (19:03).
- "10+ Blender Tricks That Made Me Pro" (7:58): (1) micro detail: a high-scale noise through a ColorRamp into a Bump
  node chained AFTER the normal map's output, or a second normal map mixed OVERLAY at factor 1 before the normal
  node (0:17 to 1:15); (2) glass made fast with a Transparent BSDF on the shadow ray, caustic cores from Geometry
  normal dot incoming (1:45 to 2:54); (3) thin materials (paper, leaves, cloth) never block light fully: a
  Translucent BSDF with the base colour, added with an Add Shader, strength by a mix colour toward black (3:08); (4)
  a dirt mask's noise at ROUGHNESS 0.9, "it makes it look so detailed" (3:41); (5) gradient seams and bottom-of-car
  dirt: color burn with noise (4:15); (6) up-facing masks from Geometry normal Z, color burn with noise, a sharp
  ColorRamp, bump from the same mask on both shaders (4:41); (7) blend two textures by the base height map with the
  gradient, color burn (5:36); (8) the three ways against repetition (5:56); (9) plane lights: Geometry Backfacing
  into a mix shader so the back does not light (6:57); (10) Light Path Is Camera Ray for camera-only materials (7:25).

**Judge (what changes in our node groups, v2):** every mask (grime, fade, streaks, the where-rules) is broken by
COLOR BURN against the material's own relief field (our mm noise stands in for the height map), so wear follows
the surface instead of floating over it; the grime masks' noise at roughness 0.9; cloth and paper get the
Translucent BSDF (a `translucency` slider in the cloth family); a second, finer bump (half a millimetre noise
through a ramp) chained after the first into the Bump node's Normal input, one `bump_micro` slider in every family;
tiles and bricks get per-cell colour variation from a Voronoi cell colour into Hue/Saturation; the one label decal
uses alpha CLIP and object coordinates, its alpha broken by the relief (corrosion). The gradient-by-empty trick is
our where-rules placed by object Z (bottom 30 cm, the 0.9 to 1.2 m touch band), seam broken the same way.

- [W] Rendering equation, Wikipedia (the Kajiya/Immel 1986 statement): https://en.wikipedia.org/wiki/Rendering_equation
- [W07] Walter, Marschner, Li, Torrance, Microfacet Models for Refraction through Rough Surfaces, EGSR 2007
  (GGX; the microsurface BSDF integral eq. 8; the Smith G1 derivation, Appendix A):
  https://www.cs.cornell.edu/~srm/publications/EGSR07-btdf.pdf
- [H14] Heitz, Understanding the Masking-Shadowing Function in Microfacet-Based BRDFs, JCGT 3(2) 2014 (the
  conservation of projected area eq. 14; the height-correlated Smith G2 eq. 131; the weak white furnace test):
  https://jcgt.org/published/0003/02/03/paper.pdf
- [B12] Burley, Physically Based Shading at Disney, 2012 (v3): sections 2, 4.1 to 4.5, the GTR appendix, the
  sheen addendum: https://media.disneyanimation.com/uploads/production/publication_asset/48/asset/s2012_pbs_disney_brdf_notes_v3.pdf
- [OpenPBR] OpenPBR Surface specification v1.1.2, 2026-10-28 (slabs, layering, the GGX NDF and alpha = r^2, the
  dielectric base, energy-preserving Oren-Nayar, coat, fuzz): https://academysoftwarefoundation.github.io/OpenPBR/
- [B-manual] Blender 5.3 Manual, Principled BSDF (layers, every socket's meaning, GGX versus Multiscatter GGX):
  https://docs.blender.org/manual/en/latest/render/shader_nodes/shader/principled.html
- [Cycles] blender/blender main, read 24 Dec 2026 through the GitHub API: intern/cycles/kernel/svm/closure.h
  (lines 120-134 sheen first; 296-320 roughness to alpha; 437-444 F_0 from IOR and the IOR level; 520-531 the
  Oren-Nayar diffuse), source/blender/nodes/shader/nodes/node_shader_bsdf_principled.cc (line 350 the default
  distribution SHD_GLOSSY_MULTI_GGX; 702-735 the layer stack), intern/cycles/kernel/closure/bsdf_sheen.h (LTC lobe).
- Not read: Heitz 2016, Multiple-Scattering Microfacet BSDFs with the Smith Model (the HAL copy did not answer);
  the manual's statement on Multiscatter GGX and the kernel's closure id are what this doc relies on for it.

## 10. The fit as a network: sliders in, BSDF out, the reference as the only teacher (25 Dec 2026)

The owner's framing: "a neural network like system, but the principal BSDF is the output layer; how you backtrack and
add activation functions, gradients, mathematics, that is up to us." The band loop of section 8 was a local search:
one slider per family per render, against band errors, started from the scene's own material names. It cannot
converge, and the owner said so. What replaces it:

**The forward model.** The slider vector theta (per family about thirty procedural sliders, per object its three colour
values, plus the light) is the input layer. The node graph is the hidden layers: the noise fields are fixed random
features of position, the ramps are piecewise-linear activations, the mixes are gated sums, the bevel and the AO are
geometry-derived fixed features. The output layer is the BSDF's parameter maps per surface point: the base colour
A(x) and the roughness R(x). The renderer is a fixed operator on (A, R).

**The renderer's Jacobian, approximately.** I = A . D + S(R): the diffuse colour times the shading plus the specular
residual (Li et al. 2015, the intrinsic decomposition; Cycles' passes give A as Diffuse Color plus Glossy Color and
D as Diffuse Direct plus Diffuse Indirect exactly). So dI/dA = D per pixel, for free, from the same render's passes.
dS/dR has no closed form: a finite difference on the roughness, one extra render in a random direction of the
roughness sliders (the SPSA estimate, Spall 1992), or in the full version the adjoint.

**Backprop through the layers.** The fields are read from Blender itself (feature renders: each material emits its
fields as colours, three renders of one sample), so the numpy twin of the graph never has to reproduce Blender's
noise. The twin evaluates A(theta) and R(theta) per pixel of each object and, by forward mode (dual numbers), every
dA/dtheta_k and dR/dtheta_k. The chain rule gives dL/dtheta = sum over pixels of dL/dI . (D . dA/dtheta + dS/dR .
dR/dtheta).

**The loss, on the reference only.** Nothing from the scene's earlier renders enters it: families come from the
region and object names, theta starts at the class priors, colours from the photo's regions. Per region (the photo's
SAM mask against the render's object mask), because the geometry is similar and not identical, the loss is on
statistics, not pixels:
- colour: the mean in CIELAB and the Sliced Wasserstein distance between the pixel colours' one-dimensional
  projections (Heitz et al. 2021: the full distribution, where a Gram or a mean captures only its major directions);
- luminance: the quantiles p5 to p95 matched by the same distance (tonal spread without pixel alignment);
- texture: a steerable filter bank, five scales by four orientations on luminance and two on chroma, each band's
  response distribution matched by the Sliced Wasserstein distance (GramStatTexNet 2026 shows pyramid-filter
  statistics reach VGG-Gram quality with thirty times fewer statistics; no network is downloaded);
- the frame: the left-right asymmetry and the clipped fraction, the light's terms.

**The optimizer.** Adam on the normalised sliders, clipped to their ranges after every step, on noisy low-sample
renders with the denoiser: the Mitsuba 3 recipe (Vicini, Speierer and Jakob 2021, Path Replay Backpropagation; the
tutorial's loop is render at 4 spp, loss, backward, Adam, clip). The full method, exact adjoint gradients through
Mitsuba 3 on Dr.Jit (Jakob et al. 2022), is the proper lane once the scene is ported; it is too expensive tonight
and the approximation above keeps Cycles as the renderer.

**Why the inverse problem is solvable at all here.** MaterialGAN (Guo et al. 2020) and the rendering-aware losses of
Deschaintre et al. 2018 fit reflectance by rendering under the known light and comparing to the photo, with a prior
that makes the under-determined fit land on plausible materials. Here the prior is the procedural stack itself:
thirty physically named sliders per class, ranges from section 5, the class's fixed lobes. The fit lands where the
class allows.

Sources read 25 Dec 2026: Nimier-David et al. 2020 (Radiative Backpropagation); Vicini, Speierer, Jakob 2021 (Path
Replay Backpropagation, Mitsuba 3 default); Mitsuba 3 docs, Gradient-based optimization; Guo et al. 2020
(MaterialGAN, arXiv 2010.00114); Deschaintre et al. 2018 (Single-Image SVBRDF Capture with a Rendering-Aware Deep
Network, arXiv 1810.09718); Gatys et al. 2015/2016 (texture statistics); Heitz, Haines, Vinker et al. 2021 (A Sliced
Wasserstein Loss for Neural Texture Synthesis, CVPR); GramStatTexNet 2026 (arXiv 2611.23755); Li et al. 2015
(intrinsic layers: I = A . D + S); Spall 1992 (SPSA); the Cycles light passes (Diffuse Color, Glossy Color, Diffuse
Direct, Diffuse Indirect).
