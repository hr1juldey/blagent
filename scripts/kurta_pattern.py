"""kurta_pattern.py: draft a ladies' kurti from its published sewing-pattern formulas and turn the pieces into QUAD meshes.

Source (fetched 21 Dec 2026): R.S. Balakumar, "Ladies Kurti Drafting and Cutting Technique", textilelearner.net?p=972
(Hindustan University). Measurements (inches): full length 30, natural waist length 16.5, shoulder width 14, bust 36,
waist 30, hip 38, sleeve length 23, sleeve girth 11. Pattern parts: front cut 1 on fold, back cut 1 on fold, sleeve cut 2.
Draft points follow the article (1-2 full length + 1 1/4; 1-3 arm depth 1/6 bust + 1; 6-1 half shoulder + 1/2; 8-3 1/4 bust
+ 1; shoulder slope 3/4; back neck drop 1 1/2; sleeve cap 1/8 bust - 3/4). The pieces are filled with a structured quad
grid that follows the outline (rows along the length, columns from the fold to the side seam), so the mesh is the pattern.

Output (OUT dir): front_full.obj (mirrored about the center front, x = 0 is the fold), back_full.obj, sleeve.obj (one),
pattern_sheet.png (the pieces drawn with their quad grids and the point numbers), kurta_pieces.json (outlines in metres).
Pattern space: x across the piece (inches -> metres), y down from the neck line. 1 inch = 0.0254 m.
  uv run --no-project --with pillow --with numpy python kurta_pattern.py OUTDIR [--cell 0.02]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

IN = 0.0254
FL, NW, SW, BUST, WAIST, HIP, SL, GIRTH = 30.0, 16.5, 14.0, 36.0, 30.0, 38.0, 23.0, 11.0


def bez(p0, p1, p2, p3, n=16):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def half_outline(back=False):
    """Half of the body piece (cut on the fold at x = 0). Returns a closed polygon in inches, y down."""
    L = FL + 1.25            # 1-2
    arm = BUST / 6 + 1       # 1-3 arm depth
    waist_y = NW + 0.5       # 1-4
    neck_w = BUST / 12 + 0.5           # 10-1 neck width
    neck_d = 1.5 if back else 7.0      # 23-1 back neck drop / front neck depth (kurti)
    sh_x = SW / 2 + 0.5      # 6-1
    sh_y = 0.75              # 9-6 shoulder slope
    chest_x = BUST / 4 + 1   # 8-3
    waist_x = chest_x - 1.5 + 0.75     # 8-13 1 1/2 in, 15-13 3/4 waist shape
    hem_x = BUST / 4 + 2.5   # 16-2 with ease (a slight A-line)
    pts = []
    # front/back neck: from the neck point on the shoulder line (neck_w, 0) down to the center (0, neck_d)
    neck = bez((0.0, neck_d), (neck_w * 0.55, neck_d), (neck_w, neck_d * 0.55), (neck_w, 0.0), 20)
    pts += [tuple(p) for p in neck[::-1]]
    # the fold (center front) down to the hem
    pts += [(0.0, L)]
    # hem to the side (the hem rises 3/4 at the side), then the side seam up to the chest point
    pts += [(hem_x, L - 0.75)]
    seam = bez((chest_x, arm), (waist_x + 0.3, waist_y - 2.0), (hem_x - 0.6, L - 6.0), (hem_x, L - 0.75), 28)
    pts += [tuple(p) for p in seam[::-1][1:]]
    # armhole up to the shoulder tip: concave through the 1/2 inch inward point
    armhole = bez((sh_x, sh_y), (sh_x - 0.5, arm * 0.45), (chest_x - 1.2, arm - 0.8), (chest_x, arm), 24)
    pts += [tuple(p) for p in armhole[::-1][1:-1]]
    return np.array(pts), {"L": L, "arm": arm, "waist_y": waist_y, "neck_w": neck_w, "neck_d": neck_d, "chest_x": chest_x, "hem_x": hem_x, "sh_x": sh_x}


def sleeve_outline():
    """One sleeve: cap height 1/8 bust - 3/4, biceps = girth + 3 ease, opening = girth - 2, length + 1 hem."""
    cap = BUST / 8 - 0.75
    top_half = (GIRTH + 3) / 2
    bot_half = (GIRTH - 2) / 2
    L = SL + 1
    pts = []
    # underarm-seam to underarm-seam along the cap, right to left
    for t in np.linspace(0, 1, 30):
        x = top_half * math.cos(math.pi * t)
        y = -cap * math.sin(math.pi * t) ** 0.8
        pts.append((x, y))
    pts += [(-bot_half, L), (bot_half, L)]
    return np.array(pts), {"cap": cap, "top_half": top_half, "bot_half": bot_half, "L": L}


def grid_fill(outline, cell_in, fold_at_x0=True):
    """Structured quads inside a half outline: rows along y, columns from the fold (x = 0) to the outline's right edge."""
    ys = np.arange(outline[:, 1].min(), outline[:, 1].max() + 1e-9, cell_in)
    # right boundary x(y) and left boundary x(y) from the polygon
    xs_r, xs_l = [], []
    n = len(outline)
    for y in ys:
        hits = []
        for i in range(n):
            (x0, y0), (x1, y1) = outline[i], outline[(i + 1) % n]
            if (y0 - y) * (y1 - y) <= 0 and abs(y1 - y0) > 1e-12:
                hits.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
        if not hits:
            hits = [outline[:, 0].min(), outline[:, 0].max()]
        xs_l.append(min(hits))
        xs_r.append(max(hits))
    xs_l, xs_r = np.array(xs_l), np.array(xs_r)
    # the left edge comes from the polygon itself: the fold below the neck, the neck curve above it
    rows = []
    for y, xl, xr in zip(ys, xs_l, xs_r):
        cols = max(2, int(round((xr - xl) / cell_in)))
        rows.append([(xl + (xr - xl) * i / cols, y) for i in range(cols + 1)])
    # same column count per row: pad by resampling each row to the max count
    ncols = max(len(r) for r in rows)
    verts, faces = [], []
    for y, xl, xr in zip(ys, xs_l, xs_r):
        for i in range(ncols):
            verts.append((xl + (xr - xl) * i / (ncols - 1), y))
    for j in range(len(ys) - 1):
        for i in range(ncols - 1):
            a = j * ncols + i
            faces.append((a, a + 1, a + ncols + 1, a + ncols))
    return np.array(verts), faces


