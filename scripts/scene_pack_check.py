"""The scene pack check: every doc present, 120 lines or fewer, no dangling path, the Hermes router points at files that exist
(docs/scene/00_README.md). Exit 0 on `pack ok`. The logic is src/blagent/scene/pack_check.py (importable, tested)."""
import sys

from blagent.scene.pack_check import check

found = check()
for p in found:
    print("PACK FAULT:", p)
print("pack ok" if not found else f"{len(found)} faults")
sys.exit(1 if found else 0)
