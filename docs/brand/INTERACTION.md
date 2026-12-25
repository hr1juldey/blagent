# Interaction: the human as the judge

One page. The rule: the human judges and answers in plain words; the human never writes a prompt,
because there is no prompt to write. The card is written by the harness from the part's manifest
(`steps.card`, under 2400 characters plus one crop), the model answers it, the validators judge the
reply, and the human sees what the model saw. Three screens, two controls on each: the answer field
and Approve (wire_card.svg, wire_approval.svg, wire_compare.svg).

## What the human sees

- The card screen: the crop with its grid in original photo pixels (yellow columns, cyan rows), the
  card text, the reply as one JSON object, and the validator's verdict: accepted, or rejected with the
  field and the rule ("box must be [left, top, right, bottom] with left < right and top < bottom").
- The approval screen: the items waiting, each with its id, kind, identity confidence, box and anchor,
  over the crop the model read. One sentence states the fact; nothing is asked as "are you sure".
- The compare screen: the render through the photo camera beside the photo; the critic's numbers (mean
  overlap over the declared boxes, the findings); the compare's numbers (edge F1 against the photo).
- Nothing else is on a screen: no chat history (there is none; the run is stateless, project.json is
  the only memory), no settings, no model choice once the run started.

## What the human answers

Four things, and each is one line of plain words or one click:

1. A question the model asked. When the model replies `{"ask_human": "..."}`, the question becomes the
   next card ("QUESTION FOR THE HUMAN") and the run waits. The human answers with
   `human PROJECT "words"`; the words are attached, as a note, to the card of the step that asked, and
   the model reads them on its next try.
2. A model that failed three times on one card ("I failed 3 times (...). Help me?"): same question,
   same answer field.
3. The approval pause (`run --approve`): before the build, the run stops only on an item whose identity
   confidence is under 0.55 or that has a pending fix. The human approves the listed ids as they are, or
   corrects them: a correction is plain words that ride on that item's next card. An approved id stays
   approved; the run does not ask twice. Without `--approve`, or at 0.55 and above, the run never pauses.
4. The built scene: approve it, or name one item and the change in words ("the broom leans on the wall,
   move its bottom up 20 px"); that becomes a fix card for the item, the model re-points, the critic
   measures again, at most two rounds per item, then the finding is left for the human.

A blind run, where the human answers the cards instead of the model, is the test bench for the cards
themselves, not the product's human role.

## What the human never has to tell the model

The harness owns these, as code, defaults and validators; no card asks the model for them and no human
has to explain them:

- The camera: focal length, vanishing point and height, solved from two to four receding lines the
  model points at, or fixed with `--calib F,VX,VY,H`. Metres per pixel and the depth of a floor row
  follow.
- The room: four walls, a front wall behind the camera, a ceiling asked explicitly ("none" means open
  sky), the wall material from a menu of eight names.
- Where a thing sits: an item on the floor is placed by the bottom of its box; "on" names the anchor
  (floor, a wall, the stairs, another item).
- Sizes and common sense: a riser is clamped to 12 to 22 cm (16.2 cm on this photo), a tread is 25 cm,
  nothing sinks into the far wall, a box cannot leave the photo.
- The shape: 14 parts, each a Geometry Nodes builder; the model points, it never describes geometry.
- Materials and light: a default material per part; the render through the photo camera; a clay pass
  that de-lights the colours before they are compared with the photo.
- Right and wrong: the schema of every reply, the message that says what to change (a HINT per code:
  BUILD_FAILED, HIDDEN, MISMATCH), the critic's numbers (box overlap against the photo, visibility by
  ray, 0.55 to pass), the seven gates on the plaster fall, the compare's edge F1.
- When to stop and when to ask: two repair rounds per item; three rejected replies; the 0.55 line.

## The add-on panel, later

One sidebar tab in the 3D view, no modal requester (Blender's own rule: the interface does not block),
the two controls first, samples and the asset library in a sub-panel, Blender's type and icons beside
native components, never a custom font in the panel.
