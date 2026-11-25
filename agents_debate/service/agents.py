"""Registered agents, of kind ``connected`` with their seat tokens (design 11 section 9.3; B5)
and of kind ``a2a`` (section 9.2; B23).

A connected agent is an agent CLI on a member's own machine that pulls its turns. The member
registers it, then mints a seat token for the ``agents-debate seat`` process there. A token
starts with ``sk_ad_seat_``, is shown once, is stored as its SHA-256 only, and opens nothing but
``turns.next``, ``turns.submit`` and ``turns.decline`` (``context.seat``). An agent is named by
its id or by its name in the workspace; a name may not look like an id. Each act writes one
``audit_log`` row (design 12 section 8).

An a2a agent is a remote A2A 1.0 server; only a workspace owner registers one. Registration
fetches its Agent Card, pins the card's SHA-256 and its HTTP+JSON interface, and stores the
credential sealed with ``AD_SECRET_KEY`` through a definer; it is never returned. The agent is
``unverified`` until ``agents.check`` gets a reply to one probe turn; a card that changed since
it was pinned makes it ``unverified`` again until an owner accepts it with ``accept_card``.
"""

from __future__ import annotations

import hashlib
import json
import re
import secrets
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

from ..errors import ApiError
from .card import card_changed
from .context import Ctx
from .debates import Strict, Text

SEAT_PREFIX = "sk_ad_seat_"
COLUMNS = (
    "id, name, kind, owner_user_id, status, last_seen_at, created_at, last_error_code, card_url,"
    " interface_url, card_sha256"
)
#: A2A failures the API names as they are; the rest of a refused card fetch is unreachable.
CARD_CODES = ("AGENT_CARD_INVALID", "AGENT_PROTOCOL_UNSUPPORTED", "INTERNAL_ERROR")
#: The pinned card: what registration and ``accept_card`` write.
PINNED = ("card_url", "interface_url", "protocol_binding", "protocol_version", "card",
          "card_sha256", "auth_scheme", "auth_header")  # fmt: skip


class AgentRequest(Strict):
    name: Text = Field(min_length=1, max_length=80, pattern=r"^[^\s/]+$")
    kind: Literal["connected", "a2a"] = "connected"
    card_url: Text | None = Field(None, min_length=1, max_length=2048)  # a2a only
    credential: SecretStr | None = Field(
        None, min_length=1, max_length=4096
    )  # a2a only, never echoed

    @model_validator(mode="after")
    def _a2a_fields(self) -> "AgentRequest":
        if (self.card_url is not None) != (self.kind == "a2a"):
            raise ValueError("an a2a agent, and only an a2a agent, has a card_url")
        if self.credential is not None and self.kind != "a2a":
            raise ValueError("only an a2a agent has a credential")
        return self

    @field_validator("credential")
    @classmethod
    def _header_value(cls, credential: SecretStr | None) -> SecretStr | None:
        """Sent as an HTTP header value: visible ASCII only, so a pasted line break or a
        character HTTP cannot carry is refused here, not as a failed turn later (W9-06)."""
        if credential is not None and not re.fullmatch(
            r"[\x21-\x7e]+", credential.get_secret_value()
        ):
            raise ValueError("a credential is visible ASCII characters only")
        return credential

    @field_validator("name")
    @classmethod
    def _not_an_id(cls, name: str) -> str:
        """``find`` takes an id or a name: a name shaped like an id could stand for another
        agent (W5-05). The name goes into a command another member pastes into a terminal, so a
        control character (a terminal escape) or a leading ``-`` (read as an option) is refused
        (W6-04)."""
        if name.startswith("-") or not name.isprintable():
            raise ValueError("an agent name may not start with '-' or hold a control character")
        try:
            UUID(name)
        except ValueError:
            return name
        raise ValueError("an agent name may not look like an agent id")


class AgentRef(Strict):
    agent_id: Text = Field(min_length=1, max_length=80)  # the id or the name


class CheckRequest(AgentRef):
    accept_card: bool = False  # trust a card that changed since it was pinned (owner, not MCP)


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
    last_error_code: str | None = None
    card_url: str | None = None  # a2a: where its card is read
    interface_url: str | None = None  # a2a: where its turns go; the seat is external
    card_sha256: str | None = None  # a2a: the pinned card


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


#: Row locks ``find`` can take on the agent it names, held until the transaction ends.
LOCKS = {"update": "FOR UPDATE", "key_share": "FOR KEY SHARE"}


