"""Host-side async client: one socket, concurrent sessions, event push.

This is the socket answer to the MCP ruling: a single long-lived TCP
connection carries interleaved requests (tagged by id) AND server-push
events (scene deltas, gate failures) — multi-session, multi-path.
"""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator, Callable, Optional

from ..contract.common import ExitCode, Refusal
from ..contract.envelope import Event, Request, Response
from .protocol import decode_line, encode


class BlagentClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9841):
        self.host = host
        self.port = port
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._pending: dict[str, asyncio.Future[Response]] = {}
        self._event_handlers: list[Callable[[Event], None]] = []
        self._reader_task: Optional[asyncio.Task] = None

    async def connect(self) -> None:
        self._reader, self._writer = await asyncio.open_connection(self.host, self.port)
        self._reader_task = asyncio.create_task(self._pump())

    async def close(self) -> None:
        if self._writer:
            self._writer.close()
            await self._writer.wait_closed()
        if self._reader_task:
            self._reader_task.cancel()

    def on_event(self, fn: Callable[[Event], None]) -> None:
        self._event_handlers.append(fn)

    async def _pump(self) -> None:
        assert self._reader is not None
        while True:
            line = await self._reader.readline()
            if not line:
                break
            try:
                frame = decode_line(line)
            except Exception:
                continue  # protocol errors surface through request futures
            if isinstance(frame, Response) and frame.in_reply_to in self._pending:
                fut = self._pending.pop(frame.in_reply_to)
                if not fut.done():
                    fut.set_result(frame)
            elif isinstance(frame, Event):
                for fn in self._event_handlers:
                    fn(frame)

    async def request(self, method: str, payload: Optional[dict[str, Any]] = None,
                      session: str = "default") -> Response:
        assert self._writer is not None and self._reader is not None
        req = Request(method=method, payload=payload or {}, session=session)
        fut: asyncio.Future[Response] = asyncio.get_running_loop().create_future()
        self._pending[req.id] = fut
        self._writer.write(encode(req.model_dump()))
        await self._writer.drain()
        return await asyncio.wait_for(fut, timeout=30.0)

    async def catalog(self) -> Response:
        return await self.request("catalog")

    async def act(self, plan: dict[str, Any], session: str = "default") -> Response:
        return await self.request("act", plan, session=session)
