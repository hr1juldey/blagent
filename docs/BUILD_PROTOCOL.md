# THE BUILD PROTOCOL (owner's method, formalized 21 Dec 2026)

Owner's words: "First question is what you want to make. I want to make a chair. What is a chair?
A platform, a square thing and four legs, one back rest. What is a back rest? Two sticks and a
plank. What is a plank? A flat square object. When you break everything down like that in an
iterative reasoning manner the part list comes up. Then you ask where that plank should reside,
where the back rest should reside, where the leg should be, how long those should be, what is the
specification. Going again and again in short bursts of iteration you end up making the whole
thing. And another question: from where are you looking, which angle, which coordinate."

Every worker (Hermes, the bonsai, GLM, anything) builds through these questions and nothing else.
With a picture or without. The geometry is made inside Geometry Nodes by the engine's verbs; a
worker only answers questions.

## The seven questions (in order; each answer is one short burst)

Q0 VIEW. From where are you looking? State the datum before anything else:
    floor z 0, Z up, the front = the side the user stands on (say which y), the object centred.
    Every position in Q3 is stated from this view, in the PARENT's own frame.

Q1 WHAT. Name the object in one line. "A chair."

Q2 WHAT IS THAT. Decompose the name into named parts. Repeat the question on every part until
    the answer is a PRIMITIVE the engine has. The stop rule: a leaf is a primitive.
        chair      = seat + legs + back
        seat       = plank                        (leaf: box)
        legs       = leg_fl + leg_fr + leg_rl + leg_rr   (leaf each: box)
        back       = post_l + post_r + rail_top + slat_mid
        rail_top   = plank                        (leaf: box)
    The primitives are the engine's verbs and nothing else: a BOX (box hull) and a REVOLVED
    PROFILE (a lathe: ring, disc, tube, cone, torus). Round things are a revolved profile with
    its pairs computed as numbers. Arrays are copies, each on its own frame.
    The output of Q2 is the PART LIST: every leaf named by role (front, back, left, right).

Q3 WHERE DOES IT RESIDE. For every leaf: its PARENT (the part it sits on or in) and the
    offset from the parent's frame, three numbers along the parent's own axes (dx dy dz).
        plank      in the floor frame? no: in the object frame, at 0 0 437.5
        leg_fl     in the seat frame, at -172.5 -172.5 -212.5
        post_l     on the rear-left leg's top: in the leg frame, at 0 0 (leg_h/2 + post_h/2)
    Residences are seats: the leaf touches its parent (gap 0) or keeps a stated clearance.

Q4 HOW LONG IS IT. Every leaf's size. Every number carries a source:
        MEASURED  read from the picture, from the declared view (say what and where)
        OWNER     given in the task
        STANDARD  a published table (name it)
        DERIVED   computed from other numbers (the formula in the comment)
    A leaf has one size line: a box (sx sy sz) or a profile (its (radius, height) pairs).

Q5 TRANSCRIBE. The `design` tool writes the program from Q2-Q4: the number table with sources,
    the frames (root frame from Q0, child frames from Q3), the parts, the seats (Q3), the
    materials. A worker never hand-types grammar.

Q6 MEASURE. run_cycle: the gates. Pass = every seat within 0.5 mm, 0 clashes, 0 floating.

Q7 PATCH. The numbers name a leaf or a frame; patch that one span; measure again. A defect in
    the PART LIST (a missing part, a wrong parent) is answered by going back to Q2 for that
    branch only, never by rewriting the whole program.

## With a picture (vision)

Q0 adds: "the picture shows the object from the FRONT (or top, or a 3/4 view); its floor line is
at the bottom of the frame". Q4 then reads proportions from the picture and cites them
(MEASURED); absolute sizes come from the task or a table unless the picture carries a scale.
The picture is never the datum: the declared view is.

## The harness (what enforces it)

- `design(tree, residences, sizes)` checks: every non-leaf decomposes into named children; every
  leaf has a parent, a residence (3 numbers), a size (box or profile), and a source per number.
  It refuses an incomplete tree naming the leaf and the missing question. It returns the leaf
  count and writes the pack.
- `write_pack` stays for repairs and for objects the design tool cannot express yet; the ledger
  records which path built each object.
- Reward (the RL environment): Q6 gates (pass/fail, seat error mm, clashes, floating) plus the
  tree completeness (all leaves answered). The trajectory (the question answers, the tool calls,
  the cycle numbers) is the stored episode.
