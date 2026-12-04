"""The one accept transaction of a speech (design 10 section 5).

Each accepted speech is committed in one transaction, which ``drive.Driver`` opens through
``store.held``: the stored turn says whether the speech already landed (a retry after a commit
whose answer was lost), a speech a stop killed is nothing said, and otherwise the interventions
its instruction carried are marked delivered, the speech (or its failure) is stored with the next
``seq``, the ledger's new rows are written, and the engine snapshot is taken. A pause asked for
by the same write lands at the end of the transaction. Kept out of drive.py, which was within
sixteen lines of the size rule (ADFIX-6).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Optional

import psycopg

from . import ledger as booked, store
from .store import OPEN, Claim, LeaseLost, snapshot


def speech(
    conn: psycopg.Connection,
    claim: Claim,
    turn: dict,
    new: list,
    state: dict,
    pause: Optional[str],
    logged: int,
    letters: dict[str, str],
) -> Optional[datetime]:
    """The accept transaction: seq, turn, event, snapshot. ``new`` are the messages the seat's
    node added, ``logged`` how many ledger entries were stored already, ``letters`` a seat's
    letter by its row id; ``pause`` is a system pause's reason, landed here when the store
    stayed away (B17). Returns the row's ``deadline_at`` as the transaction read it after the
    speech: a resume during the turn moved it, and the engine's copy is handed it before the
    moderator, whose first act tests the time limit, runs again (ADFIX-2-4)."""
    mine = [m for m in new if m["agent_name"] == turn["seat"]]
    landed = conn.execute(
        "SELECT speech_seq IS NOT NULL FROM agents_debate.turns WHERE id = %s", (turn["id"],)
    ).fetchone()
    if landed and landed[0]:
        pass  # a retry after a commit whose answer was lost: it is stored (W5-04)
    elif not mine:  # a stop killed the speech: nothing was said
        conn.execute(
            "UPDATE agents_debate.turns SET status = 'canceled'"
            f" WHERE id = %s AND status IN {OPEN}",  # an offered one too: no answer counts
            (turn["id"],),
        )
    else:
        heard = [m["metadata"]["intervention_id"] for m in new
                 if m["metadata"].get("intervention_id")]  # fmt: skip
        deliver(conn, claim, turn, heard)
        accept(conn, claim, turn, mine[-1], state)
        booked.write(conn, claim, (state.get("ledger") or [])[logged:], letters)
    if pause:
        store.pause(conn, claim, pause)
    found = conn.execute(
        "SELECT deadline_at FROM agents_debate.debates WHERE id = %s", (claim.debate_id,)
    ).fetchone()
    return found[0] if found else None


def deliver(conn: psycopg.Connection, claim: Claim, turn: dict, heard: list[str]) -> None:
    """The interventions this speech's instruction carried, now in the stored transcript."""
    for intervention_id in heard:
        done = conn.execute(
            "UPDATE agents_debate.interventions SET status = 'delivered',"
            " delivered_turn_id = %s WHERE id = %s AND status = 'queued'",
            (turn["id"], intervention_id),
        ).rowcount
        if done:
            store.append(
                conn, claim, "intervention.delivered",
                {"intervention_id": intervention_id, "turn_id": turn["id"]},
                round_=turn["round"], seat_id=turn["seat_id"],
            )  # fmt: skip


def accept(conn: psycopg.Connection, claim: Claim, turn: dict, speech: dict, state: dict) -> None:
    """Store the speech or its failure with the next ``seq``, close the turn, and take the
    engine's snapshot. Someone else accepting or expiring the turn first ends this runner's
    hold on the debate (``LeaseLost``)."""
    failed = bool(speech["metadata"].get("speech_failed"))
    kind = "speech.failed" if failed else "speech.accepted"
    payload: dict[str, Any] = {"turn_id": turn["id"], "stage": turn["stage"]}
    code, told = None, speech["metadata"].get("obligations") or []
    if failed:  # an offered seat's decline or deadline left its code on the row
        found = conn.execute(
            "SELECT error_code FROM agents_debate.turns WHERE id = %s", (turn["id"],)
        ).fetchone()
        code = payload["code"] = (
            (found and found[0]) or speech["metadata"].get("error_code") or "AGENT_FAILED"
        )
    else:
        text, meta = speech["content"], speech["metadata"]  # the prose; the footer is in meta
        sha = meta.get("content_sha256") or hashlib.sha256(text.encode()).hexdigest()
        payload |= {"text": text, "content_sha256": sha}  # the sha covers the text as sent
        payload |= {k: meta[k] for k in ("ledger_parse", "footer_code", "footer", "evidence")
                    if k in meta}  # fmt: skip
        dropped_items = meta.get("ledger_dropped_items") or []
        payload["ledger"] = {
            "dropped": meta.get("ledger_dropped", 0), "obligations": told,
            "misses": meta.get("ledger_misses") or [],
            **({"dropped_items": dropped_items} if dropped_items else {}),
        }  # fmt: skip
    seq = store.append(conn, claim, kind, payload, round_=turn["round"], seat_id=turn["seat_id"])
    if failed and speech["metadata"].get("circuit_opened"):
        # The breaker muted the seat: the room's People panel and its forecast read it from
        # this event (ADENG-3), and the seat's row says so until it speaks again.
        seat = state.get("agents", {}).get(turn["seat"]) or {}
        store.append(
            conn, claim, "seat.muted",
            {"code": code, "reopen_round": seat.get("circuit_reopen_round")},
            round_=turn["round"], seat_id=turn["seat_id"],
        )  # fmt: skip
        conn.execute(
            "UPDATE agents_debate.seats SET status = 'muted', muted_until_round = %s"
            " WHERE id = %s",
            (seat.get("circuit_reopen_round"), turn["seat_id"]),
        )
    elif not failed:  # a muted seat that speaks again closed its breaker
        conn.execute(
            "UPDATE agents_debate.seats SET status = 'active', muted_until_round = NULL"
            " WHERE id = %s AND status = 'muted'",
            (turn["seat_id"],),
        )
    updated = conn.execute(
        "UPDATE agents_debate.turns SET status = %s, text = %s, sources = %s::jsonb,"
        " speech_seq = %s, error_code = %s, obligations = %s::jsonb WHERE id = %s"
        " AND status IN ('offered', 'claimed', 'submitted')",
        ("failed" if failed else "accepted", None if failed else speech["content"],
         json.dumps(speech.get("resources") or [], default=str), seq, code,
         json.dumps(told), turn["id"]),
    ).rowcount  # fmt: skip
    if updated != 1:  # someone else accepted or expired this turn: we no longer hold it
        raise LeaseLost
    conn.execute(
        "UPDATE agents_debate.debates SET engine_state = %s::jsonb, reclaims = 0,"
        " current_turn_id = NULL WHERE id = %s",
        (snapshot(state), claim.debate_id),
    )
