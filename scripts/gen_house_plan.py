"""gen_house_plan.py — the house plan as CODE (v3, owner's true layout).

Standing in the HALL with the big window: bathroom LEFT, bedroom RIGHT,
kitchen STRAIGHT AHEAD; coming back from the kitchen you see the blue
sofa, the small blue sofa and the granite seat beside the window.
The hall with the big window IS the living area (sofas, TV, desk corner).

Axes: x east, y north, origin at the hall's SW corner.
Everything here is DATA for one geometry node group (vault/house_v3.js):
  walls      = centreline runs [x0, y0, x1, y1]
  openings   = {cx, cy, w, sill, head, kind, rot}  (cutters + glass/grilles)
  rooms      = floor/ceiling rectangles [x0, y0, x1, y1]
  furniture  = boxes {name, size [sx,sy,sz], at [cx,cy,cz], rot, mat}
  materials  = index-ordered (the object's slot list)
Run: python scripts/gen_house_plan.py > vault/house_plan_v3.json
"""
import json
import math

H = 2.8       # wall height
T = 0.12      # wall thickness

# material index order = the object's material slots
MATERIALS = [
    ("marble_floor", [0.86, 0.85, 0.84], 0.12, 0.0, {}),
    ("wall_white", [0.90, 0.87, 0.82], 0.7, 0.0, {}),
    ("ceiling_white", [0.95, 0.94, 0.92], 0.8, 0.0, {}),
    ("wood_dark", [0.16, 0.09, 0.05], 0.45, 0.0, {}),
    ("wood_mid", [0.30, 0.18, 0.10], 0.5, 0.0, {}),
    ("fabric_blue", [0.20, 0.31, 0.50], 0.9, 0.0, {}),
    ("fabric_check", [0.50, 0.68, 0.85], 0.9, 0.0, {}),
    ("kitchen_white", [0.94, 0.94, 0.94], 0.35, 0.0, {}),
    ("counter_black", [0.03, 0.03, 0.03], 0.3, 0.0, {}),
    ("fridge_grey", [0.55, 0.56, 0.57], 0.3, 0.8, {}),
    ("steel", [0.6, 0.6, 0.6], 0.35, 1.0, {}),
    ("grille_steel", [0.10, 0.10, 0.10], 0.5, 0.8, {}),
    ("black_matte", [0.04, 0.04, 0.04], 0.6, 0.0, {}),
    ("glass_pane", [0.85, 0.9, 0.95], 0.05, 0.0, {"alpha": 0.25, "transmission": 0.9}),
    ("granite", [0.35, 0.34, 0.33], 0.25, 0.0, {}),
    ("rattan", [0.65, 0.50, 0.30], 0.8, 0.0, {}),
    ("amber", [0.85, 0.45, 0.10], 0.4, 0.0, {"emission": [1.0, 0.55, 0.15], "emission_strength": 6}),
    ("white_plastic", [0.92, 0.92, 0.92], 0.4, 0.0, {}),
    ("bed_white", [0.92, 0.92, 0.94], 0.9, 0.0, {}),
    ("bed_navy", [0.08, 0.10, 0.25], 0.9, 0.0, {}),
    ("cloth_pink", [0.92, 0.60, 0.66], 0.9, 0.0, {}),
    ("bath_tile", [0.80, 0.86, 0.88], 0.2, 0.0, {}),
    ("porcelain", [0.96, 0.96, 0.97], 0.15, 0.0, {}),
    ("backsplash_black", [0.02, 0.02, 0.02], 0.25, 0.0, {}),
]
MI = {n: i for i, (n, *_rest) in enumerate(MATERIALS)}

