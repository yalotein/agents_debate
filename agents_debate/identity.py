"""Who is calling: an agents_memory bearer to a principal through ``GET /am/v1/me``.

Design 10 section 2 (steps 2 and 3) and design 12 TB2. agents_memory (AM) owns accounts,
sessions, teams and keys (ruling D1); AD reaches it over HTTP only and never imports it.

A good answer is cached 30 s and a refusal 5 s, keyed by the SHA-256 of the token, so the token
is never a cache key or a log line. Team membership is NOT cached here: the database gate
``ad_set_context`` checks it live on every transaction, so a removed member's next request fails
with no restart.

Two read-only lookups are cached per credential for ``LOOKUP_TTL`` seconds (NEW-254):
``members.list`` and ``workspaces.list``. A change made through this process drops them
(``web_session._invalidate_after``); one made any other way does not, so the bound is this.
``members.list`` passes the store gate on every call (``service.context.GATED_PASS_THROUGH``):
a removed member is refused before the cached roster can answer. ``workspaces.list`` does not:
a team the caller lost anywhere but through this process stays in their own list for at most
those 30 seconds. That list opens nothing: every capability that touches the store passes the
gate, which refuses the caller in that team at once.
"""

from __future__ import annotations

import copy
import hashlib
import os
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import Any
from urllib.parse import urlsplit

import requests

from .errors import AmError, ApiError

DEFAULT_PLATFORM_URL = "http://127.0.0.1:8009"
OK_TTL, REFUSAL_TTL = 30.0, 5.0
LOOKUP_TTL = OK_TTL  # workspaces.list / members.list per-credential cache (NEW-254)
CACHE_MAX = 10_000
TIMEOUT = (3.05, 15)  # connect, read: a sign-in runs scrypt on AM
#: The only credentials sent to AM. A seat token (``sk_ad_seat_``) is AD's own and never leaves.
AM_CREDENTIALS = ("ams_", "sk_am_")
#: agents_memory's id shapes: a team is ``team_`` + 32 hex (its teams CHECK); a personal
#: workspace is its owner's user id (a uuid4, or a legacy identity of [A-Za-z0-9._@-]).
TEAM_ID = re.compile(r"team_[0-9a-f]{32}")
USER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,127}")


@dataclass(frozen=True)
class Principal:
    """The answer of ``GET /am/v1/me``. ``key_kind`` is None for a session."""

    user_id: str
    email: str | None
    auth_method: str | None
    key_kind: str | None
    pinned_workspace_id: str | None
    language: str | None


def display_name(email: str | None, user_id: str) -> str:
    """What the room calls a person (ruling F40): the email part before ``@``, else ``user_id``."""
    head = (email or "").strip().partition("@")[0].strip()
    return head or user_id


def _am_error(status: int, body: Any) -> ApiError:
    """AM's own envelope keeps its code; anything else means AM is not answering properly."""
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict) and isinstance(error.get("code"), str):
        return AmError(status, body)
    return ApiError("IDENTITY_UNAVAILABLE")


def _digest(bearer: str) -> str:
    return hashlib.sha256(bearer.encode()).hexdigest()


def _query_key(query: dict[str, Any] | None) -> tuple[tuple[str, str], ...]:
    if not query:
        return ()
    return tuple(sorted((str(k), str(v)) for k, v in query.items() if v is not None))


def _unbox(value: Principal | tuple[int, dict]) -> Principal:
    if isinstance(value, Principal):
        return value
    raise AmError(*value)


