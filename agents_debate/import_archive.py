"""``agents-debate import-archive PATH``: old JSON archives become ended debates (plan row 4.7).

PATH is one archive or a folder of ``debate_*.json`` (the files ``DebateExporter`` wrote before
plan row 6.5 removed it). An operator command on the API host: it writes through ``AD_DSN``, a
server secret, and whoever holds ``AD_DSN`` can gate as any user, so the membership check below
protects only against mistakes, never against the person running it. The debates are filed under
whoever holds the credential (``--api-key-stdin``, ``AGENTS_MEMORY_API_KEY`` or the saved
session), resolved through ``GET /am/v1/me``, who must belong to the workspace and becomes the
host of what is imported. Every face then lists and shows the debates.

An archive is untrusted: its text is stored as data, through parameters, and never read as
instructions. The same file imported twice into one workspace is one debate: the file's
SHA-256 sits in ``debates.meta`` and is checked under a lock before anything is written.
Each speech becomes a stored ``speech.imported`` event after one ``debate.imported`` event.
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .core.config import MAX_AGENTS, MAX_BRIEF_CHARS, MAX_TOPIC_CHARS
from .i18n import resolve_debate_language, tr
from .service.debates import LOCAL_KINDS, Seat
from .utils.archive import archive_status, parse_archive

MAX_BYTES = 20 * 1024 * 1024  # far above any real archive; a larger file is refused unread
MAX_SEATS = MAX_AGENTS + 1  # what debates.create allows: the debaters and the judge's place
MAX_RESOURCES = 50  # citations kept per speech
STATUS = {"completed": "completed", "aborted": "stopped", "error": "failed"}
STANCES = ("support", "oppose", "neutral")


@dataclass
class Archive:
    """One archive, checked and mapped to the columns of ``debates``, ``seats`` and ``events``."""

    digest: str
    topic: str
    brief: str
    language: str
    status: str
    rounds: int
    started_at: datetime | None
    ended_at: datetime | None
    seats: list[Seat]
    providers: list[str | None]  # each seat's original provider, kept in seats.meta (F30)
    verdict: dict[str, Any]  # synthesis, conclusion, blind_spots, termination: what was decided
    messages: list[dict[str, Any]] = field(default_factory=list)


def _when(value: Any) -> datetime | None:
    try:
        stamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return stamp.astimezone(UTC)  # a naive stamp was written in the host's local time


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _seat(agent: dict) -> Seat:
    """A seat from ``config.agents`` (provider, model) or the older ``agents`` list."""
    provider = agent.get("provider")
    kind = "human" if agent.get("is_human") else "codex" if provider == "codex" else "claude_code"
    model = agent.get("model") if kind in LOCAL_KINDS else None
    return Seat.model_validate(
        {
            "name": _text(agent.get("name")),
            "stance": agent.get("stance") if agent.get("stance") in STANCES else "neutral",
            "kind": kind,
            "role": _text(agent.get("role"))[:500],  # a label; the full persona is not kept
            "model": model if isinstance(model, str) and 0 < len(model.strip()) <= 100 else None,
        }
    )


def _provider(agent: dict) -> str | None:
    """The archive's provider name (openrouter, claude_code, ...): a label, never run."""
    value = agent.get("provider")
    if agent.get("is_human") or not isinstance(value, str):
        return None
    value = "".join(c for c in value.strip() if c.isprintable())[:40]
    return value or None


def load(raw: bytes) -> Archive:
    """Check one archive; ValueError when it cannot become a debate."""
    data = parse_archive(raw)
    meta, config = data["metadata"], data.get("config") or {}
    status = STATUS.get(archive_status(meta))
    topic = _text(meta.get("topic")).strip()
    brief = _text(meta.get("description")).strip()
    if status is None or not 1 <= len(topic) <= MAX_TOPIC_CHARS or len(brief) > MAX_BRIEF_CHARS:
        raise ValueError("unsupported")
    agents = config.get("agents") if isinstance(config, dict) else None
    agents = [a for a in (agents or data.get("agents") or []) if isinstance(a, dict)]
    seats = [_seat(agent) for agent in agents]  # pydantic: a ValidationError is a ValueError
    if len(seats) > MAX_SEATS or len({seat.name for seat in seats}) != len(seats):
        raise ValueError("unsupported")
    language = config.get("language") if isinstance(config, dict) else None
    rounds = meta.get("total_rounds")
    synthesis, blind = data.get("synthesis"), data.get("blind_spots")
    verdict = {
        "synthesis": synthesis if isinstance(synthesis, dict) else None,
        "conclusion": data.get("conclusion"),  # parse_archive: a dict or None
        "blind_spots": blind if isinstance(blind, list) else [],
        "termination": data["termination"],
    }
    return Archive(
        digest=hashlib.sha256(raw).hexdigest(),
        topic=topic,
        brief=brief,
        language=resolve_debate_language(language if language in ("en", "zh") else None, topic),
        status=status,
        rounds=rounds if type(rounds) is int and rounds >= 0 else 0,
        started_at=_when(meta.get("start_time")),
        ended_at=_when(meta.get("end_time")),
        seats=seats,
        providers=[_provider(agent) for agent in agents],
        verdict=verdict,
        messages=[m for m in data["messages"] if isinstance(m, dict)],
    )


