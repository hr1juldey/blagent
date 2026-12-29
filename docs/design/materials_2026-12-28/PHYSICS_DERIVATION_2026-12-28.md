# Exact physics for the surface-detail numbers (28 Dec 2026)

Owner: use exact physics; do not tune numbers when the tuning is not buying output quality.
This replaces the v27..v30 amplitude knob-turning with quantities computed from radiometry, surface
metrology and sampling. All numbers below are computed, not chosen.

## 1. What normal tilt the target luminance contrast needs (Lambert radiometry)

A Lambertian surface tilted by delta in the incidence plane changes radiance as
  dI / I = -tan(theta_i) * delta
where theta_i is the angle between the surface normal and the sun (theta_i = 70 deg here: sun 20 deg
off the wall plane, so tan = 2.75).

Converting a display-luma standard deviation to relative linear variation through the sRGB curve
(dL/ds at s = 0.78 is 1.64, L_lin = 0.57):

| display mean +- std   | rel. linear variation | tilt along sun at 70 deg | isotropic rms tilt (x sqrt 2) |
|-----------------------|----------------------|--------------------------|-------------------------------|
| 0.78 +- 0.050         | 0.144                | 3.0 deg                  | 4.2 deg                       |
| 0.78 +- 0.085         | 0.244                | 5.1 deg                  | 7.2 deg                       |
| 0.50 +- 0.050         | 0.216                | 4.5 deg                  | 6.4 deg                       |

So the whole consult band (std 0.05..0.085) is a normal-tilt rms of 4.2..7.2 deg (pitch-independent,
because it is derived from the sun angle and the tone curve, not from pixels).

## 2. What surface slope the material can physically have (metrology)

For a surface height sigma_h varying with wavelength lambda: slope_rms = 2*pi*sigma_h / lambda.

| feature (lime plaster)       | sigma_h | lambda | slope   | angle  |
|------------------------------|---------|--------|---------|--------|
| sand grain 0.3 mm            | 0.15 mm | 2 mm   | 0.47    | 27 deg |
| float pit / blow-hole        | 0.8 mm  | 12 mm  | 0.42    | 24 deg |
| trowel undulation            | 1.5 mm  | 40 mm  | 0.24    | 13.5 deg |
| lime lump                    | 0.3 mm  | 8 mm   | 0.24    | 13.5 deg |

All are above the 4.2..7.2 deg the contrast needs; physics says the contrast is NOT limited by how
rough lime plaster is. It is lost elsewhere (denoiser, sub-Nyquist octaves, albedo-only variation).

## 3. What the render can sample (Nyquist)

960 px over a 3.5 m QA view -> p = 3.65 mm/px, f_nyquist = 1/(2p) = 137 /m; the shortest wavelength
that survives is 2p = 7.3 mm (3 px = 11 mm). Sand grain (2 mm) and lime lumps (8 mm) are at or below
the cutoff and cannot shade this view; float pits (12 mm) and trowel (40 mm) can. The micro Bump's
useful band is therefore lambda >= 10 mm (<= 100 /m), not 45/m alone.

## 4. Exact height amplitude for the micro Bump

Wanted slope at lambda = 22 mm (45/m) of 4.2..7.2 deg = 0.073..0.126 rad:
  sigma_h = tan(slope) * lambda / (2*pi) = 0.26..0.44 mm.
With Blender noise Fac std ~0.11 and the 0.65/0.35 two-octave mix (std ~0.08 of the height range),
Bump Distance = sigma_h / 0.08 = 3.2..5.5 mm at Strength 1.0, or 2.5 mm as in v28 sits at the
bottom of the band (3.3 deg rms) - the v28 reading. The gate quantity is the MEASURED normal tilt
(AOV arccos(N_shaded . N_geom)) in degrees, compared with the radiometric band 4.2..7.2 deg, never
the display std at a particular resolution.

## 5. Lighting ratio without knobs

sun_intensity / world strength sets direct/ambient irradiance. For clear sky, low sun (13 deg
elevation): horizontal direct ~ 0.5..0.7 of extraterrestrial (~0.55 kW/m2), sky diffuse ~ 0.04..0.08
of global on a vertical wall lit at 20 deg incidence. The wall receives direct = sun * sin(20 deg)
= 0.34 sun, ambient from half the sky dome ~ 0.5 * bg. Direct/ambient ~ (0.34*sun)/(0.5*bg) = 0.68 *
sun/bg. For a physically lit golden hour wall (direct/ambient 4:1..8:1) with sun 0.70: bg must be
0.06..0.12; the scene reads 0.16 as both sun and sky competing. Exposure is then set by placing
18% grey at display 0.5 under the ambient sky, not by reading the render histogram.
