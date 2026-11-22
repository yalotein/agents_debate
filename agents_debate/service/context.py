"""Who is calling, in which workspace, in which transaction (design 10 section 2).

``run`` is the one door every face uses: bearer to principal through ``GET /am/v1/me``, the
workspace from the path (``me`` = the caller's own), then the database gate in one transaction
for a capability that touches debate rows. A public capability (sign-in, the mailed links)
needs no caller; an identity pass-through never opens AD's store, because agents_memory checks
the caller and the membership itself. A known credential is counted against the capability's
rate limit (``live.RATES``, B14) on every face. Nothing here imports a web framework or a database
driver at module level, so the CLI imports the registry without the server extra.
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
#: Capabilities that open their own short transactions: a long poll holds none while it waits.
OWN_TRANSACTIONS = frozenset({"events.list"})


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
) -> BaseModel | None:
    """Do one capability for the holder of ``bearer``; raises ApiError on any refusal."""
    from .. import db
    from ..web_session import PASS_THROUGH

    ctx = Ctx(None, lang, request_id, platform, client_ip=client_ip)
    if cap.permission == "public":
        return cap.fn(ctx, req)
    enter(cap, ctx, bearer, workspace)
    if cap.permission not in SCOPED or cap.id in PASS_THROUGH or cap.id in OWN_TRANSACTIONS:
        return cap.fn(ctx, req)
    assert ctx.workspace is not None and ctx.principal is not None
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
