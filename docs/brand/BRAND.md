# Brand

One page of rules, each with its number. Palette contrast ratios are WCAG contrast, computed on
25 Dec 2026 with the formula in `docs/brand/RESEARCH.md` study 3's sources (luminance per channel,
ratio (L1 + 0.05) / (L2 + 0.05)). Type: Inter and JetBrains Mono, both SIL OFL.

## Palette

Roles follow Vercel's Geist: two backgrounds, one raised surface, one line, two text greys, one accent,
signals only for the gates and the critic. Dark is the default; light is the README and the docs.

| Role | Dark (default) | On ground | Light | On paper |
|---|---|---|---|---|
| ground | #0F1115 | | #FAF8F4 | |
| surface | #171A20 | | #F1EEE7 | |
| raised | #20242C | | | |
| line (decoration only, never text) | #2E333C | 1.49 | #DAD5CA | 1.38 |
| text | #ECEAE4 | 15.71 | #1A1C20 | 16.08 |
| muted text | #A9ADA6 | 8.29 | #5C6068 | 5.95 |
| accent text | #E07A4F | 6.36 | #B4471F | 5.13 |
| accent fill (buttons, the mark) | #D4602F | 4.96 | #D4602F | 3.59, graphics and 24 px type or larger |
| pass (a gate holds) | #4FB37D | 7.27 | #2E8B57 | 4.00, fills and 18 px numbers; small text stays text |
| fail (a gate refuses) | #E5564E | 5.19 | #C24037 | 4.85 |
| pending (the human decides) | #E0A534 | 8.64 | #9A6410 | 4.71 |
| teal, the de-lit colours and the compare | #2E9E92 | 5.78 | #1B7F74 | 4.57 |

Rules: a number is never coloured without its verdict; a verdict is never shown without its number.
Text on an accent fill is the ground colour (#0F1115 on #D4602F, 4.96). No gradients, no violet.

## Type ramp

| Step | px / line height | Face | Use |
|---|---|---|---|
| label | 12 / 16 | JetBrains Mono, muted | panel titles, units, a column head; never tracked capitals |
| caption | 14 / 20 | Inter 400, muted | the line under a picture, a note |
| body | 16 / 24 | Inter 400 | everything a person reads |
| lead | 20 / 28 | Inter 400 | the one sentence under a heading |
| heading 3 | 24 / 30 | Inter 600 | a panel, a part |
| heading 2 | 32 / 37 | Inter 600 | a section |
| heading 1 | 48 / 50 | Inter 600, Display optical size | a page |
| stat | 32 / 36 | JetBrains Mono | one measured number: 0.377, 110 s |

Numbers in prose are Inter with `tnum` on; numbers in tables and stats are the mono. One heading
weight (600), one heading colour (text). Two families, no third.

## Voice, in six rules

1. The subject is the work: a photo, a card, a number. Never the machine, the team, the timeline or
   the model's brand.
2. No claim without a measured number, and the number carries its date and the test or command that
   re-measures it.
3. Short lines, plain words. A sentence under twenty words. A heading is a noun. No adjective that a
   number could replace.
4. "The model" or "any model". Never "weak", never "AI", never a model's name in a headline.
5. No engagement prompts: no stars, no chat, no "join us". The reader is "you", and the only things
   we ask of you are an answer and an approval.
6. Written to be true in six months: a dated number stays with its date when a better one arrives;
   a sentence that would not survive the next model is not written.

## Logo

The mark is a stair of three steps with its post (logo.svg, direction A of docs/brand/logo_a.svg,
logo_b.svg and logo_c.svg; the owner picks). Construction: a 32 unit grid; risers 6, treads 7, post 3,
margin 4; nothing thinner than 3 units; one shape, no outline, no detail inside.

- Colour: one colour through currentColor. Mono on dark #ECEAE4 (15.71), mono on light #1A1C20
  (16.08), accent on dark #E07A4F (6.36), accent on light #D4602F (3.59, a mark is a graphic). Inline
  SVG or an `<object>` takes the page's `color`; an `<img>` keeps the file's default, the accent fill.
- Size: 32 px is the minimum; 16 px is allowed for a favicon (the post is then 1.5 px and reads).
- Clear space: one step, 3 units, on every side (3 px at 32 px).
- Never: rotate, stretch, add a gradient, a shadow or a 3D effect; set the mark on a photograph or a
  render; use it as a letter of the name; place it in a coloured container other than the ground or
  the paper. A chip is the ground with the mono mark and a 6 unit corner radius (Linear's chip rule).
- Wordmark: Inter 600, lower case, one word, written when a name is chosen (NAME.md). The lockup is the
  mark at the x-height, one step left of the word. Until then the mark stands alone.
- Four files at the end (Godot's set): mono and accent, on dark and on light. Today one file carries
  all four through `color`.
