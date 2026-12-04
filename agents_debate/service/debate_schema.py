"""The shapes of the debates API (design 20 section 3.2): what a request to create, update or
list debates carries, and what a debate reads as.

The operations are in ``debates.py``, which hands these names on to the rest of the service.
``Strict`` and ``Text`` are the base and the string of every service request.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from ..core.config import ENGINE_LINE_NAMES, MAX_AGENTS, MAX_BRIEF_CHARS, MAX_TOPIC_CHARS
from ..protocol.result import CLAIM_MAP, Publication
from . import listed

Status = Literal["draft", "queued", "running", "paused", "completed", "stopped", "failed"]
#: Why a debate waits while it is ``queued`` (I-088), read at each read and never stored:
#: ``runner`` when a running place of its workspace is free and no runner has taken it;
#: ``workspace_running_cap`` while the workspace's places are held by debates live runners hold.
WaitingFor = Literal["runner", "workspace_running_cap"]
Kind = Literal["claude_code", "codex", "connected", "human", "a2a"]
AGENT_KINDS = ("connected", "a2a")  # seats that name a registered agent
LOCAL_KINDS = ("claude_code", "codex")  # the 4th --seat part is the model of these CLIs
LIVE = ("queued", "running", "paused")  # a debate in these states is never deleted
Text = Annotated[str, StringConstraints(strip_whitespace=True)]

#: The final states of a claim as the ledger names them (``protocol/result.py``): what a listed
#: debate's claims are counted by.
CLAIM_STATES = tuple(dict.fromkeys(CLAIM_MAP.values()))


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Seat(Strict):
    name: Text = Field(min_length=1, max_length=80)
    stance: Literal["support", "oppose", "neutral", "judge"]
    kind: Kind
    role: Text = Field("", max_length=500)
    model: Text | None = Field(None, min_length=1, max_length=100)
    agent: Text | None = Field(None, min_length=1, max_length=80)  # a connected or a2a seat's


class Limits(Strict):
    """Wall-clock limits of one run (design 10 section 6). Pauses do not count as duration."""

    max_duration_minutes: int = Field(120, ge=1, le=1440)
    max_pause_minutes: int = Field(1440, ge=1, le=10080)


class MemorySettings(Strict):
    """Recalled lines go to an ``a2a`` seat only when this is on (B22, design 11 section 9.4)."""

    share_with_remote: bool = False


class Settings(Strict):
    rounds: int = Field(5, ge=3, le=20)
    early_stop: bool = True  # skip to closing once the claim ledger settles (design 11 section 5)
    web_search: bool = True
    interventions: Literal["all", "hosts"] = "all"  # "hosts": participants only read (design 10)
    limits: Limits = Field(default_factory=lambda: Limits.model_validate({}))
    memory: MemorySettings = Field(default_factory=lambda: MemorySettings.model_validate({}))


def reserved_names(seats: Sequence[Seat]) -> list[dict[str, str]]:
    """``details.fields`` of the seats that take a name the engine writes its own lines under
    (Human, System and Moderator, and Judge on a debater: ADENG-6), each by its place in the
    roster and its name, so a request can be put right (ADFIX-5: the answer used to name the
    whole roster, ``invalid``). The operations refuse them before a seat is written. The judge
    seat itself keeps the name the product gives it."""
    return [
        {"field": f"seats.{index}.name", "reason": "reserved"}
        for index, seat in enumerate(seats)
        if seat.name.strip().casefold() in ENGINE_LINE_NAMES
        and (seat.stance != "judge" or seat.name.casefold() != "judge")
    ]  # fmt: skip


def _check_seats(seats: list[Seat] | None) -> list[Seat] | None:
    """2 to ``MAX_AGENTS`` debaters, at most one judge, unique names, a model only on a local CLI
    seat. The engine's constants bound what the engine runs (I-061). A seat named as the engine
    names its own lines is not refused here: the operations do it, naming the seat
    (``reserved_names``)."""
    if seats is None:
        return None
    debaters = [seat for seat in seats if seat.stance != "judge"]
    if not 2 <= len(debaters) <= MAX_AGENTS or len(seats) - len(debaters) > 1:
        raise ValueError(f"2 to {MAX_AGENTS} debater seats and at most one judge seat")
    if len({seat.name for seat in seats}) != len(seats):
        raise ValueError("seat names must be unique")
    if any(seat.model and seat.kind not in LOCAL_KINDS for seat in seats):
        raise ValueError("a model is set only on a claude_code or codex seat")
    if any(bool(seat.agent) != (seat.kind in AGENT_KINDS) for seat in seats):
        raise ValueError("a connected or a2a seat, and only such a seat, names its agent")
    if any(seat.stance == "judge" and seat.kind not in LOCAL_KINDS for seat in seats):
        raise ValueError("the judge runs on a claude_code or codex seat")
    return seats


class DebateFields(Strict):
    """The bounds of ``topic``, ``brief`` and ``seats`` are the engine's (I-061); the web form
    reads them from this schema (``web/scripts/check-api.mjs``)."""

    topic: Text = Field(min_length=1, max_length=MAX_TOPIC_CHARS)
    title: Text = Field("", max_length=200)
    brief: Text = Field("", max_length=MAX_BRIEF_CHARS)
    language: Literal["en", "zh"] | None = None  # left out: settled from the topic (ruling F5)
    seats: list[Seat] = Field(min_length=2, max_length=MAX_AGENTS + 1)  # the judge's place is last
    config: Settings = Field(default_factory=lambda: Settings.model_validate({}))

    _seats = field_validator("seats")(_check_seats)


class CreateRequest(DebateFields):
    start: bool = False
    idempotency_key: str | None = Field(None, min_length=1, max_length=128)
    # A follow-up of an ended debate of the workspace (ruling B7): recorded as its parent, whose
    # published result start recalls first. The client copies or carries what it wants. Only a host
    # of that debate may start one (ruling F86): its creator or a workspace owner.
    from_debate_id: UUID | None = None


class DebateRef(Strict):
    debate_id: UUID


class UpdateRequest(DebateRef):
    """Only the fields sent change. ``seats`` and ``config`` are replaced whole."""

    topic: Text | None = Field(None, min_length=1, max_length=MAX_TOPIC_CHARS)
    title: Text | None = Field(None, max_length=200)
    brief: Text | None = Field(None, max_length=MAX_BRIEF_CHARS)
    language: Literal["en", "zh"] | None = None
    seats: list[Seat] | None = Field(None, min_length=2, max_length=MAX_AGENTS + 1)
    config: Settings | None = None

    _seats = field_validator("seats")(_check_seats)


class ListRequest(Strict):
    status: Status | None = None
    mine: bool = False
    q: str | None = Field(None, min_length=1, max_length=200)  # the topic contains it, any case
    limit: int = Field(50, ge=1, le=200)
    cursor: str | None = Field(None, max_length=200)


class SeatOut(Seat):
    id: UUID
    position: int
    status: str
    agent_id: UUID | None = None
    user_id: str | None = None  # who holds a human seat
    external: str | None = None  # an a2a seat: the host its turns go to
    imported_provider: str | None = None  # an imported seat's original provider (F30)


class DebateSummary(BaseModel):
    id: UUID
    title: str
    topic: str
    language: str | None
    status: Status
    status_reason: str | None
    created_by: str
    created_at: datetime
    ended_at: datetime | None
    round: int  # rounds done
    rounds: int  # rounds planned
    seats_by_kind: dict[str, int]
    imported: bool = False  # made by import-archive from an old JSON archive
    from_debate_id: UUID | None = None  # the parent of a follow-up (B7)


class Verdict(BaseModel):
    """What the judge's synthesis of a debate stated, for a row of the list: its recommendation
    and confidence. A synthesis that decided nothing is no verdict."""

    recommendation: str
    confidence: float | None = None


class ListedDebate(DebateSummary):
    """A row of ``debates.list``: the summary with what its record says in short (``listed.py``),
    for the lineage line and the memory page (design 33 sections 7.7 and 7.9)."""

    verdict: Verdict | None = None  # null without a decided synthesis
    claims: dict[str, int] = {}  # by final state, each state named
    carried: list[str] = []  # the labels it carried from its parent (B8)
    recalled: int | None = (
        None  # earlier investigations recalled at its start; null if it never started
    )
    published: Publication | None = None  # what memory.publish wrote for it

    @classmethod
    def of(cls, summary: dict, record: dict | None) -> ListedDebate:
        """The summary as the list's statement gives it, with what ``record`` says of the record
        (nothing, for a debate that has none)."""
        record = record or {}
        verdict, published = listed.verdict_of(record), record.get("published")
        return cls(**summary, verdict=Verdict(**verdict) if verdict else None,
                   claims={state: record.get("claims", {}).get(state, 0) for state in CLAIM_STATES},
                   carried=record.get("carried") or [], recalled=record.get("recalled"),
                   published=Publication.model_validate(published) if published else None)  # fmt: skip


class Debate(DebateSummary):
    workspace_id: str
    brief: str
    config: dict
    started_at: datetime | None
    last_seq: int
    seats: list[SeatOut]
    #: What a queued debate waits for (``WaitingFor``); null for a debate that is not queued.
    waiting_for: WaitingFor | None = None


class DebatePage(BaseModel):
    items: list[ListedDebate]
    next_cursor: str | None
