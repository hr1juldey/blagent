# Eido

**A programming language over Blender.** An `.eido` file is a program: it
names parts, joints, couples and drives, and declares the checks that must
hold. Eido parses it, compiles it to a Plan, and executes it headless
against a scene store — every op validates before it mutates, and a proof
gate must pass before the run is a pass.

```sh
uv run -m blagent.run tests/fixtures/clock.eido
# -> [passed] clock.eido ops=25 eido.check.0=GateOutcome.PASS eido.check.1=GateOutcome.PASS exit=0
```

(The `blagent` console script does the same once installed via
`uv pip install .` — same command, entry point `blagent.cli:main`.)

## Install

```sh
uv venv && uv pip install .
```

The headless Eido path only needs two of the project's dependencies:
**pydantic** (contracts, plans, journals) and **numpy**. Everything else in
the project (torch, film/audio tooling) is not imported on this path.

## Example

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

That is the whole shape: material, one gear definition, one assembly with
two gears, one gear couple, one proof gate. `uv run -m blagent.run file.eido`
prints `[passed] ...` when every gate passes.

License: MIT (the in-Blender bridge file is GPL-compatible: stdlib-only,
single file).