def speech(message: dict[str, Any]) -> dict[str, Any]:
    """The ``speech.imported`` payload of one archived message, its citations included."""
    text = _text(message.get("content"))
    resources = message.get("resources")
    return {
        "speaker": _text(message.get("agent")),
        "stage": _text(message.get("stage")),
        "text": text,
        "content_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "resources": (
            [r for r in resources if isinstance(r, dict)][:MAX_RESOURCES]
            if isinstance(resources, list)
            else []
        ),
    }


def store(conn: Any, workspace: str, user_id: str, item: Archive) -> tuple[str, bool]:
    """``(debate_id, created)``; inside a gated transaction, so RLS scopes every statement."""
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"{workspace}:{item.digest}",)
    )
    found = conn.execute(
        "SELECT id::text FROM agents_debate.debates WHERE meta->>'archive_sha256' = %s",
        (item.digest,),
    ).fetchone()
    if found:
        return found[0], False
    ended = item.ended_at or datetime.now(UTC)
    created = item.started_at or ended
    debate_id = conn.execute(
        "INSERT INTO agents_debate.debates (tenant, topic, brief, language, status, round,"
        " created_by, created_at, started_at, ended_at, next_seq, meta)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb) RETURNING id",
        (
            workspace, item.topic, item.brief, item.language, item.status, item.rounds, user_id,
            created, item.started_at, ended, len(item.messages) + 2,
            json.dumps({"source": "archive", "archive_sha256": item.digest}),
        ),
    ).fetchone()[0]  # fmt: skip
    seat_ids = {}
    for position, (seat, provider) in enumerate(zip(item.seats, item.providers)):
        meta = {"imported_provider": provider} if provider else {}
        seat_ids[seat.name] = conn.execute(
            "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, role,"
            " kind, model, meta) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb) RETURNING id",
            (workspace, debate_id, position, seat.name, seat.stance, seat.role, seat.kind,
             seat.model, json.dumps(meta)),
        ).fetchone()[0]  # fmt: skip
    imported = {"source": "archive", "archive_sha256": item.digest, **item.verdict}
    first = (workspace, debate_id, 1, "debate.imported", "user", user_id, None, None,
             json.dumps(imported), created)  # fmt: skip
    rows: list[tuple[Any, ...]] = [first]
    for seq, message in enumerate(item.messages, start=2):
        payload = speech(message)
        seat_id = seat_ids.get(payload["speaker"])
        round_ = message.get("round")
        rows.append((
            workspace, debate_id, seq, "speech.imported", "seat" if seat_id else "system",
            str(seat_id) if seat_id else None, round_ if type(round_) is int else None, seat_id,
            json.dumps(payload), _when(message.get("timestamp")) or ended,
        ))  # fmt: skip
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,"
            " round, seat_id, payload, created_at)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)",
            rows,
        )
    return str(debate_id), True


def archives(path: Path) -> list[Path]:
    return sorted(path.glob("debate_*.json")) if path.is_dir() else [path]


def run(path: Path, bearer: str | None, workspace: str | None, lang: str, as_json: bool) -> int:
    """Import every archive at ``path``; exit 0 when none was skipped, else 3."""
    import psycopg

    from . import db
    from .errors import ApiError
    from .identity import Platform, workspace_of

    if not bearer:
        raise ApiError("UNAUTHORIZED")
    found = archives(path)
    if not found:  # an empty run must not look like a finished migration
        print(tr("cli.import.none", lang, path=path), file=sys.stderr)
        return 3
    principal = Platform().principal(bearer, lang=lang)
    ws = workspace_of(principal, workspace or "me")
    report: dict[str, Any] = {"workspace_id": ws, "imported": [], "existing": [], "skipped": []}
    for file in found:
        try:
            if file.is_symlink() or file.stat().st_size > MAX_BYTES:
                raise OSError("not a plain archive file")
            item = load(file.read_bytes())
        except OSError:
            report["skipped"].append({"file": file.name, "reason": "unreadable"})
            continue
        except ValueError:
            report["skipped"].append({"file": file.name, "reason": "unsupported"})
            continue
        try:
            with db.tenant(ws, principal.user_id) as (conn, _role):
                debate_id, created = store(conn, ws, principal.user_id, item)
        except (psycopg.DataError, psycopg.IntegrityError):  # e.g. a NUL character in the text
            report["skipped"].append({"file": file.name, "reason": "rejected"})
            continue
        report["imported" if created else "existing"].append(
            {"file": file.name, "debate_id": debate_id}
        )
    if as_json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        for key in ("imported", "existing", "skipped"):
            for entry in report[key]:
                if "reason" in entry:
                    entry = {**entry, "reason": tr(f"cli.import.reason.{entry['reason']}", lang)}
                print(tr(f"cli.import.{key}", lang, **entry))
        counts = {key: len(report[key]) for key in ("imported", "existing", "skipped")}
        print(tr("cli.import.summary", lang, workspace=ws, **counts), file=sys.stderr)
    return 3 if report["skipped"] else 0
