# TEXTURE BASIS: any image from cosines and Blender's procedural textures (25 Dec 2026)

Owner's question (25 Dec 09:45, verbatim, condensed): textures have to be generated localized (per object);
every form of generation, including roughness, will come from that texture itself and its mask; figure out how to
generate any image with cosines and their combinations; Blender has many prebuilt procedural textures that can be
combined mathematically; check what they are and how they can build any image, as JPEG compression does.

This is a PLAN (no code yet). Nearest answered question: the study's section "the fit as a network"
(docs/research/DIFFERENTIABLE_RENDERING_STUDY_2026-12-25.md: I = A.D + S, the node graph as layers, the numpy
twin). This plan adds the layer the study named and never built: a per-object coefficient layer over a complete
basis, and the derivation of roughness and masks from the same texture. It is not the Ideogram tile work and not
the projected-texture question (that one needs aligned geometry; this one does not).

## 1. The theorem, in one paragraph

Any N by N image is exactly a sum of N squared cosines (the DCT; JPEG keeps a few hundred of them and throws the
rest away). So "any image from cosines" is not a hope, it is the definition of the DCT. Blender's procedural
textures are NOT complete: Noise, Voronoi, Wave, Magic, Brick, Checker, Gradient, White Noise are fixed functions
of position with a handful of knobs; a thousand Noise nodes at different scales never make a printed label. Their
value is the opposite one: each compresses a natural-image prior into a few numbers (Noise = a 1/f spectrum, the
statistics of stains, dirt, grain; Voronoi = cells, cracks, peeling; Brick and Checker = tiling; Gradient = a
drift). So the design is a HYBRID: cosines for the structured part (the part JPEG's low coefficients carry: colour
patches, labels, edges, stains with a location), procedural atoms for the stochastic part (the part JPEG spends
most of its bits on and that nobody can place anyway), and the mask and roughness derived from both.

## 2. What Blender 5.3 has (measured in bpy, 25 Dec 09:47)

| node | inputs | outputs | the function | role in the basis |
|---|---|---|---|---|
| TexNoise | Vector, W, Scale, Detail, Roughness, Lacunarity; noise_type (fBM, multifractal, hybrid, ridged, hetero terrain) | Factor, Color | fractal value noise, 1/f spectrum | stochastic layer: grime, grain, roughness variation; the prior |
| TexVoronoi | Vector, Scale, Detail, Roughness, Smoothness, Exponent; feature (F1, smooth F1, distance to edge, N-sphere radius); distance metric | Distance, Color, Position, Radius | nearest-feature distance | cracks, cells, peeling paint, rust crust; its Distance-to-Edge is a mask generator |
| TexWave | Vector, Scale, Distortion, Detail, Phase Offset; bands/rings; sine/saw/tri | Factor | sin(scale * x + phase) | THE COSINE ATOM, native: one Wave node in sine bands mode is one oriented cosine with a phase |
| TexGabor | Vector; anisotropy, frequency, orientation | Factor | a Gaussian-windowed cosine | the Gabor atom (oriented, localized cosine); a bank of these is a frame |
| TexGradient | Vector; linear, quadratic, easing, diagonal, spherical, radial | Factor | a monotone ramp | the lowest frequency (k = 0,1): a drift across the object |
| TexChecker, TexBrick | Vector, colours, scale, mortar | Factor | periodic step functions | tiling patterns: floors, walls; square waves (odd harmonics of a cosine) |
| TexWhiteNoise | Vector, W | Value, Color | a hash | the highest frequency: per-point grain (JPEG's residual) |
| TexMagic | Vector, Scale, Distortion, depth | Factor | a turbulence | low use |
| TexSky, TexEnvironment, TexIES, TexWavelength | | | light and colour data | not albedo atoms |

Plus the Math nodes: cosine, sine, multiply, add, power; Combine XYZ; and the Vector Rotate and Mapping nodes.
A cosine of object-space position is three nodes (Texture Coordinate Object, Separate XYZ, Math cosine of
pi * k * x), so the whole DCT layer can be built from Math nodes with no texture node at all; the Wave and Gabor
nodes are the shortcuts.

## 3. The layer, per object ("localized")

Coordinates: object space, each object's bounding box normalised to [0, 1] (Texture Coordinate Object, then a
Map Range per axis). This needs no UV unwrap, is view independent, and makes the basis complete on every surface
(a 3-D cosine basis restricted to the surface is still a complete set for functions on the surface: the surface
is embedded in the box).

Basis: phi_klm(x, y, z) = cos(pi k x) cos(pi l y) cos(pi m z), k, l, m in 0..K, K = 3 (64 atoms; the smallest
period is a third of the object, about 10 cm on a drum, 1 m on a wall). For walls and floor (large, flat) K = 4.

Albedo: A_c(u) = clamp(A0_c(HSV) + sum_klm c_klm,c * phi_klm(u), 0, 1) per channel c; the existing procedural
grunge multiplies a MASKED part: A = A_cos * (1 - M) + A_cos * grunge * M, so stains land where the mask says.

Mask: M(u) = ramp(sum_klm m_klm * phi_klm(u) + g * Noise(u)), g a fitted gain; the ramp's two ends fitted. The
mask is what "localizes": a stain is a low-order cosine blob plus noise, placed by its coefficients.

