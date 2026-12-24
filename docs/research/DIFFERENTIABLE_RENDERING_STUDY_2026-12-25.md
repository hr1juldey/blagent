# Differentiable rendering for the inverse-material fit: what an exact adjoint computes, what our pass-based gradient drops, and what a Mitsuba 3 port would cost and buy

25 Dec 2026. Status: research only, nothing implemented. Companion to `MATERIAL_PHYSICS_2026-12-24.md` (section 10, the fit as a network) and `MATERIAL_REALISM_2026-12-23.md`. Cycles stays the production renderer (owner's decision). This study explains what a real differentiable renderer computes, what our approximation I = A*D + S plus SPSA drops, and what porting would cost.

## 0. Scope, method, evidence budget

1. Question: our loop fits about thirty procedural sliders per family (plus the light) by rendering in Cycles, computing a loss between render and photo, and back-propagating through a numpy twin of the node graph. The renderer's Jacobian is approximated: dI/dA from Cycles light passes, everything else by SPSA (two extra renders). What does a true differentiable renderer compute that this misses, and is it worth porting?
2. Method: 19 retrieval calls on 24-25 Dec 2026 (15 Z.ai search and reader calls, two multi-URL fetches of arXiv pages and paper PDFs, two failed fetches). Four papers were read in full text and grepped for their numbers (Dr.Jit, Path Replay Backpropagation, Mitsuba 2, warped-area sampling). Everything else is from abstracts, reference lists and project pages. Reference numbers [n] resolve in section 7.
3. Two corrections to the brief. (a) No paper titled "A Theory of Differentiable Rendering" by Jakob and Marschner (2012) was found in any index searched (two exact-phrase searches). Jakob and Marschner 2012 is "Manifold exploration" [1]. The theory the brief means is Zhang et al. 2019, "A Differential Theory of Radiative Transfer" [2], and Zhang et al. 2020, "Path-Space Differentiable Rendering" [3]. (b) No paper "Neural Materials" by Nimier-David et al. appears on the author's publication list [4]. The closest is Nimier-David, Dong, Jakob, Kaplanyan 2021, "Material and Lighting Reconstruction for Complex Indoor Scenes with Texture-space Differentiable Rendering" [5].
4. Not verified this session: the Mitsuba 3 integrator reference page (the fetch failed with HTTP 500). Integrator names in section 4.2 are from the reference as the author knows them and are flagged where used. The 2023-2025 literature on material capture was sampled through the references above and the author list at [4], not swept; the budget is spent.
5. Notation: theta for the slider vector, A(x) for the base colour map, R(x) for the roughness map, alpha = R^2 for the GGX width, I_j for pixel j of the render, L for the loss.

## 1. Taxonomy of differentiable renderers and their estimators

### 1.1 Four kinds of gradient estimator

1. Conventional automatic differentiation of the whole path tracer (a tape): exact for every parameter, but stores every vertex of every path. The PRB paper measures "in excess of 10 GiB" for "a small number of gradient samples in several simple test scenes" (21.5 GiB in the living-room scene) [6].
2. Adjoint estimators that turn "the derivative of a simulation into a simulation of the derivative" [7]: Radiative Backpropagation (RB) [8] and Path Replay Backpropagation (PRB) [6]. Constant memory. RB with detached sampling is biased; the unbiased version needs an intertwined simulation of adjoint and primal radiance and has quadratic runtime in path depth; PRB is unbiased, linear time, and extends to specular (Dirac) BSDFs [6][7].
3. Boundary-term estimators for visibility discontinuities: edge sampling (Li et al. 2018) [9], reparameterisation (Loubet et al. 2019) [10], warped-area sampling (Bangaru et al. 2020) [11], path-space differentiable rendering [3]. Needed only when the differentiated parameter moves a silhouette or an occlusion boundary. Section 2 shows that material parameters never do.
4. Rasterisation with analytic image gradients: nvdiffrast [12], Soft Rasterizer [13]. No global illumination; shading is direct plus prefiltered environment. Irrelevant to interreflection, useful only as a reference for speed (millisecond gradients).

### 1.2 Table

| Renderer or method | Year | Gradient estimator | GPU support | Scene representation | Material model | License and maturity |
|---|---|---|---|---|---|---|
| Redner [9][14] | 2018 | Path tracer inside a reverse-mode AD framework; sampling PDFs differentiated; edge sampling for silhouettes | CUDA and CPU, via a PyTorch interface | Triangle meshes, environment maps, textures | Diffuse, microfacet GGX/Beckmann/Phong, emission, transparent | MIT; research, no major updates in recent years |
| Loubet et al. reparameterisation [10] | 2019 | Domain reparameterisation so that the discontinuity moves with the parameter | Hardware not verified here; [11] reports its "performance similar to redner (on GPU)" | Triangle meshes | Standard microfacet | Research paper; the idea lives on in Mitsuba 3's reparameterised integrator |
| Mitsuba 2 [15] | 2019 (TOG 38(6)) | RB with detached sampling, forward/reverse AD by template metaprogramming on Enoki wavefronts | CPU (AVX) and GPU (CUDA/OptiX) | Triangles, heterogeneous volumes, bump | Plugin BSDFs: diffuse, roughplastic, roughconductor, roughdielectric, polarised and spectral variants | GPL-3; superseded by Mitsuba 3 |
| Radiative Backpropagation [8] | 2020 | Adjoint radiance emitted at each vertex as (df/dtheta) * L_incident; detached sampling; unbiased variant quadratic in depth | Implemented in Mitsuba 2 | as Mitsuba 2 | as Mitsuba 2 | Algorithm; the default in Mitsuba 2 |
| Warped-area sampling [11] | 2020 | Divergence theorem turns the boundary integral into an area integral over interior samples; consistent version with finite N', unbiased by Russian roulette; antithetic and control variates | CPU in the paper; "~5x if ported to GPU" expected | Triangle meshes | Any (it differentiates visibility only) | Research paper |
| nvdiffrast [12] | 2020 | Modular primitives (rasterise, interpolate, filter texture) with analytic derivatives; silhouette gradients from an antialiasing pass | NVIDIA GPUs only (CUDA, hardware rasteriser via OpenGL) | Triangles | User-defined shading; no interreflection | Apache-2.0; production-grade, maintained by NVIDIA |
| Path Replay Backpropagation [6] | 2021 | Two passes: a primal trace storing per-sample state, then a replay that recovers incident radiance by arithmetic inversion and accumulates (df/dtheta) * L * Q per vertex; detached or attached sampling | Prototype on OptiX 7.2, NVIDIA TITAN RTX | as Mitsuba 2 | as Mitsuba 2, plus specular (Dirac) BSDFs | Algorithm; default family in Mitsuba 3 |
| Mitsuba 3 [16][17] | 2022, v3.9.x in 2026 | PRB integrators (detached, attached, reparameterised); AOV integrator; forward and reverse mode via Dr.Jit | LLVM backend for CPU, CUDA/OptiX backend for NVIDIA GPUs (driver >= 535); 13 compiled variants shipped | Triangles, curves, volumes, bump; bitmaps and volume textures | diffuse, roughplastic, roughconductor, roughdielectric, principled (Disney-style), principledthin, polarised and spectral | GPL-3 (Mitsuba 3), BSD-3 (Dr.Jit); active, PyPI wheels, Python >= 3.10 |
| Zeltner et al. differential light transport estimators [18] | 2021 | Estimators for BSDF-sampled integrals that include the PDF-derivative term (the dI/dalpha case); detached sampling shown to be biased for peaked integrands | n/a (estimator theory) | n/a | microfacet | Algorithm paper (TOG 40(4)) |
| PSDR-Room [19] | 2023 | Path-space differentiable rendering with edge sampling, applied to single-photo indoor scene reconstruction | see paper | Indoor meshes with UV textures | Diffuse and specular textures | Application paper (SIGGRAPH Asia 2023) |
| Texture-space differentiable rendering [5] | 2021 | Adjoint accumulated per texel (texture space), RB underneath, for indoor material and lighting reconstruction from photos | Mitsuba 2 backends | Indoor meshes | Albedo, roughness, normal maps, lighting | Application paper (EGSR 2021) |

### 1.3 The numbers behind the table, as reported

1. Mitsuba 2 against Redner, Table 1 of the Mitsuba 2 paper, diffuse appearance parameters, discontinuity handling disabled in both, seconds per iteration: Cornell box (5 x 3 parameters) 0.3553 against 0.3140; textured monkey (512 x 512 x 3) 0.2280 against 0.1501; textured sphere (1024 x 1024 x 3) 0.1998 against 0.1133 [15]. That is 1.1x to 1.8x, not orders of magnitude.
2. Gradient evaluation, PRB paper Figure 8, NVIDIA TITAN RTX with OptiX 7.2, detached sampling, seconds and peak memory: living room, conventional AD 18.4 s and 21.5 GiB, unbiased RB 128.3 s, biased RB 19.0 s, PRB 30.1 s and 0.3 GiB; dragon 9.3 / 60.7 / 9.0 / 14.7 s; coin 3.3 / 10.0 / 3.7 / 6.0 s [6]. Unbiased RB is 2 to 4x slower than PRB; biased RB is fast but "generates gradients with an incorrect sign" in the paper's validation.
3. Heterogeneous volume, PRB paper Figure 9: conventional AD did not finish one iteration in 45 minutes; unbiased RB 4 iterations in 3 minutes; biased RB 96 iterations in 1 min 47 s; PRB 64 iterations in 1 min 32 s [6].
4. Dr.Jit primal rendering, RTX A6000, 64 spp: geometric mean GPU speedups of 3.70x against Mitsuba 2 and 2.14x against PBRT 4; wavefront execution is 2.0x to 7.7x slower than megakernels on the GPU and more than 100x slower on the CPU; memory 27.8 GiB in the wavefront baseline against 0.65 GiB for the megakernel in the staircase scene [7].
5. Dr.Jit differential step: a complete PRB optimisation step is "three integration steps in total" (one decorrelated primal for the loss, one primal replay with state, one adjoint) [7]. The compiled program grows 3 to 4x in IR size from primal path tracing to PRB, and 7 to 8x with reparameterisation after optimisation (over 30x before) [7].
6. Warped-area sampling against edge sampling, section 5.2 of [11]: "for simpler geometry, edge-sampling is faster, where our consistent method has run times within a factor of 2"; with scene complexity the balance shifts the other way; the authors "expect similar performance gains of ~5x if our method is ported to GPU".

## 2. The mathematics

### 2.1 The path integral (Veach 1997 [20])

The measurement of pixel j is a sum over path lengths of an integral over the product of scene surfaces:

$$I_j(\theta) = \sum_{k=1}^{\infty} \int_{\mathcal{M}^k} f_j(\bar{x};\theta)\,\mathrm{d}\mu(\bar{x}), \qquad \bar{x} = (x_0, x_1, \ldots, x_k), \qquad \mathrm{d}\mu(\bar{x}) = \prod_{i=1}^{k} \mathrm{d}A(x_i),$$

where $x_0$ lies on the camera, $x_k$ on a light source, and

$$f_j(\bar{x};\theta) = W_e^{(j)}(x_0,\omega_0)\; G(x_0\!\leftrightarrow\!x_1) \Big[\prod_{i=1}^{k-1} f_r(x_i,\omega_i,\omega_{i-1};\theta)\; G(x_i\!\leftrightarrow\!x_{i+1})\Big] L_e(x_k,\omega_{k-1}),$$

$$G(x\!\leftrightarrow\!y) = \frac{V(x\!\leftrightarrow\!y)\,\big|n_x\cdot\hat{xy}\big|\,\big|n_y\cdot\hat{yx}\big|}{\|x-y\|^4}.$$

$\omega_i$ is the unit direction from $x_i$ to $x_{i+1}$. $f_r$ is the BSDF, the only factor that depends on material sliders. $V$ is the 0/1 visibility function. $W_e^{(j)}$ is the pixel's importance, $L_e$ the emission.

### 2.2 The derivative with respect to a material parameter when geometry and camera are fixed

**Proposition.** Let theta be a material parameter (base colour, roughness, lobe weights, texture coordinates' fields, a shading normal from a bump node). Let every vertex position, normal, mesh topology, camera and light position be fixed. Then $I_j$ is differentiable in theta and

$$\frac{\mathrm{d}I_j}{\mathrm{d}\theta} = \sum_{k} \int_{\mathcal{M}^k} \sum_{i=1}^{k-1} \frac{\partial f_r(x_i,\omega_i,\omega_{i-1};\theta)}{\partial\theta}\cdot\frac{f_j(\bar{x};\theta)}{f_r(x_i,\omega_i,\omega_{i-1};\theta)}\;\mathrm{d}\mu(\bar{x}).$$

There is no boundary term.

**Why.** Three facts.

1. The integration domain $\mathcal{M}^k$ and the measure $\mathrm{d}\mu$ do not depend on theta (geometry fixed). So the only theta dependence of $f_j$ is inside the BSDF factors (and in $L_e$ only if theta is a light parameter). The product rule gives the sum.
2. Discontinuities of $f_j$ in $\bar{x}$ exist (the 0/1 visibility term, silhouettes, occlusion boundaries). Their location is a function of geometry only. Since geometry is fixed, the discontinuity set does not move with theta. The boundary terms of edge sampling, reparameterisation and warped-area sampling [9][10][11][3] are exactly the derivative of the integral when the discontinuity set moves; here it does not, so they vanish identically. A bump node changes the shading normal, which appears in the cosine factors of $G$ and in $f_r$; those are smooth functions of theta at fixed $\bar{x}$, so a bump slider is still a material parameter in this sense. Only true displacement (vertices move, silhouettes move) or a moving camera or light geometry produces boundary terms.
3. Leibniz rule (differentiate under the integral): valid when $\partial_\theta f_j$ exists for every $\bar{x}$ and is dominated by an integrable function. For the GGX lobe with $\alpha = R^2 \in (0, 1]$ [21][22], the Oren-Nayar or Lambert diffuse [23], the smooth mix weights of the Principled BSDF [24], and our node graph (noise fields smooth in position and fixed in theta, ramps piecewise linear and continuous in theta, mixes and clamps continuous), the integrand is continuous in theta. The integrable bound degrades as alpha tends to 0 (section 3.4), which is a variance problem, not an existence problem, as long as alpha stays positive. The Dirac limit (a perfect mirror, alpha = 0) is excluded and is a different model.

**What the Monte Carlo estimator adds.** A path tracer samples $\bar{x} \sim p(\bar{x};\theta)$. The "detached" estimator $\sum \partial_\theta f_j(\bar{x})/p(\bar{x})$ has expectation $\mathrm{d}I_j/\mathrm{d}\theta$ only if $p$ does not depend on theta. The derivative of the correct estimator is

$$\frac{\partial}{\partial\theta}\Big(\frac{f_j}{p}\Big) = \frac{\partial_\theta f_j}{p} - \frac{f_j\,\partial_\theta p}{p^2},$$

and the second term has nonzero expectation when theta changes the sampling density: BSDF sampling of a GGX lobe depends on alpha; light sampling depends on the light's spatial parameters. Detached sampling (RB, `prb_basic`) drops it and is biased for those parameters; attached sampling (PRB's attached variant, the estimators of Zeltner et al. [18]) keeps it. Cosine sampling of a diffuse lobe does not depend on the albedo, so detached sampling is unbiased for albedo. This single fact explains the whole division of labour in section 3: albedo gradients are easy and exact from passes, roughness gradients are not.

### 2.3 The radiative-backpropagation form

Collect, for a surface point $x$ and an outgoing direction $\omega_o$ (towards the camera side), everything on the camera side of a path through $x$ into the adjoint importance $Q_j(x,\omega_o)$: the radiance that would reach pixel $j$ from a unit of radiance leaving $x$ towards $\omega_o$. Collect everything on the light side into the incident radiance $L_i(x,\omega_i)$. Summing over all paths through $x$ (all lengths, all other vertices) collapses the derivative into a local emission integral [8]:

$$\frac{\mathrm{d}I_j}{\mathrm{d}\theta(x)} = \int_{\Omega^+\times\Omega^+} Q_j(x,\omega_o)\,\frac{\partial f_r(x,\omega_i\!\to\!\omega_o)}{\partial\theta}\,L_i(x,\omega_i)\,\big|n\cdot\omega_i\big|\,\big|n\cdot\omega_o\big|\;\mathrm{d}\sigma(\omega_i)\,\mathrm{d}\sigma(\omega_o).$$

Read it as: the derivative is the "differential radiance" $\partial_\theta f_r \cdot L_i$ emitted at $x$, transported to the pixel by $Q_j$. RB implements this literally: the loss gradient image is projected into the scene from the camera like a video projector; wherever adjoint radiance meets a surface it multiplies $\partial_\theta f_r$ and the local incident radiance and accumulates into the parameter gradient [7]. The need to know $L_i$ at every vertex during the adjoint pass is what makes unbiased RB quadratic (it has to simulate primal radiance alongside); PRB instead records the sample state in a first pass and recovers $L_i$ by dividing the recorded throughput by the BSDF and geometry factors at replay time [6][7].

For the diffuse albedo $\rho(x)$ with $f_r = \rho/\pi$, $\partial_\rho f_r = 1/\pi$ and the integral is linear in $\rho$ with coefficient

$$D_j(x) := \frac{\mathrm{d}I_j}{\mathrm{d}\rho(x)} = \frac{1}{\pi}\int\!\!\int Q_j\,L_i\,\big|n\cdot\omega_i\big|\big|n\cdot\omega_o\big|\;\mathrm{d}\sigma(\omega_i)\mathrm{d}\sigma(\omega_o).$$

At the first vertex $x_1$ of pixel $j$'s camera ray, $Q_j(x_1,\cdot)$ is concentrated on the camera direction, so

$$\frac{\mathrm{d}I_j}{\mathrm{d}\rho(x_1)} = \frac{1}{\pi}\int_{\Omega^+} L_i(x_1,\omega_i)\,\big|n\cdot\omega_i\big|\,\mathrm{d}\sigma(\omega_i) = \frac{E(x_1)}{\pi},$$

the irradiance over pi: our D map, for the pixel's own surface. $L_i$ here is the full incident radiance, direct plus everything bounced off other surfaces with their current albedo. For any other point $x \neq x_1$, $Q_j(x,\cdot)$ is the adjoint radiance reaching $x$ after one or more bounces: that is the coupling term our passes do not give us (section 3.2).

### 2.4 What each level of approximation drops

| Level | Kept | Dropped |
|---|---|---|
| Exact adjoint (RB, PRB) | $\partial_\theta f_r \cdot L_i \cdot Q$ at every vertex of every path, all parameters, direct and indirect radiance | nothing (Monte Carlo variance only; bias if sampling is detached and theta moves the density) |
| Pass-based diffuse (ours) | $E(x_1)/\pi \cdot \partial A/\partial\theta$ at the first vertex, $E$ including indirect light | (a) $\partial f/\partial\theta$ at every vertex with $i \geq 2$: pixels do not see how a neighbour's material changed their light; (b) every non-albedo parameter: roughness, specular weights, normal detail; (c) the dependence of the specular term S on A for metals (section 3.3) |
| Pass-based, direct light only (not ours) | as above with $E$ = direct irradiance only | additionally all indirect light on the visible surface: colour bleeding, ambient occlusion effects, the whole Diffuse Indirect pass |
| SPSA (ours, for the rest) | a one-directional finite difference of the full estimator: unbiased up to $O(c^2)$ for every parameter because $E[\hat I] = I$ regardless of the sampling strategy | variance: $\mathrm{Var} \propto \sigma_L^2/(c^2 \cdot \text{spp})$ per direction; one direction per iteration, so a 30-dimensional gradient is assembled over many iterations |

Qualitative size of the dropped physics in our scene: a stairwell with a sky texture and one point light. Colour bleeding from coloured walls onto neutral objects: order 10 to 50 percent of the irradiance (section 3.2). Caustics: negligible unless there is glass; Cycles' path tracer finds them poorly anyway, so the Diffuse Indirect pass is noisy there and the dropped term is the smaller problem. Multi-bounce specular (metal reflecting metal): the roughness coupling of section 3.4; it grows with the number of glossy surfaces facing each other.

## 3. Our decomposition I = A*D + S

### 3.1 When it is exact

Let the first hit of pixel $j$'s camera ray be $x_1$ and let the BSDF there be a diffuse lobe linear in the albedo plus any specular lobes: $f_r(\omega_i\!\to\!\omega_o) = \rho(x_1)\,d(\omega_i,\omega_o) + f_{\text{spec}}(\omega_i\!\to\!\omega_o)$, where $d = 1/\pi$ for Lambert or the Oren-Nayar kernel (which is still linear in $\rho$ [23]). Then

$$I_j = \underbrace{\rho(x_1)\int_{\Omega^+} d\,L_i(x_1,\omega_i)\big|n\cdot\omega_i\big|\mathrm{d}\sigma(\omega_i)}_{A(x_1)\,D_j} + \underbrace{\int_{\Omega^+} f_{\text{spec}}\,L_i(x_1,\omega_i)\big|n\cdot\omega_i\big|\mathrm{d}\sigma(\omega_i)}_{S_j}.$$

The identity is exact per pixel when: (1) there is no depth of field, motion blur or transparency before $x_1$ (otherwise the pixel averages several $x_1$); (2) the pixel filter footprint lies on one surface (at edges it mixes several $A$, and the pass ratio becomes a filter-weighted average); (3) no participating medium; (4) the diffuse lobe's colour is exactly the Diffuse Color pass (Cycles multiplies the base colour by $(1-\text{metallic})(1-\text{transmission})\ldots$, so Diffuse Color is the diffuse lobe's colour, not the Base Color socket).