class Platform:
    """The agents_memory platform API at ``AD_PLATFORM_URL``, plus the identity cache."""

    def __init__(self, url: str | None = None, *, clock: Callable[[], float] = time.monotonic):
        url = (url or os.getenv("AD_PLATFORM_URL") or DEFAULT_PLATFORM_URL).rstrip("/")
        if urlsplit(url).scheme not in ("http", "https"):
            raise ValueError("AD_PLATFORM_URL must be an http or https URL")
        self.url = url
        self.http = requests.Session()
        self.http.trust_env = False  # a proxy from the environment never sees a bearer
        self._clock = clock
        self._cache: dict[str, tuple[float, Principal | tuple[int, dict]]] = {}
        self._inflight: dict[str, threading.Event] = {}
        self._lookups: dict[
            tuple[str, str, str, tuple[tuple[str, str], ...]], tuple[float, tuple[int, Any]]
        ] = {}
        self._lock = threading.Lock()

    def call(
        self,
        method: str,
        path: str,
        *,
        bearer: str | None = None,
        json: Any = None,
        params: dict[str, Any] | None = None,
        lang: str = "en",
        client_ip: str | None = None,
    ) -> tuple[int, Any]:
        """One request to ``/am/v1{path}``; returns ``(status, body)`` or raises ApiError."""
        headers = {"Accept-Language": lang}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        if client_ip:  # AM counts sign-in failures per client address (design 12 TB4)
            headers["X-Forwarded-For"] = client_ip
        try:
            resp = self.http.request(
                method,
                f"{self.url}/am/v1{path}",
                headers=headers,
                json=json,
                params=params,
                timeout=TIMEOUT,
                allow_redirects=False,
            )
        except requests.RequestException:
            raise ApiError("IDENTITY_UNAVAILABLE") from None
        try:
            body = resp.json() if resp.content else None
        except ValueError:
            body = None
        if resp.status_code >= 300:
            raise _am_error(resp.status_code, body)
        return resp.status_code, body

    def principal(
        self, bearer: str, *, lang: str = "en", client_ip: str | None = None
    ) -> Principal:
        """The caller behind ``bearer``; UNAUTHORIZED, AM's own refusal, or IDENTITY_UNAVAILABLE.
        Concurrent cold-cache calls for one token share one ``GET /am/v1/me`` (NEW-254)."""
        if not bearer.startswith(AM_CREDENTIALS):
            raise ApiError("UNAUTHORIZED")
        key = _digest(bearer)
        while True:
            now = self._clock()
            with self._lock:
                hit = self._cache.get(key)
                if hit is not None and hit[0] > now:
                    return _unbox(hit[1])
                waiter = self._inflight.get(key)
                if waiter is None:
                    waiter = threading.Event()
                    self._inflight[key] = waiter
                    owner = True
                else:
                    owner = False
            if not owner:
                waiter.wait(timeout=TIMEOUT[0] + TIMEOUT[1])
                continue
            try:
                _, body = self.call("GET", "/me", bearer=bearer, lang=lang, client_ip=client_ip)
                if not isinstance(body, dict) or not isinstance(body.get("user_id"), str):
                    raise ApiError("IDENTITY_UNAVAILABLE")
                principal = Principal(
                    **{f.name: body.get(f.name) for f in fields(Principal)}  # type: ignore[arg-type]
                )
                self._remember(key, self._clock() + OK_TTL, principal)
                return principal
            except AmError as exc:
                if exc.status in (401, 403):  # a refusal; a 429 or a 5xx is not cached
                    self._remember(key, self._clock() + REFUSAL_TTL, (exc.status, exc.body))
                raise
            finally:
                with self._lock:
                    self._inflight.pop(key, None)
                waiter.set()

    def lookup_get(
        self, bearer: str, cap_id: str, workspace: str = "", query: dict[str, Any] | None = None
    ) -> tuple[int, Any] | None:
        """A cached ``(status, body)`` for ``workspaces.list`` or ``members.list``, or None."""
        lkey = (_digest(bearer), cap_id, workspace, _query_key(query))
        now = self._clock()
        with self._lock:
            hit = self._lookups.get(lkey)
            if hit is not None and hit[0] > now:
                return hit[1][0], copy.deepcopy(hit[1][1])
            if hit is not None:
                self._lookups.pop(lkey, None)
        return None

    def lookup_put(
        self,
        bearer: str,
        cap_id: str,
        status: int,
        body: Any,
        workspace: str = "",
        query: dict[str, Any] | None = None,
    ) -> None:
        """Cache a 2xx lookup answer per credential for ``LOOKUP_TTL`` seconds."""
        lkey = (_digest(bearer), cap_id, workspace, _query_key(query))
        deadline = self._clock() + LOOKUP_TTL
        stored = (status, copy.deepcopy(body))
        with self._lock:
            if len(self._lookups) >= CACHE_MAX:
                now = self._clock()
                self._lookups = {k: v for k, v in self._lookups.items() if v[0] > now}
                if len(self._lookups) >= CACHE_MAX:
                    self._lookups.clear()
            self._lookups[lkey] = (deadline, stored)

    def forget_lookups(
        self,
        *,
        bearer: str | None = None,
        cap_id: str | None = None,
        workspace: str | None = None,
    ) -> None:
        """Drop cached lookups matching every supplied filter (after mutations)."""
        tok = _digest(bearer) if bearer else None
        with self._lock:
            drop = [
                k
                for k in self._lookups
                if (tok is None or k[0] == tok)
                and (cap_id is None or k[1] == cap_id)
                and (workspace is None or k[2] == workspace)
            ]
            for k in drop:
                self._lookups.pop(k, None)

    def forget(self, bearer: str) -> None:
        """Drop a credential from both the principal and lookup caches (after sign-out)."""
        if not bearer:
            return
        key = _digest(bearer)
        with self._lock:
            self._cache.pop(key, None)
            for lkey in [k for k in self._lookups if k[0] == key]:
                self._lookups.pop(lkey, None)

    def _remember(self, key: str, deadline: float, value: Principal | tuple[int, dict]) -> None:
        with self._lock:
            if len(self._cache) >= CACHE_MAX:  # a flood of unknown tokens cannot grow it forever
                now = self._clock()
                self._cache = {k: v for k, v in self._cache.items() if v[0] > now}
                if len(self._cache) >= CACHE_MAX:
                    self._cache.clear()
            self._cache[key] = (deadline, value)


def workspace_of(principal: Principal, ws: str) -> str:
    """The workspace a path names: ``me`` is the caller's own; a pinned key names only its own.
    An id agents_memory could never have made is refused here, before the database gate, so it
    leaves no ``tenant.denied`` row (ruling F32)."""
    tenant = principal.user_id if ws == "me" else ws
    shape = TEAM_ID if tenant.startswith("team_") else USER_ID
    if (tenant != principal.user_id and not shape.fullmatch(tenant)) or (
        principal.key_kind == "pinned" and tenant != principal.pinned_workspace_id
    ):
        raise ApiError("WORKSPACE_NOT_AVAILABLE")
    return tenant
