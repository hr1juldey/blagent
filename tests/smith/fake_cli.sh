#!/bin/sh
# F1: a stand-in for a coding agent CLI (claude -p --output-format json and the like): the card arrives on
# stdin, the answer leaves as ONE JSON object whose `result` holds the reply. No login, nothing to keep secret.
cat > /dev/null
printf '%s\n' '{"result": "{\"a\": 1}"}'
