# MASTER PLAN: the Blender agent as a compiler over Blender (20 Dec 2026)

Owner's ruling (verbatim, 18:40): "A as the backbone, E always, B only per part where Geometry Nodes cannot shape it, C for anything derived from a reference, D on top of A once its cycle is under five minutes." Owner's additions (19:05): execute through Geometry Nodes; keep up with Blender's changing API; replace the screenshot loop with a verifiable 3D proposal framework.

## 0. References (all in docs/design/ unless noted)
SAND3D_LESSONS_FOR_GN_2026-12-20.md (the eight rules, our gaps) | GN_RIG_KIT_2026-12-20.md (rig kit, measured) | GN_LANGUAGE_SPEC_v0_2026-12-20.md (the verb language: types, grammar, proof block, token baseline) | BPY_ISA_SPEC_v0_2026-12-20.md (the ISA over bpy: inventory 5,051 types / 3,258 ops; pruned reference ~12k tokens vs ~140k; contracts for 57 verbs; proof checker; numpy probe 4.9x; Rust trigger; Pydantic chain; attachment grammar) | ISA_NOTATION_v0_2026-12-20.md (the pack notation: station 1,719 tokens vs TOON 2,632 vs JSON 4,311; assembler src/blagent/isa/notation.py, 939 lines, no regex, 9 tests, 6 wrong copies) | SPIDERLILY_LESSON_2026-12-20.md (packs as data, compiled artifacts, abstention dropped by ruling, safety band, learning as rules, certification) | GT_CAR_STUDY_2026-12-20.md (gtcar.py 3,809 lines, 5,763 literals, ~35 s, byte-identical; cage loft; 7 new opcodes) | BUILD_OPTIONS_2026-12-20.md | IMPLEMENTATION_PLAN_2026-12-20.md (slices) | MARKET_PROOF_PLAN_2026-12-20.md (the three-layer harness and the stage machine) | CHECKPOINT §§1-26 at ~/.agents/skills/procedural-blender-nodes/templates/corpus/CHECKPOINT_car_corner_2026-12-20.md.

