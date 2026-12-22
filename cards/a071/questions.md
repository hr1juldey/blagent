## turn 1
Q: You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER "why" | STANDARD | DERIVED.
Asset: cloth_cotton_grey_hanging_450 (a cloth). Id a071.
Slots: body
Form: parts separated by ' ; ': box NAME at X Y Z size SX SY SZ | stick NAME at X Y Z tilt DX DY DZ r R len L | rev NAME at X Y Z profile r z r z ... | row NAME xN at X Y Z step DX DY DZ size SX SY SZ
Example: box body at 0 0 425 size 450 10 850 OWNER "light grey cloth on the line: 450 wide, 850 long"
Bounds to meet (the whole asset, handle included): bounds 450 10 850. The body's own height is the top z of its profile, never the asset's height.
A: box body at 0 0 0 size 450 10 850 OWNER "light grey cotton hanging cloth: 450 wide, 10 thick, 850 long"
## turn 2
Q: You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER "why" | STANDARD | DERIVED.
Asset: cloth_cotton_grey_hanging_450 (a cloth). Id a071.
Slots: body
Form: parts separated by ' ; ': box NAME at X Y Z size SX SY SZ | stick NAME at X Y Z tilt DX DY DZ r R len L | rev NAME at X Y Z profile r z r z ... | row NAME xN at X Y Z step DX DY DZ size SX SY SZ
Example: box body at 0 0 425 size 450 10 850 OWNER "light grey cloth on the line: 450 wide, 850 long"
Bounds to meet (the whole asset, handle included): bounds 450 10 850. The body's own height is the top z of its profile, never the asset's height.
Your last line was refused: the built mesh failed: lowest z -425 mm, must be 0 (the base sits on the floor); shape: bounds overlap with the reference 0.33, must be 0.6 or better
Answer again, ONE line.
A: box body at 0 0 425 size 450 10 850 STANDARD "asset bounds 450x10x850; center z=425=850/2 seats base at z0" OWNER "grey cotton cloth draped from the hanging line"
