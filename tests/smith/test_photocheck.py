"""R3: snap_box, the photo check for declared boxes (the outside reference the critic lacked: its IoU compared
the build with the model's own pointing). Each side moves onto the photo's own edge, Sobel support along the side
plus the Lab difference across it, and a move is kept only at +15 percent. A synthetic 400x400 image with a
120x90 rectangle at (100,80): a box 6 px off on every side (outward and inward) snaps to within 1 px, a box
already on the edges does not move."""
from PIL import Image
from blagent.smith import photocheck

TRUE = [100, 80, 219, 169]          # the rectangle covers columns 100..219 and rows 80..169


def test_six_px_off_snaps_and_an_exact_box_stays(tmp_path):
    im = Image.new('RGB', (400, 400), (150, 140, 130))
    im.paste((40, 90, 200), (100, 80, 220, 170))
    path = str(tmp_path / 'synthetic.png')
    im.save(path)
    for off in ([94, 74, 225, 175], [106, 86, 213, 163]):        # 6 px out on every side, then 6 px in
        box, score = photocheck.snap_box(path, off)
        print('off', off, '->', box, 'score', round(score, 3))
        assert all(abs(a - b) <= 1 for a, b in zip(box, TRUE)), (off, box)
    box, score = photocheck.snap_box(path, TRUE)
    print('exact', TRUE, '->', box, 'score', round(score, 3))
    assert box == TRUE, box
    assert score > 0.5
