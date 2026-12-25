# Research before the brand

Read on 25 Dec 2026. Every reference in the last section was opened and read; each line says what we
take from it. Our own facts, from the code and its tests: 14 parts, 19 tests, a 31 item stairwell built
from one 675 x 899 photo in 110 s on CPU, edge F1 0.377 against the photo (the first baseline), seven
gates on the plaster fall. "The model" below means any model: local or frontier, today or in six months.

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
| Outlines | structured generation for LLMs from regex or JSON schema | badges, partners, a table of contents | we validate after the reply and can ask the human; constrained decoding can come later |
| Poly Haven | CC0 HDRIs, textures and models | the license page: use for any purpose, no credit needed | assets are a later layer; our parts are code |
| BlenderKit | 150,000+ free and paid assets inside an add-on | counts, plans, categories | no marketplace; a part is a function with a manifest |
| Blender Asset Browser (5.2 manual) | the main interface for organizing and using assets | how to open it, import methods | scene.blend lands there later, unchanged |

Where we stand, in three lines:

1. Every generator above lets the model write code or layouts, then judges the result with another
   model. The harness lets the model answer one typed question at a time and judges with numbers
   against the photo: box overlap, visibility by ray, seven gates, edge F1.
2. The proof point is a fact about the harness: a small local model builds this stairwell from one
   photo, 31 items in 110 s on CPU, edge F1 0.377 as the first baseline. The same cards take any model,
   and the scene stays the same when the model is swapped.
3. Common sense lives in the harness: a riser is clamped to 12 to 22 cm (16.2 cm on this photo), a floor
   item is placed by the bottom of its box, plaster fall passes seven gates or the part is rejected.

## 1. Brand: how five developer tool brands are built

| Brand | Promise | Palette logic | Voice | What we take |
|---|---|---|---|---|
| Linear | "Plan, build, and review software" (linear.app) | monochrome wordmark preferred; one accent in the product | short, sure, no exclamation | one word; monochrome first; the logomark only where the wordmark cannot go; clear space as a rule (linear.app/brand) |
| Vercel | the platform for frontend developers; Geist is its design system | ten numbered scales with roles: 1 to 3 component backgrounds, 4 to 6 borders, 7 to 8 high contrast, 9 to 10 text; two page backgrounds only | plain, technical | a numbered grey scale with roles, not ad hoc greys; one default background (vercel.com/geist/colors) |
| Zed | "Your last next editor"; "Tools for building software together" | near-black ground, white type, one letter as the mark | terse, declarative | a mark that survives as a single shape; sentences under ten words (zed.dev) |
| Figma | design tools; the brand page is about the marks | a black and white logo and a coloured logo, each with its rule; the icon in five colours | warm, direct | two versions of the mark, mono and accent, with the rule for each; the name used as an adjective (figma.com/using-the-figma-brand) |
| Godot | a feature-packed, cross-platform 2D and 3D game engine, MIT | the logo in four files: coloured and monochrome, for light and for dark backgrounds | generous and exact: "No strings attached, no royalties, nothing." | four files per mark; SVG first; never distort; the promise in one line with no adjective (godotengine.org/press, the GitHub README) |

What fits a harness that lets any model build real scenes: monochrome first (Linear, Godot), a grey
scale with roles (Vercel), four mark files (Godot), and a promise stated once with a number (Godot's
license line is the model for ours: "31 items from one photo in 110 s on CPU").

## 2. Logo: construction first, then three directions

Construction rules, from the references and a 32 px test: a 32 unit grid, SVG first (Godot); nothing
thinner than 3 units, so 3 px at 32 px; one colour through currentColor, set by the page (Linear's
monochrome first); four files at the end, mono and accent, on dark and on light (Godot); clear space of
one step of the mark on every side (Linear's "room to breathe"); the mark is never a letter of the name
(Figma's brand page lists that as a misuse).

The ideas came from the local Ideogram in ComfyUI (comfy-ideogram): three sheets, four marks each, flat
vector, monochrome, no text, 1024 px at 12 steps, 72 to 80 s a sheet (docs/brand/ideas/). No text,
gradient or 3D slipped into any sheet. What they showed: A, stair profile: the solid stepped silhouette
with a post and the thick stepped stroke read at once, three climbing squares read as dots; B, frame
into a room: the frame with corner diagonals to a centre square and the thick frame whose right side
folds inward both read as a room, the thin version reads as an envelope; C, grid of gates: the 3 x 3 of
solid and open cells reads as a generic app grid or a battery.

The three directions redrawn as clean SVG. The generated image is never the logo and never appears in
the README; the owner picks.

- A, logo_a.svg: a solid stair of three steps with its post, the thing the treads hang on. Redrawn as
  logo.svg, the default until the owner rules.
- B, logo_b.svg: a crop frame whose opening folds back into a room corner, the photo becoming a scene.
- C, logo_c.svg: a 3 x 3 of gates, seven cells solid and two open, the parts that pass and the gates that refuse.

Take: A. It is the subject (the proof is a stairwell), it is one shape at 16 px, and it does not read as
an app icon.
