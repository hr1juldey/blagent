# PART capability specification v0.5 (ChatGPT's answer of 26 Dec 2026, condensed verbatim in structure, with the harness reconciliation)

Source: the owner relayed ChatGPT's answer (no files) to a four question brief (package schema for a
part, publication requirements, webcam question mode, five traps). Condensed here; nothing added to
its content except the RECONCILIATION section, which says what we adopt, change or already have.

Core rule: a PART is a tested, executable unit of reusable 3D knowledge, not a document or a prompt.
The unit of learning is the PART. The unit of context is the card. The unit of proof is the test.

## 1. The package (schema 1.0), one JSON per part

manifest: part_id (geometry.bucket.frustum), version, status (candidate | published), name, domain,
task_classes (identify, construct, place), requires (camera.project, spatial.support), provides,
backends (geometry_nodes), card_ids, entrypoint (build_bucket).

mathematics[]: id, concept, equation (r(z) = r_bottom + (r_top - r_bottom) z / h), variables with
units, assumptions, valid_domain, invariants (positive_volume). One entry per physical relation
(floor_contact: z_object_min = z_support_max; assumptions: static placement, known support surface).

executable_graph: backend, asset_id (GN_Bucket_v1), asset_hash (sha256 of the graph), interface_version,
inputs, outputs (geometry, contact_bounds), deterministic true, seed_policy explicit.

parameters[]: id, type, unit, default, range, dependencies, exposed_to_model. The boundary is the
point: most parameters are owned by deterministic executors; the model touches few.

visual_examples[]: example_id, role (reproduction | transfer), image_ref, crop_ref, camera_ref,
annotations (silhouette, rim, base, floor_contact).

tests: reproduction (fixture, metrics: silhouette_iou, height_ratio, taper_ratio);
parameter_prediction (parameter, perturbations, expected_effect as a direction);
quantitative_prediction (three or more values, error at most 10 percent); transfer (fixture on
another surface, scale_factors 0.5 and 2.0, invariants); variation (five seeds); gates (metric,
operator, threshold, unit, hard).

provenance: sources, timestamps, extraction_method (tutorial_or_demonstration), author, license,
version_history.

failure_modes[]: id, symptom, detector, severity, recovery (the action menu for that failure).

## 2. The model facing card (bucket)

TASK: identify the construction and support relationship of the visible container. AVAILABLE PART:
GN_Bucket_v1. OBSERVATION: one crop with the container and its visible contact with the floor.
Determine: open cylinder, tapered bucket or other; top wider or narrower than the base; rests on
the visible floor; which properties are uncertain. Do not estimate metres, invent hidden dimensions
or calculate camera coordinates (code owns those). Ask for another view when evidence is
insufficient. Return one JSON: part_id, shape, taper (outward | inward | none | unknown), support
(rests_on | not_supported | unknown), visible_bbox, confidence, unknowns[], needs[].

Retrieval rule: card and crop sufficient -> execute; missing asset interface -> retrieve that
interface; missing mathematics -> retrieve that card; unknown physical relation -> retrieve it;
visual ambiguity -> better crop or second view; validation failure -> retrieve the failure
knowledge; still ambiguous after ONE expansion -> ask the human. Hard limit: one additional
knowledge expansion per decision; never inject the whole package.

## 3. Publication requirements (a part is published only if every hard gate passes)

reproduction: recreates its worked example (all hard gates; silhouette IoU high where applicable).
parameter_prediction: for every tested perturbation the model predicts the direction of the effect
before the graph runs. quantitative_prediction: declared measurable effects predicted within 10
percent. surface_transfer: all physical invariants on another substrate and support. scale_transfer:
0.5x and 2x, normalised geometry error at most 5 percent, constraints pass. variation: five seeds,
all hard gates. The staircase damage part keeps its seven gates: count, spread, size, lattice,
exposure, brick, chisel.

Protocol: freeze part version, source example, seed, camera; give the model only its card and one
crop; collect predictions before executing; execute through the deterministic builder; run
independent validators; compare against the reference fixture, never against the model's own
proposal; repeat on held out fixtures; publish only on all pass.

Immutable failure record: failure_id, part_id, part_version, test_id, fixture_id, seed, gate_id,
expected{}, observed{}, failure_class, evidence_refs, card_hash, retrieved_context_refs,
model_profile, diagnosis, diagnosis_status (unconfirmed), recovery_action, resolved_by_version.
Versioning rule: v1.1 inherits unresolved v1.0 failures as regression fixtures and cannot rewrite
their history. Learning rule: a pass establishes capability under tested conditions, not universal
understanding.

