"""``result.get``: the result document ``debate-result/1`` of an ended debate (design 11 section 8).

Written once with the debate's end (``results``, PK ``debate_id``) by whoever ends it: the
runner, or the API for a stop of a debate no runner holds. Both compute it here, from the claim
ledger, the seats and the accepted speeches as stored (``protocol/result.py``), so every section
is present when no judge ran; ``markdown`` is the same document in the debate's language.
Every text in it was written by an agent or a person: untrusted, for the reader to fence.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from ..errors import ApiError
from ..protocol.carried import own_state
from ..protocol.result import JUDGE_MODEL_UNKNOWN, Document, build
from ..protocol.result_markdown import markdown
from . import ledger
from .context import Ctx
from .debates import DebateRef

if TYPE_CHECKING:  # the CLI imports this module without the server extra
    import psycopg


class Result(Document):
    markdown: str
    created_at: datetime


def compose(
    conn: psycopg.Connection, debate_id: UUID | str, status: str, reason: str | None,
    synthesis: dict[str, Any], rounds: int, judge_model: Any = JUDGE_MODEL_UNKNOWN,
) -> tuple[Document, str]:  # fmt: skip
    """The document of a debate that ends now with ``status`` and ``reason``, and its markdown.
    ``judge_model``: the model the judge was started with, when the caller knows it."""
    row = conn.execute(
        "SELECT id, topic, language, config, started_at, coalesce(ended_at, now())"
        " FROM agents_debate.debates WHERE id = %s",
        (debate_id,),
    ).fetchone()
    assert row is not None
    debate = dict(zip(("id", "topic", "language", "config", "started_at", "ended_at"), row))
    # An early stop is a closing turn before the last round, whatever ended the debate then.
    (early_stop,) = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM agents_debate.turns WHERE debate_id = %s"
        " AND stage = 'closing' AND round < %s)",
        (debate_id, int((debate["config"] or {}).get("rounds", 5))),
    ).fetchone() or (False,)
    (recalled,) = conn.execute(  # what start recalled (B22); a debate imported has none
        "SELECT payload FROM agents_debate.events WHERE debate_id = %s"
        " AND type = 'memory.recalled' ORDER BY seq DESC LIMIT 1",
        (debate_id,),
    ).fetchone() or ({},)
    debate |= {
        "recalled": recalled,
        "status": status,
        "status_reason": reason,
        "rounds": rounds,
        "early_stop": early_stop,
    }
    seats = [
        dict(zip(("id", "name", "stance", "kind", "model", "speeches", "failures"), s))
        for s in conn.execute(
            "SELECT s.id, s.name, s.stance, s.kind, s.model,"
            " count(t.id) FILTER (WHERE t.status = 'accepted'),"
            " count(t.id) FILTER (WHERE t.status = 'failed')"
            " FROM agents_debate.seats s LEFT JOIN agents_debate.turns t ON t.seat_id = s.id"
            " WHERE s.debate_id = %s GROUP BY s.id ORDER BY s.position",
            (debate_id,),
        )
    ]
    stages = [
        stage
        for (stage,) in conn.execute(
            "SELECT stage FROM agents_debate.turns WHERE debate_id = %s"
            " GROUP BY stage ORDER BY min(round)",
            (debate_id,),
        )
    ]
    speeches = [
        {**payload, "seat_id": seat_id, "round": round_}
        for seat_id, round_, payload in conn.execute(
            "SELECT seat_id, round, payload FROM agents_debate.events"
            " WHERE debate_id = %s AND type = 'speech.accepted' ORDER BY seq",
            (debate_id,),
        )
    ]
    seqs = conn.execute(
        "SELECT min(seq), max(seq) FROM agents_debate.events WHERE debate_id = %s", (debate_id,)
    ).fetchone()
    assert seqs is not None
    book = ledger.read(conn, debate_id).model_dump()
    document = build(debate, seats, stages, speeches, book, synthesis, tuple(seqs), judge_model)
    return document, markdown(document)


def get(ctx: Ctx, req: DebateRef) -> Result:
    row = ctx.conn.execute(
        "SELECT r.document, r.markdown, r.created_at, d.meta->'memory'->'published'"
        " FROM agents_debate.results r JOIN agents_debate.debates d ON d.id = r.debate_id"
        " WHERE r.debate_id = %s",
        (req.debate_id,),
    ).fetchone()
    if row is None:
        raise ApiError("RESULT_NOT_READY")
    document, text, created_at, published = row
    if document.get("schema") != "debate-result/1":
        # A row written before debate-result/1 holds only status, reason and synthesis: the
        # document is computed from the stored rows on each read, never written back.
        from ..engine.judge import no_synthesis

        rounds = ctx.conn.execute(
            "SELECT round FROM agents_debate.debates WHERE id = %s", (req.debate_id,)
        ).fetchone()
        assert rounds is not None
        built, text = compose(
            ctx.conn, req.debate_id, document.get("status") or "", document.get("status_reason"),
            document.get("synthesis") or no_synthesis("JUDGE_ABSENT"), rounds[0] or 0,
        )  # fmt: skip
        document = built.model_dump(mode="json")
    elif any("own_label" not in item for item in document.get("carried") or []):
        # A result stored before a carried item's own state, or while it was found by the label
        # alone (I-039): written once, never written back, so the state and this debate's label
        # of the item are read from the stored ledger, by the item's words, on each read.
        book = ledger.read(ctx.conn, req.debate_id).model_dump()
        document["carried"] = [{**item, "own_state": state, "own_label": label}
                               for item in document["carried"]
                               for state, label in (own_state(book, item),)]  # fmt: skip
    # Written once at the end; what a host published later (memory.publish) is read from here.
    document["memory"] = {**document["memory"], "published": published}
    return Result.model_validate({**document, "markdown": text, "created_at": created_at})
