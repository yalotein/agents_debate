"""The limits the web form, the service and the engine share have one source (I-061).

The engine runs what the design names: 2 to 8 debater seats (design 10 section 6, design 11
section 5) and a decision brief of at most 20,000 characters (design 10 section 4). The service's
request bounds are read from the engine's own constants, and the web form's ``limits.json`` from
the service's schema (``web/scripts/check-api.mjs``), so the three cannot disagree again.
``debates.start`` refuses, before anything is queued, a draft the runner's engine would refuse;
that the route leaves the draft as it was, on real services, is in ``service/test_debates_live.py``.

The numbers here are the design's, written out: a constant moved alone fails its line.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from agents_debate.errors import ApiError
from agents_debate.runner.seats import debate_config
from agents_debate.service import control
from agents_debate.service.debates import Debate, DebateFields, Seat, SeatOut, UpdateRequest

SEATS, BRIEF = 8, 20_000  # the design's limits
TOO_MANY = {"field": "seats", "reason": "too_many", "limit": SEATS}
TOO_LONG = {"field": "brief", "reason": "too_long", "limit": BRIEF}


def seated(count: int, kind: str = "human") -> list[Seat]:
    return [Seat(name=f"Seat {n}", stance="neutral", kind=kind) for n in range(count)]


JUDGE = Seat(name="Judge", stance="judge", kind="claude_code")


def test_the_engine_runs_what_the_design_names():
    """What the records step ran on f59c6a0 (NEW-450): 7 and 8 debaters, and a brief of 10,001
    characters, were refused."""
    seats = [{"name": s.name, "stance": s.stance, "role": "", "kind": s.kind, "model": None,
              "rules": ""} for s in seated(SEATS)]  # fmt: skip
    debate_config({"topic": "T", "brief": "x" * BRIEF, "language": "en", "config": {}}, seats)
    one_more = dict(seats[0], name="One more")
    with pytest.raises(ValidationError, match="at most 8 participants"):
        debate_config(
            {"topic": "T", "brief": "", "language": "en", "config": {}}, [*seats, one_more]
        )
    with pytest.raises(ValidationError, match="at most 20000 characters"):
        debate_config(
            {"topic": "T", "brief": "x" * (BRIEF + 1), "language": "en", "config": {}}, seats[:2]
        )


def test_the_service_bounds_what_the_engine_bounds():
    """The roster takes one more place for the judge; the brief's limit is the engine's."""
    roster = [*seated(SEATS), JUDGE]
    DebateFields(topic="T", brief="x" * BRIEF, seats=roster)
    UpdateRequest(debate_id=UUID(int=1), brief="x" * BRIEF, seats=roster)
    for model, fields in (
        (DebateFields, {"topic": "T", "seats": [*seated(SEATS + 1), JUDGE]}),
        (DebateFields, {"topic": "T", "seats": seated(2), "brief": "x" * (BRIEF + 1)}),
        (UpdateRequest, {"debate_id": UUID(int=1), "seats": [*seated(SEATS + 1), JUDGE]}),
        (UpdateRequest, {"debate_id": UUID(int=1), "seats": roster, "brief": "x" * (BRIEF + 1)}),
    ):
        with pytest.raises(ValidationError):
            model(**fields)
    with pytest.raises(ValidationError, match="2 to 8 debater seats"):
        DebateFields(topic="T", seats=[*seated(1), JUDGE])
    DebateFields(topic="x" * 2_000, seats=seated(2))  # the question: the engine's 2,000 too
    with pytest.raises(ValidationError):
        DebateFields(topic="x" * 2_001, seats=seated(2))


def draft(seats: list[Seat], brief: str = "") -> Debate:
    """A draft as ``debates.get`` reads it back."""
    return Debate(
        id=UUID(int=1), workspace_id="team_x", title="", topic="T", brief=brief, language="en",
        config={}, status="draft", status_reason=None, created_by="u",
        created_at=datetime(2026, 11, 25, tzinfo=UTC), ended_at=None, started_at=None,
        round=0, rounds=5, seats_by_kind={}, last_seq=1,
        seats=[SeatOut(id=UUID(int=n + 2), position=n, status="active", **s.model_dump())
               for n, s in enumerate(seats)],
    )  # fmt: skip


@pytest.mark.parametrize(
    ("seats", "brief", "fields"),
    [
        ([*seated(SEATS + 1), JUDGE], "", [TOO_MANY]),
        (seated(2), "x" * (BRIEF + 1), [TOO_LONG]),
        # the engine refuses a text before it looks at the roster: one answer names one limit
        (seated(SEATS + 1), "x" * (BRIEF + 1), [TOO_LONG]),
    ],
)  # fmt: skip
def test_start_refuses_what_the_engine_would_refuse_and_names_the_limit(seats, brief, fields):
    with pytest.raises(ApiError) as refused:
        control.refuse_unrunnable(draft(seats, brief))
    assert refused.value.code == "VALIDATION_ERROR" and refused.value.status == 400
    assert refused.value.details == {"fields": fields}


def test_start_refuses_a_roster_refused_for_its_names():
    """Two names that differ only in case pass the service and fail the engine; start says so."""
    DebateFields(topic="T", seats=[Seat(name="seat 0", stance="neutral", kind="human"),
                                   Seat(name="SEAT 0", stance="neutral", kind="human")])  # fmt: skip
    with pytest.raises(ApiError) as refused:
        control.refuse_unrunnable(draft(seated(2)[:1] + [Seat(name="SEAT 0", stance="neutral",
                                                             kind="human")]))  # fmt: skip
    assert refused.value.details == {"fields": [{"field": "seats", "reason": "invalid"}]}


def test_a_draft_within_the_limits_is_not_refused():
    control.refuse_unrunnable(draft([*seated(SEATS), JUDGE], "x" * BRIEF))
    control.refuse_unrunnable(draft(seated(2)))


@pytest.mark.parametrize("name", ["Human", "SYSTEM", "moderator"])
def test_a_seat_takes_no_name_the_engine_writes_its_own_lines_under(name):
    """R1 lenses:ADENG-6: a seat named as the engine names the room's notes or its notices is
    skipped when such a line is read as the seat's speech."""
    seats = [
        Seat(name=name, stance="neutral", kind="human"),
        Seat(name="Ana", stance="support", kind="claude_code"),
    ]
    with pytest.raises(ValidationError, match="the engine writes"):
        DebateFields(topic="T", seats=seats)
    with pytest.raises(ApiError) as refused:
        control.refuse_unrunnable(draft(seats))
    assert refused.value.code == "VALIDATION_ERROR"


def test_a_debater_is_not_named_as_the_verdict_and_a_judge_seat_keeps_the_product_s_name():
    """R1 lenses:ADENG-6: the verdict is written under the name Judge, so a debater does not take
    it; the judge seat itself is named Judge by the CLI, the web form and the proof."""
    judge = Seat(name="Judge", stance="support", kind="claude_code")
    with pytest.raises(ValidationError, match="the engine writes"):
        DebateFields(topic="T", seats=[judge, Seat(name="Ana", stance="oppose", kind="human")])
    DebateFields(topic="T", seats=[JUDGE, *seated(2)])
    control.refuse_unrunnable(draft([JUDGE, *seated(2)]))
