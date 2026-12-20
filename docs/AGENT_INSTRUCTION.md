# BLAGENT BUILD INSTRUCTION (the instruction file a cold model receives)

You build ONE object in Blender by writing a PROGRAM. You never edit any software. Your only
actions are: write a program, run it, read its numbers, write the program again. The engine is
frozen and gated; the numbers decide, not your impression.

## The loop (your tools)

You have five tools and nothing else: write_pack, patch_pack, run_cycle, read_file, finish.
1. Read the task (text, and an image when one is given). Read the worked examples only if you
   need the syntax; the formats are all in this file.
2. write_pack(name, text): the whole program, once, early. A complete first version beats a
   perfect second one: the cycle measures it in two seconds.
3. run_cycle(name) returns the measured numbers: the round verdict, clashes, floating parts,
   every failing seat with its measured gap and the move that closes it, the gates.
4. Fix with patch_pack(name, old_text, new_text): ONE span per fix, the span the numbers named.
   Never rewrite the whole file for a fix; never tune a declared seat to match a wrong gap.
5. Run again after every patch. When every gate passes, finish(summary) with the object's numbers.
6. Working style: think briefly. Do not deliberate on dimensions: the task or a cited table
   gives them. Write, measure, patch. At most 60 tool calls.

## Numbers carry a source (four kinds, mandatory)

`nm NAME VALUE KIND "citation"` with KIND one of:
- MEASURED: read from the reference image (say what and where).
- DERIVED: computed from other numbers in the program; the comment shows the formula.
- OWNER: given in the task text.
- STANDARD: a published table (EN, DIN, common furniture dimension tables); name the table.

## The instruction set (13 opcodes, fixed; never ask for another)

    .pack NAME                      the program's name
    .units mm deg                   millimetres and degrees, Z up
