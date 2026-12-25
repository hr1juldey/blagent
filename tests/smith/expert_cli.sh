#!/bin/sh
# F3: a stand-in for a coding agent CLI that answers like the expert. The card arrives on stdin with its STEP line
# (models.CLI writes it); the reply leaves as ONE JSON object whose `result` holds the expert's answer, read from the
# source the blind backend reads (examples/reference_answers.py), so the cli: path proves the same chain end to end.
# Run under `uv run` from the repo root (its python carries blagent). No login, no model, nothing to keep secret.
exec python -c '
import json, sys
from blagent.smith.examples.reference_answers import card_answer
text = sys.stdin.read()
step = next(l[5:] for l in text.splitlines() if l.startswith("STEP "))
print(json.dumps(dict(result=json.dumps(card_answer(step, text)))))
'
