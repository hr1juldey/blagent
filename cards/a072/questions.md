## turn 1
Q: You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER "why" | STANDARD | DERIVED.
Asset: cloth_cotton_peach_hanging_400 (a cloth). Id a072.
Slots: body
Form: parts separated by ' ; ': box NAME at X Y Z size SX SY SZ | stick NAME at X Y Z tilt DX DY DZ r R len L | rev NAME at X Y Z profile r z r z ... | row NAME xN at X Y Z step DX DY DZ size SX SY SZ
Example: box body at 0 0 400 size 400 10 800 OWNER "dusty peach cloth on the line: 400 wide, 800 long"
Bounds to meet (the whole asset, handle included): bounds 400 10 800. The body's own height is the top z of its profile, never the asset's height.
A: box body at 0 0 400 size 400 10 800 OWNER "peach cotton panel hangs flat: 400 wide, 800 long, 10 thick (a flat cloth, not a slab)"
