"""The runner stores a speech as its prose with its footer read (design 11 section 3, row 7.1).

``speech.accepted`` and the turn row hold the prose; the event also carries ``ledger_parse``,
the footer when it parsed or its code when it did not, and a ``content_sha256`` of the text as
the seat sent it, footer included. Gate tier 2 only.
"""

import hashlib
import json
import threading
import uuid

from agents_debate.core.state import create_initial_state
from agents_debate.engine.accept import speech_message
from agents_debate.runner import accepted, drive, store
from tests.runner.support import one, queue_debate
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

FOOTER = {"position": "Fast tests win.", "claims": [{"text": "CI time halves."}], "replies": []}


class Ada:
    name = "Ada"


def accept(sent: str) -> tuple[dict, tuple]:
    debate = queue_debate()
    # First in the queue, so a debate another test left queued is not the one claimed.
    one("UPDATE agents_debate.debates SET queued_at = '-infinity' WHERE id = %s RETURNING id",
        debate)  # fmt: skip
    claim = store.claim(f"test-runner-{uuid.uuid4().hex[:8]}", ["claude_code"])
    assert claim is not None and claim.debate_id == debate
    try:
        driver = drive.Driver(claim, threading.Event())
        seat = one("SELECT id::text FROM agents_debate.seats WHERE debate_id = %s AND name = 'Ada'",
                   debate)[0]  # fmt: skip
        turn = {"seat": "Ada", "round": 1, "seat_id": seat, "offered": False, "stage": "opening"}
        state = create_initial_state("Should tests be fast?", [{"name": "Ada"}], {})
        message = speech_message(Ada(), sent, state, [])
        with store.held(claim) as conn:
            turn["id"] = driver._open(conn, turn, None)["id"]
            accepted.speech(  # the driver's accept transaction (runner/accepted.py)
                conn, claim, turn, [message], {"messages": [message]}, None,
                driver.logged, driver.letters,
            )  # fmt: skip
        payload = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                      " AND type = 'speech.accepted'", debate)[0]  # fmt: skip
        return payload, one("SELECT text FROM agents_debate.turns WHERE id = %s", turn["id"])
    finally:
        one("UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL WHERE id = %s"
            " RETURNING id", debate)  # fmt: skip


def test_a_parsed_footer_rides_the_event_and_the_prose_is_the_stored_text():
    sent = "Fast tests keep people honest.\n\n```json\n" + json.dumps(FOOTER) + "\n```\n"
    payload, (text,) = accept(sent)
    assert payload["text"] == text == "Fast tests keep people honest."
    assert payload["ledger_parse"] == "ok" and payload["footer"] == FOOTER
    assert payload["content_sha256"] == hashlib.sha256(sent.encode()).hexdigest()
    assert "footer_code" not in payload


def test_a_broken_footer_is_stored_marked_and_the_speech_stands():
    sent = 'Fast tests keep people honest.\n\n```json\n{"position": oops}\n```'
    payload, (text,) = accept(sent)
    assert payload["text"] == text == "Fast tests keep people honest."
    assert (payload["ledger_parse"], payload["footer_code"]) == ("failed", "FOOTER_NOT_JSON")
    assert "footer" not in payload
