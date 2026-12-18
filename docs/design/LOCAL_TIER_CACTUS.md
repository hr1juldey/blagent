# Blagent Local Tier — the Cactus Compute stack

Owner ruling, 2026-12-18: interaction and iteration speed come from the
Cactus stack (cactuscompute.com) — small hyper-efficient models on one
CPU engine, `pip install cactus-compute` (installed: 4.3.1). Their
hosted fine-tuning costs money; we reverse-engineer / re-implement the
equivalent on our own computer with our own data LATER. For now we use
the engine and the models; the journal is already collecting our
training data (see §4).

## 1. The three models and their blagent roles

| Model | Size | Role in blagent |
|---|---|---|
| Needle 3 | 8–29 MB, laddered 2L–20L | WORKER BRAIN: intent -> catalog tool calls |
| Mirage | 21.6 MB | EYE: crop gates, mask-IoU, reference ingest (SYSTEM_DESIGN §2a) |
| Whistle | 16.9 MB | EAR: voice steering in the Blender panel |

All three load into the same C++ CPU engine, one process, no GPU
contention with renders. 11 ms first token (Whistle), 400–4k tok/s
decode (Needle on a Pi 5; desktop faster).

## 2. Needle is the worker-tier intent compiler, off the shelf

Needle's own product surface maps 1:1 onto blagent's contract:

  Needle                    Blagent
  -----------------------   ----------------------------------------
  tool definitions          the op catalog (compact_json, ~900 tok)
  function_calls[]          a Plan (ops list) — validated by ours
  confidence + floor        the router: >=0.7 act, else confirm/
                            escalate to the guide tier
  suppressed_calls          refusals that reach the user, not a guess
  triggers (regex)          gate/verb routing for critical intents
  extraction schema         StyleContract / CameraSheet fields
  embeddings                catalog search + duplicate-delta collapse

The critical design consequence: Needle's confidence head IS the
escalation trigger of W-1/G5. A low-confidence intent never becomes a
silent wrong mutation — it becomes `suppressed_calls` shown to the
user, exactly the fail-open vetting law (a wrong bone that moves is
worse than a right bone that does not).

Needle's own writing advice matches our catalog laws: narrow tools
with plain descriptions beat broad ones; required args without
evidence are withheld, not guessed; keep the per-turn toolset small.
Our catalog was designed to the same rules — no adapter needed.

## 3. Voice steering (the panel's fastest surface)

Whistle transcribes in-panel speech with word timestamps and keyword
biasing. Bias the vocabulary with OUR nouns: object names from the
digest, op names from the catalog, gate names. "cube neeche utaar"
-> "cube ... down" -> delta on transform.set_location. The steering
vocabulary (WORKFLOWS §3.3) gets a voice path at zero marginal cost.
7 languages incl. Hindi-adjacent code-switching is NOT covered (en,
de, fr, es, it, nl, pl) — the compiled-delta path still works from
free text; language coverage is a measured gap, not an assumption.

## 4. The reverse-engineering plan (later, on our hardware)

Phase R1 (observe): Needle LoRA on the frozen base is their hosted
path; the local path exists (`--lora adapter.safetensors` on
`cactus build`). We fine-tune nothing yet.
Phase R2 (data): blagent's journal IS the dataset — every plan,
refusal, gate result, override, and user correction is already
recorded in typed form (preference ledger + host_log of pcode).
Phase R3 (train): LoRA Needle on journaled trajectories on the RTX
3060 (owner's card; Chintak's GPU law applies — GPU is Chintak's,
CPU lanes only for blagent until ruled otherwise).
Phase R4 (replace): a tuned .cact subnetwork (4L+) that emits
blagent Plans directly; engine unchanged.
Mirage-equivalent and general-purpose modules: same engine, same
container, same CQ2 quantisation — study their published architecture
posts (HConvGLU, mHC lanes, laddered subnetworks) when we get there.

## 5. What changes in the architecture docs

- SYSTEM_DESIGN §8 worker tier: "local coding model (optional)" is
  now CONCRETE: Needle 3 over the catalog, Mirage for crop gates,
  Whistle for panel voice. anthropic SDK stays the guide tier.
- The router has a numeric policy now (confidence thresholds), not a
  vibes policy.
- Nothing else moves: the contract, gates, digest, p-code and socket
  are model-agnostic by design — that is why this slots in without
  redesign.
