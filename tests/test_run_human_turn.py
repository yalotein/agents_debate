"""The run command's own human turn (R1 lenses:ADENG-12).

``run`` takes the caller's human seat from the terminal when its turn is offered. It asked for
the turn and sent the speech once, whatever the API answered: a network error, a rate limit or a
server error lost the speech without a word, and a refusal was not shown. Now each answer is made
again until the turn's deadline, as ``seat`` sends a CLI's speech (B17), and a refusal, or a turn
lost to its deadline, is said and ends the command. The first answer is sent whatever this clock
reads (R1 fixes:ADFIX-9): the API alone knows whether the turn still takes it.
"""

import argparse
import hashlib
import io
import sys
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest

from agents_debate.errors import ApiError
from agents_debate.faces import compose
from agents_debate.service import turns

START = datetime(2026, 11, 27, 9, tzinfo=UTC)
SEAT = "00000000-0000-0000-0000-000000000003"
TURN = UUID(int=7)
REFUSED = {
    "error": {
        "code": "TURN_ALREADY_CLOSED",
        "message": "This turn is already closed.",
        "details": {},
    }
}
WAIT = compose.RETRY_S * 2  # what one look at the test's clock moves it


def offered(seconds: int) -> dict:
    """The turn as ``turns.next`` answers it, ending ``seconds`` after the start."""
    return {
        "turn_id": "t1", "turn_token": "tok", "round": 1, "stage": "opening", "seat": "Lin",
        "deadline_at": (START + timedelta(seconds=seconds)).isoformat(),
    }  # fmt: skip


class Clock(datetime):
    """The command's clock: every look at it is one wait later, so a deadline arrives."""

    looks = 0

    @classmethod
    def now(cls, tz=None):
        cls.looks += 1
        return START + timedelta(seconds=cls.looks * WAIT)


class Client:
    """Answers each call with the next ``(status, body)``; a call that runs out of answers is one
    the API did not take (status 0). Records what each call carried."""

    def __init__(self, *answers: tuple[int, object]):
        self.answers = list(answers)
        self.calls: list[dict] = []

    def call(self, _cap, fields, _workspace):
        self.calls.append(fields)
        return self.answers.pop(0) if self.answers else (0, None)

    def asked_for_the_turn(self) -> list[dict]:
        return [c for c in self.calls if "turn_id" not in c and "after_seq" not in c]

    def answers_stored(self) -> list[dict]:
        return [c for c in self.calls if "turn_id" in c]


