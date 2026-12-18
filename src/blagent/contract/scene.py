"""Hierarchical scene-state tree — nested Pydantic V2 models.

Every level is a model, so access is attribute access all the way down:
    audit.by_name("TowerA").world.bounds.max.z

SPACE DISCIPLINE (owner ruling): names carry the space. `world` fields
are world-space on the evaluated (post-modifier) object. Nothing in
this tree mixes parent-space location with world math.

The bridge speaks plain JSON dicts (its kernel is stdlib-only inside
Blender); `SceneAudit.from_audit(raw)` parses one wire dict into this
tree, and `model_dump()` gives the JSON back.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import Field, field_validator

from .common import StrictModel


class Vector3(StrictModel):
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def as_list(self) -> list[float]:
        return [self.x, self.y, self.z]


class Bounds(StrictModel):
    min: Vector3
    max: Vector3

    @property
    def size(self) -> Vector3:
        return Vector3(x=self.max.x - self.min.x,
                       y=self.max.y - self.min.y,
                       z=self.max.z - self.min.z)

    @property
    def center(self) -> Vector3:
        return Vector3(x=(self.min.x + self.max.x) / 2,
                       y=(self.min.y + self.max.y) / 2,
                       z=(self.min.z + self.max.z) / 2)

    @field_validator("max")
    @classmethod
    def _max_ge_min(cls, v: Vector3, info):  # pragma: no cover - pydantic plumbing
        lo = info.data.get("min")
        if lo is None:
            return v
        if v.x < lo.x or v.y < lo.y or v.z < lo.z:
            raise ValueError("bounds max below min (bad world box?)")
        return v


class WorldSpace(StrictModel):
    """World-space facts about the evaluated (post-modifier) object."""
    bounds: Bounds
    location: Vector3
    evaluated_vertices: int = Field(default=0, ge=0)

    def sits_above(self, floor_z: float, tol: float = 1e-4) -> bool:
        return self.bounds.min.z >= floor_z - tol


class SceneObject(StrictModel):
    name: str
    type: str = "MESH"
    world: WorldSpace
    below_floor: bool = False


class AuditIssue(StrictModel):
    kind: str
    object: Optional[str] = None
    objects: Optional[list[str]] = None
    world_zmin: Optional[float] = None
    floor_z: Optional[float] = None


class SceneAudit(StrictModel):
    floor_z: float = 0.0
    objects: list[SceneObject] = Field(default_factory=list)
    issues: list[AuditIssue] = Field(default_factory=list)
    n_objects: int = Field(default=0, ge=0)
    n_bbox_overlaps: int = Field(default=0, ge=0)
    truncated: bool = False

    @property
    def n_audited(self) -> int:
        return len(self.objects)

    @property
    def total_vertices(self) -> int:
        return sum(o.world.evaluated_vertices for o in self.objects)

    def by_name(self, name: str) -> Optional[SceneObject]:
        for o in self.objects:
            if o.name == name:
                return o
        return None

    def names(self) -> list[str]:
        return [o.name for o in self.objects]

    def below_floor_objects(self) -> list[str]:
        return [o.name for o in self.objects if o.below_floor]

    def digest(self) -> str:
        """Compact one-line state: counts, totals, sorted bounds hashes."""
        parts = [f"objs={self.n_audited}", f"verts={self.total_vertices}",
                 f"overlaps={self.n_bbox_overlaps}",
                 f"floor_violations={len(self.below_floor_objects())}"]
        for o in self.objects:
            b = o.world.bounds
            parts.append(f"{o.name}:{b.min.x:.2f},{b.min.z:.2f}-"
                         f"{b.max.x:.2f},{b.max.z:.2f}")
        return " ".join(parts)

    @classmethod
    def from_audit(cls, raw: dict[str, Any]) -> "SceneAudit":
        """Parse a wire-format scene.audit result dict into the tree."""
        objects = []
        for e in raw.get("entries", []):
            wb = e["world_bounds"]  # [xmin, ymin, zmin, xmax, ymax, zmax]
            objects.append(SceneObject(
                name=e["name"],
                world=WorldSpace(
                    bounds=Bounds(
                        min=Vector3(x=wb[0], y=wb[1], z=wb[2]),
                        max=Vector3(x=wb[3], y=wb[4], z=wb[5])),
                    location=Vector3(x=e["world_location"][0],
                                     y=e["world_location"][1],
                                     z=e["world_location"][2]),
                    evaluated_vertices=e.get("evaluated_vertices", 0)),
                below_floor=bool(e.get("below_floor", False))))
        issues = [AuditIssue(**i) for i in raw.get("issues", [])]
        return cls(
            floor_z=raw.get("floor_z", 0.0),
            objects=objects,
            issues=issues,
            n_objects=raw.get("n_objects", len(objects)),
            n_bbox_overlaps=raw.get("n_bbox_overlaps", 0),
            truncated=bool(raw.get("truncated", False)))
