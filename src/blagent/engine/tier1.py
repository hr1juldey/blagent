"""Tier-1 gates: pure code checks on the scene tree — fast,
deterministic, zero tokens, zero pixels. Flat by design.

Input is a SceneAudit model (or a raw wire dict, coerced). Every check
judges labeled world-space numbers. Visual verdicts (Mirage crops) are
Tier 2 and run rarely — milestones or the owner's word.
"""
from __future__ import annotations

from typing import Any, Optional, Union

from ..contract.scene import SceneAudit
import math


class Tier1Verdict:
    def __init__(self, ok: bool, failures: list[dict[str, Any]]):
        self.ok = ok
        self.failures = failures

    def one_line(self) -> str:
        if self.ok:
            return "TIER-1 PASS"
        parts = [f"{f['gate']}: {f['detail']}" for f in self.failures[:5]]
        more = len(self.failures) - 5
        if more > 0:
            parts.append(f"+{more} more")
        return "TIER-1 FAIL | " + " | ".join(parts)


def _as_audit(audit: Union[SceneAudit, dict[str, Any]]) -> SceneAudit:
    return audit if isinstance(audit, SceneAudit) else SceneAudit.from_audit(audit)


def check_min_objects(audit: SceneAudit, minimum: int) -> Optional[dict]:
    if audit.n_audited < minimum:
        return {"gate": "min_objects", "detail": f"{audit.n_audited} < {minimum}"}
    return None


def check_no_floor_penetration(audit: SceneAudit) -> Optional[dict]:
    bad = audit.below_floor_objects()
    if bad:
        first = audit.by_name(bad[0])
        zmin = first.world.bounds.min.z if first else 0.0
        return {"gate": "floor", "detail": (
            f"{bad[0]} zmin {zmin} < floor {audit.floor_z} "
            f"({len(bad)} total)")}
    return None


def check_max_overlaps(audit: SceneAudit, maximum: int = 0) -> Optional[dict]:
    if audit.n_bbox_overlaps > maximum:
        return {"gate": "overlaps",
                "detail": f"{audit.n_bbox_overlaps} bbox overlaps > {maximum}"}
    return None


def check_vertices_grew(audit: SceneAudit, before: int) -> Optional[dict]:
    if audit.total_vertices <= before:
        return {"gate": "vertices_grew",
                "detail": f"{audit.total_vertices} <= {before}"}
    return None


def run_tier1(audit: Union[SceneAudit, dict[str, Any]], minimum: int = 1,
              max_overlaps: int = 0) -> Tier1Verdict:
    """Standard battery: objects exist, nothing below floor, overlaps
    within budget. Every check is a world-space number from the tree."""
    tree = _as_audit(audit)
    failures = []
    for check in (check_min_objects(tree, minimum),
                  check_no_floor_penetration(tree),
                  check_max_overlaps(tree, max_overlaps)):
        if check is not None:
            failures.append(check)
    return Tier1Verdict(not failures, failures)


# -- audio-stage reflexes (owner, 18 Dec: geometric facts need code,
#    not eyes: "why are you using your own vision for normal work") --

def _deg_to_vec(rot_deg):
    """Object -Z axis in world space from XYZ Euler degrees (Blender
    convention: speakers and cameras emit/look along local -Z)."""
    rx, ry, rz = (math.radians(a) for a in rot_deg)
    # R = Rz * Ry * Rx applied to (0, 0, -1)
    vx = -math.sin(ry) * math.cos(rz) + math.cos(ry) * math.sin(rx) \
        * math.sin(rz)
    vy = math.sin(ry) * math.sin(rz) + math.cos(ry) * math.sin(rx) \
        * math.cos(rz)
    vz = -math.cos(ry) * math.cos(rx)
    n = math.sqrt(vx * vx + vy * vy + vz * vz) or 1.0
    return (vx / n, vy / n, vz / n)


def check_speaker_aims_at_listener(scene: dict) -> Optional[dict]:
    """Every speaker's emission axis (-Z) must point at the listener
    camera within ~60 deg. Default-rotation speakers point DOWN —
    the owner caught exactly that in the viewport."""
    objs = scene.get("objects", [])
    cams = [o for o in objs if o.get("kind") == "camera"]
    if not cams:
        return None
    cam = cams[0]
    cp = cam["position"]
    for o in objs:
        if o.get("kind") != "speaker":
            continue
        axis = _deg_to_vec(o.get("rotation_deg", (0, 0, 0)))
        d = [cp[i] - o["position"][i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in d)) or 1.0
        d = [x / n for x in d]
        dot = sum(axis[i] * d[i] for i in range(3))
        if dot < 0.5:
            how = ("down" if axis[2] < -0.5 else
                   "away" if dot < -0.2 else "sideways")
            return {"gate": "speaker_aim",
                    "object": o["name"],
                    "detail": f"emission {how} (dot={dot:.2f} to "
                              f"{cam['name']}); rotate the speaker to "
                              "face the listener"}
    return None


def check_lights_present(scene: dict) -> Optional[dict]:
    """A scene with geometry must carry light: a sealed room with no
    light renders black (embodiment law)."""
    objs = scene.get("objects", [])
    has_geo = any(o.get("kind") in ("mesh", "curve") for o in objs)
    has_light = any(o.get("kind") in ("light", "sun") for o in objs)
    if has_geo and not has_light:
        return {"gate": "lights_present",
                "detail": "geometry but zero lights — the render "
                          "will be black; add a key + practicals"}
    return None


def check_camera_aims_at_subject(scene: dict) -> Optional[dict]:
    """The active camera should face the scene's subject (first
    speaker): forward vector dot direction-to-subject > 0."""
    objs = scene.get("objects", [])
    cams = [o for o in objs if o.get("kind") == "camera"]
    spk = [o for o in objs if o.get("kind") == "speaker"]
    if not cams or not spk:
        return None
    cam, sub = cams[0], spk[0]
    fwd = cam.get("forward")
    if fwd is None:
        fwd = _deg_to_vec(cam.get("rotation_deg", (0, 0, 0)))
    d = [sub["position"][i] - cam["position"][i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in d)) or 1.0
    d = [x / n for x in d]
    dot = sum(fwd[i] * d[i] for i in range(3))
    if dot < 0.2:
        return {"gate": "camera_aim",
                "detail": f"camera {cam['name']} faces away from "
                          f"{sub['name']} (dot={dot:.2f})"}
    return None


def run_tier1_audio(scene: dict) -> Tier1Verdict:
    """Audio-stage battery: speaker aim, light presence, camera aim.
    Pure geometry — run after every scene edit, before any claim."""
    failures = []
    for check in (check_speaker_aims_at_listener(scene),
                  check_lights_present(scene),
                  check_camera_aims_at_subject(scene)):
        if check is not None:
            failures.append(check)
    return Tier1Verdict(not failures, failures)
