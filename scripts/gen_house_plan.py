"""gen_house_plan.py — the house plan as code (layout from the 1 fps
walkthrough read + VGGT room measurements: corridor 1.5 m wide /
2.3 m ceiling, kitchen run 3.8 m, dining zone 2.7 m).

Axes: x east, y north, origin at the entrance hall's SW corner.
  entrance hall 0..5.5 x 0..3      living 0..5.5 x 3..7 (window wall N)
  corridor 5.5..7.0 x 0..7 (ends in the kitchen)   bedroom 7..10.3 x 0..3
  den 7..10.2 x 3..6.5 (door on the corridor)      kitchen+dining 5.5..9.5 x 7..10.2
Run: python gen_house_plan.py > vault/house_plan.json
"""
import json

CEIL = 2.8
door = lambda c, w=0.9: {"kind": "door", "center": c, "width": w, "sill": 0.0, "head": 2.1}
window = lambda c, w=1.2, s=0.9, h=2.1: {"kind": "window", "center": c, "width": w, "sill": s, "head": h}
H = lambda name, a, b, at, op=(): {"name": name, "horiz": True, "a": a, "b": b, "at": at, "openings": list(op)}
V = lambda name, a, b, at, op=(): {"name": name, "horiz": False, "a": a, "b": b, "at": at, "openings": list(op)}

