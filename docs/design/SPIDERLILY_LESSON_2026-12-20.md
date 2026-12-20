# SpiderLily as the reference standard for "short source, huge output" (owner 20 Dec 18:05: "they created model as code ... a similar thing has to happen ... a standard that gets what we want done without shoving too many tokens from our side: we press buttons or short scripts and the output is very big ... read that repo, it is hyperfast")

## What SpiderLily is (measured facts from the repo, ~/Documents/code/spiderlily)
- MODEL AS CODE = RULES AS DATA: a pack is a JSON object validated by a JSON Schema (draft 2020-12, additionalProperties false); the engine (crates/spiderlily-core, Rust) COMPILES the triggers (aho-corasick + RegexSet) and executes deterministically. No training; auditable; hot-swappable.
- COMPILED ARTIFACT: `lily compile pack.json` -> a .lily binary (LILY magic + version), 2.5x faster to load (4,880-rule bench pack: 10 MB vs 5.8 MB), replies BIT-IDENTICAL to the JSON pack; .json and .lily interchangeable; .lily is forward-only (compiled), the JSON stays the editable source.
- SPLIT LAW: Rust executes, Python is the authoring and client face (miners, builder: `spiderlily.builder` turns a DOCUMENT into rules, Layer 2).
- SCORING WITH ABSTENTION: calibrated confidence + margin; below threshold 0.35 the engine ABSTAINS (escalate=true) instead of guessing; a SAFETY BAND (priority >= 9000) wins outright and is never outvoted; losing candidates never mutate state (only the winning rule's effects apply).
- LEARNING: shadow-gated escalation -> rule learning: what the engine could not answer is escalated, and (with --learn) the answered case becomes a new rule in the pack. Model writes rules; the engine executes.
- CERTIFICATION GATES: hard bars (accuracy >= 0.90, false positives <= 0.02), held-out evals with bait rows, wrong-copy tests asserted to fail, "loads clean is NOT matches correct" (a pack can load 30k rules and match nothing), engine changes certified on BOTH packs with wrong answers accounted by kind, seen-eval honesty, latency republished as measured.
- Speed: p50 latency in microseconds per match (the TUI footer reports it); the whole 4,880-rule pack compiles/loads in milliseconds. Hyperfast = small compiled data + Rust, no model in the loop.

## The standard for the Blender agent (what to copy, what it maps to)
1. THE PACK IS THE MODEL: the agent writes a short declarative pack = our PROPOSITION + MECHANICAL models as data, validated by a JSON Schema with additionalProperties FALSE (Pydantic v2 exports it): no uncited fields, no drift; every relation carries a because and a from (the attachment grammar).
2. COMPILE, DO NOT INTERPRET: a compiler lowers the pack to (a) the Geometry Nodes tree, (b) prototype meshes, (c) instance indexes, and writes a compiled artifact with a fingerprint (our .lily): forward-only, bit-identical rebuilds, fast to load in the worker. The JSON pack stays the editable source. Today's measured expansion: 256 lines of program -> 1,101 nodes; the compiled artifact is what the owner's Blender loads.
3. ABSTAIN, NEVER GUESS: a proposition the vocabulary cannot express is ABSTAINED with escalate=true and built provisional (magenta) or asked of the owner; the engine never invents a number. This is the mechanical form of "in engineering there is no creative freedom".
4. SAFETY BAND: the by-construction constraints (contact by joint type, clash freedom, one object one modifier, bounds) are priority 9000: they win over any stylistic preference and cannot be outvoted.
5. LEARNING AS RULES: every proved fix becomes a rule in the pack (attachment type, part family, dimension table) with its proof and fingerprint: the axe library is a pack, hot-loadable; packs are the reusable knowledge, not prose skills.
6. CERTIFICATION: golden fingerprints (car_corner 211,008 f; wheel 144,297 f; station 4,249 f), held-out build evals (a proposition never seen must abstain or pass), wrong-copy tests (a pack with a 2 mm clearance must FAIL), "builds clean is NOT correct" (exact 0 with 13 floating parts), changes certified on all three goldens, numbers republished as measured.
7. SPLIT LAW: Rust executes where measurement demands it (the ISA spec's trigger), Python authors and clients; the worker Blender executes the compiled artifact; the agent never sees the expanded tree, only the verdict.
8. TOKENS: the agent's side = the pack (target: the station pack ~1.1k tokens, schemas ~1.6k, reference ~12k) + the verdict (~240 tokens per the verdict schema). The expansion (nodes, meshes, instances, sheets) stays in the machine.

## What NOT to copy
SpiderLily's domain (text intent routing, keyword packs, typo correction) is not ours; its engine is a matcher, ours is a compiler with geometric gates. Take the discipline (schema-validated packs, compiled artifacts, abstention, safety band, learning as rules, certification), not the matcher.

## Next
Slice 1 (both specs): the station as a PACK (proposition + mechanical JSON, schema-validated) -> compile -> worker build -> verdict; the numpy floating probe < 1 s; the wrong-copy test (a clearance pack must fail). Acceptance: exact 0 AND zero undeclared floating by construction, rebuild bit-identical, agent-side tokens measured.
