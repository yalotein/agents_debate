"""Who is calling, in which workspace, in which transaction (design 10 section 2).

``run`` is the one door every face uses: bearer to principal through ``GET /am/v1/me``, the
workspace from the path (``me`` = the caller's own), then the database gate in one transaction
for a capability that touches debate rows. A public capability (sign-in, the mailed links)
needs no caller; ``run`` opens no transaction for an identity pass-through, because
agents_memory checks the caller and the membership itself. Two touch the store on their own:
``members.list``, whose answer is cached for 30 s, passes the store gate on every call, so a
member removed behind this process's back is refused before the cached roster can answer; and
``members.remove`` frees the human seats of whoever goes, in a transaction it opens itself
before or after its call to agents_memory and never while it waits. A known credential is
counted against the capability's rate limit (``live.RATES``, B14) on every face. A seat token
(``sk_ad_seat_``, B5) is AD's own: it is looked up in the store, never sent to agents_memory,
opens only the three turn capabilities, and runs as its agent's owner, whose live membership the
gate checks on every use.
Nothing here imports a web framework or a database driver at module level, so the CLI imports
the registry without the server extra.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from ..errors import ApiError

if TYPE_CHECKING:
    from ..identity import Platform, Principal
    from .registry import Cap

#: Permissions that need the workspace gate; the rest only need a signed-in caller.
SCOPED = frozenset({"member", "participant", "host", "owner", "seat_holder"})
#: Capabilities that open their own short transactions: a long poll, an A2A probe turn, an
#: Agent Card fetch or a publish to memory holds none while it waits.
OWN_TRANSACTIONS = frozenset(
    {"events.list", "turns.next", "agents.check", "agents.register", "memory.publish"}
)
#: Pass-throughs that still pass the store gate. ``members.list`` answers from a 30 s cache that
#: only a change made through this process drops (NEW-254); the gate is what refuses a member
#: removed any other way, live, before the cached roster can answer. The gate's transaction is
#: closed before the roster is asked for: ``run`` holds none while the capability waits.
GATED_PASS_THROUGH = frozenset({"members.list"})
SEAT_PREFIX = "sk_ad_seat_"
#: The only capabilities a seat token opens (B5, design 12 section 2).
TURN_CAPS = frozenset({"turns.next", "turns.submit", "turns.decline"})


@dataclass
class Ctx:
    """One call: the principal, the reader language, and for scoped calls the transaction."""

    principal: Principal | None  # None only for a public capability
    lang: str
    request_id: str
    platform: Platform  # agents_memory, for the identity pass-throughs
    workspace: str | None = None
    role: str | None = None  # the workspace role from the gate: owner or member
    conn: Any = None  # psycopg.Connection inside db.tenant()
    bearer: str | None = None
    client_ip: str | None = None  # AM counts sign-in failures per client address
    agent_id: Any = None  # set for a seat token: the one agent it speaks for
    sender: str | None = None  # a bridge speaks for a bound person: their shown name
    channel: str | None = None  # and the chat it came from (``bridges.act_for``)
    bridge: str | None = None  # and the bridge account that spoke for them

    @property
    def user_id(self) -> str:
        assert self.principal is not None
        return self.principal.user_id

    def require_host(self, created_by: str) -> None:
        """Host = the debate's creator or an owner of its workspace (design 10 section 6)."""
        if created_by != self.user_id and self.role != "owner":
            raise ApiError("HOST_REQUIRED")


def run(
    cap: Cap,
    req: BaseModel,
    *,
    platform: Platform,
    bearer: str | None,
    workspace: str | None,
    lang: str,
    request_id: str,
    client_ip: str | None = None,
    sender: str | None = None,
) -> BaseModel | None:
    """Do one capability for the holder of ``bearer``; raises ApiError on any refusal.
    ``sender``: a bridge speaks for a bound chat sender (``bridges.act_for``)."""
    from .. import db
    from ..web_session import PASS_THROUGH

    ctx = Ctx(None, lang, request_id, platform, client_ip=client_ip)
    if cap.permission == "public":
        return cap.fn(ctx, req)
    if bearer and bearer.startswith(SEAT_PREFIX):
        seat(cap, ctx, bearer, workspace)
    else:
        enter(cap, ctx, bearer, workspace)
    if sender is not None:
        from .bridges import act_for

        act_for(cap.id, ctx, sender)
    if cap.permission not in SCOPED:
        return cap.fn(ctx, req)
    assert ctx.workspace is not None and ctx.principal is not None
    if cap.id in PASS_THROUGH and cap.id not in GATED_PASS_THROUGH:
        return cap.fn(ctx, req)  # agents_memory checks the caller and the membership itself
    if cap.id in OWN_TRANSACTIONS:
        return cap.fn(ctx, req)  # a capability that waits holds no transaction
    if cap.id in GATED_PASS_THROUGH:
        # The gate is a transaction of its own, closed before the capability waits on agents_memory
        # (the rule at OWN_TRANSACTIONS): the roster read uses neither the connection nor the role.
        with db.tenant(ctx.workspace, ctx.principal.user_id):
            pass
        return cap.fn(ctx, req)
    with db.tenant(ctx.workspace, ctx.principal.user_id) as (ctx.conn, ctx.role):
        return cap.fn(ctx, req)


def enter(cap: Cap, ctx: Ctx, bearer: str | None, workspace: str | None) -> None:
    """The caller of a capability that is not public: who, within its rate limit, and for a
    scoped capability the workspace the path names."""
    from ..identity import workspace_of
    from .live import LIMITS

    if not bearer:
        raise ApiError("UNAUTHORIZED")
    principal = ctx.platform.principal(bearer, lang=ctx.lang, client_ip=ctx.client_ip)
    ctx.principal, ctx.bearer = principal, bearer
    LIMITS.check(cap.id, bearer)  # counted for known credentials only, so the table stays small
    if cap.permission in SCOPED:
        ctx.workspace = workspace_of(principal, workspace or "me")


def refuse_seat(bearer: str) -> None:
    """A seat token sent where it opens nothing: audited (one row a minute), then refused."""
    from .. import db

    try:
        db.seat_token(_digest(bearer), False)
    except ApiError:
        pass  # no store: refused all the same
    raise ApiError("UNAUTHORIZED")


def seat_token(bearer: str) -> tuple | None:
    """``(agent, workspace, owner)`` of a live seat token, or None (also when there is no store)."""
    from .. import db

    try:
        return db.seat_token(_digest(bearer), True)
    except ApiError:
        return None


def _digest(bearer: str) -> str:
    import hashlib

    return hashlib.sha256(bearer.encode()).hexdigest()


def seat(cap: Cap, ctx: Ctx, bearer: str, workspace: str | None) -> None:
    """A seat token: its agent, workspace and owner, or ``UNAUTHORIZED`` for anything else."""
    from ..identity import Principal
    from .live import LIMITS

    if cap.id not in TURN_CAPS:
        refuse_seat(bearer)
    found = seat_token(bearer)
    if found is None:
        raise ApiError("UNAUTHORIZED")
    agent_id, tenant, owner = found
    if workspace not in (None, "me", tenant):
        raise ApiError("WORKSPACE_NOT_AVAILABLE")
    LIMITS.check(cap.id, bearer)
    ctx.principal = Principal(owner, None, "seat_token", None, None, None)
    ctx.workspace, ctx.bearer, ctx.agent_id = tenant, bearer, agent_id
