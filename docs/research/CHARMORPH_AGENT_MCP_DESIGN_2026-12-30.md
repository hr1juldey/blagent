# CharMorph agent control: MCP design and task list (30 Dec 2026)

Owner's direction (30 Dec 2026): "First we will fix and make it installable properly. Then we
will have to integrate some way with skills and workflows with MCP server so that the add-on
can be fully, mathematically, properly controllable and workable with AI agents... The UI will
let me work manually, but what I want is working with MCP server as good as Humanoit or
better... you first fix the basics, then set out tasks for yourself and plan the engineering
design. Take some inspiration from Hitch Hermes and other places."

## 0. State after the fix (30 Dec, verified)

- Synced fork branch `blender5.3-fixes` on hr1juldey/CharMorph = seenbuklee master (v0.4.3-hotfix
  + 24 Dec fitting optimization) + our NumPy-2 hair `cnts` cast (af37c24 carried over). The two
  other fixes of `blender5-vitruvian-fixes` (finalize morph.data/morph.name, drivers child lookup)
  are already in upstream master. Local clone: `~/Documents/code/CharMorph`.
- Installed in flatpak Blender 5.3.0 (zip install via `bpy.ops.preferences.addon_install`,
  overwrite), enabled at startup, prefs saved. Backup: `~/.hermes/backups/charmorph-2026-12-30/`.
- Character data: Vitruvian v2.0.1 (CC0, 1.5 GB, 28 Dec 2026) at
  `.../5.3/scripts/addons/CharMorph/data/characters/Vitruvian`; lists.json flagged downloaded=true.
- Headless smoke tests (real 5.3 config):
  - `charmorph.import_char` → `cm_vitruvian` 173,928 verts, 8 materials, UVs VitruvianUV_UDIM,
    Game_Pack, 3DScanStore, TexturingXYZ; lacrimal + tearline assets fitted.
  - with `use_sk`, `import_morphs`, `import_expressions`: 911 shape keys, 24.1 s.
  - 20 hairstyles, 12 presets (incl. NorthIndian, SouthIndian), 1 texture set (4K), L2 morphs
    ~150 (Age_Baby, BodyType_*, Chest_Breast_Size, Waist_Hips_Width, ...), L3 FACS (blink, lips,
    jaw, tongue, neck ...).
- Old 5.2 add-on (0.4.0, Blender 4.4, 1.5 GB updater backup) moved out to
  `~/Documents/code/CharMorph-5.2-archive` (kept, not deleted).
- The install error ("bl_info ... does not match ... about.py") is CharMorph's own guard in
  `__init__.py`; every current branch/zip has matching dicts, the failing copy was a mixed/old
  install (0.4.0 vs 0.4.3). Fresh install on 5.3.0 reproduces nothing.

## 1. Goal and scope

Agent-first control of the whole character through one MCP server: create character, pick and
set every morph/FACS control, skin, hair, assets, finalize/rig, save. No manual fitting. UI
stays for humans. Must work headless (batch) and inside the GUI Blender. Must be compatible
with Hitch through standard Blender data (mesh/armature/blend), not embedded in Hitch.

Out of scope for phase 1: new body fitting maths (GNM/Indian anthropometry) — that comes in
phase 2 (a `measure` tool now, targets later); new geometry/texture generation.

## 2. What exists to build on

- CharMorph interior API: `CharMorph.morphing.manager` (singleton), `manager.morpher`, morphs
  (L1/L2/L3), `morph()`, `materials.get_node_outputs()` (material slider surface),
  `charlib.library.chars`, `char.hairstyles/assets/presets/texture_sets`, `finalize`, `rig`,
  `rigify`, `pose`, `hair`. The archived `blender-charmorph` skill documents the skin slider
  surface and the Cycles-only 4K stack.
- Blender 5.3 flatpak; legacy addons path
  `~/.var/app/org.blender.Blender/config/blender/5.3/scripts/addons/` (CharMorph there now).
- House: `blender_mcp.py` addon (BlenderMCP socket) already in 5.3 addons; blagent uses a
  socket lane; skills `blender-live`, `blender-live-observe`, `digital-human-characters`.
- Humanoit MCP contract (55 tools) as the bar: `inspect`, `list_controls`, `set_controls`
  (batch, undoable), `open_project/save`, `capture`, `list_*`, pair-code auth, explicit state.

## 3. Architecture

    Hermes / any MCP client
        │  MCP (streamable HTTP or stdio)
        ▼
    charmorph-mcp  (host process, uv venv, mcp SDK)
        │  newline JSON over localhost TCP (single writer, request id)
        ▼
    Blender (5.3)  ── CharMorph addon
        ├─ agent_bridge.py   (socket server, main-thread queue via bpy.app.timers)
        ├─ agent_api.py      (pure functions: no UI logic, dict in/out, undo per call)
        └─ existing CharMorph internals (manager, morpher, materials, charlib, finalize, ...)

- Why a host-side MCP process: Blender's embedded Python cannot take pip packages reliably
  (flatpak), while MCP SDK + tests live happily in a uv venv. The socket protocol is small and
  testable without MCP.
- Why not reuse BlenderMCP 9876 only: it relays arbitrary `execute_code` — good for us as
  fallback, but not a typed, safe, inspectable tool surface. We will expose a typed surface
  and can register extra `charmorph.*` verbs in the blagent lane for Hitch use.
- The bridge thread never touches bpy; it pushes (callable, args) into a queue; a persistent
  timer drains the queue on the main thread, collects the result/traceback, returns it.
- Every mutating call is one undo step (undo_push "CharMorph: <tool>"), refused in background
  mode (no undo), and serialized (lock).