Factorisation holds for the surface's own albedo only. Both $D_j$ and $S_j$ are functions of every albedo in the scene: $D_j$ through the indirect part of $L_i$ (light bounced off neighbours), $S_j$ through what the specular lobes reflect. So the exact derivative of $I_j$ with respect to a slider that moves albedos is

$$\frac{\mathrm{d}I_j}{\mathrm{d}\theta} = D_j\,\frac{\partial A(x_1)}{\partial\theta} + \underbrace{\sum_{x \neq x_1} \frac{\partial\big(A(x_1)D_j + S_j\big)}{\partial A(x)}\,\frac{\partial A(x)}{\partial\theta}}_{\text{coupling: dropped}} + \frac{\partial S_j}{\partial R}\,\frac{\partial R}{\partial\theta} + \frac{\partial S_j}{\partial A(x_1)}\Big|_{\text{metal part}}\frac{\partial A(x_1)}{\partial\theta}.$$

A note on the current D: it comes from a second render in which every material is a pure diffuse BSDF with the same colour chain. The Diffuse Direct plus Diffuse Indirect passes of the production render itself are $A\,D$ of the real scene (with glossy interreflections included) and Diffuse Color is $A$; their ratio is the exact $D$ of the production scene, with no second render. The pure-diffuse second render is a different scene: light that in production reaches the surface after a glossy bounce is absent from it. Recommendation 6.1.1 uses the production passes.

