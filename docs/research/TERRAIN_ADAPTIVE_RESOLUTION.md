# Terrain and adaptive resolution: curvature-based, normal-change-based, off render time

Room C3/C4a, 27 Dec 2026. The research the owner asked for in the four hours before the
adaptive grid is built (`src/blagent/smith/room/adaptive_grid.py`, task t_5da57685, currently
blocked on the owner's word). This document answers the one question the build needs: *what does
it mean to subdivide a terrain adaptively on the basis of curvature and the frequency of normal
change, rather than on the basis of distance to the camera, and what do the numbers say for the
field this house actually sits on.*

The field is `terrain.terrain_height` in `src/blagent/smith/room/terrain.py`; the current build
is the Terrain geometry node group (room C2, commit 3cf216c) which displaces a uniform
`Extent=120, Resolution=241` grid. The adaptive grid is the replacement: the same field, but a
topology whose vertex count follows the field instead of a fixed grid. The measured numbers in
section 7 come from evaluating that exact field on the exact box in `out/room/claims.jsonl`
(`terrain_ground`), with the claim's parameters, on the repo's `.venv` (numpy 2.5.5), 27 Dec 2026.
Every formula below is either a standard result (cited) or a number measured here.

Conventions. A point of the ground is p = (x, y) in plan; the height field is h(x, y) in metres.
The unit normal of the surface z = h(x, y) is n = (−h_x, −h_y, 1) / √(1 + h_x² + h_y²). A quadtree
cell of side s has corners at (x₀, y₀), (x₀+s, y₀), (x₀, y₀+s), (x₀+s, y₀+s) and centre
(x₀+s/2, y₀+s/2). All lengths in metres, all angles in radians unless stated.

## 0. Two kinds of adaptive resolution; this project needs the second

"Adaptive resolution" in Blender has two meanings and they are not the same thing.

1. **Camera-based (render-time) adaptive subdivision.** This is the *Adaptive Subdivision* option
   of the Subdivision Surface modifier (Cycles only) and the Cycles *Subdivision* render setting.
   It subdivides a mesh according to how close the geometry is to the camera: nearer geometry gets
   more subdivisions, farther geometry fewer. The manual states it plainly: "Subdivide objects based
   on their distance to the camera, automatically adding more or less detail. Particularly useful
   for fine displacement detail."[1][2] The control panel is `Dicing Rate Render / Viewport` (a
   multiplier on the micropolygon size), `Offscreen Scale` (a multiplier on the dicing rate of
   geometry outside the camera view), `Max Subdivisions` (stop subdividing at this level even if the
   dicing rate would produce finer tessellation), and `Dicing Camera` (the camera used as the
   reference point, "to avoid crawling artifacts in animations when the scene camera is moving").[3]
   In the *Adaptive Space* property the subdivision is driven by *Pixel* size on screen or, for
   instanced meshes, by an object-space *Edge Length* (required for instancing).[1]

   This is exactly what the owner said is "fine and good but not optimal": the resolution depends
   on the camera. Move the camera and the mesh changes. A close-up of a flat part of the terrain
   gets more vertices than a distant ridge. It is a rendering convenience, not a description of the
   surface.

2. **Curvature-based (geometry) adaptive resolution.** The mesh is subdivided according to how
   much the surface itself varies — where it is curved, or where the normal turns — and only there.
   A flat part stays coarse no matter where the camera is; a ridge is refined wherever it is. The
   result is a *static* mesh whose topology is a function of the field alone: it is the same in the
   viewport and in the render, from every camera, and it is identical between two runs. This is
   "off render time" in the owner's sense: the resolution is decided by the geometry at build
   time, not by the render pass.

   This is what the adaptive grid does. It is the standard *adaptive mesh refinement* (AMR)
   strategy from numerical simulation, applied to a terrain: a quadtree is refined where a local
   error criterion is violated, balanced so neighbouring cells differ by at most one level (the
   2:1 rule), and converted into a conforming all-quad mesh with no T-junctions. Sections 2–4 are
   the mathematics of that strategy; section 5 is the concrete spec it becomes in this repo.

