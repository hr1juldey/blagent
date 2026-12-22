"""Task 19b: GN node-group verb family tests.

Three tests:
  (a) gn_smoke.eido compiles + runs exit 0 with the 'expect gn_groups 3'
      gate PASS and its subject string showing the real measured census
      (3 distinct kinds, not a forced value).
  (b) The version table in registry.py is the ONLY place a socket
      spelling lives: a grep of the committed narration + catalog finds
      the spelling ONLY in registry.py's GN_SOCKET_SPLICINGS table
      (the spine/fringe doctrine made checkable).
  (c) A deliberately wrong kind (kind=auto_smth, a typo) is rejected at
      COMPILE time with a clear fix hint (the catalog's kind enum is
      closed; a typo is a compile error, not a silent runtime miss).
"""
from __future__ import annotations

from pathlib import Path

from blagent.contract.gates import GateOutcome
from blagent.run import _fake_store, _run_one

REPO = Path(__file__).resolve().parents[1]
GN_SMOKE = REPO / "src" / "blagent" / "eido" / "machines" / "gn_smoke.eido"


def _find_gate(res: dict, gate_substr: str) -> dict | None:
    for g in res.get("gates") or []:
        if gate_substr in (g.get("gate") or ""):
            return g
    return None


def test_gn_smoke_runs_pass_gate_with_real_census():
    """(a) gn_smoke.eido compiles + runs exit 0; the 'expect gn_groups 3'
    gate is PASS with value 0.0 and the subject string shows the REAL
    measured census: 3 distinct kinds (auto_smooth, store_attributes,
    smooth_by_angle).  A forced count would NOT appear in the subject
    string — the gate PASS proves the handler actually wrote the
    gn_kind fact to the journal."""
    res = _run_one(GN_SMOKE, _fake_store())
    assert "refusal" not in res, res.get("refusal")
    assert res["exit_code"] == 0, res.get("exit_code")
    g = _find_gate(res, "eido.check.0")
    assert g is not None, res.get("gates")
    assert g["outcome"] == GateOutcome.PASS, g
    assert g["value"] == 0.0, g
    # the subject string carries the real measured census — 3 distinct
    # kinds, not a forced value
    subject = g.get("worst_subject") or ""
    assert "gn_groups" in subject, f"subject string missing 'gn_groups': {subject!r}"
    assert "n=3" in subject, f"subject string shows wrong count: {subject!r}"
    # all three bound kinds appear in the census (the real measured values)
    assert "auto_smooth" in subject, f"census missing auto_smooth: {subject!r}"
    assert "store_attributes" in subject, f"census missing store_attributes: {subject!r}"
    assert "smooth_by_angle" in subject, f"census missing smooth_by_angle: {subject!r}"


def test_version_table_is_only_socket_spelling_home():
    """(b) The spine/fringe doctrine made checkable: the socket spellings
    (e.g. 'Angle:Angle', 'ShadeSmooth:Bool') appear ONLY in registry.py's
    GN_SOCKET_SPLICINGS table.  The committed narration (gn_smoke.eido)
    and the catalog (catalog.py) never carry a socket spelling — they
    name KINDS, not spellings.  A Blender 6 rename breaks the table, not
    the narration."""
    import re

    # The socket spellings that live in the version table (the fringe):
    # auto_smooth's in-sockets are "Angle:Angle", "ShadeSmooth:Bool", "Geometry:Geometry"
    spelling_patterns = [
        r"Angle:Angle",
        r"ShadeSmooth:Bool",
        r"Geometry:Geometry",
        r"Attribute:Value",
    ]

    # The narration (gn_smoke.eido) must NOT carry any of these spellings
    narration = GN_SMOKE.read_text()
    for pat in spelling_patterns:
        assert not re.search(pat, narration), (
            f"narration carries socket spelling {pat!r} — the spine/fringe "
            f"doctrine is violated: spellings belong in registry.py only"
        )

    # The catalog (catalog.py) must NOT carry any of these spellings either
    catalog = (REPO / "src" / "blagent" / "contract" / "catalog.py").read_text()
    for pat in spelling_patterns:
        assert not re.search(pat, catalog), (
            f"catalog carries socket spelling {pat!r} — the spine/fringe "
            f"doctrine is violated: spellings belong in registry.py only"
        )

    # registry.py MUST carry them (the table is the only home)
    registry = (REPO / "src" / "blagent" / "eido" / "registry.py").read_text()
    for pat in spelling_patterns:
        assert re.search(pat, registry), (
            f"registry.py missing socket spelling {pat!r} — the version "
            f"table is incomplete"
        )


def test_wrong_kind_rejected_at_compile_time():
    """(c) A deliberately wrong kind (kind=auto_smth, a typo) is rejected
    at COMPILE time with a clear fix hint.  The catalog's kind enum is
    closed: a typo produces a RefusalError with a did-you-mean hint
    naming the nearest valid kind, NOT a silent runtime miss."""
    from blagent.contract.catalog import P0_CATALOG
    from blagent.contract.common import Refusal, RefusalError
    from blagent.ops import validate_args

    spec = P0_CATALOG.get("eido.gn_group")
    assert spec is not None, "eido.gn_group not in catalog"

    # A typo'd kind is not in the closed enum -> RefusalError at validation
    try:
        validate_args(spec, {"name": "Box", "kind": "auto_smth",
                             "in": "Angle", "out": "Geometry"})
        raise AssertionError("validate_args did not reject kind=auto_smth")
    except RefusalError as e:
        refusal: Refusal = e.refusal
        # the fix hint must name the nearest valid kind (did-you-mean)
        fix = refusal.fix or ""
        assert "auto_smooth" in fix, (
            f"fix hint does not name the nearest valid kind 'auto_smooth': {fix!r}"
        )
        # the path must point at the offending arg
        assert "kind" in (refusal.path or ""), f"path does not point at 'kind': {refusal.path!r}"
        # the code is INVALID (the enum is closed; a typo is not a valid value)
        from blagent.contract.common import ExitCode
        assert refusal.code == ExitCode.INVALID, (
            f"refusal code should be INVALID, got {refusal.code}"
        )