### 3.2 The coupling we drop, and its size

In a closed diffuse cavity of area-weighted mean albedo $\bar\rho$, irradiance after n bounces is $E_0\bar\rho^n$ and the total is $E_0/(1-\bar\rho)$ (the geometric series of interreflection). The indirect share of the irradiance is $\bar\rho/(1-\bar\rho)$: 43 percent for $\bar\rho = 0.3$ (typical plaster, concrete), 100 percent for $\bar\rho = 0.5$, 233 percent for $\bar\rho = 0.7$ (white paint). An indoor room 3 x 4 x 2.7 m with a 1.5 x 1.2 m window loses only 2.9 percent of its surface to the opening, so the cavity estimate is close; the exact number for our scene is free to measure as the ratio Diffuse Indirect / (Diffuse Direct + Diffuse Indirect) per object.

For coloured walls the effect is chromatic. A saturated red wall with $\rho = (0.5, 0.1, 0.1)$ gives an interreflected component equal to 100 percent of the direct red irradiance but only 11 percent of the green and blue. A neutral object (white drum, $\rho = 0.5$ everywhere) standing in that room receives light whose indirect half is strongly red; its rendered colour is a red-shifted version of its albedo.

Consequence for the gradient. For a drum pixel, $\partial I/\partial\rho_{\text{drum}} = I/\rho_{\text{drum}}$ (kept) and $\partial I/\partial\rho_{\text{wall}} = (\rho_{\text{drum}}/\pi)\,E_{\text{indirect}}/\rho_{\text{wall}}$ (dropped). Their ratio is (indirect share of the drum's irradiance) x ($\rho_{\text{drum}}/\rho_{\text{wall}}$): of order 0.4 when albedos are comparable and the room has $\bar\rho \approx 0.3$. The wall's albedo slider is therefore fitted only against the wall's own pixels; the drum pixels, which also constrain it, are silent. The drum's albedo slider, in turn, absorbs the colour of the (possibly wrong) wall: the computed gradient is the gradient of a restricted loss, and gradient descent stops where that restricted gradient vanishes, not where the full loss is minimal. The damage is largest for surfaces that are barely visible but carry much light: a bright ceiling or floor mostly out of frame.

Cheap fixes inside Cycles: (a) the per-object indirect-share diagnostic above; (b) for the two or three surfaces with the largest indirect share, a finite difference of the whole family's albedo scale (two renders each, the same SPSA machinery at family level) adds the dominant coupling term; (c) the exact light-intensity gradient of 6.1.5, which is also a "neighbour" effect.

### 3.3 Metals: a hole in the current D

For metallic = 1 the Principled BSDF has no diffuse lobe; the base colour is the conductor's Fresnel $F_0$ and the Glossy passes carry all of the colour. Diffuse Color is zero, so dI/dA = D = 0: the base colour sliders of a metal receive no albedo gradient at all from the pass route. The specular term for a single reflection off a GGX conductor is linear in $F_0$ (Schlick's $F = F_0 + (1-F_0)(1-v\cdot h)^5$ is linear in $F_0$; the lobe shape does not depend on $F_0$), so

