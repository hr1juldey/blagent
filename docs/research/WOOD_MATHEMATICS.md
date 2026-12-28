# Wood mathematics: the log frame, the ring field, the sawing, the attributes, the displacement, the damage, the volumes

Room B, 27 Dec 2026. The mathematics a plank carries, written as expressions a geometry node group can evaluate, with a
reference implementation (`src/blagent/smith/wood.py`, pure numpy, no Blender) and its tests
(`tests/smith/test_wood.py`). Read this before building the Planks group's grain, before the nail, beam end and door
leaf details of room D, before any weathering rule. Every formula below is in wood.py under the name on its
`wood.py:` line; the tests pin the ones that can be measured (section 9); the sources are section 10, every
quotation of section 0 checked against its source text on 27 Dec 2026.

Conventions. A point of the plank is p = (x, y, z) in plank-local metres: x along the length (the grain), y through
the thickness (the wide face's normal), z across the width; the box is x in [−L/2, L/2], y in [−T/2, T/2],
z in [−W/2, W/2]. This is the frame the Planks group already builds (L along x, Thick along y, PlankW along z, the
deck's plane xz). Vectors are columns; |v| is a length, v . w a dot product, v x w a cross product. S(x) is the
smoothstep 3x² − 2x³ clipped to [0, 1]; frac(x) = x − floor(x); clip01 clips to [0, 1]. Angles in radians, lengths in
metres, time in years, moisture content as a fraction of the oven-dry mass. Everything a node group needs is in the
Math, Vector Math, Noise Texture and Store Named Attribute nodes; the one logarithm is a Math node (base e), the
two inverse trigonometric functions are Math Arctan2 and Arccos, the one exponential a Math Exponent.

## 0. The wood science the mathematics rests on

Every statement in this section is from the cited source; the formula it feeds is marked **Feeds:**.

1. Rings, earlywood, latewood, the pith. A cross section shows "pith (F), a small core of tissue located at the
   center of tree stems, branches, and twigs about which initial wood growth takes place".[1] "The inner part of the
   growth ring formed first in the growing season is called earlywood and the outer part formed later in the growing
   season, latewood"; "Earlywood is characterized by cells with relatively large cavities and thin walls. Latewood
   cells have smaller cavities and thicker walls"; "Earlywood is lighter in weight, softer, and weaker than
   latewood."[1] New wood is laid down outside the old: the rings are nested shells around the pith.[1] **Feeds:** the
   ring field (section 2): latewood is the outer band of every ring, phi = 0 at a ring boundary, phi = 1 at the next.
2. Ring width and the latewood share. "The growth ring width can vary anywhere between 2 mm through to 20 mm,
   generally decreasing further away from the pith" (citing Ivković et al. 2013).[15] "The early season growth in a tree, which produces earlywood
   (periclinal growth), accounts for 40–80% of a ring's growth in width for a year", so the latewood share is 20 to
   60 percent of a ring.[16] **Feeds:** ring_w (default 4 mm), the trend with the cone radius (a_r < 0: narrower toward
   the bark), latewood_frac (default 0.25).
3. Taper. "Taper rates describe the change in the stem diameter per one unit of height"; the average stem taper
   rates above breast height are 0.010 to 0.014 for the pines (shortleaf −0.0132, loblolly −0.0142) and 0.012 to 0.021
   for the oaks (white oak −0.0169), in diameter per unit height.[8] "Diagonal grain is produced by sawing a log with
   pronounced taper parallel to the axis (pith) of the tree."[3] **Feeds:** log_taper = half the stem taper rate,
   default 0.006 m of radius per metre; the rings are cones around the pith, and that is what makes the cathedral
   figure (section 3).
4. Knots. "A knot is that portion of a branch that has become incorporated in the bole of a tree"; knots are
   intergrown (the limb alive) or encased (the limb dead); "the fibers around the knot are distorted, resulting in
   cross grain", and "checking often occurs around the knots during drying."[3] "The lateral branches are intergrown
   with the wood of the trunk as long as they are alive."[1] **Feeds:** knot_list (positions and radii, the axis
   radial), the grain deflection and the ring shift of section 5.
5. Spiral grain and slope of grain. "Spiral grain is caused by winding or spiral growth of wood fibers about the bole
   of the tree instead of vertical growth"; "Drying checks on a flatsawn surface follow the fibers and indicate the
   slope of the fiber."[3] **Feeds:** grain_tilt (the fibres' angle in the ring's tangent plane, default 0.03 rad), the
   fibre direction grain_dir.
6. Plain, rift and quarter sawn. "Lumber can be cut from a log in two distinct ways: (a) tangential to the annual
   rings, producing flatsawn or plainsawn lumber ... and (b) radially from the pith or parallel to the rays, producing
   quartersawn lumber"; "In commercial practice, lumber with rings at angles of 45° to 90° to the wide surface is
   called quartersawn, and lumber with rings at angles of 0° to 45° to the wide surface is called plainsawn."[2] The
   trade splits the lower half further by the ring angle to the face: "About 0 to 30 degrees" plain sawn, whose face
   shows "Arches and flames (cathedrals)"; "About 30 to 60 degrees" rift sawn, "Straight, uniform, little fleck";
   "About 60 to 90 degrees" quarter sawn, "Straight, with ray fleck".[14]
   **Feeds:** section 3's classes use the trade's 30 / 60 degree boundaries (the FPL's 45 degree line is the
   plain-or-quarter split without a rift class).
7. Shrinkage and the fibre saturation point. "Tangential shrinkage is about twice as great as radial."[2] The
   dimensional change coefficients per percent of moisture (radial CR, tangential CT, within 6 to 14 percent) are for
   shortleaf pine 0.00158 and 0.00271, coast Douglas-fir 0.00165 and 0.00267, white oak 0.00180 and 0.00365, red oak
   0.00158 and 0.00369;[5] "Tangential values for S0 should be used for estimating width shrinkage of flatsawn
   material and radial values for quarter-sawn material."[2] The fibre saturation point is about 30 percent moisture
   ("the approximate fiber saturation point").[2] **Feeds:** eps_t = 0.08, eps_r = 0.05 (southern pine, green to
   oven dry, Table 15–1 of [7]: flat grain 8, vertical grain 5), FSP = 0.30, the drying strain of section 2 and the
   split of section 6.
8. Drying checks and shakes. "Surface checks occur early in drying when the shell of a board is stressed in tension
   enough to fracture the wood. These checks occur most often on the face of flatsawn boards"; "End checks ... are
   similar to surface checks but appear on the ends of boards. End checks occur because the rapid longitudinal
   movement of moisture causes the board end to dry very quickly".[5] "checking is less severe in coniferous wood
   (softwood) whose growth ring are perpendicular to the exposed surface (radial or quarter-sawn boards) when compared
   to wood whose growth rings are mainly parallel to the surface (tangential or flat-sawn boards). Checks in
   quarter-sawn softwoods often develop at the interface between denser bands of summer wood (latewood) and lower
   density springwood (earlywood). In flat-sawn softwoods, checks develop in and propagate radially into wood via
   rays."[9] "Fewer checks develop in woods with moderate to low specific gravity than in those with high specific
   gravity, and vertical-grain boards have fewer checks than do flat-grain boards."[7] "an end coating is needed to
   prevent seasoning checks, through which infection can enter the log."[6] **Feeds:** the check field of section 5
   (radial planes, open at the ends, width growing with the ring angle) and the split of section 6.
9. End grain against long grain. "The end grain of wood absorbs moisture much faster than does the face grain, and
   finishes generally fail in the end grain first"; "the end grain of wood, the most absorptive of the wood
   surfaces".[7] "wood absorbs moisture much faster through its end grain (longitudinal direction) than through
   transverse directions" (quoting Shmulsky and Jones 2019)[13]; "Diffusion in the longitudinal direction is about 10 to 15 times faster than radial or
   tangential diffusion, and radial diffusion is somewhat faster than tangential diffusion."[5] Nails "driven parallel
   to the wood fibers (that is, into the end of the piece)" lose withdrawal resistance: "in the softer woods drops to
   75% or even 50% of the resistance obtained when the nail is driven perpendicular to the grain", and laterally
   "about two-thirds that for nails driven into the side grain".[4] **Feeds:** end_grain (20 degrees), exposure (the
   ends take water first), the rot's along-grain speed ratio.
10. Weathering and rot. Weathering "occurs through photo-oxidation of the surface catalyzed by ultraviolet (UV)
    radiation"; "only about 6 mm (1/4 in.) of wood is lost in a century"; "Cyclic wetting and drying roughen the
    surface, raise the grain, cause differential swelling of earlywood and latewood bands, and result in many small,
    parallel checks and cracks"; "all woods become gray because of the loss of colored components from the wood
    surface and the growth of mildew. As the surface erodes, it becomes uneven because of the different erosion rates
    of earlywood and latewood"; "lignin is affected by photodegradation more than are celluloses, lignin degrades and
    cellulose fibers remain loosely attached".[7] "the hard, dense hardwoods erode at a rate similar to that observed
    for the latewood of softwood species (estimated at 3 mm per century, compared to 6 mm for earlywood of
    softwoods)"; "the erosion rate per unit time depended predominantly on the wood density ... approximately linear
    within a wood density range of 0.3–1.0 g/cm3"; the changes "occur to a depth of only 0.05-2.5 mm".[11] Measured
   near Madison, Wisconsin: over years 8 to 16, earlywood and latewood erode at 77 and 44 µm/year (Douglas-fir,
   vertical grain) and 59.5 and 34 (southern pine); over years 0 to 10, at 42 and 35 (ponderosa pine) and 58 and 39
   (western hemlock).[12] Decay:
    "Serious decay occurs only when the moisture content of the wood is above the fiber saturation point (average
    30%)"; "wood will not decay if it is kept air dry, and decay already present from prior infection will not
    progress."[6] "Wood kept constantly dry does not decay"; "Wood deteriorates more rapidly in warm, humid areas
    than in cool or dry areas."[2] **Feeds:** weathering_erosion (0.06 mm a year in earlywood at full exposure, half in
    latewood), weathering_grey, damage_rot (moisture ramp 20 to 30 percent, Q10 = 2).
