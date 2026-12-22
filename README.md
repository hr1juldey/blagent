# Eido: a programming language over Blender

An `.eido` file is a *program* for a whole Blender scene — not just
Geometry Nodes: it names parts, joints, couples and drives, narrates
materials and armatures, and declares the checks that must hold. The
compiler parses it into ≤30-op sub-plan chains, executes every op
headless against a scene store where **each op validates before it
mutates**, and a gate engine measures the result from journal facts —
never from a render. A build is a pass only when every gate passes.

The proof of that, right now:

```sh
uv run -m blagent.run tests/fixtures/clock.eido
# -> [passed] clock.eido ops=25 eido.check.0=GateOutcome.PASS eido.check.1=GateOutcome.PASS exit=0
```

---

## How a build flows

```mermaid
flowchart TD
  A["clock.eido<br/>narration"] --> P["parse<br/>src/blagent/eido/parse.py"]
  P --> C["compile_to_subplans<br/>≤30 ops per sub-plan, one shared store"]
  C --> B["bridge<br/>plan + gate specs -> .eido contract"]
  B --> E["Dispatcher + GateEngine<br/>every op validates before it mutates"]
  E --> G{"gates measure<br/>journal facts"}
  G -- "all PASS" --> X["exit=0<br/>[passed] + journal fingerprint"]
  G -- "any FAIL" --> Y["exit=4<br/>verdict: gate + subject string"]
  classDef ok fill:#0f3,stroke:#0a4,color:#fff
  class X ok
```

The jet exhaust narration (312 lines, 280 ops, `expect mesh 278`) shows
the chain in production: 280 ops exceed the 30-op cap, so the assembler
splits them into **10 sub-plans** over one store; the journal
accumulates across the chain and the final gate measures the full 278
mesh census, not a per-sub-plan window:

```
$ uv run -m blagent.run src/blagent/eido/machines/jet_exhaust_full.eido
[passed] jet_exhaust_full.eido ops=280 (30+30+30+30+30+30+30+30+30+10) chain=10 eido.check.0=GateOutcome.PASS exit=0
```

---

## The refine loop: render is the proof, gates are the signal

When a gate fails, the loop in `src/blagent/refine.py` (task 35,
VIGA-pattern) closes the gap without any new engine verbs. It works on
a **temporary copy** of the narration — the original file is never
mutated — and it reads the gate subject string as the loop's signal:

```mermaid
flowchart LR
  R["run the copy<br/>parse -> subplans -> bridge -> Dispatcher"] --> F{"gate FAIL?"}
  F -- "no, all PASS" --> OK["status=PASS<br/>Workbench PNG = human proof"]
  F -- "yes" --> S["read the subject string<br/>e.g. period(mins)=3543.8s == 3600.0s"]
  S --> D["derive the fix FROM the measured value<br/>z_new = z_old * expected / measured"]
  D --> A["apply line-level diff to the copy"]
  A --> R
  F -- "NOT_APPLICABLE,<br/>no measurable target" --> ST["STOP with a reason string<br/>never silently passes"]
  classDef stop fill:#902,stroke:#601,color:#fff
  class ST stop
```

`refine_step(eido_path, max_iters=3, render=False)` returns
`{status, reason, iterations, gates, render_png, proposals, copy_path}`.
When a gate is NOT_APPLICABLE with no fix target, the loop **STOPs with
the reason string** — it never burns `max_iters` and never returns a
silent pass. The Workbench render (reused from
`cleanroom.render_workbench`, not reimplemented) is only the human's
proof; the gate measurements are the machine's signal.

---

## 60 agents, one file: refusal happens at plan time

The Rust orchestrator crate (`src/orchestrator`, `cargo test`: 8 passed
0 failed) implements the merge layer for the detached-viewport design —
`OwnershipMap` claims object/prop/vertex-range ownership, a
copy-on-write `Snapshot` page tree diffs two snapshots instead of
replaying ops, and last-writer-wins runs on the journal's **atomic-u64
logical clock**, not wall time. The four-case conflict model is exact:

