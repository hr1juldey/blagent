"""Wire protocol: JSON-lines over a TCP socket (stdlib only on the
Blender side; asyncio on the host side).

Frame grammar: one JSON object per newline. Request/Response/Event as
in contract.envelope. Unknown methods and malformed frames refuse with
a typed Refusal — never a silent drop.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from ..contract.common import ExitCode, Refusal, RefusalError
from ..contract.envelope import Event, FrameType, Request, Response

VALID_METHODS = ("plan", "act", "ask", "observe", "verify", "render", "session", "catalog")


def encode(obj: Any) -> bytes:
    return (json.dumps(obj, separators=(",", ":")) + "\n").encode()


def decode_line(line: bytes) -> Request | Event | Response:
    text = line.decode("utf-8", errors="replace").strip()
    if not text:
        raise RefusalError(Refusal(code=ExitCode.INVALID, message="empty frame"))
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        raise RefusalError(
            Refusal(code=ExitCode.INVALID, path="frame", message=f"malformed JSON frame: {e}")
        ) from None
    ftype = obj.get("type", "request")
    if ftype == FrameType.REQUEST:
        req = Request.model_validate(obj)
        if req.method not in VALID_METHODS:
            from ..contract.common import did_you_mean

            cands, fix = did_you_mean(req.method, VALID_METHODS)
            raise RefusalError(
                Refusal(
                    code=ExitCode.INVALID,
                    op=req.method,
                    message=f"unknown method '{req.method}'",
                    fix=fix,
                    candidates=cands,
                    n_candidates=len(VALID_METHODS),
                )
            )
        return req
    if ftype == FrameType.EVENT:
        return Event.model_validate(obj)
    return Response.model_validate(obj)


def error_response(in_reply_to: Optional[str], refusal: Refusal, session: str = "default") -> Response:
    return Response(in_reply_to=in_reply_to, session=session, ok=False,
                    exit_code=refusal.code, refusal=refusal)
