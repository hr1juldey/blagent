# The demo on Home: point, tell it, approved

Branch `demo`, 1 January 2027. A 2D toy of one of our scenes (the stairwell) with the Hitch panel beside it. It exists so a person can play the add-on's loop before the add-on exists, and decide whether they want it.

## The loop, as a person meets it

1. **Point.** Click any of six parts: the window, the stairs, the crate, the bucket, the blue drum, the cloth on the line. The part takes the rope; the cursor lands on it; the panel says what you pointed at.
2. **Tell.** Three things you could do to that part, as chips. Every part has one command that should be refused.
3. **The check runs** and prints its number: what the thing rests on, its depth from the camera, floating, penetrating. A refused command says why: through a wall by 0.12 m, floating 0.40 m, outside the room, or removing the stairs a bucket stands on. Nothing moves on a refusal; the panel asks again.
4. **Approve.** On a clean check the card asks. Approve, and the part moves to where the check said it could. The log under the scene holds every card, reply and gate in order, the refusals in the rope colour.
5. **Again.** The counters read how many approved, how many refused. Point at another part.

## What each part can be told

| part | clean | clean | refused |
|---|---|---|---|
| crate | under the window | on the drum | into the wall: PENETRATES 0.12 m |
| bucket | by the stairs | on the drum | make it float: FLOATING 0.40 m |
| drum | lay it down | under the window | through the back wall: PENETRATES 0.30 m |
| cloth | the low line | the floor | outside the room: OUTSIDE_ROOM |
| window | wider | a door | below the floor: OUTSIDE_ROOM |
| stairs | three more steps | steeper | take it away: NO_SUPPORT (the bucket stands on it) |

The numbers are the toy's own arithmetic on its own geometry, shaped like the harness's: the codes (PENETRATES, FLOATING, OUTSIDE_ROOM, NO_SUPPORT) are the harness's; the metres are not from the real room.

## What is honest about it

- It is a toy, labelled so. The real cards are on Checks; this one only shows the shape of the loop.
- Keyboard: every part is a button; the chips and the approvals take focus in turn.
- Reduced motion: the moves still happen, without the easing.

## Next, on this branch

- The clear render of the house from the raw frames (`~/Pictures/OP/final`, 960×540, 30 s) under the film, and one wireframe still from `v48_build.blend`, so the mesh is seen to be a mesh.
- When the add-on exists, the toy's panel is replaced by the add-on's real screen recording, and the toy stays as the thing to play.