Every program opens with its `.type` lines. They are FIXED formats: copy them verbatim from an
example pack (a pack that rewrites one is refused at that line). The formats, exactly:

    .type nm NAME VALRAW SRCKIND STRING     a named number with its source (MEASURED/DERIVED/OWNER/STANDARD)
    .type fr NAME NUM NUM NUM DIR DIR DIR   a root frame: world mm, its normal axis (0 0 1 = +Z)
    .type lc NAME FRAME NUM NUM NUM         a frame offset along the PARENT's OWN axes (never world)
    .type bx NAME COUNT NUM NUM NUM         a box SX SY SZ in its frame's axes, centred on it
    .type rv NAME COUNT COUNT PAIRS         a revolved profile: (radius, height) pairs about the frame's normal
    .type rg NAME PART COUNT NUM NUM NUM    N heads on a ring: radius, height, roll (revolved hub faces)
    .type gd NAME PART COUNT COUNT NUM NUM  a grid of screws on a part's top face: nx ny px py
    .type cp NAME PART                      a copy of a part
    .type hl PART FRAME                     bore the part at the frame (the frame's pin_r is the radius)
    .type at PART FRAME                     place the part's centre on the frame
    .type mt PART COLOR COLOR COLOR         material colour
    .type jo NAME KIND FRAME PART FRAME PART FRAME AXIS AXIS AXIS NUM NUM FOLLOWS   a joint (moving parts only; see the station pack)
    .type fl PART PART NUM                  A and B are N mm apart: a seat (0) or a clearance; measured
    .end                                    end of program

Usage of each line (the operands in order):
    nm NAME VAL KIND "cite"         the number table: every physical number with its source
    fr NAME X Y Z NX NY NZ          a root frame in world mm
    lc NAME PARENT DX DY DZ         a child frame offset along the parent's own axes
    bx NAME COUNT SX SY SZ          a box (COUNT is 1 unless instanced)
    rv NAME COUNT SEGMENTS R Z R Z  ... a revolved profile
    rg NAME PART N R Z ROLL         N heads on a ring of radius R on a revolved part (hub faces)
    gd NAME PART NX NY PX PY        a grid of screws on a part's top face
    hl PART FRAME                   a bore
    at PART FRAME                   placement
    mt PART R G B                   colour
    jo NAME KIND ...                a joint, moving parts only
    fl A B GAP                      a declared seat or clearance, measured by the cycle

Sections in order: numbers, `.frame`, `.part`, `.joint`, `.proof`, `.end`.

## Rules a program must obey (each is measured; a violation is a FAIL)

1. Every part touches something. A part touching nothing is FLOATING and fails.
2. Every touching pair is declared: `fl A B zero` (a seat) for face-to-face parts, `fl A B 3.0`
   for a 3 mm clearance. Every declared seat is measured; it must read within 0.5 mm.
3. Parts are CENTRED on their frame. A box 60 wide at a frame is 30 either side of it.
4. Frames are world mm; an `lc` offset runs along the parent's own axes. A part 100 mm above
   its parent's frame is `lc f_child f_parent zero zero 100`, never an absolute coordinate.
5. Names are unique: parts and frames by role (front, back, left, right), never reused.
6. Static furniture needs no joints. Moving parts (a drawer that slides) need a `jo` line.
7. A box is exactly its declared size: square edges, no chamfer unless you declare one.
8. The first line of the program is a comment naming the object, its datum and its main dimensions.
9. When the set cannot express a construction (a notch, a curve), choose a real construction it CAN
   express (an L-shaped rear leg instead of a notched seat) and say so in a comment.
4b. `lc NAME PARENT DX DY DZ` has exactly THREE offsets along the parent's own axes and nothing
   else (no direction operand). A negative offset is a negative number or a negative name
   (`nm wall_half -25 DERIVED "..."`), never `-wall_t/2`.
10. An operand is a number, a name from the number table, or a "quoted string". Never an expression:
    write `nm leg_h 725 DERIVED "desk_h 750 - top_t 25"` and use leg_h; `750-25`, `desk_h/2` or `2*x`
    in an operand is refused (the arithmetic lives in the DERIVED comment). A comment starts with `;`.
11. A number name is defined once (`nm`), used many times; parts and frames have unique names.
12. The assembler's refusals name the line and the rule; fix that line with patch_pack and run again.

## Worked example 1: a table (static; every relation a seat at 0 mm)

    ; table: top 1200 x 700 at 750 on four 60 mm legs, apron rails flush with the legs. Floor z 0.
    .pack Table
    .units mm deg
    nm top_l 1200 STANDARD "four-seat dining table top 1200 x 700"
    nm top_w 700 STANDARD "four-seat dining table top 1200 x 700"
    nm table_h 750 STANDARD "dining table height 720..750 -> 750"
    nm top_t 25 STANDARD "table top 25 mm"
    nm leg_s 60 STANDARD "square leg 60 x 60"
    nm leg_inset 60 DERIVED "the leg's outer face sits 60 mm in from the top edge"
    nm rail_t 18 STANDARD "apron rail 18 thick x 80 high"
    nm rail_h 80 STANDARD "apron rail 18 thick x 80 high"
    nm leg_h 725 DERIVED "table_h 750 - top_t 25"
    nm leg_cx 510 DERIVED "top_l/2 600 - leg_inset 60 - leg_s/2 30"
    nm leg_cy 260 DERIVED "top_w/2 350 - leg_inset 60 - leg_s/2 30"
    nm leg_zc 362.5 DERIVED "leg_h/2"
    nm top_zc 737.5 DERIVED "table_h 750 - top_t/2 12.5"
    nm rail_zc 685 DERIVED "table_h 750 - top_t 25 - rail_h/2 40"
    nm rail_l 960 DERIVED "between the legs' inner faces: 2 x leg_cx 510 - leg_s 60"
    nm rail_sy 281 DERIVED "legs' outer face y 290 - rail_t/2 9"
    nm rail_drop -52.5 DERIVED "rail_zc 685 - top_zc 737.5: the rail centre below the top centre"
    nm rail_sx 531 DERIVED "legs' outer face x 540 - rail_t/2 9"
    nm rail_sl 460 DERIVED "between the legs' inner faces along y: 2 x leg_cy 260 - leg_s 60"
    nm zero 0 DERIVED "a face seat"
    .frame
    fr f_top zero zero top_zc 0 0 1
    fr f_leg_a leg_cx leg_cy leg_zc 0 0 1
    fr f_leg_b -510 leg_cy leg_zc 0 0 1
    fr f_leg_c leg_cx -260 leg_zc 0 0 1
    fr f_leg_d -510 -260 leg_zc 0 0 1
    lc f_rail_lp f_top zero rail_sy rail_drop
    fr f_rail_lm zero -281 rail_zc 0 0 1
    fr f_rail_sp rail_sx zero rail_zc 0 0 1
    fr f_rail_sm -531 zero rail_zc 0 0 1
    .part
    bx top 100 top_l top_w top_t
    bx leg_a 100 leg_s leg_s leg_h
    bx leg_b 100 leg_s leg_s leg_h
    bx leg_c 100 leg_s leg_s leg_h
    bx leg_d 100 leg_s leg_s leg_h
    bx rail_lp 100 rail_l rail_t rail_h
    bx rail_lm 100 rail_l rail_t rail_h
    bx rail_sp 100 rail_t rail_sl rail_h
    bx rail_sm 100 rail_t rail_sl rail_h
    mt top 0.62 0.45 0.26
    at top f_top
    at leg_a f_leg_a
    at leg_b f_leg_b
    at leg_c f_leg_c
    at leg_d f_leg_d
    at rail_lp f_rail_lp
    at rail_lm f_rail_lm
    at rail_sp f_rail_sp
    at rail_sm f_rail_sm
    .joint
    .proof
    fl leg_a top zero
    fl leg_b top zero
    fl leg_c top zero
    fl leg_d top zero
    fl rail_lp top zero
    fl rail_lm top zero
    fl rail_sp top zero
    fl rail_sm top zero
    fl rail_lp leg_a zero
    fl rail_lp leg_b zero
    fl rail_lm leg_c zero
    fl rail_lm leg_d zero
    fl rail_sp leg_a zero
    fl rail_sp leg_c zero
    fl rail_sm leg_b zero
    fl rail_sm leg_d zero
    .end

Result when run: PASS, 54 faces, 0 clashes, 0 floating, 16 seats all 0.0 mm.

Worked example 2 (a chair with L-shaped rear legs and a back): `src/blagent/isa/packs/chair_pack.isa`.
Worked example 3 (a bolted flange joint with bores, clearances and a gasket): `src/blagent/isa/packs/flange_joint.isa`.

## What the CYCLE RESULT tells you

    round PASS|FAIL faces N nodes N
    exact K clashes            parts that interpenetrate: K must be 0
    floating F of P census     parts touching nothing: F must be 0
    declared contacts: ...     bores and pin-mediated pairs (moving parts)
    seats K failures of M      your `fl` lines, each measured: a failing seat names the pair and its gap
    gates axis/profile/chain   orientation and motion proofs (declared parts only)
    MISPLACED / delta          only when a golden object is given: your part vs the reference part

A seat reading more than 0.5 mm off its declared gap means the faces are not where you wrote:
check the frame arithmetic (centres, halves, flush faces), never the declared gap.