Roughness from the texture itself: R(u) = clamp(R0 + a * (1 - M) + b * lum(A(u)) + c * Voronoi-edge(u), 0.05, 1),
with R0, a, b, c fitted (four numbers per object). Stained patches rougher (dust, grime), worn edges smoother or
rougher by the sign of c; the glossy family keeps its own base. This is the owner's rule: roughness is derived
from the albedo texture and its mask, never an independent slider.

Node build: one group "MR Cosine Basis" (Vector in; K^3 Factor outputs, built from Math nodes), one group
"MR Texture Layer" (basis + mask + roughness), instanced per object with its coefficient set as a JSON-named
Value nodes list; the coefficients are written by write_back like the sliders. nodekit builds it (skill
procedural-blender-nodes); the .blend stays native (no baked images).

## 4. The fit

Coefficients are LINEAR in the albedo, so the twin's gradient is exact: dA/d c_klm,c = phi_klm. In the torch twin
this is one more additive term in twin(): A = A0 + einsum('p k, k c -> p c', Phi, C). The existing twin_grad
returns their gradients through autograd with no new machinery; the white-balance response applies to white
objects as for every other albedo parameter.

Regularity: an L2 penalty weighted by (k + l + m)^2 (JPEG's quantisation in prior form) so render noise is not
fitted by high-order atoms. The band-statistics loss is placement-blind by construction, so the first fit can only
match distributions; placement comes when a projected target exists (least squares then, closed form: with the
diffuse map D known, the target albedo is photo / D and the coefficients are one linear solve per object).
Budget: 16 objects x 64 atoms x 3 channels, about half pruned by the penalty, plus 16 x 4 roughness numbers:
about 1,500 to 3,000 coefficients. Exact gradients, Adam, no SPSA for them. Step cost: the twin gains a 64-term
dot per pixel (under a second on the 3060); renders unchanged at 38 s a step.

Success criterion, written before the run: with the light frozen, the held-out total below 2.8 within 100 steps
(from 3.05), with the structured objects (jars 12, jerry can 9, door 8, drum 7 at step 19) each falling by a
third; the walls and floor, already at 0.9 to 1.1, must not rise.

## 5. Order of work

1. twin(): the cosine term, Phi from object-space coordinates; the selftest (finite differences) extended to it.
2. The node groups (nodekit): MR Cosine Basis, MR Texture Layer with mask and roughness; write_back for the
   coefficients; the twin check must read under 0.01 on floor, drum, wall, bucket.
3. The run: --freeze-light, the coefficient layer on, 8-step warmup; readings at 20, 50, 100 steps.
4. Then, if the structured objects fall: the projected least-squares target when aligned geometry exists.

Risks: high-order atoms aliasing at 32 samples (K kept at 3 to 4, the penalty); curved surfaces make object-space
cosines uneven in arc length (acceptable: the band loss is distributional); the mask's ramp can flip a stain's
sign between steps (the ramp's ends clipped to a monotone range).

## 6. Stage 3: patches, several materials inside one object (owner, 25 Dec 2026)

The owner's point: one object carries several materials, separated by region or overlaid (the blue drum's yellow
lettering; the broom bucket's PVC layer under a grime layer; the floor's ochre and green tiles; the wall's scar where
something hung). The census must find neither too many nor too few. Per scene, as a file beside the masks.

1. CENSUS (how many materials). For each measured object: the photo's region crop and the render's object, shown
   to a VLM with one question: "how many distinct materials or coatings are visible on this object: base, paint,
   lettering or labels, grime, stains, a second material; one word and a colour each". The answer is a proposal;
   the count is accepted only by a measured test (rule 4).
2. SUB-MASKS. For each proposed material: a SAM mask inside the object's photo region (text prompt: the material's
   word, box: the object's crop). A sub-mask under 5 percent of the object is dropped (too small to judge).
3. PLACEMENT. The photo's sub-mask must land on the render's pixels of the object: a 2D affine from the two masks'
   centroids and second moments (photo region against the render's index mask), mapped into the object's box
   coordinates through the object-coordinate render. The patch then lives in the object's own frame, like the cosine
   layer, and moves with the object under any camera.
4. SPLIT RULE (not too many, not too few). A sub-mask becomes a patch only if its mean colour differs from the
   object's by more than twice the noise floor (the half-versus-double-samples gap, measured once per scene).
   Grime gradients that the family fields already carry fail this test and stay fields; a yellow label passes.
5. THE LAYER. Per object: B(u,v) = B_base + sum_p M_p(u,v) . delta_p. M_p is a smooth mask (the cosine atoms of
   section 3 fit by least squares to the sub-mask in box space, sigmoid ramp) for a paint patch, or a raster of the
   sub-mask (128 x 128, non-colour data) for lettering, where atoms cannot spell. delta_p = (h_p, s_p, v_p) with the
   same exact gradients as the base colour; roughness may take the same mask (a painted patch is rougher).
6. THE LOSS. Each patch is a sub-region: the photo's sub-mask pixels against the render's pixels where M_p > 0.5,
   the band loss of section 4 with a sample floor. The placement is no longer blind inside the object.
7. SCALE. A new image needs: regions (SAM), the grey card, the pins (the colour script), the census file. Nothing
   in the fit names an object.
