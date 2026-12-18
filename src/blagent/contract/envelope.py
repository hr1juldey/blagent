"""Wire envelope: JSON-lines frames over one socket connection.

Socket (not MCP) per owner ruling: MCP is single-user, single-path;
Blagent's socket carries concurrent sessions, server-push events, and
lane-scoped writes (DSH/OpenSkydive queue shape).
"""
from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Optional, Sequence

from pydantic import Field

from .common import ExitCode, Refusal, StrictModel

PROTOCOL_VERSION = 1


class FrameType(str, Enum):
    REQUEST = "request"
    RESPONSE = "response"
    EVENT = "event"          # server push: scene-change, gate-fail, progress


class BaseFrame(StrictModel):
    v: int = PROTOCOL_VERSION
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    ts: float = Field(default_factory=time.time)


class Request(BaseFrame):
    type: FrameType = FrameType.REQUEST
    session: str = "default"
    method: str = Field(description="plan | act | ask | observe | verify | render | session")
    payload: dict[str, Any] = Field(default_factory=dict)
    reply_to: Optional[str] = None   # correlation with a previous event


class Event(BaseFrame):
    type: FrameType = FrameType.EVENT
    event: str = Field(description="scene.delta | gate.failed | job.progress | milestone.crop")
    session: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)


class Response(BaseFrame):
    type: FrameType = FrameType.RESPONSE
    in_reply_to: Optional[str] = None
    session: str = "default"
    ok: bool
    exit_code: ExitCode = ExitCode.OK
    result: Optional[dict[str, Any]] = None
    refusal: Optional[Refusal] = None
    events: Sequence[Event] = Field(default_factory=list)
