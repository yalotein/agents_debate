"""The 21 identity capabilities: pass-throughs to agents_memory (design 20 section 3.2, B1, B2).

agents_memory (AM) owns accounts, sessions, teams, invites and keys (ruling D1). Each function
here calls the one AM route that ``web_session.PASS_THROUGH`` allows for its capability, with
the caller's own credential, and returns AM's body as it came; AM's errors pass on unchanged.
AD stores nothing about people. None of these is an MCP tool: a model's tool call must not
carry a password, mint a key or change who has access (E4); the registry records the reason.
``members.list`` also passes the store gate (``context.GATED_PASS_THROUGH``), and
``members.remove`` opens the store itself to free the human seats of whoever goes
(``remove_member``), holding no transaction while it waits for AM.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import asdict
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..errors import AmError, ApiError
from .context import Ctx
from .debates import Strict

logger = logging.getLogger(__name__)

Password = Field(min_length=1, max_length=1024)  # AM judges strength; every mint sends one (F1)


class AmBody(BaseModel):
    """AM's answer, passed on as it came."""

    model_config = ConfigDict(extra="allow")


class NoFields(Strict):
    pass


class Login(Strict):
    email: str = Field(min_length=1, max_length=320)
    password: str = Password


class Email(Strict):
    email: str = Field(min_length=1, max_length=320)


class TokenPassword(Strict):
    token: str = Field(min_length=1, max_length=128)
    password: str = Password


class Token(Strict):
    token: str = Field(min_length=1, max_length=128)


class WorkspaceName(Strict):
    name: str = Field(min_length=1, max_length=256)


class Account(Strict):
    user: str = Field(min_length=1, max_length=320)  # an email, else an account id
    role: Literal["owner", "member"] = "member"


class UserRef(Strict):
    user_id: str = Field(min_length=1, max_length=256)


class InviteRef(Strict):
    invite_id: str = Field(min_length=1, max_length=200)


class Page(Strict):
    limit: int = Field(50, ge=1, le=200)
    cursor: str | None = Field(None, max_length=200)


class KeyCreate(Strict):
    label: str = Field(min_length=1, max_length=256)
    pin: str | None = Field(None, min_length=1, max_length=64)  # a team id: the key opens only it
    expires_days: int | None = Field(None, ge=1, le=3650)
    password: str = Password


class KeyRef(Strict):
    key_id: str = Field(min_length=1, max_length=200)


def _account(data: dict[str, Any]) -> dict[str, Any]:
    user = data.pop("user")
    data["email" if "@" in user else "user_id"] = user
    return data


def _pin(data: dict[str, Any]) -> dict[str, Any]:
    if "pin" in data:
        data["workspace_id"] = data.pop("pin")
    return data


#: AD's request field names that AM spells another way.
SHAPES: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "members.add": _account,
    "invites.create": _account,
    "keys.create": _pin,
}


def through(cap_id: str) -> Callable[[Ctx, BaseModel], AmBody | None]:
    """The capability function of one allow-listed AM route."""
    shape = SHAPES.get(cap_id)

    def fn(ctx: Ctx, req: BaseModel) -> AmBody | None:
        from ..web_session import PASS_THROUGH, forward

        route = PASS_THROUGH[cap_id]
        data = req.model_dump(exclude_none=True)
        names = re.findall(r"{(\w+)}", route.path)
        path = {name: (ctx.workspace or "") if name == "ws" else data.pop(name) for name in names}
        data = shape(data) if shape else data
        sends_body = route.method in ("POST", "PATCH", "PUT")
        _, answer = forward(
            ctx.platform,
            cap_id,
            bearer=ctx.bearer,
            path=path,
            body=data if sends_body else None,
            query=None if sends_body else data or None,
            lang=ctx.lang,
            client_ip=ctx.client_ip,
        )
        return AmBody.model_validate(answer) if isinstance(answer, dict) else None

    fn.__name__ = cap_id.replace(".", "_")
    return fn


