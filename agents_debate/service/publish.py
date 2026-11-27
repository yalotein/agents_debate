"""``memory.publish``: Debate Record v1 (design 12 sections 9.3 to 9.7; plan row 8.3; ruling D3).

A host publishes an ended debate to agents_memory with the host's own bearer, through the front
door: one investigation per debate (its id is the debate id, its title the topic), then one call
per item of the stored result document ``debate-result/1``, in the claim states of the ledger:

- an ``agreed`` claim is a ``decided`` finding; a ``contested`` or ``unanswered`` one an ``open``
  finding; a ``conceded`` one a ruled-out direction; a claim still ``open`` that another seat
  examined is an ``open`` finding too (written with the ``contested`` group), and one no other
  seat ever replied to is not written (its ``unexamined_claim`` blind spot is; ADENG-21);
- an unanswered question and each blind spot are ``open`` findings;
- each source of a written claim is its provenance, ``support`` or ``contradict``;
- the verdict only when the judge's synthesis is ``decided`` (never a template).

Each finding's ``summary`` carries the label recall reads back (``[A1 agreed] Lin (support):
...``). The reason of a concession (``record_ruled_out``) is in the debate's language, from the
catalogue's ``publish.reason.*`` (I-067). Text a person wrote (a ``human`` seat's claims and
questions, the room's questions and flags, and anything quoting them) is left out unless
``include`` has ``human_text``; the verdict and the judge's own blind spots count as quoting when
the debate had a human seat. ``human_text`` only adds to the groups named: alone it is
``VALIDATION_ERROR``.

Idempotent: each call has a fixed key ``ad:<id>:...``, and the document is written once when the
debate ends, so a retry sends the same content. The first host to publish owns it (a
compare-and-set on ``debates.meta`` that also fixes ``include``: a retry naming other groups is
``CONFLICT``); another host gets ``CONFLICT`` naming the publisher. A failed attempt saves how
many calls AM acknowledged and a retry resumes after them, so AM's per-credential limit (50 a
minute by default) only slows a long record down: its ``RATE_LIMITED`` comes back with
``retry_after`` and how many calls are ``done`` of all ``calls``. When every call is done the
``memory.published`` event and audit row are written, and later calls return that
:class:`Publication` without writing. No database transaction is open while AM is called. No
process holds a stored memory credential (E5), so nothing publishes on its own.
"""

from __future__ import annotations

import json
from collections.abc import Collection
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from ..errors import AmError, ApiError
from ..i18n import tr
from ..protocol.result import ClaimItem, Document, Publication, PublishedCounts
from .context import Ctx
from .debates import DebateRef, _append_event

Include = Literal[
    "agreed", "contested", "unanswered", "conceded", "open_questions", "blind_spots", "evidence",
    "verdict", "human_text",
]  # fmt: skip
#: The default: everything but ``human_text``, which a host ticks (ruling A13).
INCLUDE: tuple[Include, ...] = ("agreed", "contested", "unanswered", "conceded",
                                "open_questions", "blind_spots", "evidence", "verdict")  # fmt: skip
#: Result list -> the claim state its summary names.
STATES = {"agreed": "agreed", "contested": "contested", "unanswered_attacks": "unanswered"}
RETRY_AFTER = 60  # AM's rate window, the Retry-After it sends with RATE_LIMITED


class PublishRequest(DebateRef):
    include: list[Include] = Field(default_factory=lambda: list(INCLUDE), max_length=9)


def _line(text: str) -> str:
    return " ".join(text.split())


