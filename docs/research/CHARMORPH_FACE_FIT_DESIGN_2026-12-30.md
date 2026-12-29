# Face fit — engineering design (next step), 30 Dec 2026

Senior-engineer plan. Scope: fit the Vitruvian head to the stored reference face
(`concept.pdf` p.39 2×3 grid, p.40 profiles) through the agent API, the same way the body
was fitted to the written numbers. No new models trained, no GNM dependency in the
critical path.

## 1. Objective and acceptance

Produce one reproducible command that takes the reference face and returns fitted head
controls + report + .blend:

    flatpak run org.blender.Blender -b --python tools/charmorph_fit_face.py -- \
        --ref ref_face_landmarks.json --out DIR

Acceptance gates (hard):
- G1  Vertex-map sanity: reprojection of the 468 landmark vertices onto the render
       matches the detector points, mean error <= 1.5 px at 1024 px frame.
- G2  Fit residual: similarity-aligned 2-D RMS over 468 landmarks <= 0.02 * IOD
       (IOD = inter-ocular distance) against reference panel 1.
- G3  Cross-panel stability: fits from panels 1, 2 and 4 (all near-frontal) differ
       by <= 0.015 * IOD on the fitted landmark positions.
- G4  Reproducible: same inputs -> byte-identical control JSON (hash recorded).
- G5  Human-visible proof: overlay PNG (reference landmarks vs model projection) and
       a 3-panel contact sheet, written next to the report.

## 2. Inputs (frozen, hashed into report.json)

- Reference image: `concept.pdf` page 39 (`pg-039.png`, 2×3 face grid, 1344×756) — panels
  1 (top-left), 2 (top-centre), 4 (bottom-left) used for fit/stability; others only sanity.
- Profiles: `pg-040.png` (4-view head/chest, wet hair) — phase 2 only (no landmarks).
- Written spec: height 162, bust 86, waist 71, hips 94, inseam 74, head:body 1:7.2.
  Contradiction rule: written numbers + Indian anthropometry win over pixel measurements.
- Model asset: Vitruvian 2.0.1 (CC0) + preset `NorthIndian` + `Gender_Female=1` +
  body-fit controls from `tools/charmorph_fit_body.py` (report in `fit1/report.json`).

## 3. Dataflow

    pg-039.png ──crop panel──▶ ref_landmarks.json          (once, MediaPipe Tasks FaceLandmarker 468)
    Vitruvian neutral head ───▶ front ortho render (1024²) ─▶ FaceMesh 468 ─▶ vertex_map.json
                                                                  (468 landmark -> mesh vertex)
    fitter: controls -> set_controls -> project 468 vertices (x,z) -> align to ref (similarity
            on 5 anchors) -> weighted RMS loss -> coordinate descent
    outputs: face_controls.json, report_face.json, overlay.png, fitted_face.blend

No rendering inside the optimisation loop: the 468→vertex map is fixed once, so an
evaluation is one `set_controls` + numpy projection (~0.1–0.2 s).

## 4. Components and contracts

### 4.1 `tools/charmorph_face_landmarks.py`
- Input: PNG path, optional crop box (x0,y0,x1,y1).
- Output JSON: `{image, size, detector:"mediapipe.tasks.FaceLandmarker v1", model_sha256, n:468, points:[[u,v]...] (pixel),
  anchors:{left_eye:33,right_eye:263,nose:1,mouth_l:61,mouth_r:291,chin:199}}`.
- Uses MediaPipe Tasks `FaceLandmarker` (mp.tasks.vision, 468 landmarks; model asset
  face_landmarker.task pinned by sha256; note: legacy `mp.solutions.face_mesh` does not
  exist in mediapipe 1.5.0). Pin detector version in output. Overlay PNG for eyeballing.

### 4.2 vertex map (inside fit tool, `--build-map` or auto if missing)
- Neutral head render: hide particle systems (EyeBrow, Eyelashes) and hair; Workbench/
  emission clay material; orthographic camera front (X horizontal, Z vertical), framing
  head only (derive from head vertex bbox: z >= 0.80 H), 1024×1024.
- Run FaceMesh on render → points → for each point, ray cast (BVH, from camera through
  point) to first hit → store vertex index + depth; nearest-vertex fallback.
- Saves `vertex_map.json`: `{136 indices, image_size, render_matrix(4x4), mean_reproj_px}`.
- Gate G1 checked here.

