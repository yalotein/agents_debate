"""The browser cookie ``ad_session`` and the pass-through to agents_memory (design 12 TB1, section 2).

The cookie carries AM's ``ams_`` session token: HttpOnly, Secure, SameSite=Strict, Path=/ad,
with Max-Age set to the session's end. AD stores nothing, so it needs no signing secret. A cookie
request that is not GET or HEAD must also carry ``X-AD-Client: web``, which a cross-site form
cannot send.

``PASS_THROUGH`` is the allow list (design 20 section 3.2, ruling B1, F59): the 21 identity
capabilities, each bound to one AM route. There is no general "forward anything" route. AM's
answer and AM's errors (code, status, both texts) pass on unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any
from urllib.parse import quote

from starlette.requests import Request
from starlette.responses import Response

from .errors import ApiError
from .identity import Platform

COOKIE = "ad_session"
COOKIE_PATH = "/ad"
CLIENT_HEADER = "X-AD-Client"
SAFE_METHODS = frozenset({"GET", "HEAD"})
#: Path values sent to AM: ids only, so no value can climb to another AM route.
SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@+-]{0,199}")


@dataclass(frozen=True)
class AmRoute:
    method: str
    path: str  # under /am/v1; {names} are filled by forward()
    signed_in: bool = True  # False: public, the caller's credential is not sent


PASS_THROUGH: MappingProxyType[str, AmRoute] = MappingProxyType(
    {
        "auth.login": AmRoute("POST", "/auth/session", signed_in=False),
        "auth.logout": AmRoute("DELETE", "/auth/session"),
        "auth.whoami": AmRoute("GET", "/me"),
        "auth.reset_request": AmRoute("POST", "/auth/password-reset", signed_in=False),
        "auth.magic_request": AmRoute("POST", "/auth/magic-link", signed_in=False),
        "auth.password_set": AmRoute("POST", "/auth/password", signed_in=False),
        "auth.reset_confirm": AmRoute("POST", "/auth/password-reset/confirm", signed_in=False),
        "auth.magic_redeem": AmRoute("POST", "/auth/magic-link/redeem", signed_in=False),
        "workspaces.list": AmRoute("POST", "/tools/list_workspaces"),  # AM has no GET route
        "workspaces.create": AmRoute("POST", "/teams"),
        "members.list": AmRoute("GET", "/teams/{ws}/members"),
        "members.add": AmRoute("POST", "/teams/{ws}/members"),
        "members.remove": AmRoute("DELETE", "/teams/{ws}/members/{user_id}"),
        "invites.create": AmRoute("POST", "/teams/{ws}/invites"),
        "invites.list": AmRoute("GET", "/teams/{ws}/invites"),
        "invites.mine": AmRoute("GET", "/invites"),
        "invites.revoke": AmRoute("DELETE", "/teams/{ws}/invites/{invite_id}"),
        "invites.accept": AmRoute("POST", "/invites/{invite_id}/accept"),
        "keys.list": AmRoute("GET", "/keys"),
        "keys.create": AmRoute("POST", "/keys"),  # AM checks the password sent with every mint
        "keys.revoke": AmRoute("DELETE", "/keys/{key_id}"),
    }
)
#: Pass-throughs whose AM answer is a new session.
SESSION_CAPS = frozenset({"auth.login", "auth.reset_confirm", "auth.magic_redeem"})
#: Read-only lookups cached per credential for 30 s so page loads stay under AM's limit (NEW-254).
#: Only a change made through this process drops them; ``members.list`` therefore passes the
#: store gate on every call (``service.context.GATED_PASS_THROUGH``), ``workspaces.list`` opens
#: nothing by itself (the bound is stated in ``identity``'s docstring).
CACHED_LOOKUPS = frozenset({"workspaces.list", "members.list"})


def is_web(request: Request) -> bool:
    return request.headers.get(CLIENT_HEADER) == "web"


def credential(request: Request) -> str:
    """The bearer of a request: ``Authorization: Bearer``, else the ``ad_session`` cookie."""
    header = request.headers.get("authorization")
    if header is not None:
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise ApiError("UNAUTHORIZED")
        return token.strip()
    cookie = request.cookies.get(COOKIE)
    if not cookie:
        raise ApiError("UNAUTHORIZED")
    if request.method not in SAFE_METHODS and not is_web(request):
        raise ApiError("UNAUTHORIZED", {"reason": "client_header_required"})
    return cookie


def set_session_cookie(response: Response, token: str, expires_at: str) -> None:
    end = datetime.fromisoformat(expires_at)
    if end.tzinfo is None:
        end = end.replace(tzinfo=UTC)
    max_age = max(0, int((end - datetime.now(UTC)).total_seconds()))
    response.set_cookie(
        COOKIE,
        token,
        max_age=max_age,
        path=COOKIE_PATH,
        secure=True,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path=COOKIE_PATH, secure=True, httponly=True, samesite="strict")


def _segment(name: str, value: str) -> str:
    if not isinstance(value, str) or not SEGMENT.fullmatch(value):
        raise ApiError("VALIDATION_ERROR", {"fields": [{"field": name, "reason": "invalid"}]})
    return quote(value, safe="")


def _invalidate_after(
    platform: Platform,
    cap_id: str,
    bearer: str | None,
    path: dict[str, str] | None,
    answer: Any,
) -> None:
    """Clear cached workspace/member lookups affected by a successful identity mutation."""
    ws = (path or {}).get("ws")
    if cap_id == "workspaces.create":
        platform.forget_lookups(bearer=bearer, cap_id="workspaces.list")
    elif cap_id in ("members.add", "members.remove"):
        platform.forget_lookups(cap_id="members.list", workspace=ws)
        platform.forget_lookups(cap_id="workspaces.list")
    elif cap_id == "invites.accept":
        platform.forget_lookups(bearer=bearer, cap_id="workspaces.list")
        team = answer.get("team_id") if isinstance(answer, dict) else None
        platform.forget_lookups(
            cap_id="members.list", workspace=team if isinstance(team, str) else None
        )


def forward(
    platform: Platform,
    cap_id: str,
    *,
    bearer: str | None = None,
    path: dict[str, str] | None = None,
    body: Any = None,
    query: dict[str, Any] | None = None,
    lang: str = "en",
    client_ip: str | None = None,
) -> tuple[int, Any]:
    """Call the AM route of one allow-listed capability; ``(status, body)`` or AM's error."""
    route = PASS_THROUGH[cap_id]  # KeyError: not on the allow list
    if route.signed_in and not bearer:
        raise ApiError("UNAUTHORIZED")
    values = {name: _segment(name, value) for name, value in (path or {}).items()}
    ws = (path or {}).get("ws", "")
    if cap_id in CACHED_LOOKUPS and bearer:
        cached = platform.lookup_get(bearer, cap_id, ws, query)
        if cached is not None:
            return cached
    try:
        status, answer = platform.call(
            route.method,
            route.path.format(**values),
            bearer=bearer if route.signed_in else None,
            json=body,
            params=query,
            lang=lang,
            client_ip=client_ip,
        )
    finally:
        if cap_id == "auth.logout" and bearer:
            platform.forget(bearer)
    if cap_id in CACHED_LOOKUPS and bearer:
        platform.lookup_put(bearer, cap_id, status, answer, ws, query)
    else:
        _invalidate_after(platform, cap_id, bearer, path, answer)
    return status, answer


def session_answer(body: dict, *, web: bool, response: Response) -> dict:
    """A new AM session: on the web it becomes the cookie and the body holds no token."""
    if not web:
        return body
    set_session_cookie(response, body["access_token"], body["expires_at"])
    return {key: body.get(key) for key in ("user_id", "email", "expires_at")}


def sign_out(
    platform: Platform,
    bearer: str,
    response: Response,
    *,
    lang: str = "en",
    client_ip: str | None = None,
) -> None:
    """Revoke the session at AM, then forget it and clear the cookie (also when AM refuses)."""
    try:
        forward(platform, "auth.logout", bearer=bearer, lang=lang, client_ip=client_ip)
    finally:
        platform.forget(bearer)
        clear_session_cookie(response)