Why not just use Blender's adaptive subdivision? Because it is camera-based, and because it
subdivides a *smoothed* Catmull-Clark or displacement mesh, not the field: it cannot know where
the field's curvature is unless that curvature has already been put into the geometry. The
curvature-based grid is also the only option that produces a *conforming* mesh (no T-junctions)
with per-vertex attributes that the harness already writes (`terrain_mask`, `terrain_curv`,
`terrain_wild`), because the topology is built by hand rather than by a smoothing subdivision.

## 1. The field this house sits on

`terrain.terrain_height(x, y, box_min, box_max, margin, blend, wave_amp, noise_amp, noise_scale,
seed)` returns `(z, mask)`. The field has three regimes (from the module docstring):

* inside the box and up to `margin` away, `mask = 1` and the *waves* show through (the flat floor
  the house sits on);
* a blend ring of width `blend` where `mask` fades 1 → 0;
* the far field, beyond `margin + blend`, where `mask = 0` and the *wild* value-noise fbm takes
  over, ramping to full amplitude with distance from the box.

The final line is

    z = mask * waves + (1.0 - mask) * wild - 0.01 * (1.0 - smoothstep(0.0, 0.5, d))

where `d` is the Euclidean distance from (x, y) to the box, `waves` is a sum of two sine terms
scaled by `wave_amp`, and `wild` is `noise_amp * growth * fbm` with a 4-octave value-noise fbm of
unit standard deviation (lacunarity 2, gain 0.5, `_FBM_STD` normalisation). The last term keeps the
ground under the box at or below z = −0.01 so nothing pokes through the floors.

The actual claim (from `out/room/claims.jsonl`, `terrain_ground`):

    BoxMin = [1.9, 6.57, 0.0]   BoxMax = [18.455, 18.29, 10.18]   (plan box ~16.6 x 11.7 m)
    Margin = 4.0  Blend = 12.0  WaveAmp = 0.02  NoiseAmp = 1.5  NoiseScale = 18.0  Seed = 7
    Extent = 120.0  Resolution = 241   (centre (10.1775, 12.43))

So the rendered grid is 241 × 241 = 58 081 points over a 120 m extent, i.e. a 0.5 m spacing. The
field's total relief over that extent is −5.02 m to +4.82 m (about 9.8 m), dominated by the wild
far field. The *macro relief* inputs in the same claim (`WarpStrength=1.5, MacroScale=0.012,
MaxHeight=6.0, DetailStrength=1.2, GullyErosion=1.5`) are applied by the GN group *on top of* this
field; they are not in `terrain.py` yet. The adaptive grid takes any `h(x, y)`, so it can be given
the macro relief included once that is also expressed as a pure function.

The important structural fact for adaptivity: the field is smooth everywhere except that the
value-noise fbm is C¹ but not C² — each octave is piecewise bilinear with smoothstep blending, so
the second derivative is discontinuous (delta-like) at every noise cell boundary. That is where the
sharp curvature peaks come from (section 7). A flat region of the field is exactly flat; the
curvature is concentrated in the far field and at the noise boundaries.

## 2. The curvature criterion: the bilinear error is the Laplacian

The refine criterion in the spec (task t_5da57685) is, for a cell of side s,

    E = max over the 4 corners and the centre of |h(p) − bilinear(corners)|

where `bilinear(corners)` is the bilinear interpolant of the four corner heights. At the corners the
bilinear interpolant equals the corner value exactly, so the corners contribute 0; only the centre
matters:

    E = |h(c) − (h(x0,y0) + h(x1,y0) + h(x0,y1) + h(x1,y1)) / 4|

