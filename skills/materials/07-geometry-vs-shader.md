# Geometry versus shader: what a claim can fix and what needs real displacement, boards, reveals and pegs

A material can change normals, colour and gloss. It cannot move a silhouette, cut a reveal or add a board. The v26
house had 7,298,848 evaluated faces on its long wall (7.27 M of them Subsurf-3 over flat timber) with ruler-straight
beams, windows of 16 flush cubes (96 faces) and doors of 8 (48), and a 31,248-face daub mesh (12 mm quads) that could
have carried the spalls but read 0.0 mm of displacement. The faces were spent where nothing moves.

## Rules

1. **The split, before any pass.** Fixable in a claim alone: the two-Bump chain and the micro band (lessons 01..03),
   the lime, sheen, roughness and contrast numbers (05), stone blocks, warped cracks, streak detail (06). Needs
   geometry: openings, timber silhouettes, daub displacement, shingle jitter (rules 3..6). Needs lighting: sun, world,
   exposure, samples (lesson 08). Fault: a geometry fault "fixed" with a shader and declared done, or the reverse.
2. **Face budget: a wall's evaluated faces stay under 900,000, and a timber member carries Subsurf level <= 1 unless
   it has a displacement.** Subsurf 3 after Bevel is a 64x multiplier over a coplanar box: 7.3 M faces that move no
   silhouette. Fault: the budget gone before any real relief exists. Gates `G_FACE_BUDGET` (`WALL_FACES_MAX` 900,000)
   and `G_SUBSURF` (`SUBSURF_MAX_COPLANAR` 1; COPLANAR_SUBSURF). Apply: timber Subsurf 1, or 0 with a 3-segment Bevel
   of 0.012 m; the wall drops from 7.3 M to about 450k.
3. **Openings are modelled and recessed: windows >= 350 faces, doors >= 250, the assembly set 0.08..0.14 m INTO the
   wall.** A shutter is 5..7 vertical boards with 3..5 mm V-gaps, two horizontal ledges, iron hinge straps and pegs
   protruding 15..25 mm at the mortises; a glazed opening recesses a dark leaded pane (rough 0.08) with an interior box
   behind, never an opaque brown plane. Fault: 16 cubes flush on the outer plane (a chocolate wafer bar) with no
   occlusion wedge. Gate `G_WINDOW_DETAIL` (`WINDOW_FACES_MIN` 350, `DOOR_FACES_MIN` 250, `REVEAL_RECESS_MIN_M` 0.08;
   OPENING_TOO_SIMPLE, FLUSH_OPENING).
4. **Material damage displaces the daub mesh: p5..p95 of the normal displacement >= 8 mm, from -8..-22 mm inside the
   spall masks and -5 mm within 15 mm of the frame; deep losses instance weave sticks (radius 6..9 mm) at coverage
   0.03..0.05.** Fault: a 12 mm mesh that could carry the spalls feeding only a Bump socket. Gate
   `G_DAUB_DISPLACEMENT` (`DAUB_DISPLACEMENT_MIN_MM` 8; NO_DISPLACEMENT). Apply: Set Position along the normal in the
   wall's node group or a Displace modifier driven by the loss masks.
5. **A beam edge bows, twists and carries adze facets: the RMS of the outer beam-edge vertices off their best-fit
   line is 2..6 mm**, from 3..7 mm of low-frequency bow (noise 0.6 per metre) plus 4..6 mm facets along the grain
   (`0.0045 sin(W x 14 + 2.5 x noise(p x 1.8, d 2)) + 0.006 x (noise(p x 0.9, d 3) - 0.5)` m, W along the member),
   the bevel width varying 4..18 mm along the beam. Fault: 0.0 mm, a Euclidean line over hundreds of pixels (medieval
   oak is hewn, not planed). Gate `G_TIMBER_SILHOUETTE` (`TIMBER_SILHOUETTE_RMS_MM` 2..6; TIMBER_RAZOR, TIMBER_WOBBLY).
6. **Shingles jitter: per-shingle pitch +-1.5..3.5 degrees about X, a 2..6 mm curl lift at the bottom edge, a +-15 mm
   tail-line stagger, so the eave line is not one flat ramp.** No gate yet (the next mesh probe); it is listed here so
   the pass is not declared complete without it.

## How to apply

- Before a pass, read the scene into the gates: `scene = {'objects': [{'name', 'role': 'wall' | 'window' | 'door' |
  'daub' | 'timber', 'faces', 'subsurf_level', 'has_displace', 'disp_p5_p95_mm', 'reveal_recess_m', 'silhouette_rms_mm'}],
  'walls': [...]}`; `sg.run_scene(scene, claim)` lists every geometric fault with its number. A scene probe that
  fills this dict from the evaluated depsgraph is the follow-up named in the index (faces per object, displacement
  percentiles, reveal depth, edge residuals).
- Order of a pass: faces and Subsurf first (they fund everything else), openings and reveals, displacement, silhouettes.

## Verify

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q -k "G_FACE_BUDGET or G_SUBSURF or G_WINDOW_DETAIL or G_DAUB_DISPLACEMENT or G_TIMBER_SILHOUETTE"

## Sources

- The consult on the v26 renders, fault 2 and section 3 (the shader / geometry / lighting split with the numbers).
- The v27 weathering pass (weather_v27, materials-lab line): Subsurf 3 -> 1, openings recessed 0.09 m.