def whoami(ctx: Ctx, req: NoFields) -> AmBody:
    """The answer of ``GET /am/v1/me``, which resolving the caller has just fetched."""
    assert ctx.principal is not None  # a signed-in capability
    return AmBody.model_validate(asdict(ctx.principal))


_remove = through("members.remove")


def remove_member(ctx: Ctx, req: UserRef) -> None:
    """An owner removes anyone; any member removes themself (ruling 35 B3: leave). Your own id
    goes to AM's ``members/me`` route, which needs no owner role and keeps the last owner.

    Whoever goes loses the human seats they hold in the workspace's debates that have not
    ended, as a host frees them (``seats.assign`` with ``release``): nobody is left to take
    their turns, and the runner fails such a turn at once (ADENG-25). A leaver's seats go
    before AM lets them go, the store's gate refusing a former member; when AM then refuses
    the leave (the last owner) or cannot be asked, the seats are given back first, so that a
    leave that did not happen changes nothing (ADFIX-3-2). For anyone else AM is asked first:
    its refusal releases nothing, but one answer is no refusal: the member is already gone
    (their membership ended elsewhere, or a retry found the store's own freeing of the seats
    failed after AM's 204), and their seats are freed all the same (ADFIX-3-1)."""
    if req.user_id in ("me", ctx.user_id):
        freed = _release_seats(ctx, ctx.user_id)
        try:
            _remove(ctx, UserRef(user_id="me"))
        except ApiError:
            _give_back(ctx, freed)
            raise
    else:
        try:
            _remove(ctx, req)
        except AmError as gone:
            if gone.code != "NOT_FOUND" or gone.details.get("object") != "member":
                raise
        _release_seats(ctx, req.user_id)


def _release_seats(ctx: Ctx, user_id: str) -> list[tuple]:
    """``user_id`` holds no human seat of the workspace's debates that have not ended after;
    returns the seats that were freed, as ``(seat, debate, position)``."""
    from .. import db
    from .turns import seat_held_by

    assert ctx.workspace is not None  # a scoped capability
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        held = ctx.conn.execute(
            "SELECT s.id, s.debate_id, s.position FROM agents_debate.seats s"
            " JOIN agents_debate.debates d ON d.id = s.debate_id"
            " WHERE s.user_id = %s AND s.kind = 'human'"
            " AND d.status NOT IN ('completed', 'stopped', 'failed')"
            " ORDER BY s.debate_id, s.id FOR UPDATE OF d",
            (user_id,),
        ).fetchall()
        for seat_id, debate_id, position in held:
            seat_held_by(ctx, seat_id, debate_id, position, None)
    ctx.conn = None
    return list(held)


def _give_back(ctx: Ctx, seats: list[tuple]) -> None:
    """The seats a leave freed are the leaver's again, now that the leave did not happen: those
    nobody took meanwhile. AM may have let the leaver go and lost the answer: the store's gate
    then refuses the leaver, and the seats rightly stay free. A store that cannot be asked
    leaves them free too; the refusal of the leave is what the leaver is told."""
    if not seats:
        return
    from .. import db
    from .turns import seat_held_by

    assert ctx.workspace is not None  # a scoped capability
    try:
        with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
            for seat_id, debate_id, position in seats:
                free = ctx.conn.execute(
                    "SELECT user_id IS NULL FROM agents_debate.seats WHERE id = %s FOR UPDATE",
                    (seat_id,),
                ).fetchone()
                if free and free[0]:
                    seat_held_by(ctx, seat_id, debate_id, position, ctx.user_id)
    except ApiError as refused:
        if refused.code != "WORKSPACE_NOT_AVAILABLE":
            logger.warning("seats freed for a refused leave were not given back: %s", refused.code)
    finally:
        ctx.conn = None


_sign_out = through("auth.logout")


def logout(ctx: Ctx, req: NoFields) -> None:
    """Revoke the session at AM; this process forgets it even when AM refuses."""
    try:
        _sign_out(ctx, req)
    finally:
        ctx.platform.forget(ctx.bearer or "")
