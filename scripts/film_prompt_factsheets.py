"""Appends the per-shot fact sheets (section E) to the master prompt doc. Run after film_prompt_tables.py."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DOC = os.path.join(ROOT, 'docs', 'design', 'MASTER_PROMPT_BLOCKOUT_2026-12-30.md')
E = []
E.append('')
E.append('### E. PER-SHOT FACT SHEETS (caption title, place, lens, frame, what the frame reads, what must exist, anchor candidates, known defects)')
E.append('')
E.append('Marks: [ok]=read ok by triage before this prompt; [w]=flagged; [new]=never read. None of these is a gate. Each sheet is the input of its loop.')
E.append('')
SHOTS = [
 (1, 'Munshi Ghat Wide Crane', 'ghat', 24, 'r-000', 'ok', 'The solved wide camera (object Munshi_Ghat_cam). Whole ghat: palace left, temple spire, steps, boats, river right. Foundation loop L1.', 'pavilion, facade_left/right, palace_left/right, towers, temple_shikhara, landing, flight, boats, water, bank_far', 'corners of the palace blocks, tower tops, pavilion finial, water line; reference used as the first SAM2 target'),
 (2, 'Step Macro', 'ghat', 85, 'r-004', 'w', 'Marigold on wet step with rain rings, x ~0.38, low, tilted down. Our lens looked at water; the step tread must be the surface under the camera.', 'prop_marigold on a step tread at the raycast hit point; glisten material on the step', 'flower mask centroid vs projected prop centre; tread edge line vs step edge'),
 (3, 'Ghat Landing', 'ghat', 50, 'r-005', 'ok', 'Wide landing: architecture left and centre, steps lower left, river and boats right, one standing figure.', 'all ghat architecture, figure stand-in, boats', 'pavilion corner, palace corner, boat ends, figure height 1.65 m'),
 (4, 'Boat Prow', 'ghat', 35, 'r-006', 'ok', 'Low wide over a dark wooden boat hull with the arched ghat facade behind.', 'boat hull family (not a box), arcade facade behind', 'hull gunwale ends, arch spring points, facade cornice'),
 (5, 'Park Promenade Rail', 'park', 28, 'r-001', 'ok', 'Promenade rail: railing receding left, river and distant bridge beyond, trees and lamps right.', 'balustrade run with KIT_array, lamps, trees, bridge', 'rail post positions, lamp head, bridge deck centre'),
 (6, 'Puddle Mirror', 'park', 50, 'r-007', 'w', 'Close low view over wet paving, rain rings, reflected railing bars. Needs a wet paving material with roughness variation and a low diagonal view along the fence.', 'wet material; railing reflection is a material effect not geometry', 'fence bar verticals in frame; paving horizon'),
 (7, 'Archway Framing', 'ghat', 50, 'r-008', 'ok', 'Framed through a stone arch: partial arch at left edge, pier x 0.15..0.38, main opening x 0.40..0.95, lip y 0.32..0.38, river, steps, boats, buildings beyond.', 'pavilion arch wall (multifoil cusps), outside view', 'arch spring points at z 2.2, opening edges x, pier edges, boats, far bank line'),
 (8, 'Colonnade Tilt', 'park', 24, 'r-011', 'ok', 'Tilted low angle up through tall pale columns, roof beam, green trees; roll is visible in the reference (this shot fits roll as a sixth unknown).', 'colonnade columns real profile (base, shaft, capital), ceiling beam, trees', 'column bases and capitals, ceiling edge'),
 (9, 'Silhouette Check', 'ghat', 85, 'r-012', 'w', 'Woman from behind at centre-left against steps/architecture left and misty river right; medium close at 85 mm.', 'figure stand-in (1.65 m) with shawl outline; steps behind', 'figure head/feet rows, steps edge, water edge'),
 (10, 'Stair Transition', 'ghat', 35, 'r-013', 'ok', 'Wide stormy view: steps and temple buildings left, open teal river right; high vantage, tilted down.', 'ghat wide from height; water, sky', 'pavilion, palace edge, water line'),
 (11, 'Teal Promenade', 'park', 28, 'r-014', 'ok', 'Promenade: rail and river left, lamp centre-left, trees right, distant bridge at left horizon.', 'balustrade, lamp, trees, bridge', 'rail, lamp head, bridge'),
 (12, 'Lamp Halo', 'park', 135, 'r-015', 'ok', 'Glowing ornate lamp head centre, dark wet foliage around; low, tilted up.', 'lantern family with ornate head and emission globe, foliage clumps near', 'lamp head centre and size at 3 m, foliage bbox'),
 (13, 'Descending Steps', 'ghat', 50, 'r-016', 'ok', 'Broad wet ghat steps descending diagonally to water lower right, upper terrace top right, two small figures mid-steps.', 'step family with rise 0.30 tread 0.45, figures', 'step edge lines at two rows, water wedge, figures heights'),
 (14, 'Hand on Rail', 'park', 85, 'r-017', 'w', 'Hand and forearm on a wet dark rail, sleeve at right; blurred river and trees beyond.', 'hand/forearm stand-in on the rail; railing model', 'rail top line, hand bbox'),
 (15, 'Balcony Look', 'ghat', 35, 'r-018', 'w', 'From inside a dark stone balcony through a shuttered window: river and pavilion beyond, frame and jamb at edges.', 'window wall with opening and shutters, interior dark; pavilion beyond', 'opening edges, pavilion arch centre'),
 (16, 'Distant Bridge', 'park', 135, 'r-019', 'ok', 'Telephoto of the bridge across the river, pylons and deck, reflections.', 'bridge deck and pylons proper truss/beam detail, cables', 'pylon centres, deck line'),
 (17, 'Oar Dip', 'ghat', 50, 'r-020', 'ok', 'Hull on right third, oar dipping diagonally into rippling water, splash.', 'boat hull, oar tube, water material', 'hull gunwale, oar blade tip position'),
 (18, 'Lone Bench', 'park', 28, 'r-021', 'w', 'Lone bench x 0.23 left, balustrade and water left, path receding right, trees right, walker x 0.84.', 'bench family with slats, walker figure, balustrade', 'bench seat corners, rail line, tree canopy top'),
 (19, 'Pre-Diya Amber', 'ghat', 50, 'r-022', 'w', 'Brass bowl on wet stone ledge centre-left, blurred river and boats upper left, steps rising right.', 'brass bowl lathe, ledge slab with lip', 'bowl centre, ledge edge line, boat bbox'),
 (20, 'Amber Diya', 'ghat', 85, 'r-002', 'ok', 'Two-flame brass diya on wet carved ledge centre, river and boats left, steps right.', 'diya lathe (foot, bowl, rim), flame emission, carved frieze on the riser', 'flame tip row, bowl centre, riser edge'),
 (21, 'Warm Steps', 'ghat', 35, 'r-024', 'w', 'Warm-lit wet steps with umbrella figures; shopfronts left, river and boats right; slightly down.', 'shopfront lit windows, figures with umbrellas, lamps', 'lit window bbox, figure heights, boat'),
 (22, 'Amber Reflection', 'park', 35, 'r-025', 'ok', 'Reflected warm light on water beside the promenade edge.', 'water material; lamp reflection is a material effect', 'reflection band on water'),
 (23, 'Floating Diya', 'ghat', 50, 'r-026', 'w', 'Floating lit diya foreground x 0.62 over dark water, dark moored boat behind; low water level, slightly down.', 'floating diya with flame emission, boat hull', 'diya centre, waterline, hull gunwale'),
 (24, 'Backlit Rain', 'park', 85, 'r-027', 'w', 'Classical stone arch left two thirds, warm backlight flare right, rain streaks; low, tilted up. Park has no such arch asset.', 'park arch asset (new family; the Prinsep colonnade in the caption)', 'arch curve, pier edge'),
 (25, 'Park Seated View', 'park', 50, 'r-003', 'ok', 'The solved park camera (Millennium_Park_cam). Park overview: benches, lamps, railing, water, bridge.', 'whole park', 'bench, lamps, rail, bridge'),
 (26, 'Palace Look Up', 'ghat', 24, 'r-029', 'w', 'Night palace above broad steps: palace mass left with towers, open sky upper right, wet steps lower half, lamps glowing.', 'palace facade detail (bays, balconies, chhatris), wet steps, lamps emission', 'tower tops, facade corners, skyline profile against sky'),
 (27, 'Archway Dripping', 'ghat', 135, 'r-030', 'ok', 'Close on a cusped arch lip at y 0.32..0.38, opening x 0.14..0.82 continuing to the bottom; amber stone lit behind, blue night void inside.', 'pavilion arch cusps (135 mm crops cusps large), amber lamp light inside', 'cusp points, opening edges, lip row'),
 (28, 'Indigo Dusk', 'park', 28, 'r-031', 'w', 'Glowing lamp at x 0.50, indigo river and bridge left, promenade receding right with warm lights.', 'lamp emission, bridge, promenade', 'lamp centre, bridge, vanishing point x'),
 (29, 'Ghat Approach', 'ghat', 35, 'r-032', 'ok', 'Twilight ghat steps, buildings, river, boat.', 'ghat wide', 'corner anchors'),
 (30, 'Bridge Shimmer', 'park', 28, 'r-033', 'ok', 'Lit bridge centred, warm shimmers on water, railing bottom right foreground, trees right edge.', 'bridge with deck lights (emissive points), railing at the right', 'pylon centres, deck row, railing line'),
 (31, 'Emptying Ghat', 'ghat', 35, 'r-034', 'w', 'High vantage down: broad empty steps left, river and boat right x 0.72 figure with umbrella, lit stone niche.', 'steps, niche lamp, figure', 'step edges, figure, niche lamp'),
 (32, 'Water Reflection', 'ghat', 85, 'r-035', 'ok', 'Dark rippling water with a vertical gold reflection, narrow ghat edge at top.', 'water material; reflection is a material effect', 'water top edge row, reflection band x'),
 (33, 'Horizon Hold', 'park', 24, 'r-036', 'ok', 'Night: river left, railing diagonal bottom-left to right-centre, promenade with lamp row vanishing right-centre, dark sky.', 'promenade night lights, railing, bridge lights far', 'railing line, nearest lamp, vanishing point'),
 (34, 'Fade to Black', 'park', 24, 'r-037', 'ok', 'Near black frame, faint distant lights. Hold only; no framing target (gate G1..G5 declared not applicable, recorded).', 'nothing new', 'none'),
]
for kf, title, place, lens, frame, mark, read, must, anchors in SHOTS:
    E.append('#### KF%02d %s [%s]  place %s | lens %d mm | frame %s' % (kf, title, mark, place, lens, frame))
    E.append('- Reads: ' + read)
    E.append('- Must exist in the shot: ' + must)
    E.append('- Anchor candidates: ' + anchors)
    E.append('')
s = open(DOC).read()
if '### E. PER-SHOT FACT SHEETS' in s:
    s = s.split('### E. PER-SHOT FACT SHEETS')[0] + '\n'.join(E).lstrip('\n') + '\n'
else:
    s = s.rstrip('\n') + '\n' + '\n'.join(E) + '\n'
open(DOC, 'w').write(s)
print('FACTSHEETS_DONE chars', len(s), 'approx tokens', len(s) // 4)