This is the standard measure of "how far the field is from being a plane on this cell". For a smooth
field, expand h in a Taylor series about the centre (u, v in cell units, corners at (±½, ±½)):

    E = (s² / 8) · |h_xx + h_yy| + higher order terms
      = (s² / 8) · |Laplacian h| + higher order terms

So the bilinear error is, to leading order, **(s²/8) times the absolute Laplacian of the height
field** — i.e. it is a curvature measure. The cell is refined while `E > eps` (or `need > 0.5`),
which is the same decision as "refine where the curvature is high relative to the cell size squared".
This is the curvature-based adaptive resolution the owner wants: the decision is made from the
field's second derivative, not from the camera.

The same number, measured on the actual field (section 7): fitting `E_max` over the whole domain
against s gives `E_max ≈ 0.2142 · s²`, and the measured maximum curvature is 2.13 m⁻². The two are
consistent: `(s²/8) · 2.13 = 0.266 · s²`, and the fitted constant 0.2142 corresponds to an effective
maximum curvature of about 1.7 m⁻² (the small gap is because the E-max point moves with s and the
noise's discontinuous second derivative is only approximately captured by the quadratic term). The
log–log slope of the E_max curve is **1.906**, confirming the O(s²) scaling.

**Normal-change frequency.** A second, complementary curvature measure is the rate at which the
unit normal turns per metre along the surface:

    |dn/ds| = |∇ n|,   n = (−h_x, −h_y, 1) / √(1 + h_x² + h_y²)

For small slopes |∇n| ≈ |Hessian h| (the full Hessian, not just its trace), so it is a curvature
measure of the same order as the Laplacian but sensitive to the anisotropic part (the difference
between the two principal curvatures) as well. Measured on the actual field (section 7):

    |Laplacian h|:  max 2.13, p99 0.96, mean 0.21   (m⁻²)
    |dn/ds|:        max 1.48, p99 0.70, mean 0.22   (rad/m)

The two have nearly identical statistics (max 2.13 vs 1.48, mean 0.21 vs 0.22). For this field
they are essentially the same quantity measured two ways, so either can drive the refinement and
will give a comparable mesh. The E criterion is preferable for the build because it directly
bounds the *geometric* error (the surface's deviation from a plane, in metres), while |dn/ds|
bounds the *angular* error (how much the normal can rotate). If the owner later wants the mesh to
guarantee a maximum angular deviation of the normal instead of a maximum height error, the criterion
becomes `|dn/ds| · s > θ_max` for some angle θ_max; it is the same quadtree, a different threshold.

**The practical consequence.** The current uniform grid uses s = 0.5 m everywhere. From the E(s)
curve (section 7), at s = 0.5 m the maximum bilinear error is 0.0596 m — so today the terrain
already deviates from its true surface by up to about 6 cm at the most curved spots, and about 2.9
cm at the 99th percentile. The adaptive grid with eps = 0.02 m refines only until E ≤ 0.02 m, i.e.
it removes that 6 cm error where the field is curved and leaves the flat parts at the root level.

## 3. The quadtree structure: refinement, the 2:1 rule, and hanging nodes

The adaptive grid is a quadtree over the box. (This is the standard structure for AMR; see the
review by Tabarraei and Sukumar, and the survey by Samet.)

* **Root cell** = box size / 256 (padded to a multiple). **Finest cell** = box size / `depth_max`.
  For the 120 m extent, root = 0.46875 m, finest (depth_max = 4096) = 0.0293 m. That is a range of
  2¹² = 4096 levels between coarsest and finest.
* **Refinement.** A cell of side s is refined while `(E > eps) OR (need(centre) > 0.5)` and `s >
  finest`. `need` is an optional field in [0, 1] marking where contour geometry (paths, walls, the
  house footprint) must exist, independent of curvature.
* **The 2:1 rule (restricted quadtree).** A quadtree with arbitrary refinement produces *hanging
  nodes*: a vertex that lies in the middle of another element's edge (a T-junction). Tabarraei and
  Sukumar state the problem and the fix directly: "Hanging nodes are generated after each
  refinement, if the adjacent elements are not of the same size." and "A common method that is
  widely used to minimize the number of hanging nodes is the restricted quadtree. In a restricted
  quadtree, the maximum difference between the level of refinement of adjacent elements cannot be
  more than one (this is also known as the 2:1 rule)."[4] The spec's step 2 ("a leaf with an edge
  neighbour one level finer is split; repeat until neighbours differ by at most one level") is
  exactly this rule. It is not optional: without it the mesh has T-junctions, and with it the
  neighbour arrangements are limited to a small number of cases that can be handled by templates.
* **The three classical ways to handle hanging nodes.** Tabarraei and Sukumar list them:
  1. Add temporary triangular or rectangular elements to the elements that have a hanging node, to
     obtain a compatible mesh. "On using the 2:1 rule, the variation of neighbour arrangements is
     limited to five cases and therefore a compatible mesh can be easily obtained."[4]
  2. Constrain the hanging node to a corner node (requires transforming the shape functions).
  3. Use Lagrange multipliers or penalty methods to treat the incompatibility (algorithmic
     complexity).[4]

  The spec's step 3 is a *variant of (1)*, but with the constraint that **all faces are quads**:
  instead of adding triangles, it inserts a centre vertex N and connects it to the boundary midpoints,
  so the cell with k midpoints on its sides is split into all-quad faces (the k = 0, 1, 2, 3 cases
  are given explicitly in the spec). The k = 3 case (midpoints on three sides) does not use N; it
  splits the cell into its four children and applies the rules to the children, each of which then
  has k ≤ 2. This is the "split the coarse cell according to templates" remedy noted in the quadtree
  meshing literature (Zafar)[5], with the extra constraint that no triangle or ngon is ever
  produced.

**Why all-quad, no T-junctions.** The harness stores per-vertex attributes (`terrain_mask`,
`terrain_curv`, `terrain_wild`) and later evaluates the field again at vertices. A T-junction (a
vertex in the middle of another face's edge) means two vertices with the same position but
different attribute values and different connectivity, which breaks the attribute read-back and the
"no vertex lies in the middle of another face's edge" invariant the tests enforce. The all-quad,
no-T-junction mesh keeps every vertex at a cell corner or a cell centre or an edge midpoint, with
a well-defined level and cell size, so the per-vertex attributes are unambiguous.

## 4. The concrete spec (task t_5da57685), read against this research

The task body is already written in full detail; this section is the research reading of it, i.e.
what each requirement means and what the numbers say, so the builder (the local Bonsai model) does
not have to re-derive it.

1. **`adaptive_grid(h, box, eps=0.02, need=None, depth_max=4096)`** returns
   `dict(v float64 [n, 2], q int64 [m, 4], level int16 [n], cell float32 [n])`.
   `v` are vertex positions, `q` are quad faces (4 vertex indices each), `level` is per-vertex the
   level of its finest incident leaf, `cell` is per-vertex the size of that finest incident leaf.

2. **The refine criterion (step 1)** is the curvature criterion of section 2: `E > eps` means
   "the field deviates from a plane by more than 2 cm on this cell". With the measured field, a
   cell of side s needs E ≤ 0.02, i.e. `s ≤ sqrt(8·0.02/|Laplacian|)`. At the maximum curvature
   (2.13 m⁻²) that is s ≤ 0.22 m; at the median curvature (0.14 m⁻²) it is s ≤ 1.07 m. So the grid
   is finest (around 0.2 m) only where the field is genuinely curved, and coarse (around 1 m) where
   it is flat. The flat parts of the house's ground (inside the box, the waves region) stay at the
   root level (0.46875 m).

3. **The 2:1 balance (step 2)** must be run *after* the refine pass, and iterated, because refining
   one cell can make its neighbour (coarser) violate the rule, which forces the neighbour to be
   split, which can make *its* neighbour violate, and so on. This is the "graded transition rather
   than a cliff" that the quadtree meshing literature describes.[5] The iteration terminates because
   the level difference is bounded by 1 and the depth is bounded by `depth_max`.

4. **The all-quad faces (step 3)** are the template cases. The k = 3 case (three finer neighbours)
   is the one that must not use the centre vertex: with three midpoints the centre-vertex construction
   would leave one side unhandled, so the cell is split into four children instead (each child then
   has at most two finer neighbours). This is the crux of the algorithm and the part most likely to
   produce a triangle or a T-junction if implemented carelessly; the tests (a)–(c) are written to
   catch exactly that.

5. **True heights (step 4).** Every vertex takes the true h at its own position — midpoints, the
   centre N, all of them. No averaging, no smoothing. This is what makes the mesh actually lie on
   the field: the vertex height is h evaluated at that vertex's (x, y), so the height error is zero
   at every vertex (the E criterion bounds only the error *between* vertices, i.e. on the face,
   which the bilinear face interpolation reproduces exactly).

6. **Per-vertex level and cell (step 5).** Each vertex carries the level and the size of its
   *finest* incident leaf. A vertex on the boundary between a coarse and a fine cell is incident to
   both; the level/cell reported is that of the finer one. This is what lets a downstream consumer
   know how much detail a neighbourhood has.

7. **The tests (a)–(h).** These are the acceptance criteria and they are the "cannot fail" tests.
   (a) every face has 4 distinct vertices (no degenerate quad); (b) every interior edge is shared by
   exactly two faces and no vertex lies in the middle of another face's edge (no T-junction); (c)
   neighbour leaf levels differ by at most 1 (the 2:1 rule); (d) a flat field gives every cell at
   the root (the criterion never fires); (e) a 60 m box with `h = 0.5 sin(2πx/3) + 0.5 sin(2πy/3)`
   has no cell above 1 m and E ≤ eps on every cell (a known analytic field, so the bound is
   checkable); (f) a 6 m ridge in one quarter leaves the flat part at the root and keeps the total
   face count under 25 percent of the uniform finest grid (the whole point of adaptivity: the flat
   part is not over-refined); (g) a flat field with `need = 1` in a 6 m disc refines only the disc
   to the finest level (the `need` field drives refinement independent of curvature); (h) the real
   `terrain.py` field over its box with depth_max 4096 gives a face count between 20 000 and 400 000.

   **What the measured numbers say about (h).** If the field were refined uniformly to the size where
   E = 0.02 (s ≈ 0.3055 m), the domain would need (120/0.3055)² ≈ 154 247 cells. But the adaptive
   grid refines only where E > 0.02 — the flat region (inside the box plus the gentle waves) stays at
   the root level (0.46875 m, 256² = 65 536 cells, but most of those are not leaves; the actual leaf
   count in the flat region is much smaller because they are not refined). From the measured
   curvature statistics, only about 9.6% of the 0.05 m grid points (554 227 of 5 764 801) have
   |Laplacian| > 0.5, and those are concentrated in the far field and at the noise boundaries. So the
   adaptive leaf count will be well below 154 247 and comfortably inside the 20 000–400 000 window.
   The builder should report the actual count (the task asks for it verbatim) and the wall time of
   one `adaptive_grid` call.

## 5. Getting the mesh into Blender (off render time)

The adaptive grid produces a pure numpy result `(v, q, level, cell)`. To put it in Blender as a
static mesh (so the resolution is fixed at build time and independent of the camera):

1. Build a `bpy.types.Mesh` with `v` as vertices and `q` as faces (each face is a 4-index quad).
   `mesh.from_pydata(vertices, edges=[], faces=q)`. The faces are quads, so Blender keeps them as
   quads (it does not triangulate on import).
2. Set the vertex positions in world coordinates (the field is already in world metres).
3. Store the per-vertex attributes `terrain_mask`, `terrain_curv`, `terrain_wild` (and the new
   `level`/`cell` if wanted) as named vertex attributes via `mesh.attributes.new` and filling the
   data array. This is the same pattern the current Terrain group uses with `Store Named Attribute`.
4. Smooth-shade the mesh and recalculate normals. Because the mesh is a height field with no
   T-junctions, the face normals from the quads are consistent; `bpy.ops.mesh.normals_make_gentle` or
   the object's smooth-shading gives the correct per-vertex normals. There is no smoothing-subdivision
   involved, so the surface is exactly the field (the vertices are on the field, the faces are
   bilinear, so the only deviation is the E ≤ eps bound).
5. **Do not** enable Cycles Adaptive Subdivision on this object. It would subdivide based on the
   camera, defeating the point. The adaptive resolution is already in the geometry. (If the object is
   also used with a Displacement shader, the displacement should be off or the geometry should be
   left as the final surface.)

The alternative — doing the adaptive subdivision *inside* geometry nodes — is not available natively.
The GN *Subdivision Surface* node uses Catmull-Clark and takes a single uniform `Level` input; there is
no curvature-based adaptive option, and the *Subdivide* (simple) node is all-or-nothing (it does not
accept a selection, so it cannot subdivide only part of the mesh).[6] The only way to get per-region
subdivision in GN is to hand-build the topology (which is what the numpy module does) or to use a
custom GN group with a threshold-driven level (the approach in community tutorials, which "can work
reliably only with basic shapes" and "will result in occasional glitches" on more complex geometry).[7]
So the numpy module is the correct path, and it is what the blocked task is building.

## 6. The `need` field: where geometry must exist

The `need` parameter is a field in [0, 1] over the box, independent of curvature, marking where
contour geometry must exist. The refine condition is `E > eps OR need(centre) > 0.5`. This is how
the terrain will know to keep high resolution along the house footprint, along paths, or along any
linear feature that curvature alone would miss (a long straight ridge has low curvature but needs
vertices along it). In the house's case the natural `need` field is the box itself (the house sits
on the ground and the ground under and immediately around it must be resolved) plus any future paths
or walls. Test (g) checks exactly this: a flat field with `need = 1` in a 6 m disc refines only the
disc to the finest level.

## 7. Measured numbers (the real field, 27 Dec 2026)

Measured by evaluating `terrain.terrain_height` and `terrain_curvature` on the actual box
(1.9, 6.57)–(18.455, 18.29), extent 120 m, on a 0.05 m grid (2401 × 2401 = 5 764 801 points), with
the claim parameters (Margin 4.0, Blend 12.0, WaveAmp 0.02, NoiseAmp 1.5, NoiseScale 18.0, Seed 7),
in the repo's `.venv` (numpy 2.5.5). Field evaluation took 10.5 s; the curvature (5-point Laplacian,
h = 0.1 m) took 100 s.

**Height field.** z ranges from −5.02 m to +4.82 m (relief ≈ 9.8 m).

**Curvature |Laplacian z| (m⁻²):**

| statistic | value |
|-----------|-------|
| max       | 2.12989 |
| p99.9     | 1.36236 |
| p99       | 0.95535 |
| p95       | 0.63927 |
| p50       | 0.13961 |
| mean      | 0.20787 |
| count > 0.1 | 3 499 805 / 5 764 801 (60.7%) |
| count > 0.5 | 554 227 / 5 764 801 (9.6%) |

**Slope |∇z| (dimensionless):** max 1.3292, p99 0.8053, p95 0.6360, mean 0.2604. Maximum angle to
the horizontal = 53.0°.

**Normal-change frequency |dn/ds| (rad/m):** max 1.4762, p99 0.6963, p95 0.5143, mean 0.2221.
Count with |dn/ds| > 0.1 = 4 430 554 / 5 764 801 (76.9%).

**Bilinear error E(s) over the whole domain** (`E = |h(centre) − mean(4 corners)|`):

| s (m)   | E_max    | E_p99    | E_mean   | cells       |
|---------|----------|----------|----------|-------------|
| 1.0     | 0.20464  | 0.10555  | 0.02326  | 14 400      |
| 0.5     | 0.05960  | 0.02855  | 0.00629  | 57 600      |
| 0.25    | 0.01557  | 0.00737  | 0.00161  | 230 400     |
| 0.1     | 0.00269  | 0.00120  | 0.00026  | 1 440 000   |
| 0.05    | 0.00069  | 0.00030  | 0.00007  | 5 760 000   |

Fitted as `E_max = c · s²`: log–log slope = **1.906** (≈ 2, confirming O(s²)), c = **0.2142**, so
`E_max ≈ 0.2142 · s²`. The cell size at which E = eps = 0.02 is `s = sqrt(0.02/0.2142) = 0.3055 m`,
which corresponds to (120/0.3055)² ≈ **154 247 cells** if the whole domain were refined uniformly to
that size. The adaptive grid refines only where E > 0.02, so the actual leaf count is well below
this (see section 4, point 7).

**Consistency check.** `(s²/8) · max|Laplacian| = (s²/8) · 2.13 = 0.266 · s²`, close to the fitted
0.2142 · s². The agreement confirms that the E criterion is measuring the Laplacian (curvature),
as derived in section 2.

## 8. References

[1] Blender Manual, Subdivision Surface Modifier, "Adaptive Subdivision" (Cycles Only) and
   "Adaptive Space" (Pixel / Object).
   https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/subdivision_surface.html
   (read 27 Dec 2026).

[2] Blender Manual, Cycles render settings, "Subdivision" (Dicing Rate Render/Viewport, Offscreen
   Scale, Max Subdivisions, Dicing Camera).
   https://docs.blender.org/manual/en/latest/render/cycles/render_settings/subdivision.html
   (read 27 Dec 2026).

[3] Blender Manual, Cycles object settings, "Adaptive Subdivision" (Dicing Scale, known
   limitations: instancing not tessellated individually).
   https://docs.blender.org/manual/en/latest/render/cycles/object_settings/adaptive_subdiv.html
   (read 27 Dec 2026).

[4] Tabarraei, A.; Sukumar, N. 2005. Adaptive computations on conforming quadtree meshes.
   Finite Elements in Analysis and Design 41(7-8): (the quadtree data structure, the 2:1 rule, the
   three classical hanging-node methods, the five neighbour arrangements under the 2:1 rule).
   https://doi.org/10.1016/j.finel.2004.08.002
   https://escholarship.org/content/qt42c3h3zw/qt42c3h3zw.pdf (read 27 Dec 2026).

[5] Zafar, W. Quadtrees, Spatial Decomposition, and Mesh Generation (the 2:1 balanced quadtree,
   the conforming-mesh template remedies, the six-step workflow).
   https://www.wasilzafar.com/pages/series/computational-geometry/quadtrees-spatial-decomposition-meshing.html
   (read 27 Dec 2026).

[6] Blender Manual, Geometry Nodes, Subdivision Surface Node (Catmull-Clark, single Level input, no
   curvature-adaptive option).
   https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/mesh/operations/subdivision_surface.html
   (read 27 Dec 2026).

[7] Blender Artists, "adaptive subdivision using geometry nodes" (the Subdivide node does not accept
   a selection; the custom GN approach "can work reliably only with basic shapes").
   https://blenderartists.org/t/adaptive-subdivision-using-geometry-nodes/1470156 (read 27 Dec 2026).

[8] Samet, H. The quadtree and related hierarchical data structures. ACM Comput. Surv. 16(2)
   (1984): 187–260. https://doi.org/10.1145/58712 (the foundational quadtree survey; cited via [4]).
