"""Build the wall with door + windows through blagent's BakuLane."""
import json
import sys

sys.path.insert(0, "src")
from blagent.engine.lanes import BakuLane  # noqa: E402

lane = BakuLane(session="blagent1")
code = open("vault/wall_windows.js").read()
r = lane.script(code, root="/home/riju279/Documents/code/blagent/vault")
print("script:", json.dumps(r["result"]), "ms:", r["elapsed_ms"])
ov = lane.overlaps(["H_Wall", "H_Glass", "H_Glass.001"])
print("exact overlaps:", ov)
st = lane.review_frame(
    "/home/riju279/Documents/code/blagent/vault/look_wall.png",
    camera="BalconyCam")
print("review luma:", st["mean_luma"])
lane.contact_sheet(
    "/home/riju279/Documents/code/blagent/vault/look_wall_sheet.png",
    [{"location": [3, 1.5, 1.6], "target": [3, 6, 1.5]},
     {"location": [3, 10, 1.6], "target": [3, 6, 1.5]},
     {"location": [11, -6, 6], "target": [8, 4, 1]},
     {"location": [14, 5, 2.5], "target": [14, 0.6, 0.7]}])
print("sheet written")
lane.save("/home/riju279/Documents/code/blagent/vault/"
          "audioroom_baku.blend")
print("saved")