def find(
    ctx: Ctx,
    ref: str,
    kind: str | None = None,
    *,
    lock: Literal["update", "key_share"] | None = None,
) -> tuple[UUID, str, str]:
    """``(id, owner, name)`` of the workspace's agent named ``ref`` (an id or a name), of
    ``kind`` when one is given. ``lock="update"`` is taken by ``remove`` and ``key_share`` by
    the writer of a seat that names the agent: the two exclude each other, so a seat written in
    the same instant as a removal waits for it and then finds no agent (NEW-259)."""
    row = ctx.conn.execute(
        "SELECT id, owner_user_id, name, kind FROM agents_debate.agents"
        f" WHERE name = %s OR id::text = %s{(' ' + LOCKS[lock]) if lock else ''}",
        (ref, ref),
    ).fetchone()
    if row is None or kind not in (None, row[3]):
        raise ApiError("NOT_FOUND", {"object": "agent"})
    return row[0], row[1], row[2]


def _owned(ctx: Ctx, ref: str, *, lock: Literal["update", "key_share"] | None = None) -> UUID:
    """The agent's owner, or a workspace owner, may act on it."""
    agent_id, owner, _ = find(ctx, ref, lock=lock)
    if owner != ctx.user_id and ctx.role != "owner":
        raise ApiError("OWNER_REQUIRED")
    return agent_id


def _agent(ctx: Ctx, where: str, value: object) -> Agent:
    row = ctx.conn.execute(
        f"SELECT {COLUMNS} FROM agents_debate.agents WHERE {where}", (value,)
    ).fetchone()
    return Agent(**dict(zip(COLUMNS.split(", "), row)))


def card_error(exc: Exception) -> ApiError:
    code = getattr(exc, "code", "")
    return ApiError(code if code in CARD_CODES else "AGENT_UNREACHABLE",
                    {"reason": getattr(exc, "reason", "") or code})  # fmt: skip


def pinned_card(card_url: str) -> dict:
    """The card at ``card_url`` (fetched, at most 5 s) as the ``PINNED`` columns. A card of the
    wrong shape, or one the ``card`` column cannot hold, is ``AGENT_CARD_INVALID``."""
    from ..providers import a2a

    try:
        fetched, digest = a2a.fetch_card(card_url)
        text = json.dumps(fetched, ensure_ascii=False, allow_nan=False)  # as jsonb prints it
        if "\\u0000" in text or len(text.encode()) > a2a.MAX_BYTES:  # jsonb or its CHECK refuse
            raise ValueError
        return {"card_url": card_url, "card": text, "card_sha256": digest} | a2a.pin(
            fetched, card_url
        )
    except a2a.A2AError as exc:
        raise card_error(exc) from None
    except (AttributeError, TypeError, ValueError):
        raise ApiError("AGENT_CARD_INVALID", {"reason": "shape"}) from None


def register(ctx: Ctx, req: AgentRequest) -> Agent:
    """A connected agent for any member; an a2a agent for a workspace owner, its card fetched
    and pinned between two short transactions (none is open while the card host answers) and
    its credential sealed."""
    from .. import db
    from ..providers import a2a

    assert ctx.workspace is not None
    card: dict = {}
    sealed = None
    if req.kind == "a2a":
        with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
            pass
        ctx.conn = None
        if ctx.role != "owner":
            raise ApiError("OWNER_REQUIRED")
        assert req.card_url is not None
        if req.credential is not None:
            try:
                sealed = a2a.seal(req.credential.get_secret_value())
            except a2a.A2AError as exc:
                raise card_error(exc) from None
        card = pinned_card(a2a.card_url_of(req.card_url))
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        if req.kind == "a2a" and ctx.role != "owner":  # no longer an owner meanwhile
            raise ApiError("OWNER_REQUIRED")
        return _insert(ctx, req, card, sealed)


def _insert(ctx: Ctx, req: AgentRequest, card: dict, sealed: bytes | None) -> Agent:
    row = ctx.conn.execute(
        "INSERT INTO agents_debate.agents (tenant, name, kind, owner_user_id, created_by,"
        f" {', '.join(PINNED)}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s,"
        " %s) ON CONFLICT (tenant, name) DO NOTHING RETURNING id",
        (ctx.workspace, req.name, req.kind, ctx.user_id, ctx.user_id,
         *(card.get(name) for name in PINNED)),
    ).fetchone()  # fmt: skip
    if row is None:
        raise ApiError("CONFLICT", {"object": "agent", "name": req.name})
    _audit(ctx, "agent.registered", str(row[0]), kind=req.kind)
    if sealed is not None:
        ctx.conn.execute("SELECT agents_debate.ad_store_agent_credential(%s, %s)", (row[0], sealed))
        _audit(ctx, "agent.credential_stored", str(row[0]))
    return _agent(ctx, "id = %s", row[0])