@pytest.fixture
def terminal(monkeypatch):
    monkeypatch.setattr(compose, "datetime", Clock)
    monkeypatch.setattr(compose.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(sys, "stdin", io.StringIO("My speech.\n\n"))
    Clock.looks = 0
    return monkeypatch


def test_the_speech_is_sent_again_until_the_api_takes_it(terminal, capsys):
    client = Client(
        (200, offered(900)), (503, None), (0, None), (429, None), (200, {"turn_id": "t1"})
    )

    code = compose._human_turn(client, "d1", SEAT, None, "en")

    assert code is None
    sent = client.answers_stored()
    assert len(sent) == 4 and all(
        c == sent[0] for c in sent
    )  # the same speech, kept and sent again
    assert sent[0]["text"] == "My speech."
    said = capsys.readouterr().err
    assert "Your turn as Lin: round 1, opening." in said
    assert "submitted" in said


def test_a_refusal_is_said_and_is_the_exit_code(terminal, capsys):
    client = Client((200, offered(900)), (409, REFUSED))

    code = compose._human_turn(client, "d1", SEAT, None, "en")

    assert code == 7  # the exit code of TURN_ALREADY_CLOSED
    assert "This turn is already closed." in capsys.readouterr().err
    assert len(client.answers_stored()) == 1  # a refusal is not made again


def test_a_turn_lost_to_its_deadline_is_said_and_ends_the_command(terminal, capsys):
    client = Client((200, offered(25)))  # nothing answers

    code = compose._human_turn(client, "d1", SEAT, None, "en")

    assert code == 7
    assert "the turn's deadline passed before the speech reached the API" in capsys.readouterr().err
    # sent at once, then at 10 s and at 20 s; the next look reads 30 s
    assert len(client.answers_stored()) == 3


def test_a_speech_typed_past_the_deadline_is_sent_and_the_api_answers_it(terminal, capsys):
    """R1 fixes:ADFIX-9: the deadline was a condition for the first send, so a speech typed after
    this clock passed it was never sent, and the API, which alone knows whether the turn is still
    open, never saw it."""
    taken = Client((200, offered(0)), (200, {"turn_id": "t1"}))  # the API still takes it

    assert compose._human_turn(taken, "d1", SEAT, None, "en") is None

    assert len(taken.answers_stored()) == 1 and "submitted" in capsys.readouterr().err

    terminal.setattr(sys, "stdin", io.StringIO("My speech.\n\n"))
    closed = Client((200, offered(0)), (409, REFUSED))  # the API closed it: a refusal, said
    assert compose._human_turn(closed, "d1", SEAT, None, "en") == 7
    assert "This turn is already closed." in capsys.readouterr().err
    assert len(closed.answers_stored()) == 1

    terminal.setattr(sys, "stdin", io.StringIO("My speech.\n\n"))
    unanswered = Client((200, offered(0)))  # not taken, and past the deadline: no retry
    assert compose._human_turn(unanswered, "d1", SEAT, None, "en") == 7
    assert "the turn's deadline passed before the speech reached the API" in capsys.readouterr().err
    assert len(unanswered.answers_stored()) == 1


def test_a_speech_sent_again_because_its_answer_was_lost_is_submitted(terminal, capsys):
    """R2 lenses:ADENG-22: the API stored the first send and its answer was lost. It answers the
    same speech again as stored, by the rule a second ``turns.next`` has (B17; pinned on the
    server by tests/service/test_turns_submit.py), and the command goes on to the debate."""
    client = Client((200, offered(900)), (0, None), (200, {"turn_id": "t1"}))

    assert compose._human_turn(client, "d1", SEAT, None, "en") is None

    assert len(client.answers_stored()) == 2 and "submitted" in capsys.readouterr().err


def test_a_decline_sent_again_because_its_answer_was_lost_is_submitted(terminal, capsys):
    """R3 lenses:ADENG-3, CRITIC-3-2: nothing is typed, so ``run`` declines; the API stored the
    decline and its answer was lost. Each answer here is the service's own ``decline`` on the
    turn's row: it answers the same decline again as stored, and the command goes on."""

    class Stored(Client):
        """The API: the offer, then ``turns.decline`` itself on the row the store would hold; the
        first decline's answer is lost on its way back."""

        row = list(("claimed", "user:u-1", hashlib.sha256(b"tok").hexdigest(), True, None, "human",
                    None, None))  # fmt: skip

        def call(self, cap, fields, workspace):
            if cap.id != "turns.decline":  # the offer comes from the prepared answers
                return super().call(cap, fields, workspace)
            self.calls.append(fields)

            def execute(sql, params=None):
                if "FOR UPDATE OF t" in sql:
                    return SimpleNamespace(fetchone=lambda: tuple(self.row))
                self.row[0], self.row[4] = "submitted", "AGENT_DECLINED"  # the decline is stored
                return SimpleNamespace(fetchone=lambda: None)

            try:
                answer = turns.decline(
                    SimpleNamespace(
                        conn=SimpleNamespace(execute=execute), user_id="u-1", agent_id=None
                    ),
                    turns.DeclineRequest(**fields),
                )
            except ApiError as refused:
                return refused.status, refused.envelope("en", None)
            return (0, None) if len(self.answers_stored()) == 1 else (200, answer.model_dump())

    terminal.setattr(sys, "stdin", io.StringIO("\n"))  # an empty line: nothing to say
    client = Stored((200, {**offered(900), "turn_id": str(TURN)}))

    assert compose._human_turn(client, "d1", SEAT, None, "en") is None

    first, again = client.answers_stored()
    assert first == again and first["reason"] == "no text"
    assert "No speech typed; the turn is declined." in capsys.readouterr().err


def test_the_turn_is_asked_for_again_until_the_api_answers(terminal):
    client = Client((0, None), (503, None), (200, offered(900)), (200, {"turn_id": "t1"}))

    assert compose._human_turn(client, "d1", SEAT, None, "en") is None

    assert len(client.asked_for_the_turn()) == 3


def test_an_offer_the_api_never_answers_is_lost_at_the_offers_deadline(terminal, capsys):
    client = Client()  # nothing answers

    code = compose._human_turn(
        client, "d1", SEAT, None, "en", offered_until=offered(15)["deadline_at"]
    )

    assert code == 7
    assert "the turn's deadline passed" in capsys.readouterr().err
    assert (
        len(client.asked_for_the_turn()) == 2
    )  # asked while the clock read 10 s; at 20 s it was over


def test_an_offer_that_is_refused_is_said_and_is_the_exit_code(terminal, capsys):
    client = Client((404, {"error": {"code": "NOT_FOUND", "message": "No such debate.",
                                     "details": {}}}))  # fmt: skip

    code = compose._human_turn(client, "d1", SEAT, None, "en")

    assert code == 6
    assert "No such debate." in capsys.readouterr().err


def test_no_open_turn_says_nothing_and_a_closed_stdin_declines(terminal, capsys):
    gone = Client((204, None))
    assert compose._human_turn(gone, "d1", SEAT, None, "en") is None  # 204: nothing to answer
    assert capsys.readouterr().err == ""

    terminal.setattr(sys, "stdin", io.StringIO(""))  # a closed stdin: nothing typed
    declining = Client((200, offered(900)), (200, {"turn_id": "t1"}))
    assert compose._human_turn(declining, "d1", SEAT, None, "en") is None
    (declined,) = declining.answers_stored()
    assert declined.get("reason") == "no text" and "text" not in declined
    assert "No speech typed; the turn is declined." in capsys.readouterr().err


def test_a_refused_turn_ends_the_follow_with_its_exit_code(terminal, capsys):
    class Followed(Client):
        """The event stream answers once with the offer; polled again, the follow went on."""

        def call(self, cap, fields, workspace):
            if "after_seq" not in fields:
                return super().call(cap, fields, workspace)
            assert not self.calls, "the follow went on after the refusal"
            self.calls.append(fields)
            return 200, {
                "items": [{"seq": 2, "type": "turn.offered", "seat_id": SEAT,
                           "payload": {"deadline_at": offered(900)["deadline_at"]}}],
                "last_seq": 2,
            }  # fmt: skip

    client = Followed((200, offered(900)), (409, REFUSED))

    followed = compose.follow(
        client, argparse.Namespace(json=False, timeout=None), "en", "d1", None, mine={SEAT}
    )

    assert followed == 7
    assert "This turn is already closed." in capsys.readouterr().err
