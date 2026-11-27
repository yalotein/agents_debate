"""The limits the web form, the service and the engine share have one source (I-061).

The engine runs what the design names: 2 to 8 debater seats (design 10 section 6, design 11
section 5) and a decision brief of at most 20,000 characters (design 10 section 4). The service's
request bounds are read from the engine's own constants, and the web form's ``limits.json`` from
the service's schema (``web/scripts/check-api.mjs``), so the three cannot disagree again.
``debates.start`` refuses, before anything is queued, a draft the runner's engine would refuse,
and one whose workspace has ten debates queued (the design's size limit); that the route leaves
the draft as it was, on real services, is in ``service/test_debates_live.py``. The design's other
size limit, two debates running at once, is the store's claim's (``RUNNING_LIMIT``, migration
0009), held to that number on a real Postgres by ``store/test_claim_cap.py``.

The numbers here are the design's, written out: a constant moved alone fails its line.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from pydantic import ValidationError

from agents_debate.errors import ApiError
from agents_debate.i18n import catalogue
from agents_debate.runner.seats import debate_config
from agents_debate.service import control, debates
from agents_debate.service import recall as recall_module
from agents_debate.service.debates import (
    CreateRequest,
    Debate,
    DebateFields,
    Seat,
    SeatOut,
    UpdateRequest,
)

SEATS, BRIEF = 8, 20_000  # the design's limits
TOO_MANY = {"field": "seats", "reason": "too_many", "limit": SEATS}
TOO_LONG = {"field": "brief", "reason": "too_long", "limit": BRIEF}
#: What a seat is named by when it takes a name the engine writes its own lines under (ADFIX-5).
RESERVED = {"field": "seats.0.name", "reason": "reserved"}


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


@pytest.mark.parametrize("name", ["Human", "SYSTEM", "moderator", " judge "])
def test_a_seat_takes_no_name_the_engine_writes_its_own_lines_under(name):
    """R1 lenses:ADENG-6, R1 fixes:ADFIX-5: a seat named as the engine names the room's notes, its
    notices or the verdict is skipped when such a line is read as the seat's speech, so create,
    update and start refuse it. Each names the seat's place and its name, where every path used
    to answer the whole roster as ``invalid``."""
    seats = [
        Seat(name=name, stance="neutral", kind="human"),
        Seat(name="Ana", stance="support", kind="claude_code"),
    ]
    assert debates.reserved_names(seats) == [RESERVED]
    silent = _ctx(0)
    with pytest.raises(ApiError) as refused:
        debates.create(silent, CreateRequest(topic="T", seats=seats))
    assert refused.value.code == "VALIDATION_ERROR" and refused.value.status == 400
    assert refused.value.details == {"fields": [RESERVED]}
    assert silent.conn.statements == []  # refused before anything was written

    with pytest.raises(ApiError) as refused:  # the place the roster sent holds the seat in
        debates.update(silent, UpdateRequest(debate_id=UUID(int=1), seats=seats[::-1]))
    assert refused.value.details == {"fields": [{"field": "seats.1.name", "reason": "reserved"}]}
    assert len(silent.conn.statements) == 1  # the draft's row lock, then the refusal

    with pytest.raises(ApiError) as refused:
        control.refuse_unrunnable(draft(seats))
    assert refused.value.details == {"fields": [RESERVED]}


def test_a_debater_is_not_named_as_the_verdict_and_a_judge_seat_keeps_the_product_s_name():
    """R1 lenses:ADENG-6: the verdict is written under the name Judge, so a debater does not take
    it; the judge seat itself is named Judge by the CLI, the web form and the proof."""
    verdict_taker = Seat(name="JUDGE", stance="support", kind="claude_code")
    with pytest.raises(ApiError) as refused:
        control.refuse_unrunnable(draft([verdict_taker, *seated(2)]))
    assert refused.value.details == {"fields": [RESERVED]}
    notes_taker = Seat(name="Human", stance="judge", kind="claude_code")  # the judge neither
    assert debates.reserved_names([notes_taker]) == [RESERVED]
    assert debates.reserved_names([JUDGE, *seated(2)]) == []  # the judge seat's own name
    control.refuse_unrunnable(draft([JUDGE, *seated(2)]))


class _Conn:
    """Answers a control route's reads as the store would; records every statement. The locked
    row is a draft nobody holds unless told otherwise."""

    def __init__(self, queued: int, status: str = "draft", held: bool = False):
        self.queued, self.status, self.held = queued, status, held
        self.statements: list[tuple[str, object]] = []

    def execute(self, sql, params=None):
        self.statements.append((" ".join(sql.split()), params))
        row = ("u-host", self.status, False, self.held) if "FOR UPDATE" in sql else (self.queued,)
        return SimpleNamespace(fetchone=lambda: row, fetchall=lambda: [])


def _ctx(queued: int):
    """A request's context whose store answers as told: ``queued`` debates of the workspace."""
    return SimpleNamespace(
        conn=_Conn(queued), workspace="team_1", user_id="u-host", request_id=None,
        channel=None, bridge=None, require_host=lambda _who: None,
    )  # fmt: skip


