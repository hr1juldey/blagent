# GNM (Genome) body + face, fitting algorithms, AC9 cloth — and the question of a Blender character add-on

Research of 30 Dec 2026, done before any experiment. Owner's order: primary research first — Google GNM
(Genome) digital humans and fitting algorithms, the `concept.pdf` character sheets, the AC9 Cloth Sim
changelog. Mid-research the owner changed the frame: the target is a **Blender character-studio add-on**
(Character Creator / MetaHuman class), Indian humans only, agent-first (MCP + skills) and human-usable,
**not inside Hitch**, but compatible with it. No experiment was run; nothing was installed; no project
was edited.

Labels: **REPORTED** = the source's own number; **MEASURED** = taken on this machine today
(`nvidia-smi`, `nproc`, `free`, `blender --version`); **ESTIMATE** = mine, unproved; **HYPOTHESIS** =
a path the sources imply but nobody ran. Sources are numbered [n] against the citation ledger
(`~/.hermes/cache/scratch/gnm-research/citations.json`); the rendered block closes the note.

---

## 0. The answer in fifteen lines

1. GNM v4 (Head + Body preview) is real, Apache 2.0, and gives the **geometry half** of the add-on: Head 17,821 vertices / 253 identity / 383 expression / eyes, teeth, tongue; Body 37,105 vertices in one mesh (skin, hands, eyes, teeth, tongue) / 352 identity including 61 per-bone length scales / 383 expression / 64 control joints + 24 twist helpers / 195 DoF / A-pose template 1.708 m [2][3][6][8].
2. What GNM does NOT give: hair, clothes, skin texture, pose correctives, semantic (cm / measurement) controls, any UX, any agent interface, and **no official way to fit the BODY** — the prediction stack is Head-only [2][4].
3. Head quality: 0.748 mm mean scan-to-mesh on 15,000 test scans (FLAME 0.971 mm); 1.683 mm on single-view synthetic fits (FLAME 2.172 mm); photo→head regression GMR 6.00 mm mean vertex error, 3.06 mm neutral pose [5][10].
4. Identity spaces do not transfer: Head 253-dim vs Body `face_*` 100-dim residual; community code calls the overlap weak; the working pattern is fit the Head from images, then fit the Body's head vertex-to-vertex to that Head (FamiliarCharacterPipeline: 17,662 quads exact correspondence) [2][36][39].
5. No Blender add-on exists for GNM Body; several exist for GNM Head only (GPL). No open Indian-character add-on was found in any search [38].
6. Fitting has four working families: dense-landmark optimisation (GNM's own JAX fitter, Head), feed-forward regression (GMR), silhouette/measurement fitting (`gnm-body-fit`, AC9 Measure as an oracle), cross-model transfer (MHR→GNM, MetaHuman→GNM head) [4][31][32][39].
7. `gnm-body-fit`: front + 90° side photo + height (+ optional weight) → GNM Body, 19 measurements (11 circumferences), runs locally, static A-pose, generic head; its calibration data is CC BY-NC → research use only [31].
8. `FamiliarCharacterPipeline` (GPL-3.0): concept image → Meshy head → GNM Head fit → texture → 52 ARKit shapes; MakeHuman set body → GNM Body fit reports height within 1 mm, head 2.2 mm median, body 1.5 mm median; identity rms near 1 is healthy, 2 or more means the model was pushed outside its shape space [39].
9. Our concept: the spec is in numbers (162 cm, 56 kg, shoulder 38, bust 86, waist 71, hips 94, inseam 74, head:body 1:7.2) but the **generated sheet measures ~8.3–8.5 heads**, arms at the sides (not an A-pose), hands at the thighs, feet together, six face panels all closed-mouth with no true profile [concept text; MEASURED by vision read of pg-038, pg-039].
10. The 34-keyframe cut uses the hero in four shots: KF-01 silhouette, KF-09 back-three-quarter silhouette, KF-14 hand + fabric close-up, KF-25 over-shoulder. **No face close-up.** Face fidelity is the least needed layer; hands, shoulder/hair edge, saree drape and the wet look matter most [concept text].
11. AC9 Cloth Sim 0.8.0 (29 Dec, alpha): sewn-pattern cloth in Blender 5.2 + NVIDIA RTX 20–50 on Windows; Linux/AMD only as test ZIPs; GPL-3.0-or-later, free; NVIDIA Newton (VBD) solver on the GPU in a separate process; pleat folds 0–180°, pins, guides, measurement, fabrics, diagnosis, 1,500 frames; no animation during simulation [16][17][18][23][24][25][28][30].
12. This box (MEASURED): Linux, RTX 3060 12 GB, driver 620.85.02, 16 threads, 62 GB RAM, 490 GB free disk, Blender 5.3.0. AC9 needs ≥5.2 and its manifest is `platforms = ["windows-x64"]` → on this box AC9 is a test-ZIP experiment (issue #46), not a supported tool [30][28].
13. Saree in AC9 is unproven everywhere: no saree or unstitched-drape example in the AC9 docs; the only 3D saree precedent found (Google Cloud + Meesho, 2024) **used pre-draped OBJ models**, not simulated cloth [42]; academic Indian-garment work is 2D try-on so far (BD-VITON 2026) [43].
14. The add-on is a real, defensible product: nothing open does Indian-only, GNM-quality, agent-driven characters; the nearest precedents are MPFB2 (GPL, complete but not scanned photoreal), Humanoit (MIT, browser, body+face+strand hair+pattern cloth, MCP), MetaHuman for Blender (GPL, live MetaHuman rig, Epic DNA required), Human Generator (paid), FaceFit (GPL, MCP face fit on MPFB) [45][55][58][59][60]. The **floor** the owner set is CharMorph (his installed build is seenbuklee's v0.4.3, 26–27 Dec 2026: morph levels, Rigify + face rig, hair curves, realtime asset fitting, poses, randomization; no measures, rig only at finalization) [64][65]. CharMorph is also the cheapest **packaging path**: its character database is literally base mesh + per-vertex morph deltas (L1/L2/L3 `.npy`/`.npz`) + `config.yaml` + poses — the GNM linear bases are the same kind of data, so a GNM content pack is a HYPOTHESIS worth one prototype [66].
15. Effort (ESTIMATE): with CharMorph as the floor, a credible **v0** ("CharMorph + GNM Body/Head + Indian controls + measurement readout + MCP tools": either a CharMorph content pack plus companion panel, or a standalone add-on that borrows CharMorph's plumbing) is ~2–4 weeks of focused work; a standalone-from-zero v0 is ~4–6 weeks; the **MetaHuman-class target** with Indian wardrobe, GN hair, skin, walking mocap is a multi-month build (order 4–8 months), and three one-day spikes (AC9 on Linux; a saree rectangle; body-basis fit to her numbers) decide whether that build is worth starting. Not a few-days job; not too much to attempt deliberately.

---

## 1. What was read

| Source | What was taken |
| :--- | :--- |
| `concept.pdf`, 39 pages, 80 MB (Firefox print of a Gemini chat, 28 Dec 2026) | All 1,839 text lines read; 46 embedded 1344×756 images extracted and contact-sheeted; 8 character sheets and 4 of them read at full size (pg-038…pg-041) |
| YouTube 7G7f4Sc4A7g, "Google GNM Is CRAZY Good at 3D Faces... Then I Gave It a Cat" (Prompt Engineer 48) | Transcript read whole (8m26s): release facts, install, measured times, failure cases |
| AC9 changelog (ja) 0.8.0, English docs (install, body-and-guides, measure, pins, folds, run, fabric, diagnosis, internals ×5, items, pattern, placement, before-start) | Capability list, numbers, limits; GitHub README, manifest, releases, issues, issue #46 |
| google/GNM at main (commits to 29 Dec): README, README_BODY, README_HEAD, prediction README, model cards GLR/GMR, `semantic_sampler.py`, `gnm_landmarks.py`, issue tracker | Numbers in §3; 84-tree scan for Blender/USD exporters (none) |
| arXiv 2607.23687v3 (GNM Head, 35 pp), `pdftotext -layout`, read end to end | Data, formulation, heterogeneity, fitting, tables |
| Hugging Face `google/gnm-v4` file list + sizes | `gnm_body.npz` 78.7 MB, `gnm_head.npz` 53.8 MB, `gnm_openxr_head.npz` 33.6 MB; repo created 15 Dec 2026 |
| 15 community repositories via `gh` (READMEs) | §4, §5 |
| Human add-ons: MPFB2, Humanoit, MetaHuman for Blender, Human Generator, MB-Lab, FaceFit, FreeMoCap, blender-mcp | §5 |
| Saree / Indian-garment prior art | §7 |

Tools used as the house rules say: `gh` for GitHub, arXiv API for papers, HF API for weights, `yt-dlp`/
transcript helper for the video, `pdftotext -layout` and `pdfimages` for the PDF, `vision_analyze` for
the sheet images.

---

## 2. The concept on disk (what we are converging to)

`/home/riju279/Downloads/concept.pdf` is a Gemini conversation "Blender Harness Workflow" for a 5:40 film
on "Piya Tora Kaisa Abhiman" (Hariharan, *Raincoat*), two locked locations (Munshi Ghat, Varanasi; Millennium
Park, Kolkata; Prinsep Ghat as a cheat). It carries **46 images**: 38 keyframe/mood images (the written cut
sheet has 34 KF rows) and **8 character sheets**:

| Image | Content | Read |
| :--- | :--- | :--- |
| pg-038 | Dry full-body 4-angle turnaround, woman in navy saree + maroon blouse, 4 views (front, L profile, R profile, back), grey studio, barefoot, low bun, jhumkas, bangles on left wrist | MEASURED: figure ≈ 8.3–8.5 heads tall (±0.3); arms nearly vertical, hands at thighs, feet together — at best a weak A-pose; pallu over left shoulder, front waist pleats, maroon/gold border at hem; AI artifacts (four-point star) |
| pg-039 | 2×3 face/emotion grid, six head-and-shoulders panels | MEASURED: all closed-mouth and near-frontal (±15–20° yaw, slight pitch); no profile; bindi present here; usable only as single frontal fit inputs |
| pg-040 | Head-to-chest 4-view, **wet** state (front, profiles, back) | Wet skin droplets, damp hair, clinging cloth, puddles at feet |
| pg-041 | Full-body 4-view, **wet** state | Cloth clinging/translucent in patches, darkened hem, wet hair wisps |
| pg-042–045 | L1 secondary sheets: boatman dry + wet (gamcha/kurta/lungi, seated oar pose), umbrella-walker lineup and three walkers | Read at contact-sheet level only |

Specification written in the chat (text, authoritative):

- **Hero**: late 20s, East Indian / Bengali; 162 cm barefoot; ~56 kg; shoulder 38, bust 86, waist 71, hips 94; head:body **1:7.2**; inseam 74 cm; warm olive-wheat skin (Fitzpatrick IV); dark brown-black hair in a low messy nape bun with damp wisps.
- **Saree**: heavy handloom cotton-silk (Tant/Murshidabad); Nivi drape, pallu over the **left** shoulder, pinned/tucked, trailing down the back; indigo-charcoal `#1D2736`; border 3.5 cm `#5E2A2B` with `#9E7B47` edging; blouse `#471E22`, **elbow-length sleeves** in the text (the sheet draws short half-sleeves); scoop back.
- **Accessories**: silver/brass jhumkas 2.5 cm, thin brass bangles left wrist only, 3 mm maroon bindi `#4D1D20`, barefoot (chappals optional in Kolkata).
- **Wet mapping** (shader spec already written): 3-zone skin wetness (clearcoat 0.85 / roughness ~0.15 / ~0.28–0.35 / 0.45–0.52), soaked fabric albedo −40 %, roughness 0.85 → 0.25 at soaked zones, darkened hem and pallu edge.
- **Hero use in the cut** (text): KF-01 (0:00–0:08) 24 mm high wide, a silhouette at lower edge; KF-09 (1:07–1:16) 85 mm back-three-quarter, wet shoulder rim light; KF-14 (1:54–2:04) 85 mm extreme close-up, hand + fabric at wet iron rail; KF-25 (3:45–3:56) 50 mm over-shoulder facing the river. Nothing closer on the face.

**Contradictions to rule on** (they change the fit target): 1:7.2 heads in the text vs ~8.3–8.5 in the
sheet; elbow-length sleeve (text) vs short sleeve (sheet); bindi in the face grid and wet sheets but not the
dry turnaround; "A-pose" needed by every body fitter vs arms-at-sides stance; pallu end height varies
between the four views; the four-point star is inside the images. Under the house doctrine a generated
picture is **synthetic reference**: structure and appearance only, never a pixel box, depth or height.
That rules out reading measurements off the sheet; the written numbers are the only metric target.

---

## 3. GNM v4: what the system actually gives

### 3.1 GNM Head (v4.0, Apache 2.0)

| Property | Value | Source |
| :--- | :--- | :--- |
| Mesh | 17,821 vertices; full cranial/facial/neck skin + eyeballs (sclera/iris/pupil + cornea) + upper/lower teeth & gums + tongue | [3] |
| Identity | 253 components = 170 head + 3 eyeball + 80 teeth | [3] |
| Expression | 383 = 100 left eye + 100 right eye + 150 lower face + 32 tongue (mean + 31) + 1 pupil | [3] |
| Rig | 4 joints: neck, head, left eye, right eye (axis-angle) + root translation; LBS | [3][5] |
| UV | 7 UDIM tiles 1001–1007 (skin, 4 eye tiles, teeth, tongue); preferred over legacy UVs | [6] |
| Sampler | IdentitySampler / ExpressionSampler (dual CVAE): 2 genders × **4 ethnicities** (Middle Eastern, Asian, White, Black); 20 expression classes | [3][12] |
| Weights | `gnm_head.npz` 53.8 MB; prediction models separately (below) | HF listing |
| Extras | `OPENXR_HEAD` variant; OpenXR expression mapper (383 → 68 blendshapes, 2.58 MiB TFLite) | [4][6] |

### 3.2 GNM Body v4.0 — preview (Apache 2.0) [2][6][8]

| Property | Value |
| :--- | :--- |
| Mesh | **37,105 vertices**; 37,000 quads / 74,000 tris; 6 components: body+head+hands skin 31,750 v (31,748 quads, UDIM 1001), eyes 4×~385 v (1002–1005), teeth+gums 2,880 v (1006), tongue 933 v (1007) |
| Identity | **352** = `skel_*` 61 (5 torso/neck/head; 24 per side arm/hand/fingers; 4 per side leg/foot) + `body_*` 100 + `face_*` 100 + `teeth_*` 80 + `hand_*` 8 + `eyes_*` 3 |
| Skeletal control | `skeletal_pca_mapping` 61×61: correlated per-bone **axial length scale deltas** (0 = template, +1 doubles, −1 collapses); per-bone edit e.g. thighs +1.5σ; joint centres fixed across all 62 non-eye joints under every surface delta; skeletal scales are the sole driver of the 62 joint positions |
| Expression | 383, same ordering as Head — transfer directly |
| Pose | **64 control joints** (hips, spine_1–3, neck, head, 2 eyes; 24/side arms & hands incl. 4 joints per finger; 4/side legs & feet), bone-aligned axis-angle; +24 swing-twist helpers = **88-joint LBS rig** (helpers at 0.25/0.5/0.75 on arm/elbow/leg/knee; elbow driven by hand, knee by foot); 195 DoF = 64×3 + translation |
| Template | A-pose, ground-planted, **1.708 m** at zero parameters; metres |
| Vertex groups | 53 named groups (e.g. `head` 17,821 v, `body_identity_pca`, `feet_bases`, `left_forearm`, `left_hand`…), `mirror_indices` exact |
| Pose correctives | **None** (purely linear + LBS in this preview). Open issues: deep shoulder crease on raised arm (#430), hip-flexion contour protrusion (#425) [13][14] |
| Limitations (README) | Training cohorts concentrated in **North America and Europe**; geometry only — no hair, clothing, accessories or photographic skin albedo |
| Weights | `gnm_body.npz` 78.7 MB |

Not shipped in the repo: any Blender rig builder, armature or exporter; any USD/FBX/GLB/OBJ writer;
any body landmark set — only `head_sparse_68` landmarks exist [1][3]. The repo tree is 392 files:
`gnm/shape` (120), `gnm/prediction` (241), docs (3 HTML pages), no `blender` path.

### 3.3 GNM Prediction (Head only)

The project site lists only "GNM Head Prediction" as available beside Head and the Body preview; there is
no body prediction module [7].

| Piece | What it is | Size | Numbers | Source |
| :--- | :--- | :--- | :--- | :--- |
| GLR (landmarks) | ViT, 448², **729 dense landmarks** (663 face + 66 tongue) with per-point variance | small edge-xxs 33 MB; large ViT-L 1.59 GB | 2D MPPE: small 2.36–2.87 px, large 1.64–2.19 px across slices; eval 7,282 sequences / 149 subjects / 52,283 frames | [9] |
| GMR (regressor) | ViT-L TIPSv2, 252² → identity 253, expression 383, 4 joint rotations, camera-space translation | ~1.87 GB | Mean 3D reconstruction error 6.00 mm root-aligned MPVE (3.06 mm neutral); 2D MPPE 6.72–6.81 px | [10] |
| Fitter | JAX first-order optimizer: dense landmark reprojection + priors + anatomical penalties (eyeball/teeth/tongue collisions, sticky lips) + temporal smoothness; shared identity over photos/video; PnP warm start; solves intrinsics | — | paper: `E = w_lan·E_lan + w_prior·E_prior + w_anat·E_anat + w_temp·E_temp` | [4][5] |
| OpenXR mapper | MLP 383 → 68 blendshapes (63 face + 5 tongue; eyes_look_* masked 0) | 2.58 MiB | for real-time rigs | [4][6] |

What the video added (REPORTED, single machine): single photo full fit **>6 min** on a busy laptop CPU;
7 s video (85 frames, GLR small): landmarks ~1 min, GMR ~3.5 min, fitting **~25 min**; full fit asks
~**11 GB RAM**; GPU setup failed for all three models → everything ran on CPU; big GLR on one face
16 s at default threads → 2.5 s at 16 threads; hair/beard not modelled; cat image scored 98 % by the
face finder while the big model's landmark uncertainty was ~23 % (0.25 % on a real face) — trust the
uncertainty, not the score; the Prediction research report is still "coming soon" [4][11].

### 3.4 What GNM gives vs what the film and the add-on need

| Need | GNM gives | Gap |
| :--- | :--- | :--- |
| Parametric body | yes (352 identity, 64-joint pose) | no semantic/measurement controls; no Indian-calibrated ranges |
| Parametric face | yes (253 identity, 383 expression) | Head↔Body identity not interchangeable; sampler has 4 ethnicity classes, no South Asian class |
| Fit from images (face) | yes (GLR → GMR → Fitter) | CPU-heavy; hair/beard ignored; stylised faces fail (#422) [15] |
| Fit from images (body) | **no** | community only (§4) |
| Hair | no | must build (GN hair) |
| Skin / albedo | no | must build (shader/texture) |
| Clothes | no | must build (AC9 / other) |
| Rig / animation | joints + weights in data; LBS only | no Blender armature, no shape keys, no mocap |
| Agent interface | none | must build (MCP + skills + CLI) |
| Indian calibration | none (cohorts NA/Europe) | must build from Indian anthropometric data |

---

## 4. Fitting algorithms: the four families and what is usable now

| Family | How it works | GNM implementation | Wider field | Usable for our sheets? |
| :--- | :--- | :--- | :--- | :--- |
| A. Dense-landmark optimisation (analysis-by-synthesis) | minimise 2D/3D landmark reprojection + priors + anatomy (+ temporal) w.r.t. identity/expression/pose/camera | **GNM's own JAX Fitter**, Head only; paper used ~600 landmarks; v4 uses 729 with uncertainty | SMPLify [46], SMPLify-X [47], NLF [51], Wood et al. dense landmarks [53] | Head: yes, official. Body: we write the same loop on body joints/landmarks |
| B. Feed-forward regression | one ViT pass → params | **GMR** (253+383+pose), 6.00 mm MPVE | 4D-Humans [48], Multi-HMR [49], SMPLer-X [50], MHR [40][52] | Head: yes. Body: only via other models then transfer (D) |
| C. Silhouette / measurement fitting | masks/outline + height → shape; or cm targets → identity | none official | `gnm-body-fit` (front+90° side+height, 19 measures, CC BY-NC); AC9 Measure Body (height, bust, waist, hips, neck, arm, leg, back length; **no shoulder width, no inseam**) | Body: yes, the written numbers are enough; sheet silhouette is clothed and not A-pose |
| D. Cross-model transfer / retarget | camera-space 3D body model → GNM | none official | `mhr-to-gnm-body` (Meta MHR → GNM zero-shot; photo fit + stereo fit trained on COCO/MADS/REHAB24-6); FamiliarCharacterPipeline (GNM Head → GNM Body vertex map); ComfyUI-MFM (MHR body + GNM head merge); GNM-to-MetaHuman (GNM → MetaHuman DNA) | Body: yes — the only trained photo→GNM-body path found |
| E. Pose-only tracking | landmarks → joint rotations | none official | `gnm-body-tracker` (MediaPipe 33 pts → 64 joint rotations; FK matches GNM to 0.004 mm; 8 proportion + 12 build modes); `gnm-essence` (webcam body+face) | Mocap layer |

Fitting quality numbers already measured by someone:

| Measurement | Value | Source |
| :--- | :--- | :--- |
| GNM Head scan-to-mesh, 15,000 test scans | mean 0.748 mm, median 0.623, std 0.529 (FLAME 0.971 / 0.780 / 0.734) | [5] Table 2 |
| GNM Head single-view synthetic fit (7,000 GT landmarks) | mean 1.683 mm, median 1.589 (FLAME 2.172 / 2.086) | [5] Table 3 |
| GMR photo → 3D head | 6.00 mm root-aligned MPVE; 3.06 mm neutral pose | [10] |
| GLR landmarks | 1.64–2.19 px (large), 2.25–2.87 px (small), per-slice | [9] |
| FamiliarCharacterPipeline GNM Body fit to MakeHuman set body (162 cm slender female) | height within 1 mm; head 2.2 mm median; body-to-target 1.5 mm median; identity rms "near 1"; rms ≥2 means pushed out of shape space | [39] |
| gnm-body-fit example | at 105.9 cm height, waist estimate 78.3 cm (COMFI sample; no tape check) | [31] |

What a body fit needs that a clothed sheet cannot give: bare cross-sections at bust/waist/hip and leg
outline. The sheet hides them; the spec numbers do not. So: **numbers drive the body solver; the sheet's
silhouette only checks height and shoulder/hip envelope** (HYPOTHESIS to confirm with a measurement run).

Indian-specific facts that hurt: Body README says training cohorts are North America/Europe [2]; the
semantic sampler has 4 ethnicity classes and **none is South Asian** [12]; the Head paper's evaluation
does include a South Asian slice [5], so the head basis has seen the faces even if the sampler cannot
name them.

---

## 5. What other human add-ons give (the borrow list)

| Add-on / project | Licence | What it already gives | What to take | What not to take |
| :--- | :--- | :--- | :--- | :--- |
| **CharMorph** (floor; installed = seenbuklee v0.4.3) | code GPL-3.0; bundled MB-Lab/ManuelbastioniLAB data **AGPL-3.0**; per-character `license.txt` | Morph-based character creation in Blender: character dir = `char.blend` + `config.yaml` + `morphs/L1/*.npy` + `L2_packed`/`L3_packed/*.npz` + `morphs_meta.yaml` + `joints/*.npz` + `faces.npy` + `hairstyles/*.npz` + `hair.blend` + `poses/*.json`; Rigify rig generator with full face rig; **realtime asset fitting with combined masks**; alternative-topology morph transfer; direct skin/eye colour; material displacement; hairstyles (v0.4.3 adds **hair curve** support and faster fitting on heavy meshes); randomization; library reload. Downsides it states: rig only at finalization; **lacks measures and automodelling** [64][65][66] | the content-pack data model (morph levels = per-vertex deltas, exactly what GNM's linear bases are), the asset-fitting-with-mask code, the Rigify/face-rig finalizer, the pose library format, the randomization metadata | MB-Lab base meshes (old, low bar), AGPL data (do not mix into our pack), no measurement controls |
| **MPFB2** (MakeHuman for Blender) | GPL addon; assets CC0/CC-BY | Complete human builder: body/face parametrics (age, weight, muscle, height, proportions + sliders), terrain of sliders, automatic rigging (Rigify, IK/FK), procedural skin/eye materials, asset libraries (clothes, hair, body parts, materials, poses, expressions), standard meshes/armatures; honestly "not a library of scanned photoreal humans" [55][56] | asset format (`.mhclo` garment-on-basemesh binding), rig conventions (Mixamo names), the extension-store packaging, the "what it is not" honesty | its base mesh body quality (older, not scan-derived); its hand-made skins |
| **Humanoit** (browser editor) | MIT | MetaHuman-Creator-like body/face controls, strand hair grooming, pattern clothing + cloth simulation, eye motion, GLB/OBJ export, Companion service, MCP pairing; local character data ~83 MB; fork `humanoit-gnm` swaps in GNM Body v4 (24 identity modes + height, 64-joint FK/LBS, 37k BVH cloth collider) [45][34] | **measurement-control contract** (controls named body.N in cm with measured readback), MCP surface shape, pattern-cloth UX, hair-grooming concept | browser/three.js renderer (not Blender); 24-mode subset of GNM is too coarse |
| **MetaHuman for Blender** (unofficial) | GPL-3.0 | Imports MetaHuman DNA with face and body rigs live; edit/animate with Blender tools; export DNA/FBX/animation back to UE 5.6+; needs Blender 4.2+ [58] | live rig architecture, DNA-style face rig handling, add-on packaging | MetaHuman DNA itself (Epic licence, not permissive), non-Indian preset cast |
| **Human Generator** | paid | 40+ sliders; hair/beards as Blender hair curves; clothes follow body; auto-rigging [59] | hair-as-curves approach, clothes-follow-body binding | closed source, paid |
| **MB-Lab** | GPL (stale, last push Jul 2024) | Character creation on Blender 4.0+, morph system [57] | morph JSON architecture | abandoned; no photoreal scans |
| **FaceFit** (MPFB2) | GPL-3.0, prototype | Blender bridge + MCP server; MediaPipe 478 → 57 landmarks; fits ~48 face sliders by bounded least squares; texture projection (BiSeNet masks); 2D RMS 5.49 → 3.07 % IOD [60] | **the exact MCP face-fit pattern** (landmarks → linear slider solve; tools list; before/after error gate) | MPFB sliders quality; face-only, no body |
| **FamiliarCharacterPipeline** | GPL-3.0 | Scripts: Meshy head → GNM Head fit → texture → 52 ARKit shapes → GNM Body fit → 52-bone Mixamo skeleton → make clothes/hair/hands → GLB [39] | **closest end-to-end GNM character pipeline to copy the structure of** (fit, warp, collide, texture project, shape sheet gate, body fit, weight smoothing) | Meshy (paid, online); MakeHuman garments; card hair only two styles; flat skin below neck |
| **GNM Head Blender add-ons** (derQwertzus, ControllerArts, jub0t, vatrion360, Into-Abyss) | GPL/MIT mixes | Head generation sliders, semantic sampling via NumPy backend, quad topology, mask regions, bake identity; one craniofacial fitting add-on; one face-transfer to VRChat shape keys [38] | **local-server architecture** (add-on N-panel talks to a small managed Python env; Blender never imports JAX/TF); slider UI patterns | head-only, no body |
| **blender-mcp** (community) | MIT-ish | JSON-socket bridge add-on + MCP server; 42k stars; the de-facto pattern for agents driving Blender [62] | socket bridge pattern; the 9876 lane our harness already uses | (it is generic, not character-aware) |
| **FreeMoCap** | AGPL? (check at build) | Open multi-camera motion capture with Blender output; 11k stars [61] | mocap capture path for body performance | rig quality; not GNM-aware |
| **AC9 Cloth Sim / Retopo** | GPL-3.0-or-later | Pattern → sew → sim on body (Newton VBD), fold lines, pins, guides, measurement, diagnosis; Windows NDIVIA only in the regular package [16][41] | **the clothing engine** (if it runs on Linux test ZIP) and its measurement/ease model | alpha status; Windows-only; no animated avatar |

What nobody has (the white space, as of 30 Dec 2026):

- no GNM **Body** Blender add-on (only Head add-ons);
- no **Indian-only** character add-on; no Indian clothing template library (saree, dhoti, kurta, salwar, dupatta) in any of the above;
- no open **saree drape** pipeline (AC9 has no saree example; precedent uses pre-draped OBJ [42]);
- no **agent-first** Blender character tool (FaceFit is the only MCP-facing fitting prototype; Humanoit's MCP is browser-side);
- no GNM + GN-hair + Indian-skin + Indian-wardrobe stack anywhere.

---

## 5.1 Universal Human (Chris Jones) — the owner's declared quality target (30 Dec)

Owner's ruling: "the ultimate / final quality that we are chasing is this level" [67]. It is a paid
Blender asset system by Chris Jones (the YouTube channel's demos: Flexpressions, The Perfect Face?, Plica
Semilunaris, Wrinkles & Skin Slide, Face Rig, Universal Human: Customisable Proportions, Handy, 3 Races 2
Genders 1 Rig, Human Body Rig in Blender, Écorché Test …) [75]. Read from the product and FAQ pages, not
from videos (the demos have no narration; transcripts are 2–10 words) [67][68][69][70][71][72][73][74]:

| Piece | What the pages state | Source |
| :--- | :--- | :--- |
| Products & price | Body & Face Rig $198 (Blender 4.4+; assembled from Body Rig $79 + Face Rig $138, 4.2+); Female/… Base Mesh $19; Asian/African/European Head Base Mesh $12 each; Child / Child Head; Skin Shader $29 (Cycles); Head Textures $169; Arm Textures; Eye & Teeth shaders/textures; Musculoskeletal Head $22; Advanced Rig (all assets) | [68][69][70][71][72] |
| Base & variation | one rig; **race/gender/age are shape-key base meshes mixed on the same rig** ("3 Races, 2 Genders, 1 Rig"); proportion controls edit skeleton of eyes, teeth, tongue, jaw, head, neck, shoulders on the fly; age control infant→adult; Child base mesh | [68][69] |
| Mesh weights | **all-quad, light**: body 5,782 quads; head 1,658 quads; eyeballs 422 quads each; teeth + tongue 1,768 quads; body 6 UDIMs, head 2 UDIMs; "modelled with separate clothing in mind (less dense in covered areas)" | [68][69] |
| Detail lives in maps | Head Textures: 8K 16-bit height map + 4 × 8K layers (pores, static wrinkles, blemishes), 8K wrinkle maps for expressions (2 face / 1 neck, 8K), 4K albedo + layers, 4K roughness, 1K subsurface map, scalp + neck sets; Skin Shader with tone value/hue sliders (12 examples), makeup masks, tension mapping, tear line, procedural micro-bump | [70][71] |
| Face / rig systems | FACS-like **muscle-group face shapes** with non-linear transitions; dynamic **Wrinkles node**; teeth/tongue rig (32 teeth, age/baby-teeth key); IK body rig incl. fingers, IK/FK switching, soft IK, corrective shape keys, finger-curl and nail-length controls | [68] |
| Musculoskeletal add-ons | 438-quad muscle/tendon/bone meshes appended to the rig, shrinkwrap-smooth driven ("superficial forms only") for subcutaneous deformation | [72] |
| What it does NOT have | **hair ("hair not available" on every demo)**; no built-in mocap (FAQ: use a second mocap rig + Copy Transforms); external-engine export "purportedly" works with weights/shape keys/drivers likely broken; no agent interface; no Indian data, no measurement controls, no photo fit (FAQ: align controls, sculpt base mesh, bake displacement) | [73] |
| Licence | royalty-free commercial/personal/education use; **assets may not be sold, shared or redistributed original or modified** (only embedded in software with export protection) | [74] |

What it means for the add-on (analysis): the target look is **light topology + heavy maps**, the opposite
of GNM's dense map-less mesh (37,000 quads, no albedo). GNM stays the shape prior and Indian fitting
source; reaching this level needs a Universal-Human-class presentation stack we build ourselves: light
all-quad rig mesh, muscle-group face shapes, wrinkle driver, 8K layered height/wrinkle/albedo/roughness/
SSS maps for Indian tones, skin/eye/teeth shaders, IK rig with correctives. The parts the owner adds on
top of this target: Geometry-Nodes hair (this product has none), MCP/agent surface, mocap, Indian
anthropometry and statistical fit — and the licence means the assets are a bar to match, never a source
to copy.

## 6. The add-on: component map (build / borrow / buy)

Target (the owner's words): a Blender character-studio add-on at Character Creator / MetaHuman level,
**Indian humans only**, hair in Geometry Nodes, controllable by AI agents and by humans (agents first),
MCP-compatible, not inside Hitch but compatible with it. Below is each layer: what GNM gives, what to
take from the add-ons above, what must be built, and the risk.

| # | Layer | GNM gives | Borrow | Must build | Risk |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | GNM core in Blender (load npz, evaluate 352+383+pose on 37,105 v, update mesh) | weights + math [2] | local-server pattern from GNM Head add-ons [38]; MPFB packaging [55] | a fast NumPy/SciPy evaluator inside the managed env; numpy → Blender mesh bridge; caching | low (math is linear; eval cost to measure) |
| 2 | Named controls / presets (cm, regional masks, age/build) | raw PCA + 61 bone scales only | Humanoit measurement controls [45]; gnm-essence named PC groups [36]; `gnm-body-tracker` modes [33] | control map: measurements ↔ `body_*`/`skel_*`; regional masks; Indian presets (Bengali/Tamil/Punjabi build norms) | medium: no Indian-calibrated PCA mapping exists |
| 3 | Head fit from images | GLR+GMR+Fitter official [4] | FaceFit MCP tool shape [60]; Familiar scripts [39] | orchestration + error gate + crop hygiene; ~3.5 GB weights download | low-medium (CPU time: 6 min/photo, 25 min/7 s video [11]) |
| 4 | Body fit (photo/silhouette → GNM Body) | none | `gnm-body-fit` (CC BY-NC) [31]; `mhr-to-gnm-body` (trained, research weights) [32]; Familiar body fit [39] | an **official-clean** body fitter: measurement targets + silhouette + joint priors; licence-clean calibration | **high** (no permissive trained model; body cohort NA/EU) |
| 5 | Rig & weights → Blender armature | 64 joints, 88-joint LBS weights, vertex groups [2] | Familiar 52-bone Mixamo rig [39]; MPFB rigs [55]; MetaHuman live rigs [58] | armature builder from GNM joints (bone-aligned frames), weight groups, twist helpers, rest/pose undo, export | medium |
| 6 | Face animation (expressions, speech, gaze) | 383 expressions + OpenXR 68 mapper [4] | Familiar 52 ARKit shapes + shape-sheet gate [39]; GNM-to-MetaHuman video→rig [37] | shape-key set in Blender + bindings; visemes; blendshape↔OpenXR; gaze | medium |
| 7 | Hair (GN, owner-mandated) | none | Blender 5.x Hair Curves / GN hair nodes; Human Generator hair-curve approach [59]; Humanoit strand grooming [45] | full GN hair system: scalp cap, guides, clump/frizz, **low bun + wisps**, wet-clumped preset, Indian hair presets | **high (art + nodes)** |
| 8 | Skin | none | Humanoit pigment controls [45]; MPFB procedural skin/eyes [55]; FaceFit/ComfyUI texture bake [60][35] | Indian skin material set (Fitzpatrick IV–V, melanin/warmth, pores, SSS, wet clearcoat zones); face/body texture projection | medium-high (close-up quality is art) |
| 9 | Indian wardrobe | none | AC9 (if it runs) [16]; Humanoit pattern cloth [45]; GarmentCode [44] | garment templates: blouse, kurta, salwar/churidar, dupatta, dhoti, lungi, gamcha; **saree drape**; sizes from Indian data; wet variants | **highest** (saree) |
| 10 | Walk / pose / mocap | joint rotations only | `gnm-body-tracker` (webcam → GNM joints, VMC/OSC) [33]; FreeMoCap [61]; GNM-to-MetaHuman face from video [37] | webcam single-view body + hands → GNM rotations; bake to actions; walk-cycle generator; lip sync | medium |
| 11 | Agent interface (MCP + skills) | none | FaceFit MCP tools [60]; Humanoit Companion/MCP [45]; blender-mcp bridge [62] | MCP server with tools: create/measure/list_controls/set_controls/fit_photo/dress/hair/pose/animate/capture/export; validators; undo; skills + pipeline docs; **one core, two front-ends (N-panel + MCP)** | medium |
| 12 | Gates / Indian calibration | none | Familiar shape-sheet gate [39]; AC9 diagnosis [25]; Indian anthropometry [63] | measurement readout (cm) + compare to Indian percentile tables; identity rms; penetration diagnosis; before/after likeness error | medium; data licence check |

Interface rule the sources agree on (HYPOTHESIS, consistent with FaceFit and Humanoit): the add-on must
keep the heavy Python (JAX/TFLite/numpy model math) in a managed subprocess environment, and Blender's
add-on side only swaps meshes/shape keys/armature and renders — the GNM Head add-on already does this
with a NumPy backend and a local server, and FaceFit runs MediaPipe + the solver in the MCP server
process [38][60]. That is also what makes the same core callable from an agent (MCP) and from the
viewport (N-panel).

### 6.1 CharMorph as the floor, and as the cheapest packaging path

Owner's ruling: **CharMorph is the lowest quality level acceptable**, it is already installed in his
Blender, the group develops it, and newer content packs are not reaching the add-on right now (he has to
ask them) [64].

What the installed build is (REPORTED): `seenbuklee/CharMorph` v0.4.3, 26 Dec 2026 (+ hotfix 27 Dec):
"Improves Fitting Performance on heavy meshes", "Adds **Hair Curve** support", updater move, minor fixes;
the fork is current while Upliner's upstream last commit is Oct 2024 [64][65]. Its README states: base
meshes and morphs from ManuelbastioniLAB/MB-Lab, reimplemented without MB-Lab code; differences:
performance, direct skin/eye colour, material displacement, hairstyles, realtime asset fitting with
combined masks, **Rigify support with full face rig**, alternative-topology morph application,
3D-cursor placement; downsides: rig added only at finalization, **lacks automodelling and measures**
[64][65].

What a CharMorph character actually is on disk (REPORTED from `Upliner/CharMorph-db`, which last moved
Jul 2024 — the "packs aren't arriving" symptom) [66]:

| File | Content |
| :--- | :--- |
| `char.blend` | base mesh (+ armature/material slots) |
| `config.yaml` | title, author, licence, `char_file`/`char_obj`, `basis`, types (macro presets + `mtl_props` skin/nail colour), material list, armature config (Rigify meta-rig, tweak yamls, sliding joints, muscles mixin), hair library + hairstyle names, default hair length |
| `morphs/L1/*.npy` | level-1 macro morphs (e.g. African, Asian, Caucasian, Latin, Anime, Elf) |
| `morphs/L2_packed/*.npz`, `L3_packed/*.npz` | packed finer morphs (incl. `__main__.npz`) |
| `morphs_meta.yaml` | age/randomization metadata (which morphs move with age, ranges) |
| `joints/*.npz`, `faces.npy`, `hairstyles/*.npz`, `hair.blend` | joint tweaks, face data, hairstyle data, hair objects |
| `poses/*.json` | pose library (standing, sitting, glamour, gym, etc.) |
| `license.txt` | per-character licence (bundled MB-Lab characters are AGPL-3.0) |

**The pack idea (HYPOTHESIS, one prototype to prove).** GNM's model is a linear function
`V = T + Σ βᵢ Iᵢ + Σ φᵢ Eᵢ` plus LBS [2][5]. CharMorph's morph engine is per-vertex deltas with levels
and metadata. So a **GNM content pack** can be a new character directory (e.g. `gnm_body_indian/`):

- `char.blend`: the 37,105-v GNM Body mesh at template, our own materials (Apache-2.0 GNM geometry; do not
  reuse AGPL MB-Lab meshes or textures);
- `morphs/L1`: the semantic macro set (Indian build presets: Bengali/Tamil/Punjabi percentile bodies;
  skeleton proportion modes);
- `morphs/L2_packed`, `L3_packed`: the 100 `body_*` + 100 `face_*` + 8 `hand_*` + 80 `teeth_*` + 3 `eyes_*`
  identity deltas; expressions (383) either as L3 or as expression shape keys (CharMorph has expressions);
- `config.yaml`: Apache-2.0 licence, our material list, armature = our GNM 64-joint rig (the twist
  helpers) wrapped so the existing Rigify generator can still be offered, our hairstyle names;
- `hair.blend` / GN hair curves for the Indian presets (v0.4.3 supports curves);
- `poses/*.json` from our pose library; `morphs_meta.yaml` so randomization stays sane.

Open engineering questions the prototype must answer (ESTIMATE, cheap to measure): morph count and data
size (735 modes × 37,105 v ≈ 27 M displacement vectors — packed `.npz`; the whole GNM Body basis is
~80 MB in its own npz [HF listing]), CharMorph morph evaluation speed at that count on a heavy mesh
(v0.4.3 claims faster fitting on heavy meshes), how GNM's bone-aligned rotations and 24 twist helpers
map onto its Rigify finalizer, and where the measurement readout lives (CharMorph has no measures; a
companion panel + MCP tool on top is the natural place, same core as §6 item 2).

Why this is the cheapest path to a v0: CharMorph already owns the slider UI, morph database, presets,
randomization, pose library, Rigify + face-rig generation, asset fitting with masks, hair objects and
Blender packaging. What it does not own — and what we would add — is exactly what the owner asked for:
GNM-quality geometry, Indian-specific controls and measurement, skin/hair quality, the Indian wardrobe,
mocap, and the MCP/agent surface. What must also be checked is licence hygiene: CharMorph code is
GPL-3.0 (fine for a Blender add-on), the bundled MB-Lab data is AGPL-3.0 (ours must be a separate
character dir with its own licence file; aggregate vs derivative to be checked before distribution), and
GNM weights are Apache-2.0.

---

## 7. Clothing, in detail

### 7.1 AC9 Cloth Sim 0.8.0 — facts that decide

| Fact | Value | Source |
| :--- | :--- | :--- |
| What | Blender add-on: draw/import garment patterns (draw; **BOM.xml + FBX; DXF; UV-seamed mesh**), sew seams, place on body, simulate, measure, diagnose | [16][17] |
| Platform | **Windows 64-bit**, Blender 5.2 (any 5.2.x; 5.2.3+ recommended), NVIDIA RTX 20/30/40/50; regular package does not work on Linux/AMD; Linux+AMD test ZIPs (issue #46); Mac unsupported | [16][18][30] |
| Manifest | `blender_version_min = "5.2.0"`, `platforms = ["windows-x64"]` | [30] |
| Licence / price | GPL-3.0-or-later; free incl. commercial; bundled avatar CC0; Newton patch Apache-2.0 | [16] |
| Status | alpha; 0.8.0 on 29 Dec 2026; releases 0.1.0 (Nov) → 0.8.0; saved .blend may not open in the next version | [16][17][29][54] |
| Solver | NVIDIA Newton (VBD) on the GPU, **separate process**; first run compiles GPU programs; same settings give a slightly different result each run | [26] |
| Body | **one mesh object**, upright, facing −Y, 1 unit = 1 m, A/T pose with arm–torso and leg gaps; eyes/hair/accessories/existing clothes kept separate; evaluated mesh (modifiers/pose) is read; **animation during simulation is not supported** | [19] |
| Guides | 6 automatic (torso, neck, 2 arms, 2 legs) from body shape; add cylinders/boxes; add from 2 points; edit; rebuild; trim pairs at centre | [19] |
| Pattern | Draw / edit / darts / slash-spread / extend / mirror pairs / clone / array / notches; internal lines; seams (incl. sewn to internal lines); buttons experimental | [16][17] |
| Folds | Internal-line fold **0–180°**, Mountain/Valley, Turns (Side A/B) to fold the placed shape in advance, **Taper** at an interior end, **Merge Fold** to simulate one layer; seam folds too; changes mid-run only for folds already nonzero | [22] |
| Pins | Paint areas (strength sets hold); hold ≈ hanging with **0.4 mm sag**; pins can be dragged/rotated while the sim runs, garment follows; resting pins | [21] |
| Run | Gravity, floor Z=0, Freeze Garment While Sewing; Particle Distance **2–30 mm** (default 6); **Draft** = 12 mm only at 6; keep up to **1,500 frames**; stop is manual; hand grab (Ctrl+drag) and Smooth brush; Fix This Frame | [23] |
| Fabric | Weight g/m², bending, thickness, stretch warp/weft, shear, hysteresis; interlining; presets; colour/thickness separate | [24] |
| Measure | Body: height, bust/waist/hips/neck/arm/leg circumferences, back length; tapes (3-point around, along, straight); pattern measure; **size check** ease table | [20] |
| Diagnosis | Penetration 0.5–50 mm, crossings, self-intersections, stretch map; per-piece details | [25] |
| 0.8.0 wins | Items per garment with presets; clone/array; start latency after pattern edits: 6.5 s → 1.3 s (3 s after edit) and 8.9 → 3.5 s (immediate) on a ~50k-vertex garment; stop→resume 4.3 → 0.6 s; 350 mm skirt extension: front/back crossings 484 → 0 | [17] |
| Companion | AC9 Cloth Retopo (GPL-3.0): retopologize CLO/MD garment meshes in flat pattern shape, projected to 3D on the guide | [41] |
| Scriptability | Pattern data is JSON in a Blender text block `AC9_ClothSim_Spec_<garment>` (source of truth); `core/` is bpy-free; solver under `solver/`; `store.py` single in/out | [27] |

On this machine (MEASURED): Linux, RTX 3060 12 GB, driver 620.85.02, Blender 5.3.0 (`~/.local/bin/blender`),
16 threads, 62 GB RAM. So AC9 would run only through the 0.8.0 Linux-CUDA **test ZIP** (4 MB) under a
Blender **5.2** install (5.3 is not what the docs test), as a tester for issue #46 whose only confirmed
Linux datum is a short calculation on WSL2 [28].

### 7.2 Garment by garment

| Garment | Kind | AC9 mechanics that apply | Verdict |
| :--- | :--- | :--- | :--- |
| Blouse (choli) | stitched: front/back panels, darts, sleeves, scoop/V neck, hooks at back | draw or DXF import, seams, darts, fold/hem, placement on torso guide, fabric preset, sim | doable if AC9 runs; ordinary pattern work |
| Saree | **unstitched** 1 piece, ~5.5–8.2 m × ~1.2 m; Nivi drape: waist wrap + 5–7 front pleats + pallu over left shoulder down the back + 3.5 cm border hem | one rectangle piece; cylinder guides (torso, legs); internal-line folds for pleats (angle, mountain/valley, taper, merge fold); pins at waist front, left shoulder, pallu edge; gravity; hand shaping; diagnosis; measurement | **unproven**: no AC9 example or tutorial; needs a pleat strategy, many pins, trial; the pallu over shoulder is a 3-contact drape (chest → shoulder → back) |
| Petticoat (not in the concept, but real wear) | stitched tube with waist tie | trivial pattern | add as a simple stitched layer; gives the waist pleats something to tuck into |
| Kurta / kameez | stitched: panels, side slits, sleeves, placket | standard pattern sim | doable |
| Salwar / churidar | stitched: 2–4 leg panels, gathers | standard pattern sim (churidar gathers need care) | doable, medium |
| Dupatta | unstitched long scarf | rectangle + pins + guide | feasible like a small pallu |
| Dhoti / lungi (boatman) | unstitched wrap (4 m × 2 m), tucked at waist, knee-up | rectangle + guides + folds + pins | unproven like saree; but L1 → appearance only, can be a baked/cloth-modelled static |
| Gamcha (towel) | plain cloth | nothing | modelled/static draped mesh is enough at L1 |
| Umbrella walkers | L1 proxies | none | no cloth sim needed; simple garments |

Wet look: no water in AC9; the wet spec is a shader spec (clearcoat/roughness/SSS/albedo darkening) [24]
plus optionally heavier fabric preset and elastic shrink along internal lines (elastic ratio exists on
internal lines [22]); wet cloth clinging can be baked as a sculpted shrinkwrap variant (HYPOTHESIS).

Motion: AC9 does not animate the avatar during simulation [19]. Options: simulate a settled pose per
shot (hero shots are near-static standing beats per the keyframe table), or take the settled garment and
bind it to the GNM armature (weights), accepting body penetration in strong poses (the Familiar pipeline
documents exactly this limit and a weight-smoothing script for it) [39].

### 7.3 Alternatives / prior art for the saree

- Google Cloud + Meesho VTO (Jul 2024): 2D TPS warp + pleat masks; their 3D route required **existing 3D
  files of a model draped in a saree** and rendered those in Blender — no simulation [42].
- BD-VITON (Mar 2026): first Bangladeshi-garment VTO benchmark (saree, panjabi, salwar kameez); states
  these garments have "complex draping, asymmetric layering, and high deformation complexities" that
  Western VITON datasets lack — image-space 2D try-on, not 3D [43].
- GarmentCode (MIT): parametric sewing patterns + simulation for tops/dresses/pants; no saree [44].
- Blender native cloth: pin groups + collisions can drape a large rectangle, but no pattern sewing and
  no pleat template; slower and more manual than AC9 (HYPOTHESIS).
- CLO3D / Marvelous Designer: paid, Windows/macOS, no Linux; saree would still be built by hand.

---

## 8. Indian-only calibration data (the part no model has)

- **Anthropometry**: Chakrabarti, *Indian Anthropometric Dimensions for Ergonomic Design Practice*
  (NID, 1997, 161 pp) — the canonical Indian adult dataset (standing/sitting heights, reach, limb lengths,
  hand dimensions); IIT Guwahati's ergonomics lab publishes a 27-parameter datasheet citing it [63].
  What it is good for: body measurement targets and percentile ladders per sex/region; what it lacks:
  full 3D shape covariance — so the GNM body basis still has to be *bent* to hit the Indian measurement
  distributions (the 61 skeletal scales + 100 body modes are the only levers).
- **Skin tone**: the concept's Fitzpatrick IV target; Monk Skin Tone (MST) 1–10 is the scale GNM's own
  evaluations use [9]; Humanoit exposes melanin/warmth/pheomelanin controls [45] — a starting point for
  an Indian tone palette (many tones, not one).
- **Hair**: no dataset; the add-on's hair must be a GN preset library (straight, wavy, curly; bun, braid,
  loose, wet-clumped). Blender 5.x Hair Curves + GN nodes are the tool; Human Generator's hair-as-curves
  and Humanoit's strand grooming are the UX precedents [45][59].
- **Body shapes**: no published GNM-compatible Indian shape PCA; the honest route is to build a small
  internal reference set (measured dimensions from Chakrabarti percentiles or the owner's own tape set)
  and validate the solver against it — a day of work per batch, needs no scans.

---

## 9. Effort, risk register, spike ladder

**Spike ladder (each item is one sitting, fails cheaply, and nothing below is started before the one above
passes):**

| # | Spike | What it answers | Cost | Kill sign |
| :--- | :--- | :--- | :--- | :--- |
| S1 | GNM env (Python 3.12 uv) + `gnm-v4` weights (~166 MB) + evaluate Head and Body at zero and ±1σ; print vertex counts, A-pose height, joint positions | does the model load and evaluate on this box; eval time per call | ~1 h | eval too slow for interactive sliders (fix: cache basis / chunked matmul) |
| S2 | AC9: install Blender 5.2 side-by-side; download `ac9_cloth_sim-0.8.0-linux-cuda-test.zip`; GPU detect + one short simulation; then a 6.3 m × 1.2 m rectangle on the bundled avatar with 6 fold lines + pins | does AC9 run on Linux at all; does a big rectangle hold pleats | ~2–4 h | GPU detection or solver start fails after the documented steps; pleats explode |
| S3 | Body target: set body 162 cm slender from MPFB base; fit GNM Body (Familiar scripts or own); measure achieved bust/waist/hip/inseam/shoulder and identity rms; nudge `body_*`/`skel_*` to hit 86/71/94/74/38 | can the basis hold her numbers; what rms it costs; where the Indian-cohort gap bites | ~1 day | rms ≥2 with >2–3 cm residual on any girth |
| S4 | Head fit: GLR small + GMR + Fitter on the clean face-grid panel (pg-039 top-left crop); report landmark error, uncertainty, time | does the AI face fit; does hair/bindi break landmarks | ~1 h | no face, or error tens of mm (fallback: crop hygiene / another panel) |
| S5 | Blouse (pattern from scratch) and a pleat-only saree segment (1 m wide skirt part with 6 pleats) in AC9 | does the sewn garment path work; do the pleats come out | ~1 day | cloth cannot keep pleats without pins everywhere |

**Time (ESTIMATE, one strong developer + agents):**

| Stage | Scope | Time |
| :--- | :--- | :--- |
| v0 as a CharMorph content pack + companion | GNM Body/Head as a character dir (morphs = GNM linear bases) + GNM 64-joint armature/Rigify path + our skin material stub + measurement readout + MCP tools | 2–4 weeks (ESTIMATE, if the pack prototype works) |
| v0 standalone (fallback) | GNM core + named controls + measured readout + armature (64 joints) + rigged GLB export + MCP tools + N-panel | 4–6 weeks |
| v1 usable | + Head photo fit + texture/skin library + shape keys/ARKit + GN hair base (bun/wisps/wet) + blouse/kurta/salwar | +6–10 weeks |
| v2 product | + saree drape + Indian calibration gates + body photo fit + mocap (body/face) + docs/skills | +6–12 weeks |
| Total | | order 4–8 months of continuous work (HYPOTHESIS) |

**What kills it (ranked):** (1) AC9 does not run on this Linux box and the saree has no other engine;
(2) the GNM body basis cannot hold Indian (petite) proportions within a usable rms; (3) GN hair quality
reaches only "game" not "film" without more art time than the owner will give; (4) no permissive body
predictor exists, so the shape layer is always measurement/silhouette-first, not one-click photo.

**What is already in our favour:** Apache-2.0 GNM (Head+Body, 930 DoF, sub-mm head); official Head
prediction; GPL pipelines that already do GNM→character (Familiar) and MPFB→photo fit via MCP (FaceFit);
a machine with 62 GB RAM and 490 GB disk; the house's own agent-driven Blender lane (blender-mcp 9876).

---

## 10. Open questions for the owner to rule

1. **Canonical target**: the written numbers (1:7.2 heads, elbow sleeve) or the sheet pixels (8.3–8.5 heads, short sleeve)? Everything downstream follows this choice.
2. **Hero shots**: are KF-01/09/14/25 all standing/near-static? (If yes, static-per-shot garment is enough and AC9's no-animation limit does not bite; if she walks, the cloth needs a different plan.)
3. **Face close-up ever needed?** If not, the head work is silhouette + hairline + back; if yes, the face/skin bar rises sharply.
4. **Saree in scope from day one, or blouse + kurta first and saree as its own spike?**
5. **AC9 tester stance**: accept the Linux test ZIP (unsupported, alpha, may break between versions) or wait/dual-boot Windows for the supported path?
6. **Add-on skeleton / videos you mentioned**: I will read them before writing any add-on code; the GNM core, the MCP server and the armature are the pieces to start with after that.
7. **CharMorph route**: do we build the **GNM content pack + companion panel** on CharMorph (fastest to something usable, needs the newer content packs from the group and one pack prototype), the **standalone add-on** (cleanest licence, longest), or a pack first and a standalone after? And can you get the group's newer content packs plus their pack-format notes?
8. **Floor check**: is v0.4.3 (seenbuklee) the exact build installed in your Blender, and is 5.3 the Blender you want the add-on to load in?

---

## Sources

[1] https://github.com/google/GNM — google/GNM — open ecosystem of parametric human models (GitHub)
[2] https://github.com/google/GNM/blob/main/gnm/shape/README_BODY.md — GNM Body README (model spec, limits)
[3] https://github.com/google/GNM/blob/main/gnm/shape/README_HEAD.md — GNM Head README (model spec)
[4] https://github.com/google/GNM/blob/main/gnm/prediction/README.md — GNM Prediction README (GLR, GMR, Fitter, OpenXR)
[5] https://arxiv.org/abs/2607.23687 — GNM Head: A Generative aNthropometric Model of the human head (arXiv 2607.23687)
[6] https://huggingface.co/google/gnm-v4 — google/gnm-v4 model card (v4.0, Body preview)
[7] https://google.github.io/GNM — GNM project site
[8] https://google.github.io/GNM/body/index.html — GNM Body page (shape space, formulation)
[9] https://github.com/google/GNM/blob/main/gnm/prediction/models/cards/glr_head_v4_0.md — GLR v4.0 model card (729 landmarks, 2D MPPE)
[10] https://github.com/google/GNM/blob/main/gnm/prediction/models/cards/gmr_head_v4_0.md — GMR v4.0 model card (MPVE 6.00 mm)
[11] https://www.youtube.com/watch?v=7G7f4Sc4A7g — Google GNM Is CRAZY Good at 3D Faces... Then I Gave It a Cat (Prompt Engineer 48)
[12] https://github.com/google/GNM/blob/main/gnm/shape/semantic_sampler.py — GNM semantic_sampler.py (Gender, Ethnicity enums)
[13] https://github.com/google/GNM/issues/430 — GNM issue 430: Body v4 shoulder crease at raised arm
[14] https://github.com/google/GNM/issues/425 — GNM issue 425: Body v4 hip flexion contour protrusion
[15] https://github.com/google/GNM/issues/422 — GNM issue 422: Head Prediction for stylized avatars
[16] https://github.com/openfashion-labs/ac9_cloth_sim — AC9 Cloth Sim (GitHub, Blender add-on; Windows/NVIDIA requirements)
[17] https://openfashion-labs.github.io/ac9_cloth_sim/ja/changelog — AC9 Cloth Sim changelog (ja) 0.8.0
[18] https://openfashion-labs.github.io/ac9_cloth_sim/installation — AC9 installation docs (Blender 5.2, system requirements)
[19] https://openfashion-labs.github.io/ac9_cloth_sim/features/body-and-guides — AC9 Body and guides (own avatar, upright -Y, guides)
[20] https://openfashion-labs.github.io/ac9_cloth_sim/features/measure — AC9 Measure (body/garment/ease, tapes)
[21] https://openfashion-labs.github.io/ac9_cloth_sim/features/pins — AC9 Pins (painted hold, 0.4 mm sag, move while running)
[22] https://openfashion-labs.github.io/ac9_cloth_sim/features/fold-roles — AC9 Folds (angle 0-180, mountain/valley, taper, merge fold)
[23] https://openfashion-labs.github.io/ac9_cloth_sim/features/run — AC9 Run (particle distance, draft, frames, no animation)
[24] https://openfashion-labs.github.io/ac9_cloth_sim/features/fabric — AC9 Fabric and interlining (weight, bending, thickness, stretch, shear, hysteresis)
[25] https://openfashion-labs.github.io/ac9_cloth_sim/features/diagnosis — AC9 Diagnosis (penetration 0.5-50 mm, crossings, stretch)
[26] https://openfashion-labs.github.io/ac9_cloth_sim/internals/simulation — AC9 internals: simulation runs outside Blender on NVIDIA GPU with Newton; non-deterministic
[27] https://openfashion-labs.github.io/ac9_cloth_sim/internals/for-developers — AC9 internals: for developers (core/ pattern JSON, solver/)
[28] https://github.com/openfashion-labs/ac9_cloth_sim/issues/46 — AC9 issue 46: Linux and AMD GPU testers wanted (0.8.0)
[29] https://github.com/openfashion-labs/ac9_cloth_sim/releases/tag/v0.8.0 — AC9 Cloth Sim 0.8.0 release assets
[30] https://github.com/openfashion-labs/ac9_cloth_sim/blob/main/ac9_cloth_sim/blender_manifest.toml — AC9 blender_manifest.toml (blender_version_min 5.2.0, platforms windows-x64)
[31] https://github.com/VerliererK/gnm-body-fit — gnm-body-fit: two photos + height -> GNM Body fit, 19 measurements (non-commercial)
[32] https://github.com/dollhouseai/mhr-to-gnm-body — MHR -> GNM Body V4 transfer, photo/stereo fitting
[33] https://github.com/Pdaa/gnm-body-tracker — GNM Body Tracker (MediaPipe pose -> GNM joint rotations; 8 proportion + 12 build modes)
[34] https://github.com/MiniDraco/humanoit-gnm — Humanoit + GNM Body v4 fork
[35] https://github.com/alisson-anjos/ComfyUI-MFM — ComfyUI-MFM: GNM v4 head/body nodes, face texture bake, MHR body merge
[36] https://github.com/beatsaway/gnm-essence — GNM Essence: body+face viewer, photo -> 10 sliders, head<->body sync caveat
[37] https://github.com/wolegequwangge/GNM-to-MetaHuman — GNM-to-MetaHuman Face Motion for Blender
[38] https://github.com/derQwertzus/GNM-Head-Add-on-for-Blender — GNM Head Blender add-on
[39] https://github.com/appleweed/FamiliarCharacterPipeline — FamiliarCharacterPipeline: concept images -> rigged GNM Body character
[40] https://github.com/facebookresearch/MHR — Meta Momentum Human Rig (MHR)
[41] https://github.com/openfashion-labs/ac9_cloth_retopo — AC9 Cloth Retopo
[42] https://cloud.google.com/blog/products/ai-machine-learning/virtual-try-on-technology-with-google-cloud-ai — Google Cloud blog: Building Virtual Try On for Sarees on GCP (Meesho)
[43] https://arxiv.org/abs/2603.07291 — Virtual Try-On for Cultural Clothing: A Benchmarking Study (BD-VITON)
[44] https://github.com/maria-korosteleva/GarmentCode — GarmentCode: modular programming framework for parametric sewing patterns
[45] https://github.com/azakhary/humanoit — azakhary/humanoit: open-source 3D character editor
[46] https://arxiv.org/abs/1607.08128 — Keep it SMPL (SMPLify)
[47] https://arxiv.org/abs/1904.05866 — Expressive Body Capture (SMPLify-X)
[48] https://arxiv.org/abs/2305.20091 — Humans in 4D (4D-Humans / HMR 2.0)
[49] https://arxiv.org/abs/2402.14654 — Multi-HMR: Multi-Person Whole-Body Human Mesh Recovery in a Single Shot
[50] https://arxiv.org/abs/2309.17448 — SMPLer-X: Scaling Up Expressive Human Pose and Shape Estimation
[51] https://arxiv.org/abs/2407.07532 — Neural Localizer Fields for Continuous 3D Human Pose and Shape Estimation
[52] https://arxiv.org/abs/2511.15586 — MHR: Momentum Human Rig (arXiv)
[53] https://arxiv.org/abs/2204.02776 — 3D face reconstruction with dense landmarks (Wood et al. 2022)
[54] https://github.com/openfashion-labs/ac9_cloth_sim/releases — AC9 Cloth Sim releases index (v0.1.0 to v0.8.0)
[55] https://extensions.blender.org/add-ons/mpfb — MPFB — Blender Extensions page (what MPFB does / is not)
[56] https://github.com/makehumancommunity/mpfb2 — makehumancommunity/mpfb2 (MPFB2 repo)
[57] https://github.com/animate1978/MB-Lab — MB-Lab (animatel1978/MB-Lab)
[58] https://github.com/Mesh-Wrights/MetaHumanForBlender — MetaHuman for Blender (unofficial, GPL-3.0)
[59] https://humgen3d.com — Human Generator for Blender (commercial)
[60] https://github.com/VGCLUB/facefit-mpfb — FaceFit: MPFB2 head <-> photo fitting via MCP (GPL-3.0)
[61] https://github.com/freemocap/freemocap — FreeMoCap (open motion capture)
[62] https://github.com/ahujasid/mcp-for-blender — ahujasid/mcp-for-blender (Blender MCP community plugin)
[63] https://ergonomics-iitg.vlabs.ac.in/Reference%20Datasheet_static.html — IIT Guwahati anthropometric datasheet (source: Chakrabarti 1997, Indian Anthropometric Dimensions, NID)
[64] https://github.com/seenbuklee/CharMorph — seenbuklee/CharMorph (v0.4.3 Dec 2026; hair curves, fitting perf)
[65] https://github.com/Upliner/CharMorph — Upliner/CharMorph (upstream; GPL-3 code, AGPL-3 data)
[66] https://github.com/Upliner/CharMorph-db — CharMorph-db (character/morph database; last push Jul 2024)
[67] https://sites.google.com/view/universalhuman/gallery — Universal Human (Chris Jones) gallery — quality target; videos list
[68] https://sites.google.com/view/universalhuman/products/rigs/body-rig — Universal Human Body Rig product page
[69] https://sites.google.com/view/universalhuman/products/base-meshes/female-base-mesh — Universal Human Female Base Mesh page
[70] https://sites.google.com/view/universalhuman/products/shaders-textures/skin-shader — Universal Human Skin Shader page
[71] https://sites.google.com/view/universalhuman/products/shaders-textures/head-textures — Universal Human Head Textures page (8K maps, layers, wrinkle maps)
[72] https://sites.google.com/view/universalhuman/products/musculoskeletal-systems/musculoskeletal-head — Universal Human Musculoskeletal Head page
[73] https://sites.google.com/view/universalhuman/faq — Universal Human FAQ (mocap, export, scan transfer, complete package)
[74] https://sites.google.com/view/universalhuman/license-agreement — Universal Human licence (royalty-free use, no redistribution)
[75] https://www.youtube.com/channel/UCNZ69Kmb3EBMfaMk1x3OsMw — Chris Jones — Universal Human YouTube channel
