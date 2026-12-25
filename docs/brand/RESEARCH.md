# Research before the brand
Read on 25 Dec 2026. Every reference in the last section was opened and read; each line says what we take.
Our own facts, from the code and its tests: 14 parts, 19 tests, a 31 item stairwell built from one 675 x 899
photo in 110 s on CPU, edge F1 0.377 against the photo (the first baseline), seven gates on the plaster fall.
"The model" below means any model: local or frontier, today or in six months.

## The field, and where we stand
| Project | What it claims | Its README leads with | What we do differently |
|---|---|---|---|
| SceneCraft (arXiv 2403.01248) | an LLM writes Blender Python for scenes of up to a hundred assets from a text | the abstract: a dual loop, a script plus a render critique, a learned skill library | no geometry from the model: parts are Geometry Nodes builders; the critic measures against the photo |
| Holodeck (allenai, CVPR 2024) | language guided 3D embodied environments on AI2-THOR and Unity | requirements, a conda install, four data downloads | one photo is the reference; the room closes by rule; the camera is solved from two receding lines |
| LayoutGPT (UCSB, NeurIPS 2023) | an LLM as visual planner that writes layouts in a style sheet language | three example GIFs, then the method | typed cards here too, but the numbers come from camera math on the photo, not from the model's prior |
| BlenderAlchemy (ECCV 2024) | a VLM searches over Blender edit programs with imagined reference images | the abstract, setup, a config with API keys | no program search: one typed reply per card, validators that say what to change, two repair rounds, then the human |
| BlenderGym (CVPR 2025) | a benchmark of VLM systems on Blender edits; the best struggle with tasks easy for a Blender user | a leaderboard by edit type | it scores model systems; we score the scene against the photo, in numbers anyone can re-run |
| Infinigen (Princeton, CVPR 2023) | infinite photorealistic worlds by procedural generation | a wordmark, a teaser, three image grids, getting started | procedural like us, but driven by one photo and a room, not by a seed |
| OpenAI Structured Outputs | model outputs adhere to a JSON Schema | the announcement, a schema example | the same idea inside the harness, not the API: a schema per card, and a rejection the model can act on |
| Anthropic, Writing tools for agents | namespaced tools, meaningful context back, token efficient responses | a principles list | the card is the tool: under 2400 chars, one crop, an error phrased for the model (a HINT per code) |
| SWE-agent (NeurIPS 2024) | an agent computer interface designed for the model | a banner, a notice, four bullet claims | the interface here is questions, not a shell |
| Outlines | structured generation for LLMs from a regex or a JSON schema | badges, partners, a table of contents | we validate after the reply and can ask the human; constrained decoding can come later |
| Poly Haven | CC0 HDRIs, textures and models | the license page: any purpose, no credit needed | assets are a later layer; our parts are code |
| BlenderKit | 150,000+ free and paid assets inside an add-on | counts, plans, categories | no marketplace; a part is a function with a manifest |
| Blender Asset Browser (5.2 manual) | the main interface for organizing and using assets | how to open it, import methods | scene.blend lands there later, unchanged |

Where we stand, in three lines:
1. Every generator above lets the model write code or layouts, then judges the result with another model.
   The harness lets the model answer one typed question at a time and judges with numbers against the
   photo: box overlap, visibility by ray, seven gates, edge F1.
2. The proof point is a fact about the harness: a small local model builds this stairwell from one photo,
   31 items in 110 s on CPU, edge F1 0.377 as the first baseline. The same cards take any model, and the
   scene stays the same when the model is swapped.
3. Common sense lives in the harness: a riser is clamped to 12 to 22 cm (16.2 cm on this photo), a floor
   item is placed by the bottom of its box, plaster fall passes seven gates or the part is rejected.