$$S_j = A(x_1)\,D^{\text{spec}}_j, \qquad D^{\text{spec}}_j := \frac{\text{Glossy Direct}_j + \text{Glossy Indirect}_j}{\text{Glossy Color}_j},$$

and the correct sensitivity of the image to the base colour is $D^{\text{diffuse}}_j + m\,D^{\text{spec}}_j$ with $m$ the metallic weight. Two caveats: multi-scatter GGX (Cycles' default distribution on the Principled node) makes the lobe weakly nonlinear in $F_0$; and the glossy reflection of a metal object reflects the environment from neighbouring points of the same object, so the "per-pixel" colour is the first-hit colour only for single bounces. Both are second-order for the gradient's direction. What must be checked in Blender 5.3 before relying on it: the semantics of the Glossy Color pass (whether it is $F_0$ for metals and white for dielectrics). If it is, no extra render is needed; the three glossy passes of the production render give $D^{\text{spec}}$.

### 3.4 dI/dR: the specular adjoint, and why it is hard

With $\alpha = R^2$ [21][22], the GGX distribution and its derivative are

$$D(m;\alpha) = \frac{\alpha^2}{\pi\,c^2}, \quad c = (\alpha^2-1)\cos^2\theta_m + 1, \qquad \frac{\partial D}{\partial\alpha} = \frac{2\alpha\,\big(1 - (1+\alpha^2)\cos^2\theta_m\big)}{\pi\,c^3}, \qquad \left.\frac{\partial D}{\partial\alpha}\right|_{\theta_m = 0} = -\frac{2}{\pi\alpha^3}.$$

Since $\int D\cos\theta_m\,\mathrm{d}\omega_m = 1$ for every alpha, $\int \partial_\alpha D\cos\theta_m\,\mathrm{d}\omega_m = 0$: the roughness derivative is a zero-sum redistribution, negative at the highlight's centre and positive in its halo. The specular term at the first vertex and its derivative:

$$S_j(\alpha) = \int_{\Omega^+} f_{\text{GGX}}(\omega_i\!\to\!\omega_o;\alpha)\,L_i(x_1,\omega_i)\,\big|n\cdot\omega_i\big|\,\mathrm{d}\sigma(\omega_i),$$

$$\frac{\mathrm{d}S_j}{\mathrm{d}R} = 2R\int_{\Omega^+} \frac{\partial f_{\text{GGX}}}{\partial\alpha}\,L_i\,\big|n\cdot\omega_i\big|\mathrm{d}\sigma(\omega_i) \;+\; \int_{\Omega^+} f_{\text{GGX}}\,\frac{\partial L_i}{\partial R}\,\big|n\cdot\omega_i\big|\mathrm{d}\sigma(\omega_i).$$

(The full $\partial f_{\text{GGX}}/\partial\alpha$ includes the Smith masking term's dependence on alpha [22]; the Fresnel term does not depend on alpha.) Three things make this hard without a differentiable renderer.

1. It is not a per-pixel multiplication. The first integral is a lobe-shaped, signed kernel of width alpha applied to the incident radiance around the mirror direction; a "D_R map" would have to be a Jacobian over directions (and over neighbouring texels of the same surface), not a scalar per pixel. No Cycles pass carries the lobe-weighted incident radiance. For the point light the integral collapses and the direct-specular derivative is a closed form per pixel: with intensity $I_\ell$ at distance $d$, $S^{(\ell)}_j = (I_\ell/d^2)\,|n\cdot\omega_\ell|\,f_{\text{GGX}}(\omega_\ell\!\to\!\omega_o;\alpha)$, so $\mathrm{d}S^{(\ell)}_j/\mathrm{d}R = (I_\ell/d^2)|n\cdot\omega_\ell|\,2R\,\partial_\alpha f_{\text{GGX}}$: computable in numpy from the light position, the pixel's first-hit position and normal, and the GGX formula, with no render. For the sky the lobe integral can be approximated by a small quadrature of the sky model (or of a baked environment map) around the mirror direction; the error is the sky's variation inside the lobe, which is small for a smooth sky and large for the sun disk. The second integral (glossy interreflection, rough surfaces reflecting other rough surfaces of the same family) has no cheap form and stays with SPSA.
2. Detached sampling is biased here. The GGX sampling density depends on alpha, so the natural estimator drops the $f_j\,\partial_\theta p/p^2$ term (section 2.2). The PRB paper shows biased RB producing gradients "with an incorrect sign" and cites Zeltner et al. for detached sampling being "a poor choice" for directionally peaked integrands [6][18]. A real differentiable renderer fixes this with attached sampling (the 4 x 4 ray Jacobian per vertex, inverted, with a zero-mean stochastic regulariser of weight 0.01) [6].
3. Variance and a singular limit. $|\partial_\alpha D|$ scales as $\alpha^{-3}$ at the peak over a solid angle of order $\alpha^2$, so the integrated magnitude grows like $1/\alpha$: near-mirror surfaces have huge, concentrated roughness gradients. SPSA avoids the analytic form but pays for it with variance: the estimator $\hat g_k = \big(L(\theta + c\Delta) - L(\theta - c\Delta)\big)/(2c)\,\Delta_k^{-1}$ (Rademacher $\Delta$, Spall 1992 [25]) has bias $O(c^2)$ and variance proportional to $\sigma_L^2/(c^2\cdot\text{spp})$. In terms of R, $\mathrm{d}\alpha/\mathrm{d}R = 2R$ vanishes at the mirror limit, so the slider R moves very glossy materials slowly, consistent with "steps in alpha, not in r" in the physics doc.

Why we still keep SPSA: it is unbiased up to $O(c^2)$ for every parameter at once because the finite difference of an unbiased Monte Carlo estimate has expectation $(I(\theta+c\Delta) - I(\theta-c\Delta))/(2c)$ whatever the sampling strategy. It never suffers the detached-sampling bias. The price is variance and two renders per direction, which section 6 reduces.

## 4. Mitsuba 3 and Dr.Jit in detail

### 4.1 Architecture

1. Dr.Jit is a tracing just-in-time compiler. Python (or C++) code runs on special array types that record operations into a trace instead of executing: a large graph of arithmetic, loops, ray intersections and polymorphic calls to scene objects (shapes, BSDFs, textures, emitters) [7]. Five phases: tracing, kernel assembly (constant propagation, local value numbering, loop tracing, vcall tracing), compile IR, kernel cache, asynchronous kernel execution [7].
2. Backends: LLVM for the CPU (vectorised, 4 to 16 lanes) and CUDA with OptiX for NVIDIA GPUs (ray tracing hardware acceleration) [7][16]. Mitsuba 3 ships 13 compiled variants (scalar, llvm_ad, cuda_ad; rgb, mono, spectral; polarised or not) [16]. Requirements: Python >= 3.10, NVIDIA driver >= 535 for the GPU, LLVM >= 18 for the CPU [16].
3. Polymorphism: virtual calls are traced into per-instance subroutines with their closure data consolidated into a contiguous array (10 to 100 KiB per method call) so that one megakernel handles a scene with many different materials and shapes [7]. Loop tracing keeps the whole path-tracing loop inside one kernel.
4. Megakernel versus wavefront: Dr.Jit can emit either. In their benchmarks wavefront execution is 2.0x to 7.7x slower than megakernels on the GPU and more than 100x slower on the CPU, reversing the 2013 finding of Laine et al. that wavefronts were superior; memory traffic is the reason [7]. Dead-code elimination and value numbering on polymorphic calls alone gave GPU speedups of 2.5x (primal) and 3.3x to 6.6x (differential) [7].
5. Automatic differentiation: tape-based forward and reverse mode with three AD scopes (isolation boundaries, `Invoke`, custom adjoints via `CustomOp`). The paper is explicit that "the automatic derivative of a loop is almost never satisfactory"; the user supplies domain-specific adjoints. In Mitsuba 3 the path replay loop, the reparameterisation and the detailed surface intersection are custom ops [7].
6. Compilation cost: backend compilation "can be significant (longer than the kernel execution itself)"; "in typical PBDR usage, this is only necessary during the first gradient descent step" thanks to the kernel cache [7]. Textured scenes compile up to 30 percent faster because wrapping and interpolation move to the hardware texture unit [7].

### 4.2 The adjoint step: PRB versus RB

1. RB (Mitsuba 2's method) projects the loss gradient image into the scene and emits differential radiance at every vertex; "it requires an intertwined simulation of both adjoint radiance and primal radiance, which leads to a costly algorithm with quadratic runtime complexity" [7]. With detached sampling it is fast but biased; unbiased RB was 128.3 s against PRB's 30.1 s in the living room [6].
2. PRB (Mitsuba 3's family) runs two passes: a primal trace that records per-sample state, then a replay that reconstructs incident radiance by arithmetic inversion and accumulates $\partial_\theta f \cdot L_i \cdot Q$ per vertex in reverse order; constant memory, linear time, unbiased; the attached variant carries a 4 x 4 Jacobian per vertex to differentiate the sampled directions and is the first method to differentiate Dirac (smooth dielectric, conductor) BSDFs efficiently [6]. "A complete PRB optimization step actually computes one further decorrelated primal rendering that is provided to the image loss function, so there are three integration steps in total" [7]: the adjoint costs about two extra path traces per iteration.
3. Integrators shipped with Mitsuba 3 (names from the reference as known to the author; confirm in the installed version): `prb_basic` (detached sampling), `prb` (attached sampling), `prb_reparam` (attached, with reparameterisation of rays after Loubet et al. and Bangaru et al. for moving visibility boundaries), `prbvolpath` (participating media), `direct_reparam`, plus the primal `path`, `ptracer`, `aov`. For our problem `prb_basic` suffices for albedo (section 2.2: detached is unbiased for albedo) and `prb` is needed for roughness.
4. Bias from detached sampling appears exactly where our SPSA is used today: roughness, light spatial parameters. A Mitsuba 3 oracle would be run in attached mode for those.

### 4.3 The adjoint of a Principled-like BSDF with respect to roughness and albedo

Mitsuba 3's `principled` BSDF (Disney-style, with `base_color`, `roughness`, `metallic`, `specular`, `sheen`, `clearcoat`, `anisotropic`, thin film; `principledthin` for thin materials) takes every parameter as a texture slot, so base colour and roughness are maps. In a PRB step the adjoint kernel visits each vertex of the replayed path and:

1. recomputes the BSDF evaluation with Dr.Jit derivative tracking enabled on the parameter maps; the reverse-mode derivative of the GGX, sheen and clearcoat code with respect to roughness and base colour is generated automatically from the traced `eval()` (Dr.Jit's "differentiation of polymorphic calls" and "selective evaluation of partial derivatives" remove the derivatives that have no effect, which is what keeps the adjoint kernel 3 to 4x the primal instead of far more) [7];
2. multiplies $\partial_\theta f$ by the recovered incident radiance and the adjoint radiance carried from the previous vertex, and scatter-adds the product into the texels of the parameter maps (the "write-heavy" character of adjoint methods) [7];
3. in attached mode, additionally back-propagates through the sampling step using the inverted 4 x 4 Jacobian with the zero-mean regulariser (weight 0.01) [6]; in detached mode the PDF is computed with detached parameters.

The result after `dr.backward(loss)` is one gradient per texel of every map, for all maps at once, in a single adjoint pass: this is what SPSA approximates with one direction per iteration.

### 4.4 Procedural textures: what exists and what we would build

Mitsuba 3's texture plugins are `bitmap`, `checkerboard`, `mesh_attribute` and `volume` [17]. There is no Blender-style noise, no ramp, no bevel or AO node. The README states that "Materials, textures, and even full rendering algorithms can be developed in Python, which the system JIT-compiles (and optionally differentiates) on the fly" [16]. Three ways to represent our node graph:

1. Bake per iteration. Evaluate A(theta) and R(theta) per texel in the numpy twin, upload as `mi.Texture2f` (raw, differentiable texels), render, read back texel gradients, and chain-rule them through the twin's per-texel Jacobian. Cost per iteration: 8 families x 1024² texels x 31 dual numbers of numpy, a few seconds; two extra CPU-GPU transfers per family. No Dr.Jit code to write.
2. Bake the fields once, write the slider algebra in Dr.Jit. The noise, AO, bevel, pointiness and mask fields are fixed in theta (they are features of position and geometry): bake them once per object into UV textures from Blender (135 bakes, offline). The ramps, mixes, clamps and colour maths that depend on theta become a Python texture class whose `eval` uses Dr.Jit arithmetic with the sliders as grad-enabled scalars. The algebra is compiled into the megakernel; the adjoint performs the twin's chain rule itself; nothing is baked per iteration. This is the full port (section 5).
3. Image-space oracle without texel maps. Render with the production camera at 675 x 899, read the adjoint per pixel at the first vertex (it equals $Q_j L_i$, our D and its roughness analogue), and reuse the existing per-pixel twin with a UV feature render. Needs a custom Python integrator (a short PRB variant that writes the first vertex's adjoint products as images) instead of texel gradients.

### 4.5 Reported performance

1. Primal: Dr.Jit CUDA megakernel, RTX A6000, 64 spp: staircase (749 shapes, 24 BSDFs, 3 bounces) 0.36 s; living room (12 bounces) 0.71 s [7]. Glass of water (32 dielectric refractions) of the same order [7].
2. Differential: Figure 13 reports the differential portion of PRB (passes 2 and 3 of 3) at 32 spp; its final columns read 0.48x (staircase) and 0.26x (living room) of the figure's own wavefront baseline (5.74 s and 8.47 s), which is about 2.8 s and 2.2 s in the CUDA megakernel configuration (the column reading is mine; the bars stack compile, assembly, tracing and execution). Memory: 0.54 to 1.13 GiB for the megakernel adjoint against 28 to 36 GiB for the wavefront baseline [7]. The reparameterised variant "leads to very large programs compared to primal rendering or non-reparameterized methods": in wavefront form the operation count grows by more than 30x, which the optimisations "stabilize to a factor of 7-8x" (Table 1, Figure 14) [7].
3. Absolute adjoint times on an older GPU (PRB paper, TITAN RTX): 6.0 to 30.1 s for the detached-sampling gradient evaluations of its Figure 8 test scenes, constant 0.2 to 0.3 GiB [6]. No direct measurement of Mitsuba 3's PRB against that prototype is reported; the expectation of a several-fold gain rests on Dr.Jit's primal megakernels being 3.70x faster than Mitsuba 2's wavefronts on the GPU [7].
4. Against Redner on diffuse parameters: 1.1x to 1.8x per iteration (Mitsuba 2, Table 1) [15]. The gain of the EPFL line over Redner is memory (constant versus transcript) and the unbiased treatment of indirect light, not raw speed on trivial problems.

## 5. A concrete port plan and cost estimate

Assumptions for every number below: scene of 135 objects, about 350k triangles, 675 x 899 = 607,825 pixels, Cycles sky texture plus one point light, 8 material families with about 30 sliders each; GPU: NVIDIA RTX 4090 (24 GB, Ada), driver >= 535, OptiX; 32 spp per render, max depth 8 (4 diffuse, 4 glossy); linear radiance, no tone mapping in either renderer. The Dr.Jit measurements above are on an RTX A6000, which the 4090 matches or exceeds by a factor of about 1.5 to 2 for ray-tracing workloads; the extrapolation is mine, not a measurement.

### 5.1 What to export

1. Geometry: triangles with positions, normals, UVs, per object, as PLY or as `mi.Mesh` built from numpy arrays. 350k triangles is small for an OptiX BLAS; build time about 0.1 s.
2. Camera: Blender's sensor width, focal length, film fit and the camera matrix to Mitsuba's `perspective` camera (`x_fov`, film size, `to_world`). Pixel filter: Mitsuba's Gaussian against Cycles' Blackman-Harris of width 2.5 px; pick a width that matches the measured edge profile, since edge pixels mix albedos (section 3.1).
3. Lights: the point light as a `point` emitter with Cycles' power in watts converted to W/sr (divide by 4 pi for Cycles' point light convention), same spectrum. The sky: bake the Nishita sky into an HDR environment map once (Blender world bake, or evaluate the model in Python at 1 to 2 degree resolution, with the sun disk resolved) and load it as `envmap`. This is the largest fidelity risk: Cycles' sky is sampled analytically, Mitsuba's envmap with a hierarchical importance scheme; the direct-lighting distributions differ in the sun's disk and near the horizon.
4. Units and exposure: scene-linear radiance in both, no view transform, compared in EXR.

### 5.2 What to bake

1. Per object, once: the feature fields of its family (noise fields at their scales, AO, bevel, pointiness, masks) as UV textures (Blender bake of the field nodes as emission). These are theta-independent by construction (section 10 of the physics doc reads them as fixed features).
2. Per iteration (route 1 of 4.4) or never (route 2): A(theta) and R(theta) per family per texel.
3. For the image-space oracle (route 3): a UV render and an object-index render at 675 x 899 from the same camera.

### 5.3 What the adjoint gives that SPSA approximates today

1. One gradient for all sliders at once: roughness-related, noise-scale, mix weights, light intensity and colour, in a single adjoint pass, instead of one Rademacher direction per iteration. In 30 dimensions SPSA needs many iterations to assemble a comparable descent direction; the exact gradient converges in fewer iterations, especially with Adam.
2. Unbiasedness where SPSA is unbiased and detached adjoints are not: the attached PRB derivative of roughness is the right object; its variance for near-mirror surfaces is high (section 3.4) and is handled by derivative-aware sampling [18], which SPSA sidesteps at the price of two renders per direction.
3. The coupling term (section 3.2) in full: a pixel's dependence on every neighbour's albedo and roughness, direct and indirect, in the same pass.
4. Speed per iteration if the current loop runs Cycles on CPU: three GPU path traces instead of three or four CPU renders.

What it does not give: a gradient of the Cycles render. The adjoint is exact for the Mitsuba scene; the production image is Cycles. The BSDF models differ (Cycles 5.x Principled on the OpenPBR stack with Oren-Nayar diffuse and multi-scatter GGX, against Mitsuba's Disney-style `principled`), so the Mitsuba gradient is a descent direction for Cycles only approximately. The error is small for albedo (D is nearly model-independent) and unknown for roughness; it must be validated by finite differences in Cycles on a few sliders before the oracle is trusted.

### 5.4 Expected wall-clock per iteration (RTX 4090 assumption)

| Step | Estimate | Basis |
|---|---|---|
| First iteration: JIT tracing, assembly, backend compile of 3 kernels | 10 to 40 s, once | Dr.Jit compile times "longer than the kernel execution itself" [7]; cached afterwards |
| Forward path trace, 0.61 Mpx, 32 spp, depth 8 | 0.08 to 0.15 s | living room 0.71 s on A6000 at 0.92 Mpx, 64 spp, 12 bounces [7], scaled by pixels, spp and depth, 1.5 to 2x for the 4090 |
| PRB adjoint (passes 2 and 3) | 0.25 to 0.5 s | about 2 extra traces, adjoint kernel 3 to 4x the primal in IR size [7] |
| Texture upload or Dr.Jit texture evaluation per family | 0.05 to 0.3 s | 8 families; route 2 adds in-kernel noise algebra |
| Loss and its gradient in numpy (filter bank, sliced Wasserstein [26][27]) | 0.5 to 2 s | our current CPU code; porting it to Dr.Jit would remove it |
| Total per iteration | 1 to 3 s | |
| Current loop (for comparison) | 3 to 4 Cycles renders per iteration (1 with passes, 1 diffuse-only for D, 2 for SPSA) | fill in from the harness log; if each CPU render takes 15 to 40 s, 45 to 160 s per iteration |

So a 20 to 100x per-iteration speed-up over CPU Cycles if the loss stays on the CPU, and an exact multi-parameter gradient instead of a one-directional estimate. These are estimates; the only honest way to fix them is a one-day spike: export the scene, render the Cornell-box-style comparison, time it.

### 5.5 Engineering time (one experienced developer who knows Blender and Python, new to Mitsuba 3)

| Phase | Work | Days |
|---|---|---|
| A. Cycles-side improvements (section 6.1) | D from production passes; D_spec for metals; same-seed SPSA; light-group gradients; indirect-share diagnostic | 5 to 8 |
| B. Mitsuba 3 roughness oracle (route 1 or 3) | exporter (geometry, camera, light, envmap bake) 4 to 6; A/R maps or image-space adjoint integrator 3 to 4; PRB loop with Adam and the existing loss 2 to 3; validation against finite differences in Mitsuba and against Cycles SPSA directions 3 to 4 | 12 to 17 (about 3 weeks) |
| C. Full port (route 2) | Dr.Jit texture classes for the 8 families' slider algebra, 1 to 2 days each after a 3-day framework; attached PRB, loss in Dr.Jit; validation 5; integration 3 | 20 to 25 (4 to 5 weeks) |
| Running cost of B or C | two renderers to keep in sync (Blender 5.x and Mitsuba 3.9.x move independently); GPL-3 on Mitsuba 3 if distributed together (Dr.Jit is BSD-3) | |

## 6. Decision

### 6.1 Keep Cycles + passes + twin + SPSA, and improve it (do now)

1. D from the production render's passes: Diffuse Direct plus Diffuse Indirect divided by Diffuse Color, replacing the pure-diffuse second render. Saves one render per iteration and includes glossy-bounce indirect light in D (section 3.1). Verify the Diffuse Color pass semantics (diffuse lobe colour after the metallic and transmission weights).
2. $D^{\text{spec}}$ from the glossy passes of the same render, with the metallic weight: fixes the missing base-colour gradient of metals (section 3.3). Verify the Glossy Color pass semantics in Blender 5.3.
3. Same seed for the two SPSA renders (common random numbers). Cycles' sample pattern is a function of the seed and the sample count; with identical seeds the noise of the +c and -c renders is correlated and largely cancels in the difference. Cosine-sampled diffuse paths are identical; GGX-sampled directions vary smoothly with alpha, so the roughness difference stays low-variance. This should cut SPSA variance by a large factor at zero cost. Measure it.
4. Antithetic SPSA: already central differences; additionally average two orthogonal Rademacher directions per iteration when the per-direction variance is high (4 renders instead of 2) or use the multi-directional estimator. Control variates: the analytic direct-specular derivative of the point light (section 3.4, closed form per pixel) is a control variate for the roughness SPSA: compute SPSA on the residual after subtracting the analytic direct-highlight term from both renders. Warped-area sampling uses antithetic and control variates for the same reason (variance of a boundary estimator) [11].
5. Exact light-intensity gradients from Cycles light groups: the contribution of a light, direct and indirect, is linear in its intensity, so dI/d(intensity of light k) = (pass of light group k)/intensity_k, per channel for the colour. One render with light-group passes replaces the SPSA on the light's intensity and colour; only position and size stay with SPSA.
6. Coupling diagnostic: Diffuse Indirect / (Diffuse Direct + Diffuse Indirect) per object; where it exceeds about 0.3 for a surface with many pixels influenced by a neighbour, add a family-level albedo finite difference for the dominant light-carrying surfaces (section 3.2).

### 6.2 Add Mitsuba 3 as an auxiliary gradient oracle for roughness (conditional)

Scope: phase B only (route 1 or 3). Mitsuba 3 renders the exported scene with A and R as maps, computes the adjoint per texel (or per pixel at the first vertex), and hands dL/dA and dL/dR to the twin; the twin's chain rule to the sliders is unchanged; Cycles remains the production renderer and the final judge. Buy: a full gradient for roughness, scales and the light in one pass; 1 to 3 s per iteration on an RTX 4090 instead of two Cycles renders per SPSA direction; the coupling term for free. Cost: about 3 weeks plus the two-renderer maintenance; risk: the gradient is exact for Mitsuba's BSDF, approximate for Cycles', so it is a preconditioned descent direction that must be validated against Cycles finite differences per family.

Conditions to start: (a) after 6.1, the roughness and scale sliders still fail to converge in the Cycles loop; (b) a 3-week slot exists; (c) a one-day spike confirms the wall-clock estimates of 5.4.

### 6.3 Recommendation

Keep Cycles + passes + twin + SPSA as the production gradient route and do the six improvements of 6.1 first (5 to 8 days). Reasons.

1. Geometry and camera are fixed, so the hard part of differentiable rendering (boundary terms, moving discontinuities) is irrelevant to our problem, and the dominant term of the material adjoint, the visible surface's albedo times its full irradiance, is exactly what Cycles passes give for free (section 2.3). No other renderer can give a more exact answer for that term of the Cycles image, because the production image is Cycles'.
2. Our loss is statistic-based on regions, not pixel-aligned [26][27], so the exactness of a per-pixel adjoint is spent on a noisy objective; the gain of exactness is in the roughness and coupling terms, not in the albedo term.
3. The remaining approximations have cheap fixes inside Cycles: the metal gradient hole (glossy passes), SPSA variance (same seed, antithetic, the analytic direct-highlight control variate), the light (light groups), the coupling (diagnostic plus a family-level finite difference where it matters).
4. A Mitsuba 3 port buys speed and a full-gradient for roughness at the price of a second renderer, a BSDF-model mismatch that must be re-validated every time the families change, and 3 to 5 weeks. Do it only when 6.2's conditions are met, as the roughness-only oracle (phase B), never as the full port (phase C) while the node graph still changes weekly.
5. If the per-iteration time of the Cycles loop is the real bottleneck and not the gradient quality, the cheaper lever is the GPU: Cycles' OptiX backend for the three renders, which keeps a single renderer. (The realism doc targets Cycles CPU; this was not re-verified here.)

## 7. Sources

1. Jakob, Marschner 2012. Manifold exploration: a Markov Chain Monte Carlo technique for rendering scenes with difficult specular transport. ACM TOG 31(4). https://rgl.s3.eu-central-1.amazonaws.com/media/papers/Jakob2012Manifold_1.pdf
2. Zhang, Wu, Zheng, Gkioulekas, Ramamoorthi, Zhao 2019. A Differential Theory of Radiative Transfer. ACM TOG 38(6), Article 227. https://dl.acm.org/doi/10.1145/3355089.3356522 ; PDF https://cseweb.ucsd.edu/~ravir/diff_rendering.pdf
3. Zhang, Miller, Yan, Gkioulekas, Zhao 2020. Path-Space Differentiable Rendering. ACM TOG 39(4), Article 143 (listed in the bibliographies of [6] and [7]).
4. Merlin Nimier-David, publication list (checked 25 Dec 2026 for "Neural Materials": absent). https://merl.in
5. Nimier-David, Dong, Jakob, Kaplanyan 2021. Material and Lighting Reconstruction for Complex Indoor Scenes with Texture-space Differentiable Rendering. EGSR 2021 (DL-only track). Listed at https://merl.in
6. Vicini, Speierer, Jakob 2021. Path Replay Backpropagation: Differentiating Light Paths using Constant Memory and Linear Time. ACM TOG 40(4), Article 108. https://dl.acm.org/doi/10.1145/3450626.3459804 ; PDF https://rgl.s3.eu-central-1.amazonaws.com/media/papers/Vicini2021PathReplay.pdf
7. Jakob, Speierer, Roussel, Vicini 2022. Dr.Jit: A Just-In-Time Compiler for Differentiable Rendering. ACM TOG 41(4), Article 124. https://dl.acm.org/doi/10.1145/3528223.3530099 ; PDF https://rgl.s3.eu-central-1.amazonaws.com/media/papers/Jakob2022DrJit.pdf ; docs https://drjit.readthedocs.io
8. Nimier-David, Speierer, Ruiz, Jakob 2020. Radiative Backpropagation: an Adjoint Method for Lightning-Fast Differentiable Rendering. ACM TOG 39(6). https://dl.acm.org/doi/10.1145/3386569.3392406
9. Li, Aittala, Durand, Lehtinen 2018. Differentiable Monte Carlo Ray Tracing through Edge Sampling. ACM TOG 37(6), Article 222. Project page https://people.csail.mit.edu/tzumao/diffrt/
10. Loubet, Holzschuch, Jakob 2019. Reparameterizing Discontinuous Integrands for Differentiable Rendering. ACM TOG 38(6). https://dl.acm.org/doi/10.1145/3355089.3356510
11. Bangaru, Li, Durand 2020. Unbiased Warped-Area Sampling for Differentiable Rendering. ACM TOG 39(6), Article 245. https://dl.acm.org/doi/10.1145/3414685.3417833 ; PDF https://people.csail.mit.edu/sbangaru/projects/was-2020/was-2020.pdf
12. Laine, Hellsten, Karras, Seol, Lehtinen, Aila 2020. Modular Primitives for High-Performance Differentiable Rendering. arXiv https://arxiv.org/abs/2011.03277 ; code https://github.com/NVlabs/nvdiffrast
13. Liu, Chen, Li, Li 2019. Soft Rasterizer. arXiv https://arxiv.org/abs/1901.05567
14. Redner, source and docs. https://github.com/BachiLi/redner (cited as [Li et al. 2018b] in [15])
15. Nimier-David, Vicini, Zeltner, Jakob 2019. Mitsuba 2: A Retargetable Forward and Inverse Renderer. ACM TOG 38(6), Article 203. https://dl.acm.org/doi/10.1145/3355089.3356498 ; PDF https://rgl.s3.eu-central-1.amazonaws.com/media/papers/NimierDavidVicini2019Mitsuba2_7.pdf ; project page https://rgl.epfl.ch/publications/NimierDavidVicini2019Mitsuba2
16. Mitsuba 3 repository, README (variants, requirements, features, citation), version 3.9.1. https://github.com/mitsuba-renderer/mitsuba3 ; release record https://zenodo.org/records/21834771
17. Mitsuba 3 documentation. https://mitsuba.readthedocs.io
18. Zeltner, Georgiev, Jakob 2021. Monte Carlo Estimators for Differential Light Transport. ACM TOG 40(4) (listed in the bibliography of [6]).
19. Yan et al. 2023. PSDR-Room: Single Photo to Scene using Differentiable Rendering. SIGGRAPH Asia 2023. https://dl.acm.org/doi/10.1145/3610548.3618165
20. Veach 1997. Robust Monte Carlo Methods for Light Transport Simulation. PhD thesis, Stanford. https://www.graphics.stanford.edu/papers/veach_thesis/
21. Walter, Marschner, Li, Torrance 2007. Microfacet Models for Refraction through Rough Surfaces. EGSR 2007. https://doi.org/10.2312/EGWR/EGSR07/033-040
22. Heitz 2014. Understanding the Masking-Shadowing Function in Microfacet-Based BRDFs. JCGT 3(2). https://jcgt.org/published/0003/02/03/
23. Oren, Nayar 1994. Generalization of Lambert's Reflectance Model. SIGGRAPH 1994. https://doi.org/10.1145/192161.192213
24. Burley 2012. Physically-Based Shading at Disney. https://disneyanimation.com/publications/physically-based-shading-at-disney/ ; Blender manual, Principled BSDF and Cycles light passes https://docs.blender.org/manual/en/latest/
25. Spall 1992. Multivariate Stochastic Approximation Using a Simultaneous Perturbation Stochastic Approximation. IEEE Trans. Automatic Control 37(3). https://doi.org/10.1109/9.119632
26. Heitz, Haines, Vinker, et al. 2021. A Sliced Wasserstein Loss for Neural Texture Synthesis. CVPR 2021. arXiv https://arxiv.org/abs/2006.07229 ; https://doi.org/10.1109/CVPR46437.2021.00929
27. GramStatTexNet: Efficient, Interpretable, and Neuro-Inspired Texture Analysis-by-Synthesis. arXiv, submitted 18 Nov 2026. https://arxiv.org/abs/2611.23755
28. Zhao et al. 2020. Differentiable Rendering: A Survey. arXiv https://arxiv.org/abs/2006.12057 ; course Zhao, Jakob et al. 2020, Physics-based differentiable rendering: from theory to implementation, SIGGRAPH Asia 2020 https://dl.acm.org/doi/10.1145/3388769.3407454
29. Later work found in passing, not read: Worchel et al. 2025, Radiative Backpropagation with Non-Static Geometry, https://arxiv.org/abs/2504.05750 ; Constant-Memory Differentiable Light Tracing, https://arxiv.org/abs/2609.32920 ; Stochastic Graph Compression for Constant-Memory Differentiable Light Tracing, https://arxiv.org/abs/2610.10847 ; Zhang et al. 2025, Radiance Surfaces: Optimizing Surface Representations with a 5D Radiance Field Loss, SIGGRAPH 2025 (listed at https://merl.in).
30. Kajiya 1986. The Rendering Equation. SIGGRAPH 1986. https://doi.org/10.1145/15886.15886
