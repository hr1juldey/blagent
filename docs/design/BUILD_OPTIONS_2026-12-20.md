# Options: how to build the Blender agent so that ANY complex object closes the loop

Owner, 20 Dec 2026 (verbatim, condensed): "Research, then tell me the options how to build it, and I will tell you how; then we plan how to build it inside the Blender agent; we might have to rewrite a lot of the Blender agent. The loop: visual, hypothesis, grounded hypothesis (held up against the system we have), implementation, then the delta between the grounded hypothesis and the implementation checked; the checking is the problematic part; you have never built the whole wheel properly. Not only the wheel: anything I tell you, tomorrow a whole McLaren racing car, without burning the five-hour token budget."

## Where the loop actually breaks today (measured)
- Hypothesis: cheap (a station ~1.1k tokens in the new language; 8k the old way).
- Grounding: BROKEN. Numbers were chosen, not measured (13 floating parts; 2 mm clearances). The ground truth existed only in prose.
- Implementation: fine (0.2 to 0.6 s builds; one object, one modifier).
- Delta check: HALF. Geometry vs geometry is solved (exact clash, true floating, bounds: deterministic, seconds). Object vs REFERENCE (does it look like the McLaren?) is not: I looked at sheets and judged, and judged wrong. This is the step that never closed.

## The options
A. COMPILER AND ASSEMBLER (the ISA on nodekit): packs in the token-lean notation -> assembler (exact errors, no abstention) -> compiler -> Geometry Nodes trees with proof obligations; nodekit becomes the microcode; checks in-process.
   Rewrite: the make plugin's program format (templates -> packs), the whole agent-facing surface (skills -> one reference + assembler errors), the check layer (census + numpy floating probe inside the make round). Keep: graph.py, rig.py, the worker/live bridge.
   Cost: 3 to 5 days to slice 3. Risk: Geometry Nodes' own limits (repeat zones, nested instances for follows chains). Proves: station, array, flange, scissor lift. For a McLaren: strong on every repeated and mechanical part, weak on free-form body panels.

B. HYBRID SOLIDS (Sand3D or Baku shapes, Geometry Nodes assembly): prototypes with real fillets and chamfers from Sand3D (bpy 5.2, 0.6 s a station) or Baku's plan-as-data; the ISA compiles to prototype-library calls plus instance placement; Geometry Nodes keeps arrays and the rig.
   Rewrite: less of nodekit (prototype builders replaced), more pipeline (prototype library cache, manifests, a version bridge 5.2 -> 5.3). Keep: rig.py, the make plugin, the live show.
   Cost: 2 to 3 days. Risk: two toolchains to keep honest; the version bridge. Proves: production solids fast. For a McLaren: strong mechanicals, medium panels.

C. MEASURED-MESH FIRST (reference -> curves -> solids), the grounding and the delta check for reference work: full-resolution frames -> edges, silhouettes, section curves (ref_read, today at 720 px: needs the 1080p source) -> solids from MEASURED profiles (revolve, loft, sweep) in the ISA -> a VIEW-DIFF checker: render from the reference's own camera (camera estimated per shot), compare edges and silhouettes per part, report the delta as numbers and a diff image.
   Rewrite: the measurement skill becomes pipeline stage 2; a new checker (render + diff). Cost: 3 to 4 days for the checker. Risk: camera estimation from footage; occlusion. Proves: accuracy to a reference, the thing never achieved. For a McLaren: this is the only option that grounds a body panel.

D. PARALLEL SHOTS AND A DETERMINISTIC VERIFIER (the Bob method on a cheap language): because a pack is ~1k tokens and verification costs no tokens, fire N candidate packs per part family, verify all in parallel with the gates, keep the best by a measured score (gates first, then the view-diff).
   Rewrite: the loop controller only (fan-out, scoring, selection). Cost: 2 days on top of A. Risk: all shots miss on a genuinely novel form (then C's measurement feeds the shot). Proves: robustness across variety.

E. THE LIBRARY AS THE BUDGET (applies to all): every proved part family, attachment and dimension table becomes a pack with its proof; standard parts (ISO bolts, nuts, pins, bearings, flanges) come from tables with no tokens at all. A car is ~200 unique families and thousands of placements: the tokens go only to the unique families; the hierarchy is a scene tree of frames (a few hundred lines). This is what makes the five-hour budget plausible: 200 families x ~4 model calls = ~800 calls, with the library absorbing the repeats.

## My recommendation (for your ruling)
A as the backbone (it is what makes shots cheap and checks exact), E always, B's prototype source only where Geometry Nodes cannot shape a part (decided per part, by measurement), C for any reference-derived object (the only way the delta check closes against the real thing), D as the search strategy on top of A once A's cycle is under five minutes.

## What you decide
1. Backbone: A alone, or A with B from the start?
2. Is reference accuracy (C) required for the first proof, or is standard-parts and mechanism work (A + E) enough to prove the agent first?
3. Rewrite scope: the make plugin's program format and the agent-facing surface are rewritten under every option; confirm that is acceptable.
