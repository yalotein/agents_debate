"""``system.doctor`` and the store half of ``GET /ready`` (design 12 section 3.3).

Doctor asks AM who the caller is again, past the 30 s identity cache, so it cannot say identity
ok while memory is down: cause ``identity_unavailable`` or AM's own code in lower case. It also
repeats the memory handshake with the caller's bearer (design 12 section 9.9): cause
``memory_unavailable``, ``memory_contract_mismatch``, or AM's own code in lower case.

Readiness fails closed: as ``ad_app``, ``row_security_active('agents_debate.debates')`` must be
true and the role must be neither a superuser nor BYPASSRLS; every packaged migration must be
applied. Each check names its cause (``store_unavailable``, ``schema_behind``, ``rls_unbound``).
"""

from __future__ import annotations

import os
from datetime import datetime
from urllib.parse import urlsplit

from pydantic import BaseModel

from .. import __version__
from ..errors import ApiError
from .context import Ctx

RUNNER_WINDOW_S = 60  # a runner heartbeats every 15 s (runner/drive.py)
RUNNER_KINDS = ("claude_code", "codex", "a2a")


class DoctorRequest(BaseModel):
    pass


class Check(BaseModel):
    name: str
    ok: bool
    cause: str | None = None


class RunnerKindStatus(BaseModel):
    kind: str
    enabled: bool
    online: int
    last_seen_at: datetime | None = None


class RunnersStatus(BaseModel):
    online: int
    kinds: list[str]
    last_seen_at: datetime | None = None
    by_kind: dict[str, RunnerKindStatus]


class MemoryStatus(BaseModel):
    ok: bool
    cause: str | None = None
    contract_tools: int
    handshake_ok: bool
    public_url: str | None = None


class RemoteProtocolStatus(BaseModel):
    protocol: str
    version: str
    binding: str
    egress_guard: bool
    allow_loopback: bool
    credential_sealing_configured: bool
    runners_online: int


class BridgeStatus(BaseModel):
    """Chat bridge capability by channel and mode, and nothing about the bridge's settings: the
    debate server never holds them (design 50 section 3.3), so it cannot say whether they are
    present. Whether a bridge is running is the bridge's to tell (ruling needed, 35 B10)."""

    channels: list[str]
    mode: str


class DoctorReport(BaseModel):
    ok: bool
    version: str
    user_id: str
    checks: list[Check]
    runners: RunnersStatus
    memory: MemoryStatus
    remote_protocol: RemoteProtocolStatus
    bridges: BridgeStatus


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


def identity_check(ctx: Ctx) -> Check:
    """AM answers ``/me`` for the caller now, not from the principal cache."""
    assert ctx.bearer is not None
    try:
        ctx.platform.call("GET", "/me", bearer=ctx.bearer, lang=ctx.lang)
    except ApiError as exc:
        return Check(name="identity", ok=False, cause=exc.code.lower())
    return Check(name="identity", ok=True)


def memory_check(ctx: Ctx) -> Check:
    """The memory front door answers the caller and speaks ``MEMORY_CONTRACT``."""
    from ..memory import front_door

    assert ctx.bearer is not None
    try:
        front_door(ctx.platform).handshake(ctx.bearer, lang=ctx.lang, fresh=True)
    except ApiError as exc:
        return Check(name="memory", ok=False, cause=exc.code.lower())
    return Check(name="memory", ok=True)


def _secret_key_ok() -> bool:
    """Whether ``AD_SECRET_KEY`` is a valid Fernet key for sealing A2A credentials."""
    from ..providers import a2a

    try:
        a2a.fernet()
    except (a2a.A2AError, ImportError):
        return False
    return True


def public_memory_url() -> str | None:
    """Validated ``AD_MEMORY_PUBLIC_URL`` for the Workbench link (ruling F60), or None: only http
    or https with a host and a real port, and never user information. That is a credential, and
    ``GET /ad/v1/meta`` needs none, so it publishes none."""
    raw = os.environ.get("AD_MEMORY_PUBLIC_URL", "").strip().rstrip("/")
    if not raw:
        return None
    parts = urlsplit(raw)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    if parts.username is not None or parts.password is not None:
        return None
    try:
        parts.port  # a port that is not one is refused, not published for a reader to trip on
    except ValueError:
        return None
    return raw


