# Harness interface specification: one contract, any LLM, a fractal DAG with loops

28 Dec 2026. Owner's brief: design the INTERFACE (not more code) so that any LLM configured with it
(user or agent, local Muse-Glimmer 30B through Magnitude, or a hosted model) can generate and work in
a continuously fractalised loop of dynamic acyclic graphs of work against a process or workflow; the
workflow is a DAG of flows with a loop when it has to go back and correct. The product name is not
`blagent`; module names stay neutral until the rename.

This spec is written from the mistakes already paid for (BLAGENT_SYSTEM_DESIGN.md, blender_harness_v2.md,
Live.md, the 28 Dec material lab), and from what newer engines now make easy: vork's verbs and refusal
rows, sculta's selectors and observation channel, sand3d's solid verbs, Bloodshot's code-first film
studio (compiled deterministic frames, `catalog`, `measure`, `qa`, `--set` typed params, check every
frame in milliseconds), and Magnitude's local multimodal endpoint (OpenAI-compatible, port 10100).

## 0. The one idea

A run is a WORKFLOW: a DAG of nodes. Each node is one of: intent, generate, tool, gate, show, ask,
or a SUBGRAPH (a node that opens into its own DAG). Edges are typed data. A gate that fails returns a
repair card on a LOOP-BACK edge to the node that owns the fault; the loop is bounded, then escalates
to the human. The runner never asks an LLM to "do the whole thing": it hands each LLM node exactly
the slice of context that node needs. The document (workflow + project data) is the memory.

## 1. Objects

1. DOCUMENT: the single project file. Nodes addressed by path (`table/legs[1]`, `mat.daub.L3`).
   Edits are JSON patches on a path; a patch is validated before it is applied.
2. LIBRARY: the vocabulary, read at call time, never pasted into a prompt wholesale. A library entry
   is DATA: kind, parameters (name, unit, min, max, default, how measured), relations, and which
   gates apply. Adding a kind or a material family is a library entry, not a code change.
3. WORKFLOW: the DAG for a job, itself a document:
   NODE {id, kind, op, inputs{port: path}, output_schema, engine, budget{tokens, retries}, gates[]}
   EDGE {from, to, port, type(doc|number|digest|frame|rows)}
   LOOP {gate, on_fail->node_id, max_tries, then: ask_human}
   SUBGRAPH node: has its own WORKFLOW; same interface, any depth (fractal).
4. ENGINE: a backend adapter that exposes the same seven verbs: catalog, validate, apply, digest,
   gate, render, show. Blender (lane), vork, sand3d/sculta, Bloodshot, ComfyUI, Magnitude (LLM) are
   engines of the same shape behind the runner.
5. JOURNAL: append-only record of every node run, patch, gate row, repair, escalation, render path.
   A run resumes from the journal + document, never from conversation history.

## 2. Node kinds (the whole vocabulary)

- INTENT: turns a sentence (human or planner) into goals + constraints (units, references).
- PLAN: proposes the DAG for a goal: which kinds, which nodes, which gates, which engines. Dry-run
  validated before anything runs; a plan is a document patch the human may accept or edit.
- GENERATE: an LLM node. Input: the context slice (§4). Output: exactly one of a document patch,
  a question, or a refusal. It never writes engine code; at most it names an op from the library.
- TOOL: a deterministic engine op (build, compile, displace, bake, simulate, render).
- GATE: code that can fail; returns rows {code, value, bar, unit, evidence, lesson, fix}.
- SHOW: makes a view for someone: viewport/frame for a human, digest/number for a model.
- ASK: one question, at most 4 options, each with numbers and optionally a picture.
- SUBGRAPH: a node whose body is a WORKFLOW (a chair = shape → joinery → material → light → shot).

Every node declares its gates; a node cannot pass while a gate is red, and no downstream node runs
on a red upstream node.

## 3. Edges, loops, the fractal rule

1. Data edges are acyclic. The only backward edges are LOOP-BACKS attached to a gate: they target
   the node that produced the faulty value, carrying the repair card, capped by max_tries (default 3).
2. A loop may be DYNAMIC: a failing gate names the owner path; the runner adds the loop-back edge to
   that node's SUBGRAPH at run time (the graph grows; it never rewrites itself outside the journal).
3. Escalation is a normal node (ASK human): after the retry cap or when the gate is human-only, the
   run stops, shows up to two concrete options with numbers and frames, and waits. A human answer is
   recorded as a patch; the run resumes.
