"""pair_view — the owner's viewing protocol (18 Dec): every frame is
seen as a PAIR: Mirage's segmentation/detection overlay beside the
bare frame. Cactus is the sensor (masks, boxes, JSON); bare frames
are for direct viewing when reasoning needs it.

Usage: uv run python scripts/pair_view.py VIDEO [--fps 1] [--width 288]
Writes: <out>/sNNN.png (bare), <out>/pNNN.png (pair), <out>/sheet_NN.png
(7 pairs x 4 rows), <out>/mirage.json (all detections).
"""
import glob
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw


def extract(video, out, fps, width):
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(f"{out}/s*.png"):
        os.remove(f)
    subprocess.run(["ffmpeg", "-v", "error", "-i", video,
                    "-vf", f"fps={fps},scale={width}:-1",
                    f"{out}/s%03d.png"], check=True)
    return sorted(glob.glob(f"{out}/s*.png"))


def overlay(bare, det, scale_x, scale_y):
    im = Image.open(bare).convert("RGBA")
    w, h = im.size
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    palette = [(255, 80, 80), (80, 255, 80), (80, 160, 255),
               (255, 220, 60), (255, 120, 255), (60, 255, 255)]
    for i, o in enumerate(det):
        c = palette[i % len(palette)]
        mk = o.get("mask") or []
        if len(mk) >= 6:
            pts = [(mk[j] * scale_x, mk[j + 1] * scale_y)
                   for j in range(0, len(mk) - 1, 2)]
            d.polygon(pts, fill=c + (70,), outline=c + (255,), width=2)
        x1, y1, x2, y2 = o.get("bbox", [0, 0, 0, 0])
        d.rectangle([x1 * scale_x, y1 * scale_y, x2 * scale_x,
                     y2 * scale_y], outline=c + (255,), width=2)
        d.text((x1 * scale_x + 3, y1 * scale_y + 3),
               f"{o.get('name', '?')} {o.get('score', 0):.2f}",
               fill=c + (255,))
    return Image.alpha_composite(im, lay).convert("RGB")


def main():
    video = sys.argv[1]
    fps = 1
    width = 288
    if "--fps" in sys.argv:
        fps = int(sys.argv[sys.argv.index("--fps") + 1])
    if "--width" in sys.argv:
        width = int(sys.argv[sys.argv.index("--width") + 1])
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv \
        else os.path.expanduser("~/.hermes/cache/scratch/pair_view")
    os.makedirs(out, exist_ok=True)
    frames = extract(video, out, fps, width)
    from cactus import Mirage
    m = Mirage()
    all_det = {}
    pairs = []
    for i, f in enumerate(frames, 1):
        r = m.describe(f, prompt=(
            "indoor scene: walls floor ceiling doors windows furniture "
            "lights objects"))
        det = r.get("objects", [])
        all_det[os.path.basename(f)] = {
            "scene": r.get("scene"),
            "objects": [{k: o.get(k) for k in
                         ("name", "score", "bbox", "position",
                          "description")} for o in det],
            "relations": r.get("relations", [])}
        im = Image.open(f)
        ov = overlay(f, det, im.size[0] / 1000.0, im.size[1] / 1000.0)
        pair = Image.new("RGB", (im.size[0] * 2, im.size[1]), (0, 0, 0))
        pair.paste(ov, (0, 0))
        pair.paste(im.convert("RGB"), (im.size[0], 0))
        pp = f"{out}/p{i:03d}.png"
        pair.save(pp)
        pairs.append(pp)
        print(f"{i:03d} {os.path.basename(f)} objects={len(det)} "
              f"{str((r.get('scene') or {}).get('setting'))[:30]}")
    json.dump(all_det, open(f"{out}/mirage.json", "w"),
              indent=1, default=str)
    # sheets: 7 pairs x 4 rows
    pw, ph = Image.open(pairs[0]).size
    for s in range(0, len(pairs), 28):
        chunk = pairs[s:s + 28]
        sheet = Image.new("RGB", (pw * 7, ph * 4), (20, 20, 20))
        for j, pp in enumerate(chunk):
            sheet.paste(Image.open(pp),
                        ((j % 7) * pw, (j // 7) * ph))
        sheet.save(f"{out}/sheet_{s // 28 + 1:02d}.png")
    print("sheets:", (len(pairs) + 27) // 28)


if __name__ == "__main__":
    main()
