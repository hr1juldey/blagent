# Blender agent: the proof plan (owner 20 Dec 13:50: "Some use cases have to be proven where blender agent works, or we have already failed, and we should abandon this")

## Proven already (measured 20 Dec)
- ONE object, ONE modifier, exact clash 0 in every state: car_corner 211,008 f; five-row wheel 144,297 f actuated; station 7,436 f with 5 live rig inputs (SwingA/B/C, Stroke, PadPitch; Stroke 0.150 exact, SwingA 3 -> 0.067 m).
- Rig kit in Geometry Nodes: two-bone IK, FABRIK, limits, RBF at 1e-8.
- QA gates nobody else has: exact clash census + true floating probe (float_probe.py, BVH per part).
- Sand3D benchmark: a station in ~100 lines, 0.6 s; the eight rules (SAND3D_LESSONS_FOR_GN).

## Not proven
- Accuracy to a reference (the drift; 13 floating parts in the station), the 5-minute GN cycle (verbs.py slice 1 running), the 21 x 5 array from the station, and END-TO-END usefulness.

## The solution (three layers, each useful alone)
1. VERB LAYER (nodekit/verbs.py): Sand3D's vocabulary over Geometry Nodes: frames read on the neighbouring part (face/bbox/local), ring/grid, at, copy/mirror, joint with follows and ranges, assembly = one object. Placement by frames = fits by construction. Slice 1 due today.
2. STANDARD-PARTS LIBRARY: the parts of mechanism with AUTHORITATIVE numbers: ISO bolts/nuts/washers/pins, clevises and rod ends, flanges, bearings, boots; a `fasten(a, b, pattern)` verb that drills both by frames and seats the bolts. Here accuracy = conformance to a table, checkable by the exact gate: the drift problem disappears because no number is chosen. Plus the reference-measured path (ref_read.py at full resolution) for bespoke parts, with provenance per number (the no-creative-freedom law).
3. QA GATE as a product by itself: exact clash + true floating + census on any realized assembly; a Blender add-on with no LLM in it.

## The three use cases to prove (each a 5-minute build, recorded as a golden test)
A. A bolted flange joint: 2 flanges, gasket, 8 bolts through both, exact, zero floating. (standard tables)
B. A scissor lift: hinges + a prismatic, the downloaded Scissor Lift file as the reference; driven live in the viewport.
C. The wheel: the station from the verb layer, arrayed 21 x 5 as one object, actuated (Squash/Contact/StrokeWave), RBF-coupled rows. The stretch case (reference from footage).

## Speed and the gate
- Day 1: verbs slice 1 + the station's 13 floating parts fixed by frames (rod reaches the block; ribs on the rod; roots on the bolt ring; context pads connected or removed). Gate: float_probe = 0 undeclared.
- Day 2: standard-parts library (20 parts) + fasten(); demo A and B.
- Day 3: demo C (array) + golden tests; timing of each build.
- DECISION at the end of day 3: three demos <= 5 min each, exact 0, zero undeclared floating -> proven, package (QA add-on free tier; verbs + library + agent as the pro tier). Otherwise -> stop the GN-from-scratch path and ship the floor: the QA add-on + the hybrid (Sand3D solids, GN arrays). Abandon entirely only if neither ships a useful object.

## The product is the three-layer harness (owner 20 Dec 13:58, verbatim: "it doesn't need an API key. The agent can run from other people's cloud or other people's system. It is just a harness, anybody's Claude, anybody's system can do that. The problem is the skills and how exactly to handle those skills, how to loop it, how to manage context that cannot be handled by normal models that easily. That's why I created another harness under the main harness, like Claude Code handling Blender agent, Blender agent handling the skills, skills and Blender agent handling Blender itself: that's the three-layer architecture ... and all those cactus compute stack is also on the Blender agent part so that the main harness does not have to work so much down to the low level and burn tokens.")

LAYER 1, the main harness (Claude Code, Hermes, any): goals with acceptance numbers; delegates whole goals; never sees Blender nodes or geometry.
LAYER 2, the Blender agent (the product core, harness-agnostic: a repo + a skill folder): manages the skills, runs the loop, keeps the state, and holds the CACTUS COMPUTE STACK in-process with no tokens: the make round, the exact census, the true floating probe (float_probe.py), the golden fingerprints, the sheet renders. It hands Layer 1 a verdict table only: part, gap, exact, faces, time.
LAYER 3, Blender (the worker on 9843 / the live GUI on 9841 through the bridge): nodekit verbs, prototypes, the rig kit.

