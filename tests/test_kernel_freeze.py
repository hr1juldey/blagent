"""THE KERNEL FREEZE (owner, 21 Dec 2026): a new object is a program, never a kernel edit.

Bob, Sand3D or any Blender clone gets used, not modified, to make a new thing. The same holds here:
the kernel (notation, compiler, make round, cycle, verbs) is hashed in src/blagent/KERNEL_FREEZE.json.
This test fails on any kernel file whose hash is not the ledger's. The only way past it is a ledger
entry {commit, reason, object} plus a new baseline hash, so the kernel's change rate per object is a
number the owner can read. Target: zero entries across the next three objects.
"""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "src" / "blagent" / "KERNEL_FREEZE.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_kernel_files_match_the_ledger():
    ledger = json.loads(LEDGER.read_text())
    assert ledger.get("files"), "the ledger names no kernel files"
    assert isinstance(ledger.get("changes"), list), "the ledger carries its change entries"
    drifted = []
    for rel, expected in ledger["files"].items():
        p = Path(rel)
        if not p.is_absolute():
            p = ROOT / rel
        if not p.exists():
            drifted.append("%s (missing)" % rel)
            continue
        if _sha(p) != expected:
            drifted.append(rel)
    assert not drifted, (
        "KERNEL CHANGED WITHOUT A LEDGER ENTRY: %s. A new object is a program, not a kernel edit. "
        "If the change is unavoidable: add {commit, reason, object} to 'changes' in %s, re-hash the file, "
        "and say why in the report." % (drifted, LEDGER.name)
    )


def test_every_ledger_change_names_commit_reason_and_object():
    ledger = json.loads(LEDGER.read_text())
    for i, ch in enumerate(ledger["changes"]):
        for key in ("commit", "reason", "object"):
            assert ch.get(key), "ledger change %d lacks %r" % (i, key)