def mirror_full(verts, faces):
    """Mirror a half mesh (x >= 0) about x = 0 into a full piece welded on the fold."""
    right = verts
    left = right.copy()
    left[:, 0] *= -1
    n = len(right)
    # vertices on the fold are shared
    on_fold = np.abs(right[:, 0]) < 1e-9
    index = {}
    full = []
    for i in range(n):
        index[("R", i)] = len(full)
        full.append(right[i])
    for i in range(n):
        if on_fold[i]:
            index[("L", i)] = index[("R", i)]
        else:
            index[("L", i)] = len(full)
            full.append(left[i])
    ncols = max(f[3] for f in faces) + 1  # not used; faces are index-based
    all_faces = []
    for f in faces:
        all_faces.append(tuple(index[("R", i)] for i in f))
        all_faces.append(tuple(index[("L", i)] for i in reversed(f)))
    return np.array(full), all_faces


def write_obj(path, verts_m, faces):
    with open(path, "w") as f:
        f.write("# kurti pattern piece (metres, pattern space: x across, y down from the neck line)\n")
        for v in verts_m:
            f.write("v %.5f %.5f 0\n" % (v[0], v[1]))
        for fc in faces:
            f.write("f %s\n" % " ".join(str(i + 1) for i in fc))


def main():
    out = sys.argv[1]
    cell_in = float(sys.argv[sys.argv.index("--cell") + 1]) / IN if "--cell" in sys.argv else 0.8
    os.makedirs(out, exist_ok=True)
    pieces = {}
    for name, back in (("front", False), ("back", True)):
        outline, info = half_outline(back)
        hv, hf = grid_fill(outline, cell_in)
        fv, ff = mirror_full(hv, hf)
        write_obj(os.path.join(out, name + "_full.obj"), fv * IN, ff)
        pieces[name] = {"outline_half_in": outline.tolist(), "info_in": info, "verts": int(len(fv)), "faces": int(len(ff))}
    s_outline, s_info = sleeve_outline()
    sv, sf = grid_fill(s_outline, cell_in, fold_at_x0=False)
    write_obj(os.path.join(out, "sleeve.obj"), sv * IN, sf)
    pieces["sleeve"] = {"outline_in": s_outline.tolist(), "info_in": s_info, "verts": int(len(sv)), "faces": int(len(sf))}
    json.dump(pieces, open(os.path.join(out, "kurta_pieces.json"), "w"), indent=1)
    # the sheet
    img = Image.new("RGB", (2400, 1500), (250, 247, 240))
    d = ImageDraw.Draw(img)
    sc = 16.0  # px per inch

    def draw_piece(verts, faces, ox, oy, label, colour):
        for fc in faces:
            poly = [(ox + verts[i][0] * sc, oy + verts[i][1] * sc) for i in fc]
            d.polygon(poly, outline=(170, 170, 170))
        d.text((ox, oy - 16), label, fill=colour)
        return poly

    fr = read_obj(os.path.join(out, "front_full.obj"))
    draw_piece(np.array([[v[0] / IN, v[1] / IN] for v in fr[0]]), fr[1], 500, 70, "FRONT cut 1 on fold (full, mirrored)", (120, 0, 0))
    fb = read_obj(os.path.join(out, "back_full.obj"))
    draw_piece(np.array([[v[0] / IN, v[1] / IN] for v in fb[0]]), fb[1], 500, 760, "BACK cut 1 on fold", (0, 0, 120))
    sb = read_obj(os.path.join(out, "sleeve.obj"))
    draw_piece(np.array([[v[0] / IN, v[1] / IN] for v in sb[0]]), sb[1], 1500, 70, "SLEEVE cut 2", (0, 90, 0))
    d.text((20, 20), "Kurti pattern drafted from textilelearner.net?p=972 (Balakumar): FL 30, NW 16.5, SW 14, bust 36, waist 30, hip 38, sleeve 23, girth 11 (inches)", fill=(40, 40, 40))
    d.text((20, 40), "Grid = the quad mesh used for the drape (cell %.2f in). Full front: %d quads, back %d, sleeve %d." % (
        cell_in, pieces["front"]["faces"], pieces["back"]["faces"], pieces["sleeve"]["faces"]), fill=(40, 40, 40))
    img.save(os.path.join(out, "pattern_sheet.png"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk in ("verts", "faces")} for k, v in pieces.items()}))


def read_obj(path):
    verts, faces = [], []
    for line in open(path):
        if line.startswith("v "):
            _, x, y, _ = line.split()
            verts.append((float(x), float(y)))
        elif line.startswith("f "):
            faces.append(tuple(int(i) - 1 for i in line.split()[1:]))
    return verts, faces


if __name__ == "__main__":
    main()