plan = {
    "ceiling": CEIL, "world_strength": 0.55, "exposure": -0.35,
    "materials": {
        "marble_floor": {"rgb": [0.86, 0.85, 0.84], "rough": 0.12},
        "wood_floor": {"rgb": [0.42, 0.28, 0.17], "rough": 0.35},
        "wall_white": {"rgb": [0.90, 0.87, 0.82], "rough": 0.7},
        "wall_cream": {"rgb": [0.88, 0.83, 0.74], "rough": 0.7},
        "ceiling_white": {"rgb": [0.95, 0.94, 0.92], "rough": 0.8},
        "wood_dark": {"rgb": [0.16, 0.09, 0.05], "rough": 0.45},
        "wood_mid": {"rgb": [0.30, 0.18, 0.10], "rough": 0.5},
        "fabric_blue": {"rgb": [0.20, 0.31, 0.50], "rough": 0.9},
        "fabric_check": {"rgb": [0.50, 0.68, 0.85], "rough": 0.9},
        "kitchen_white": {"rgb": [0.94, 0.94, 0.94], "rough": 0.35},
        "counter_black": {"rgb": [0.03, 0.03, 0.03], "rough": 0.3},
        "fridge_grey": {"rgb": [0.55, 0.56, 0.57], "rough": 0.3, "metal": 0.8},
        "steel": {"rgb": [0.6, 0.6, 0.6], "rough": 0.35, "metal": 1.0},
        "grille_steel": {"rgb": [0.10, 0.10, 0.10], "rough": 0.5, "metal": 0.8},
        "black_matte": {"rgb": [0.04, 0.04, 0.04], "rough": 0.6},
        "glass_pane": {"rgb": [0.85, 0.9, 0.95], "rough": 0.05, "alpha": 0.25, "transmission": 0.9},
        "granite": {"rgb": [0.35, 0.34, 0.33], "rough": 0.25},
        "rattan": {"rgb": [0.65, 0.50, 0.30], "rough": 0.8},
        "amber": {"rgb": [0.85, 0.45, 0.10], "rough": 0.4, "emission": [1.0, 0.55, 0.15], "emission_strength": 6},
        "daybed_blue": {"rgb": [0.18, 0.30, 0.60], "rough": 0.9},
        "bed_white": {"rgb": [0.92, 0.92, 0.94], "rough": 0.9},
        "bed_navy": {"rgb": [0.08, 0.10, 0.25], "rough": 0.9},
        "cloth_pink": {"rgb": [0.92, 0.60, 0.66], "rough": 0.9},
        "white_plastic": {"rgb": [0.92, 0.92, 0.92], "rough": 0.4},
    },
    "rooms": [
        {"name": "hall", "x0": 0.0, "y0": 0.0, "x1": 5.5, "y1": 3.0, "floor": "marble_floor"},
        {"name": "living", "x0": 0.0, "y0": 3.0, "x1": 5.5, "y1": 7.0, "floor": "marble_floor"},
        {"name": "corridor", "x0": 5.5, "y0": 0.0, "x1": 7.0, "y1": 7.0, "floor": "marble_floor", "wall_mat": "wall_cream"},
        {"name": "bedroom", "x0": 7.0, "y0": 0.0, "x1": 10.3, "y1": 3.0, "floor": "marble_floor"},
        {"name": "den", "x0": 7.0, "y0": 3.0, "x1": 10.2, "y1": 6.5, "floor": "wood_floor"},
        {"name": "kitchen", "x0": 5.5, "y0": 7.0, "x1": 9.5, "y1": 10.2, "floor": "marble_floor"},
    ],
    "walls": [
        # entrance hall
        H("W_hall_S", 0.0, 5.5, 0.0, [door(1.5)]),
        V("W_hall_W", 0.0, 3.0, 0.0),
        H("W_hall_N", 0.0, 5.5, 3.0, [door(1.5)]),            # hall -> living
        # living room
        V("W_living_W", 3.0, 7.0, 0.0),
        H("W_living_N", 0.0, 5.5, 7.0, [window(1.4, 2.2, 0.75, 2.25), window(4.0, 2.2, 0.75, 2.25)]),
        V("W_living_E", 3.0, 7.0, 5.5, [door(4.6)]),          # living -> corridor
        # corridor (1.5 wide, measured): west wall = living's east wall above y=3
        V("W_corr_W", 0.0, 3.0, 5.5, [door(1.5)]),            # hall -> corridor
        V("W_corr_E", 0.0, 7.0, 7.0, [door(1.5), door(4.75)]),  # bedroom, den
        # bedroom
        H("W_bed_S", 7.0, 10.3, 0.0),
        V("W_bed_E", 0.0, 3.0, 10.3, [window(1.5)]),
        H("W_bed_N", 7.0, 10.3, 3.0),
        # den
        H("W_den_S", 7.0, 10.2, 3.0),
        V("W_den_E", 3.0, 6.5, 10.2, [window(4.75, 1.4)]),
        H("W_den_N", 7.0, 10.2, 6.5),
        # kitchen + dining (open); corridor opens into it
        H("W_kit_S", 5.5, 9.5, 7.0, [door(6.25, 1.2)]),
        V("W_kit_W", 7.0, 10.2, 5.5),
        H("W_kit_N", 5.5, 9.5, 10.2),
        V("W_kit_E", 7.0, 10.2, 9.5, [window(8.6, 1.0)]),
    ],
    "furniture": [
        # living room
        {"name": "sofa_long", "material": "fabric_blue", "parts": [
            {"size": [2.4, 0.85, 0.42], "at": [2.0, 5.9, 0.21]}, {"size": [2.4, 0.25, 0.45], "at": [2.0, 6.2, 0.64]}]},
        {"name": "sofa_short", "material": "fabric_blue", "parts": [
            {"size": [0.85, 1.5, 0.42], "at": [3.6, 5.0, 0.21]}, {"size": [0.25, 1.5, 0.45], "at": [3.9, 5.0, 0.64]}]},
        {"name": "tv_panel", "material": "wood_dark", "size": [0.08, 1.8, 2.4], "at": [0.06, 4.6, 1.2]},
        {"name": "tv", "material": "black_matte", "size": [0.06, 1.2, 0.7], "at": [0.13, 4.6, 1.3]},
        {"name": "folding_chair_a", "material": "wood_dark", "parts": [
            {"size": [0.45, 0.45, 0.04], "at": [3.0, 4.2, 0.45]}, {"size": [0.45, 0.04, 0.5], "at": [3.0, 4.4, 0.7]}]},
        {"name": "folding_chair_b", "material": "wood_dark", "parts": [
            {"size": [0.45, 0.45, 0.04], "at": [3.7, 4.2, 0.45]}, {"size": [0.45, 0.04, 0.5], "at": [3.7, 4.4, 0.7]}]},
        {"name": "window_counter", "material": "granite", "size": [4.6, 0.5, 0.05], "at": [2.7, 6.7, 0.75]},
        {"name": "window_counter_base", "material": "wood_mid", "size": [4.6, 0.45, 0.72], "at": [2.7, 6.72, 0.36]},
        # ceiling: dark wood beams + pendants
        {"name": "beam_1", "material": "wood_dark", "size": [5.5, 0.15, 0.2], "at": [2.75, 4.0, 2.7]},
        {"name": "beam_2", "material": "wood_dark", "size": [5.5, 0.15, 0.2], "at": [2.75, 5.2, 2.7]},
        {"name": "beam_3", "material": "wood_dark", "size": [5.5, 0.15, 0.2], "at": [2.75, 6.4, 2.7]},
        {"name": "pendant_rattan_1", "material": "rattan", "size": [0.25, 0.25, 0.3], "at": [1.2, 5.2, 2.0]},
        {"name": "pendant_rattan_2", "material": "rattan", "size": [0.25, 0.25, 0.3], "at": [2.6, 5.2, 2.05]},
        {"name": "pendant_rattan_3", "material": "rattan", "size": [0.25, 0.25, 0.3], "at": [4.0, 5.2, 1.95]},
        {"name": "pendant_amber_1", "material": "amber", "size": [0.25, 0.25, 0.25], "at": [1.9, 4.0, 1.75]},
        {"name": "pendant_amber_2", "material": "amber", "size": [0.25, 0.25, 0.25], "at": [3.3, 6.4, 2.05]},
        {"name": "cord_1", "material": "black_matte", "size": [0.01, 0.01, 0.65], "at": [1.2, 5.2, 2.45]},
        {"name": "cord_2", "material": "black_matte", "size": [0.01, 0.01, 0.6], "at": [2.6, 5.2, 2.42]},
        {"name": "cord_3", "material": "black_matte", "size": [0.01, 0.01, 0.7], "at": [4.0, 5.2, 2.4]},
        {"name": "cord_4", "material": "black_matte", "size": [0.01, 0.01, 0.9], "at": [1.9, 4.0, 2.35]},
        {"name": "cord_5", "material": "black_matte", "size": [0.01, 0.01, 0.6], "at": [3.3, 6.4, 2.45]},
        {"name": "split_ac", "material": "white_plastic", "size": [0.9, 0.2, 0.3], "at": [2.0, 3.15, 2.35]},
        # entrance hall
        {"name": "shoe_shelf_1", "material": "wood_mid", "size": [1.2, 0.35, 0.04], "at": [0.6, 2.8, 0.5]},
        {"name": "shoe_shelf_2", "material": "wood_mid", "size": [1.2, 0.35, 0.04], "at": [0.6, 2.8, 1.0]},
        {"name": "white_drawer_unit", "material": "white_plastic", "size": [0.5, 0.45, 0.9], "at": [2.3, 2.75, 0.45]},
        {"name": "doormat", "material": "black_matte", "size": [0.8, 0.5, 0.01], "at": [1.5, 3.3, 0.005]},
        {"name": "shelf_tower", "material": "wood_dark", "size": [0.5, 0.4, 1.9], "at": [4.6, 0.3, 0.95]},
        {"name": "hall_cabinet", "material": "wood_dark", "size": [0.6, 0.45, 1.9], "at": [0.35, 2.72, 0.95]},
        # corridor
        {"name": "corr_chair", "material": "wood_dark", "size": [0.45, 0.45, 0.9], "at": [5.75, 2.0, 0.45]},
        {"name": "corr_ceiling_slab", "material": "ceiling_white", "size": [1.5, 7.0, 0.05], "at": [6.25, 3.5, 2.325]},
        {"name": "doormat_corr", "material": "black_matte", "size": [0.6, 0.4, 0.01], "at": [6.25, 6.6, 0.005]},
        # den (x 7..10.2, y 3..6.5)
        {"name": "daybed", "material": "daybed_blue", "parts": [
            {"size": [1.9, 0.9, 0.4], "at": [8.1, 3.5, 0.2]}, {"size": [1.9, 0.9, 0.12], "at": [8.1, 3.5, 0.46]}]},
        {"name": "slat_chair", "material": "wood_mid", "size": [0.45, 0.45, 0.9], "at": [7.5, 5.8, 0.45]},
        {"name": "desk", "material": "wood_dark", "parts": [
            {"size": [1.8, 0.6, 0.04], "at": [9.1, 6.15, 0.75]}, {"size": [0.05, 0.55, 0.73], "at": [8.25, 6.15, 0.365]},
            {"size": [0.05, 0.55, 0.73], "at": [9.95, 6.15, 0.365]}]},
        {"name": "keyboard", "material": "black_matte", "size": [0.44, 0.14, 0.02], "at": [9.0, 5.95, 0.78]},
        {"name": "receiver", "material": "black_matte", "size": [0.43, 0.3, 0.15], "at": [9.6, 6.25, 0.85]},
        {"name": "trolley", "material": "fabric_blue", "size": [0.4, 0.35, 0.6], "at": [9.1, 6.2, 0.3]},
        {"name": "tv_den", "material": "black_matte", "size": [1.1, 0.06, 0.65], "at": [9.1, 6.42, 1.4]},
        {"name": "speaker_l", "material": "black_matte", "size": [0.2, 0.25, 0.32], "at": [8.4, 6.42, 1.6]},
        {"name": "speaker_r", "material": "black_matte", "size": [0.2, 0.25, 0.32], "at": [9.8, 6.42, 1.6]},
        {"name": "cabinet_den", "material": "wood_mid", "size": [0.6, 0.45, 1.9], "at": [9.9, 3.4, 0.95]},
        {"name": "window_bench", "material": "wood_mid", "size": [0.4, 1.2, 0.45], "at": [9.9, 4.75, 0.225]},
        {"name": "cloth_pink_den", "material": "cloth_pink", "size": [0.02, 1.3, 1.1], "at": [10.1, 4.75, 1.5]},
        {"name": "backpack", "material": "fabric_blue", "size": [0.2, 0.3, 0.45], "at": [9.9, 4.4, 0.68]},
        {"name": "ceiling_fan", "material": "steel", "parts": [
            {"size": [0.3, 0.3, 0.1], "at": [8.6, 5.0, 2.55]}, {"size": [1.2, 0.15, 0.02], "at": [8.6, 5.0, 2.5]},
            {"size": [0.15, 1.2, 0.02], "at": [8.6, 5.0, 2.5]}]},
        # bedroom (x 7..10.3, y 0..3)
        {"name": "bed", "material": "bed_white", "parts": [
            {"size": [2.0, 1.6, 0.45], "at": [8.4, 1.0, 0.225]}, {"size": [1.9, 1.5, 0.08], "at": [8.4, 1.0, 0.49]}]},
        {"name": "bed_cover", "material": "bed_navy", "size": [1.3, 1.5, 0.03], "at": [8.05, 1.0, 0.545]},
        {"name": "wardrobe", "material": "wood_dark", "size": [1.2, 0.55, 2.1], "at": [9.1, 2.7, 1.05]},
        # kitchen + dining (x 5.5..9.5, y 7..10.2): counter run 3.8 m measured
        {"name": "kit_lower_run", "material": "kitchen_white", "size": [3.8, 0.6, 0.85], "at": [7.4, 9.85, 0.425]},
        {"name": "kit_counter", "material": "counter_black", "size": [3.9, 0.65, 0.04], "at": [7.4, 9.85, 0.87]},
        {"name": "kit_backsplash", "material": "counter_black", "size": [3.9, 0.02, 0.6], "at": [7.4, 10.17, 1.2]},
        {"name": "kit_uppers", "material": "kitchen_white", "size": [3.0, 0.35, 0.7], "at": [7.0, 9.98, 1.9]},
        {"name": "hood", "material": "steel", "size": [0.6, 0.5, 0.4], "at": [7.4, 9.9, 1.75]},
        {"name": "cooktop", "material": "black_matte", "size": [0.6, 0.5, 0.02], "at": [7.4, 9.85, 0.9]},
        {"name": "fridge", "material": "fridge_grey", "size": [0.7, 0.75, 1.75], "at": [9.05, 9.8, 0.875]},
        {"name": "cutting_board", "material": "wood_mid", "size": [0.4, 0.3, 0.02], "at": [6.1, 9.8, 0.9]},
        {"name": "dining_table", "material": "wood_dark", "parts": [
            {"size": [1.2, 0.8, 0.04], "at": [7.3, 8.1, 0.75]}, {"size": [0.06, 0.06, 0.73], "at": [6.75, 7.75, 0.365]},
            {"size": [0.06, 0.06, 0.73], "at": [7.85, 7.75, 0.365]}, {"size": [0.06, 0.06, 0.73], "at": [6.75, 8.45, 0.365]},
            {"size": [0.06, 0.06, 0.73], "at": [7.85, 8.45, 0.365]}]},
        {"name": "chair_1", "material": "fabric_check", "size": [0.45, 0.45, 0.9], "at": [7.3, 7.45, 0.45]},
        {"name": "chair_2", "material": "fabric_check", "size": [0.45, 0.45, 0.9], "at": [7.3, 8.75, 0.45]},
        {"name": "chair_3", "material": "fabric_check", "size": [0.45, 0.45, 0.9], "at": [6.5, 8.1, 0.45]},
        {"name": "chair_4", "material": "fabric_check", "size": [0.45, 0.45, 0.9], "at": [8.1, 8.1, 0.45]},
        {"name": "roti_board", "material": "wood_mid", "size": [0.35, 0.35, 0.02], "at": [7.1, 8.1, 0.78]},
        {"name": "side_unit", "material": "wood_dark", "size": [0.5, 0.4, 0.35], "at": [9.2, 8.1, 0.17]},
        {"name": "toaster_oven", "material": "steel", "size": [0.45, 0.3, 0.25], "at": [9.2, 8.1, 0.45]},
        {"name": "knife_strip_1", "material": "black_matte", "size": [0.4, 0.02, 0.04], "at": [6.4, 10.17, 1.5]},
        {"name": "knife_strip_2", "material": "black_matte", "size": [0.4, 0.02, 0.04], "at": [6.4, 10.17, 1.35]},
    ],
    "lights": [
        {"name": "Sun", "type": "SUN", "at": [2.75, 9.0, 4.0], "target": [2.5, 5.0, 0.5], "energy": 3.5, "angle": 0.03, "color": [1.0, 0.94, 0.86]},
        {"name": "WindowLight", "type": "AREA", "at": [2.75, 7.6, 1.6], "target": [2.75, 4.5, 0.8], "energy": 520, "size": 4.8, "color": [1.0, 0.95, 0.88]},
        {"name": "DenWindowLight", "type": "AREA", "at": [10.8, 4.75, 1.6], "target": [8.5, 4.75, 0.8], "energy": 160, "size": 1.4, "color": [1.0, 0.95, 0.88]},
        {"name": "KitchenWindowLight", "type": "AREA", "at": [10.1, 8.6, 1.6], "target": [8.0, 8.6, 0.8], "energy": 220, "size": 1.0},
        {"name": "BedroomWindowLight", "type": "AREA", "at": [10.9, 1.5, 1.6], "target": [8.5, 1.5, 0.8], "energy": 180, "size": 1.2},
        {"name": "HallLight", "type": "POINT", "at": [2.75, 1.5, 2.6], "energy": 60, "color": [1.0, 0.85, 0.65], "radius": 0.15},
        {"name": "CorridorLight", "type": "POINT", "at": [6.25, 3.5, 2.2], "energy": 40, "color": [1.0, 0.85, 0.65], "radius": 0.15},
        {"name": "KitchenLight", "type": "POINT", "at": [7.5, 8.6, 2.6], "energy": 80, "color": [1.0, 0.9, 0.75], "radius": 0.2},
        {"name": "PendantWarm", "type": "POINT", "at": [1.9, 4.0, 1.75], "energy": 40, "color": [1.0, 0.6, 0.25], "radius": 0.12},
    ],
}
for w in plan["walls"]:
    if w["name"].startswith("W_corr"):
        w["material"] = "wall_cream"
print(json.dumps(plan, indent=1))
