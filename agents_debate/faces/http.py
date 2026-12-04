"""The HTTP face: one route per capability in ``CAPS`` under ``/ad/v1`` (design 20 section 4).

Routes are generated, never written by hand. Path values come from the path; the other request
fields come from the JSON body (POST, PATCH, PUT) or the query (GET, DELETE). The whole request
is then checked by the capability's own model, so every face refuses the same input. Transport
routes, which are not capabilities: ``/health``, ``/ready``, ``/ad/v1/meta``, ``/openapi.json``,
``/ad/v1/mcp``, and the built web app (``faces/webapp.py``). ``events.list`` also has a stream form, ``.../events/stream`` (``faces/stream.py``).

Every route: a 1 MiB body cap before parsing, a seat token refused before parsing anywhere but
the three turn routes and MCP (``SeatGate``, B5), the reader language (``X-AD-Lang``, then
``Accept-Language``, then ``en``), and AM's error envelope with ``message_zh`` always set.
A public capability (sign-in, the mailed-link steps) takes no credential. A sign-in sent with
``X-AD-Client: web`` becomes the ``ad_session`` cookie and its body holds no token; signing out
clears the cookie, also when agents_memory refuses or cannot be reached.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import os
import re
import sys
import uuid
from contextlib import asynccontextmanager
import pathlib
from typing import Annotated, Any

from fastapi import Body, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ValidationError, create_model
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .. import __version__
from ..errors import CODES, ApiError
from ..i18n import accept_language, pick_lang, tr
from ..identity import Platform
from ..memory import MEMORY_CONTRACT
from ..service.context import SEAT_PREFIX, refuse_seat, run
from ..service.doctor import public_memory_url, store_checks
from ..service.events import EVENT_TYPES
from ..service.registry import CAPS, Cap
from ..utils.diagnostics import NoCredentials, keep_credentials_out_of_logs
from ..web_session import SESSION_CAPS, clear_session_cookie, credential, is_web, session_answer
from . import stream
from .webapp import DIST, add_web

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_048_576  # ruling B14
#: Where a seat token may go: turns.next, turns.submit, turns.decline, and MCP (B5).
SEAT_PATHS = re.compile(r"^/ad/v1/(w/[^/]+/turns/(next|[^/]+/(speech|decline))|mcp/?)$")
MIN_CLI = __version__
#: Paths under /ad/v1 that are transport, not capabilities (design 20 section 4.1).
TRANSPORT = ("/ad/v1/meta", "/ad/v1/mcp")
#: GET routes that serve a capability as server-sent events: path -> capability id.
STREAMS = {stream.PATH: stream.CAP}
#: pydantic error type -> details.fields reason (design 40 section 4).
REASONS = {
    "missing": "required",
    "extra_forbidden": "not_allowed",
    "literal_error": "not_allowed",
    "string_too_long": "too_long",
    "string_too_short": "too_short",
    "too_long": "too_many",
    "too_short": "too_few",
    "greater_than_equal": "too_small",
    "less_than_equal": "too_large",
}


class _Asgi:
    """An ASGI app as a Route endpoint; Starlette treats a plain function as a request handler."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self.app(scope, receive, send)


class BodyLimit:
    """Refuse a body over 1 MiB before any route parses it, declared or streamed."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        length = dict(scope.get("headers", [])).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
            await _too_large(scope, receive, send)
            return
        seen = 0

        async def limited() -> Message:
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_BODY_BYTES:  # FastAPI passes an HTTPException on as it is
                raise HTTPException(413)
            return message

        await self.app(scope, limited, send)


class SeatGate:
    """A seat token opens the three turn routes and the MCP endpoint (whose tools check it per
    call) and nothing else: anywhere else it is refused before a route parses anything (B5)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            header = dict(scope.get("headers", [])).get(b"authorization", b"")
            token = header.decode("latin-1").partition(" ")[2].strip()
            if token.startswith(SEAT_PREFIX) and not SEAT_PATHS.match(scope["path"]):
                try:
                    await run_in_threadpool(refuse_seat, token)
                except ApiError as exc:
                    await _error_response(Request(scope, receive), exc)(scope, receive, send)
                    return
        await self.app(scope, receive, send)


