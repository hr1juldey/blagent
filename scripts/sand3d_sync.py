"""The sand3d we track: `uv run python scripts/sand3d_sync.py` prints the report (exit 1 when our extension would shadow an
upstream verb); `--record` rewrites SAND3D_UPSTREAM and SAND3D_VERBS.txt from the live checkout after an upgrade we adopted.
The logic is src/blagent/scene/sand3d_sync.py (importable, tested on temp files)."""
import sys

from blagent.scene.sand3d_sync import main

sys.exit(main())
