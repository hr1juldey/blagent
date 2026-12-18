"""Worker tier — Layer 1 reflexes on the Cactus Compute runtime.

Separation of concerns (owner ruling, 18 Dec 2026):
- Layer 0 rails (frozen bridge + contracts + gates) — deterministic.
- Layer 1 THIS FILE: Needle = hands. Fills typed contracts, executes
  known work. Zero API tokens, milliseconds, CPU (8 threads max —
  owner compute law).
- Layer 2 local GGUF planner: NOT YET. Trigger is measured Needle
  failure on recipe compilation, plus GPU availability (printer run).
- Layer 3 director (API model): art direction, new recipes, contract
  changes. Escalation is structural: typed refusals, not vibes.

CHAINING (owner's stated Needle weakness): the model NEVER free-chains.
Single-step intents only; multi-step work is a deterministic recipe
(ops list) selected by the caller. Sequencing lives in the harness.

Weak-model law: no skill files in context. Its world is the small
typed tool surface below; correctness lives in the bridge rails.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import cactus
from cactus import Cactus, Field, tool

from .lanes import SyncBridgeClient
from .tier1 import Tier1Verdict, run_tier1

MAX_THREADS = 8  # owner compute law: at most 8 of 16 cores
LIBRARY_PATH = str(Path(__file__).resolve().parents[3] / "tests" /
                   "fixtures" / "materials_test.json")

SYSTEM = """You are Needle, the hands of blagent inside Blender.
Turn each short intent into ONE tool call with correct parameters.
Rules: one small step at a time; call audit_scene after building or
moving things; if a tool returns an error, do not repeat the same
call unchanged — report the error instead.
"""


def _sel(name: str) -> dict[str, Any]:
    return {"kind": "named", "value": name}


def _build_tools(bridge: SyncBridgeClient) -> list:
    """Typed tool surface: contracts the weak model fills. The bridge
    validates everything; a refusal comes back as tool error text."""

    @tool
    def add_object(kind: str, name: str, size: float, x: float, y: float,
                   z: float) -> dict:
        """Add a mesh primitive to the scene at world location x,y,z.

        kind: cube, plane, sphere, cylinder or cone.
        size: edge length / diameter in meters.
        """
        r = bridge.request("act", {"intent": f"add {kind} {name}", "ops": [
            {"op": "object.add_primitive", "args": {
                "kind": kind, "name": name, "size": size,
                "location": [x, y, z]}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def move_object(name: str, x: float, y: float, z: float) -> dict:
        """Move an existing object to world location x,y,z."""
        r = bridge.request("act", {"intent": f"move {name}", "ops": [
            {"op": "transform.set_location", "args": {
                "target": _sel(name), "location": [x, y, z]}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def apply_fx(target: str, fx: str, count_x: int, count_y: int) -> dict:
        """Apply a geometry-nodes fx chain to an object.

        fx: array_grid (parametric instance grid) or realize.
        count_x, count_y: grid counts for array_grid.
        """
        chain = ([{"fx": "array_grid", "params": {
            "count_x": count_x, "count_y": count_y}}]
                 if fx == "array_grid" else [{"fx": fx, "params": {}}])
        r = bridge.request("act", {"intent": f"fx {fx} on {target}", "ops": [
            {"op": "gn.pipe", "args": {"target": _sel(target),
                                       "chain": chain}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def tune_param(target: str, fx: str, param: str, value: float) -> dict:
        """Retune one exposed parameter of a geometry-nodes fx on an
        object. param examples: Count X, Count Y, Amplitude, Density."""
        r = bridge.request("act", {"intent": f"tune {param}", "ops": [
            {"op": "gn.tune", "args": {"target": _sel(target), "fx": fx,
                                       "param": param, "value": value}}],
            "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def add_camera(name: str, x: float, y: float, z: float,
                   tx: float = 0.0, ty: float = 0.0,
                   tz: float = 0.0) -> dict:
        """Add a camera at x,y,z looking at tx,ty,tz. The scene's
        active camera is the audio listener (the microphone)."""
        r = bridge.request("act", {"intent": f"add camera {name}", "ops": [
            {"op": "camera.add", "args": {
                "name": name, "location": [x, y, z],
                "target": [tx, ty, tz]}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def add_speaker(name: str, x: float, y: float, z: float) -> dict:
        """Add a sound source (speaker) at world location x,y,z."""
        r = bridge.request("act", {"intent": f"add speaker {name}", "ops": [
            {"op": "object.add_primitive", "args": {
                "kind": "speaker", "name": name,
                "location": [x, y, z]}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def bind_material(target: str, spec_name: str) -> dict:
        """Bind a MaterialSpec from the sample library to an object.
        spec_name: e.g. concrete_block_coarse, wood_panel_hollow."""
        try:
            from blagent.contract.material import load_library
            lib = load_library(LIBRARY_PATH)
            spec = lib[spec_name]
        except KeyError:
            return {"error": f"unknown material '{spec_name}'; known: "
                             f"{sorted(lib)[:8]}"}
        r = bridge.request("act", {"intent": f"bind {spec_name}", "ops": [
            {"op": "material.apply", "args": {
                "target": _sel(target),
                "spec_json": spec.bind_json()}}], "gates": []})
        return r if r.get("ok") else {"error": str(r.get("refusal"))[:200]}

    @tool
    def export_audio_scene(path: str) -> dict:
        """Export the scene (meshes, materials, speakers, camera
        listener) as AudioScene JSON for the audio render engines."""
        r = bridge.request("act", {"intent": "export audio scene", "ops": [
            {"op": "audio.export_scene", "args": {"path": path}}],
            "gates": []})
        if not r.get("ok"):
            return {"error": str(r.get("refusal"))[:200]}
        return r["result"]["ops"][0]

    @tool
    def audit_scene() -> dict:
        """Audit the scene: per-object world bounds, vertex counts,
        floor violations, overlaps. Call after building or moving."""
        r = bridge.request("act", {"intent": "audit", "ops": [
            {"op": "scene.audit", "args": {"floor_z": 0.0}}], "gates": []})
        if not r.get("ok"):
            return {"error": str(r.get("refusal"))[:200]}
        audit = r["result"]["ops"][0]
        v: Tier1Verdict = run_tier1(audit, minimum=1)
        return {"n_objects": audit["n_audited"],
                "n_bbox_overlaps": audit["n_bbox_overlaps"],
                "floor_violations": len(
                    [i for i in audit["issues"]
                     if i.get("kind") == "below_floor"]),
                "tier1": v.one_line()}

    @tool
    def scene_state() -> dict:
        """List the objects currently in the scene with their world
        locations and vertex counts."""
        r = bridge.request("observe", {})
        if not r.get("ok"):
            return {"error": str(r.get("refusal"))[:200]}
        obs = r.get("result", {})
        return {"objects": obs.get("objects", [])[:30]}

    return [add_object, add_camera, add_speaker, bind_material,
            export_audio_scene, move_object, apply_fx, tune_param,
            audit_scene, scene_state]


class BlagentWorker:
    """Needle as hands, through the Cactus runtime, against the frozen
    bridge. One instance per process; stateless per intent."""

    def __init__(self, port: int = 9841):
        cactus.set_threads(MAX_THREADS)
        self.bridge = SyncBridgeClient(port=port, session="needle-worker")
        self._needle = Cactus(tools=_build_tools(self.bridge),
                              system=SYSTEM, stateless=True)

    def run(self, intent: str, max_steps: int = 6) -> dict[str, Any]:
        """One intent -> tool calls -> bridge execution. The response
        carries stop_reason and confidence; failures are structural."""
        return self._needle.run(intent, max_steps=max_steps)

    def close(self) -> None:
        try:
            self._needle.close()
        finally:
            self.bridge.close()