# ---------------------------------------------------------------- rooms
HALL = (0.0, 0.0, 5.6, 4.2)
BATH = (-2.2, 1.4, 0.0, 4.2)
BED = (5.6, 0.6, 9.0, 4.2)
KIT = (1.2, 4.2, 5.6, 7.4)
rooms = [
    {"name": "hall", "rect": HALL, "floor": "marble_floor"},
    {"name": "bathroom", "rect": BATH, "floor": "bath_tile"},
    {"name": "bedroom", "rect": BED, "floor": "marble_floor"},
    {"name": "kitchen", "rect": KIT, "floor": "marble_floor"},
]

# ---------------------------------------------------------------- walls
def opening(c, w, sill, head, kind, along_y):
    return {"c": c, "w": w, "sill": sill, "head": head, "kind": kind,
            "rot": math.pi / 2 if along_y else 0.0}

door = lambda c, w=0.9: opening(c, w, 0.0, 2.1, "door", False)
window = lambda c, w, s, h: opening(c, w, s, h, "window", False)
WALLS = [
    # hall
    {"run": [0.0, 0.0, 5.6, 0.0], "openings": [   # south: big window + entrance
        window(1.0, 1.5, 0.75, 2.25), window(2.6, 1.5, 0.75, 2.25), door(4.9, 0.9)]},
    {"run": [0.0, 0.0, 0.0, 4.2], "openings": [opening(2.9, 0.8, 0.0, 2.1, "door", True)]},      # west: bathroom
    {"run": [5.6, 0.0, 5.6, 4.2], "openings": [opening(1.6, 0.9, 0.0, 2.1, "door", True)]},      # east: bedroom
    {"run": [0.0, 4.2, 5.6, 4.2], "openings": [opening(3.6, 1.2, 0.0, 2.1, "door", False)]},     # north: kitchen
    # bathroom
    {"run": [-2.2, 1.4, -2.2, 4.2], "openings": []},
    {"run": [-2.2, 4.2, 0.0, 4.2], "openings": []},
    {"run": [-2.2, 1.4, 0.0, 1.4], "openings": []},
    # bedroom
    {"run": [9.0, 0.6, 9.0, 4.2], "openings": [opening(2.4, 1.2, 0.9, 2.1, "window", True)]},
    {"run": [5.6, 4.2, 9.0, 4.2], "openings": []},
    {"run": [5.6, 0.6, 9.0, 0.6], "openings": []},
    # kitchen (its south wall is the hall's north wall, x 1.2..5.6)
    {"run": [1.2, 7.4, 5.6, 7.4], "openings": []},
    {"run": [5.6, 4.2, 5.6, 7.4], "openings": [opening(6.5, 1.0, 0.9, 2.1, "window", True)]},
    {"run": [1.2, 4.2, 1.2, 7.4], "openings": []},
]

walls, openings = [], []
for wdef in WALLS:
    x0, y0, x1, y1 = wdef["run"]
    walls.append(wdef["run"])
    along_y = abs(x1 - x0) < 1e-6
    for o in wdef["openings"]:
        cx, cy = (x0, o["c"]) if along_y else (o["c"], y0)
        openings.append({"cx": cx, "cy": cy, "w": o["w"], "sill": o["sill"], "head": o["head"],
                         "kind": o["kind"], "rot": o["rot"]})

# ---------------------------------------------------------------- furniture
F = []
def box(name, size, at, mat, rot=0.0):
    F.append({"name": name, "size": [round(v, 4) for v in size], "at": [round(v, 4) for v in at],
              "rot": round(rot, 5), "mat": MI[mat]})

