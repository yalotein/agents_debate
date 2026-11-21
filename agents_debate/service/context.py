"""Who is calling, in which workspace, in which transaction (design 10 section 2).

``run`` is the one door every face uses: bearer to principal through ``GET /am/v1/me``, the
workspace from the path (``me`` = the caller's own), then the database gate in one transaction
for a capability that touches debate rows. Nothing here imports a web framework or a database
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


@dataclass
class Ctx:
    """One call: the principal, the reader language, and for scoped calls the transaction."""

    principal: Principal
    lang: str
    request_id: str
    workspace: str | None = None
    role: str | None = None  # the workspace role from the gate: owner or member
    conn: Any = None  # psycopg.Connection inside db.tenant()

    @property
    def user_id(self) -> str:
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
) -> BaseModel | None:
    """Do one capability for the holder of ``bearer``; raises ApiError on any refusal."""
    from .. import db
    from ..identity import workspace_of

    if not bearer:
        raise ApiError("UNAUTHORIZED")
    principal = platform.principal(bearer, lang=lang)
    if cap.permission not in SCOPED:
        return cap.fn(Ctx(principal, lang, request_id), req)
    tenant = workspace_of(principal, workspace or "me")
    with db.tenant(tenant, principal.user_id) as (conn, role):
        return cap.fn(Ctx(principal, lang, request_id, tenant, role, conn), req)