async def _too_large(scope: Scope, receive: Receive, send: Send) -> None:
    request = Request(scope, receive)
    error = ApiError("PAYLOAD_TOO_LARGE", {"limit_bytes": MAX_BODY_BYTES})
    await _error_response(request, error)(scope, receive, send)


def reader_lang(request: Request) -> str:
    """``X-AD-Lang`` first, then ``Accept-Language``, then ``en`` (design 40 section 2.1)."""
    return pick_lang(
        request.headers.get("x-ad-lang"), accept_language(request.headers.get("accept-language"))
    )


def request_id(request: Request) -> str:
    if not hasattr(request.state, "request_id"):
        request.state.request_id = f"req_{uuid.uuid4().hex[:16]}"
    return str(request.state.request_id)


def fields_of(errors: list[dict[str, Any]]) -> list[dict[str, str]]:
    """``details.fields`` of a validation error: field paths and short reason codes."""
    found = []
    for error in errors:
        loc = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
        field = "body" if error["type"] == "json_invalid" else ".".join(loc) or "body"
        found.append({"field": field, "reason": REASONS.get(error["type"], "invalid")})
    return found


def _error_response(request: Request, error: ApiError) -> JSONResponse:
    body = error.envelope(reader_lang(request), request_id(request))
    headers = {"X-Request-ID": request_id(request)}
    if error.code == "RATE_LIMITED" and "retry_after" in error.details:
        headers["Retry-After"] = str(error.details["retry_after"])
    return JSONResponse(body, status_code=error.status, headers=headers)


def _validation(request: Request, errors: list[dict[str, Any]]) -> JSONResponse:
    return _error_response(request, ApiError("VALIDATION_ERROR", {"fields": fields_of(errors)}))


def _errors(cap: Cap) -> dict[int | str, dict[str, Any]]:
    """The errors whose details the registry types, each documented as the answer of its status
    code: AM's envelope with those details, so the generated web types carry the facts the
    service returns (a changed Agent Card's, I-041)."""
    found: dict[int | str, dict[str, Any]] = {}
    nullable: Any = (
        str | None
    )  # ``create_model`` takes a class; the envelope's request id may be null
    for code, details in cap.errors.items():
        error = create_model(
            f"{details.__name__}Error", code=(str, ...), message=(str, ...),
            message_zh=(str, ...), request_id=(nullable, ...), details=(details, ...),
        )  # fmt: skip
        envelope = create_model(f"{details.__name__}Envelope", error=(error, ...))
        found[CODES[code][0]] = {"model": envelope, "description": code}
    return found


def _part(cap: Cap, method: str, names: list[str]) -> type[BaseModel] | None:
    """The request fields outside the path, as their own model (keeps each field's limits)."""
    rest = {
        name: (info.annotation, info)
        for name, info in cap.req.model_fields.items()
        if name not in names
    }
    if not rest:
        return None
    model = cap.req.__name__ + ("Body" if method in ("POST", "PATCH", "PUT") else "Query")
    config = cap.req.model_config
    made: type[BaseModel] = create_model(model, __config__=config, **rest)  # type: ignore[call-overload]
    return made


