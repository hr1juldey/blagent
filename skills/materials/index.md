# Materials skill tree (router)

Real-world material and weathering knowledge for the Hitch harness, packaged the owner's way: each lesson is a set of
numbered rules with the number and its unit, the fault it prevents, the gate id that CODE-ENFORCES it (a test that
can fail) and how to apply it; a machine-readable index (skills/index.json) says when to load which; the selector
(`blagent.smith.skills.for_task`) injects only the lessons a stage needs. Every rule is a LAW with its unit; the house
numbers in the lessons and the gate comments are the measured evidence behind a constant, never the scope of the rule.
The gates live in src/blagent/smith/skill_gates.py: every threshold a module constant, every family band an entry of
`FAMILIES`, every scene read in role words (wall, window, door, panel, member).

## What generalises, and how

- **Family is declared, then inferred, else generic.** `claim['family']` in ('lime', 'stone', 'timber', 'metal',
  'generic') or a name added by data (`skill_gates.add_family('tile', contrast_min=6.0, ...)`). A family rule (lime
  brightness, masonry, sheen on porous minerals, the base coat's octaves) SKIPS with an ok row for a family without that
  band; the sanity set applies to every family with the family's bar: albedo 0.02..0.90, albedo contrast, roughness
  spread, the damage lip, the normal chain, the micro band, part-local frames, cracks.
- **Texture bands live at one pixel pitch** (3.6 mm/px: 960 px across 3.5 m). The input carries its pitch; a crop more
  than 10 percent off it is refused with a plain message, never rescaled. Shadow ratio, global range and the AOVs are
  pitch-independent.
- **Geometry is per area and per role.** A wall reads faces per m² (< 50,000); a member's silhouette band comes from its
  family (timber 2..6 mm; a straight metal member has none); a scene without a role skips that role's gates.

## The lessons (one file each, under 120 lines)

| # | lesson | what it holds | gates |
|---|--------|---------------|-------|
| 01 | `bump-physics` | heights in mm at Distance .001 m; slope = relief / lip; lip = soft x size / 2.0; a damage layer's lip >= 40 deg | `G_BUMP_SLOPE` |
| 02 | `pixel-sampling` | pixel Nyquist 1/(2 x pixel): 137/m at 960 px over 3.5 m; micro octaves under 0.85 x it: 45/m + 110/m, detail 5/3, persistence .65 | `G_MICRO_BAND` |
| 03 | `normal-chain` | meso Bump -> micro Bump (Normal chained) -> one Principled BSDF | `G_NORMAL_CHAIN` |
| 04 | `wall-local-frames` | wall_z / wall_h, panel_v, h_above_sill, d_frame, d_under_beam; never world z (a part above or below the band is blind) | `G_CAUSALITY_FRAME` `G_CAUSE_REACH` `G_WALL_FRAME` `G_UPPER_STOREY` |
| 05 | `pbr-ranges` | the family table; albedo .02-.90; contrast and roughness spread by family; sheen .25/.85 on porous families; damp = coat .25-.35; lime linear Y .42-.56 | `G_ALBEDO_SANITY` `G_LIME_LUMA` `G_ALBEDO_CONTRAST` `G_ROUGH_SPREAD` `G_SHEEN_COAT` |
| 06 | `nonstationary-detail` | detail 6-8 at persistence .62-.68 where recorded; stretched detail-1 = curtains; cracks warped + gated + open-ended; masonry = blocks + recessed mortar + per-block value/tilt; timber checks 40:1 | `G_DETAIL_PERSISTENCE` `G_CRACKS_SHAPE` `G_STONE_MASONRY` `G_STREAK_PERIODICITY` |
| 07 | `geometry-vs-shader` | the split; wall < 50k faces/m², Subsurf <= 1 on members; windows >= 350 faces recessed >= .08 m; panel displaced >= 8 mm; member edge RMS by family | `G_FACE_BUDGET` `G_SUBSURF` `G_WINDOW_DETAIL` `G_PANEL_DISPLACEMENT` `G_MEMBER_SILHOUETTE` |
| 08 | `lighting-ratio` | sun 18-28 deg off the hero plane (|N.L| .30-.47), sun .65-.80, world .08-.10, exposure -.8..-1.1; shadows >= 3.2:1; p5/p50/p95 .04-.09/.42-.52/.80-.88 | `G_LIGHT_RIG` `G_SHADOW_RATIO` `G_GLOBAL_RANGE` |
| 09 | `qa-gates` | the numeric bands at the reference pitch and the procedure: patch std .05-.085, gradient .010-.025, hp retention >= .65, streak peak < .20, tilted normals 6-18 percent; a missing role or band skips, never fails | `G_PATCH_TEXTURE` `G_STREAK_PERIODICITY` `G_ROUGH_AOV` `G_NORMAL_AOV` `G_SHADOW_RATIO` `G_GLOBAL_RANGE` `G_UPPER_STOREY` |

## Context management: load what the stage needs, nothing else

    from blagent.smith import skills, skill_gates
    card = skills.for_task('claim-author')            # {'stage', 'lessons': [{id, title, file, gates, lines}], 'hint', 'chars'}
    body = skills.load(card['lessons'][0]['id'])      # the numbered rules
    rows = skill_gates.run_claim(claim, scene)        # the gates that can fail (claim['family'] picks the bands)
    print(skill_gates.line(rows))                     # '3 gate findings: G_BUMP_SLOPE 1, ...'
    print(skills.lesson_for_gate(skill_gates.failed(rows)[0]['gate']))   # the lesson to load for the first failure

Stages (skills/index.json `stages`, in load order): `claim-author` 05 01 06 04 | `weathering` 04 06 01 05 |
`lighting` 08 | `qa-render` 09 08 02 | `shader-compile` 03 01 02 | `geometry` 07 04 | `asset` 05 01 02 09 |
`stone` 06 05 04 | `timber` 06 07 05. Free tags work without a stage (`skills.for_task(['roof', 'tiles', 'metal'])`,
`skills.search('melted wax lip')`); an unknown vocabulary returns an empty set, never a crash. Each stage carries a hint
(<= 600 chars) that states its rules in one line each; the lesson bodies are the numbers.

Wiring into the cards (models.py) is deferred: nothing in models.py or matclaim.py changes on this branch. The call
above is the documented entry point; a one-line hook in the card builder (`card['skill'] = skills.for_task(stage)`)
is the additive change when the owner wants it.

## Order of work for a material pass

1. Claim: declare the family, write or review the claim (stage `claim-author`), then `skill_gates.run_claim(claim, scene)`.
2. Compile: `run_shader(describe(material))` (stage `shader-compile`): the chain and the micro band.
3. Geometry (stage `geometry`): `run_scene(scene, claim)` in role words: faces per m², openings, displacement, silhouettes.
4. Light (stage `lighting`): `lighting(scene)`.
5. Render at >= 128 spp with albedo + normal denoise passes, read the ROIs (with their pitch), the AOVs and the mesh
   probes (stage `qa-render`): `run_image(...)`; eyes last.

## Pack check (tests/smith/test_skill_gates.py)

Every gate id named in these files exists in skill_gates.GATES, has a `test_G_<id>` that lets it fail with a number
and passes the good case, and is taught by exactly the lesson the index names; every lesson file exists under its
cap and carries numbered rules, its gate ids and a Verify block with the exact command; the index's stages resolve to
real lessons; the selector's hint is under its cap and every lesson loads from the repo with no side channel; no trigger,
stage or user-facing row names a house; a declared family gates a neutrally named claim, a made-up family added by dict
entry is gated, a wrong pitch is refused, a wall is read per square metre, a missing role skips.

    PYTHONPATH=src .venv/bin/python -m pytest tests/smith/test_skill_gates.py -q

## Open (named so nothing is declared done early)

- `describe_material(mat)`: the probe that reads a compiled material's normal chain into the dict `G_NORMAL_CHAIN` and
  `G_MICRO_BAND` read; the scene probe that fills `run_scene`'s dict from the evaluated depsgraph (faces and areas).
- Bands for families other than lime are adopted where marked, not measured: record them (a dict entry) as references are.
- The Geometry Nodes side of lesson 04 (`panel_v`, `h_above_sill`, `d_frame`, `d_under_beam` on every panel) and of
  lesson 07 (shingle and tile jitter, weave sticks); gates for the ground puddles and the shingles.
- Branch note: this tree is built on `main`; the claim compiler (matclaim), the weathering scripts and the consult
  document live on the materials-lab line. Every file here is new, so the branch applies onto it unchanged.
