# The message of Hitch

Written from the owner's dictation on 2 January 2027, organized. This file is the single source of the site's words: the Home page is built from it, and every technical article or post follows its grammar.

## The thesis, in one breath

Building a 3D scene by hand is slow, laborious work. Handing the job to a coding agent does not fix it. A language model predicts the next token; it can read and write everything about a 3D world, but it has no sense of the world itself. Only the largest frontier models manage it, barely; the others struggle and burn tokens. So exposing skills and an MCP server to a digital content creation app is not enough. What is missing is the thing that sees: a Hermes between the agent and the app. Hitch is that. It measures perspective, distance, distortion, placement, scale and intersection, so the model only points and answers small questions. It checks what may have gone wrong, as numbers and as pictures, before anything expensive happens. It builds the geometry with Geometry Nodes instead of the token hungry Blender Python API, and it verifies the result visually and mathematically rather than by reading the screen. Fewer tokens a scene, fewer iterations a fix. Hitch reduces hitches, and your coding agent hitches a ride on top of Blender.

## The spine, section by section

0. **The first screen.** Your agent can code. Now it can see the room. One photograph and the render built from it, through the same camera, side by side. The proof before the pitch.
1. **The problem.** Three sentences: by hand it is slow; an agent does not fix it, because a model predicts tokens and cannot see a 3D world; a skill library or an MCP server gives it more to type, not more to see.
2. **The idea.** A Hermes between the agent and Blender. What it calculates: perspective, distance, distortion, placement, scale, intersection. What it checks: what may have gone wrong, by number and by picture. How it builds: Geometry Nodes, not the Python API. How it verifies: visually and mathematically, not by reading the screen.
3. **Proof one, the room.** The scene was the proof of concept. Given an image: can it solve the camera? See objects as compounds of primitives? Find intersections, vanishing points, overlaps? Decide which object goes where, and whether that placement makes sense? Solve the final geometry with Geometry Nodes without burning tokens on the Python API? Verify visually and mathematically that it landed? The evidence: the photograph with its lines, the real cards (the questions and the answers), the render through the same camera, the numbers (41 things placed, 14 minutes end to end, 4 checks open and reported).
4. **Proof two, the house.** The scene asked the next question. Given a full video in which a thing has been made: can it understand the region of interest and follow it across the frames? Design the blockout on its own, iterate fast, refine the blockout into real shapes, and the shapes into the geometry shown in the video? Add weathering, distortion, displacement and damage on top? Later, author the faithful material? The evidence: the film of the house, the wireframe (every face), the materials, the close-ups (the stair at four metres; moss only where the sun is blocked).
5. **What it is.** Hitch reduces hitches. A system, not a model: the eye (the camera and the measures), the hand (Geometry Nodes), the check (numbers and pictures). Open source, MIT, works with local models.
6. **Run it. The log.** The install, and the record of how it was made.

## The grammar (for the site and for every technical article)

1. Start from the problem in the reader's hands, never from the product.
2. One idea a paragraph; one paragraph a screen. If a paragraph needs a second idea, it is two.
3. Say why the obvious fix fails before you say what the idea is.
4. The name comes last. The reader should want the thing before learning what it is called.
5. Prove with scenes, not adjectives. Every claim gets a real artifact: a card, a number, a picture. The artifact is large; the caption says what to look at, in one line.
6. A number only when it was measured, with what was counted and where. No number to decorate.
7. For a scene, say what it was for before what it did: the question, then the answer.
8. No hardware, no run reports, no hype. The subject is the work.
9. Sentences under about twenty words. Concrete nouns. One metaphor at most, and never a chain of them.
10. Short lines, one column, set left. Read it aloud once before it ships.
11. The order, always: problem, why the obvious fix fails, the idea, proof one, proof two, what it is, how to run it, the record.
12. A reader who arrives months late must still be able to check every claim against the artifact beside it.
