"""Registered agents of kind ``connected`` and their seat tokens (design 11 section 9.3; B5).

A connected agent is an agent CLI on a member's own machine that pulls its turns. The member
registers it, then mints a seat token for the ``agents-debate seat`` process there. A token
starts with ``sk_ad_seat_``, is shown once, is stored as its SHA-256 only, and opens nothing but
``turns.next``, ``turns.submit`` and ``turns.decline`` (``context.seat``). An agent is named by
its id or by its name in the workspace; a name may not look like an id. Each act writes one ``audit_log`` row (design 12
section 8). Kind ``a2a`` arrives with Wave 9.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from ..errors import ApiError
from .context import Ctx
from .debates import Strict, Text

SEAT_PREFIX = "sk_ad_seat_"
COLUMNS = "id, name, kind, owner_user_id, status, last_seen_at, created_at"


class AgentRequest(Strict):
    name: Text = Field(min_length=1, max_length=80, pattern=r"^[^\s/]+$")
    kind: Literal["connected"] = "connected"

    @field_validator("name")
    @classmethod
    def _not_an_id(cls, name: str) -> str:
        """``find`` takes an id or a name: a name shaped like an id could stand for another
        agent (W5-05)."""
        try:
            UUID(name)
        except ValueError:
            return name
        raise ValueError("an agent name may not look like an agent id")


class AgentRef(Strict):
    agent_id: Text = Field(min_length=1, max_length=80)  # the id or the name


class AgentPage(Strict):
    limit: int = Field(50, ge=1, le=200)
    cursor: str | None = Field(None, max_length=80)  # the last name of the page before


class TokenRef(AgentRef):
    token_id: UUID


class Agent(BaseModel):
    id: UUID
    name: str
    kind: str
    owner_user_id: str
    status: str
    last_seen_at: datetime | None
    created_at: datetime


class Agents(BaseModel):
    items: list[Agent]
    next_cursor: str | None


class SeatToken(BaseModel):
    id: UUID
    prefix: str
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None


class NewSeatToken(SeatToken):
    token: str  # shown once


class SeatTokens(BaseModel):
    items: list[SeatToken]


def sha256(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _audit(ctx: Ctx, action: str, target: str, **detail: object) -> None:
    ctx.conn.execute(
        "INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail,"
        " request_id) VALUES (%s, %s, %s, %s, %s::jsonb, %s)",
        (ctx.workspace, ctx.user_id, action, target,
         json.dumps({"actor_kind": "user", **detail}), ctx.request_id),
    )  # fmt: skip


def find(ctx: Ctx, ref: str) -> tuple[UUID, str, str]:
    """``(id, owner, name)`` of the workspace's agent named ``ref`` (an id or a name)."""
    row = ctx.conn.execute(
        "SELECT id, owner_user_id, name FROM agents_debate.agents WHERE name = %s OR id::text = %s",
        (ref, ref),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "agent"})
    return row[0], row[1], row[2]


def _owned(ctx: Ctx, ref: str) -> UUID:
    """The agent's owner, or a workspace owner, may act on it."""
    agent_id, owner, _ = find(ctx, ref)
    if owner != ctx.user_id and ctx.role != "owner":
        raise ApiError("OWNER_REQUIRED")
    return agent_id


def _agent(ctx: Ctx, where: str, value: object) -> Agent:
    row = ctx.conn.execute(
        f"SELECT {COLUMNS} FROM agents_debate.agents WHERE {where}", (value,)
    ).fetchone()
    return Agent(**dict(zip(COLUMNS.split(", "), row)))


def register(ctx: Ctx, req: AgentRequest) -> Agent:
    row = ctx.conn.execute(
        "INSERT INTO agents_debate.agents (tenant, name, kind, owner_user_id, created_by)"
        " VALUES (%s, %s, %s, %s, %s) ON CONFLICT (tenant, name) DO NOTHING RETURNING id",
        (ctx.workspace, req.name, req.kind, ctx.user_id, ctx.user_id),
    ).fetchone()
    if row is None:
        raise ApiError("CONFLICT", {"object": "agent", "name": req.name})
    _audit(ctx, "agent.registered", str(row[0]), kind=req.kind)
    return _agent(ctx, "id = %s", row[0])


def list_agents(ctx: Ctx, req: AgentPage) -> Agents:
    rows = ctx.conn.execute(
        f"SELECT {COLUMNS} FROM agents_debate.agents WHERE name > %s ORDER BY name LIMIT %s",
        (req.cursor or "", req.limit + 1),
    ).fetchall()
    items = [Agent(**dict(zip(COLUMNS.split(", "), row))) for row in rows[: req.limit]]
    return Agents(items=items, next_cursor=items[-1].name if len(rows) > req.limit else None)


def get(ctx: Ctx, req: AgentRef) -> Agent:
    return _agent(ctx, "id = %s", find(ctx, req.agent_id)[0])


def remove(ctx: Ctx, req: AgentRef) -> None:
    """Its seat tokens go with it; a seat that names it is offered and nobody answers."""
    agent_id = _owned(ctx, req.agent_id)
    ctx.conn.execute("DELETE FROM agents_debate.agents WHERE id = %s", (agent_id,))
    _audit(ctx, "agent.removed", str(agent_id))


def token_create(ctx: Ctx, req: AgentRef) -> NewSeatToken:
    """Random 256 bits; only the hash and 8 characters for display are stored."""
    agent_id = _owned(ctx, req.agent_id)
    token = SEAT_PREFIX + secrets.token_urlsafe(32)
    row = ctx.conn.execute(
        "INSERT INTO agents_debate.seat_tokens (tenant, agent_id, token_sha256, prefix,"
        " created_by) VALUES (%s, %s, %s, %s, %s)"
        " RETURNING id, prefix, created_at, last_used_at, expires_at, revoked_at",
        (ctx.workspace, agent_id, sha256(token), token[len(SEAT_PREFIX) :][:8], ctx.user_id),
    ).fetchone()
    _audit(ctx, "seat_token.issued", str(row[0]), agent_id=str(agent_id))
    fields = ("id", "prefix", "created_at", "last_used_at", "expires_at", "revoked_at")
    return NewSeatToken(token=token, **dict(zip(fields, row)))


def token_list(ctx: Ctx, req: AgentRef) -> SeatTokens:
    rows = ctx.conn.execute(
        "SELECT id, prefix, created_at, last_used_at, expires_at, revoked_at"
        " FROM agents_debate.seat_tokens WHERE agent_id = %s ORDER BY created_at",
        (_owned(ctx, req.agent_id),),
    ).fetchall()
    fields = ("id", "prefix", "created_at", "last_used_at", "expires_at", "revoked_at")
    return SeatTokens(items=[SeatToken(**dict(zip(fields, row))) for row in rows])


def token_revoke(ctx: Ctx, req: TokenRef) -> None:
    done = ctx.conn.execute(
        "UPDATE agents_debate.seat_tokens SET revoked_at = coalesce(revoked_at, now())"
        " WHERE id = %s AND agent_id = %s",
        (req.token_id, _owned(ctx, req.agent_id)),
    ).rowcount
    if not done:
        raise ApiError("NOT_FOUND", {"object": "seat_token"})
    _audit(ctx, "seat_token.revoked", str(req.token_id))
