"""A real A2A 1.0 server built with the official SDK (``a2a-sdk``, a dev dependency).

It serves its Agent Card at ``/.well-known/agent-card.json`` and the HTTP+JSON binding
(``POST /message:send``, ``GET /tasks/{id}``, ``POST /tasks/{id}:cancel``) on loopback, behind
a bearer check with a throwaway token. Each send becomes a task that works for ``delay``
seconds and completes with one text artifact: ``REPLY``, or what ``State.reply`` answers from
the turn's text (a scripted debater; ``scripts/live_proof_support.py`` seats one). The test
steers it through :class:`State`: a slow task, a failed first send (a 503 the client retries,
before or after the SDK ran it), a failed poll, a task that asks for input, a changed card.
Every request it saw is recorded.
"""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

import uvicorn
from a2a.helpers.proto_helpers import (
    get_message_text,
    new_task_from_user_message,
    new_text_part,
)
from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_rest_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types.a2a_pb2 import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    SecurityScheme,
)
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

TOKEN = f"a2a-test-{uuid.uuid4().hex}"  # throwaway, one per test run
REPLY = "[POSITION] A remote view. [ARGUMENT] A remote reason. [EVIDENCE] A remote fixture."


@dataclass
class State:
    delay: float = 0.3
    fail_next_send: bool = False  # answer the next send with 503 (after reading it)
    drop_after_send: bool = False  # let the SDK run the next send, then answer 503
    fail_next_poll: bool = False  # answer the next task poll with 503
    needs_input: bool = False  # tasks stop in TASK_STATE_INPUT_REQUIRED
    description: str = "A remote debater for tests"
    sends: list[dict] = field(default_factory=list)  # every message:send body
    executed: list[str] = field(default_factory=list)  # the message id of every task the SDK ran
    cancelled: list[str] = field(default_factory=list)
    auth_seen: list[str] = field(default_factory=list)
    reply: Callable[[str], str] | None = None  # a scripted debater's answer to a turn's text


class Executor(AgentExecutor):
    def __init__(self, state: State) -> None:
        self.state = state

    async def execute(self, context, event_queue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.start_work()
        self.state.executed.append(context.message.message_id)
        if self.state.needs_input:
            await updater.requires_input()
            return
        await asyncio.sleep(self.state.delay)
        reply = (
            REPLY
            if self.state.reply is None
            else self.state.reply(get_message_text(context.message))
        )
        await updater.add_artifact([new_text_part(reply)])
        await updater.complete()

    async def cancel(self, context, event_queue) -> None:
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


def card(state: State, url: str) -> AgentCard:
    return AgentCard(
        name="remote-test",
        description=state.description,
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0"),
            AgentInterface(url=url, protocol_binding="HTTP+JSON", protocol_version="1.0"),
        ],
        capabilities=AgentCapabilities(streaming=False),
        security_schemes={
            "bearer": SecurityScheme(http_auth_security_scheme=HTTPAuthSecurityScheme(
                scheme="bearer"))
        },  # fmt: skip
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(id="debate", name="debate", description="Argues one side", tags=["debate"])
        ],
    )


def app(state: State, url: str) -> Starlette:
    async def served_card(_card: AgentCard) -> AgentCard:
        return card(state, url)  # read per request: a test may change the description

    handler = DefaultRequestHandler(Executor(state), InMemoryTaskStore(), card(state, url))
    routes = [
        *create_agent_card_routes(card(state, url), served_card),
        *create_rest_routes(handler),
    ]

    async def guard(request, call_next):
        if request.url.path.startswith("/.well-known/"):
            return await call_next(request)
        state.auth_seen.append(request.headers.get("authorization", ""))
        if request.headers.get("authorization") != f"Bearer {TOKEN}":
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if request.url.path == "/message:send":
            body = await request.body()
            state.sends.append(json.loads(body))
            if state.fail_next_send:
                state.fail_next_send = False
                return JSONResponse({"error": "try again"}, status_code=503)
            if state.drop_after_send:  # the task exists, the answer is lost on the way
                state.drop_after_send = False
                await call_next(request)
                return JSONResponse({"error": "lost"}, status_code=503)
        if request.method == "GET" and "/tasks/" in request.url.path and state.fail_next_poll:
            state.fail_next_poll = False
            return JSONResponse({"error": "try again"}, status_code=503)
        if request.url.path.endswith(":cancel"):
            state.cancelled.append(request.url.path)
        return await call_next(request)

    return Starlette(routes=routes, middleware=[Middleware(BaseHTTPMiddleware, dispatch=guard)])


class Server:
    """``with Server() as s:`` serves on ``s.url`` (http://127.0.0.1:PORT) until the block ends."""

    def __init__(self) -> None:
        self.state = State()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        config = uvicorn.Config(app(self.state, self.url), host="127.0.0.1", port=self.port,
                                log_level="warning", lifespan="off")  # fmt: skip
        self.server = uvicorn.Server(config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self) -> Server:
        self.thread.start()
        deadline = time.monotonic() + 10
        while not self.server.started:
            if time.monotonic() > deadline:
                raise RuntimeError("the A2A test server did not start")
            time.sleep(0.05)
        return self

    def __exit__(self, *_exc: object) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=10)