def check(ctx: Ctx, req: CheckRequest) -> Agent:
    """One probe turn to an a2a agent: a text reply within 60 s makes it ``healthy``. The card
    is fetched again first; one that changed since it was pinned makes the agent
    ``unverified`` (``AGENT_NOT_VERIFIED``) unless a workspace owner accepts it with
    ``accept_card``, which pins it again. No transaction is held while the network answers.
    The refusal's details are ``CardChanged`` (``card.py``): both cards, so a person can compare
    them before accepting. A probe that sends the stored credential is the agent's registrant's
    or a workspace owner's (ruling F45): anyone else has the card compared, then
    ``OWNER_REQUIRED``."""
    import psycopg  # not at import: the CLI's tree loads this module without a driver

    from .. import db
    from ..providers import a2a

    assert ctx.workspace is not None
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        agent_id = find(ctx, req.agent_id, "a2a")[0]
        row = ctx.conn.execute(
            "SELECT card_url, card_sha256, card, interface_url FROM agents_debate.agents"
            " WHERE id = %s",
            (agent_id,),
        ).fetchone()
        try:
            with ctx.conn.transaction():  # the definer refuses (F45): this savepoint ends
                sealed = ctx.conn.execute(
                    "SELECT agents_debate.ad_agent_credential(%s)", (agent_id,)
                ).fetchone()[0]
            refused = False
        except psycopg.errors.InsufficientPrivilege:
            sealed, refused = None, True
    ctx.conn = None
    if req.accept_card and ctx.role != "owner":
        raise ApiError("OWNER_REQUIRED")
    card = pinned_card(row[0])
    changed = card["card_sha256"] != row[1]
    if changed and not req.accept_card:
        _after_check(ctx, agent_id, "unverified", "AGENT_NOT_VERIFIED")
        raise ApiError(
            "AGENT_NOT_VERIFIED", card_changed(row[2], row[3], card).model_dump(mode="json")
        )
    if refused:
        raise ApiError("OWNER_REQUIRED")
    try:
        credential = a2a.unseal(sealed) if sealed is not None else None
        remote = a2a.Remote(card["interface_url"], card["auth_scheme"], card["auth_header"],
                            credential)  # fmt: skip
        ok, code = a2a.probe(remote)
    except a2a.A2AError as exc:
        if exc.code == "INTERNAL_ERROR":  # no AD_SECRET_KEY here
            raise card_error(exc) from None
        ok, code = False, exc.code
    agent = _after_check(ctx, agent_id, "healthy" if ok else "unhealthy", code or None,
                         card if changed else None)  # fmt: skip
    if not ok:
        raise ApiError("AGENT_UNREACHABLE", {"reason": code})
    return agent


def _after_check(
    ctx: Ctx, agent_id: UUID, status: str, code: str | None, card: dict | None = None
) -> Agent:
    """Store a check's outcome (and an accepted card) in a short transaction of its own."""
    from .. import db

    assert ctx.workspace is not None
    names = PINNED if card else ()
    sets = "".join(f", {name} = %s" + ("::jsonb" if name == "card" else "") for name in names)
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        ctx.conn.execute(
            "UPDATE agents_debate.agents SET status = %s, last_error_code = %s,"
            f" last_seen_at = CASE WHEN %s::text = 'healthy' THEN now() ELSE last_seen_at END{sets}"
            " WHERE id = %s",
            (status, code, status, *((card or {})[name] for name in names), agent_id),
        )
        if card:
            _audit(ctx, "agent.card_accepted", str(agent_id), card_sha256=card["card_sha256"])
        return _agent(ctx, "id = %s", agent_id)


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
    """Its seat tokens go with it. Refused with ``AGENT_IN_USE`` while it holds a seat in a
    debate that has not ended; ``details.debates`` lists them (design 33 section 7.10). The
    agent's row is held from the lookup to the end of the transaction, so the seat check and
    the removal see one state: a seat written meanwhile waits on the row (``find``) and then
    finds no agent."""
    agent_id = _owned(ctx, req.agent_id, lock="update")
    seated = ctx.conn.execute(
        "SELECT DISTINCT d.id, d.title, d.topic, d.status, d.created_at"
        " FROM agents_debate.seats s JOIN agents_debate.debates d ON d.id = s.debate_id"
        " WHERE s.agent_id = %s AND d.status IN ('draft', 'queued', 'running', 'paused')"
        " ORDER BY d.created_at DESC LIMIT 20",
        (agent_id,),
    ).fetchall()
    if seated:
        debates = [{"id": str(r[0]), "title": r[1] or r[2][:200], "status": r[3]} for r in seated]
        raise ApiError("AGENT_IN_USE", {"debates": debates})
    ctx.conn.execute("DELETE FROM agents_debate.agents WHERE id = %s", (agent_id,))
    _audit(ctx, "agent.removed", str(agent_id))


def token_create(ctx: Ctx, req: AgentRef) -> NewSeatToken:
    """Random 256 bits; only the hash and 8 characters for display are stored. A connected
    agent's only: an a2a agent is called by the runner and pulls nothing."""
    find(ctx, req.agent_id, "connected")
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