11. Nails: crushing and splitting by ring angle. "the less dense species do not split as readily as the denser
    ones"; "sharp points accentuate splitting in certain species"; "Lead holes also prevent or reduce splitting of the
    wood, particularly for dense species"; "nails should be driven no closer to the edge of the side member than
    one-half its thickness and no closer to the end than the thickness of the piece."[4] Quarter sawn timber's
    disadvantages include "Nailing on face more prone to splitting"; back (plain) sawn timber's advantages include
    "Less prone to splitting when nailing".[10] The tension perpendicular to the grain of clear softwood scales as
    3,800 G^0.78 kPa green (G the specific gravity; Table 4–3, metric),[3] so the latewood holds a crack better than the earlywood.
    **Feeds:** damage_nail (the head crushes the earlywood; the split along the rings when the ring angle is small).

## 1. The log frame: the pith axis and the coordinates (rho, theta, s)

The pith axis is a line with a slight bend: an arc of curvature kappa in a plane. Four plank attributes place it:
`log_pith` p0 (the point of the axis at the plank's centre, s = 0, plank-local metres), `log_axis` a (unit, +s
toward the top of the tree), `log_bend` kappa (1/m; 0 is straight), `log_bend_dir` b0 (unit; the axis curves toward
it). Orthonormalise b0 against a, and complete the frame:

    b = (b0 − (b0 . a) a) / |b0 − (b0 . a) a|        n = a x b        R = 1 / kappa        O = p0 + R b

The axis is c(s) = p0 + R sin(s/R) a + R (1 − cos(s/R)) b (an arc of radius R through p0 with tangent a, bending
toward b; for kappa → 0 it is the straight line p0 + s a). The cross-section plane at s is the plane through c(s)
orthogonal to the axis.

wood.py: `log_frame(plank)`

1.1 Forward map, a point to (rho, theta, s). With v = p − p0 (straight axis) or w = p − O (arc):

    straight:  s = v . a        d = v . b        u = v . n
    arc:       u = w . n        w_par = w − u n        s = R atan2(w . a, −w . b)        d = R − |w_par|
    both:      rho = sqrt(d² + u²)                       theta = atan2(u, d)

