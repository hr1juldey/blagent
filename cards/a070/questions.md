## turn 1
Q: You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER "why" | STANDARD | DERIVED.
Asset: cloth_cotton_red_floral_700 (a cloth). Id a070.
Slots: body
Form: parts separated by ' ; ': box NAME at X Y Z size SX SY SZ | stick NAME at X Y Z tilt DX DY DZ r R len L | rev NAME at X Y Z profile r z r z ... | row NAME xN at X Y Z step DX DY DZ size SX SY SZ
Example: box body at 0 0 550 size 700 10 1100 OWNER "red cloth with a white floral motif, on the line at the back wall: 700 wide, 1100 long, hangs folded over the line"
Bounds to meet (the whole asset, handle included): bounds 700 10 1100. The body's own height is the top z of its profile, never the asset's height.
A: box body at 0 0 550 size 700 10 1100 OWNER "red cotton cloth with white floral motif, hung folded over the line at the back wall: 700 wide, 1100 long, drapes down the line"
