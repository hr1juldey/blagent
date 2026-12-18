# Ray-traced audio in Blender — research + design (18 Dec 2026)

Owner's order: figure out how to do ray-traced audio INSIDE Blender
based on Blender-native objects, plus SOUND MATERIALS and SOUND
SHADING. "It has already been done in the past 10 or 13 years ago."

## What the research found (all verified online today)

1. JUST4RIR / Gypsilab openRay — Aussal & Gueguen, arXiv 1811.05784
   (2018, GPL 3.0). THE precedent: a ray-tracing/image-source hybrid
   WITH A PYTHON INTERFACE USED AS A BLENDER PLUG-IN. Reads the
   Blender mesh (436k faces for the theater of Orange), ~1M rays,
   divide-and-conquer binary tree reduces ray/element complexity to
   near-linear, computes per-source impulse responses, FIR filters
   natively over 8 OCTAVE BANDS with material absorption. This is the
   "10-13 years ago" work the owner remembers.
2. SOUND MATERIALS = octave-band absorption coefficients alpha
   (62.5Hz, 125, 250, 500, 1k, 2k, 4k, 8k). Open databases exist:
   the ODEON material database (used by Gypsilab/Just4RIR) and the
   University of Hartford Acoustic Material Database (used by CRAM).
   Examples: concrete block 0.36/0.36/0.44/0.31/0.29/0.39/0.25/0.25;
   hollow wooden podium 0.4/0.4/0.3/0.2/0.17/0.15/0.1/0.1.
3. CRAM (MIT, gregzanch/cram): stochastic ray tracing -> IR,
   image-source early reflections, FDTD-2D, Sabine/Eyring/Arau RT60;
   material DB; UI patterns explicitly modeled on Blender. Browser
   tool, imports DXF — the solvers and material data are the reusable
   part.
4. Ramsete — CC0-friendly acoustic ray tracer; workflow documented
   as "build your custom 3D geometry inside Blender."
5. BlenderArtists "Path Traced and Binaural Audio for Blender"
   thread: community asked for it; core NEVER implemented it. What
   exists in Blender today: OpenAL-backed speakers (positional in
   the VIEWPORT only), and rendered audio is HEADLOCKED stereo — no
   ambisonic export, no HRTF in the render pipeline. Speakers
   parented to moving objects do not render spatially.
6. The engines with Unreal/Unity counterparts but no Blender port
   (the owner's "Great Race Audio" family): Steam Audio (Valve, OPEN
   SOURCE, C API, Embree/OpenCL accelerated), Microsoft Project
   Acoustics/Triton (wave-based, source-available), Google Resonance
   (inactive), NVIDIA VRWorks Audio (proprietary GPU path traced).
   None integrate with Blender; the Blender parts of such efforts
   are retired/dead. If one is ever pulled as an external dep, Steam
   Audio is the only open-source one with a C API.
7. Sound path tracing is CHEAP: ~100k rays give good results (a
   1080p/1spp image is ~2M samples). CPU/numpy feasible; GPU optional
   later. Fewer samples than images by ~20-700x.

## The design: ray-traced audio as a BLAGENT lane over native objects

Everything geometric stays native; the kernel is a blagent engine
module; the result re-enters Blender through the existing VSE lane.

| Concept | Native carrier |
|---|---|
| Sound source | SPEAKER object (position, volume, cone) — already 3D |
| Listener | CAMERA (or a listener-empty); camera = ears |
| Geometry | evaluated scene meshes (depsgraph, same discipline as scene.audit) |
| SOUND MATERIAL | per-material custom property `absorption_8band` = 8 floats from the ODEON/Hartford libraries; default by material name lookup |
| SOUND SHADING | each reflection multiplies ray energy by (1 - alpha_band) per octave band — exactly BSDF shading with 8 scalars instead of a spectrum; scattering/diffusion coefficient optional second property |

Kernel (paper-proven algorithm, re-implemented as engine code —
2018 code does not run on 5.3 today):
1. Emit rays from the speaker position (Fibonacci sphere sampling).
2. Vectorized Moller-Trumbore ray-triangle intersection over the
   evaluated mesh; binary-tree/BVH divide-and-conquer for near-linear
   complexity at 100k+ faces.
3. Specular reflection (Snell-Descartes); energy *= (1-alpha_8band)
   of the hit face's sound material, tracked per octave band.
4. Hybrid image-source pass for early reflections (order <= ~6).
5. Accumulate rays crossing the listener sphere -> impulse response
   per octave band -> 8-band FIR filter per (speaker, camera) pair.
6. Convolve the speaker's audio file with its FIR -> spatialized
   stem; HRTF (dummy-head HRIR set) at the listener for binaural.
7. Re-inject: the processed stems land in the VSE as sound strips
   (the compositor round-trip's audio twin) — per-shot, gate-checked.

Where it sits in the split: the KERNEL + material libraries + FIR
math = INSIDE blagent (mathematics); sources/listener/geometry =
INSIDE Blender (native, check-don't-build honored); Steam-Audio-class
GPU engines stay EXTERNAL and pull-able but are NOT needed for the
film's room-scale truth — the 2018 precedent runs on CPU.

## UPDATE 18 Dec evening — the modern engine (owner: "find the raytraced
audio modern version — the one UE5 uses / godot uses")

- **Steam Audio 4.8.1** (Valve, ex-Phonon) = the UE5 engine. Apache
  2.0, Linux x64, released 2026-02-11, repo active Dec 2026. The
  Unity/UE/FMOD/Wwise plugins sit on an ENGINE-AGNOSTIC C API core:
  api_scene (static/instanced meshes + materials), api_direct_effect
  (occlusion + distance + air absorption), api_indirect_effect
  (ray-traced reflections + reverb via Embree or AMD Radeon Rays),
  api_path_effect (portal/doorway propagation), api_hrtf (binaural),
  api_probes (baked). Integration path: ctypes over libphonon in
  blvoice (pulled dep; Apache 2.0 allows bundling).
- **Resonance Audio** (what Godot uses) = WRONG tool: Apache 2.0 but
  dead (last push 2022-09) and not ray-traced (parametric HRTF +
  reverb model, no geometry, no occlusion, no reflections).
- Three-tier doctrine: Steam Audio = game-grade propagation for the
  film scenes; pyroomacoustics = measured RIR physics/verification;
  blagent numpy kernel = CI reference that gates both. Blender-native
  bindings do not exist for any of them; our part is the exporter.
