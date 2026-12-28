# Materials skill tree (router)

Real-world material and weathering knowledge for the Hitch harness, packaged the owner's way: each lesson is a set of
numbered rules with the number and its unit, the fault it prevents, the gate id that CODE-ENFORCES it (a test that
can fail) and how to apply it; a machine-readable index (skills/index.json) says when to load which; the selector
(`blagent.smith.skills.for_task`) injects only the lessons a stage needs. The numbers come from the consult on the v26
renders of the medieval house (limewash daub, stone plinth, timber, shingles), the v27 pass that implemented it, and
the lip probe; the gates live in src/blagent/smith/skill_gates.py with every threshold a module constant.

## The lessons (one file each, under 120 lines)

| # | lesson | what it holds | gates |
|---|--------|---------------|-------|
| 01 | `bump-physics` | heights in mm at Distance .001 m; slope = relief / lip; lip = soft x size / 2.0; a damage layer's lip >= 40 deg | `G_BUMP_SLOPE` `G_NORMAL_CHAIN` |
| 02 | `pixel-sampling` | pixel Nyquist 1/(2 x pixel): 137/m at 960 px over 3.5 m; micro octaves under 0.85 x it: 45/m + 110/m, detail 5/3, persistence .65 | `G_MICRO_BAND` |
| 03 | `normal-chain` | meso Bump -> micro Bump (Normal chained) -> one Principled BSDF | `G_NORMAL_CHAIN` |
| 04 | `wall-local-frames` | wall_z / wall_h, panel_v, h_above_sill, d_frame, d_under_beam; never world z (the stilted storey was blind) | `G_CAUSALITY_FRAME` `G_CAUSE_REACH` `G_WALL_FRAME` `G_UPPER_STOREY` |
| 05 | `pbr-ranges` | lime linear Y .42-.56; contrast >= 12:1 (ref 22:1); roughness spread >= .30; sheen .25/.85; damp = coat .25-.35 at rough .38-.50 | `G_LIME_LUMA` `G_ALBEDO_CONTRAST` `G_ROUGH_SPREAD` `G_SHEEN_COAT` |
| 06 | `nonstationary-detail` | detail 6-8 at persistence .62-.68; stretched detail-1 = curtains; cracks warped + gated + open-ended; stone = blocks + recessed mortar + per-block value/tilt; timber checks 40:1 | `G_DETAIL_PERSISTENCE` `G_CRACKS_SHAPE` `G_STONE_MASONRY` `G_STREAK_PERIODICITY` |
| 07 | `geometry-vs-shader` | the split; wall < 900k faces, Subsurf <= 1 on timber; windows >= 350 faces recessed >= .08 m; daub displaced >= 8 mm; beam edge RMS 2-6 mm | `G_FACE_BUDGET` `G_SUBSURF` `G_WINDOW_DETAIL` `G_DAUB_DISPLACEMENT` `G_TIMBER_SILHOUETTE` |
| 08 | `lighting-ratio` | sun 18-28 deg off the wall plane (|N.L| .30-.47), sun .65-.80, world .08-.10, exposure -.8..-1.1; shadows >= 3.2:1; p5/p50/p95 .04-.09/.42-.52/.80-.88 | `G_LIGHT_RIG` `G_SHADOW_RATIO` `G_GLOBAL_RANGE` |
| 09 | `qa-gates` | the numeric bands and the procedure: patch std .05-.085, gradient .010-.025, hp retention >= .65, streak peak < .20, tilted normals 6-18 percent | `G_DAUB_PATCH` `G_STREAK_PERIODICITY` `G_ROUGH_AOV` `G_NORMAL_AOV` `G_SHADOW_RATIO` `G_GLOBAL_RANGE` `G_UPPER_STOREY` |

## Context management: load what the stage needs, nothing else

    from blagent.smith import skills, skill_gates
    card = skills.for_task('claim-author')            # {'stage', 'lessons': [{id, title, file, gates, lines}], 'hint', 'chars'}
    body = skills.load(card['lessons'][0]['id'])      # the numbered rules
    rows = skill_gates.run_claim(claim, scene)        # the gates that can fail
    print(skill_gates.line(rows))                     # '3 gate findings: G_BUMP_SLOPE 1, G_LIME_LUMA 1, ... (24 checks)'
    print(skills.lesson_for_gate(skill_gates.failed(rows)[0]['gate']))   # the lesson to load for the first failure

Stages (skills/index.json `stages`, in load order): `claim-author` 05 01 06 04 | `weathering` 04 06 01 05 |
`lighting` 08 | `qa-render` 09 08 02 | `shader-compile` 03 01 02 | `geometry` 07 04 | `stone` 06 05 04 | `timber` 06 07 05.
Free tags work without a stage: `skills.for_task(['curtains', 'streaks'])` or `skills.search('melted wax lip')`.
Each stage carries a hint (<= 600 chars) that states its rules in one line each, so a model card or an agent turn
gets the rules, the gate ids and the files from one call; the lesson bodies are the numbers.

Wiring into the cards (models.py) is deferred: nothing in models.py or matclaim.py changes on this branch. The call
above is the documented entry point; a one-line hook in the card builder (`card['skill'] = skills.for_task(stage)`)
is the additive change when the owner wants it.

## Order of work for a material pass

1. Claim: write or review the claim (stage `claim-author`), then `skill_gates.run_claim(claim, scene)`; fix every row.
2. Compile: `run_shader(describe(material))` (stage `shader-compile`): the chain and the micro band.
3. Geometry (stage `geometry`): `run_scene(scene, claim)`: faces, openings, displacement, silhouettes, the wall frames.
4. Light (stage `lighting`): `lighting(scene)`.
5. Render at >= 128 spp with albedo + normal denoise passes, read the ROIs and AOVs (stage `qa-render`):
   `run_image(...)`; eyes last.

## Pack check (tests/smith/test_skill_gates.py)

Every gate id named in these files exists in skill_gates.GATES, has a `test_G_<id>` that lets it fail with a number
and passes the good case, and is taught by exactly the lesson the index names; every lesson file exists under its
cap and carries numbered rules, its gate ids and a Verify block with the exact command; the index's stages resolve to
real lessons; the selector's hint is under its cap and every lesson loads from the repo with no side channel.

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q

## Open (named so nothing is declared done early)

- `describe_material(mat)`: the probe that reads a compiled material's normal chain into the dict `G_NORMAL_CHAIN` and
  `G_MICRO_BAND` read; the scene probe that fills `run_scene`'s dict from the evaluated depsgraph.
- The Geometry Nodes side of lesson 04 (`panel_v`, `h_above_sill`, `d_frame`, `d_under_beam` on every daub panel) and
  of lesson 07 (shingle jitter, weave sticks); gates for the ground puddles and the shingles.
- Branch note: this tree is built on `main`; the claim compiler (matclaim), the weathering scripts and the consult
  document live on the materials-lab line. Every file here is new, so the branch applies onto it unchanged.
