"""``system.doctor`` and the store half of ``GET /ready`` (design 12 section 3.3).

Readiness fails closed: as ``ad_app``, ``row_security_active('agents_debate.debates')`` must be
true and the role must be neither a superuser nor BYPASSRLS; every packaged migration must be
applied. Each check names its cause (``store_unavailable``, ``schema_behind``, ``rls_unbound``).
"""

from __future__ import annotations

from pydantic import BaseModel

from .. import __version__
from ..errors import ApiError
from .context import Ctx


class DoctorRequest(BaseModel):
    pass


class Check(BaseModel):
    name: str
    ok: bool
    cause: str | None = None


class DoctorReport(BaseModel):
    ok: bool
    version: str
    user_id: str
    checks: list[Check]


def store_checks() -> list[Check]:
    """Database reachable, schema current, row-level security binding the API's role."""
    import psycopg

    from .. import db
    from ..migrate import SCHEMA, discover

    try:
        with db.connect() as conn:
            row = conn.execute(
                "SELECT row_security_active('agents_debate.debates'), rolsuper, rolbypassrls,"
                " obj_description(%s::regnamespace, 'pg_namespace')"
                " FROM pg_roles WHERE rolname = current_user",
                (SCHEMA,),
            ).fetchone()
    except ApiError:
        return [Check(name="database", ok=False, cause="store_unavailable")]
    except psycopg.Error:  # a missing table: not the schema this version needs
        return [
            Check(name="database", ok=True),
            Check(name="schema", ok=False, cause="schema_behind"),
        ]
    assert row is not None
    current = row[3] == max(discover())
    bound = row[0] and not row[1] and not row[2]
    return [
        Check(name="database", ok=True),
        Check(name="schema", ok=current, cause=None if current else "schema_behind"),
        Check(name="rls", ok=bool(bound), cause=None if bound else "rls_unbound"),
    ]


def doctor(ctx: Ctx, req: DoctorRequest) -> DoctorReport:
    """The caller was just resolved through agents_memory, so identity is up."""
    checks = [Check(name="identity", ok=True), *store_checks()]
    return DoctorReport(
        ok=all(check.ok for check in checks),
        version=__version__,
        user_id=ctx.user_id,
        checks=checks,
    )