# glass panes + grilles come from the openings (data, not nodes)
for o in openings:
    if o["kind"] != "window":
        continue
    h = o["head"] - o["sill"]
    along_x = o["rot"] == 0.0
    if along_x:
        box("glass", [o["w"], 0.01, h], [o["cx"], o["cy"], o["sill"] + h / 2], "glass_pane")
        n = max(1, round(o["w"] / 0.12))
        for i in range(1, n):
            x = o["cx"] - o["w"] / 2 + i * o["w"] / n
            box("grille", [0.02, 0.02, h], [x, o["cy"], o["sill"] + h / 2], "grille_steel")
        for k in range(1, 3):
            box("grille", [o["w"], 0.02, 0.02], [o["cx"], o["cy"], o["sill"] + k * h / 3], "grille_steel")
    else:
        box("glass", [0.01, o["w"], h], [o["cx"], o["cy"], o["sill"] + h / 2], "glass_pane")
        n = max(1, round(o["w"] / 0.12))
        for i in range(1, n):
            y = o["cy"] - o["w"] / 2 + i * o["w"] / n
            box("grille", [0.02, 0.02, h], [o["cx"], y, o["sill"] + h / 2], "grille_steel")
        for k in range(1, 3):
            box("grille", [0.02, o["w"], 0.02], [o["cx"], o["cy"], o["sill"] + k * h / 3], "grille_steel")

# hall: granite seat by the window, sofas, TV panel, desk corner, beams, pendants
box("granite_seat", [4.8, 0.55, 0.06], [2.5, 0.42, 0.45], "granite")
box("granite_seat_base", [4.7, 0.5, 0.42], [2.5, 0.42, 0.21], "wood_dark")
box("sofa_long_seat", [2.4, 0.85, 0.42], [2.0, 1.15, 0.21], "fabric_blue")
box("sofa_long_back", [2.4, 0.22, 0.45], [2.0, 0.86, 0.64], "fabric_blue")
box("sofa_long_base", [2.3, 0.8, 0.1], [2.0, 1.15, 0.05], "wood_dark")
box("sofa_small_seat", [0.85, 1.4, 0.42], [0.75, 1.95, 0.21], "fabric_blue")
box("sofa_small_back", [0.22, 1.4, 0.45], [0.46, 1.95, 0.64], "fabric_blue")
box("sofa_small_base", [0.8, 1.3, 0.1], [0.75, 1.95, 0.05], "wood_dark")
box("tv_panel", [0.08, 1.8, 2.4], [0.1, 1.6, 1.2], "wood_dark")
box("tv", [0.06, 1.2, 0.7], [0.17, 1.6, 1.3], "black_matte")
box("folding_chair_a", [0.45, 0.45, 0.9], [3.6, 2.1, 0.45], "wood_dark")
box("folding_chair_b", [0.45, 0.45, 0.9], [4.2, 2.1, 0.45], "wood_dark")
box("shoe_shelf_1", [1.0, 0.35, 0.04], [5.1, 0.25, 0.5], "wood_mid")
box("shoe_shelf_2", [1.0, 0.35, 0.04], [5.1, 0.25, 1.0], "wood_mid")
box("doormat", [0.8, 0.5, 0.01], [4.9, 0.35, 0.005], "black_matte")
# desk corner in the hall (east wall, north part)
box("desk_top", [0.6, 1.8, 0.04], [5.25, 3.1, 0.75], "wood_dark")
box("desk_leg_a", [0.55, 0.05, 0.73], [5.25, 2.25, 0.365], "black_matte")
box("desk_leg_b", [0.55, 0.05, 0.73], [5.25, 3.95, 0.365], "black_matte")
box("keyboard", [0.14, 0.44, 0.02], [5.1, 3.0, 0.78], "black_matte")
box("receiver", [0.3, 0.43, 0.15], [5.35, 3.5, 0.85], "black_matte")
box("tv_den", [0.06, 1.1, 0.65], [5.52, 3.1, 1.4], "black_matte")
box("speaker_l", [0.25, 0.2, 0.32], [5.45, 2.4, 1.6], "black_matte")
box("speaker_r", [0.25, 0.2, 0.32], [5.45, 3.8, 1.6], "black_matte")
box("trolley", [0.35, 0.4, 0.6], [5.2, 3.3, 0.3], "fabric_blue")
box("split_ac", [0.9, 0.2, 0.3], [1.4, 4.08, 2.35], "white_plastic")
# beams + pendants (hall ceiling)
for i, y in enumerate([1.0, 2.1, 3.2]):
    box(f"beam_{i}", [5.6, 0.15, 0.2], [2.8, y, 2.7], "wood_dark")
