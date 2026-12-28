"""I5: the 20 crops of the owner's photo, each with its provenance and the owner's labels.

Source photo: ~/Downloads/stairwell_photo.jpg (675 x 899), the owner's real photo of the
stairwell room (the smith example reference). Every crop's pixel quad is taken from the
hand-read inventory in src/blagent/smith/examples/reference_answers.py (boxes measured
there, 26 Dec 2026) or cut inside one of those boxes; nothing is guessed from a fresh look.

Labels: only what the OWNER said, in his recorded words (reference_answers.py carries the
quotes with dates). Fields his words do not fix are UNLABELLED (never filled by the agent):
the agreement scorer counts only owner-labelled fields; unlabelled fields stay 'assumed'.
Substance choices are see.question()'s: dielectric / metal / lighting_only.
"""
import os

PHOTO = os.path.expanduser("~/Downloads/stairwell_photo.jpg")
W, H = 675, 899

# quad = (TL, TR, BR, BL) in PIXELS, top-left origin. Box form [c0, r0, c1, r1].
def box(c0, r0, c1, r1):
    return ((c0, r0), (c1, r0), (c1, r1), (c0, r1))

QUOTES = {
    "plaster": 'owner 26 Dec 2026 (reference_answers.py:137,176): "the wall is painted '
               'plaster, no wallpaper" -- the back wall',
    "cloth_alcove": 'owner 26 Dec 2026 18:52 (reference_answers.py:46): "the room does not '
                    'have a wallpaper at all: that is a cloth to cover the alcove, 2 pieces '
                    'of a torn saree"',
    "clothes": 'owner 26 Dec 2026 19:00 (reference_answers.py:13): "a catenary rope hanging '
               'the sari and the other women\'s clothes"',
    "drum": 'owner 26 Dec 2026 19:00 (reference_answers.py:13): "the blue drum" (substance '
            'not stated)',
    "sheet": 'owner 26 Dec 2026, fault 6 (reference_answers.py:71): "the plates and other '
             'assets on the table with corrugated sheet beside the blue drum" (substance '
             'not stated)',
    "doors": 'owner 26 Dec 2026, fault 3 (reference_answers.py:58): "there are two doors" '
             '(substance not stated)',
    "floor": 'the floor grid region of the room solve (R5: open floor under the table); no '
             'owner statement of substance',
    "meter": 'left-wall inventory item, hand-read box (26 Dec); no owner statement of substance',
}

U = None  # unlabelled

CROPS = [
    # ---- the walls: PAINTED PLASTER. The owner's quote is about the room's walls ("the room
    # does not have a wallpaper at all"); the visible back wall itself is ~90 percent covered
    # by the sari and cloths, so the wall patches are cut on the right/left wall planes of the
    # SAME painted wall system. Disclosed here: quote is room-level, not per-patch.
    dict(id="wall_right_of_door", quad=box(492, 145, 630, 320),
         src="right wall, right of the upper door (WINDOW box [513,245,585,357] lower edge)",
         substance=("dielectric", QUOTES["plaster"])),
    dict(id="wall_right_of_window", quad=box(588, 158, 640, 300),
         src="right wall, right of the window recess (teal, weathered)",
         substance=("dielectric", QUOTES["plaster"])),
    dict(id="wall_left_lower", quad=box(15, 380, 140, 600),
         src="LEFT wall below the shelf; the grey bucket's pipe crosses it (substrate is wall)",
         substance=("dielectric", "ADOPTED: same painted plaster (owner quoted the room's "
                    "walls); tag stays assumed until the owner confirms")),
    # ---- the cloths the owner named. 10 patches, one per named garment piece.
    dict(id="sari_alcove_top", quad=box(212, 160, 332, 280),
         src="inside alcove_sari_top box [197,150,410,333]",
         substance=("dielectric", QUOTES["cloth_alcove"])),
    dict(id="sari_alcove_low", quad=box(316, 358, 371, 382),
         src="alcove_sari_low box [315,357,372,383] (small: the whole piece)",
         substance=("dielectric", QUOTES["cloth_alcove"])),
    dict(id="red_sari", quad=box(240, 170, 310, 300),
         src="inside red_sari box [232,163,316,322]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="grey_towel", quad=box(301, 174, 355, 282),
         src="grey_towel box [300,172,356,284]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="peach_cloth", quad=box(354, 165, 384, 285),
         src="peach_cloth box [353,163,385,287]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="orange_cloth", quad=box(288, 345, 307, 418),
         src="orange_cloth box [287,343,308,420]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="white_cloth", quad=box(307, 340, 326, 434),
         src="white_cloth box [306,338,327,436]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="pink_scarf", quad=box(115, 292, 148, 450),
         src="inside pink_scarf box [113,276,149,520]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="orange_print", quad=box(149, 302, 169, 480),
         src="inside orange_print box [148,291,170,590]",
         substance=("dielectric", QUOTES["clothes"])),
    dict(id="dark_cloth", quad=box(172, 322, 208, 468),
         src="inside dark_cloth box [170,305,210,497]",
         substance=("dielectric", QUOTES["clothes"])),
    # ---- owner-named things whose SUBSTANCE he never stated: unlabelled, stays assumed.
    dict(id="ceiling_tin", quad=box(210, 65, 380, 145),
         src="the corrugated tin ceiling between wood beams above the alcove (probe-read)",
         substance=(U, "no owner statement of the ceiling's substance (his words never "
                    "describe it); the cloud model's 'corrugated tin' read is NOT used as "
                    "ground truth")),
    dict(id="blue_drum", quad=box(322, 500, 418, 660),
         src="inside blue_drum box [314,482,425,677]", substance=(U, QUOTES["drum"])),
    dict(id="corrugated_sheet", quad=box(180, 476, 310, 562),
         src="tin_sheet box [178,473,312,566] (the owner's 'corrugated sheet')",
         substance=(U, QUOTES["sheet"])),
    dict(id="stairs_tread", quad=box(490, 758, 600, 800),
         src="inside the stairs' first_step_box [482,756,612,806] (a tread's nosing)",
         substance=(U, "the stairs the owner measured (rise 0.178, R5); substance not stated")),
    dict(id="upper_door", quad=box(433, 152, 476, 300),
         src="the closed leaf's face, cols 433..475 (fault-3 read)",
         substance=(U, QUOTES["doors"])),
    dict(id="meter_box", quad=box(13, 248, 69, 320),
         src="meter_box box [12,246,70,322] on the left wall", substance=(U, QUOTES["meter"])),
    dict(id="floor_open", quad=box(352, 632, 452, 722),
         src="open floor right of the shoes (R5: open floor under the table)",
         substance=(U, QUOTES["floor"])),
]

FIELDS = ["substance", "finish", "relief", "pattern", "cause", "width_m",
          "base_albedo", "light"]


def _corner_01(pt):
    return (pt[0] / (W - 1), pt[1] / (H - 1))

def quads_01():
    """pixel quads -> 0..1 fractions for see.measure(path, quad)."""
    out = []
    for c in CROPS:
        q = tuple(_corner_01(pt) for pt in c["quad"])
        out.append(dict(c, quad01=q))
    return out


if __name__ == "__main__":
    assert len(CROPS) == 20, len(CROPS)
    lab = [c for c in CROPS if c["substance"][0] is not None]
    print(f"{len(CROPS)} crops, {len(lab)} with an owner substance label")
    for c in CROPS:
        print(f"  {c['id']:20s} quad={c['quad'][0]}->{c['quad'][2]}  "
              f"substance={c['substance'][0]}")
