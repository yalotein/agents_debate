"""``GET /ad/v1/w/{ws}/debates/{debate_id}/events/stream``: ``events.list`` as server-sent events.

Design 10 sections 4 and 6, ruling B12. Join: subscribe to the process's wake-ups, send the
stored events after ``Last-Event-ID`` (or ``?after_seq=``) up to the head, then each new one as
it is stored, read from the table. A stored event is one frame ``id: <seq>``, ``event: <type>``,
``data: <envelope>``. Frames with no ``id``, never replayed: ``presence`` on every change and
every 15 s, ``turn.progress`` while a turn is open, ``ping`` every 15 s, and ``reset``
(``slow``, ``auth`` or ``limit``), after which the server closes the stream. The gate checks
the membership on every read, and the credential is checked again every 60 s. The stream holds
no database connection and no worker thread while it waits.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable
from typing import Any
from uuid import UUID

from fastapi import FastAPI, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from ..errors import ApiError
from ..identity import Platform
from ..service.context import Ctx, enter
from ..service.events import Event, read_page, room
from ..service.live import HUB, Full, Waiter
from ..service.registry import BY_ID
from ..web_session import credential

PATH = "/ad/v1/w/{ws}/debates/{debate_id}/events/stream"
CAP = "events.list"  # the capability this route is a form of
TICK_S, RECHECK_S = 15.0, 60.0
SLOW = 256  # a reader further behind than this is cut and comes back with Last-Event-ID
PAGE = 500  # rows per read while catching up to the head


def frame(event: str, data: Any, seq: int | None = None) -> bytes:
    """One SSE frame; JSON escapes line breaks, so ``data`` is always one line."""
    head = f"id: {seq}\n" if seq is not None else ""
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"{head}event: {event}\ndata: {body}\n\n".encode()


def stored(event: Event) -> bytes:
    return frame(event.type, event.model_dump(mode="json"), event.seq)


def is_auth(exc: ApiError) -> bool:
    """A refusal of the caller (signed out, removed, debate gone), not a store that is away."""
    return exc.status in (401, 403, 404)


class EventStream(StreamingResponse):
    media_type = "text/event-stream"

    def __init__(self, frames: AsyncIterator[bytes], on_close: Callable[[], None] | None) -> None:
        super().__init__(frames, headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
        self.frames, self.on_close = frames, on_close

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self.frames.aclose()  # type: ignore[attr-defined]
            if self.on_close is not None:
                self.on_close()  # the reader leaves the counts and the presence list


async def _once(data: bytes) -> AsyncIterator[bytes]:
    yield data


def _after(request: Request) -> int:
    raw = request.headers.get("last-event-id") or request.query_params.get("after_seq") or "0"
    if not raw.isdigit():
        field = "Last-Event-ID" if request.headers.get("last-event-id") else "after_seq"
        raise ApiError("VALIDATION_ERROR", {"fields": [{"field": field, "reason": "invalid"}]})
    return int(raw)


async def frames(ctx: Ctx, debate_id: UUID, sent: int, waiter: Waiter) -> AsyncIterator[bytes]:
    """Catch up to the head, then follow; ``sent`` is the last seq this reader has."""
    while True:
        page = await run_in_threadpool(read_page, ctx, debate_id, sent, PAGE)
        for event in page.items:
            yield stored(event)
            sent = event.seq
        if len(page.items) < PAGE:
            break
    key, shown, tick, recheck = str(debate_id), None, 0.0, time.monotonic() + RECHECK_S
    fresh = True  # ask for the turn in flight
    while True:
        now = time.monotonic()
        try:
            if now >= recheck:
                recheck = now + RECHECK_S
                await run_in_threadpool(ctx.platform.principal, ctx.bearer or "", lang=ctx.lang)
            if fresh or now >= tick:
                _role, turn = await run_in_threadpool(room, ctx, debate_id)
                fresh = False
                if turn is not None:
                    yield frame("turn.progress", turn)
        except ApiError as exc:
            if is_auth(exc):
                yield frame("reset", {"reason": "auth"})
                return
        if now >= tick:
            yield frame("ping", {})
            tick, shown = now + TICK_S, None  # presence again every tick
        people = HUB.presence(key)
        if people != shown:
            yield frame("presence", {"users": people})
            shown = people
        try:
            timeout = max(0.0, min(tick, recheck) - time.monotonic())
            await asyncio.wait_for(waiter.event.wait(), timeout)
        except TimeoutError:
            pass
        waiter.event.clear()  # before the read: a wake-up during it is not lost
        try:
            page = await run_in_threadpool(read_page, ctx, debate_id, sent, SLOW + 1)
        except ApiError as exc:
            if is_auth(exc):
                yield frame("reset", {"reason": "auth"})
                return
            continue  # the store is away: the next wake-up or tick reads again
        if len(page.items) > SLOW:
            yield frame("reset", {"reason": "slow"})
            return
        for event in page.items:
            yield stored(event)
            sent = event.seq
        fresh = fresh or bool(page.items)


def add_stream(app: FastAPI, platform: Platform) -> None:
    from .http import reader_lang, request_id

    async def stream(request: Request, ws: str, debate_id: UUID) -> StreamingResponse:
        after = _after(request)
        ctx = Ctx(None, reader_lang(request), request_id(request), platform,
                  client_ip=request.client.host if request.client else None)  # fmt: skip
        bearer = credential(request)
        await run_in_threadpool(enter, BY_ID[CAP], ctx, bearer, ws)
        role, _turn = await run_in_threadpool(room, ctx, debate_id)
        assert ctx.principal is not None
        person = {"user_id": ctx.user_id, "display_name": ctx.principal.email or ctx.user_id,
                  "role": role}  # fmt: skip
        try:
            waiter = HUB.join(str(debate_id), ctx.user_id, person, asyncio.get_running_loop())
        except Full:
            return EventStream(_once(frame("reset", {"reason": "limit"})), None)
        return EventStream(frames(ctx, debate_id, after, waiter), lambda: HUB.leave(waiter))

    app.add_api_route(PATH, stream, methods=["GET"], include_in_schema=False)
