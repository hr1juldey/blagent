# Door reference pictures (26 Dec 2026, 21:25 IST): PROVENANCE, not yet gated

Two pictures generated for the owner outside this harness (Gemini, Nano Banana) from the exam photo
`/home/riju279/Downloads/stairwell_photo.jpg` (675 x 899) and the two prompts below. They are SYNTHETIC REFERENCE
material: nothing measured from them is a measurement of the real room. They stay on disk (binaries do not belong in
git) and have NOT passed an intake gate yet.

| file (on disk, ignored) | sha256 | size |
|---|---|---|
| `door_elevation_gemini_26dec2125.png` | `458b149c77fb77e64d7061faa4ad15533f96e8a1706a1d1c1673676baa7bf5d6` | 672 x 1493 |
| `door_landing_gemini_26dec2125.png` | `09fa18365f077df43871273cc86bd6cb481ead22beebae67165a13f3ba4c2b36` | 864 x 1152 |

## Prompt A (the landing view, a second viewpoint for depth)

Generate a photorealistic reference photograph of the SAME stairwell landing as the input photo, from a SECOND
viewpoint so the depth can be measured: camera standing at the top of the stairs on the landing, eye height 1.6 m,
about 2.5 m in front of the yellow door, looking at it straight on (the door square to the camera, not oblique).
Show the whole door from threshold to head: a painted yellow-ochre wooden door with its frame, a centre stile and
horizontal rails making a grid of recessed panels (the input suggests two columns by three rows), a handle at about
1.0 m on the right-hand leaf; the dark beam directly above the door head; the teal painted wall continuing to the
right; the underside of the corrugated roof above; the same daylight from the stair opening on the left. If a second
door is partly visible beside it in the input, show it in the same position. Photographic, not a drawing; no people;
no text.

## Prompt B (the door's elevation, for its geometry)

From the same input, generate an ORTHOGRAPHIC FRONT ELEVATION of the yellow door alone, as an architect would measure
it: straight-on, no perspective, the frame, the leaf, every panel, the handle and hinges, in the same colours and
wear as the photo. State nothing; image only. Proportions 0.9 wide to 2.0 tall.

## What the two pictures show (read by eye on 26 Dec 21:28, NOT measured)

Elevation: a closed single-leaf wooden door; six moulded bevel-edged panels, two tall side by side above, two small
square ones in the middle, two tall ones below; a heavy weathered rectangular frame; a grey stone threshold; three
hinges on the left; on the right a dark metal vertical pull handle with a small keyhole escutcheon below it;
mustard-ochre paint cracked and peeling over grey-brown timber.

Landing view: nearly straight on; four moulded panels in two columns were counted on this one (it disagrees with the
elevation's six: neither is trusted); a dark metal handle and lock on the right, the door left-hung; peeling
turquoise plaster on both sides; a grey-brown corrugated sheet roof on dark beams; a worn landing with a chipped
front step and a turquoise parapet in front; a second pale cream panelled leaf edge-on on the left, with hinge
hardware on the adjoining framing. No hanging cloths were drawn, which the real photo has in front of this door.

## What was taken from them into code

Only the door's STRUCTURE, as a default: `parts.door` (frame of two jambs and a head, a leaf, `panels` 2x3 with the
rows 0.66..0.96, 0.44..0.62, 0.04..0.40 of the leaf's height, three hinges, a pull handle with its escutcheon, an
`open_deg`). The row fractions are a reading by eye, marked so. The pixel box, depth and height of the exam's door
stay what the Expert's clicks and the silhouette measured (cols 424..484, rows 135..315; the wall at 4.88 m).

## Open questions these pictures raise and do not answer

1. Four panels or six: the two pictures disagree.
2. Which way the second leaf opens. Opened 80 degrees into the room it runs into the peach cloth hanging 10 cm off
   the wall (the exam bar, 26 Dec 21:55: `upper_door_2` PENETRATES `peach_cloth` 17 mm). The owner has not ruled.
