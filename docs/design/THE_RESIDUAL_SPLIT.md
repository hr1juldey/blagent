# THE RESIDUAL (অবশেষ) — pipeline split (owner ruling, 18 Dec 2026)

Title law: the film is THE RESIDUAL / অবশেষ (AI engineers) — NOT
"Chhayar Pakhi". Story is NOT fully made yet; the vault holds its
draft state. RAM-disk/SSD strategy is PARKED — owner: "that is our
headache, we will figure out."

## The three-way split

### INSIDE BLAGENT (orchestration + cognition; the harness)

| Part | Why |
|---|---|
| GATE-BY-GATE STAGE MACHINE (owner law, invideo-open-source pattern): story lock → audio lock → blockout/animatic lock → pass sanity → keyframe QC → interpolation QC → upscale QC → final encode. No later stage runs until the cheap repetitive stage before it is FULLY LOCKED. | Escalating cost discipline; each gate is a deterministic check, not a vibe |
| COMPOSITOR ROUND-TRIP DRIVER: export passes out of Blender → dispatch to the external gen tier → re-inject generated layers back into Blender's compositor/VSE → live preview. The owner's exact words: without this "we are royally fucked on the final generation previews." | The preview loop is the product surface; blagent owns the loop, Blender owns the pixels |
| RESOLUTION LADDER POLICY: most generation happens LOW-RES, upscaled per stage; the ladder (which stage gets which res, when upscale happens) is blagent's decision data | Cost law, same as the FPS ladder |
| Vault (story/songs/boards/cut) + timeline compiler + VSE re-cut | BUILT (vault, cut.md EDL, live re-cut proven) |
| Velocity tagger (per-second keyframe FPS tiers from joint deltas) | Math over depsgraph reads — blagent-side |
| Interaction intake: typing (chat), voice (Whistle), MediaPipe performance capture as TIMING/PACING ONLY (never ground truth — owner law), mood-board image pasting + POINTING captured via gp.read (built) | All inputs become typed events; none become pixels in the agent's head |
| Worker tier QC loops (Needle hands / Mirage crops) + gates/rails/audit | BUILT |
| Sound-mix math: two-bus ducking, LUFS/R128, cue sheets, stem specs, binaural pan decisions; ray-trace depth questionable → external DSP when needed | Sound is mathematics; parameters are the communication |

### INSIDE BLENDER (native — CHECKED, use not build; owner law)

| Part | Notes |
|---|---|
| Compositor: File Output node (multi-layer EXR: Depth, Normal, Mist, AO, Cryptomatte, Object ID), Image nodes for layer re-injection, Viewer for previews | The round-trip's two ends live here |
| EEVEE Next 1-sample pass rendering | Fast control passes, full render-pass control (owner rejected flat viewport-only) |
| VSE: timeline, scene strips, sound strips, cross-dissolves, preview | BUILT as ops (vse.*); Blender is the viewport for the initial timeline (owner) |
| Speakers + binaural PLAYBACK | Owner correction: speaker objects are ALREADY 3D sources — distance, cone, and panning relative to the CAMERA are native, so the camera is the listener. Check-don't-build applies: place speakers in the scene and Blender spatializes them. What Blender lacks is acoustic PROPAGATION (reflections/occlusion/reverb) — external and only per-shot |
| Grease Pencil annotation channel | BUILT (gp.trace_image, gp.read) |
| Cameras: locked rigs, match-cut geometry, projection/ortho | camera.add carries it |
| Destruction/physics: rigid body, cell fracture; the owner's early-session GPU destruction recipe + physika/baku/sculta references (recover via session_search when the lane opens) | Check before building — much exists |
| NLA + retarget lanes | Motion pipeline exists (avani-motion memory) |

### EXTERNAL (pull-on-need, license-checked, never vendored)

| Part | Role |
|---|---|
| ComfyUI + Ideogram 9B + ControlNet stack | The neural shader/lighting engine; driven by blagent via HTTP workflow JSON per shot |
| RIFE / FILM interpolation | 2–6 FPS → 24 FPS bridging |
| Upscalers — CHOICE OPEN (owner 18 Dec: ESRGAN or not depends on speed; diffusion upscaling or not is also open) | The ladder's up steps; pick per measured speed at the upscale gate, not by preference |
| Voice: TTS + cloning; ACE-Step (character-sung stems in cloned timbre); Stable Audio Open (foley) | Audio-first: the radio play master locks BEFORE video |
| GVHMR / SMPLest-X + MediaPipe | Performance capture → SMPL-X → contact-aware retarget; capture gives TIMING, contact solve stays in-Blender |
| Ray-traced audio DSP | Blender speakers play; they do not ray-trace — external mixing when spatial truth is needed |

## Interaction law (owner, 18 Dec)

Primary = typing + talking. With camera: MediaPipe mocap delivers
timing and pacing ONLY — never ground truth. Images/mood boards are
pasted and POINTED AT — pointing captured as GP strokes (gp.read) and
resolved against the board layout. Every input lands as a typed event
in the vault or the timeline, never as prose for a model to re-guess.
