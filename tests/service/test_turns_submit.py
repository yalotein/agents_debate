"""``turns.submit`` and ``turns.decline`` made again after their answer was lost (ADENG-22, ADENG-3).

The design makes a second ``turns.next`` return the same turn (B17); submit had no such rule,
so a client that sent a stored speech again (``agents-debate run`` retries a send the API did
not answer) was told ``TURN_ALREADY_CLOSED`` and left, unpublished, the debate it had just
spoken in (R2 lenses:ADENG-22). ``turns.decline`` had the same hole: an empty line in ``run``
declines, and a decline sent again was refused the same way (R3 lenses:ADENG-3, CRITIC-3-2).
The store itself is tier 2 (``tests/integration/test_connected_seats.py``); here a
connection that answers as the store would shows what submit and decline answer for a turn
already submitted, accepted or failed with its decline, and that every other send on a closed
turn is refused as before.
"""

import hashlib
from types import SimpleNamespace
from uuid import UUID

import pytest

from agents_debate.errors import ApiError
from agents_debate.service import turns

TURN = UUID(int=1)
TOKEN = "tok-1"
TEXT = "My only speech."
DIGEST = hashlib.sha256(TOKEN.encode()).hexdigest()
REPLACED = hashlib.sha256(b"tok-2").hexdigest()
WITH_FOOTER = f'{TEXT}\n\n```json\n{{"position": "Yes.", "claims": [], "replies": []}}\n```'
#: ``(status, claimed_by, token digest, open, error code, seat kind, agent owner, text)``.
CLAIMED = ("claimed", "user:u-1", DIGEST, True, None, "human", None, None)


class Conn:
    """The turn's locked row as told; records what submit writes."""

    def __init__(self, row=CLAIMED):
        self.row, self.written = row, []

    def execute(self, sql, params=None):
        if "FOR UPDATE OF t" in sql:
            return SimpleNamespace(fetchone=lambda: self.row)
        if "SET status = 'submitted'" in sql:
            self.written.append(params)
        return SimpleNamespace(fetchone=lambda: None)


def submit(conn: Conn, text: str = TEXT, token: str = TOKEN, agent: str | None = None):
    return turns.submit(
        SimpleNamespace(conn=conn, user_id="u-1", agent_id=agent),
        turns.SubmitRequest(turn_id=TURN, turn_token=token, text=text),
    )


def test_a_speech_sent_again_after_its_answer_was_lost_is_answered_as_stored():
    stored = ("submitted", "user:u-1", DIGEST, False, None, "human", None, TEXT)
    conn = Conn(stored)  # the first submit committed; its deadline has passed since

    answered = submit(conn)

    assert answered.status == "submitted" and answered.turn_id == TURN
    assert conn.written == []  # nothing is stored twice


def test_the_same_once_the_runner_accepted_the_turn_with_or_without_a_footer():
    """The runner writes the speech's prose back on the row; a footer lives in the metadata."""
    accepted = ("accepted", "user:u-1", DIGEST, False, None, "human", None, TEXT)
    assert submit(Conn(accepted)).status == "submitted"
    assert submit(Conn(accepted), text=WITH_FOOTER).status == "submitted"
    # A connected seat: its agent is the holder, and its owner's own credential speaks for it.
    seat = ("accepted", "agent:a-1", DIGEST, False, None, "connected", "u-1", TEXT)
    assert submit(Conn(seat), agent="a-1").status == "submitted"
    assert submit(Conn(seat)).status == "submitted"


