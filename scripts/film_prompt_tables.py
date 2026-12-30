"""Appends generated appendix tables to docs/design/MASTER_PROMPT_BLOCKOUT_2026-12-30.md
(camera table per KF, scene inventory with bboxes, per-shot mask-class checklist, reference measurements).
Run: .venv/bin/python scripts/film_prompt_tables.py"""
import bpy, os, json, math, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BLEND = os.path.join(ROOT, 'out', 'film', 'hitch_film.blend')
DOC = os.path.join(ROOT, 'docs', 'design', 'MASTER_PROMPT_BLOCKOUT_2026-12-30.md')
MARK = '<!-- GENERATED-TABLES -->'
MASKS = os.path.join(ROOT, 'out', 'film', 'masks')
GHAT = ['sky', 'far_bank', 'water', 'steps_landing', 'retaining_wall', 'facade_left', 'facade_right', 'towers', 'pavilion',
        'temple_spire', 'boats', 'foliage', 'lamps', 'figures', 'near_occluder']
PARK = ['sky', 'water', 'promenade_paving', 'balustrade_railing', 'lamps', 'bench', 'trees', 'palms', 'colonnade_columns',
        'bridge_deck', 'pylons', 'far_bank', 'launches', 'jetty', 'figures']
CAP = {1: 24, 2: 85, 3: 50, 4: 35, 5: 28, 6: 50, 7: 50, 8: 24, 9: 85, 10: 35, 11: 24, 12: 135, 13: 50, 14: 85, 15: 35, 16: 135, 17: 50,
       18: 28, 19: 50, 20: 85, 21: 35, 22: 35, 23: 50, 24: 85, 25: 50, 26: 24, 27: 135, 28: 28, 29: 35, 30: 28, 31: 35, 32: 85, 33: 24, 34: 24}
FRAME = {1: 'r-000', 2: 'r-004', 3: 'r-005', 4: 'r-006', 5: 'r-001', 6: 'r-007', 7: 'r-008', 8: 'r-011', 9: 'r-012', 10: 'r-013', 11: 'r-014',
         12: 'r-015', 13: 'r-016', 14: 'r-017', 15: 'r-018', 16: 'r-019', 17: 'r-020', 18: 'r-021', 19: 'r-022', 20: 'r-002', 21: 'r-024',
         22: 'r-025', 23: 'r-026', 24: 'r-027', 25: 'r-003', 26: 'r-029', 27: 'r-030', 28: 'r-031', 29: 'r-032', 30: 'r-033', 31: 'r-034',
         32: 'r-035', 33: 'r-036', 34: 'r-037'}

bpy.ops.wm.open_mainfile(filepath=BLEND)
L = ['', MARK, '', '### A. CAMERA TABLE (state at generation time)', '',
     'KF | camera object | scene | lens caption | lens in blend | pos (x,y,z) | yaw deg | pitch deg | horizon row | frame', '---|---|---|---|---|---|---|---|---|---']
for s in bpy.data.scenes:
    if s.name.startswith('KF'): continue          # the 34 per-keyframe scenes repeat the shared place collections; list the 3 base scenes only
    for o in s.objects:
        if o.type != 'CAMERA': continue
        m = re.match(r'KF-?(\d+)', o.name)
        if not m: continue
        k = int(m.group(1))
        rx, ry, rz = o.rotation_euler
        pitch = math.degrees(rx) - 90
        yaw = math.degrees(rz) % 360
        fpx = o.data.lens / 36 * 1344
        row = 0.5 - math.tan(math.radians(pitch)) * fpx / 756
        L.append('KF%02d | %s | %s | %s | %.0f | (%.2f, %.2f, %.2f) | %.1f | %.1f | %.3f | %s' % (
            k, o.name, s.name, CAP.get(k, '?'), o.data.lens, o.location.x, o.location.y, o.location.z, yaw, pitch, row, FRAME.get(k, '?')))
L += ['', '### B. SCENE INVENTORY (name, vertices, world bbox x/y/z ranges)', '', 'object | verts | x | y | z', '---|---|---|---|---']
for s in bpy.data.scenes:
    if s.name == 'MASTER' or s.name.startswith('KF'): continue   # inventory lists the two place scenes only (the 34 per-KF scenes repeat them)
    L.append('**scene %s** (%d objects)' % (s.name, len(s.objects)))
    with bpy.context.temp_override(scene=s):
        dg = bpy.context.evaluated_depsgraph_get()
        for o in sorted(s.objects, key=lambda x: x.name):
            if o.type != 'MESH': continue
            try:
                ev = o.evaluated_get(dg); me = ev.to_mesh()
                vs = [ev.matrix_world @ v.co for v in me.vertices]
                ev.to_mesh_clear()
            except Exception:
                continue
            if not vs: continue
            L.append('%s | %d | %.1f..%.1f | %.1f..%.1f | %.1f..%.1f' % (o.name, len(vs), min(v.x for v in vs), max(v.x for v in vs),
                                                                          min(v.y for v in vs), max(v.y for v in vs), min(v.z for v in vs), max(v.z for v in vs)))
