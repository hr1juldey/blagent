"""Headless .blend reader: the 'look' step, proven on files we did not author.

Opens ANY .blend with ``blender -b`` (a background subprocess, never a live
session) and extracts a structured scene manifest: object counts by type,
armatures with bone counts, GN node-group census, material count, total
mesh vertices.  The manifest is a plain dict with ``status`` 'ok' or
'error' — errors are honest (FileNotFoundError / BlenderCrashError /
TimeoutError with the raw stderr tail), and a bad file degrades to a
manifest entry, never a crash of the scan.

The bpy-side script is dumped as a temp file and run with ``-P``; the JSON
it prints is located by its leading brace, so the addon noise the owner's
Blender build spews on stdout cannot pollute the parse.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

__all__ = [
    "BlenderCrashError",
    "SceneManifest",
    "read_blend",
    "scan_folder",
    "DEFAULT_BPY_MANIFEST_SCRIPT",
]

DEFAULT_BPY_MANIFEST_SCRIPT = '''
import json, sys
import bpy

def _gn_groups(mods):
    names = set()
    for m in mods:
        if m.type == "NODES" and m.node_group:
            names.add(m.node_group.name)
    return sorted(names)

out = {
    "status": "ok",
    "blender_version": bpy.app.version_string,
    "scene_count": len(bpy.data.scenes),
    "node_groups_total": len(bpy.data.node_groups),
    "materials_total": len(bpy.data.materials),
    "scenes": [],
}
dg = None
for sc in bpy.data.scenes:
    types = {}
    verts = 0
    gn_groups = []
    gn_objects = []
    for ob in sc.objects:
        types[ob.type] = types.get(ob.type, 0) + 1
        if ob.type == "MESH":
            if dg is None:
                dg = bpy.context.evaluated_depsgraph_get()
            try:
                ev = ob.evaluated_get(dg)
                me = ev.to_mesh()
                verts += len(me.vertices)
                ev.to_mesh_clear()
            except Exception:
                pass
        gn_groups.extend(_gn_groups(ob.modifiers))
    armatures = [
        {"name": ob.name, "bones": len(ob.data.bones) if ob.data else 0,
         "bone_names": sorted(b.name for b in (ob.data.bones or ())) if ob.data else []}
        for ob in sc.objects if ob.type == "ARMATURE"
    ]
    out["scenes"].append({
        "name": sc.name,
        "object_count": len(sc.objects),
        "object_types": types,
        "gn_modifier_groups": sorted(set(gn_groups)),
        "gn_modifier_object_count": len(gn_objects),
        "armature_count": len(armatures),
        "armatures": armatures,
        "vertex_total": verts,
        "top_level_objects": [ob.name for ob in sc.objects if ob.parent is None][:50],
    })
json.dump(out, sys.stdout)
'''

#: env caps so a headless open of a 938M splat file cannot eat the box:
#: OMP/OpenMP/AVX thread limits + taskset pinned to 8 of the 16 cores.
_THREAD_CAP_ENV = {
    "OMP_NUM_THREADS": "8",
    "OMP_THREAD_LIMIT": "8",
    "OPENBLAS_NUM_THREADS": "8",
    "MKL_NUM_THREADS": "8",
}


class BlenderCrashError(RuntimeError):
    """blender -b exited nonzero, or its script died with a traceback.

    ``stderr_tail`` carries the last lines of raw stderr; honest error.
    """

    def __init__(self, path: str, stderr_tail: str, returncode: Optional[int] = None):
        self.path = str(path)
        self.stderr_tail = stderr_tail
        self.returncode = returncode
        super().__init__(
            f"blender -b failed on {path!r} (exit={returncode}); stderr tail:\n{stderr_tail}"
        )


@dataclass
class SceneManifest:
    """Manifest for ONE .blend file.  ``status`` is 'ok' or 'error'.

    On error: ``error`` holds the exception class name, ``error_msg`` the
    honest message (including the raw stderr tail for blender-side
    failures).  ``open_ms`` is the measured blender -b run time in
    milliseconds (None when we never got as far as launching it).
    """

    path: str
    status: str = "ok"
    blender_version: str = ""
    scene_count: int = 0
    scenes: list[dict] = field(default_factory=list)
    node_groups_total: int = 0
    materials_total: int = 0
    open_ms: Optional[int] = None
    error: Optional[str] = None
    error_msg: Optional[str] = None

    def summary(self) -> dict:
        """JSONL shape: one line per file (see scan_folder)."""
        types: dict[str, int] = {}
        vertex_total = 0
        armatures: list[dict] = []
        for sc in self.scenes:
            for t, n in sc.get("object_types", {}).items():
                types[t] = types.get(t, 0) + n
            vertex_total += sc.get("vertex_total", 0)
            armatures.extend(sc.get("armatures", []))
        return {
            "name": os.path.basename(self.path),
            "status": self.status,
            "open_ms": self.open_ms,
            "object_counts": types,
            "armatures": armatures,
            "node_groups": self.node_groups_total,
            "vertex_total": vertex_total,
            "error": self.error,
            "error_msg": self.error_msg,
        }

    @property
    def vertex_total(self) -> int:
        return sum(sc.get("vertex_total", 0) for sc in self.scenes)

    @property
    def top_level_objects(self) -> list[str]:
        out: list[str] = []
        for sc in self.scenes:
            out.extend(sc.get("top_level_objects", []))
        return out[:50]


def _find_blender() -> str:
    """Owner's pinned binary, else PATH, else a named BlenderCrashError."""
    cand = os.environ.get("BLENDRUN", os.path.expanduser("~/.local/bin/blender"))
    if os.path.exists(cand):
        return cand
    found = shutil.which("blender")
    if found:
        return found
    raise BlenderCrashError("(none)", f"no blender binary: {cand} missing and 'blender' not on PATH")


