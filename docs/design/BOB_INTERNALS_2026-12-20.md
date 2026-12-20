# Bob, how it is BUILT (read from a shallow clone at ~/.hermes/cache/scratch/bob_src, 20 Dec 2026 18:30)

## The headline
Bob is written ENTIRELY in RATTLE, Anthropic's verified systems language (the one the owner pasted: requires/ensures contracts, the compiler proves the compiled instructions; AnTT proof assistant; formal x86-64/Linux model). Every source is a `.rt` file; Bazel builds two targets (BUILD.bazel): `bob` (the shipped 1.1 MB static binary, proofs skipped, whole-program O3, stripped) and `bob_proved` (same sources; proves every operator, index and float operation in src/ safe, and the kernel's contracts true). MODULE.bazel: Rattle from a checkout of github.com/anthropics/rattle.
So Bob is the first real product of the Rattle stack the owner described, and the reference for "an engine whose kernel is machine-checked".

## The body (15,575 lines of Rattle, src/)
lang.rt 3,561 (lexer, Parser struct, Func/Args, the error helpers), csg.rt 2,903 (the solid kernel), render.rt 2,598 (CPU path tracer), mesh.rt 1,746, ops.rt 1,726, cli.rt 794, export.rt 771 (GLB writer), math.rt 548, text.rt 314, conv.rt 237, real.rt 227, at.rt 105, main.rt 45.

## The proved KERNEL (kernel/)
kernel/README.md: "The part of Bob written in plain Rattle with contracts the compiler proves when it builds the crate. Everything else is in ../src; its proofs are not written yet."
Contracts (function <-> specification in dependent types):
- is_closed(tris, n): a yes means specs.Closed n tris: every corner names one of the first n vertices, no directed edge appears twice, and every edge is matched by its reverse (each edge shared by exactly two triangles in opposite directions) = a closed surface with no gaps and no extra sheets (watertight 2-manifold).
- edges(tris): the three directed edges a->b, b->c, c->a of each triangle, in order.
- in_range(tris, n): yes exactly when every corner is below n.
- glb(json, bin): the bytes of a GLB file laid out as glTF 2.0's Binary glTF Layout says, or None past the 4 GB limit.
kernel/specs/Lib.antt holds the definitions (pack a b = a*2^32+b; flip; Closed; AllBelow; InRange as Types over lists of naturals); proofs/Lib.antt the lemmas and goal answers with an auto tactic as default; proofs/Invariants.antt the loop invariants. Status: PROVED. `bazel build //kernel` exits 0: every ensures holds for every input, checked by Rattle's prover. The README explains the is_closed proof (sorted keys strictly increase, no repeats; each key's reverse present; permutation preserves membership).
Honest limit: the functional correctness of the CSG, the renderer and the language is NOT proved; `bob_proved` proves memory/index/float SAFETY for all of src, not that a boolean is geometrically right.

## The agent-facing language (lang.rt)
One screen. Primitives include loft_prim (sections lofted), sheet_prim, z_sections (sections along z: the same cage idea as the GT car), placements (positions), nums with defaults, truthy. Errors: not_number, bad_arg, missing, bad_at, and `closest()` by edit distance: "did you mean" (our "nearest valid form"). The per-part checks are produced here and in cli.rt (the report line V= F= WT= NM= B= g= vol= bbox): 'closed solid' (lang.rt 2487, ops.rt 381) and 'almost touch' (lang.rt 2672): the gap between parts that are not joined, our floating gate.

## The discipline around it
Bazel + Rattle targets; a bench/ (1.3 MB) with results and figures (407x/192x vs Blender, 4.3x/1.9x vs Sculta); token cost measured per version (0.1.10: 18 % fewer than 0.1.9, half of 0.1.6) for SKILL.md + `bob spec` + eval --json on 32 test parts and 3 common errors; an MCP server; dist/ the binary; tools/ (install, strip).

## What it means for the Blender agent
1. THE SHAPE MATCHES THE OWNER'S STACK: a tiny PROVED kernel (closed solid, range, the file container) with contracts as types, a large safe-but-unproved body, a one-screen language with nearest-form errors, per-part checks, tokens measured per release. That is the three-layer architecture with the bottom layer proved.
2. OUR KERNEL CANDIDATES (small, pure, numeric: the right size to prove): is_closed (manifold), gap(a, b) < eps for declared contacts (our floating gate), empty intersection for distinct parts (our exact clash), containment of detail bounds in proxy bounds (the pencil gate), the fingerprint. Today they are Python/numpy with wrong-copy tests; they are exactly what a Rattle port would prove first if we ever want machine-checked checks. Record as a later option, not now.
3. THEIR LIMIT IS OUR OPENING: Bob proves its kernel and checks parts, but has no assembly proofs (no contact-by-construction, no attachment types, no scene tree with parentage, no rig), no Geometry Nodes instancing, no live Blender. Our attachment grammar and 3D-vs-3D pencil gate are beyond what Bob checks ('almost touch' is a warning; ours is a refused build).
4. TOKENS: their spec is ~1,000 tokens; ours 12k target: cut the reference to the opcodes + contracts table in the notation's own header form (the .type lines already carry the formats).