def record(doc: Document, include: Collection[str]) -> list[tuple[str, dict[str, Any]]]:
    """The memory calls for ``doc``, in order: ``(tool, arguments)``, each with its key."""
    d = str(doc.debate_id)
    seats = {s.letter: s for s in doc.seats if s.letter}
    human = {letter for letter, s in seats.items() if s.kind == "human"}
    people = "human_text" in include
    lang = doc.language or "en"  # the debate's language: what is written for it is written in it

    def withheld(who: str | None) -> bool:  # a person's words, left out unless ticked
        return not people and (who in human or who == "room")

    def name(who: str) -> str:
        return seats[who].name if who in seats else who

    def owner(who: str) -> str:
        return f"{name(who)} ({seats[who].stance})" if who in seats else who

    base = {"schema": "debate/1", "debate_id": d, "language": lang}
    calls: list[tuple[str, dict[str, Any]]] = [
        ("start_investigation", {"title": doc.topic, "idempotency_key": f"ad:{d}:start"})
    ]
    written: dict[str, str] = {}  # label -> claim text, for the claims written as findings
    # Labels of a person's text; a blind spot repeats the text of the claim or question it names.
    left_out = {c.label for c in doc.unexamined if withheld(c.seat)}

    def finding(c: ClaimItem, state: str) -> tuple[str, dict[str, Any]]:
        """A claim as memory holds it: an open finding unless it was agreed; its label and final
        state lead the summary, which is what recall and a follow-up's ``carried`` read back."""
        detail = {**base, "kind": "claim", "label": c.label, "seat": name(c.seat),
                  "stance": seats[c.seat].stance if c.seat in seats else None,
                  "round": c.round, "claim_state": state,
                  "relation": [{"by": name(r.by), "round": r.round, "move": r.move}
                               for r in c.replies]}  # fmt: skip
        return "record_finding", {
            "summary": f"[{c.label} {state}] {owner(c.seat)}: {_line(c.text)}",
            "status": "decided" if state == "agreed" else "open", "detail": detail,
            "idempotency_key": f"ad:{d}:claim:{c.label}"}  # fmt: skip

    for listed, state in STATES.items():
        for c in getattr(doc, listed):
            if withheld(c.seat):
                left_out.add(c.label)
                continue
            if state not in include:
                continue
            calls.append(finding(c, state))
            written[c.label] = _line(c.text)
    for c in doc.unexamined:  # the claims still open
        if not any(r.by != c.seat for r in c.replies):
            continue  # no other seat ever replied: its ``unexamined_claim`` blind spot is written
        if withheld(c.seat):
            continue  # its label is in ``left_out`` already
        if "contested" not in include:  # examined by another seat: written with the contested
            continue
        calls.append(finding(c, "open"))  # examined and still open: written, not just its gap
        written[c.label] = _line(c.text)
    for c in doc.conceded:
        if withheld(c.seat):
            left_out.add(c.label)
            continue
        if "conceded" not in include:
            continue
        # The reason is in the debate's language, as the stored document is (design 40 section 2).
        who, when = name(c.seat), c.conceded_round or "-"
        if c.cause is None:
            reason = tr("publish.reason.conceded", lang, seat=who, round=when)
        else:
            cause = {"seat": who, "round": when, "by": name(c.cause.by)}
            reason = (
                tr("publish.reason.conceded_after", lang, **cause)
                if withheld(c.cause.by)
                else tr(
                    "publish.reason.conceded_after_text", lang, **cause, text=_line(c.cause.text)
                )
            )
        calls.append(("record_ruled_out", {
            "direction": f"[{c.label}] {owner(c.seat)}: {_line(c.text)}", "reason": reason,
            "idempotency_key": f"ad:{d}:conceded:{c.label}"}))  # fmt: skip
    for q in doc.open_questions:
        if withheld(q.from_):
            left_out.add(q.label)
            continue
        if "open_questions" in include:
            detail: dict[str, Any] = {**base, "kind": "question", "label": q.label,
                                      "seat": name(q.from_), "to": q.to and name(q.to),
                                      "claim": q.claim}  # fmt: skip
            calls.append(("record_finding", {
                "summary": f"[{q.label} unanswered question] {name(q.from_)}: {_line(q.text)}",
                "status": "open", "detail": detail,
                "idempotency_key": f"ad:{d}:question:{q.label}"}))  # fmt: skip
    quoting = bool(human) and not people  # the judge read every speech, a person's too
    for n, s in enumerate(doc.blind_spots, 1):
        if "blind_spots" not in include or left_out & set(s.basis):
            continue
        if (quoting and s.source == "judge_note") or (not people and s.source == "room_flag"):
            continue  # the judge may quote a person; a room flag is a person's own words
        detail = {**base, "kind": "blind_spot", "source": s.source, "basis": s.basis}
        calls.append(("record_finding", {
            "summary": f"[blind spot: {s.source}] {_line(s.text)}", "status": "open",
            "detail": detail, "idempotency_key": f"ad:{d}:blind_spot:{n}"}))  # fmt: skip
    for src in doc.evidence if "evidence" in include else ():
        if src.cited_by and all(withheld(by) for by in src.cited_by):
            continue  # found and titled only by a person
        for side, stance in (("supports", "support"), ("against", "contradict")):
            for label in getattr(src, side):
                if label not in written:
                    continue
                metadata = {"schema": "debate/1", "debate_id": d, "label": label,
                            "evidence_id": src.id, "cited_by": [name(b) for b in src.cited_by],
                            "reachable": src.reachable, "grounded": src.grounded}  # fmt: skip
                calls.append(("record_claim_provenance", {
                    "claim": written[label], "source_ref": src.url,
                    "source_title": src.title or None, "stance": stance,
                    "source_metadata": metadata,
                    "idempotency_key": f"ad:{d}:source:{label}:{stance}:{src.id}"}))  # fmt: skip
    syn = doc.synthesis
    if "verdict" in include and syn.decided and syn.recommendation and not quoting:
        detail = {**base, "kind": "verdict", "text": syn.text,
                  "decisive_claims": syn.decisive_claims}  # fmt: skip
        calls.append(("record_finding", {
            "summary": f"[verdict, judge seat] {_line(syn.recommendation)}", "status": "decided",
            "detail": detail, "idempotency_key": f"ad:{d}:verdict"}))  # fmt: skip
    return calls


def counts(calls: list[tuple[str, dict[str, Any]]]) -> PublishedCounts:
    findings = [a for tool, a in calls if tool == "record_finding"]
    return PublishedCounts(
        findings=len(findings),
        open=sum(a["status"] == "open" for a in findings),
        ruled_out=sum(tool == "record_ruled_out" for tool, _ in calls),
        sources=sum(tool == "record_claim_provenance" for tool, _ in calls),
    )


