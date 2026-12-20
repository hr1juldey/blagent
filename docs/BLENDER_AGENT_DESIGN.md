# THE BUILD ENGINE: a design (21 Dec 2026, 03:50 IST)

Owner's rulings this night, in order:
- "the harness is deterministic; the LLM is called only for semantic work and some reasoning;
  the answer is typed, cached, processed by the harness, and the processing decides the next step"
- "a specific set of things happens at specific steps so a weak model works fast"
- "no nested ifs: a match case or a vector op; when branching logic is needed, use the LLM as
  the engine, but within rules so light it spends no reasoning tokens on the whole job:
  these are your options, go do these options only. The design has to be so good anything can be made."
- "stop and think how you will design it; take inspiration from Hermes agent, Pi agent and OpenClaw."

## 0. What is being designed

A BUILD ENGINE: a program that makes any named object in Blender mechanically correct, where the
only non-deterministic component is a model answering closed questions. Three layers stand:
Hermes (orchestrates, judges, injects) -> the build engine (the Blender agent: state machine +
questions + transcription + measurement) -> Blender through the frozen kernel (ISA, cycle, verbs).
The engine's geometry runs inside Geometry Nodes (the verbs). The kernel is frozen; this design
changes only the middle layer.

## 1. The three inspirations and what each gives

| From | Taken |
|---|---|
| Hermes | the worker is a small loop; policy lives in data (skills, prompt sections); orchestration sits outside the worker (cards, scheduler, a judge for done); the human steers mid-run through an inbox; tools enforce the rules, the prompt only explains them |
| Pi | the step is a pure function: (state, question) -> one model call -> a typed answer; the prompt is composed each turn by section providers from the state, never a static document; sessions are trees (a branch per attempt), replayable without the model |
| OpenClaw | a queue of steering messages delivered at step boundaries only; skills by progressive disclosure (an index picks the snippet a slot needs); gates and credentials stay in the harness |

## 2. Components

    TASK        object, OWNER numbers, optional picture, goldens, repetitions   (a card from Hermes)
    STATE       the whole build as data: view, tree, sizes, relations, measured cycle   (state.json)
    QUESTIONS   a table: step -> question template + option generator + validator   (data, not code)
    ORACLE      choose(options, facts) -> one option + its typed slots      (the ONLY model call)
    DISPATCH    a table: step -> handler(state, answer) -> next step        (match, no branch chains)
    TRANSCRIBER answers -> a pack   (plugins/design.py, exists)
    MEASURE     the frozen cycle: seats, clashes, floating, golden match   (exists)
    SESSION     transcript.jsonl: every step with state hash, question, answer, parsed slots,
                tokens, seconds; branches for repetitions; replay without the oracle
    INBOX       steering messages from Hermes or the owner, consumed at step boundaries only
    SKILLS      snippets indexed by part kind (furniture tables, joinery, round parts), attached
                to a question by the harness, never browsed by the model
    LEDGER      one line per attempt: the reward and its parts (the RL record)

## 3. The decision loop (the gearbox)

    loop:
      step   = STATE.next_step                       (set by the previous handler)
      facts  = QUESTIONS[step].facts(STATE)           (pure: what this question needs, nothing else)
      menu   = QUESTIONS[step].options(STATE)         (pure: the legal answers, computed from state)
      answer = ORACLE.choose(menu, facts)             (one line, typed)
      slots  = QUESTIONS[step].validate(answer)       (typed or refused -> same step, at most 3 times)
      STATE.apply(slots)
      STATE.next_step = DISPATCH[step](STATE)         (a table lookup, each handler returns one step)
      SESSION.append(step, slots, hash(STATE))
      INBOX.drain()                                   (override a slot, skip, abort)
    until DISPATCH says done or the budget is spent.

Rules for the tables:
- An option generator is a pure function of STATE; it never calls the model.
- A validator returns typed slots or a refusal naming the slot; a refusal re-asks the same step
  with the refusal text appended (the only loop in the engine, bounded).