@pytest.mark.parametrize(
    ("row", "text", "token", "agent", "code"),
    [
        (("submitted", "user:u-1", DIGEST, True, None, "human", None, "Another speech."), TEXT,
         TOKEN, None, "TURN_ALREADY_CLOSED"),  # the turn was answered with something else
        (("submitted", "user:u-1", DIGEST, True, "AGENT_DECLINED", "human", None, None), TEXT,
         TOKEN, None, "TURN_ALREADY_CLOSED"),  # declined: a speech on it is another send
        (("submitted", "user:u-2", DIGEST, True, None, "human", None, TEXT), TEXT, TOKEN, None,
         "SEAT_NOT_YOURS"),  # another holder
        (("submitted", "user:u-1", REPLACED, True, None, "human", None, TEXT), TEXT, TOKEN, None,
         "TURN_ALREADY_CLOSED"),  # a token a second turns.next replaced: not this speech's
        (("expired", "user:u-1", DIGEST, False, "RUNNER_LOST", "human", None, None), TEXT, TOKEN,
         None, "TURN_ALREADY_CLOSED"),  # no speech was stored
        (("accepted", "agent:a-2", DIGEST, False, None, "connected", "u-1", TEXT), TEXT, TOKEN,
         "a-1", "SEAT_NOT_YOURS"),  # another agent of the same owner
    ],
)  # fmt: skip
def test_any_other_send_on_a_closed_turn_is_refused_as_before(row, text, token, agent, code):
    with pytest.raises(ApiError) as refused:
        submit(Conn(row), text=text, token=token, agent=agent)
    assert refused.value.code == code


def test_a_first_submit_stores_the_speech():
    conn = Conn(CLAIMED)

    assert submit(conn).status == "submitted"

    assert len(conn.written) == 1 and conn.written[0][0] == TEXT


def decline(conn: Conn, token: str = TOKEN, agent: str | None = None):
    return turns.decline(
        SimpleNamespace(conn=conn, user_id="u-1", agent_id=agent),
        turns.DeclineRequest(turn_id=TURN, turn_token=token, reason="no text"),
    )


#: The row once ``decline`` committed (its deadline has passed since).
DECLINED = ("submitted", "user:u-1", DIGEST, False, "AGENT_DECLINED", "human", None, None)


def test_a_decline_sent_again_after_its_answer_was_lost_is_answered_as_stored():
    conn = Conn(DECLINED)  # the first decline committed; its answer was lost

    answered = decline(conn)

    assert answered.status == "submitted" and answered.turn_id == TURN
    assert conn.written == []  # nothing is stored twice
    # Once the runner stored the failure the row keeps the code and the claim.
    stored = ("failed", "user:u-1", DIGEST, False, "AGENT_DECLINED", "human", None, None)
    assert decline(Conn(stored)).status == "submitted"
    # A connected seat: its agent is the holder, and its owner's own credential speaks for it.
    seat = ("submitted", "agent:a-1", DIGEST, False, "AGENT_DECLINED", "connected", "u-1", None)
    assert decline(Conn(seat), agent="a-1").status == "submitted"
    assert decline(Conn(seat)).status == "submitted"


@pytest.mark.parametrize(
    ("row", "token", "agent", "code"),
    [
        (("submitted", "user:u-1", DIGEST, True, None, "human", None, TEXT), TOKEN, None,
         "TURN_ALREADY_CLOSED"),  # the turn was answered with a speech
        (("submitted", "user:u-2", DIGEST, False, "AGENT_DECLINED", "human", None, None), TOKEN,
         None, "SEAT_NOT_YOURS"),  # another holder's decline
        (("submitted", "user:u-1", REPLACED, False, "AGENT_DECLINED", "human", None, None), TOKEN,
         None, "TURN_ALREADY_CLOSED"),  # a token a second turns.next replaced
        (("expired", "user:u-1", DIGEST, False, "RUNNER_LOST", "human", None, None), TOKEN, None,
         "TURN_ALREADY_CLOSED"),  # no decline was stored
        (("failed", "agent:a-2", DIGEST, False, "AGENT_DECLINED", "connected", "u-1", None),
         TOKEN, "a-1", "SEAT_NOT_YOURS"),  # another agent of the same owner
    ],
)  # fmt: skip
def test_any_other_decline_on_a_closed_turn_is_refused_as_before(row, token, agent, code):
    with pytest.raises(ApiError) as refused:
        decline(Conn(row), token=token, agent=agent)
    assert refused.value.code == code


def test_a_first_decline_is_stored():
    conn = Conn(CLAIMED)

    assert decline(conn).status == "submitted"

    assert conn.written == [('{"decline_reason": "no text"}', TURN)]
