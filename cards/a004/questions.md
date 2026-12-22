## turn 1
Q: You build ONE 3D asset. Answer ONE line, in the exact form. Every value carries its source: OWNER "why" | STANDARD | DERIVED.
Asset: basin_enamel_darkred_360 (a basin). Id a004.
Slots: profile | wall | lip
Form: profile <r z r z ...> wall <n> lip <n>  (a closed outline: start on the axis at the recessed centre, out to the foot ring at z 0, up the outside, over the lip, down the inside, back to the axis)
Example: profile 0 0 120 0 150 100 180 104 184 118 180 122 172 104 146 6 0 6 0 0 OWNER "basin 360 by 120; FIX: top lip softened to a wide shallow roll (z 104 to 122) so the rim reads as a soft enamel bead, not a sharp 3D edge; the foot ring and the bottom stay sharp" wall 6 rim 4 STANDARD
Bounds to meet (the whole asset, handle included): parts 1 | bounds 368 368 122 | faces 800 1400. The body's own height is the top z of its profile, never the asset's height.
A: profile 0 0 150 0 160 40 180 90 184 110 180 122 176 110 172 90 146 40 140 8 0 8 0 0 OWNER "basin 360 dark red enamel; FIX: top lip eased to a wide shallow bead (z 110 to 122) so the rim reads as a soft enamel roll, not a sharp 3D edge; foot ring and bottom stay sharp" wall 6 lip 4 STANDARD
