# Guided pathway: the agent-facing interface and the human-facing interface (design, 28 Dec 2026)

Owner's brief (verbatim in substance): the product name is not blagent; renaming comes later. Skill
listing is an ACTIVE action. When the LLM fails, the system catches it and tells it what to do, from
what the owner asked. The LLM says "I want to make a chair and a table like this and like that, as
my owner told me" and is forced down a guided pathway: generate, show, ask, loop until it is right,
or bring the human in the loop. The human entry is VOICE (talk, like hands animating); the agent
entry is a CLI. Human interaction seamless, agent interaction seamless for next-token machines that
never see the whole thing at once, so context is managed for them the way sand3d is easy: an API
surface easy to read, edit and regenerate; the DSL/JSON the LLM writes is the easy thing, the
interface is never edited.

## 1. What an LLM writes: one small declarative document, never code

- A project is a DOCUMENT in a small, self-describing data language: nodes with `kind` (a library
  template: chair, table, wall, window, material, light, shot...), parameters in physical units,
  a few relations (`on`, `against`, `like`), nothing else. Every node has a stable id; every id is
  addressable by path (`table/legs.2`), so a repair edits one path, not the file.
- The vocabulary is listed from the library at the moment it is needed (an action, not a static
  prompt): the LLM is shown the kinds valid here, their parameter names, units and bounds.
- Edits are JSON patches on a path. The interface (validator, compiler, gates, views) is never
  edited by the LLM; only the document is.

## 2. Catch-on-fail: a failure is a repair card, not an exception

Every check returns rows with: fault code, measured value, bar, unit, the ONE lesson to load
(skills.lesson_for_gate), and the smallest repair: path(s), allowed range, or a choice.
The harness converts the failing row into the next prompt block for the LLM:
  *what you wrote (path + value)*, *what the rule is (numbers)*, *what to write instead*, *why (lesson)*.
The LLM never sees the whole skill tree: only the card for the gate that just failed.

## 3. The guided pathway (state machine, one stage at a time)

1 ASK      intent in words (LLM or human) -> pick kinds + parameters from the library (questions
           whose answering needs no free-form geometry numbers: sizes from relations).
2 GENERATE write/edit the document nodes for this stage only.
3 BUILD    compile to the engine (geometry, material, light).
4 GATE     in order: schema -> geometry (contacts, envelope) -> material claim gates -> light rig ->
           render image gates. A stage cannot pass until its gates are green.
5 SHOW     render / viewport frame + the gate line.
6 ASK BACK one question at a time if a choice is genuinely human (two options, pictures).
7 LOOP     on a failed gate: repair card -> generate -> 4 again (max 3 tries on the same fault).
8 ESCALATE after 3 tries or a human-only question: stop, show the two options with numbers and
           frames; the human answers by voice or type; the answer becomes a document edit.
No stage is skipped, no later stage runs on a red earlier stage.

## 4. Context management for a next-token model

The LLM's window at each turn holds only: the intent sentence; the active subtree of the document
(not the whole project); the stage vocabulary (kinds + parameters + bounds); the last gate rows and
for each failure its one lesson + repair; the last frame/measurement. Lessons load on demand by gate
id; a lesson never loads by keyword luck alone. The document is the memory; the conversation is the
scratch.

## 5. Two fronts, one core

- Agent front: CLI verbs (the same the pathway uses): ask, kinds, write, build, gate, show, lesson,
  next, escalate. Machine-readable output (JSON rows + patch suggestions), exit code non-zero on red.
- Human front: voice or typing. "I want a chair like the one in this photo, taller than the table"
  -> the same pathway; the human sees the frame and the one question; edits by voice become
  document patches; the human can stop at any stage. Hands/voice are the same verbs.
- The name of the tool is undecided; module names stay neutral until the rename.

## 6. Order of work (each with its own test, no code before the design is agreed)

P1  Document schema v0 + one family end to end (a chair: kinds, parameters, relations, validator),
    and its repair cards for schema faults.
P2  The pathway runner: stages with hard stops; gate rows -> repair card -> prompt block; the
    retry cap and the escalation record. Pure tests on a fake engine first.
P3  Wire the existing material gates + skills tree as the first real gate set (they are library code
    today); add describe_material and scene probes so the gates read a compiled scene.
P4  CLI verbs over the runner; then the human front (voice/text) over the same runner.
P5  Second family (a table) to prove the pathway generalises; only then the wider library.