4. Fractal rule: every node of a workflow has the same shape as the whole workflow. A subgraph is
   expanded on demand (lazy): its PLAN node runs only when its parent reaches it. Depth is unbounded;
   the cost is bounded per node by its budget.
5. Stop rule: a workflow is done when every terminal gate is green and no ASK is open; a workflow
   that cannot make progress in N loops stops and names the gate that blocks it.

## 4. The context law (the contract with any LLM)

A model call at a node receives exactly ONE ContextSlice, assembled by the runner:
1. ROLE + the goal sentence + the node's output schema (what a valid reply is).
2. LIBRARY LISTING for this node only: available kinds/ops with parameter names, units and bounds
   (never the whole catalogue).
3. ACTIVE DOCUMENT SUBTREE: the node's input paths and its own output paths, as JSON.
4. PARENT INPUTS as digests/deltas: numbers, not prose; never a serialized scene.
5. LAST GATE ROWS (if on a loop): the failure card + the ONE lesson named by each failing gate.
6. Budget: tokens and one-shot instruction.

Rules: no conversation history beyond this slice; no screenshots unless the node's kind is SHOW or a
gate explicitly asked for a crop; vision is used at milestones only (keyframe crops), and a local
vision gate returns numbers/enums, never prose. The document is the memory; when the slice is large,
the runner prunes by path relevance, not by summarizing prose.

## 5. Failure is the steering wheel (catch-on-fail)

Every gate row is convertible to a repair card:
  {gate, code, path, measured, bar, unit, why (numbers), fix: {path, op, range|options}, lesson: id}
The runner injects the card as block 5 of the next GENERATE slice. A refusal from an engine returns
the same row shape (vork rule: one line, exact path, did-you-mean, valid names, exit code). A repair
card that cannot name a path is a gate defect; every gate must be able to fail and must name the
owner path (negative test required per gate).

## 6. Agent front and human front (same runner)

Agents speak JSON to seven verbs (thin CLI, also callable over the Magnitude/OpenAI-compatible
route): catalog, plan, apply, run, gate, show, ask. Every reply is JSON with ok/code/fix; non-zero
exit on red; no verb prints prose the caller must parse.
Humans speak or type to the same verbs: "make a chair like this, tall as the table" → INTENT →
PLAN shown as a short numbered list → one question at a time with pictures → live viewport/frames;
voice edits become document patches; stop-anytime. The human never edits the interface; the
document and the DAG are the editable things.

## 7. Engines (adapters, not core)

Blender (live lane; geometry/material/light gates), vork (JSON scene schema, check/ask/render),
sand3d/sculta (solids, selectors, 100-token observation channel), Bloodshot (deterministic code-first
film: catalog/measure/qa, catalog search, typed --set params, check frames in ms), ComfyUI/Ideogram
(stills), Magnitude/Muse-Glimmer-30B (local multimodal LLM, 192K, ~21 tok/s, vision via base64
data URLs; the default backend for GENERATE/PLAN on this box). Each adapter implements the seven
verbs; the runner only knows those verbs.

## 8. What the paid-for mistakes make binding

1. No scene in the prompt, no screenshot in the loop; numbers and digests first (the dilution law).
2. The model writes data, never engine code; the library is data; a scene name never enters logic.
3. No per-scene passes: new capability = library entry or gate constant with a unit + negative test.
4. Units and physics, never taste-tuned numbers: derive the target (e.g. normal-tilt degrees from
   radiometry), then gate on the measured quantity.
5. Cheap gates before renders; every gate has a failing case; geometry before materials before light
   before image.
6. Refusals carry the fix; the contract remembers names for the model.
7. Persistent journal + document = resumable after any context loss; no chat history dependence.
8. One name per thing; a mechanism not asked for is removed, not defended.
9. Human-in-the-loop is a first-class node, not an error path; loops are bounded.
10. Verification of the whole: an acceptance run (a chair, then a table) driven ONLY through the
    seven verbs, by the local 30B model, with every gate green or escalated with numbers.

## 9. Build order (after this spec is agreed; nothing here is code yet)

P0. Runner skeleton + journal + document patches (pure Python, fake engine, tests).
P1. Library v0 with one family (a chair): kinds, parameters in metres, validator, gate/repair rows.
P2. ContextSlice builder + one real LLM node through Magnitude (Muse-Glimmer 30B), one loop-back.
P3. Adapters: Blender digest/gate (reuse matclaim + skill_gates), vork check/ask/render.
P4. ASK human + SHOW (frame + numbers) for both fronts; CLI verbs first, voice second.
P5. Acceptance run: chair → table through the DAG, gates green; then a material/lighting stage.
