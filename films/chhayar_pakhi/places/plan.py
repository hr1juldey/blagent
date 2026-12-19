"""The places of ছায়ার পাখি where the audio happens: rooms in meters, surfaces, furniture that blocks sound,
the listener (camera) per scene, and one speaker per speaking character per scene with its kind.

    body   a person in the room: radiates from where they stand or sit, at mouth height (1.5 m standing, 1.2 seated)
    screen a voice through a monitor or tablet: small and close, at the screen (dry, a little ahead of the picture)
    phone  a voice through a phone held to an ear or on speaker: at the phone
    pa     a public address source on the ceiling: far, high, reverberant
    vo     voice over: not in the room; it sits with the listener and is never spatialized

Written 19 Dec 2026 from the script (tests/fixtures/chhayar_pakhi_build_v2.py). Units are meters. The rooms are
built by the HouseGN program from this plan (walls as runs, openings, rooms, furniture, materials); the
ray tracing of sound starts when the owner has walked through these rooms."""
import json
import pathlib

# Directionality (owner, 19 Dec 2026: "why all speakers lack directionality and point downwards?"). A Blender
# speaker points along its local -Z (like a camera) and its default cone is 360 degrees: omni, aimed at the
# floor. Every speaker here faces a point and carries a cone by kind: inner angle, outer angle (degrees), and
# the volume outside the cone. A voice is about half level behind the head.
CONES = {"body": (70.0, 140.0, 0.35), "screen": (50.0, 100.0, 0.4), "phone": (90.0, 180.0, 0.5), "pa": (60.0, 120.0, 0.4),
         "machine": (360.0, 360.0, 1.0)}

MATS = [
    {"name": "floor_tile", "rgb": [0.62, 0.6, 0.56], "rough": 0.35, "metal": 0.0},     # 0 hospital tile
    {"name": "wall_paint", "rgb": [0.88, 0.87, 0.83], "rough": 0.7, "metal": 0.0},      # 1
    {"name": "ceiling_white", "rgb": [0.95, 0.94, 0.92], "rough": 0.8, "metal": 0.0},   # 2
    {"name": "wood_dark", "rgb": [0.16, 0.09, 0.05], "rough": 0.45, "metal": 0.0},      # 3
    {"name": "wood_mid", "rgb": [0.3, 0.18, 0.1], "rough": 0.5, "metal": 0.0},          # 4
    {"name": "fabric_grey", "rgb": [0.4, 0.4, 0.42], "rough": 0.95, "metal": 0.0},      # 5 absorbs
    {"name": "fabric_curtain", "rgb": [0.55, 0.2, 0.18], "rough": 0.95, "metal": 0.0},  # 6 absorbs
    {"name": "glass", "rgb": [0.8, 0.88, 0.92], "rough": 0.05, "metal": 0.0, "alpha": 0.25},  # 7 reflects
    {"name": "concrete", "rgb": [0.5, 0.5, 0.5], "rough": 0.9, "metal": 0.0},           # 8 stairwell, corridor
    {"name": "plastic_white", "rgb": [0.9, 0.9, 0.9], "rough": 0.4, "metal": 0.0},      # 9 machines, chairs
    {"name": "screen_black", "rgb": [0.03, 0.03, 0.035], "rough": 0.2, "metal": 0.0},   # 10 monitors
    {"name": "steel", "rgb": [0.6, 0.62, 0.64], "rough": 0.3, "metal": 1.0},            # 11 rails, tiffin, glass
    {"name": "asphalt_wet", "rgb": [0.08, 0.08, 0.09], "rough": 0.25, "metal": 0.0},    # 12 road
    {"name": "car_paint", "rgb": [0.1, 0.12, 0.16], "rough": 0.3, "metal": 0.6},        # 13
    {"name": "gold_construct", "rgb": [0.85, 0.66, 0.3], "rough": 0.35, "metal": 0.8},  # 14 the golden cage
    {"name": "book_paper", "rgb": [0.75, 0.7, 0.6], "rough": 0.9, "metal": 0.0},        # 15 library
    {"name": "cotton_sari", "rgb": [0.85, 0.82, 0.78], "rough": 0.95, "metal": 0.0},    # 16
]