THE THREE HARD PROBLEMS AND THEIR ANSWERS (each from today's measured evidence)
1. SKILLS: a skill is a closed protocol with a one-screen surface: signatures (one line each), the rules, one worked example, the acceptance numbers. The model never reads the implementation (closed-kernel law). Evidence: today's children read geo.py, make.py and rig.py (hundreds of lines) on every run; Sand3D's API reference is ~11.6k tokens and its programs come out in one shot. Deliverable: nodekit API reference + eight rules + the station as the worked example (verbs slice 1).
2. THE LOOP: a deterministic outer loop: build, measure in-process, show the LLM only the verdict table, fix by rule, rebuild; bounded iterations; stop signals that fire on data: more than 40 numbers in a part (Sand3D's fought-the-library signature), a probe written by hand (forbidden: float_probe.py and the census ARE the probes), a child with no tool call for 3 minutes (today's 628 s hang). Evidence: the 25-minute loops were children writing probes; the true floating verdict came from one probe run in 2 minutes.
3. CONTEXT: state lives in files, never in the model: the numbered checkpoint (today §1 to §21 carried the whole day through six compactions), the spec with a source per number, the make JSON and the float JSON, and a one-page resume (done, measured, next) read after every compaction before any action (the no-repeat law: read ONE_PAGE and git log first). The checkpoint is written BEFORE the 30 % wipe.

WHAT THIS MAKES TRUE: any harness on any machine can run Layer 2 because Layer 2 is deterministic where it matters (measurement and state) and small where it needs a model (the program under the eight rules). The main harness burns tokens only on goals and verdicts.

## Speed (revised)
Day 1: verbs slice 1 + the station's 13 floating parts fixed by frames + the verdict table inside the make round (census + float probe in one JSON). Day 2: the prompt-sized API reference + loop controller + standard-parts library; demos A and B. Day 3: demo C (array) + golden tests + the three-layer run recorded on a clean harness (the proof that Layer 2 runs under another harness).
GATE unchanged: three demos <= 5 min, exact 0, zero undeclared floating; else ship the floor (the QA add-on + the hybrid).

## THE ORCHESTRATION (owner 20 Dec 14:05, verbatim: "you can make two hundred skill files but [know] exactly at what point of time it will be needed in which sequence, how failing to follow that skill will lead to the next skill ... that orchestration is needed. That is why Blender agent is there, plus specific analysis of mesh, specific analysis of hierarchies, those are tied to the software. You cannot just use a Blender CLI, anything, and let it do whatever it wants. It will not finish the work. Even if it finishes, it will take six hours of Claude or Astra and around forty or fifty dollars burned.")

Layer 2 is not a skill folder. It is a DRIVEN WORKFLOW: a state machine whose nodes are stages, whose edges are measured verdicts, with the model called at four points only. Skills are attached to stages, not offered to the model.

STAGE TABLE (the build pipeline; oracle = deterministic, no tokens; LLM = the only places a model runs)
1 INTAKE: classify the goal (standard part | reference replica | mechanism array | study a .blend). Oracle: the spec file; every dimension carries a source (MEASURED / DERIVED / OWNER); unknowns flagged. Edge: replica without measurements -> 2; standard -> 3; study -> S.
2 MEASURE: ref_read skill at full resolution (edges, Hough, SIFT, scale) -> measured spec with provenance. Oracle: zero unsourced numbers. Fail: a dimension that cannot be measured -> UNKNOWN, built provisional in magenta, or ask the owner. Edge -> 3.
3 PLAN: the head function under the eight rules (one line per part, joints in the head, frames). LLM call #1. Oracle: <= 15 numbers per part (hard stop > 40), every part function named, every joint on a frame used by its part. Fail -> the reduce-numbers rule, back to 3 (max 2).
4 BUILD: the make round (deterministic): node tree, worker build, census, exact clash, outside. Oracle: build_ms, faces, exact list.
5 DIAGNOSE (deterministic, two software-tied analyzers):
   analyze_mesh: per part faces, bounds, manifold, exact clash pairs (with sector), TRUE floating (gap to nearest part), volume; whole object: bounds, instance count.
   analyze_hierarchy: objects, parents, modifiers (type, node group), constraints, drivers, bone parenting, collections incl. excluded/hidden, GN tree summary (groups, zones, inputs). Used here on the OUTPUT (one object, one modifier, inputs present) and in S on reference files.
   Verdict classes: clash(A,B,where) | floating(part,gap,nearest) | outside(part) | numbers>40 | build_error(nodekit message) | missing_input.
6 FIX (LLM call #2, bounded): one fix per verdict class by a RULE TABLE, editing only the failing part's function:
   clash(A,B) -> re-seat B by a frame read on A's face (rule 4); floating(part,gap) -> attach by frame on the nearest part; rib/boot floating -> host radius minus overlap; pin floating -> bore by hole(); build_error -> the message already names the fix; numbers>40 -> derive.
   Max 3 rounds per class; still failing -> a real constraint conflict: back to 3 with the obstacle stated (e.g. "0.20 m lug base cannot coexist with 17.14 deg pitch"), or to the owner with the two numbers.
7 VERIFY STATES: sweep every root joint to its limits (deterministic): exact + floating per state; DOF numbers against theory (1.28*sin(3 deg)).
8 DELIVER + LOOK: live show in the owner's Blender, sheet rendered; LLM call #3 (vision, once): "does it read as the reference/production part?" Fail -> specific part back to 6 (max 2).
9 RECORD: checkpoint section, spec, golden fingerprint (faces, bounds, exact per state, float list) -> the next run is a regression test, not a new build. LLM call #4: the resume paragraph.
S STUDY (for reference files): analyze_hierarchy + analyze_mesh on the .blend (blend_study), operate the rig (sweep), distil the technique -> the spec's provenance. Deterministic except one distillation call.

TOKEN ECONOMY (the point): four model touches per build (plan, fix, look, record) instead of today's 47 to 76 api calls per child, and instead of a CLI agent's six hours. Stop signals on data: a child silent 3 min; > 40 numbers; a hand-written probe; 3 fix rounds failed.

WHAT TO BUILD (Layer 2 core): a few hundred lines: the stage machine over the existing make plugin + float_probe + blend_study, the rule table, the verdict JSON schema, the one-page resume. Then the PROOF: the same goal run under a plain harness with a one-paragraph instruction (Claude Code or Codex) finishes in minutes with <= 10 model calls, measured and recorded. That number is the product's claim.