_public_memory_url = public_memory_url


def runner_rows(window_s: int = RUNNER_WINDOW_S) -> list[tuple]:
    """The rows of ``ad_runners`` (kinds, version, started_at, last_seen_at; no hostnames or
    ids), or none when the store does not answer: a caller that reads them fails closed."""
    import psycopg

    from .. import db

    try:
        with db.connect() as conn:
            return conn.execute(
                "SELECT kinds, version, started_at, last_seen_at"
                " FROM agents_debate.ad_runners(%s)",
                (window_s,),
            ).fetchall()
    except (ApiError, psycopg.Error):
        return []


def kind_offered(kind: str) -> bool:
    """Whether a live runner offers ``kind`` (ruling F98). A runner offers ``codex`` only where
    ``AD_ENABLE_CODEX=1`` is set and its Codex read canary printed REFUSED on its host (ruling
    F35), so this is that verdict as the service can read it: the service holds no agent CLI
    login and asks no CLI (design 10)."""
    return any(kind in (row[0] or ()) for row in runner_rows())


def runners_status(window_s: int = RUNNER_WINDOW_S) -> RunnersStatus:
    """Online runners seen via ``ad_runners`` (no hostnames or ids); empty when store is down."""
    rows = runner_rows(window_s)
    enabled = {
        "claude_code": True,
        # The service takes a codex seat only while a live runner offers the kind, which one does
        # only where its Codex read canary printed REFUSED (rulings F35, F98): the report says
        # what the service does, whatever AD_ENABLE_CODEX is (TRUTH-1, CRITIC-2).
        "codex": any("codex" in (r[0] or ()) for r in rows),
        "a2a": _secret_key_ok(),
    }
    by_kind: dict[str, RunnerKindStatus] = {}
    for kind in RUNNER_KINDS:
        matching = [r for r in rows if kind in (r[0] or ())]
        by_kind[kind] = RunnerKindStatus(
            kind=kind,
            enabled=enabled[kind],
            online=len(matching),
            last_seen_at=max((r[3] for r in matching if r[3] is not None), default=None),
        )
    kinds = sorted({k for r in rows for k in (r[0] or ())})
    last_seen = max((r[3] for r in rows if r[3] is not None), default=None)
    return RunnersStatus(online=len(rows), kinds=kinds, last_seen_at=last_seen, by_kind=by_kind)


def memory_status(check: Check) -> MemoryStatus:
    """Structured memory front-door status & version handshake from ``memory_check``."""
    from ..memory import MEMORY_CONTRACT

    return MemoryStatus(
        ok=check.ok,
        cause=check.cause,
        contract_tools=len(MEMORY_CONTRACT),
        handshake_ok=check.ok,
        public_url=_public_memory_url(),
    )


def remote_protocol_status(runners: RunnersStatus) -> RemoteProtocolStatus:
    """A2A 1.0 HTTP+JSON protocol status, egress guard, sealing and A2A runner count."""
    from ..providers import a2a

    return RemoteProtocolStatus(
        protocol=f"a2a/{a2a.VERSION} HTTP+JSON",
        version=a2a.VERSION,
        binding="HTTP+JSON",
        egress_guard=True,
        allow_loopback=a2a.allow_loopback(),
        credential_sealing_configured=_secret_key_ok(),
        runners_online=runners.by_kind["a2a"].online,
    )


def bridge_status() -> BridgeStatus:
    """Chat bridge capability (ruling 35 B10, F65): API-client bridges with workspace bindings.
    This server's environment is not read: it holds no Feishu setting, and a check of it would
    only invite the settings here (design 50 section 3.3)."""
    return BridgeStatus(channels=["feishu"], mode="api_client")


def doctor(ctx: Ctx, req: DoctorRequest) -> DoctorReport:
    mem = memory_check(ctx)
    checks = [identity_check(ctx), *store_checks(), mem]
    runners = runners_status()
    return DoctorReport(
        ok=all(check.ok for check in checks),
        version=__version__,
        user_id=ctx.user_id,
        checks=checks,
        runners=runners,
        memory=memory_status(mem),
        remote_protocol=remote_protocol_status(runners),
        bridges=bridge_status(),
    )