## 1. The architecture (fixed)
LAYER 1 any harness: goals with acceptance numbers. LAYER 2 the Blender agent: the ISA (packs -> assembler -> compiler -> Geometry Nodes via nodekit microcode -> prototype meshes -> instance indexes -> compiled artifact with fingerprint), the checks in-process (exact census, numpy floating probe, bounds, source table), the stage machine, the state files, the library (packs with proofs). LAYER 3 Blender: worker 9843 (headless), live 9841 (the owner's). Four model touches per build: plan, fix, look, record.

## 2. The GT car, executed through Geometry Nodes (what to take, how it maps)
Take (GT_CAR_STUDY): the control-cage body (11 profiles -> 34 stations -> 14-point half sections -> per-cell materials and per-edge creases -> mirror -> subdivide), exact boolean cuts with cutters derived from ray hits on the body, the five helpers (lathe, prism, box, tube, plate), the one-process execution, the ~5.8k-literal discipline.
Map, all through nodekit microcode so the ISA never sees a node identifier:
- cage loft -> a PROTOTYPE built at compile time by the lf+ verb (sections in, quad grid out, per-cell material attribute, per-edge crease attribute), then in Geometry Nodes: Subdivision Surface node (level 2) on the prototype before instancing (sd opcode); mirror = mr; the body is one prototype instanced once per shape (A/B/C) with per-instance scale/attribute variants.
- boolean cuts -> Mesh Boolean (Exact) with a named tool operand carrying a material index (bl opcode); cutters from ray hits -> Geometry Proximity / Raycast nodes on the body instance (ry opcode).
- lathe/prism/tube/plate -> rv / lf / sw-wl / primitives (already opcodes).
- livery -> material projection (dc opcode): UV by projection + a texture; not geometry.
- What we add that GT lacks: proofs (contact by joint type), floating and clash gates, one object one modifier for arrays, rig inputs.
Do NOT take: hand coordinates in world space (rule 4), taste as the accuracy source (measurement or owner-given only).

## 3. Keeping up with Blender versions (the ISA manual discipline)
- The ISA (opcodes, operands, units, contracts, proof block) is version-free: it is the manual. Packs written today must assemble on 6.x unchanged.
- nodekit (graph.py, rig.py, verbs.py, the prototype builder) is the ONLY layer that knows node identifiers, socket names and API shapes: the microcode. One adapter module per Blender version (nodekit/adapters/bl_53.py, bl_54.py...) resolved at import by bpy.app.version.
- The machine model doc (measured semantics: repeat-zone field reads, constant pins, instanced materials, join order, Translate Instances scaling, new_from_object dropping instances) is re-measured on every upgrade by the GOLDEN SUITE: car_corner (211,008 f), wheel (144,297 f), station (4,249 f) plus every library pack; fingerprints (faces, bounds, exact per state, float list) must match bit-for-bit or the upgrade is refused until the adapter is fixed. Upgrades are deliberate, never accidental: the worker Blender version is pinned in the repo; the live Blender is the owner's and is only a display target (the bridge script is version-adapted too).
- Prefer node IDENTIFIERS over menu paths and python names over bpy.ops (ops are the most version-fragile surface: 3,258 of them, context-dependent). Compile to identifiers; never to the UI.
- Budget: one golden run per upgrade is minutes; the adapter diff is bounded to nodekit.

## 4. The lossy loop and the pencil scene (verification without screenshots)
Owner's analysis (verbatim, condensed): "from language to 3D is information expansion, from 3D to 2D is contraction, from 2D to language is destruction; the loop is very lossy."
The fix: never make the 2D image part of the loop.
- THE PENCIL SCENE: the compiler emits, from the same pack, a coarse PROXY in 3D: per part a bounding volume or its cage (boxes, lathe-of-profiles, tube along the path) at the exact frames, with the frames tree drawn as a skeleton. It is cheap (no detail), it is 3D, it is versioned with the pack (its fingerprint is in the proof block), and it is what the owner or the model inspects ONCE (a wireframe object in the live Blender, or one sheet) to approve the proposition before detail exists.
- 3D-TO-3D VERIFICATION (lossless for what we build): the detailed build is compared to the proxy numerically per part: bounds containment (detail within proxy tolerance), contact pairs as declared, the dimension table vs the measured/owner numbers. No pixels. These are the gates of the make round.
- 2D-TO-3D HAPPENS ONCE, BY MEASUREMENT: for reference work (C), the full-resolution frames are measured into silhouettes and section curves that BECOME the pencil scene (curves -> cage), so the reference enters as numbers once, not as a screenshot per iteration.
- 3D-TO-2D-TO-LANGUAGE ONLY AT THE END, ON A DIFF: one render from the reference camera, diffed against the reference image, and the model reads the DIFF image once (S6), never the whole object repeatedly.
- The loop becomes: language -> pack (cheap, exact) -> pencil scene (3D, approved once) -> build (3D) -> 3D-vs-3D gates (numbers) -> fix by rule -> ... -> one diff image at the end. Information is destroyed nowhere we iterate.

## 5. Slices (each with acceptance; the first starts now)
S1 THE STATION BY CONSTRUCTION (day 1): station pack -> assembler -> compiler -> Geometry Nodes build in the worker; joints = pins through bores by frames on both parts (no clearances); rod telescopes (StretchLink); staggered pads jointed; numpy floating probe inside the make round (< 1 s at 45 parts); THE PENCIL SCENE emitted from the pack and compared per part. ACCEPT: exact 0 AND zero undeclared floating in rest, stroke 0.15, swing_a 3, pad_pitch 8; every detail part within its proxy bounds; rebuild bit-identical; agent-side cost = the 1,719-token pack; first-round pass.
S2 CONTRACTS (day 2): requires/ensures for all verbs at assembly and build; wrong-copy suite for every verb (red by design, green after).
S3 LIBRARY (days 2-3): packs/ with proofs; ISO fastener tables; five attachment types; demo A (bolted flange) from library packs only: <= 5 min, <= 4 model calls, zero floating.
S4 SCISSOR LIFT (day 3): demo B from the downloaded file via analyze_hierarchy; joints live in the viewport.
S5 ARRAY (days 3-4): station 21 x 5 as ONE object, actuated (Squash, Contact, StrokeWave), rows coupled (RBF); exact 0 and zero undeclared floating in rest and actuated states.
S6 REFERENCE ACCURACY (days 4-5): full-resolution measurement -> silhouettes/sections -> the pencil scene from curves -> rv/lf+/sw; the view-diff checker (one render from the reference camera, per-part edge and silhouette delta, one diff image). ACCEPT: the hub rebuilt from measured curves with the delta reported.
S7 CAR SCALE TEST (days 5-6): the GT opcodes (sd, bl, ii, cr, ry, dc, lf+) in nodekit microcode; a whole car as a scene tree of frames + ~200 families; <= 60k tokens of packs; the day-3 bars per family.
S8 PARALLEL SHOTS (after S5): N packs per family, verified in parallel, best by gates then diff.

## 6. Rewrite scope (ruled)
Rewritten: the make plugin's program format (Python templates -> packs + compiler); the agent-facing surface (skills -> the ISA reference ~12k tokens + assembler errors); the check layer (probes in-process, the pencil scene and 3D-vs-3D gates). Kept: nodekit graph.py and rig.py as microcode behind version adapters; the worker/live bridge; live show; blend_study and float_probe as the analyzers.