s is the arc length along the axis to the point of the axis nearest p (the nearest point of a planar arc is the
radial projection of the in-plane part w_par, exact for every point within R of the axis); rho is the distance from
the axis in the cross-section plane; theta the angle around it, measured from the bend direction b (at s) toward n.
d is the signed in-plane coordinate toward b, u the out-of-plane one. The map is exact for the arc (the round trip in
the probe of 27 Dec 2026 reproduces p to 1.1e-14 on the default arc, 5.6e-17 on the straight axis; the test's bar is 1e-10) and exact for the straight axis.

The matrix the task asks for is the straight case: the plank-to-log rotation has the frame's vectors as rows and the
translation is −(that) p0, in homogeneous coordinates

    [s]   [ aᵀ ]        [s d u]ᵀ = M p,   M = [ aᵀ  −aᵀ p0 ]
    [d] = [ bᵀ ] (p − p0)                  [ bᵀ  −bᵀ p0 ]
    [u]   [ nᵀ ]                          [ nᵀ  −nᵀ p0 ]
                                        [ 0      1    ]

(the rotation is orthogonal, so M⁻¹ = [a b n | p0; 0 1]), and (rho, theta) = (hypot(d, u), atan2(u, d)) is the
cylindrical change of coordinates on top of it. The arc replaces the linear s = v . a and d = v . b by the two
closed forms above; it is not a matrix, and nothing is lost: a geometry node evaluates both with a Vector Math Dot
Product chain, an Arctan2 and a Square Root.

wood.py: `log_coords(p, plank)` -> (rho, theta, s)

1.2 Inverse map, (rho, theta, s) to the point. With d = rho cos theta and u = rho sin theta:

    straight:  p = p0 + s a + d b + u n
    arc:       p = O + (R − d) (sin(s/R) a − cos(s/R) b) + u n

wood.py: `log_coords_inverse(rho, theta, s, plank)`

1.3 The local basis at (theta, s): the fibre direction e_s, the radial direction e_rho (across the rings, away from
the pith) and the ring tangent e_theta (around the pith):

    e_s    = cos(s/R) a + sin(s/R) b            (straight: a)
    e_b    = −sin(s/R) a + cos(s/R) b           (straight: b)
    e_rho  = cos(theta) e_b + sin(theta) n
    e_theta = e_s x e_rho

orthonormal and right handed (e_rho x e_theta = e_s). wood.py: `log_basis(theta, s, plank)`

1.4 The taper. The radius lost per metre toward the top, k_t = log_taper (m/m), turns the rings from cylinders into
cones: a ring is the set of points whose cone radius is constant,

    rho_c = rho + k_t s

wood.py: `cone_radius(rho, s, plank)`

GN recipe: Position → three Vector Math Dot Products against a, b, n (or the Subtract from O first when kappa ≠ 0) →
Math Arctan2, Math Square Root (rho), Math Hypot-free hypot = sqrt(d² + u²); Store Named Attribute ring_radius (rho)
if wanted. The basis is three Combine XYZ from the same scalars.

## 2. The ring field: the width, the phase, the latewood

2.1 The ring width with its two slow drifts. w(rho_c, s) [m] is the nominal ring_w at the plank's centre, times a
trend across the radius and a slow drift along the axis:

    g(s)   = 1 + a_s (sin(2 pi s / lambda_s + psi) − sin psi)          (a_s = drift_a, lambda_s = drift_lambda, psi = drift_phi)
    g'(s)  = a_s (2 pi / lambda_s) cos(2 pi s / lambda_s + psi)
    rho_c0 = |p0|                                                       (the cone radius at the plank's centre)
    h(rho_c) = (1 + a_r rho_c / rho_c0) / (1 + a_r)                     (a_r = drift_r; 1 at rho_c0)
    w(rho_c, s) = ring_w h(rho_c) g(s)

Both factors are 1 at the plank's centre (s = 0, rho_c = rho_c0), so ring_w is the ring width there whatever the
drifts. The earlywood and latewood widths are the shares of it:

    w_ew = (1 − f_lw) w          w_lw = f_lw w          (f_lw = latewood_frac)

wood.py: `ring_drift(s, plank)`, `ring_drift_derivative(s, plank)`, `ring_width_trend(rho_c, plank)`,
`ring_width(rho_c, s, plank)`, `earlywood_width(rho_c, s, plank)`, `latewood_width(rho_c, s, plank)`

2.2 The ring number, the integral of d rho / w. The rings from the pith are counted by the integral; with the
widths above it has a closed form (a logarithm):

    G(rho_c) = integral_0^rho_c d rho' / h(rho') = (1 + a_r) rho_c0 / a_r . ln(1 + a_r rho_c / rho_c0)
             → rho_c   when a_r → 0
    n(rho_c, s) = ( G(rho_c) / g(s) − G(rho_c0) ) / ring_w

n is 0 at the plank's centre and rises by 1 per ring toward the bark: the local ring width is exactly
1/(dn/d rho_c) = w(rho_c, s), which the test checks along a radius. The count from the pith itself,
N_pith = G(rho_c) / (ring_w g(s)), is what the ring surface's tilt needs (section 3).

wood.py: `ring_integral(rho_c, plank)`, `ring_number(rho_c, s, plank)`, `rings_from_pith(rho_c, s, plank)`

2.3 The ring phase in [0, 1) and the latewood mask:

    phi = frac(n + ring_phase0)

phi = 0 at a ring boundary (the latewood of one year against the earlywood of the next), earlywood first, latewood
last; ring_phase0 is the phase at the plank's centre. The latewood mask:

    L(phi) = S( ½ + (phi − (1 − f_lw)) / tau ) . S( ½ + (1 − phi) / tau )          (tau = latewood_tau, in ring phase)

a band of nominal width f_lw entered through a smoothstep of width tau centred on phi = 1 − f_lw and left through a
half one centred on the boundary itself: the density jump at the boundary is real, the next ring's earlywood starts
at 0. Its mean over a ring is latewood_mean = f_lw − 3 tau / 32 (the half ramp's deficit), so the centred profile

    L~(phi) = L(phi) − latewood_mean

has zero mean and moves no volume. The earlywood attribute is E = 1 − L.

wood.py: `ring_phase(rho_c, s, plank)`, `latewood(phi, plank)`, `latewood_mean(plank)`, `latewood_profile(phi, plank)`,
`earlywood(phi, plank)`

2.4 The drying strain of a ring layer, for the split and the checks. Shrinkage follows density ("the swelling of wood is directly proportional to specific gravity"[7]), so the latewood
shrinks more than the earlywood by r_eps = latewood_shrink (default 1.5):

    eps(phi) = eps_t (1 + (r_eps − 1) L(phi))            [m/m]

wood.py: `drying_strain(phi, plank)`

GN recipe: g(s) and h(rho_c) from Math nodes; G from a Math Logarithm (base e, 2.718281828) or, with drift_r = 0,
G = rho_c directly; n, frac (Math Fraction), the two smoothsteps (Map Range, smooth step interpolation, or
3x² − 2x³ by Math nodes), one Multiply. Store ring_phase (float, point), ring_radius (float, point).

## 3. The sawing: the ring angle, the figure, the grain lines

3.1 The ring angle of a face. For a face with unit normal n_f, with the basis (e_rho, e_theta) at the plank's centre:

    beta = atan2( |n_f . e_rho|, |n_f . e_theta| )        in [0, pi/2]

the angle between the face's normal (projected into the cross-section plane) and the ring tangent: beta = 90° is a
plain sawn face (its normal is radial, the rings run along it), beta = 0 a quarter sawn face (its normal is
tangential, the rings cross it). The trade's quantity, the angle of the rings to the face, is
alpha = pi/2 − beta. The classes follow the trade's boundaries [14]:

    saw_figure(beta) = 'flat' (cathedral) if beta >= 60°,  'rift' if 30° < beta < 60°,  'quarter' (stripes) if beta <= 30°

The plank's own angle, `plank_saw_angle`, is the attribute saw_angle when the plank stores one, else beta of its +y
wide face at the centre. On an end-grain face (n_f along e_s) both projections vanish and beta is undefined; the
damage rules take beta = 0 there (the rings are crossed at the full angle).

wood.py: `saw_angle_of(n_face, e_rho, e_theta)`, `ring_face_angle(beta)`, `saw_figure(beta)`, `plank_saw_angle(plank)`

3.2 The ring surface and the grain lines on a face. A ring is the level set n(rho_c, s) = const. Its normal
(across the rings) is grad n, with the two partials from 2.2:

    dn/d rho_c = 1 / w                    dn/ds = − N_pith g'(s) / g(s)
    g_vec = e_rho + ( k_t − w N_pith g' / g ) e_s          (unit: g = g_vec / |g_vec|)

The taper tilts every ring surface by k_t (0.34° at the default); the slow drift of the ring width along the axis
accumulates over the N_pith rings inside and tilts it by w N_pith g'/g in the opposite sense, which at the default
drift (a_s = 0.03 over 3 m, 50 rings inside at the default) is about twice the taper. That is why real ring shells are never clean
cones. The grain line on a face is where the ring surface meets the face plane:

    t_line = unit(g x n_f)

along the length on a plain sawn face, along the stripes on a quarter sawn one. wood.py: `ring_normal(rho_c, s, theta, plank)`

3.3 The curve family: a plane parallel to the axis cutting the cones. Put the axis along x at distance d from the
face (d the pith's distance from the face, measured in the cross-section plane) and z across the face from the line
nearest the pith (the pith line). Ring number N (counted from the plank's centre as in 2.2) meets the line x = 0 at
the cone radius R_N = G⁻¹(N ring_w g(0) + G(rho_c0)), which is rho_c0 + N ring_w when the radial trend is off; on the
face rho = sqrt(d² + z²), so the ring is

    sqrt(d² + z²) + k_t x = R_N      <=>      z_N(x) = ± sqrt( (R_N − k_t x)² − d² )

a hyperbola for d > 0, two straight lines for d = 0, nothing where the ring does not reach the face. This one
equation is the family for all three figures; d decides which.

wood.py: `grain_line_family(x, cone_radius_N, face_distance, taper)` (the closed form), `face_grain_map(p, n_face, plank)`
(the level sets evaluated on the face: ring_number, ring_phase, latewood, ring_normal, grain_line, saw_angle, figure,
grain_dir, end_grain per point)

3.4 Plain sawn (flat): the cathedral figure. The wide face is tangent to the rings, d is the pith's distance from it
(0.18 m at the default) and the face shows the hyperbola branches: each ring's branch starts at its vertex on the
pith line, where R_N − k_t x = d, that is at

    x_vertex(N) = (R_N − d) / k_t

and opens away from it. The taper moves the vertices of successive rings along the pith line by w / k_t (0.67 m at
the defaults), so the branches nest into the pointed arches of the cathedral figure, apexes on the pith line and
pointing toward the top of the tree. The curvature of the upper branch, with U = R_N − k_t x:

    z' = −k_t U / z                       z'' = k_t² (1 − U² / z²) / z   < 0

is negative along the whole branch: the branch bends toward the pith line; the lower branch is its mirror and bends
toward it too, so the signed curvature relative to the pith line, kappa . sign(z), has one sign on both sides (the
test). FPL: "On the surface of plainsawn boards and rotary-cut veneer, the annual growth rings frequently form
elliptic and parabolic patterns that make striking figures".[2]

3.5 Quarter sawn: the stripes. The wide face is a radial plane, d = 0 (or a few millimetres), and the family
degenerates:

    z_N(x) = ± (R_N − k_t x)

straight stripes across the width, all tilted by the taper angle arctan(k_t), spaced along the width by the local
ring width w(rho_c, s) (ring_w at the centre), so by the perpendicular distance w cos(arctan k_t). "On quartersawn
surfaces, these rings form stripes".[2] Quarter sawn boards "Cups, surface-checks, and splits less in seasoning and
in use" and their "Raised grain caused by separation in annual rings does not become as pronounced".[2]

3.6 Rift: in between. 0 < d < W/2 by a few millimetres to a centimetre: the branches of 3.4 with a small d are
stripes that bend gently away from the pith line, their spacing w and their curvature k_t² d² / (small z)³ ... the
figure the trade calls rift: straight, uniform, little fleck.[14]

3.7 The bent pith. With kappa ≠ 0 the pith's distance from a plain sawn face varies along the board:
d(x) = d0 + x² / (2R) when the axis bends away from the face (the default), d0 − x² / (2R) toward it. The family
becomes z_N(x) = ± sqrt((R_N − k_t x)² − d(x)²): bending away, the inner rings close into loops around the centre
(the pith is nearest there) and the branches stay concave (z z'' = k_t² − d'² − d/R − z'² < 0); bending toward, the
lines are open and convex. Measured with wood.py on the default 2 m plank (27 Dec 2026: eight branches of four rings,
the signed curvature sampled every 2 cm of length away from the apex): the defaults (bend away 0.03, taper
0.006, drift 0.03) keep one sign on every branch (592 of 592 samples negative); the drift alone with a straight axis
(taper 0.006, a_s 0.03) gives the branches an inflection (336 negative against 362 positive), because the drift's
tilt of the ring shells (3.2) competes with the taper's; the pure cone family (624 of 624) and the pure bend family
(596 of 596) each keep one sign; the bend toward the face turns them (432 positive against 80). The cathedral's
one-sign law is the cone family's; a real board's figure wobbles with its years.

GN recipe: beta from two Dot Products, two Absolutes and an Arctan2; g_vec from the stored attributes plus the
drift scalars; t_line = Normalize(Cross Product(g, n_f)); the classes from two Math Compare nodes.

## 4. The attributes

4.1 Per plank, the inputs (object custom properties, or the modifier's inputs; the names are wood.py's `Plank`
fields and the defaults are the defaults there):

| attribute | type | unit | default | meaning |
|---|---|---|---|---|
| L, W, T | float | m | 2.0, 0.16, 0.04 | length along x, width along z, thickness along y |
| log_pith | vector | m | (0, 0.2, 0) | the pith axis at the plank's centre (s = 0), plank-local |
| log_axis | vector | unit | (1, 0, 0) | along the pith, +s toward the top of the tree |
| log_bend | float | 1/m | 0.03 | the pith axis's curvature (an arc; 0 straight) |
| log_bend_dir | vector | unit | (0, 1, 0) | the direction the axis bends toward |
| log_taper | float | m/m | 0.006 | cone radius lost per metre of s |
| ring_w | float | m | 0.004 | the ring width at the plank's centre |
| ring_phase0 | float | – | 0.0 | the ring phase at the plank's centre, [0, 1) |
| drift_a, drift_lambda, drift_phi | float | –, m, rad | 0.03, 3.0, 0.0 | the ring width's slow drift along the axis |
| drift_r | float | – | −0.15 | the ring width's trend with the cone radius (narrower toward the bark) |
| latewood_frac, latewood_tau | float | – | 0.25, 0.08 | the latewood's share of a ring; the transition's width in ring phase |
| saw_angle | float | rad | derived | beta of the wide face; None derives it (plank_saw_angle) |
| grain_tilt | float | rad | 0.03 | spiral grain: the fibres' angle in the ring's tangent plane |
| knot_list | (vector, float) list | m | () | each knot's centre (plank-local) and radius; its axis is the radial direction there |
| seed | int | – | 0 | fixes the fibre noise and the checks' angles |
| eps_t, eps_r | float | m/m | 0.08, 0.05 | tangential and radial shrinkage, green to oven dry |
| latewood_shrink | float | – | 1.5 | the latewood shrinks this many times the earlywood |
| drying | float | – | 1.0 | the moisture change the plank went through, as a fraction of FSP |
| A_ring, A_fibre, A_check, A_knot | float | m | 0.0004, 0.0002, 0.002, 0.001 | the four displacement amplitudes |
| fibre_scale | float | m | 0.002 | the fibre noise's feature size across the grain |
| check_width, check_length, check_floor, check_spacing | float | m, m, –, m | 0.0015, T, 0.25, 0.08 | a check's half-width at full ring angle, its reach from the end, the quarter sawn share, the width per check |
| split_width, split_length | float | m | 0.004, 4 T | a split's half-width at the end fully dried, its reach from the end |
| chip_depth | float | m | 0.002 | the blow's chip depth at unit energy in pure earlywood |
| nail_crush, nail_split_width, nail_split_angle, nail_split_length | float | m, m, rad, m | 0.0015, 0.002, 15°, 0.15 | the nail's crush depth at unit load, its split's half-width, the ring angle below which it splits (none from twice it), how far the split runs |
| rot_rate, rot_along, rot_Q10 | float | m/yr, –, – | 0.002, 5, 2 | the rot depth per year across the grain in pure earlywood, fully exposed, wet and warm; the front's speed ratio along the grain; the doubling per 10 °C |
| grey_years, erode_rate | float | yr, m/yr | 3.0, 0.00006 | years to the full grey; earlywood's weathering erosion at full exposure |
| up_local, weather_local | vector | unit | (0, 1, 0), (1, 0, 0) | the plank's up and the prevailing weather's direction in its frame |
| exposure_weights | (float, float, float) | – | (1.0, 0.6, 0.4) | end grain, up-facing, weather-facing |

Constants of the model (wood.py's module constants): END_GRAIN_ANGLE 20°, END_GRAIN_SOFT 10°, SAW_FLAT_MIN 60°,
SAW_QUARTER_MAX 30°, FSP 0.30, FIBRE_STRETCH 0.05.

4.2 Per point or face, derived and STORED as named attributes (wood.py: `attributes(p, n_faces, plank)`, the face
form `face_grain_map`):

| attribute | domain, type | unit | definition |
|---|---|---|---|
| ring_phase | point, float | – | phi = frac(n + ring_phase0), read at p − Delta (around the knots) |
| ring_radius | point, float | m | rho, the distance from the pith axis |
| ring_number | point, float | rings | n (unwrapped; the grain lines are its level sets) |
| ring_cone_radius | point, float | m | rho_c = rho + k_t s (the nail split's plane is rho_c = const) |
| grain_dir | point, vector | unit | the fibre direction: cos(grain_tilt) e_s + sin(grain_tilt) e_theta, deflected around every knot (5.4) |
| end_grain | face, int 0/1 | – | 1 if arccos(|n_f . grain_dir|) <= 20° (the two end faces of a plank) |
| earlywood | point, float | 0..1 | 1 − L(phi) |
| latewood | point, float | 0..1 | L(phi) |
| exposure | point, float | 0..1 | (4.3) |
| saw_angle | face, float | rad | beta of the face (3.1) |

The per-plank list is complete for the damage rules of section 6: every input of damage_split, damage_blow,
damage_nail, damage_rot, weathering_grey and weathering_erosion is either a section 4.1 attribute, a section 4.2
attribute, or the action itself (the blow's point and energy, the nail's point, face and load, the years, the
moisture content and the temperature). Nothing else is needed.

4.3 The exposure of a point, 0 to 1, for the weathering and the rot:

    gamma     = arccos(|n_f . grain_dir|)                                   (the angle between the face and the grain)
    end_soft  = S( (20° + 10° − gamma) / (2 . 10°) )                         (1 within 10°, 0.5 at 20°, 0 from 30°)
    d_end     = L/2 − |x|                                                   (the distance to the nearer end)
    e_end     = max(end_soft, exp(−d_end / T))                              (the ends take water first [7][5])
    exposure  = clip01( w_end e_end + w_up max(0, n_f . up_local) + w_side max(0, n_f . weather_local) )

wood.py: `end_grain(n_faces, grain_dirs)`, `end_grain_soft(n_faces, grain_dirs)`, `end_distance(p, plank)`,
`exposure(p, n_faces, plank)`

GN recipe: end_grain from Normal (face domain) and the stored grain_dir: Dot Product, Absolute, Math Arccos, Compare
Less Than 0.349; exposure from the same plus Math Exponent and three Multiplies; Store Named Attribute on point
(ring_phase, ring_radius, grain_dir, earlywood, latewood, exposure) and on face (end_grain, saw_angle), each with the
type above so a later Boolean or a shader reads it.

## 5. The surface displacement D(p)

Applied along the vertex normal, outward positive, in metres:

    D(p) = A_ring . L~(phi(p − Delta))  +  A_fibre . N_fibre(q(p))  −  A_check . C(p)  +  A_knot . sum_k B_k(p)

wood.py: `displacement(p, n_faces, plank)` (returns D and the four terms ring, fibre, check, knot; each term stays
inside its amplitude, which the test checks)

5.1 The ring term. The centred latewood profile of 2.3 read around the knots: the latewood stands proud of the
earlywood once a surface weathers ("raise the grain, cause differential swelling of earlywood and latewood
bands"[7]); zero mean, so it moves no volume. A_ring = 0.4 mm.

5.2 The fibre term: noise in grain-stretched coordinates. With (d, u) the in-plane coordinates of 1.1 and
sigma = fibre_scale (2 mm across the grain):

    q(p) = ( s / (FIBRE_STRETCH . sigma),  d / sigma,  u / sigma )          FIBRE_STRETCH = 0.05

the along-grain coordinate is shrunk 20 times, so a noise cell of one unit is 2 mm across the grain and 40 mm along
it: fibre streaks. N_fibre is a value noise in [−1, 1] (lattice cells of one unit, smoothstep interpolation, two
octaves of amplitudes 1 and 0.5 at frequencies 1 and 2, normalised by 1.5; the seed fixes the lattice). In GN it is
a Noise Texture (3D, detail 2) on q, remapped to [−1, 1]. A_fibre = 0.2 mm.

wood.py: `fibre_coords(p, plank)`, `value_noise(q, seed)`

5.3 The check term. K radial planes through the pith (the planes theta = theta_k), each a V-groove in the tangential
distance from the plane, open at the ends, weighted by the face:

    K       = max(1, round(W / check_spacing))                             (one per 8 cm of width)
    theta_k = the plank's angular span as seen from the pith (the corners' theta), split in K, jittered by the seed (±25 % of a share)
    d_k(p)  = rho . sin(theta − theta_k)                                     (the tangential distance from the radial plane, m)
    w_c     = check_width . ( check_floor + (1 − check_floor) . sin(beta_plank) )      (the half-width grows with the ring angle: full plain sawn, a quarter of it quarter sawn)
    d_end   = L/2 − |x|
    O(p)    = drying . exp( − d_end / lambda_c )        lambda_c = check_length (default T)
    m_face  = max( end_soft(n_f),  sin²(beta_face) )                        (end grain and plain sawn faces; a quarter sawn face shows none [7][9])
    G_k(p)  = max(0, 1 − |d_k| / w_c)                                        (the V profile)
    C(p)    = sum_k G_k(p) . O(p) . m_face

The groove's apparent half-width on a face of normal n_f is w_c / sqrt(1 − (n_f . e_theta(theta_k))²): the full
width on the end face and on a plain sawn face, wider on a face the plane crosses obliquely. The check opens where
the end dried first ("End checks ... because the rapid longitudinal movement of moisture causes the board end to dry
very quickly"[5]) and closes inward over a thickness; its line on the end face is radial ("checks develop in and
propagate radially into wood"[9]), its line on a plain sawn face runs along the grain, which is the surface check of
the same family. A_check = 2 mm deep.

wood.py: `check_angles(plank)`, `check_width_at(plank, beta)`, `check_field(p, n_faces, plank)`

5.4 Knots: a bulge and a grain deflection. Each knot k has a centre c_k, a radius r_k and the radial axis
k_hat = e_rho(c_k) (a branch grows out of the pith). With v = p − c_k, the in-plane offset d_vec = v − (v . k_hat) k_hat,
d = |d_vec|, d_hat = d_vec / d:

    bulge        B_k(p) = (1 − (d / r_k)²)²   for d < r_k,  0 otherwise        (a compact dome, C¹ at its edge; A_knot = 1 mm)
    fibre        v_0 = cos(grain_tilt) e_s + sin(grain_tilt) e_theta, then per knot, with d clamped to r_k inside it:
                   v <- v + (r_k / d)² ( v − 2 (v . d_hat) d_hat )            (a flow around a cylinder: the fibres part around the knot)
    grain_dir    = v / |v|
    ring shift   Delta(p) = sum_k (r_k² / (2 d_k)) d_hat_k  (d_k clamped to r_k): the ring field is read at p − Delta, the grain lines bulge around the knot

wood.py: `knot_axes(plank)`, `knot_bulge(p, plank)`, `grain_dir(p, plank)`, `knot_shift(p, plank)`

GN recipe: the four terms as above, one Set Position with the offset Normal . D; the knots as a loop over
knot_list (or one chain per knot); the checks as a chain per theta_k (K <= 4 at any plank width).

## 6. The damage, as a function of the mechanical action over the growth

6.1 The drying split. A split is a long check: it lies in a radial plane theta = theta_s (the default: the plane
through the plank's centre), runs along grain_dir, and its half-width [m] is

    w_s(p) = split_width . drying . ( eps(phi) / eps_t ) . exp( − d_end / lambda_s )        lambda_s = split_length (default 4 T)
    G_s(p) = max(0, 1 − | rho . sin(theta − theta_s) | / w_s(p))

open in proportion to the drying strain of the ring layer at phi (the latewood pulls harder, 2.4) and to the moisture
change, widest at the end and closing inward; a green plank (drying = 0) does not split. The test: w_s grows
monotone toward the end. wood.py: `damage_split(p, plank, theta_plane)` -> (half_width, groove)

6.2 The blow. A blow of normalised energy E at p_hit with a footprint radius r_hit chips the earlywood where the
rings meet the face steeply:

    m_ring = 1 − sin(beta_face)          (beta_face taken as 0 on end grain: full there and on a quarter sawn face, none on a plain sawn one)
    c(p)   = chip_depth . E . earlywood(p) . m_ring . exp( − |p − p_hit|² / r_hit² )

wood.py: `damage_blow(p, plank, p_hit, energy, radius, n_faces)`

6.3 The nail. A nail of diameter d_nail driven at p_nail into the face of normal n_face, under a normalised load F
(1 = the working load): the head crushes the earlywood beneath it and the shank splits along the rings when the ring
angle is small:

    crush(p) = nail_crush . F . (1 − L(phi)) . exp( − |p − p_nail|² / (1.5 d_nail)² )
    m        = S( (2 beta_0 − beta_plank) / beta_0 )           beta_0 = nail_split_angle (15°): full below 15°, none from 30°
    w_n      = nail_split_width . F . m
    boundary = rho_cn − phi_n . w(rho_cn, s_n)                  (the ring boundary just inside the nail, a tangential plane rho_c = const)
    G_n(p)   = max(0, 1 − |rho_c − boundary| / w_n) . clip01(1 − |s − s_n| / nail_split_length)

"crushes L low": the crush depth is proportional to the earlywood, none under pure latewood. "splits along the rings
when saw_angle is near 0": the split lies between ring layers and is full for a quarter sawn face, absent for a plain
sawn one ("Nailing on face more prone to splitting" of quarter sawn timber,[10] "Less prone to splitting when nailing"
of back sawn[10]). The end-grain loss of holding power (75 %, two thirds[4]) is a property of the joint, not of the
wood's face, and is left to the nail rule. wood.py: `damage_nail(p, plank, p_nail, n_face, load, d_nail)` ->
(crush, half_width, groove)

6.4 The rot. Over t years at moisture content MC (fraction) and temperature T_C (°C), the depth eroded [m]:

    m_mc(MC) = S( (MC − 0.20) / (FSP − 0.20) )            (none below 20 %, full from the fibre saturation point 30 % [6])
    f_T      = clip( rot_Q10 ^ ((T_C − 20) / 10), 0, 3 )   (doubles per 10 °C, referenced to 20 °C [2])
    v(n_f)   = 1 + (rot_along − 1) (n_f . grain_dir)²       (the front's speed ratio: end grain rots rot_along times faster)
    R(p, t)  = rot_rate . t . f_T . m_mc . earlywood(p) . exposure(p) . v(n_f)

"rot erodes at a rate proportional to earlywood * exposure * moisture and advances along the grain": the first four
factors are the proportionality, v the along-grain advance (the hyphae enter through the end grain and the checks
and run along the tracheids; the longitudinal diffusion is 10 to 15 times the transverse[5]). rot_along = 5 sits
between that ratio and 1; no measurement of the decay front's own anisotropy was found for this default, it is a
parameter.[unverified] wood.py: `damage_rot(p, plank, years, moisture, temp_C, n_faces)`

6.5 The weathering grey and the erosion:

    grey(p, t)    = exposure(p) . (1 − exp( − t / grey_years )) . (1 − 0.3 L(phi))        (0 = natural, 1 = full grey; the latewood ridges stay darker)
    erode(p, t)   = erode_rate . t . exposure(p) . (1 − 0.5 L(phi))                     (earlywood 0.06 mm/yr at full exposure, latewood half [11])

wood.py: `weathering_grey(p, plank, years, n_faces)`, `weathering_erosion(p, plank, years, n_faces)`

## 7. The volumes

7.1 The plank's volume with the mean displacement offset. The box V0 = L W T with the surface area
A_S = 2 (L W + L T + W T); with the displacement D sampled on the surface (per face f, area A_f, mean D_f):

    D_mean = sum_f D_f A_f / sum_f A_f
    V      = V0 + sum_f D_f A_f

the surface integral of the displacement, first order in D. For a uniform offset D the exact volume is
(L + 2D)(W + 2D)(T + 2D), so the error of the first-order form is 4 D² (L + W + T) + 8 D³, the edge and corner terms:
at D = 1 mm on the default plank 8.8e−6 m³ against V0 = 0.0128 m³, under a tenth of a percent. The centred ring term
and the zero-mean noise leave the volume; the checks take, the knots add.

7.2 The volume removed by a damage field. A cutter field c(p) in [0, 1] on cells of volume ΔV_i:

    V_removed = sum_i clip01(c_i) ΔV_i

and, from a damage that is an inward displacement D_dmg on the surface, its integral:

    V_removed = sum_f max(0, −D_f) A_f

wood.py: `volumes(length, width, thickness, displacement, areas, cutter_field, cell_volume)` -> V0, area, D_mean, V,
removed_by_displacement, removed_by_cutter, V_removed; `box_surface(length, width, thickness, n_per_face)` samples
the six faces for the surface integrals.

## 8. The node recipes in one table

| expression | nodes |
|---|---|
| dot products, norms, cross products, normalise | Vector Math (Dot Product, Length, Cross Product, Normalize) |
| atan2(u, d), arccos(x) | Math (Arctan2, Arccos) |
| sqrt(d² + u²) | Math (Multiply, Add, Square Root) or Vector Math Length on (d, u, 0) |
| g(s), g'(s) | Math (Sine, Cosine, Multiply, Add) |
| G(rho_c) | Math (Logarithm, base 2.718281828; or Add/Multiply when drift_r = 0) |
| frac | Math (Fraction) |
| S(x) | Map Range (smooth step) or Math (3x² − 2x³ after a clip) |
| exp | Math (Exponent) |
| clip01 | Math (Minimum, Maximum) or a Clamp |
| N_fibre(q) | Noise Texture (3D, detail 2, scale 1) on q, Map Range to [−1, 1] |
| the attributes | Store Named Attribute (point: ring_phase, ring_radius, grain_dir, earlywood, latewood, exposure; face: end_grain, saw_angle) |
| D(p) | Set Position (Offset = Normal . D) |

## 9. The reference implementation and the tests

wood.py, by section: 1 `log_frame`, `log_coords`, `log_coords_inverse`, `log_basis`, `cone_radius`; 2 `ring_drift`,
`ring_drift_derivative`, `ring_width_trend`, `ring_integral`, `ring_width`, `earlywood_width`, `latewood_width`,
`ring_number`, `rings_from_pith`, `ring_phase`, `latewood`, `latewood_mean`, `latewood_profile`, `earlywood`,
`drying_strain`; 3 `saw_angle_of`, `ring_face_angle`, `saw_figure`, `plank_saw_angle`, `ring_normal`,
`grain_line_family`, `face_grain_map`; 4 `end_grain`, `end_grain_soft`, `end_distance`, `exposure`, `attributes`; 5
`fibre_coords`, `value_noise`, `check_angles`, `check_width_at`, `check_field`, `knot_axes`, `knot_shift`, `grain_dir`,
`knot_bulge`, `displacement`; 6 `damage_split`, `damage_blow`, `damage_nail`, `damage_rot`, `weathering_grey`,
`weathering_erosion`; 7 `box_surface`, `volumes`. The parameters are the fields of `Plank` (4.1).

tests/smith/test_wood.py (PYTHONPATH=src .venv/bin/python -m pytest -x -q tests/smith/test_wood.py):

1. `test_log_coords_round_trip_straight_and_bent`: the forward and inverse maps agree to 1e-10 for a straight axis,
   the default arc and a vertical axis bent sideways; the basis is orthonormal and right handed.
2. `test_ring_field_phase_latewood_and_width`: dn/d rho = 1/ring_w along a radius; the phase at the centre is
   ring_phase0; L in [0, 1] with the mean f_lw − 3 tau/32 and the centred profile's mean 0; the ring width at the
   centre is ring_w under any drift, larger where g > 1, smaller toward the bark.
3. `test_flat_sawn_grain_lines_curve_one_way`: for the pure cone family the traced grain lines on the plain sawn wide
   face match the closed form z = ±sqrt((R_N − k x)² − d²) to 1e-9, their signed curvature relative to the pith line
   is one sign on both sides (every ring, both branches), and the discrete curvature agrees with the analytic
   k² (1 − U²/z²) / z to 5 %.
4. `test_flat_sawn_default_plank_lines_are_curves`: with the bend and the drift the lines still leave their chord by
   more than a millimetre.
5. `test_quarter_sawn_stripes_are_straight_and_a_ring_width_apart`: beta ≈ 0 and the figure 'quarter'; the stripes are
   straight to 1e-9 (2.5e−4 m with the drift) and spaced by the local ring width (to 1e-9 without drift, 15 % with),
   tilted by the taper.
6. `test_saw_angle_and_figure_classes`: 90° plain, 0 quarter, 45° rift; the classes at 90/60/45/30/0 degrees; the
   grain line's slope −k rho / z on the plain sawn face; the default plank is plain sawn, a pith in the face plane is
   quarter sawn, a stored saw_angle wins.
7. `test_end_grain_is_one_only_on_the_two_end_faces`: 1 on the two end faces of the box and nowhere else; 15° is end
   grain, 25° is not; the soft ramp is 1 at 10° and 0 at 30°.
8. `test_attributes_are_complete_and_bounded`: every attribute of 4.2 present and in range; the ends more exposed
   than the sky face; the knot bends the fibres around it and shifts the rings outward.
9. `test_displacement_stays_within_its_amplitudes`: each term inside its amplitude, the total inside the sum; a
   check's groove on the end face in its radial plane is nearly full depth and gone 2° off it; the quarter sawn check
   width is the floor; the dome (1 − (d/r)²)²; the fibre coordinates stretched 20 times; the noise seeded,
   translation invariant and within [−1, 1].
10. `test_split_width_grows_toward_the_end`: the split's width is widest at the end, monotone when the ring layer is
    left out; a green plank does not split; the groove lies in the radial plane and is 0 a few widths away.
11. `test_blow_nail_rot_and_weathering_follow_their_rules`: a blow chips the earlywood of a quarter sawn face and the
    end grain, a plain sawn face hardly; a nail crushes the earlywood and splits along the rings only when the ring
    angle is small; rot needs water and warmth, follows the earlywood and is faster on the end grain; the grey and the
    erosion rise with time and exposure.
12. `test_volumes_are_positive_and_consistent`: V > 0 and within a percent of V0 under the default displacement; the
    uniform offset's first-order volume is exact to the edge terms; the cutter integral of a 3.5 mm nail hole equals
    its volume; the empty call returns V0.

## 10. References

Every quotation in section 0 was checked against these texts on 27 Dec 2026. [1] to [7] are chapters of one book, the
1999 Wood Handbook (FPL–GTR–113), each a separate PDF on the Forest Products Laboratory's site.

[1] Forest Products Laboratory. 1999. Wood handbook: wood as an engineering material. Gen. Tech. Rep. FPL–GTR–113.
    Madison, WI: U.S. Department of Agriculture, Forest Service, Forest Products Laboratory. 463 p. Chapter 2,
    Structure of Wood (the pith, earlywood and latewood, Figure 2–1 labelling the pith F).
    https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch02.pdf
[2] Ibid., chapter 3, Physical Properties and Moisture Relations of Wood (W. Simpson, A. TenWolde): Plainsawn and
    Quartersawn 3–2, Decorative Features 3–2, Green Wood and Fiber Saturation Point 3–5, Shrinkage 3–7, Decay
    Resistance. https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch03.pdf
[3] Ibid., chapter 4, Mechanical Properties of Wood (D. W. Green, J. E. Winandy, D. E. Kretschmann): Knots 4–27, Slope
    of Grain 4–28, Annual Ring Orientation 4–30, Table 4–3 (metric), the regression equations of strength on specific
    gravity (tension perpendicular to grain 3,800 G^0.78 kPa green).
    https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch04.pdf
[4] Ibid., chapter 7, Fastenings (L. A. Soltis): Nails 7–2, the loss of withdrawal and lateral resistance when a nail
    is driven into the end grain, the edge and end distances. https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch07.pdf
[5] Ibid., chapter 12, Drying and Control of Moisture Content and Dimensional Changes (W. T. Simpson): Drying Mechanism
    12–6 (the diffusion ratios), Drying Defects 12–9 (surface and end checks), Table 12–5, the dimensional change
    coefficients. https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch12.pdf
[6] Ibid., chapter 13, Biodeterioration of Wood (T. L. Highley): Decay 13–3 (moisture and temperature), the end coating
    of logs. https://www.fpl.fs.usda.gov/documnts/fplgtr/fplgtr113/ch13.pdf
[7] Ibid., chapter 15, Finishing of Wood (R. S. Williams): Wood Properties 15–1 (swelling proportional to specific
    gravity), Table 15–1, characteristics of selected woods for painting (shrinkage, flat grain and vertical grain:
    southern pine 8 and 5), Weathering 15–6 (the 6 mm a century, the checks, the greying, lignin), the end grain as
    the most absorptive surface. https://www.woodweb.com/Resources/wood_eng_handbook/Ch15.pdf
[8] Larsen, D. R. 2016. Simple taper: taper equations for the field forester. In: Proceedings of the 20th Central
    Hardwood Forest Conference. Gen. Tech. Rep. NRS–P–167. Newtown Square, PA: U.S. Department of Agriculture, Forest
    Service, Northern Research Station: 265–279. Table 1, average taper rates by species in diameter per unit height
    (shortleaf pine −0.0132, loblolly pine −0.0142, white oak −0.0169).
    https://www.fs.usda.gov/nrs/pubs/gtr/gtr-nrs-p-167papers/27-larsen_2016-CHFC.pdf
[9] Leung, L. H.; Evans, P. D. 2020. Shelling of growth rings at softwood surfaces exposed to natural weathering.
    Coatings 10(9): 862. https://doi.org/10.3390/coatings10090862
[10] WoodSolutions (Forest and Wood Products Australia). Sawn timber: the advantages and disadvantages of quarter
    sawn, back sawn and radial sawn timber. https://www.woodsolutions.com.au/wood-species/wood-products/sawn-timber
    (read 27 Dec 2026).
[11] Feist, W. C. 1990. Outdoor wood weathering and protection. In: Rowell, R. M.; Barbour, R. J., eds. Archaeological
    wood: properties, chemistry, and preservation. Advances in Chemistry Series 225. Washington, DC: American Chemical
    Society: 263–298 (the erosion by density, the 3 and 6 mm a century, the 0.05 to 2.5 mm depth). The depth sentence
    is also in Feist, W. C.; Hon, D. N.-S. 1984. Chemistry of weathering and protection. Advances in Chemistry Series
    207: 401–451. https://www.fpl.fs.usda.gov/documnts/pdf1988/feist88b.pdf
[12] Williams, R. S.; Knaebe, M. T.; Sotos, P. G.; Feist, W. C. 2001. Erosion rates of wood during natural weathering.
    Part I: effects of grain angle and surface texture. Wood and Fiber Science 33(1): 31–42 (Table 4, years 8 to 16:
    Douglas-fir 77 and 44, southern pine 59.5 and 34 µm/year). Williams, R. S.; Knaebe, M. T.; Feist, W. C. 2001.
    Part II: earlywood and latewood erosion rates. Wood and Fiber Science 33(1): 43–49 (Table 3, years 0 to 10:
    ponderosa pine 42 and 35, western hemlock 58 and 39 µm/year).
    https://www.fpl.fs.usda.gov/documnts/pdf2001/willi01a.pdf and https://research.fs.usda.gov/download/treesearch/5984.pdf
[13] Imamura, F. B. T.; Chen, Y.; et al. 2025. Dimensional changes of cross-laminated timber basement walls under
    ambient humidity variation. BioResources 20(2): 4568–4589 (the end-grain sentence cites Shmulsky, R.; Jones, P. D.
    2019. Forest products and wood science: an introduction. Wiley). https://doi.org/10.15376/biores.20.2.4568-4589
[14] OscarOno Paris. Quarter sawn vs plain sawn oak flooring: what's the difference (the table of the ring angle to
    the face: plain sawn 0 to 30 degrees, rift sawn 30 to 60, quarter sawn 60 to 90).
    https://oscarono.fr/talks/plain-sawn-vs-quarter-sawn-oak-what-s-the-difference (read 27 Dec 2026).
[15] Grant, P.; Psaltis, S.; Shirmohammadi, M.; Turner, I. 2024. Image-based mesh generation for constructing a virtual
    representation of engineered wood product samples. European Journal of Wood and Wood Products 82: 1963–1980 (the
    ring-width sentence cites Ivković, M. et al. 2013). https://doi.org/10.1007/s00107-024-02132-9
[16] Domec, J.-C.; Gartner, B. L. 2002. How do water transport and water storage differ in coniferous earlywood and
    latewood? Journal of Experimental Botany 53(379): 2369–2379. https://doi.org/10.1093/jxb/erf100