for i, (x, y, z) in enumerate([(1.2, 2.1, 2.0), (2.8, 2.1, 2.05), (4.4, 2.1, 1.95)]):
    box(f"pendant_rattan_{i}", [0.25, 0.25, 0.3], [x, y, z], "rattan")
    box(f"cord_{i}", [0.01, 0.01, 2.8 - z - 0.15], [x, y, (2.8 + z + 0.15) / 2], "black_matte")
for i, (x, y, z) in enumerate([(2.0, 1.0, 1.75), (3.6, 3.2, 2.05)]):
    box(f"pendant_amber_{i}", [0.25, 0.25, 0.25], [x, y, z], "amber")
    box(f"cord_a{i}", [0.01, 0.01, 2.8 - z - 0.125], [x, y, (2.8 + z + 0.125) / 2], "black_matte")
box("ceiling_fan", [1.2, 0.15, 0.02], [4.2, 3.2, 2.5], "steel")
box("ceiling_fan_b", [0.15, 1.2, 0.02], [4.2, 3.2, 2.5], "steel")
box("ceiling_fan_hub", [0.3, 0.3, 0.1], [4.2, 3.2, 2.55], "steel")
# bathroom (not shown in the video: minimal fixtures)
box("wc", [0.4, 0.6, 0.42], [-1.9, 3.85, 0.21], "porcelain")
box("wc_tank", [0.4, 0.18, 0.4], [-1.9, 4.08, 0.62], "porcelain")
box("basin_counter", [0.6, 0.9, 0.85], [-1.85, 2.2, 0.425], "kitchen_white")
box("basin", [0.4, 0.5, 0.12], [-1.85, 2.2, 0.91], "porcelain")
box("shower_tray", [0.9, 0.9, 0.08], [-0.55, 3.7, 0.04], "porcelain")
box("mirror", [0.02, 0.7, 0.9], [-2.13, 2.2, 1.6], "steel")
# bedroom
box("bed", [2.0, 1.6, 0.45], [7.4, 1.7, 0.225], "bed_white")
box("bed_cover", [1.3, 1.5, 0.03], [7.05, 1.7, 0.465], "bed_navy")
box("pillow_a", [0.5, 0.6, 0.12], [8.2, 1.3, 0.52], "bed_white")
box("pillow_b", [0.5, 0.6, 0.12], [8.2, 2.1, 0.52], "bed_white")
box("wardrobe", [0.6, 1.4, 2.1], [8.65, 3.3, 1.05], "wood_dark")
box("bedside", [0.45, 0.45, 0.5], [8.3, 0.95, 0.25], "wood_mid")
# kitchen: 3.8 m run measured, hood, fridge, window beside the fridge, dining
box("kit_lower_run", [3.8, 0.6, 0.85], [3.2, 7.05, 0.425], "kitchen_white")
box("kit_counter", [3.9, 0.65, 0.04], [3.2, 7.05, 0.87], "counter_black")
box("kit_backsplash", [3.9, 0.02, 0.6], [3.2, 7.33, 1.2], "backsplash_black")
box("kit_uppers", [2.6, 0.35, 0.7], [2.6, 7.2, 1.9], "kitchen_white")
box("hood", [0.6, 0.5, 0.4], [3.3, 7.1, 1.75], "steel")
box("cooktop", [0.6, 0.5, 0.02], [3.3, 7.05, 0.9], "black_matte")
box("fridge", [0.7, 0.75, 1.75], [5.15, 7.0, 0.875], "fridge_grey")
box("cutting_board", [0.4, 0.3, 0.02], [1.7, 7.0, 0.9], "wood_mid")
box("dining_table", [1.2, 0.8, 0.04], [2.3, 5.4, 0.75], "wood_dark")
for i, (x, y) in enumerate([(1.75, 5.05), (2.85, 5.05), (1.75, 5.75), (2.85, 5.75)]):
    box(f"table_leg_{i}", [0.06, 0.06, 0.73], [x, y, 0.365], "wood_dark")
