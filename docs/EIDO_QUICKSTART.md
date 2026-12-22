# Eido quickstart

The pipeline, one line each:

```
parse    .eido text -> typed AST (blagent/eido/parse.py, errors with did-you-mean)
compile  AST -> Plan (ops: eido.<verb>, args, gates) (blagent/eido/compile.py)
bridge   Plan -> catalog ops + gate packs for the executor (blagent/eido/bridge.py)
execute  Dispatcher acts on a SceneStore: snapshot, apply, rollback on refusal
gates    declared checks (eido_check) must PASS before the plan commits
journal  one-line verdict + full op record ([passed] name ops=N gates=... exit=0)
```

## The four model-touch loop

Per build, exactly four LLM calls, named and bounded (docs/design/EIDOGRAPH_HARNESS_2026-12-22.md §5):

1. **plan** — the goal becomes an Eido program. One call.
2. **fix** — the verdict table comes back; apply a rule from the skill tree, not a screenshot. One call, bounded to three rounds per class.
3. **look** — one vision call, only after the numeric gates pass, to answer "does this read as the reference."
4. **record** — the fingerprint and the resume paragraph, so the next run is a regression test. One call.

## Run the fixture

```sh
cd ~/Documents/code/blagent
uv run -m blagent.run tests/fixtures/clock.eido
# -> [passed] clock.eido ops=25 eido.check.0=GateOutcome.PASS eido.check.1=GateOutcome.PASS exit=0
uv run -m blagent.run tests/fixtures/clock.eido --json   # full journal
```

## Run the suite

```sh
uv run --no-project env -u VIRTUAL_ENV -u CONDA_PREFIX -u PYTHONPATH \
    .venv/bin/python -m pytest tests/ -q --ignore=tests/test_blender_bridge.py
```
