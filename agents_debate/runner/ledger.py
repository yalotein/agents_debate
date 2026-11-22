"""The runner writes the claim ledger in the transaction that accepts the speech that moved it.

``protocol/ledger.py`` decides every change; this module only stores the entries it returned:
one event each (``claim.added`` and the rest, design 10 section 4) and the row it names in
``claims``, ``replies``, ``questions`` or ``blind_spots`` (migration 0003). A ``told`` entry is
not stored here: it is the turn's ``obligations``.
"""

from __future__ import annotations

import json
from typing import Optional

import psycopg

from . import store
from .store import Claim

CLAIM = "(SELECT id FROM agents_debate.claims WHERE debate_id = %s AND label = %s)"


def write(conn: psycopg.Connection, c: Claim, entries: list[dict], seats: dict) -> None:
    """Store ``entries`` in order; ``seats`` maps a seat letter to its seat id."""
    d = c.debate_id
    for e in entries:
        kind = e["type"]
        if kind == "told":
            continue
        payload = {k: v for k, v in e.items() if k != "type"}
        seat: Optional[str] = seats.get(e.get("seat"))
        seq = store.append(conn, c, kind, payload, round_=e.get("round"), seat_id=seat)
        if kind == "claim.added":
            conn.execute(
                "INSERT INTO agents_debate.claims (tenant, debate_id, label, seat_id, round, text,"
                " evidence, event_seq) VALUES (agents_debate.ad_tenant(), %s, %s, %s, %s, %s,"
                " %s::jsonb, %s)",
                (d, e["label"], seat, e["round"], e["text"], json.dumps(e["evidence"]), seq),
            )
        elif kind == "reply.added":
            _reply(conn, d, e, seat, seq)
        elif kind == "claim.status_changed":
            conn.execute(
                "UPDATE agents_debate.claims SET status = %s WHERE debate_id = %s AND label = %s",
                (e["status"], d, e["label"]),
            )
        elif kind == "question.added":
            conn.execute(
                "INSERT INTO agents_debate.questions (tenant, debate_id, label, seat_id,"
                " intervention_id, to_seat_id, claim_id, round, text) VALUES"
                f" (agents_debate.ad_tenant(), %s, %s, %s, %s, %s, {CLAIM}, %s, %s)",
                (d, e["label"], seats.get(e["from"]), e.get("intervention_id"),
                 seats.get(e["to"]), d, e["claim"], e["round"], e["text"]),
            )  # fmt: skip
        elif kind == "question.answered":
            conn.execute(
                "UPDATE agents_debate.questions SET status = 'answered', answered_seq = %s"
                " WHERE debate_id = %s AND label = %s",
                (seq, d, e["label"]),
            )
        elif kind == "blind_spot.added":
            conn.execute(
                "INSERT INTO agents_debate.blind_spots (tenant, debate_id, source, text, basis,"
                " created_by, event_seq, meta) VALUES (agents_debate.ad_tenant(), %s, %s, %s,"
                " %s::jsonb, %s, %s, %s::jsonb)",
                (d, e["source"], e["text"], json.dumps(e["basis"]), e["created_by"], seq,
                 json.dumps({"intervention_id": e.get("intervention_id")})),
            )  # fmt: skip
            if e["source"] == "unanswered_question":
                conn.execute(
                    "UPDATE agents_debate.questions SET status = 'unanswered'"
                    " WHERE debate_id = %s AND label = %s",
                    (d, e["basis"][0]),
                )


def _reply(conn: psycopg.Connection, d: str, e: dict, seat: Optional[str], seq: int) -> None:
    """A reply row, and the effect protocol/ledger.py decided on the rebuts before it."""
    conn.execute(
        "INSERT INTO agents_debate.replies (tenant, debate_id, claim_id, seat_id, round, move,"
        f" text, evidence, event_seq) VALUES (agents_debate.ad_tenant(), %s, {CLAIM}, %s, %s,"
        " %s, %s, %s::jsonb, %s)",
        (d, d, e["claim"], seat, e["round"], e["move"], e["text"],
         json.dumps(e.get("evidence") or []), seq),
    )  # fmt: skip
    rebuts = (
        " FROM agents_debate.claims c WHERE c.debate_id = %s AND c.label = %s"
        " AND r.claim_id = c.id AND r.move = 'rebut' AND r.withdrawn_round IS NULL"
        " AND r.event_seq < %s"
    )
    if e["effect"] == "answers":  # the owner answered every attack still open on its claim
        conn.execute(
            "UPDATE agents_debate.replies r SET answered_round = %s" + rebuts
            + " AND r.answered_round IS NULL AND r.seat_id <> c.seat_id",
            (e["round"], d, e["claim"], seq),
        )  # fmt: skip
    elif e["effect"] == "withdraws":  # a seat conceded: its own rebuts on the claim stand down
        conn.execute(
            "UPDATE agents_debate.replies r SET withdrawn_round = %s" + rebuts
            + " AND r.seat_id = %s",
            (e["round"], d, e["claim"], seq, seat),
        )  # fmt: skip