def _route(app: FastAPI, cap: Cap, platform: Platform) -> None:
    method, path = cap.http  # type: ignore[misc]
    names = re.findall(r"{(\w+)}", path)
    part = _part(cap, method, names)
    keyword = inspect.Parameter.KEYWORD_ONLY
    params = [inspect.Parameter("request", keyword, annotation=Request)]
    for name in names:
        kind = str if name == "ws" else cap.req.model_fields[name].annotation
        typed = Annotated[kind, Path()]  # type: ignore[valid-type]
        params.append(inspect.Parameter(name, keyword, annotation=typed))
    if part is not None:
        in_body = method in ("POST", "PATCH", "PUT")
        body = Annotated[part, Body() if in_body else Query()]  # type: ignore[valid-type]
        optional = in_body and not any(f.is_required() for f in part.model_fields.values())
        default = None if optional else inspect.Parameter.empty  # `POST .../pause` needs no body
        params.append(inspect.Parameter("payload", keyword, annotation=body, default=default))

    def endpoint(request: Request, payload: BaseModel | None = None, **path_values: Any) -> Any:
        data = payload.model_dump(exclude_unset=True) if payload is not None else {}
        key = request.headers.get("idempotency-key")
        if key and "idempotency_key" in cap.req.model_fields:
            data.setdefault("idempotency_key", key)
        workspace = path_values.pop("ws", None)
        try:
            req = cap.req.model_validate({**data, **path_values})
        except ValidationError as exc:
            return _validation(request, exc.errors())  # type: ignore[arg-type]
        try:
            result = run(
                cap,
                req,
                platform=platform,
                bearer=None if cap.permission == "public" else credential(request),
                workspace=workspace,
                lang=reader_lang(request),
                request_id=request_id(request),
                client_ip=request.client.host if request.client else None,
                sender=request.headers.get("x-ad-sender"),  # a bridge speaks for someone
            )
        except ApiError as exc:
            if cap.id != "auth.logout":
                raise
            failed = _error_response(request, exc)
            clear_session_cookie(failed)  # signing out always ends the browser's session
            return failed
        response: Response
        if result is None:  # a capability with an answer that has none now: 204 (turns.next)
            response = Response(status_code=cap.success if cap.res is None else 204)
        else:
            headers = {}
            if cap.success == 201 and hasattr(result, "id"):
                headers["Location"] = f"{request.url.path}/{result.id}"
            content = result.model_dump(mode="json")
            if cap.id in SESSION_CAPS:  # on the web the session becomes the cookie, never a body
                cookie = Response()
                content = session_answer(content, web=is_web(request), response=cookie)
                if "set-cookie" in cookie.headers:
                    headers["set-cookie"] = cookie.headers["set-cookie"]
            response = JSONResponse(content, status_code=cap.success, headers=headers)
        if cap.id == "auth.logout":
            clear_session_cookie(response)
        return response

    endpoint.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    app.add_api_route(
        path,
        endpoint,
        methods=[method],
        operation_id=cap.id.replace(".", "_"),
        summary=tr(f"cap.{cap.id}.summary", "en"),
        status_code=cap.success,
        response_model=cap.res,
        responses={**_errors(cap), "default": {"description": "The error envelope"}},
        openapi_extra={"x-destructive": True} if cap.destructive else None,  # the web app asks
    )