## 1. Brand: how five developer tool brands are built
| Brand | Promise | Palette logic | Voice | What we take |
|---|---|---|---|---|
| Linear | "Plan, build, and review software" (linear.app) | monochrome wordmark preferred; one accent in the product | short, sure, no exclamation | one word; monochrome first; the logomark only where the wordmark cannot go; clear space as a rule (linear.app/brand) |
| Vercel | the platform for frontend developers; Geist is its design system | ten numbered scales with roles: 1 to 3 component backgrounds, 4 to 6 borders, 7 to 8 high contrast, 9 to 10 text; two page backgrounds | plain, technical | a numbered grey scale with roles, not ad hoc greys; one default background (vercel.com/geist/colors) |
| Zed | "Your last next editor"; "Tools for building software together" | near-black ground, white type, one letter as the mark | terse, declarative | a mark that survives as a single shape; sentences under ten words (zed.dev) |
| Figma | design tools; the brand page is about the marks | a black and white logo and a coloured logo, each with its rule; the icon in five colours | warm, direct | two versions of the mark, mono and accent, each with its rule; the name used as an adjective (figma.com/using-the-figma-brand) |
| Godot | a feature-packed, cross-platform 2D and 3D game engine, MIT | the logo in four files: coloured and monochrome, for light and for dark | generous and exact: "No strings attached, no royalties, nothing." | four files per mark; SVG first; never distort; the promise in one line with no adjective (godotengine.org/press, the GitHub README) |

What fits a harness that lets any model build real scenes: monochrome first (Linear, Godot), a grey scale
with roles (Vercel), four mark files (Godot), and a promise stated once with a number (Godot's license line
is the model for ours: "31 items from one photo in 110 s on CPU").

