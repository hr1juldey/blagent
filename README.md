# Blagent

The Hermes of Blender: a full agent built for Blender only, in which Hermes
(the runtime) is a component below it, not the whole thing.

Blagent's job: let cheap and weak models author, iterate and render complex
Blender scenes reliably — because the interface is the problem, not Blender
and not the renders (previews are seconds; turns are the cost).

It is NOT a skill pack. Skills ride later, on top of the engine. The engine
comes first: contract, loop, gates, digest, transactions.

## Status

Design phase. Nothing drives Blender yet.

- `docs/design/SYSTEM_DESIGN.md` — v1 system design (the architecture:
  loop inversion, Scene Digest, contract surface, RigSheet, gate library,
  worker/guide model tiers, build order, falsifiers).
- `docs/design/WORKFLOWS_AND_GATES.md` — the unknown-resolution pass:
  style, camera, user-in-the-loop, waste control, and the design of gates
  that do not themselves become the problem.
- `docs/design/INTELLIGENCE_SPLIT.md` — reflexes (local) vs direction
  (API guide): the balance ruling and the >30 tok/s bonsai-class bar
  for whatever model fills the worker slot later.
- `docs/design/LOCAL_TIER_CACTUS.md` — Needle/Mirage/Whistle roles and
  the reverse-engineering phases R1-R4.
- `~/Downloads/VORK_VS_BPY_ANALYSIS.md`, `~/Downloads/BLAGENT_DESIGN.md`,
  `~/Downloads/BLAGENT_SYSTEM_DESIGN.md` — source design notes (superseded
  by the copies here as of 2026-12-18).

## Stack (provisional)

- Python 3.12 (owner ruling; 3.12.16 running), `uv` managed (this venv only — project law).
- `anthropic` SDK installed as the first guide-tier client; the model
  router is intentionally provider-agnostic (local, OpenAI-compatible, or
  none — Blagent must run fully local).
- Blender side: bridge/add-on (GPL) — designed, not built.

## Binding laws (from the owner, carried from prior sessions)

1. Never raw `blender -b` / `--factory-startup`; Blender is driven through
   the Blagent bridge only.
2. The user's .blend is never written without a passing gate (allow_save).
3. Live viewport visibility of agent edits; stop-anytime is always present.
4. Screenshots never enter the model context by default; state travels as
   structured text (delta-first observations), images only as milestone
   crops or local-VLM (Mirage) gate outputs.
5. Mistakes happen on copies and experiments, never production files.
6. Correctness lives in the rails: model quality changes iteration count,
   never correctness.

## Layout

```
src/blagent/     engine code (empty; P0 starts here)
docs/design/     the two design documents
```