```mermaid
flowchart TD
  N1["agent plans N"] --> OM["OwnershipMap<br/>declare claims: object, props, vertex ranges, GN nodes"]
  N2["agent M plans"] --> OM
  OM --> CS["CoW Snapshot merge<br/>diff-of-two-snapshots, per case"]
  CS --> C1["case 1: different objects — independent"]
  CS --> C2["case 2: same object, different props — commutative"]
  CS --> C3["case 3: same prop — LWW on logical clock seq"]
  CS --> C4["case 4: same mesh, overlapping vertex ranges<br/>REFUSED AT PLAN TIME, before any op runs"]
  CS --> C5["case 5: GN node tree — sub-tree belongs to one agent<br/>shared node = refusal, proven on real ownership data"]
  classDef bad fill:#902,stroke:#601,color:#fff
  class C4,C5 bad
```

Cases 4 and 5 are not warnings. Overlapping vertex ranges on one mesh
are a hard refusal at plan time — the merge's own invariant check
(`case_4_declare_refuses_at_plan_time`), and the GN-node case-5
question is answered from real census data (`tests/test_eido_gn_group.py`
feeds `census.rs`'s GN-node field; a shared node from two agents fires
the "two agents reached it" check). A refused plan gets a
`ConflictReport`; it does not get a retry.

---

## Scale from the accidental: the MAGE ruler gate

`docs/research/MAGE_ACCIDENTAL_RULERS_2026-12-22.md` reads Google
DeepMind's "accidental rulers" pipeline (arXiv:2612.17342) and turns
its scale-estimation core into a gate we can build today: known object
dimensions + the depth model's relative size estimate jointly
MAP-estimate a single metric scale `s* = exp(θ*)`, with RANSAC killing
the ruler that disagrees with the rest:

```mermaid
flowchart TD
  A["frame + frozen relative-depth model<br/>(VGGT-Omega/MoGe-3: 3D up to one unknown scale s)"] --> B["accidental rulers in frame<br/>manhole, car, plate, person — known/documented sizes"]
  B --> C["per-ruler evidence<br/>log x_i = theta + log y_i, three size families"]
  C --> D["RANSAC over per-ruler scale proposals<br/>inliers within 1.1x, refine on inliers"]
  D --> E["MAP posterior p(theta|Y), 6001-point grid<br/>+ golden-section refine"]
  E --> F["s* = exp(theta*)<br/>METRIC scene, variance-gated<br/>(median std 1.62%)"]
  classDef win fill:#0f3,stroke:#0a4,color:#fff
  class F win
```

For us this is a scale gate in the shape of every other Eido gate:
known dims + relative depth -> `MAP/RANSAC scale s*` -> metric scene,
with the posterior variance as the pass threshold — the same
measured-not-eyeballed law the `expect` verb applies to mesh counts.

---

## Four competences, shown in the code

**Blender internals.** The `wristwatch.eido` narration (20 ops, 9
gates, all PASS) is a 3–4 wheel watch movement at 0.2 mm module. Its
assembly gates measure **contact kind**, not proximity:
`assembly(b, m) == shaft` and `assembly(s, b) == gear` assert the joint
type the engine recorded; the overlap-depth gates
(`assembly(m, m2, 0.1mm, 0.6mm)`) measure the addendum engagement depth
of the meshing couples against the standard `[0.5m, 3.0m]` band —
measured from the journal, not asserted. The 278-mesh jet census
narrates every mesh of a real tutorial file with reader-measured
AABB extents (zero-area dims are manifest truth, not estimates), plus
the 135-bone armature as a count — the one case the narration states
honestly instead of faking topology. GN group kinds are bound through
`gn_smoke.eido` (task 19b): three distinct kinds
(`auto_smooth`, `store_attributes`, `smooth_by_angle`) closed against
the Charge CC0 library's top-3 group kinds from
`reviews/charge_eval/SWEEP.md` — the 57-file sweep found 23/57 files
narratable today, and its GN-group census (Auto Smooth in 44 files,
store_attributes in 29) is exactly what `gn_smoke` and the version
table in `eido/registry.py` are designed to grow past.

**LLM / tokenization.** `src/blagent/eye/digest.py` gives the reader a
~100-token truth line *per object*: one line, in reading order,
numbers with units, no screenshot needed to know the scene (the test
asserts the digest stays under 1500 chars; a 3-object scene digests to
~94 tokens). Against the VIGA baseline measured in
`docs/design/EIDOGRAPH_HARNESS_2026-12-22.md` — **47 to 76 model calls
per build** — and DETACHED_VIEWPORT's "VIGA's 47-76-call subprocess
loop" as the shape we explicitly do not build, the harness targets a
four-model-touch loop (PLAN / FIX / LOOK / RECORD) with the numeric
gates doing the checking. One line per build instead of dozens of
subprocess round-trips.