## 2. Logo: construction first, then three directions
Construction rules, from the references and a 32 px test: a 32 unit grid, SVG first (Godot); nothing thinner
than 3 units, so 3 px at 32 px; one colour through currentColor, set by the page (Linear's monochrome first);
four files at the end, mono and accent, on dark and on light (Godot); clear space of one step of the mark
on every side (Linear's "room to breathe"); the mark is never a letter of the name (Figma lists that as a misuse).
The ideas came from the local Ideogram in ComfyUI (comfy-ideogram): three sheets, four marks each, flat
vector, monochrome, no text, 1024 px at 12 steps, 72 to 80 s a sheet (docs/brand/ideas/). No text, gradient
or 3D slipped into any sheet. A, stair profile: the solid stepped silhouette with a post and the thick stepped
stroke read at once, three climbing squares read as dots. B, frame into a room: the frame with corner diagonals
to a centre square and the thick frame whose right side folds inward read as a room, the thin one as an
envelope. C, grid of gates: the 3 x 3 of solid and open cells reads as a generic app grid or a battery.
The three directions redrawn as clean SVG; the generated image is never the logo and never appears in the
README; the owner picks.
- A, logo_a.svg: a solid stair of three steps with its post, the thing the treads hang on. Redrawn as logo.svg.
- B, logo_b.svg: a crop frame whose opening folds back into a room corner, the photo becoming a scene.
- C, logo_c.svg: a 3 x 3 of gates, seven cells solid and two open, the parts that pass and the gates that refuse.
Take: A. It is the subject (the proof is a stairwell), it is one shape at 16 px, and it does not read as an app icon.

## 3. Type: a ramp for a technical product, free fonts only (SIL OFL)
- Text and display: Inter (rsms.me/inter, github.com/rsms/inter): "carefully crafted & designed for computer
  screens", a tall x-height, OpenType tabular numbers and a slashed zero; weights 400, 500 and 600, the
  Display optical size for headings; its README says to take it from its releases, not Google Fonts.
- Numbers and code: JetBrains Mono (jetbrains.com/lp/mono): "a free and open source typeface for developers",
  a raised lowercase for small sizes, standard width letters so columns hold; the license allows a logotype.
- Pairing (Google Fonts Knowledge, "Pairing typefaces", Elliot Jay Stocks): a second face only for a change
  of context, "display data alongside editorial text", our case, the critic's numbers beside prose; pair as
  relatives by x-height and width (Jessica Hische); "different enough, but not too different" (Jason Santa
  Maria). Inter's tall x-height and JetBrains Mono's raised lowercase make them siblings.
- Tabular figures: every measured number in Inter with `tnum` on (0.86, 0.377, 110 s) so a column of numbers
  does not jog; the mono is tabular by construction.
- Ramp, px, 16 base: 12 label (mono, muted), 14 caption, 16 body at 1.5, 20 lead at 1.4, 24 heading 3,
  32 heading 2, 48 heading 1 (Inter 600, Display cut), 32 stat (mono). One heading weight, one colour.

## 4. Interaction and UI: the human as the judge
- Apple HIG, Alerts: "Use alerts sparingly"; "Avoid using an alert merely to provide information"; "Avoid
  displaying alerts for common, undoable actions, even when they're destructive."
- Apple HIG, Undo and redo: "Help people predict the results of undo and redo"; "Show the results of an undo or redo."
- Material 3, Dialogs: a dialog is "High importance" and "Required: dialogs block the main content until an
  action is confirmed"; its headline is "a brief, clear statement or question" with no apology, alarm
  ("Warning!") or ambiguity ("Are you sure?"); "The confirmation button is always closest to the edge".
- Blender HIG, Paradigms and Layouts, and the add-on guidelines (developer.blender.org): "Non Blocking: Blender
  doesn't pop up requesters that require the user to fill in data before things execute"; the most used
  widgets first, lesser ones below or in sub-panels; new panels "only when absolutely necessary".
- What we take: one pause, by rule and not by habit. `run --approve` stops before the build only when an
  item's identity confidence is under 0.55 or a fix is pending; everything else runs unattended. The pause
  is one task, stated as a fact ("blue_drum and jerrycan are not sure enough to build"), with the button
  named for its consequence ("Approve 2 items"). Every correction is an undo in Apple's sense: a later
  answer or a fix card replaces the reply and the compare shows the result. The add-on panel, later: no
  modal requester, one sidebar tab, the answer and Approve first, samples and library in a sub-panel.
- Progressive disclosure: a card is one question; the part's manifest (needs, validators, failure modes) is
  the second level; the code is the third.
- Three screens, two controls on each, the answer field and Approve: wire_card.svg, wire_approval.svg, wire_compare.svg.

## 5. README craft: five first screens, then a checklist of ten rules
| README | First screen | Commands | Take |
|---|---|---|---|
| ripgrep (BurntSushi) | one sentence ("a line-oriented search tool that recursively searches the current directory for a regex pattern"), badges, then a screenshot of a search | an installation section lower down, one block | the sentence says what, where and the one default (gitignore respected) |
| fd (sharkdp) | one sentence ("a simple, fast and user-friendly alternative to find"), nine bullets, a demo | cargo and brew lines | bullets are facts a reader can check ("50% shorter") |
| uv (astral-sh) | one sentence ("An extremely fast Python package and project manager, written in Rust"), a captioned demo, ten bullets | curl and pip one-liners | every bullet is a number or a replacement ("10-100x faster than pip") |
| Godot | two paragraphs, what it is then the license ("No strings attached, no royalties, nothing."), one editor screenshot | binaries and docs links | the freedom stated before the feature list |
| Infinigen (princeton-vl) | a wordmark, a teaser, three image grids of results with depth and normals beside | getting started links per version | the results are the first screen; no claim without a picture |

Checklist for README.proposed.md (it must pass all ten):
1. The first picture is a real render beside the photo; nothing generated.
2. One sentence on the first screen: what it is, for whom, with a number.
3. Three commands, in order, each one line, from a fresh checkout.
4. Every number is measured and dated, or it is not there.
5. "Cannot do yet" comes before "how to add a part".
6. The model is "the model" or "any model", never "weak"; no blender, gen, AI, GPT in the name line.
7. No engagement prompt, no hardware, no run report.
8. 80 lines or fewer, one H1, headings that are nouns, lines under 100 characters.
9. One line under each picture saying what it is; no text inside pictures.
10. A reader in six months finds it true: each claim is checkable with one of the three commands or a named test.

## References read (25 Dec 2026)
- linear.app and linear.app/brand; vercel.com/geist/introduction and vercel.com/geist/colors; zed.dev
- figma.com/using-the-figma-brand; godotengine.org/press; github.com/godotengine/godot (README)
- rsms.me/inter and github.com/rsms/inter; jetbrains.com/lp/mono; fonts.google.com/knowledge (Pairing typefaces)
- developer.apple.com/design/human-interface-guidelines/alerts and .../undo-and-redo; m3.material.io/components/dialogs
- developer.blender.org/docs/features/interface/human_interface_guidelines (paradigms, layouts, sidebar tabs)
- github.com: BurntSushi/ripgrep, sharkdp/fd, astral-sh/uv, princeton-vl/infinigen, allenai/Holodeck, UCSB-AI/LayoutGPT
- github.com/ianhuang0630/BlenderAlchemyOfficial; blendergym.github.io; huggingface.co/papers/2403.01248 (SceneCraft)
- openai.com/index/introducing-structured-outputs-in-the-api; anthropic.com/engineering/writing-tools-for-agents
- github.com/SWE-agent/SWE-agent; github.com/dottxt-ai/outlines; polyhaven.com/license; blenderkit.com
- docs.blender.org/manual/en/latest/editors/asset_browser.html; jlampel.github.io/blender_add-on_guidelines/03_interface.html
