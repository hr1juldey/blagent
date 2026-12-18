"""Wall with openings — the anthropometric library element.

Anthropometrics (Neufert-class defaults, captured once):
  door   0.9 m wide, 2.1 m head, from the floor (shoulders + head)
  window 1.2 m wide, sill 0.9 m (seated eye / counter height),
         head 2.1 m (same lintel line as doors)
Glass is its OWN part in the opening: a thin solid with high but
frequency-dependent acoustic transmission (thin panes pass lows,
reflect highs) — the same MaterialSpec drives the visual shader
(transmission/alpha) and the acoustic bands (blagent coupling law).
"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator, model_validator

# 8 bands 62.5 Hz .. 8 kHz; thin glass: strong low transmission,
# dropping with frequency (mass law), slight dip at coincidence.
GLASS_8BAND_TRANSMISSION = (0.95, 0.94, 0.92, 0.88,
                            0.80, 0.68, 0.52, 0.40)
GLASS_8BAND_ABSORPTION = (0.08, 0.07, 0.06, 0.05,
                          0.04, 0.04, 0.03, 0.03)


class Opening(BaseModel, extra="forbid"):
    kind: str = Field(pattern="^(door|window)$")
    center: float = Field(gt=0.0)      # along the wall, from its end
    width: float = Field(default=0.9, gt=0.0, le=4.0)
    sill: float = Field(default=0.0, ge=0.0)
    head: float = Field(default=2.1, gt=0.0, le=4.0)

    @model_validator(mode="before")
    @classmethod
    def _window_width_default(cls, data):
        # a window's anthropometric default is 1.2, not the door's 0.9
        if (isinstance(data, dict) and data.get("kind") == "window"):
            data = {**data}
            data.setdefault("width", 1.2)   # anthropometric window width
            data.setdefault("sill", 0.9)    # anthropometric sill height
        return data

    @model_validator(mode="after")
    def _anthropometric(self):
        if self.kind == "door":
            if self.sill != 0.0:
                raise ValueError("doors sit on the floor (sill=0)")
        else:
            if self.sill < 0.3:
                raise ValueError("window sill too low (>=0.3 m)")
        if self.head <= self.sill:
            raise ValueError("head must be above sill")
        return self


class WallSpec(BaseModel, extra="forbid"):
    size: tuple[float, float, float] = (6.0, 0.2, 3.0)  # L, T, H
    openings: list[Opening] = Field(default_factory=list)

    @field_validator("size")
    @classmethod
    def _size(cls, v):
        if v[0] <= 0 or v[1] <= 0 or v[2] <= 0:
            raise ValueError("wall dimensions must be positive")
        return v

    @model_validator(mode="after")
    def _fit_and_no_overlap(self):
        length, _, height = self.size
        spans = []
        for o in self.openings:
            x0, x1 = o.center - o.width / 2, o.center + o.width / 2
            if x0 < 0 or x1 > length:
                raise ValueError(
                    f"{o.kind} at {o.center} falls outside the wall")
            if o.head > height:
                raise ValueError(
                    f"{o.kind} head {o.head} above wall height {height}")
            spans.append((x0, x1, o.kind))
        spans.sort()
        for (a0, a1, ka), (b0, b1, kb) in zip(spans, spans[1:]):
            if b0 < a1:
                raise ValueError(
                    f"{ka} and {kb} openings overlap on the wall")
        return self

    def cut_boxes(self) -> list[dict]:
        """Solid cutters per opening, in wall-local coordinates
        (length along x, thickness along y, height along z)."""
        length, thick, _ = self.size
        pad = thick + 0.2  # cutter deeper than the wall, both faces
        out = []
        for o in self.openings:
            out.append({"kind": o.kind,
                        "x0": o.center - o.width / 2,
                        "x1": o.center + o.width / 2,
                        "y0": -pad / 2, "y1": pad / 2,
                        "z0": o.sill, "z1": o.head,
                        "y_pad": pad})
        return out

    def glass_panes(self, thickness: float = 0.008) -> list[dict]:
        thick = self.size[1]
        return [{"for": o.kind, "center": o.center,
                 "width": o.width, "sill": o.sill, "head": o.head,
                 "thickness": thickness,
                 "y_center": 0.0,
                 "transmission": GLASS_8BAND_TRANSMISSION,
                 "absorption": GLASS_8BAND_ABSORPTION}
                for o in self.openings if o.kind == "window"]