### 4.3 Optimiser (`tools/charmorph_fit_face.py`)
- Control subset (auto from catalog categories; explicit allow-list in code):
  `Cheeks`, `Chin`, `Eyes`, `Face`, `Head`, `Jaw`, `Mouth`, `Nose` — 60–80 L2 controls,
  each with catalog [min,max], initial from current preset, hard box `|Δ| <= 0.35` from
  preset unless `--free`.
- Loss: landmark residual after similarity alignment on anchors:
  align model points to reference by 2D similarity (translation + rotation + uniform scale)
  from the 5 anchors (least squares); residual over 468 points with region weights
  (nose/eyes 1.0, mouth 1.0, jaw contour 0.5 — contour points move with head width);
  + ridge λ‖Δ‖² (λ=0.002) to keep identity when unconstrained.
- Solver: coordinate descent, step ladder 0.30 → 0.20 → 0.10 → 0.05, best-of ±step per
  control; repeat until no improvement; deterministic order = catalog order.
- Also report per-region residuals + top moved controls.

### 4.4 Report (`report_face.json`)
- inputs (paths + sha256), gates G1–G4 values, residuals before/after, controls, runtime,
  per-region table, anchor coordinates, detector version.

## 5. Failure modes and fallbacks (pre-decided)

| risk | detection | fallback |
| :--- | :--- | :--- |
| MediaPipe unavailable / py version | import fails | pin venv python 3.12 in `uv run --python 3.12 --with mediapipe`; if still no: manual anchors from vision read of panel 1 + full 468 dropped to 68-point subset |
| Detector misses on AI face / hair occlusion | points count != 468 or anchors off (overlay) | choose another panel; crop tighter; else manual 5-anchor + region boxes |
| Render not detectable (clay, no eyes) | FaceMesh returns nothing | add slight diffuse shading + keep eyebrow/eye geometry visible (hide only particles); else cast vertex by 2D-nearest visible vertex without detector on render (map from reference detector to render via silhouette alignment) |
| Contour landmarks unstable (jaw) | high cross-panel variance | down-weight contour (0.5) — already in loss; G3 measured on inner landmarks (0–17, 27–35, 39–47, 48–67) |
| Coupled controls (eye distance vs head width) | loss stagnates >10% above G2 | reorder: coarse (Face/Head) then features; or allow pair moves (both in same step) |
| Overfit to AI face | controls at bounds | bound |Δ| <= 0.35; report bound hits; human review of overlay |

## 6. Task list (in order; each closes with its gate)

- T0  (done 30 Dec) mediapipe 1.5.0 installs under `uv run --python 3.12 --with mediapipe`;
      legacy `mp.solutions` is absent, `mp.tasks.vision.FaceLandmarker` is present → use the
      Tasks API with the pinned face_landmarker.task model.
- T1  (1 h)   landmarks on panels 1/2/4 → `ref_landmarks.json`; overlay PNG; gate: 468 pts,
      anchors plausible (eye line, nose, mouth).
- T2  (2–3 h) neutral head render + vertex map; gate G1; save `vertex_map.json`.
- T3  (3–4 h) fitter + run; gates G2/G3/G4; per-region table; contact sheet.
- T4  (1 h)   docs (`docs/AGENT_MCP.md` § face fit), commit, update PR #5 (or stacked
      branch `face-fit` if #5 is being reviewed), comment with the gate numbers.
Total: one working day, no ML training, no GPU (CPU only; no Cycles render).

## 7. Explicit non-goals for this step

- No skin/texture/material work (that is the Indian skin set later).
- No hair, no clothes, no saree.
- No GNM in the critical path. GNM Head fit (official GLR/GMR) is an optional independent
  verifier later: if its fitted 3-D landmarks agree with ours within 3 mm it strengthens
  the result; disagreement is reported, not silently averaged.
- No profile-view loss (p.40) in v1; added as second view term in v2 only if G2 is met
  on the front but the side silhouette is clearly off.

## 8. Where it plugs in

- Same `agent_api` surface the body fit uses (`new_character`, `set_controls`,
  `set_skin`, `save`); no new MCP tool needed for the optimiser (tool runs as its own
  headless script; reuse `agent_api` functions directly).
- Output of this step feeds the next: skin tone/material preset (Indian), hair, finalize
  rig (rigify), then MCP-driven scene capture.