def place(name, footprint, height, walls, openings, rooms, furniture, surfaces, listener, speakers, scenes, note, ceiling=True):
    return {"name": name, "footprint": footprint, "wall_height": height, "wall_thickness": 0.12, "ceiling": ceiling,
            "materials": MATS, "walls": walls, "openings": openings, "rooms": rooms, "furniture": furniture,
            "surfaces": surfaces, "listener": listener, "speakers": speakers, "scenes": scenes, "note": note}


def box(x, y, z, sx, sy, sz, mat, rot=0.0, name=""):
    return {"name": name or "box", "size": [sx, sy, sz], "at": [x, y, z], "rot": rot, "mat": mat}


PLACES = [
    # S1, S5, S7 (cross-cut), S8, S10 (part), S11: a Mulund (Mumbai) flat's room turned into an ICU. One window (rain on
    # glass, curtain), one door east. The bed, the ventilator, the tablet on the side table, Meera's chair.
    place("icu_room", [4.6, 3.8], 2.8,
          walls=[[0, 0, 4.6, 0], [4.6, 0, 4.6, 3.8], [4.6, 3.8, 0, 3.8], [0, 3.8, 0, 0]],
          openings=[{"cx": 1.4, "cy": 0, "w": 1.8, "sill": 0.9, "head": 2.2, "kind": "window", "rot": 0.0},   # north glass
                    {"cx": 4.6, "cy": 1.9, "w": 0.95, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0}],  # east door
          rooms=[{"rect": [0, 0, 4.6, 3.8], "mat": 0}],
          furniture=[box(1.5, 2.3, 0.3, 2.0, 0.9, 0.6, 9, name="bed"),                 # Orko in it, head west
                     box(1.5, 2.3, 0.62, 1.9, 0.6, 0.04, 5, name="bedding"),
                     box(0.55, 3.2, 0.6, 0.6, 0.5, 1.2, 9, name="ventilator"),         # the machine that breathes
                     box(2.1, 2.95, 0.95, 0.3, 0.2, 0.02, 10, rot=35, name="tablet"),  # screen on the side table
                     box(2.1, 2.95, 0.45, 0.5, 0.4, 0.5, 4, name="side_table"),
                     box(2.7, 2.2, 0.22, 0.5, 0.5, 0.45, 5, name="meera_chair"),        # between bed and monitor
                     box(2.75, 1.7, 0.5, 0.4, 0.3, 1.0, 9, name="monitor_stand"),      # the bedside monitor
                     box(1.4, 0.08, 1.55, 1.9, 0.04, 1.3, 6, name="curtain")],          # rain on the glass behind
          surfaces={"floor": "tile", "walls": "paint", "ceiling": "white", "absorbers": ["bedding", "curain", "meera_chair"]},
          listener=[4.2, 0.5, 1.5],
          speakers=[{"name": "SABITRI", "character": "SABITRI", "faces": [1.3, 2.3, 0.8], "kind": "body", "at": [0.7, 2.9, 1.5], "scenes": ["S1", "S5", "S7", "S8", "S10", "S11"]},
                    {"name": "CHHOTO_screen", "character": "CHHOTO", "faces": [2.7, 2.2, 1.2], "kind": "screen", "at": [2.1, 2.95, 0.98], "scenes": ["S5", "S7", "S8", "S10"]},
                    {"name": "ARKA_decoded", "character": "ARKA_DEC", "faces": [2.7, 2.2, 1.2], "kind": "screen", "at": [2.1, 2.95, 0.98], "scenes": ["S5", "S11"]},
                    {"name": "MEERA", "character": "MEERA", "faces": [1.3, 2.3, 0.8], "kind": "body", "at": [2.7, 2.2, 1.2], "scenes": ["S5", "S8", "S10", "S11"]},
                    {"name": "PRITHWISH_door", "character": "PRITHWISH", "faces": [1.5, 2.3, 0.8], "kind": "body", "at": [4.4, 1.9, 1.5], "scenes": ["S5", "S10", "S11"]},
                    {"name": "TECH", "character": "TECH", "faces": [2.75, 1.7, 1.0], "kind": "body", "at": [3.6, 0.6, 1.5], "scenes": ["S5"]},
                    {"name": "VENTILATOR", "character": "", "faces": [0.55, 3.2, 0.0], "kind": "machine", "at": [0.55, 3.2, 1.0], "scenes": ["P", "S1", "S5", "S7", "S8", "S10", "S11"], "note": "12 breaths a minute, under everything"}],
          scenes=["S1", "S5", "S7", "S8", "S10", "S11"], note="Mulund, Mumbai: the room the film lives in, 4.6 by 3.8 m, one window, one door"),
    # S2: a hospital stairwell at 9:30: concrete, a landing with a rail, Meera's phone on the rail.
    place("stairwell", [4.0, 2.6], 3.4,
          walls=[[0, 0, 4.0, 0], [4.0, 0, 4.0, 2.6], [4.0, 2.6, 0, 2.6], [0, 2.6, 0, 0]],
          openings=[{"cx": 0.0, "cy": 1.3, "w": 1.2, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0},
                    {"cx": 4.0, "cy": 1.3, "w": 1.2, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0}],
          rooms=[{"rect": [0, 0, 4.0, 2.6], "mat": 8}],
          furniture=[box(2.0, 0.4, 0.5, 3.6, 0.05, 0.05, 11, name="rail"), box(3.2, 0.4, 0.5, 0.05, 0.05, 1.0, 11, name="rail_post"),
                     box(0.8, 0.4, 0.5, 0.05, 0.05, 1.0, 11, name="rail_post2"), box(1.9, 0.45, 1.05, 0.08, 0.15, 0.01, 10, rot=70, name="phone_on_rail"),
                     box(2.4, 0.9, 0.45, 0.18, 0.18, 0.12, 11, name="tiffin")],
          surfaces={"floor": "concrete", "walls": "concrete", "ceiling": "concrete", "absorbers": []},
          listener=[3.6, 2.3, 1.6],
          speakers=[{"name": "MEERA", "character": "MEERA", "faces": [1.9, 0.45, 1.05], "kind": "body", "at": [2.2, 0.9, 1.35], "scenes": ["S2"]},
                    {"name": "CHHOTO_phone", "character": "CHHOTO", "faces": [2.2, 0.9, 1.35], "kind": "phone", "at": [1.9, 0.45, 1.05], "scenes": ["S2"]}],
          scenes=["S2"], note="the Mumbai hospital stairwell: hard concrete, nothing soft, every word rings"),
    # S3: the car on the Eastern Express Highway, Mumbai, at 1:04, monsoon. The cabin as a room inside the car; the road is open air.
    place("car_bypass", [1.9, 1.5], 1.25,
          walls=[[0, 0, 1.9, 0], [1.9, 0, 1.9, 1.5], [1.9, 1.5, 0, 1.5], [0, 1.5, 0, 0]],
          openings=[{"cx": 0.95, "cy": 0, "w": 1.6, "sill": 0.35, "head": 1.1, "kind": "window", "rot": 0.0},
                    {"cx": 0.95, "cy": 1.5, "w": 1.6, "sill": 0.35, "head": 1.1, "kind": "window", "rot": 0.0}],
          rooms=[{"rect": [0, 0, 1.9, 1.5], "mat": 13}],
          furniture=[box(0.45, 0.4, 0.45, 0.5, 0.5, 0.5, 5, name="driver_seat"), box(0.45, 1.1, 0.45, 0.5, 0.5, 0.5, 5, name="passenger_seat"),
                     box(0.95, 0.75, 0.7, 0.3, 0.6, 0.02, 10, name="phone_speaker")],
          surfaces={"floor": "fabric", "walls": "car", "ceiling": "fabric", "absorbers": ["seats"]},
          listener=[0.45, 0.4, 1.1],
          speakers=[{"name": "PHONE_arka_voicemail", "character": "ARKA_VO", "faces": [0.45, 0.4, 1.1], "kind": "phone", "at": [0.95, 0.75, 0.72], "scenes": ["S3"]},
                    {"name": "WINDSCREEN_WIPERS", "character": "", "faces": [0.45, 0.4, 1.1], "kind": "body", "at": [0.95, 0.05, 1.0], "scenes": ["S3", "P"]}],
          scenes=["S3", "P"], note="the Eastern Express Highway, Mumbai: outside 7 m of wet asphalt, no wall for 60 m; rain is the room", ceiling=True),
    # S4: the OT corridor at dawn: long, hard, mopped, two shut doors, plastic chairs.
    place("ot_corridor", [14.0, 2.6], 2.8,
          walls=[[0, 0, 14.0, 0], [14.0, 0, 14.0, 2.6], [14.0, 2.6, 0, 2.6], [0, 2.6, 0, 0]],
          openings=[{"cx": 7.0, "cy": 0, "w": 1.8, "sill": 0.0, "head": 2.2, "kind": "door", "rot": 0.0},
                    {"cx": 0.0, "cy": 1.3, "w": 1.2, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0},
                    {"cx": 14.0, "cy": 1.3, "w": 1.2, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0}],
          rooms=[{"rect": [0, 0, 14.0, 2.6], "mat": 0}],
          furniture=[box(6.0, 2.2, 0.22, 1.8, 0.5, 0.45, 9, name="chairs"), box(6.6, 2.2, 0.65, 0.45, 0.4, 0.45, 9, name="prithwish_on_chair"),
                     box(3.0, 1.3, 0.6, 0.4, 0.4, 1.2, 9, name="mop_bucket")],
          surfaces={"floor": "tile", "walls": "paint", "ceiling": "white", "absorbers": []},
          listener=[12.5, 1.3, 1.5],
          speakers=[{"name": "PRITHWISH", "character": "PRITHWISH", "faces": [7.4, 1.0, 1.5], "kind": "body", "at": [6.6, 2.0, 1.2], "scenes": ["S4"]},
                    {"name": "CLEANER", "character": "CLEANER", "faces": [6.6, 2.0, 1.2], "kind": "body", "at": [3.2, 1.3, 1.5], "scenes": ["S4"]},
                    {"name": "MEERA", "character": "MEERA", "faces": [6.6, 2.0, 1.2], "kind": "body", "at": [7.4, 1.0, 1.5], "scenes": ["S4"]}],
          scenes=["S4"], note="the Mumbai hospital OT corridor: 14 m of tile, the longest room in the film; words arrive twice"),
    # S6, S10: Prithwish's home office in Koramangala, Bengaluru, at 2 a.m.: two monitors, two mugs, a phone.
    place("home_office", [3.6, 3.0], 2.7,
          walls=[[0, 0, 3.6, 0], [3.6, 0, 3.6, 3.0], [3.6, 3.0, 0, 3.0], [0, 3.0, 0, 0]],
          openings=[{"cx": 3.6, "cy": 2.2, "w": 0.9, "sill": 0.0, "head": 2.1, "kind": "door", "rot": 90.0},
                    {"cx": 1.2, "cy": 0, "w": 1.2, "sill": 0.9, "head": 2.1, "kind": "window", "rot": 0.0}],
          rooms=[{"rect": [0, 0, 3.6, 3.0], "mat": 4}],
          furniture=[box(1.8, 0.6, 0.36, 1.8, 0.7, 0.05, 4, name="desk"), box(1.4, 0.35, 0.75, 0.6, 0.03, 0.36, 10, name="monitor_1"),
                     box(2.2, 0.35, 0.75, 0.6, 0.03, 0.36, 10, name="monitor_2"), box(1.8, 0.95, 0.45, 0.5, 0.5, 0.45, 5, name="prithwish_chair"),
                     box(1.1, 0.6, 0.42, 0.08, 0.08, 0.09, 11, name="mug_1"), box(2.5, 0.6, 0.42, 0.08, 0.08, 0.09, 11, name="mug_2"),
                     box(2.9, 0.7, 0.38, 0.1, 0.05, 0.005, 10, name="phone_on_desk")],
          surfaces={"floor": "wood", "walls": "paint", "ceiling": "white", "absorbers": ["chair"]},
          listener=[1.8, 1.6, 1.5],
          speakers=[{"name": "PRITHWISH", "character": "PRITHWISH", "faces": [1.4, 0.38, 0.75], "kind": "body", "at": [1.8, 0.95, 1.2], "scenes": ["S6", "S10"]},
                    {"name": "CHHOTO_monitor", "character": "CHHOTO", "faces": [1.8, 0.95, 1.2], "kind": "screen", "at": [1.4, 0.38, 0.75], "scenes": ["S6", "S10"]},
                    {"name": "MEERA_screen", "character": "MEERA", "faces": [1.8, 0.95, 1.2], "kind": "screen", "at": [2.2, 0.38, 0.75], "scenes": ["S6", "S10"]},
                    {"name": "VIKRAM_phone", "character": "VIKRAM", "faces": [1.8, 0.95, 1.2], "kind": "phone", "at": [2.9, 0.7, 0.4], "scenes": ["S6"]}],
          scenes=["S6", "S10"], note="Koramangala, Bengaluru: small, wood floor, two screens a metre from his face"),
    # S6 (part): Kempegowda airport lounge, Bengaluru, at 11 p.m.: a hall, announcements from the ceiling.
    place("airport_lounge", [18.0, 12.0], 4.5,
          walls=[[0, 0, 18.0, 0], [18.0, 0, 18.0, 12.0], [18.0, 12.0, 0, 12.0], [0, 12.0, 0, 0]],
          openings=[{"cx": 9.0, "cy": 0, "w": 6.0, "sill": 0.0, "head": 3.2, "kind": "door", "rot": 0.0},
                    {"cx": 4.0, "cy": 12.0, "w": 8.0, "sill": 0.8, "head": 3.6, "kind": "window", "rot": 0.0}],
          rooms=[{"rect": [0, 0, 18.0, 12.0], "mat": 0}],
          furniture=[box(9.0, 7.0, 0.22, 6.0, 0.6, 0.45, 9, name="bench_row"), box(9.4, 7.0, 0.65, 0.5, 0.5, 0.45, 5, name="prithwish_on_bench"),
                     box(12.0, 10.5, 4.4, 0.6, 0.3, 0.15, 9, name="pa_speaker_1"), box(6.0, 10.5, 4.4, 0.6, 0.3, 0.15, 9, name="pa_speaker_2")],
          surfaces={"floor": "tile", "walls": "glass", "ceiling": "white", "absorbers": ["bench_row"]},
          listener=[11.0, 5.0, 1.4],
          speakers=[{"name": "PRITHWISH", "character": "PRITHWISH", "faces": [9.65, 7.0, 1.25], "kind": "body", "at": [9.4, 7.0, 1.2], "scenes": ["S6"]},
                    {"name": "MEERA_phone", "character": "MEERA", "faces": [9.4, 7.0, 1.2], "kind": "phone", "at": [9.65, 7.0, 1.25], "scenes": ["S6"]},
                    {"name": "PA", "character": "", "faces": [9.0, 10.5, 0.0], "kind": "pa", "at": [9.0, 10.5, 4.4], "scenes": ["S6"]}],
          scenes=["S6"], note="Kempegowda, Bengaluru: 18 by 12 by 4.5, the one room where a voice is small"),
    # S7: Maa's verandah in an old Matunga (Mumbai) house: open on one side, columns, a landline on a shelf, a steel glass.
    place("durgapur_verandah", [5.0, 2.2], 3.0,
          walls=[[0, 0, 0, 2.2], [5.0, 0, 5.0, 2.2], [5.0, 2.2, 0, 2.2]],
          openings=[],
          rooms=[{"rect": [0, 0, 5.0, 2.2], "mat": 0}],
          furniture=[box(1.0, 0.12, 1.5, 0.25, 0.25, 3.0, 0, name="column_1"), box(3.5, 0.12, 1.5, 0.25, 0.25, 3.0, 0, name="column_2"),
                     box(3.9, 2.0, 0.95, 0.6, 0.3, 0.04, 4, name="shelf"), box(3.9, 2.0, 1.05, 0.22, 0.16, 0.08, 9, name="landline"),
                     box(3.2, 1.9, 0.95, 0.07, 0.07, 0.11, 11, name="steel_glass"), box(2.8, 1.8, 0.22, 0.5, 0.5, 0.45, 5, name="maa_chair")],
          surfaces={"floor": "tile", "walls": "paint", "ceiling": "none", "absorbers": ["maa_chair"]},
          listener=[1.0, 1.1, 1.5],
          speakers=[{"name": "MAA", "character": "MAA", "faces": [3.0, 1.95, 1.25], "kind": "body", "at": [2.9, 1.9, 1.2], "scenes": ["S7"]},
                    {"name": "CHHOTO_landline", "character": "CHHOTO", "faces": [2.9, 1.9, 1.25], "kind": "phone", "at": [3.0, 1.95, 1.25], "scenes": ["S7"]}],
          scenes=["S7"], note="Matunga, Mumbai: open to the courtyard on one side, no ceiling and half its walls", ceiling=False),
    # S9, S10 (part), S8's "library" on the screen: the Construct. The golden flat that does not exist.
    place("construct_flat", [7.0, 5.0], 3.2,
          walls=[[0, 0, 7.0, 0], [7.0, 0, 7.0, 5.0], [7.0, 5.0, 0, 5.0], [0, 5.0, 0, 0]],
          openings=[{"cx": 3.5, "cy": 0, "w": 3.0, "sill": 0.0, "head": 2.6, "kind": "door", "rot": 0.0}],
          rooms=[{"rect": [0, 0, 7.0, 5.0], "mat": 14}],
          furniture=[box(1.5, 4.85, 1.1, 2.6, 0.3, 2.2, 15, name="library_wall"), box(3.5, 2.5, 0.0, 7.0, 5.0, 0.02, 14, name="gold_floor"),
                     box(6.9, 2.5, 1.6, 0.02, 5.0, 3.2, 14, name="gold_wall_east")],
          surfaces={"floor": "gold", "walls": "gold", "ceiling": "gold", "absorbers": ["library_wall"]},
          listener=[5.8, 1.2, 1.5],
          speakers=[{"name": "CHHOTO", "character": "CHHOTO", "faces": [1.8, 3.4, 1.5], "kind": "body", "at": [3.5, 2.5, 1.5], "scenes": ["S8", "S9", "S10"]},
                    {"name": "ARKA_projection", "character": "ARKA", "faces": [3.5, 2.5, 1.5], "kind": "body", "at": [1.8, 3.4, 1.5], "scenes": ["S9"]}],
          scenes=["S8", "S9", "S10"], note="Bengaluru, the provider's city: gold that rings; the library is one wall of paper; Chhoto alone in the middle"),
]

# Voice over: never in a room. It sits with the listener and is mixed dry, at the picture.
VO = [{"character": "ARKA_VO", "scenes": ["P", "S1", "S2", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11"]},
      {"character": "CHHOTO_VO", "scenes": ["S10", "S11"]}]

if __name__ == "__main__":
    out = pathlib.Path(__file__).with_name("places.json")
    out.write_text(json.dumps({"units": "meters", "places": PLACES, "vo": VO}, ensure_ascii=False, indent=1))
    print(out, len(PLACES), "places", sum(len(p["speakers"]) for p in PLACES), "speakers")