def test_a_workspace_keeps_ten_debates_queued_and_the_next_start_is_refused():
    """R1 lenses:ADSEC-1, ADENG-11: ``WORKSPACE_RUN_LIMIT`` was in the catalogue and no route
    raised it. The design's size limit (design 10 section 6) is ten queued debates per workspace."""
    control.check_queue_room(_ctx(9))  # the last place
    with pytest.raises(ApiError) as refused:
        control.check_queue_room(_ctx(10))
    assert refused.value.code == "WORKSPACE_RUN_LIMIT" and refused.value.status == 429
    assert refused.value.details == {"queued": 10, "limit": 10}
    assert control.QUEUE_LIMIT == 10  # the design's number, written out


def test_the_design_s_two_size_limits_are_written_out_side_by_side():
    """I-077: ten queued is the API's (``check_queue_room``); two running at once is the store's
    claim's (``ad_claim_debate``, migration 0009), and no route raises anything for it. The claim
    is held to this same number on a real Postgres by ``store/test_claim_cap.py``: a number moved
    on one side alone fails there."""
    assert (control.QUEUE_LIMIT, control.RUNNING_LIMIT) == (10, 2)  # the design's, written out


def test_the_queue_limit_s_texts_say_what_is_enforced():
    """R1 fixes:ADFIX-4: the message said the workspace "already runs as many debates as it may"
    and the hint asked to wait for a debate to end, while what is enforced is ten debates
    waiting for a runner; a debate that ends frees no place, a runner taking one does."""
    en, zh = catalogue("en"), catalogue("zh")
    assert (
        f"{control.QUEUE_LIMIT} debates waiting for a runner"
        in en["error.WORKSPACE_RUN_LIMIT.message"]
    )
    assert "Stop a queued debate" in en["error.WORKSPACE_RUN_LIMIT.hint"]
    assert "end" not in en["error.WORKSPACE_RUN_LIMIT.hint"]  # an ended debate frees no place
    assert f"{control.QUEUE_LIMIT} 场辩论在等待运行器" in zh["error.WORKSPACE_RUN_LIMIT.message"]
    assert "停止一场排队中的辩论" in zh["error.WORKSPACE_RUN_LIMIT.hint"]


def test_the_queue_is_counted_under_a_lock_the_workspace_s_starts_share():
    ctx = _ctx(10)

    with pytest.raises(ApiError):
        control.check_queue_room(ctx)

    sqls = [sql for sql, _params in ctx.conn.statements]
    assert len(sqls) == 2
    assert sqls[0] == "SELECT pg_advisory_xact_lock(hashtext(%s))"  # first, so two starts wait
    assert ctx.conn.statements[0][1] == ("team_1",)  # one lock per workspace
    assert sqls[1] == "SELECT count(*) FROM agents_debate.debates WHERE status = 'queued'"


