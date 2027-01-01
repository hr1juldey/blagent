# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Astro (static output, content collections for the Journey, no client JS unless a page asks), decided by the owner 1 Jan 2027; served on Vercel from `main`.

## Users

Two, equally (owner, 1 Jan 2027): developers who already run a coding agent (Claude Code, Codex, Hermes, any CLI or OpenAI-compatible server, local models included) and want it to build in Blender; and Blender artists who have a photograph of a room and no patience for prompting a model blind. Both arrive sceptical: every "AI builds 3D" page they have seen overclaims.

## Product Purpose

Hitch ties a coding agent to Blender. It reads a room from one photograph, checks every placement, and builds once the person says go. A model only points; code builds; every error is a number. It exists so a cheap or local model can do complex Blender work, and so the result can be trusted: the person approves, the harness measures.

## Positioning

The owner's words (1 Jan 2027): "also works with local models, that is the special thing"; "the speed of iteration from days to hours: the whole house blocked out in half an hour to an hour, ready by night"; "the intelligence of the host Hermes also matters". Mechanism a neighbour cannot copy truthfully: the camera is solved first, so depth comes from perspective; every placement is a measured physical check; the person approves before a build.

## Operating Context

A terminal, `uv`, Blender 5.3.1 as the Python package `bpy`; a photograph (today 675 x 899 is the proven case); the person's own agent or a local OpenAI-compatible server. The person watches cards and crops, answers small typed questions, approves, then opens the result in Blender.

## Capabilities and Constraints

Shipped: `check`, `new`, `next`, `answer`, `human`, `build`, `say`, `run` (with `--approve`, `--backend openai:URL:MODEL:KEY_ENV | cli:COMMAND | blind`, `--calib F,VPX,VPY,H`), `damage`, `shots`; materials as families (recipes compiled to node graphs); a live bridge script. Not yet: the add-on inside Blender (v0.2), the fit of materials to the photograph (v0.3), many photographs of one place (v0.4). Constraint: headless today; heavy scenes render slowly (the acceptance scene is 14 minutes, three in Blender).

## Brand Commitments

Name: Hitch. Tagline: "Any coding agent. Real 3D." Mark: the block with its prompt and its rope (docs/brand/block). Ground #14231F, ink #F2EDE1, rope #FF7A45 (light: rope #D4571F), mute #C9C2B0, line #2C403A. Faces: Space Grotesk (headings and body), JetBrains Mono (code and numbers), pinned by the brand guide. Orange means the hitch and nothing else. Voice: "we", the owner and the agents as one team. Taste reference named by the owner: compos.svs.io, for its restraint only (narrow measure, numbered sections, real dialogue as evidence), not its faces or its paper. Owner's correction, 1 Jan 2027: pages are consumed, not read: pictures and big type first, few words, easy ratios.

## Evidence on Hand

Acceptance run: 41 things, 815 s end to end, four gate findings open and reported (`out/accept/report.json`, `out/accept_run.log`); `render.png`, `scene.blend`, `compare.png`. The delivered house counted headless on 1 Jan 2027 from `out/room/lab/v48_build.blend`: 94 objects, 16 wood members at 464,640 evaluated triangles, 36,102 moss instances on the stair. Renders in `docs/brand/renders/`: the photograph beside its render, the house weathered, the stair at 4 m, moss on the stair foot. The crate toy (flat JS illustration). The record: 604 commits, 18 Dec 2026 to 1 Jan 2027. Absent and not to be invented: testimonials, user counts, logos, benchmarks against other tools.

## Product Principles

1. Show the thing working; a claim without a picture or a number stays off the page.
2. A model points, code builds, the person approves: every page says which of the three it is showing.
3. Failures the harness reports are a feature; failures of the project are not told on the site (owner, 1 Jan 2027).
4. Local models are the difference; say it plainly, never as a spec sheet.
5. Few words, large type, one idea a screen (owner, 1 Jan 2027).

## Accessibility & Inclusion

None stated; the Floor applies (contrast, focus states, reduced motion, content visible without JS).
