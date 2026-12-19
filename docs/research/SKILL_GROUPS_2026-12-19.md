# The Blender skill family, compiled into groups and integrated (19 Dec 2026)

Owner's order: research first (GN_MAP_2026-12-19.md), then read the older skills with that context,
then compile them into skill groups and integrate them the way sand3d does its side: a vocabulary
that fits in a prompt, guidelines, task guides read on demand, a guard that names the fix, digests
held by tests. "The same reason you can use sculta properly is the same reason you have to use
this; the same reason Baku is better, make it make this better."

27 Blender skills were read (SKILL.md plus the references of the nodes skill). Status lines are
measured on this machine today unless marked UNVERIFIED.

## The groups

| Group | Skills | What it holds | Status |
|---|---|---|---|
| A Solids and hard surface | sculta-solid-modeling, hard-surface-replication, reference-part-study, image-to-sculpt | watertight solids from a spec (the kernel enforces closure), replication from reference with judge forms, study and rebuild of a reference .blend, one image to a watertight sculpt | proven on the house v3 work; sand3d is the vocabulary to port clean room for this group |
| B Procedural nodes | procedural-blender-nodes (nodekit, 39 library groups, 5 templates, 13 scripts), gn-native-neural-net, blender-garment-modeling | node systems as readable groups with artist controls; a builder (Graph) with typed described inputs, panels, frames as sentences, zones, math shorthands, build once library, JSON dump, lint, reopen validator, definition of done in 11 checks; neural nets inside GN (proven forward, train, timing); garment mask layer by Raycast into Store Named Attribute | library builds 39 groups on 5.3.0 in 0.75 s, 0 problems (measured today); notes written on 5.2.2 |
| C Cloth, hair, physics | blender-xpbd-physics, blender-cloth-fitting, video-to-physics | the 5.2 cloth and hair assets and their parameters, colliders, background stepping, parameter ranges from community testing; fitting a garment on a figure; physics reconstruction from video with benchmarks and an independent verifier | assets and socket ids written for 5.2; 5.3 path and names UNVERIFIED |
| D Scene and look | scene-common-sense, scene-lighting-rig, scene-look-verify, film-scene-contract | the embodied checklist (light, ground, human scale, camera is a person), lighting, look verify loop (bounds first, seal proof, show the result, reflex before eyes), scene anatomy gates | in use daily |
| E Rigging and animation | rig-101..104, rigging-animation-curriculum, blender-retargeting, blender-animation-tdd, walk-reference-pacing, motion-tdd-loop, physics-motion-planning, blender-charmorph | bone to Rigify doctrine, retargeting, gait physics laws, CharMorph skin and rig | in use; the curriculum index is the model for a router |
| F Live control and observation | blender-live (bridge 7700), blender-live-observe, baku-headless-blender (ba), blagent bridge (9841) | a frozen bridge law (port and executor, no domain logic), exact state checks (state_hash, region report, frustum guard, identify by measurement), a warm headless lane with Psychoscript, blagent's kernel bridge | four bridges coexist (7700, 7701 from an Avani add on, 9841, Baku's own); one routing law is missing |
| G Film | the film skills and blagent's film plugin | story, voice, mix, boards, VSE round trip | story plugin committed f17f6a8 |

## What the research showed about the skills

Right, and already the standard: the definition of done (validation-and-review.md) is sand3d's
standard in full: lint, node warnings empty, two builds from nothing diffed, reopen and validate,
reuse on other inputs, sweeps, temporal checks, honest reporting. nodekit's Graph is the right
vocabulary shape: `Graph`, `input`, `output`, `node` (properties before inputs, sockets by name
among enabled), `math`, `vmath`, `mix`, `map_range`, `group`, `zone` (SIMULATION, REPEAT, FOREACH),
`frame`. The analytic versus simulation decision rule and the time plumbing (only the top group
reads Scene Time) are correct and match the manual and the measured 0.13 s per frame.

Wrong or thin, each with its fix:

1. Baking is overstated. geometry-nodes-patterns.md says a simulation bake is needed "always,
   before rendering a simulation on a farm or scrubbing". Owner, 19 Dec: baking is not required;
   a simulation plays in the timeline by stepping frames in order from the start; baking first only
   makes playback smoother and matters for complex simulations; no simulation or no heavy geometry
   under animation means no bake. FIX: rewrite that row and the simulation section.
2. blender-xpbd-physics addresses sockets by identifier (`Socket_2`, `Socket_31`), against
   nodekit's own rule that identifiers are unstable (5.2 changed Compare and Random Value). The
   asset path is the flatpak sandbox's `/app/blender/5.2/...`; this machine runs 5.3.0. FIX:
   look up by display name through `mod.properties.inputs` with nodekit's
   `inspect.modifier_inputs`; measure the 5.3 asset path and names.