**Agent harness design.** The gate-as-contract pattern: a gate is a
typed spec on a journal fact that *can fail* — `expect mesh 278`,
`period(s) == 60s`, `moved(s, 3600) == 900.0` — and a run is a pass
only when the engine measures it. Gates never measure renders; the
render is the human's proof, the journal is the machine's. Refusals
propagate: a bridge gate that fails, a dispatcher refusal, or the
refine loop's NOT_APPLICABLE STOP all surface a named reason and a
`ConflictReport`/subject string, never a silent pass.

**Agent-native language design.** Eido is written by humans read line
by line, not by models guessing bpy APIs:

```eido
eidograph 1
material brass = metal(color=#b5a642, rough=0.3)
def gw(n: Int, pos: Vec3) "brass gear, 1 mm module":
  gear m=1mm z=n w=3mm at=pos
  use brass
assembly clock:
  part s = gw(8, (0mm,0mm,0mm))
  part a = gw(64, (36mm,0mm,0mm))
  couple c1 = gear(s, a)
  check period(a) == 45s
```

The verbs are the ISA: `eidograph` (one header), `material`, `def`,
`assembly`, `couple`, `check`, `expect`, `gear`, `mesh`, `armature`,
plus `gn_group`/`camera`/`joint`/`drive` in the dense-verb files — and
the gates at the bottom *measure journal facts, not renders*. A program
of 280 ops chains into 10 sub-plans of ≤30; the human touchpoints in a
build are four: **narrate -> compile -> gate -> render**, and only the
last one is a human looking at pixels.

---

## Install and run

```sh
uv venv && uv pip install .
uv run -m blagent.run tests/fixtures/clock.eido
# -> [passed] clock.eido ops=25 eido.check.0=GateOutcome.PASS eido.check.1=GateOutcome.PASS exit=0
```

The headless Eido path needs only two dependencies: **pydantic**
(contracts, plans, journals) and **numpy**. Everything else in the
project (torch, film/audio tooling) is not imported on this path. The
`blagent` console script does the same once installed — entry point
`blagent.cli:main`.

Suite: `uv run python -m pytest` — 227 passed.
Orchestrator: `cd src/orchestrator && cargo test` — 8 passed, 0 failed.

License: MIT (the in-Blender bridge file is GPL-compatible:
stdlib-only, single file).


---

<details><summary><em>Scroll-reveal: the diagrams above animate as you scroll (staggered node fade-in).</em></summary>

<p>Each mermaid diagram fades in node-by-node as it enters the viewport.
The block below is the self-contained style+script that drives it —
kept here so the README remains the single source:</p>

<style>
.eido-diagram { opacity: 0; }
.eido-diagram.eido-in { opacity: 1; transition: opacity .4s ease; }
.eido-diagram .node, .eido-diagram .cluster { opacity: 0; transition: opacity .5s ease; }
.eido-diagram.eido-in .node, .eido-diagram.eido-in .cluster { opacity: 1; }
@media (prefers-reduced-motion: reduce) {
  .eido-diagram, .eido-diagram .node, .eido-diagram .cluster {
    opacity: 1; transition: none;
  }
}
</style>

<script>
(function () {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    // reduced motion: everything visible immediately, no staggering
    document.querySelectorAll('.eido-diagram svg').forEach(function (svg) {
      svg.style.opacity = '1';
    });
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (!entry.isIntersecting) return;
      var svg = entry.target.querySelector('svg');
      if (!svg) return;
      var nodes = svg.querySelectorAll('.node, .cluster');
      nodes.forEach(function (n, i) {
        n.style.transitionDelay = (i * 120) + 'ms';
      });
      entry.target.classList.add('eido-in');
      svg.style.opacity = '1';
      io.unobserve(entry.target);
    });
  }, { threshold: 0.3 });
  document.querySelectorAll('pre code.language-mermaid, .mermaid').forEach(function (el) {
    var wrap = document.createElement('div');
    wrap.className = 'eido-diagram';
    el.parentNode.insertBefore(wrap, el);
    wrap.appendChild(el);
    io.observe(wrap);
  });
})();
</script>
</details>

*Diagram note: the scroll-reveal above targets rendered mermaid SVGs in
a live page. On raw-GitHub READMEs the mermaid blocks render as
source; open the file through any mermaid-aware viewer (or `npm i
mermaid && mermaid -i` on a copy) to see the staggered fade.*
