# I5: what the vision models can be trusted for, measured on the owner's photo (28 Dec)

The card's question (room M, I5): agreement per field of the local vision model and the cloud
model against the OWNER's labels, on 20 crops of his photos, with the server's json_schema
path verified once end to end. This is a measurement, not a build of Claude's method: his
`blagent_see.py` is used as received (byte for byte, the study's copies) for the parts that
are his -- `measure()`, `sheet()`, `question()` -- and nothing of his pipeline was absorbed.

## 1. The input, and the one thing that was missing

Source: `~/Downloads/stairwell_photo.jpg` (675x899), the owner's real photo of the stairwell
room -- the only one of his photos whose contents he has described in his own words (the
recorded quotes live in `src/blagent/smith/examples/reference_answers.py`, dated 26 Dec).
20 crops were cut from it (table in `crops.py`, every quad from the hand-read inventory
boxes or inside them; crop placement was probe-checked before use -- two early wall crops
landed on the ceiling and on a shelf, both replaced).

The owner's labels: **substance** exists for 13 of 20 crops, from his recorded words
(painted plaster wall; "a cloth to cover the alcove, 2 pieces of a torn saree"; "the sari
and the other women's clothes"). **Finish and cause: no owner labels exist anywhere in the
repo.** Nothing was invented to fill them: those fields are reported as unlabelled and stay
`assumed`. The 7 unlabelled crops are exactly the ones whose substance his words never
fixed (the tin ceiling, the blue drum, the corrugated sheet, a stair tread, the door leaf,
the meter box, the open floor). `owner_label_sheet.md` carries the empty slots; the moment
he fills it, `uv run python score.py` re-prints every number.

## 2. The sheet, the S.sheet way

`see.measure()` + `see.sheet()` as received: each crop rectified to the 160 px patch,
de-lit, k-means into 2-4 regions, then the sheet (the patch, then each mask in magenta,
upscaled 2x) -- the one image the model sees, in `sheets/`. Measured layer numbers per crop
in `measured.json` [tag: measured, this run]. Observed, matching STUDY verdict 2: a sari
print becomes 4 regions; one-colour walls become 2-3.

## 3. The json_schema path, verified once, end to end (three checks)

Target: the local server (bonsai2.5-27b, 127.0.0.1:8188, the harness's own engine,
`--structured-output` in its launch line). File: `json_schema_check.json` [tag: measured].

- **A (positive)**: one request WITH `response_format json_schema` (see.question()'s real
  schema) -> reply parses and validates with `M.validate` with zero errors, 7.5 s.
- **B (negative control, re-asked in full)**: the SAME prompt and image WITHOUT the flag ->
  the reply is JSON of the model's own shape (a top-level array, `"material": "fabric"`
  where the schema demands `substance` in {dielectric, metal, lighting_only}); it parses
  but fails validation. The constraint comes from the schema path, not the prompt.
- **C (grammar proof)**: a schema whose only allowed substance value is `forced_choice_only`
  (a word the prompt never mentions) -> every layer's substance comes back exactly that
  value. The decoder is grammar-constrained server-side; it cannot emit anything else.

Then all 20 crops ran through the same path: **20 of 20 replies valid against the schema on
the first attempt** (the see.run() error-feedback retry loop never had to fire). 4.3-7.5 s
per crop, 111 s total [tag: measured].

The cloud model went through the zai-vision connector (`mcp__zai_vision__analyze_image`),
same question text, the schema described in the prompt only: **20 of 20 replies also came
back schema-conformant** -- good prompt compliance, but unenforced by construction.

## 4. The agreement table, per field

| field | owner ground truth | local bonsai | cloud zai-vision | verdict |
|---|---|---|---|---|
| substance | 13 crops (quoted) | 13/13 = 100% | 13/13 = 100% | passes the 90% line, with the caveat below |
| cause | none exists | no number | no number | stays `assumed`; alternate source: placement in world metres (I8) + the harness's relations |
| finish | none exists | no number | no number | stays `assumed`; alternate: two-light reflectance fit (I9) |
| relief | none exists | no number | no number | stays `assumed`; alternate: I9 / stays assumed |
| pattern | none exists | no number | no number | stays `assumed`; alternate: operators as code (I11) |
| width_m | none exists | 1.2 on 18 of 20 crops | scattered 0.05-1.5 | `assumed`; alternate source: the camera solve (gridcam/room measure) -- see 5 |
| base_albedo | none exists | no number | no number | `assumed`; alternate: delight measurement (I3) + I9 |
| light | none exists | no number | no number | `assumed`; alternate: the scene light solve |

Scoring rule, fixed before the numbers were looked at (`score.py`): the crop's model answer
is the substance of the answer item with `region == 0` (the largest measured region, the
intended substrate); majority-vote over regions is reported alongside (bonsai 7/8, cloud
10/11 on the crops where a majority exists; the rest are ties).

**The caveat that decides how much the 100% is worth:** all 13 owner labels are
`dielectric` (plaster and cloth). A policy that answers "dielectric" whatever it sees
scores 100% on this set -- and bonsai is exactly that policy: it answered dielectric on all
20 crops, including the corrugated tin ceiling (the cloud model called that one `metal`,
which is the better read). So the 90% line is met on the measured subset, but the subset
has one class in it; metal/lighting_only discrimination is UNMEASURED, and the crops that
would measure it are precisely the 7 waiting for the owner's labels. Model-vs-model
substance agreement is 18/20, and both disagreements (ceiling_tin: dielectric vs metal;
corrugated_sheet: dielectric vs lighting_only) fall in the unlabelled seven.

## 5. What the runs measured beyond the table

- **Metres do not come out of a model (verdict 7, now with a number):** bonsai returned
  width_m = 1.2 on 18 of 20 crops (0.3 twice) -- a constant, not an estimate; the cloud
  scattered 0.05-1.5 with no relation to the true patch widths (never computed here; the
  room card's f is 850, assumed). Both models' width_m must be treated as filler.
- **The name field (free text):** the cloud model's names are specific and mostly right
  ("weathered teal plaster wall", "red floral printed curtain fabric", "blue HDPE chemical
  drum", "painted wooden cabinet door panel"); it still misread a white cloth as "bark log
  with white mould" and a stair tread as "tree bark". Bonsai's names are coarse ("wall",
  "patch", "corner" on six crops) but right where it counts for the harness ("corrugated
  wall", "wooden_cabinet", "Astra paint can", "red floral fabric"). Consistent with the
  blockout finding: naming is usable, pointing is not, and here naming is what was asked.
- **Cost:** the local model judged a crop in 4.3-7.5 s (111 s for all 20), roughly the
  price Claude's lecture assumed for the model step; the measurement and the fit (0.5 s and
  ~15 s per STUDY) stay the cheap parts.

## 6. Per-field verdicts with provenance tags

- substance [owner-quoted x13, measured]: both models 13/13 on the labelled set; single-
  class set, discrimination pending the owner's labels. TRUSTED for dielectric-vs-rest on
  this room's surfaces; NOT trusted for metal until a labelled metal crop exists.
- cause [assumed]: no owner label exists; no number claimed. Alternate source named on the
  card: metres-and-relations placement (I8).
- finish, relief, base_albedo, light [assumed]: same; alternates I3/I9 or stay assumed.
- pattern [assumed]: the models answer it, but nothing checks it; operators as code (I11).
- width_m [assumed, models measured useless]: the camera solve is the source (gridcam).
- json_schema path [measured]: verified three ways (A/B/C); 20/20 valid first-attempt.

## 7. What is still open

1. The owner's labels for finish and cause on all 20 crops, and substance on the 7
   unlabelled ones (the metal cases are the interesting ones). `owner_label_sheet.md`,
   then `uv run python score.py`.
2. A labelled set with more than one substance class (his metals: the steel tumbler, the
   tin sheet, the corrugated ceiling) before the 90% line is treated as discriminating.

## 8. Files (all under docs/design/materials_2026-12-28/i5/)

crops.py (the 20 quads + the label table with quotes), make_sheets.py, ask_bonsai.py,
json_schema_verify2.py, json_schema_verify3.py, score.py, sheets/ (20 sheet images),
measured.json, questions.json, cloud_prompts.json, bonsai.json (raw replies kept),
cloud_raw.json + cloud_raw2.json (the connector's verbatim replies),
json_schema_check.json, agreement.json, owner_label_sheet.md, REPORT.md.

No Blender scene was touched: bpy ran as a module for image load/save only (probe style),
and the bonsai server was used read-only over HTTP.