def test_a_resume_back_to_the_queue_needs_room_and_one_back_to_its_runner_counts_none(
    monkeypatch,
):
    """R2 lenses:CRITIC-4: the queue's limit was checked in debates.start alone, so a host passed
    ten queued debates with a pause, a start and a resume: the resume put the paused debate back
    into the queue with no check."""
    monkeypatch.setattr(control, "read", lambda *_args: "the debate as it reads back")
    request = control.ControlRequest(debate_id=UUID(int=1))
    full = _ctx(control.QUEUE_LIMIT)
    full.conn = _Conn(control.QUEUE_LIMIT, status="paused")

    with pytest.raises(ApiError) as refused:
        control.resume(full, request)

    assert refused.value.code == "WORKSPACE_RUN_LIMIT" and refused.value.status == 429
    beginnings = [  # and nothing written
        "SELECT created_by, status, stop_requested_at",  # the row lock: a paused debate
        "SELECT pg_advisory_xact_lock(hashtext(%s))",
        "SELECT count(*) FROM agents_debate.debates WHERE status = 'queued'",
    ]
    sqls = [sql for sql, _params in full.conn.statements]
    assert len(sqls) == len(beginnings)
    for sql, first in zip(sqls, beginnings):
        assert sql.startswith(first), sql

    roomy = _ctx(control.QUEUE_LIMIT - 1)
    roomy.conn = _Conn(control.QUEUE_LIMIT - 1, status="paused")
    control.resume(roomy, request)
    sqls = [sql for sql, _params in roomy.conn.statements]
    queued = next(i for i, sql in enumerate(sqls) if sql.startswith("UPDATE agents_debate.debates"))
    assert sqls[queued - 2].startswith("SELECT pg_advisory_xact_lock")  # the lock and the count
    assert sqls[queued - 1].startswith("SELECT count(*)")  # right before the queue's write

    held = _ctx(control.QUEUE_LIMIT)  # the runner still holds it: back to running, no queue
    held.conn = _Conn(control.QUEUE_LIMIT, status="paused", held=True)
    control.resume(held, request)
    assert not any("pg_advisory" in sql for sql, _params in held.conn.statements)


def test_start_counts_the_queue_after_recall_and_the_cards_right_before_the_queue_write(
    monkeypatch,
):
    """R1 fixes:ADFIX-3: the lock was taken at the start of the transaction and held through the
    waits of recall and of the card check (up to 10 s), so a second start of the workspace waited
    on it under ad_app's 2 s lock_timeout and read STORE_UNAVAILABLE with nothing wrong. It is
    taken after them, with the count, right before the write that queues the draft."""
    order: list[str] = []
    draft = SimpleNamespace(seats=[], from_debate_id=None, topic="T", language="en", config={})
    monkeypatch.setattr(control, "read", lambda *_args: order.append("read") or draft)
    monkeypatch.setattr(control, "refuse_unrunnable", lambda _debate: order.append("engine"))
    monkeypatch.setattr(
        recall_module, "recall", lambda *_args, **_kw: order.append("recall") or {"lines": []}
    )
    monkeypatch.setattr(control, "_check_remote", lambda _ctx, _ids: order.append("cards"))
    request = control.DebateRef(debate_id=UUID(int=1))

    full = _ctx(10)
    with pytest.raises(ApiError) as refused:
        control.start(full, request)
    assert refused.value.code == "WORKSPACE_RUN_LIMIT"
    assert order == [
        "read",
        "engine",
        "recall",
        "cards",
    ]  # refused after them, with nothing written
    sqls = [sql for sql, _params in full.conn.statements]
    beginnings = [
        "SELECT created_by, status, stop_requested_at",  # the draft's row lock
        "SELECT pg_advisory_xact_lock(hashtext(%s))",
        "SELECT count(*) FROM agents_debate.debates WHERE status = 'queued'",
    ]
    assert len(sqls) == 3
    for sql, first in zip(sqls, beginnings):
        assert sql.startswith(first), sql

    roomy = _ctx(9)
    control.start(roomy, request)
    sqls = [sql for sql, _params in roomy.conn.statements]
    queued = next(
        i
        for i, sql in enumerate(sqls)
        if sql.startswith("UPDATE agents_debate.debates SET status = 'queued'")
    )
    assert sqls[queued - 2].startswith("SELECT pg_advisory_xact_lock")  # the lock and the count
    assert sqls[queued - 1].startswith("SELECT count(*)")  # right before the queue's write