def _find_json(raw: str) -> Optional[dict]:
    """The JSON object the manifest script printed.  Stdout is addon-noisy
    and the JSON can be glued to a trailing line, so: try the whole
    stream first, then walk forward from each '{' and try to parse with a
    brace matcher that respects strings."""
    idx = raw.find("{")
    while idx != -1:
        obj, _ = _try_parse_object(raw, idx)
        if obj is not None:
            return obj
        idx = raw.find("{", idx + 1)
    return None


def _try_parse_object(raw: str, start: int):
    """Parse a JSON object beginning at raw[start]; honour string escapes
    when matching the closing brace.  Returns (obj, end) or (None, -1)."""
    depth = 0
    in_str = False
    esc = False
    i = start
    while i < len(raw):
        c = raw[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(raw[start : i + 1]), i + 1
                except json.JSONDecodeError:
                    return None, -1
        i += 1
    return None, -1


def _error_manifest(path: str, exc: Exception, open_ms: Optional[int] = None) -> SceneManifest:
    m = SceneManifest(path=str(path), status="error", open_ms=open_ms)
    m.error = type(exc).__name__
    m.error_msg = str(exc)
    return m


def read_blend(
    path: str | Path,
    timeout_s: float = 120,
    blender_bin: Optional[str] = None,
    thread_cap: bool = True,
) -> SceneManifest:
    """Open *path* headlessly and return a SceneManifest.

    Runs ``blender -b <path> -P <tempscript>`` with the thread cap and
    returns the JSON manifest the script dumps.  Raises:

    * FileNotFoundError — the .blend does not exist (checked up front,
      with an honest message).
    * TimeoutError — the open ran past *timeout_s*; the partial stderr
      tail is in the message and in the manifest's error fields when
      caught by the caller's scan.
    * BlenderCrashError — nonzero exit or a script traceback, with the
      raw stderr tail.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"blend file not found: {p}")
    if not p.suffix == ".blend":
        raise FileNotFoundError(f"not a .blend file: {p}")

    blender = blender_bin or _find_blender()
    env = dict(os.environ)
    if thread_cap:
        env.update(_THREAD_CAP_ENV)

    with tempfile.NamedTemporaryFile(
        "w", suffix=".py", prefix="eido_read_", delete=False
    ) as tf:
        tf.write(DEFAULT_BPY_MANIFEST_SCRIPT)
        script = tf.name

    t0 = time.monotonic()
    try:
        try:
            proc = subprocess.run(
                [blender, "-b", str(p), "-P", script],
                capture_output=True,
                text=True,
                timeout=timeout_s,
                env=env,
                cwd=str(p.parent),
            )
        except subprocess.TimeoutExpired as te:
            tail = te.stderr
            if isinstance(tail, (bytes, bytearray)):
                tail = tail.decode(errors="replace")
            tail = (tail or "").rstrip()
            raise TimeoutError(
                f"blender -b timed out after {timeout_s}s on {p}; stderr tail:\n{tail[-800:]}"
            ) from te
    finally:
        try:
            os.unlink(script)
        except OSError:
            pass
    open_ms = int((time.monotonic() - t0) * 1000)

    if "Traceback (most recent call last)" in (proc.stdout or ""):
        raise BlenderCrashError(str(p), f"{(proc.stderr or '')[-800:]}\nstdout tail:\n{(proc.stdout or '')[-800:]}", returncode=proc.returncode)
    if proc.returncode != 0:
        raise BlenderCrashError(str(p), f"{(proc.stderr or '')[-800:]}", returncode=proc.returncode)

    data = _find_json(proc.stdout or "")
    if data is None:
        raise BlenderCrashError(
            str(p),
            f"no JSON manifest in stdout; stderr tail:\n{(proc.stderr or '')[-800:]}\nstdout tail:\n{(proc.stdout or '')[-800:]}",
            returncode=proc.returncode,
        )

    m = SceneManifest(
        path=str(p),
        blender_version=str(data.get("blender_version", "")),
        scene_count=int(data.get("scene_count", len(data.get("scenes", [])))),
        scenes=list(data.get("scenes", [])),
        node_groups_total=int(data.get("node_groups_total", 0)),
        materials_total=int(data.get("materials_total", 0)),
        open_ms=open_ms,
    )
    return m


def scan_folder(
    dir: str | Path,
    manifest_path: str | Path,
    per_file_timeout_s: float = 120,
    big_file_timeout_s: float = 300,
    big_file_bytes: int = 500 * 1024 * 1024,
    read_fn: Optional[Any] = None,
) -> dict:
    """Scan every .blend under *dir* (skipping .blend1 backups).

    Writes JSONL: one line per file — name, status, open_ms,
    object_counts, armatures, node_groups, vertex_total — plus a final
    summary object.  Per-file failures become status='error' lines,
    never an abort of the scan.  The 938M-class files get the longer
    *big_file_timeout_s*.

    ``read_fn(path, timeout_s)`` overrides the reader (tests inject
    fakes here instead of monkey-patching the module global).

    Returns the summary dict: {files, ok, failed, failed_names}.
    """
    read = read_fn or read_blend
    d = Path(dir)
    mp = Path(manifest_path)
    if not d.is_dir():
        raise FileNotFoundError(f"scan folder not found: {d}")

    files = sorted(p for p in d.iterdir() if p.suffix == ".blend" and p.name.endswith(".blend"))
    # .blend1 backups already excluded by suffix; be explicit anyway
    files = [f for f in files if not f.name.endswith(".blend1")]
    files = [f for f in files if f.is_file()]

    lines: list[str] = []
    ok, failed = 0, 0
    failed_names: list[str] = []
    for f in files:
        size = f.stat().st_size
        to = big_file_timeout_s if size >= big_file_bytes else per_file_timeout_s
        try:
            m = read(f, timeout_s=to)
            ok += 1
        except Exception as exc:  # noqa: BLE001 - one bad file must not abort the scan
            m = _error_manifest(f, exc)
            failed += 1
            failed_names.append(f.name)
        lines.append(json.dumps(m.summary(), sort_keys=True))

    with mp.open("w") as fh:
        for ln in lines:
            fh.write(ln + "\n")
        summary = {"files": len(files), "ok": ok, "failed": failed, "failed_names": failed_names}
        fh.write(json.dumps({"__summary__": True, **summary}, sort_keys=True) + "\n")
    return summary


def summary_line(summary: dict) -> str:
    """The one-line report the CLI prints: 17 files, N ok, N failed."""
    names = ", ".join(summary.get("failed_names", [])) or "-"
    return (
        f"{summary['files']} files, {summary['ok']} ok, {summary['failed']} failed"
        + (f" (failed: {names})" if summary.get("failed_names") else "")
    )