for i, (x, y) in enumerate([(2.3, 4.75), (2.3, 6.05), (1.6, 5.4), (3.0, 5.4)]):
    box(f"chair_{i}", [0.45, 0.45, 0.9], [x, y, 0.45], "fabric_check")
box("roti_board", [0.35, 0.35, 0.02], [2.1, 5.4, 0.78], "wood_mid")
box("side_unit", [0.5, 0.4, 0.35], [1.5, 6.6, 0.17], "wood_dark")
box("toaster_oven", [0.45, 0.3, 0.25], [1.5, 6.6, 0.47], "steel")
box("knife_strip", [0.4, 0.02, 0.04], [1.7, 7.32, 1.5], "black_matte")
box("sink", [0.5, 0.4, 0.02], [4.3, 7.05, 0.88], "steel")

plan = {
    "wall_height": H, "wall_thickness": T,
    "materials": [{"name": n, "rgb": rgb, "rough": r, "metal": m, **extra} for n, rgb, r, m, extra in MATERIALS],
    "walls": walls, "openings": openings,
    "rooms": [{"name": r["name"], "rect": r["rect"], "mat": MI[r["floor"]]} for r in rooms],
    "furniture": F,
    "lights": [
        {"name": "Sun", "type": "SUN", "at": [2.8, -3.0, 4.0], "target": [2.6, 2.0, 0.5], "energy": 3.5, "angle": 0.03, "color": [1.0, 0.94, 0.86]},
        {"name": "WindowLight", "type": "AREA", "at": [1.8, -0.5, 1.6], "target": [1.8, 2.5, 0.8], "energy": 520, "size": 3.2, "color": [1.0, 0.95, 0.88]},
        {"name": "BedroomWindowLight", "type": "AREA", "at": [9.5, 2.4, 1.6], "target": [7.5, 2.4, 0.8], "energy": 160, "size": 1.2, "color": [1.0, 0.95, 0.88]},
        {"name": "KitchenWindowLight", "type": "AREA", "at": [6.1, 6.5, 1.6], "target": [4.0, 6.5, 0.8], "energy": 200, "size": 1.0, "color": [1.0, 0.95, 0.88]},
        {"name": "HallLight", "type": "POINT", "at": [2.8, 2.1, 2.5], "energy": 60, "color": [1.0, 0.85, 0.65], "radius": 0.15},
        {"name": "KitchenLight", "type": "POINT", "at": [3.4, 5.8, 2.5], "energy": 80, "color": [1.0, 0.9, 0.75], "radius": 0.2},
        {"name": "BathLight", "type": "POINT", "at": [-1.1, 2.8, 2.5], "energy": 40, "color": [1.0, 0.95, 0.9], "radius": 0.15},
        {"name": "BedroomLight", "type": "POINT", "at": [7.3, 2.4, 2.5], "energy": 50, "color": [1.0, 0.88, 0.7], "radius": 0.15},
    ],
    "cameras": [
        {"name": "Cam_from_kitchen", "at": [3.6, 4.0, 1.4], "target": [2.2, 0.6, 0.9]},
        {"name": "Cam_from_entrance", "at": [4.9, 0.5, 1.4], "target": [3.6, 4.2, 1.2]},
        {"name": "Cam_kitchen", "at": [1.6, 4.6, 1.4], "target": [4.8, 7.0, 1.0]},
        {"name": "Cam_bedroom", "at": [5.9, 1.6, 1.4], "target": [8.0, 2.4, 0.9]},
    ],
}
print(json.dumps(plan, indent=1))
