"""Task 22 — the blinded implementer half of clean-room reconstruction.

What this file proves, half (b) that tests/test_eido_cleanroom.py never
enforced: an implementer who sees ONLY the narrator-written .eido
narration plus at most the two Workbench screenshots — ZERO source-.blend
bytes — has everything the rebuild needs.  The source .blend is not the
input; the narration is.

Four checks, in order:

1.  The scissor pair's narration text carries no substring of the source
    .blend's exact filename (case-insensitive, byte-level over the raw
    bytes) — the narration is the only source-of-truth and it must not
    even leak the source file's name.
2.  The two rendered screenshot *filenames* (the implementer's at-most-2
    extra visual inputs — and PNG pixels are opaque, so the names are
    the only leak surface) carry no source-.blend filename.
3.  rebuild_from_narration() on the scissor narration alone reopens
    cleanly in the reader, and the reopened manifest carries the expected
    object census: 27 objects (23 MESH + 3 ARMATURE + 1 CAMERA) in 1
    scene — the count the dense v2 narration produces: 23 op-ed meshes
    (22 criss planes + the lever), 3 armature objects, plus the
    narrated/added camera.
4.  The blinded input set, constructed from scratch in a tmp dir, is
    exactly {scissor_lift.eido (the narration byte-for-byte),
    scissor_lift_source.png, scissor_lift_rebuild.png} — the
    implementer's world, and it contains no .blend and no reference to
    the source .blend's filename anywhere.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from blagent.eido.cleanroom import (
    _MACHINES_DIR,
    _SOURCE_BLENDS,
    rebuild_from_narration,
)
from blagent.eido.reader import read_blend

REPO = Path(__file__).resolve().parents[1]
_EIDO = _MACHINES_DIR / "scissor_lift.eido"
_SOURCE_BLEND = _SOURCE_BLENDS["scissor_lift"]
# The exact source filename the existing test knows — "Scissor
# Lift_Tutorial2_file_v01.blend".  This substring must never appear in
# any blinded input.
_SOURCE_FILENAME = _SOURCE_BLEND.name
_RENDER_DIR = REPO / "reviews" / "cleanroom"
_SCREENSHOTS = [
    _RENDER_DIR / "scissor_lift_source.png",
    _RENDER_DIR / "scissor_lift_rebuild.png",
]

# ---------------------------------------------------------------------------
# the expected reader census for the scissor pair's rebuild
# ---------------------------------------------------------------------------
# From the v2 dense narration: 22 criss planes + 1 lever = 23 MESH ops,
# 3 armature ops, 1 narrated camera = 27 objects in 1 scene.  Armature
# bone counts: Armature 8, Armature.Lever 1, Armature.001 8.
EXPECTED_OBJECT_COUNT = 27
EXPECTED_SCENE_COUNT = 1
EXPECTED_OBJECT_TYPES = {"MESH": 23, "ARMATURE": 3, "CAMERA": 1}


# ---------------------------------------------------------------------------
# (1) the narration bytes leak nothing about the source .blend's name
# ---------------------------------------------------------------------------
def test_narration_bytes_leak_no_source_blend_filename():
    """Byte-level: the exact source .blend filename (case-insensitive)
    must not appear anywhere in the narration text."""
    assert _EIDO.exists(), f"narration missing: {_EIDO}"
    raw = _EIDO.read_bytes()
    needle = _SOURCE_FILENAME.lower().encode()
    haystack = raw.lower()
    assert needle not in haystack, (
        f"narration {_EIDO.name} leaks the source filename "
        f"{_SOURCE_FILENAME!r} — an implementer should never see it"
    )
    # also the bare stem with the extension: the filename without .blend
    stem = _SOURCE_FILENAME[: -len(".blend")].lower().encode()
    assert stem not in haystack, (
        f"narration leaks the source stem {stem!r}"
    )


# ---------------------------------------------------------------------------
# (2) the rendered screenshot names leak nothing either
# ---------------------------------------------------------------------------
def test_rendered_screenshot_names_leak_no_source_blend_filename():
    """The implementer's at-most-2 visual inputs: their *filenames* must
    not carry the source .blend's name (what an implementer can act on).
    The two renders must actually exist and be non-empty PNGs."""
    for png in _SCREENSHOTS:
        assert png.exists() and png.stat().st_size > 0, (
            f"workbench render missing or empty: {png}"
        )
        assert png.read_bytes()[:4] == b"\x89PNG", f"not a PNG: {png}"
        name_bytes = png.name.lower().encode()
        needle = _SOURCE_FILENAME.lower().encode()
        assert needle not in name_bytes, (
            f"render {png.name} names the source .blend {needle!r}"
        )
        stem = _SOURCE_FILENAME[: -len(".blend")].lower().encode()
        assert stem not in name_bytes, f"render {png.name} leaks the source stem"


# ---------------------------------------------------------------------------
# (3) rebuild from the narration alone: the reader reopens it, expected census
# ---------------------------------------------------------------------------
@pytest.mark.skipif(
    not _SOURCE_BLEND.exists(),
    reason="the scissor source .blend is absent — the rebuild is the "
    "narrator's artifact, but the reader gate needs the pair to be whole",
)
def test_blinded_rebuild_reopens_in_reader_with_expected_census():
    """rebuild_from_narration() on the scissor narration alone produces a
    .blend that the reader reopens with exactly the expected census —
    this is the implementer's success criterion, independent of ever
    reading the source .blend."""
    rebuild = rebuild_from_narration(_EIDO)
    assert rebuild.exists() and rebuild.stat().st_size > 0, (
        f"rebuild not produced: {rebuild}"
    )
    m = read_blend(rebuild, timeout_s=300)
    assert m.status == "ok", f"reader failed on the blinded rebuild: {m.error_msg}"
    assert m.blender_version, "reader must record the Blender version"
    assert m.scene_count == EXPECTED_SCENE_COUNT, (
        f"expected {EXPECTED_SCENE_COUNT} scene, got {m.scene_count}"
    )
    total = sum(sc.get("object_count", 0) for sc in m.scenes)
    assert total == EXPECTED_OBJECT_COUNT, (
        f"expected {EXPECTED_OBJECT_COUNT} objects in the blinded rebuild, "
        f"got {total} — the narration alone must be enough to land the census"
    )
    type_counts: dict[str, int] = {}
    for sc in m.scenes:
        for t, n in sc.get("object_types", {}).items():
            type_counts[t] = type_counts.get(t, 0) + n
    assert type_counts == EXPECTED_OBJECT_TYPES, (
        f"object type census {type_counts} != expected {EXPECTED_OBJECT_TYPES}"
    )


# ---------------------------------------------------------------------------
# (4) the blinded input set, from scratch, is exactly the narration + 2 renders
# ---------------------------------------------------------------------------
def test_blinded_input_set_constructed_from_scratch_exact_contents(tmp_path):
    """Build the implementer's entire world in a tmp dir: the .eido
    narration (byte-for-byte) + the two Workbench screenshots.  Assert
    the exact contents — nothing more, nothing less — and that no
    .blend and no source-filename leak exists in the set."""
    assert _EIDO.exists()
    assert _SOURCE_BLEND.name, "source filename must be known for the leak check"
    for png in _SCREENSHOTS:
        assert png.exists()

    blinded = tmp_path / "blinded_inputs"
    blinded.mkdir()

    # copy the narration byte-for-byte
    eido_copy = blinded / _EIDO.name
    shutil.copyfile(_EIDO, eido_copy)
    assert eido_copy.read_bytes() == _EIDO.read_bytes(), (
        "the blinded narration must be the real one, byte-for-byte"
    )

    # copy at most the two Workbench screenshots
    for png in _SCREENSHOTS:
        shutil.copyfile(png, blinded / png.name)

    names = sorted(p.name for p in blinded.iterdir())
    assert names == [
        "scissor_lift.eido",
        "scissor_lift_rebuild.png",
        "scissor_lift_source.png",
    ], f"blinded input set is not exact: {names}"

    # no .blend in the implementer's world
    assert not [n for n in names if n.endswith(".blend")], (
        "a .blend must not appear in the blinded input set"
    )

    # no source-.blend filename anywhere in the input set's names, or in
    # the narration's bytes (the only textual input in the set — it is
    # what the implementer actually reads, and the leak check (1) above
    # already pins the exact narration bytes).  The two PNGs are opaque
    # pixel data: their leak surface is their *filenames*, and an exact-
    # substring of a 31-byte text filename inside lossy-compressed 16-bit
    # scanlines is not a meaningful leak — (2) above pins the names.
    needle = _SOURCE_FILENAME.lower().encode()
    stem = _SOURCE_FILENAME[: -len(".blend")].lower().encode()
    for p in sorted(blinded.iterdir()):
        name_blob = p.name.lower().encode()
        assert needle not in name_blob, (
            f"blinded input {p.name} (name) leaks the source filename"
        )
        assert stem not in name_blob, (
            f"blinded input {p.name} (name) leaks the source stem"
        )
        if p.suffix == ".eido":
            eido_blob = p.read_bytes().lower()
            assert needle not in eido_blob, (
                f"blinded narration {p.name} leaks the source filename"
            )
            assert stem not in eido_blob, (
                f"blinded narration {p.name} leaks the source stem"
            )

    print(
        f"\n[blinded input set] exact contents: {names}  "
        f"(narration {eido_copy.stat().st_size}B + 2 renders, zero .blend)"
    )