def publish(ctx: Ctx, req: PublishRequest) -> Publication:
    """Publish once, as its first host; a repeat returns what was published."""
    from .. import db
    from ..memory import front_door

    assert ctx.workspace is not None and ctx.bearer is not None
    include: list[str] = sorted(set(req.include))
    if include in ([], ["human_text"]):  # human_text adds to the groups named; alone it is none
        raise ApiError("VALIDATION_ERROR", {"fields": [{"field": "include", "reason": "invalid"}]})
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        done, doc, include, sent = _own(ctx, req.debate_id, include)
    ctx.conn = None
    if done is not None:
        return done
    assert doc is not None
    calls = record(doc, include)
    door, investigation = front_door(ctx.platform), str(req.debate_id)
    start = sent
    try:
        for tool, arguments in calls[start:]:  # the record is fixed, so a retry resumes here
            door.call(tool, ctx.bearer, ctx.workspace,
                      {"investigation_id": investigation, **arguments}, lang=ctx.lang)  # fmt: skip
            sent += 1
    except ApiError as exc:  # AM's refusal or outage passes on, after saving what AM took
        if sent > start:
            with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
                _progress(ctx, req.debate_id, sent)
            ctx.conn = None
        if isinstance(exc, AmError) and exc.code == "RATE_LIMITED":
            details = {"retry_after": RETRY_AFTER, "done": sent, "calls": len(calls)}
            raise ApiError("RATE_LIMITED", details) from None
        raise
    publication = Publication(
        investigation_id=req.debate_id, by=ctx.user_id, at=datetime.now(UTC),
        include=include, counts=counts(calls),
    )  # fmt: skip
    with db.tenant(ctx.workspace, ctx.user_id) as (ctx.conn, ctx.role):
        return _done(ctx, req.debate_id, publication)


def _memory(ctx: Ctx, debate_id: UUID) -> tuple[str, dict]:
    row = ctx.conn.execute(
        "SELECT created_by, coalesce(meta->'memory', '{}') FROM agents_debate.debates"
        " WHERE id = %s FOR UPDATE",
        (debate_id,),
    ).fetchone()
    if row is None:
        raise ApiError("NOT_FOUND", {"object": "debate"})
    return row[0], row[1]


def _own(
    ctx: Ctx, debate_id: UUID, include: list[str]
) -> tuple[Publication | None, Document | None, list[str], int]:
    """The stored publication, or the result to publish once the caller owns the publish, with
    the groups fixed by the first attempt and how many calls AM already acknowledged."""
    from .results import get

    created_by, memory = _memory(ctx, debate_id)
    ctx.require_host(created_by)
    if memory.get("published"):
        return Publication.model_validate(memory["published"]), None, include, 0
    publisher = memory.get("publisher")
    if publisher not in (None, ctx.user_id):
        raise ApiError("CONFLICT", {"publisher": publisher})
    if publisher is not None and memory.get("include", include) != include:
        raise ApiError("CONFLICT", {"include": memory["include"]})  # AM holds the first's groups
    doc = get(ctx, DebateRef(debate_id=debate_id))  # RESULT_NOT_READY until the debate ended
    if publisher is None:
        ctx.conn.execute(
            "UPDATE agents_debate.debates SET meta = jsonb_set(meta, '{memory}',"
            " coalesce(meta->'memory', '{}') || jsonb_build_object('publisher', %s::text,"
            " 'include', %s::jsonb)) WHERE id = %s",
            (ctx.user_id, json.dumps(include), debate_id),
        )
    return None, doc, include, int(memory.get("done") or 0)


def _progress(ctx: Ctx, debate_id: UUID, sent: int) -> None:
    """How many calls AM acknowledged; a concurrent retry of the same host may be further."""
    ctx.conn.execute(
        "UPDATE agents_debate.debates SET meta = jsonb_set(meta, '{memory}',"
        " coalesce(meta->'memory', '{}') || jsonb_build_object('done',"
        " greatest(coalesce((meta->'memory'->>'done')::int, 0), %s))) WHERE id = %s",
        (sent, debate_id),
    )


def _done(ctx: Ctx, debate_id: UUID, publication: Publication) -> Publication:
    _, memory = _memory(ctx, debate_id)
    if memory.get("published"):  # the same host's concurrent retry finished first
        return Publication.model_validate(memory["published"])
    stored = publication.model_dump_json()
    ctx.conn.execute(
        "UPDATE agents_debate.debates SET meta = jsonb_set(meta, '{memory}',"
        " coalesce(meta->'memory', '{}') || jsonb_build_object('published', %s::jsonb))"
        " WHERE id = %s",
        (stored, debate_id),
    )
    _append_event(ctx, debate_id, "memory.published", publication.model_dump(mode="json"))
    ctx.conn.execute(  # design 12 section 8: publishing is a workspace act
        "INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail,"
        " request_id) VALUES (%s, %s, 'memory.published', %s, '{\"actor_kind\": \"user\"}', %s)",
        (ctx.workspace, ctx.user_id, str(debate_id), ctx.request_id),
    )
    return publication
