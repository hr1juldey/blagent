# Blagent Intelligence Doctrine — reflexes vs direction

Project ruling, 2026-12-18 (binding):

"The Cactus stack only gives you the nervous system. What it does not
give is intelligence, and intelligence has to be broken down into two
parts."

## The two parts

  1. LEARNED REFLEXES — low-level execution (the local tier):
     decomposing a goal into ops, spawning a cube, moving things,
     running the check loop, reading gate reports, fixing and
     retrying within tolerance. This is the worker tier: Needle over
     the catalog, p-code loops, gate fixes. Cheap, fast, repetitive,
     correct-by-rails. It may later be a fine-tuned small model
     (LoRA on a 16-150 MB module) — a "bonsai-class" local model
     that must deliver MORE THAN 30 TOKENS PER SECOND from RAM or
     GPU.

  2. SHORT DIRECTION — choreography and art direction (the guide
     tier, stays with the API model):
     what the shot IS, the quality contract, style and camera
     decisions, milestone adjudication, taste. Rare calls, high
     value. anthropic SDK (or any frontier API) — never local.

The balance is the product: reflexes burn zero API tokens and never
touch taste; direction never spell-checks op args. The boundary is
the catalog contract itself — everything expressible as a Plan is a
reflex; everything that decides WHICH Plan matters is direction.

## Standing rulings from the same message

- The contract and the software must work FIRST. Who runs it (which
  model, CPU or GPU) is an afterthought — the model slots are already
  swappable by design, which is why this is safe.
- Python is 3.12+ (repo migrated 2026-12-18: 3.12.16, 33 tests
  green). The Blender-side addon stays stdlib-only so Blender's own
  embedded Python version never constrains the host package.

Out of scope until the project lead says otherwise: any fine-tuning work.
The only thing being built now is the contract and the engine.

## Where the split lives in the code

  agent/router (P2)  — confidence policy: reflex-level intents route
                       to the local model; direction-level intents
                       (new StyleContract, camera purpose, milestone
                       disagreement) route to the guide.
  The line is measurable: an intent that compiles to a Plan against
  the existing contracts is a reflex. An intent that CHANGES a
  contract (style, camera purpose, gate thresholds) is direction.