- Auth: bind 127.0.0.1 only; random token printed in the addon prefs panel and required in the
  hello message (same idea as Humanoit pair code). No auth needed for headless batch calls.

## 4. Tool surface (phase 1, ~18 tools)

Read (cheap):
1. `charmorph.status` — active char, applied preset, loaded library chars, version.
2. `charmorph.list_characters` — chars on disk (name, license, size, installed).
3. `charmorph.list_controls` — the full catalog: L1/L2/L3 morph names, labels, current, limits;
     material outputs; hairstyles; assets; texture sets; presets. Filter by group. (cached JSON)
4. `charmorph.inspect` — active char summary: shape keys count, non-default controls (only
     values != default), materials, texture set, hair, fitted assets, rig, bbox/height.
5. `charmorph.measure` — returns height, bbox, plus (phase 2) body measures on the mesh.

Write (one undo step each):
6. `charmorph.new_character` — {char:"Vitruvian", preset?: "NorthIndian", use_sk, morphs,
     expressions} — creates at cursor, returns id + summary.
7. `charmorph.apply_preset` — {preset}.
8. `charmorph.set_controls` — {values: {name: v, ...}, normalize?} batch (unknown names →
     error listing nearest). Sets morph values on the active morpher (`morph()` path), refresh.
9. `charmorph.reset_controls` — {names?} (all if omitted).
10. `charmorph.set_skin` — {melanin?, tone?, hemoglobin?, roughness?, ...} through the material
     manager outputs; validates the char's available outputs (Reom vs Vitruvian differ).
11. `charmorph.set_hair` — {style, color?, length?}; optionally `hair_off`.
12. `charmorph.wear_asset` / `charmorph.remove_asset` — {asset}.
13. `charmorph.finalize` — {rig:"rigify"|"none", expressions, shape_keys} → rig + drivers;
     returns objects created.
14. `charmorph.capture` — {view: "front"|"three_quarter"|"side"|"head", size, engine?,
     samples?} → PNG into scratch dir, returns path (reuse render setup; Cycles for skin).
15. `charmorph.save` — {path} → .blend (and optional .glb export).
16. `charmorph.load` — {path}.

Deferred/phase 2: `charmorph.fit_body` {targets...}, `charmorph.import_gnm`, `charmorph.pose`,
`charmorph.expression`.

## 5. Tasks (owner: agent; each ends with a runnable check)

- T0 (done 30 Dec): sync fork, install, character pack, cleanup, smoke test.
- T1 — interior probe (half day): headless script that dumps the real API: manager/morpher
  methods, L2/L3 names & limits, material output names per char, preset contents, hairstyles,
  assets; writes `catalog_vitruvian.json`. Gate: file exists, counts match (911 SK, ~150 L2).
- T2 — `agent_api.py` (1–2 days): implement read tools + `new_character`, `set_controls`
  (batch), `apply_preset`, `set_skin`, `save`, `measure`. Gate: headless script (no UI) creating
  the char from scratch to saved .blend, with asserted numeric checks (vertex count, height,
  a sampled control delta), repeatable (same JSON on rerun).
- T3 — bridge + host MCP server (1–2 days): `agent_bridge.py` TCP server in addon with token,
  start/stop from prefs + auto-start flag; host `charmorph-mcp` (uv, `mcp` SDK) exposing tools
  from T2; added to Hermes MCP config. Gate: MCP client calls `status`, `list_controls`,
  `new_character`, `set_controls`, `capture`, `save` end-to-end; errors surface as MCP errors.
- T4 — headless batch runner (0.5 day): `charmorph_batch.py` that speaks the same API from a
  plain `blender -b` script (no server) for CI-like runs. Gate: the T2 script runs through it.
- T5 — skill + recipes (0.5 day): skill `charmorph-agent` with tool usage, units, pitfalls
  (skin sliders char-dependent, 4K stack Cycles-only), recipe "indian_female_base": Vitruvian +
  preset NorthIndian/SouthIndian + custom body controls + skin tone + hair + save. Gate: recipe
  runs from a fresh scene via MCP only.
- T6 — `capture` polish (0.5 day): standard 4-view + head close-up, saved to
  `~/.hermes/cache/scratch/charmorph/<char>/`, so agents can visually verify. Gate: 5 PNGs.
- T7 — tests (ongoing): pytest for API pure functions + integration script for headless; a
  tiny MCP client test; all in `CharMorph/tests/agent/` (new dir) so it travels with the fork.
- T8 — phase 2 planning (after T3–T5): `measure` vs Indian anthropometry targets, GNM body
  fit into CharMorph controls, fit audit reports.

## 6. Risks / pitfalls to design around

- `bpy.ops` in background needs a context override; many CharMorph ops use `wm.charmorph_ui`
  (works headless: tested `charmorph.import_char`). Keep API functions free of `bpy.ops` where
  a plain call exists; wrap ops in `temp_override` where needed.
- Global state: CharMorph `manager` singleton is per-session; calls must not assume a char is
  active (error clearly, `status` tells).
- Material slider names differ per character (Reom 5 outputs vs Vitruvian full set + Skin LUT).
  `set_skin` must validate against what the active char exposes.
- 4K UDIM skin stack renders correctly only in Cycles (documented in the archived skill).
- Expression import is ~24 s and makes 911 shape keys (~memory!) — make `new_character`
  options explicit; default for agents: morphs=False, expressions=False (fast 1-2 s), turn on
  when FACS needed.
- Undo in background: no; don't push undo when `bpy.app.background`.
- Sockets: bind 127.0.0.1; token; single client; timeouts; never block main thread (queue).

## 7. Next action

Start T1 (catalog dump) the moment the owner says go; it needs no design decisions and yields
the data for T2/T3.