3. blender-live's routing table still says "Geometry nodes, modeling, curves: planned" and
   "Cloth/hair physics: planned". Both skills exist. FIX: route them.
4. Baku's measured GN pitfalls (swept and instanced geometry carries no material list; Join
   Geometry merges material lists in reverse link order; Set Material Index per branch is flattened
   by a join; Translate Instances multiplies by instance scale; Curve to Mesh maps profile +Y to
   world -Z; a boolean leaves n gons that smear under smooth shading) live only in the Baku skill.
   They are GN facts measured on 5.3. FIX: merge into the nodes skill's blender-api-notes.md.
5. The vocabulary stops before 5.2's new nouns: closures, bundles, lists, gizmos, imports (CSV,
   OBJ, PLY, STL, TXT, OpenVDB), SDF grid helpers, string fields, the cloth and hair assets. The
   research shows these are how complex tools are now built (3Dan's XPBD tool is bundles and
   closures; CGMatter's OBJ parser is lists; the cathedral's handles are gizmos). FIX: verbs for
   closure, bundle, list, gizmo, import, sdf; the cloth and hair assets as zone builders.
6. The guard is after the fact (lint and check_groups) where sand3d's is at the verb: the next
   verb raises with the program line and the fix. The measured trap is a socket present but
   unavailable under a property (Distribute Points on Faces: Distance Min, Density Max, Density
   Factor under the default method). FIX: `g.node()` raises on a name that matches an unavailable
   socket and says which property enables it; on a type mismatch names the conversion node.
7. Determinism is a graph dump diff, which is right for the graph, but there is no digest of the
   evaluated result and no golden file per Blender version, so a Blender update can change the
   geometry while the dump still matches. FIX: `inspect.digest()` over tree and evaluated mesh
   (the same function proven today: identical in two fresh processes), golden per version, a
   fresh process test with different hash seeds.
8. No prompt sized API. sand3d's model reads 11.7k tokens whole. Here the API is nodekit-guide
   (about 2.6k tokens) and the library index (about 2.8k), the rest are references read on
   demand, which is sand3d's shape; what is missing is the node catalog itself, generated from
   the live Blender (every Geometry and Function node with its sockets, defaults, ranges and
   property enums; about 11k tokens). FIX: generate it, hold it with the golden test.
9. The notes are written against 5.2.2. Measured today: the library holds on 5.3.0. FIX: stamp
   each measured fact with the version it was measured on; the generated catalog answers version
   drift before a model sees it.

## Integration, in sand3d's terms

| sand3d | Here | Action |
|---|---|---|
| 94 verbs, profiles to assemblies | nodekit Graph verbs plus 39 library builders as nouns | add closure, bundle, list, gizmo, import, sdf, cloth and hair zones; keep the catalog of node types generated, not hand written |
| API reference 11.7k tokens, read whole | nodekit-guide plus the generated catalog | one llms.txt for the model; references become task guides of 100 to 700 tokens each where they are longer |
| Guidelines for assemblies | SKILL.md workflow, subject-routing, patterns, animation | add a fault to right list from the research and from Baku; baking corrected |
| Guard at the verb | lint after the build | raise at `g.node()` with the property that enables the socket, the conversion node for a type, the capture needed before reuse |
| Two fresh processes agree | two builds diffed by dump | add the evaluated digest, the fresh process seeds, the golden per version |
| Golden per Blender version | none | `tests/golden/bpy-5.3.json` for the library and templates |
| Corpus of programs with references | 5 templates, 39 groups, storybook-street | add the ten graphs from the research (scatter, cloth zone, building generator, fence, growth repeat, SDF blend, OBJ parser, closure scatter, HouseGN, garment profile wrap) |
| Datasets and explorer on Hugging Face | none | later; the corpus is the thing to publish |

Under one routing law for group F: blagent's bridge (9841) is the kernel the owner watches;
blender-live (7700) is the frozen port and executor law every bridge obeys; Baku is the warm
headless lane for assembly; observe's checks outrank any render or VLM read. Knowledge lives in
the group's skill, never in a bridge.

## Work order (each step ends in a measurement)

1. Patch the skills with fixes 1 to 4 today (no code).
2. `inspect.digest()` plus golden for the 39 groups and 5 templates on 5.3.0; fresh process seeds.
3. The call time guard (fix 6) with a test per measured trap.
4. New verbs in order of what the research showed most used: closure and bundle (tools), list
   (data in), import, sdf, gizmo, cloth and hair zone builders (reading the 5.3 asset names first).
5. The generated catalog from the live Blender, held by the golden test.
6. The llms.txt for the model; references split to task guide size.
7. The ten corpus graphs, each a program plus a digest; HouseGN first because it is the owner's.