- A handler returns exactly one next step. There are no if-chains: a handler is a lookup.
- The oracle's prompt is: the rule line for the step, the facts, the menu. Target under 300 tokens.

## 4. The steps and their menus (the build protocol as tables)

    view      facts: object, picture?       menu: front +y | front -y ; floor z 0 is law
    what      facts: object                menu: free decomposition, grammar 'name = part + part'
    define    facts: one part, defined     menu: box | revolve | decompose (2..6 children)
    size      facts: part, its group, OWNER numbers, skill snippet for its kind, picture?
              menu: size sx sy sz KIND "cite"  |  size profile r z r z ... KIND "cite"
    reside    facts: part + extent, sized parents + extents, vocabulary
              menu: under P | on P | under/on P flush EDGE [inset N] | beside P EDGE touching
                    [flush EDGE2] | in root on floor | in root height H | in root at X Y Z  [gap N]
              The harness resolves a relation into an offset from the two extents (pure).
    transcribe  no oracle: relations -> offsets -> pack (design.py) -> cycle
    measure     no oracle: PASS -> done; FAIL -> patch (bounded)
    patch     facts: the failing seats/clashes with gaps, the current lines of the parts named
              menu: a relation line | a size line | 'part = child + child' | 'stop: spec is wrong'
              The harness only accepts a line about a part the numbers named.
    done      ledger line + transcript closed

Anything can be made because the leaf vocabulary is closed and complete for solids: a box or a
revolved profile, placed by a relation, measured by the cycle. A construction the tables cannot
express (a bend along a path) is expressed by the designer as more parts (short segments), which
is a tree decision, not a kernel change.

## 5. With a picture (vision as a tool, not a chat)

The picture is shown only on `view` and `size`. On `size` the oracle may answer proportions:
    size sx sy sz MEASURED "leg width is 1/12 of the seat width in the picture"
The harness scales MEASURED proportions by the OWNER or STANDARD size of the parent and writes
the derived numbers with their formula. The picture never sets the datum; `view` does.

## 6. Sessions, repetition, replay (the RL environment)

- An attempt = one walk of the gearbox: a trajectory of (step, facts, menu, answer, slots, reward).
- Repetitions = branches from the same task (Pi's session tree); every branch is an episode.
- Replay: because every non-oracle step is deterministic, a transcript replays without the model
  and must reproduce the same pack and the same cycle numbers (a test of the harness itself).
- Reward per attempt: pass (1/0), seat error (mm, summed), clashes, floating, tree completeness
  (every leaf answered), tokens, seconds. Recorded in the ledger with the harness version.
- No training happens here; the reward tunes the harness: a step whose refusals are frequent gets
  a better menu, a better snippet, or is made deterministic.

## 7. What exists now and what this design changes

Exists and stays: the frozen kernel (ISA, compiler, make round, cycle, verbs); the goldens;
plugins/design.py (the transcriber); plugins/relations.py (the relation resolver); agent.py's
model call (local NInfer with a thinking cap, z.ai with thinking levels).
Changes: agent.py's tool-chat loop (write_pack, patch_pack, read_file...) becomes the gearbox
above; docs/AGENT_INSTRUCTION.md (a static 10 KB document the model read for 3 turns) is
replaced by the question tables and skill snippets; the transcript gains state hashes and
branches; the inbox is consumed at step boundaries.

## 8. The night run on this design (what gets measured)

1. Me, by hand through the same tables: ten objects (stool, bookshelf, pedestal, table, chair,
   desk, cooktop, lamp, torus ring, hose). Every refusal or missing menu entry is a finding.
2. The bonsai (vision on) and GLM 5.4 (thinking off) through the gearbox: the same objects,
   two to three repetitions each, with the goldens as the shape gate.
3. Between batches: a finding becomes a table edit (menu, snippet, validator), re-run, measured.
4. Reported per object and per brain: pass count, seat error, turns, tokens, minutes, patches,
   and the list of harness changes with their before and after.
