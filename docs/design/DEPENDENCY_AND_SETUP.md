# Dependency triage + the setup layer (owner ruling, 18 Dec 2026)

Owner's words: "if I start shoving AI models inside that will kill the
whole project properly in a bad way. I want it as an orchestrator
operator and collaborator not as one bullet fits all." Correction the
same hour: light AI models (Cactus-class) ARE in the family as
dependencies; heavy generators are not. Math and the sound-mixing
core are INSIDE; whatever is not core is OUTSIDE.

## The triage (what is inside / outside / hard / soft)

### INSIDE blagent (the core, frozen-kernel doctrine)

| Part | Why inside |
|---|---|
| Bridge kernel (socket, pump, dispatch, snapshot/rollback, armor) | The frozen kernel; every op flows through it |
| Rails, gates, typed contracts (Pydantic V2) | Correctness for weak models; errors structural |
| Story/vault compiler (markdown -> spec -> VSE/HTML) | Deterministic, zero-model; the exchange format bakes here |
| Sound MIXING MATH (two-bus, ducking, LUFS/R128, cue measurement, stems as JSON) | "Sound is mathematics"; measurement + composition judgment as code — monitoring easy, aesthetics encoded as parameters |
| Procedural synthesis (seeded numpy SFX — anime-studio doctrine) | Deterministic, free, tiny; bit-reproducible |
| Indexes (vault FTS, api census) | No token burn; query, never re-read |

### INSIDE AS A PULLED DEPENDENCY (in-family, not packaged)

| Part | Form |
|---|---|
| Cactus-class light models (Needle/Whistle/Mirage) | External runtime, used THROUGH their platform ("if you don't use that stack the speed will not come"); never raw weights vendored |
| Local GGUF planner (future middle tier) | Pull-on-trigger; must pass the same gate suite |

### OUTSIDE (external, per-need, license-checked; NEVER vendored)

| Part | Rule |
|---|---|
| Voice/TTS + cloning (PocketTTS etc.) | Owner supplies or a soft dep; text in, stems out |
| Image/video generators, neural foley (Stable Audio Open, AudioLDM...) | GPU + license check each time; film != explainer difficulty — pull only when a shot demands it |
| Director-tier LLMs (Hermes itself) | blagent is USED through a Hermes, never standalone |
| Editors (Logseq/Obsidian) | Lenses over the vault; open source, one-click, MCP servers already exist (mdvault) |

### Hard vs soft

- HARD (setup refuses without them): Python 3.12, Blender 5.3+, the
  bridge kernel, ffmpeg (the mix bounces through it).
- SOFT (each reports "missing, needed for X, install hint" and the
  rest works): librosa/numpy analysis tier, Cactus runtime, otio
  interop, PocketTTS, MC vault servers, ffmpeg-filters beyond core.

## The setup layer (modeled on Hermes's setup section)

Hermes pattern, extracted: a bootstrapping installer, `hermes setup`
(wizard), `hermes doctor` (health check), settings in config.yaml /
secrets in .env, machine-readable states everywhere, external deps
pulled per need (MCP catalog, providers). Copied for blagent:

1. AGENT-FIRST: `blagent setup --json` — idempotent, non-interactive,
   one command an installer agent (Hermes or any other) can run; every
   step reports {ok, missing, fix} so the agent can act without
   parsing prose. Installers are agents; humans are daily ops.
2. HUMAN FALLBACK: same command without --json prints a readable
   checklist. One path, two renderings.
3. `blagent doctor --json` — live health: bridge port, Blender build
   (5.3 API census), ffmpeg, soft deps, each with a fix hint. Exit
   code 0/1 machine-checkable.
4. CONFIG SPLIT (Hermes law): settings in blagent.toml; credentials
   NEVER in the repo or config — they live with the caller (Hermes
   .env); blagent needs no credentials to run its core.
5. Deps are DECLARED, never vendored: a manifest of soft deps with
   roles and install hints; setup installs only what the chosen
   capability set needs (core / film / full).

## Sound tier (following anime-studio, extended for film)

Anime-studio solved explainer-grade audio; film is a different level
(owner). We keep its measured doctrine and go further:

- Two-bus mix (VOICE + BED), sidechain ducking with MEASURED
  parameters, EBU R128 targets — as engine code (spec JSON, no
  re-render to recompose).
- Cue sheets with measured durations; audio IS the timeline clock.
- NEW for film: stem taxonomy beyond voice/bed (dialog, music, sfx,
  ambience), bus hierarchy, dialogue-first mixing, loudness ranges
  per delivery (theatrical vs web), scene-level mix states bound to
  the vault's cut (re-cut re-mixes).
- The aesthetics problem (owner: "monitoring easier, understanding
  harder, communicating harder"): parameters ARE the communication —
  every aesthetic decision is a number in a spec a weak model can
  read, and every mix is re-measurable (LUFS, TP, LRA, duck depth).
  Judgment models never see waveforms; they see numbers.