L += ['', '### C. MASK CLASS CHECK-LIST PER SHOT ([x] = class mask in out/film/masks/<KF>_masks.json)', '']
import glob as _glob
def _done(k):
    p = MASKS + '/KF-%02d_masks.json' % k
    try:
        return set(json.load(open(p)).get('classes', {}).keys())
    except Exception:
        return set()
for k in range(1, 35):
    classes = PARK if k in (5, 6, 8, 11, 12, 14, 16, 18, 22, 24, 25, 28, 30, 33, 34) else GHAT
    have = _done(k)
    L.append('KF%02d (%s, %s): %s' % (k, CAP[k], FRAME[k], ', '.join('%s[%s]' % (c, 'x' if c in have else ' ') for c in classes)))
L += ['', '### D. REFERENCE MEASUREMENTS ON FILE (numbers from the work logs; APPEND ONLY)', '']
L += ['- Frame size 1344x756; sensor 36 mm horizontal; f_px = lens * 37.3333.',
      '- Half field horizontal by lens: 24 deg 36.87 | 28 32.74 | 35 27.22 | 50 19.80 | 85 12.06 | 135 7.63.',
      '- Half field vertical: 24 22.90 | 28 19.88 | 35 16.13 | 50 11.45 | 85 6.79 | 135 4.29.',
      '- Ghat scene bboxes (Munshi_Ghat): landing x -30..30 y 1..15 top z -1; retaining wall x -36..36 y 13..14 z 2..5; palace_left x -39..-13 y 14..26 z 0..16; tower_left x -17..-12 z 20; palace_right x 4..28 y 16..28 z 0..14; tower_right x 25..30 z 21; pavilion x -6.5..2.5 y -3.5..5.5 walls z 1.0..4.2, arch cutter clear ~2.0 m high at 2.42 wide, wall arch centres local x -2.9, 0, 2.9; water surface near the landing edge z -2.4; boats: boat_0 x -5.5..1.5 y -11.5..-9.5 z -2..-1.1, boat_1 12.5..19.5 y -10.3..-8.7, boat_2 26.6..33.4 y -9.3..-6.7, skiff_0 4..8 y -13.2..-12.8, skiff_2 -9.8..-6.2 y -16.2..-13.8; stall_tarp_0 -19.3..-16.7 y 1..3, stall 1 6.7..9.3 y 4.5..6.5, stall 2 20.7..23.3 y 0.5..2.5; shed posts -15.3 and -12.7 y 5..7.',
      '- Park scene bboxes (Millennium_Park): pavers x -9.8..8.2 y -5..1 z -0.2..0; picket fence y -4.4 x -9.7..9.7 z 0..0.9; benches y 0.1..0.6 x -8.3..-6.7, -5.8..-4.2, -3.3..-1.7, 1.7..3.3; white benches y 0.6..1.2; lanterns x -9, -3, 3, 9 y -0.3 z 3.5..4.0 on posts z 0..3.5; colonnade x 3..9 y -10..-5, columns (4, -5.5), (8, -5.5), (4, -9.5), (8, -9.5) z 0..5.5, ceiling z 5.5..5.8, back wall y -10.4..-10 z 0..6.2; trees x -10, -2, 10 canopy z 3.5..7.5; palms x -8, 18, 22, 26 z 0..5.6; bridge deck x -157..-143 y -10..330 z 9..11; pylons y 57..63 and 297..303 z 0..60; park_water z -1.4; highrise x 37..47 y -45..-35 z 40; launches x 16..33 y 9..13.',
      '- Reference frame reads (mask-free VLM triage only; not gate evidence): KF-07 arch opening x 0.40..0.95, lip y 0.32..0.38; KF-27 lip 0.32..0.38 opening 0.14..0.82; KF-26 sky bands 0 0 .13 .15 .15 .23 .31 .50; KF-20 diya centre x 0.44..0.56 y 0.42..0.63; KF-13 steps descending to water lower-right; KF-17 hull right third, water left; KF-18 bench x 0.23, water/railing left, trees right; KF-30 bridge centred, railing bottom-right; KF-33 river left, railing diagonal bottom-left to right-centre, lamp row vanishing x 0.68.',
      '- Reference blend measurements (bar): 23459 objects, 5979 meshes, 103 materials, 211 lights (177 point + 34 sun), 3918 GN modifiers',
      '  (KIT_array, KIT_scatter), 17704 instances, 15915016 verts, 8423570 tris, 34 cameras KF01..KF33, one scene per keyframe.',
      '- Our rejected file: 254 objects, 218 meshes, 0 materials, 2 lights, 10 GN modifiers, 285 instances, ~3.9k evaluated verts.']
body = '\n'.join(L) + '\n'
END = '<!-- END-GENERATED-TABLES -->'
s = open(DOC).read()
if MARK in s and END in s:                        # replace ONLY the generated block; hand-written appendices survive
    head, rest = s.split(MARK, 1); _gen, tail = rest.split(END, 1)
    s = head.rstrip('\n') + '\n\n' + body + END + tail   # body itself starts with the MARK line
elif MARK in s:
    s = s.split(MARK)[0] + body
else:
    s = s + body
open(DOC, 'w').write(s)
print('PROMPT_DOC chars', len(s), 'approx tokens', len(s) // 4)