def create_app(platform: Platform | None = None, web: pathlib.Path | None = DIST) -> FastAPI:
    """The API process: the routes of ``CAPS``, the transport routes, the MCP endpoint and the
    built web app (``web``; None serves none)."""
    from .mcp import http_transport

    platform = platform or Platform()
    mcp_app, mcp_running = http_transport(platform)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp_running():
            yield

    app = FastAPI(
        title="agents-debate",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(SeatGate)
    app.add_middleware(BodyLimit)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return _validation(request, list(exc.errors()))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        if exc.status_code == 413:
            error = ApiError("PAYLOAD_TOO_LARGE", {"limit_bytes": MAX_BODY_BYTES})
        elif exc.status_code == 400:  # a body that is not JSON
            error = ApiError(
                "VALIDATION_ERROR", {"fields": [{"field": "body", "reason": "invalid"}]}
            )
        else:  # no route at this method and path
            error = ApiError("NOT_FOUND", {"object": "route"})
        return _error_response(request, error)

    @app.exception_handler(Exception)
    async def internal(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error in %s %s", request.method, request.url.path)
        return _error_response(request, ApiError("INTERNAL_ERROR"))

    for cap in CAPS:
        if cap.http:
            _route(app, cap, platform)
    stream.add_stream(app, platform)

    @app.get("/health", include_in_schema=False)
    def health() -> dict:
        return {"status": "ok"}

    probe = asyncio.Lock()
    probed: list[Any] = [0, []]  # (probes run, causes of the failed checks of the last one)

    @app.get("/ready", include_in_schema=False)
    async def ready() -> JSONResponse:
        """Database reachable, schema current, RLS binding ad_app; never asks agents_memory.
        Callers wait on the event loop, not in a worker thread (NEW-124)."""
        seen = probed[0]
        async with probe:  # no credential: at most one ad_app connection, shared by who waited
            if probed[0] == seen:
                checks = await run_in_threadpool(store_checks)
                probed[:] = [seen + 1, [c.cause for c in checks if not c.ok]]
            failed = probed[1]
        if failed:
            return JSONResponse({"status": "not_ready", "reason": failed[0]}, status_code=503)
        return JSONResponse({"status": "ready"})

    @app.get("/ad/v1/meta", include_in_schema=False)
    def meta() -> dict:
        events = list(EVENT_TYPES)
        return {
            "service": "agents-debate",
            "version": __version__,
            "min_cli": MIN_CLI,
            "event_types": events,
            "memory_tools": {tool: list(args) for tool, args in MEMORY_CONTRACT.items()},
            "memory_public_url": public_memory_url(),
        }

    app.mount("/ad/v1/mcp", mcp_app)
    # The documented URL has no trailing slash; a mount alone would answer it with a 307.
    app.router.routes.append(Route("/ad/v1/mcp", _Asgi(mcp_app), include_in_schema=False))
    add_web(app, web)  # last: its catch-all must not shadow a route
    return app


def proxied(app: Any) -> Any:  # uvicorn types ASGI apps more narrowly than starlette
    """Trust ``X-Forwarded-For`` only from ``AD_TRUSTED_PROXIES`` (IPs or CIDRs; loopback when
    empty): the client address goes to agents_memory's sign-in limits."""
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    trusted = os.environ.get("AD_TRUSTED_PROXIES", "").strip() or "127.0.0.1"
    return ProxyHeadersMiddleware(app, trusted_hosts=trusted)


def preflight(lang: str = "en") -> int:
    """Check agents_memory and the debate store before serving (ruling F57, NEW-242)."""
    import requests

    try:
        platform = Platform()
    except ValueError:
        print(tr("cli.serve.bad_platform_url", lang), file=sys.stderr)
        return 2
    try:
        resp = platform.http.get(f"{platform.url}/health", timeout=(3.05, 5), allow_redirects=False)
        ok = resp.status_code == 200
    except requests.RequestException:
        ok = False
    if not ok:
        print(tr("cli.serve.platform_unreachable", lang, url=platform.url), file=sys.stderr)
        return 4
    if not os.environ.get("AD_DSN", "").strip():
        print(tr("cli.serve.no_dsn", lang), file=sys.stderr)
        return 2
    for check in store_checks():
        if not check.ok:
            cause = check.cause or "store_unavailable"
            print(tr(f"cli.serve.{cause}", lang), file=sys.stderr)
            return 4
    return 0


#: How long ``serve`` waits for open connections when it is asked to stop, before it cancels what
#: is still open and shuts down (I-075). A reader of an event stream keeps a connection for as
#: long as the room is open, so without a bound the wait never ends and ``serve --with-runner``
#: never reaches its runner. Under the 10 s docker gives a container by default, so the API
#: exits on its own before the SIGKILL.
GRACEFUL_SHUTDOWN_S = 5


def uvicorn_log_config() -> dict[str, Any]:
    """uvicorn's own logging configuration, with the credential filter on both of its handlers."""
    import copy

    import uvicorn

    config = copy.deepcopy(uvicorn.config.LOGGING_CONFIG)
    config["filters"] = {"no_credentials": {"()": NoCredentials}}
    for handler in config["handlers"].values():
        handler["filters"] = ["no_credentials"]
    return config


def serve(host: str, port: int, lang: str = "en", *, checked: bool = False) -> int:
    """``agents-debate serve``: the API, the MCP endpoint; it never starts a child process. On
    SIGTERM it waits ``GRACEFUL_SHUTDOWN_S`` for open connections, no longer. No record it logs,
    its own or uvicorn's, carries a credential (design 12, section 6)."""
    if not checked:
        code = preflight(lang)
        if code != 0:
            return code
    keep_credentials_out_of_logs()  # the app's own records; uvicorn's get the same filter below
    import uvicorn

    app = proxied(create_app())
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
        log_config=uvicorn_log_config(),
        proxy_headers=False,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_S,
    )
    return 0