## 4. Webcam question mode

Evidence schema: observation_id, target_property (shape | support | material); capture (source,
timestamp, frames, resolution, calibration refs, pose_confidence); views[] (frame, relative angle
with uncertainty, visibility, occlusions); measurements[] (property, value, unit, method
known_scale | stereo | user_measurement | unknown, uncertainty); geometry_evidence (silhouettes,
landmarks, edge curves, relative dimensions, candidate shapes); support_evidence (subject, support,
relation rests_on | leans_against | suspended | unknown, contact region, contact plane,
confidence); material_evidence (colour, roughness hypotheses, specular, transmission, texture
scale, lighting, identity unknown); human_confirmations; uncertainties; provenance.

What the harness may ask: show the opposite side (shape); move the camera sideways (depth);
measure one known length (metric size); show the contact from a lower angle (support); move the
light or camera to reveal highlights (roughness); what is it made from (identity); rotate or a
second view (hidden geometry).

Sufficiency: basic silhouette -> a geometry hypothesis; metric geometry -> a calibrated view plus
a scale anchor, or several views; hidden shape -> two non collinear views; support -> visible
contact, support plane, consistent evidence -> a solvable constraint; material appearance ->
controlled lighting observations -> a recipe candidate; identity -> distinguishing evidence or a
human confirmation. Publication levels: NOTE (isolated observation), CANDIDATE (evidenced,
executable, awaiting tests), PUBLISHED (suite passes). One webcam observation can refine an
existing part's evidence or fixture; it cannot establish a universal rule alone.

## 5. Five traps

transcripts as skills (memorisation mistaken for understanding) -> executable knowledge and
reproduction tests; loading whole packages (context dilution) -> small cards and targeted leases;
embeddings or visual confidence as truth -> independent evidence channels and deterministic
validators; publishing from one example -> held out reproduction, prediction and transfer
fixtures; a LoRA or an agent per capability -> shared model, versioned PART registry, common
evaluators.

v0.5 acceptance: a user submits a tutorial, demonstration or worked example; the harness converts
it into a candidate PART, runs its reproduction and transfer tests, records failures, publishes it,
without inserting the knowledge into every model call.

## RECONCILIATION (orchestrator, 26 Dec 2026): what we adopt, change, already have

Adopt as is: the three units sentence (part, card, test); exposed_to_model (our parts.part(needs,
opts) already splits code owned from model asked: the flag goes into the manifest); the package
schema as the manifest schema of capabilities.py (it has tag matching and failure modes; it lacks
mathematics, parameter ranges and dependencies, tests, provenance: add them); the publication suite
as G0 (worked example per part becomes: reproduction, parameter prediction, surface transfer,
scale transfer, variation); the immutable failure record as the ledger's row schema (R1's Failure
rows gain part_id, part_version, test_id, fixture_id, seed, resolved_by_version); the inheritance
rule (unresolved failures become regression fixtures); the one expansion per decision rule (for the
harness's own skill and docs, G2); the webcam evidence schema and the three publication levels as
the ingestion policy (later phase, after R7); the five traps as laws.

Change: silhouette IoU 0.95 is not a bar for photo fixtures (our best box overlap is 0.86 and
silhouettes from a photo carry the photo's own noise); every bar is set the way the staircase gates
were: from measured controls (the photo against itself, the 95th percentile), then written into the
manifest with how it was measured. The model facing card: keep our typed fields and validators (the
example card's open questions and free lists invite prose); take its one rule, ask for another view
when evidence is insufficient, as the needs field the policy reads (R5, R7). Failure recovery lists
are the priors of a class; the ledger's measured p_fix replaces them (design Q4).

Already have: cards under 2400 characters with one crop and typed JSON; validators and fix cards;
gates that can fail; the staircase's seven gates with variation and transfer; capabilities
manifests with failure modes; geometry signatures (signature.py) as the asset hash; the recovery
design (R1 to R7).

Order added to the plan: G0 becomes the publication suite (after R7); the manifest extension and
the ledger fields ride with R5 (executors) and G0; the benchmark gains the parameter prediction case
(four cases: direction of a perturbation on four parameters) with R6.
