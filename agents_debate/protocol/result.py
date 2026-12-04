"""The result document ``debate-result/1`` (design 11 section 8), computed from stored rows.

Everything here except the judge's verdict (``synthesis`` text, recommendation, confidence,
decisive claims) and its ``judge_note`` blind spots is computed in code from the claim ledger,
the seats and the accepted speeches, so every section is present when no judge ran. The claim
map is five lists with one item shape, one per final claim state; ``conceded`` is also the list
of concessions. Seats are named by their ledger letter (``A`` to ``H``); the judge seat has none.
Every text here was written by an agent or a person: untrusted, for the reader to fence.
The document as markdown is written by ``result_markdown.py``.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import re
from typing import Any, Iterable, Literal, Mapping, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from .carried import NOT_EXAMINED, own_state
from .evidence import merge

LETTERS = "ABCDEFGH"
#: The claim map: list name -> the ledger state its claims ended in (design 11 section 4.1).
CLAIM_MAP = {"agreed": "agreed", "contested": "contested", "unanswered_attacks": "unanswered",
             "unexamined": "open", "conceded": "conceded"}  # fmt: skip
#: An image syntax that is still live: ``![`` behind an even number of backslashes.
_IMAGE = re.compile(r"(?<!\\)((?:\\\\)*)!\[")
#: The start of a tag as an HTML reader sees one: ``<`` followed by a letter, ``/`` or ``!``. There
#: is no list of image tags any more (I-054): ``<video>``, ``<svg>``, ``<iframe>``, ``<object>``,
#: ``<link>``, ``<input>``, ``<meta>`` and a ``style`` attribute fetch from an agent's address as
#: ``<img>`` does (DSEC-09), and a list would have to be kept complete.
_TAG = re.compile(r"<(?=[A-Za-z/!])")


def no_images(markdown: str) -> str:
    """Images and tags as text (design 12 section 5): an agent's ``![x](address)`` keeps its ``!``,
    the address stays a link to click, and every tag-shaped ``<`` becomes ``&lt;``, so a viewer of
    the file draws none of the agent's HTML, fetching or harmless, and shows the tag as typed.
    Written this way once, it is left as it is, so a document the server wrote so survives a
    client that writes it again."""
    escaped = _IMAGE.sub(lambda found: f"{found.group(1)}\\![", markdown)
    return _TAG.sub("&lt;", escaped)


#: What an address may not bring into Markdown as itself (ADFIX-1): whitespace ends a link's
#: destination or splits a table cell, a bracket pair with parentheses is a link of its own, a
#: backslash escapes what follows it, and a pipe ends the cell. Each is percent-encoded, which a
#: server reads as the same character.
_ADDRESS = str.maketrans(
    {" ": "%20", "(": "%28", ")": "%29", "[": "%5B", "]": "%5D", "\\": "%5C", "|": "%7C"}
)


def url_text(url: str) -> str:
    """An address a seat wrote, as Markdown text: one line, with what could end a link or start
    one of its own percent-encoded, so it is read as the address and nothing more. The source
    links of both exports and the evidence table write it so (ADFIX-1). The footer refuses
    whitespace in an address; rows stored before it did are written safely all the same."""
    return " ".join(url.split()).translate(_ADDRESS)


class _Doc(BaseModel):
    model_config = ConfigDict(serialize_by_alias=True, validate_by_name=True)


class Seat(_Doc):
    seat_id: UUID
    letter: Optional[str]
    name: str
    stance: str
    kind: str
    model: Optional[str]
    external: bool  # an a2a seat: another organisation's agent
    speeches: int
    failures: int


class Synthesis(_Doc):
    method: str
    text: Optional[str]
    recommendation: Optional[str]
    confidence: Optional[float]
    decisive_claims: list[str]
    decided: bool
    reason: Optional[str]


class Position(_Doc):
    seat: str
    stance: str
    position: str
    confidence: Optional[float]
    would_change_my_mind: str
    round: int


class ReplyItem(_Doc):
    by: str
    round: int
    move: str
    text: str
    answered_round: Optional[int]


class Cause(_Doc):
    by: str
    round: int
    text: str


class ClaimItem(_Doc):
    label: str
    seat: str
    round: int
    text: str
    evidence: list[str]  # source ids (``S1``) in ``evidence``
    replies: list[ReplyItem]
    conceded_round: Optional[int] = None  # a conceded claim: when its owner gave it up
    cause: Optional[Cause] = None  # and the last rebut by another seat before that


class OpenQuestion(_Doc):
    label: str
    text: str
    from_: str = Field(alias="from")  # a seat letter or "room"
    to: Optional[str]
    claim: Optional[str]
    status: str


class BlindSpot(_Doc):
    source: str
    text: str
    basis: list[str]


class Dissent(_Doc):
    seat: str
    position: Optional[str]
    holds: list[str]  # its own claims still contested
    rejects: list[str]  # claims it still rebuts that did not end conceded


class Source(_Doc):
    id: str
    url: str
    title: str
    cited_by: list[str]
    supports: list[str]
    against: list[str]
    reachable: Optional[bool]  # null: not checked, never false
    grounded: Optional[bool]  # null: the hub could not see the seat's tools
    contradicted: bool


class JudgeSeat(_Doc):
    kind: str
    model: Optional[str]


class Method(_Doc):
    speech_contract: Literal["speech/2"] = "speech/2"
    stages: list[str]
    early_stop: bool
    web_search: bool
    judge: Optional[JudgeSeat]
    footers: dict[str, int]  # ledger_parse: ok, failed, absent
    misses: dict[str, int]


class PublishedCounts(_Doc):
    findings: int  # record_finding calls, open ones included
    open: int
    ruled_out: int
    sources: int


class Publication(_Doc):
    """What ``memory.publish`` wrote: one investigation per debate (design 12 section 9.3)."""

    investigation_id: UUID
    by: str  # the host whose own credential wrote it
    at: datetime
    include: list[str]
    counts: PublishedCounts


class Memory(_Doc):
    recalled: list[dict[str, Any]]
    shared_with_remote: bool
    published: Optional[Publication]  # null until a host publishes


class Carried(_Doc):
    """An item a follow-up carried from its parent: open there, as its publication wrote it (B8).

    ``own_state`` is how the follow-up's own claim or question of the same words ended, and
    ``own_label`` its label there (I-039). Labels are the hub's, per debate (``protocol/ledger.py``),
    so the follow-up's item of the carried label is another statement unless its words are the
    same: an item is found by its words (``carried.own_state``). ``not_examined`` and no label
    when this debate took up none.
    """

    from_debate_id: UUID
    label: str  # the parent's claim or question label
    state: str  # its final state in the parent: contested, unanswered or open
    text: str
    own_state: str = NOT_EXAMINED
    own_label: Optional[str] = (
        None  # this debate's label of the claim or question of the same words
    )


class EventRange(_Doc):
    first_seq: Optional[int]
    last_seq: Optional[int]


class Document(_Doc):
    schema_: Literal["debate-result/1"] = Field("debate-result/1", alias="schema")
    debate_id: UUID
    topic: str
    language: Optional[str]
    status: str
    status_reason: Optional[str]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    rounds: int
    seats: list[Seat]
    synthesis: Synthesis
    positions: list[Position]
    agreed: list[ClaimItem]
    contested: list[ClaimItem]
    unanswered_attacks: list[ClaimItem]
    unexamined: list[ClaimItem]
    conceded: list[ClaimItem]
    open_questions: list[OpenQuestion]
    blind_spots: list[BlindSpot]
    dissent: list[Dissent]
    evidence: list[Source]
    method: Method
    memory: Memory
    events: EventRange
    carried: list[Carried] = []  # a follow-up's open items from its parent; added in Wave 8


#: ``build`` was not told what the judge ran on (a document rebuilt from old rows alone).
JUDGE_MODEL_UNKNOWN: Any = object()


def last_footers(
    speeches: Iterable[tuple[Any, Any, Optional[dict[str, Any]]]],
) -> dict[Any, tuple[Any, dict[str, Any]]]:
    """Each seat's last parsed footer: of a seat's speeches that keep one, the last, with the
    round it was said in, by the key each speech names its seat by (a ``(key, round, footer)``
    per speech, a speech without a footer keeping none). The one reading of the rule for the
    result document's ``positions`` (``build``, from the stored rows, by seat letter) and for the
    judge's lines (``positions_text``, from the transcript, by seat name): a speech of no seat
    is kept under its own key for the reader to pass over (I-104)."""
    last: dict[Any, tuple[Any, dict[str, Any]]] = {}
    for seat, round_, footer in speeches:
        if footer:
            last[seat] = (round_, footer)
    return last


def build(
    debate: dict, seats: list[dict], stages: list[str], speeches: list[dict], ledger: dict,
    synthesis: dict, events: tuple, judge_model: Any = JUDGE_MODEL_UNKNOWN,
) -> Document:  # fmt: skip
    """The document. ``debate`` holds id, topic, language, status, status_reason, started_at,
    ended_at, rounds, config and early_stop; ``seats`` are in position order with their speech and failure
    counts; ``speeches`` the ``speech.accepted`` payloads in order, each with ``seat_id`` and
    ``round``; ``ledger`` is ``ledger.get``'s body; ``events`` the first and last seq.
    ``judge_model`` is the model the judge was started with (None: the CLI's own default, or no
    judge was started), which the judge's message keeps; left out, the judge seat's stored model
    is named, as before."""
    rounds = debate.get("rounds") or 0
    letter: dict[Any, str] = {}
    for s in seats:
        if s["stance"] != "judge" and len(letter) < len(LETTERS):
            letter[str(s["id"])] = LETTERS[len(letter)]
    stance = {letter[str(s["id"])]: s["stance"] for s in seats if str(s["id"]) in letter}

    def who(seat_id: Any) -> str:
        return letter.get(str(seat_id), "room") if seat_id is not None else "room"

    positions: dict[str, Position] = {
        seat: Position(
            seat=seat, stance=stance[seat], position=footer["position"],
            confidence=footer.get("confidence"),
            would_change_my_mind=footer.get("would_change_my_mind") or "", round=round_,
        )  # fmt: skip
        for seat, (round_, footer) in last_footers(
            ((who(p["seat_id"]), p["round"], p.get("footer")) for p in speeches)
        ).items()
        if seat != "room"
    }
    footers: Counter = Counter()
    misses: Counter = Counter()
    for p in speeches:
        footers[p.get("ledger_parse") or "absent"] += 1
        misses.update((p.get("ledger") or {}).get("misses") or [])

    sources: dict[str, Source] = {}

    def cite(items: list[dict], by: str, claim: str, side: Optional[str]) -> list[str]:
        ids = []
        for e in items:
            key = e["url"].rstrip("/")
            s = sources.get(key)
            if s is None:
                s = sources[key] = Source(
                    id=f"S{len(sources) + 1}", url=e["url"], title=e.get("title") or "",
                    cited_by=[], supports=[], against=[], reachable=e.get("reachable"),
                    grounded=e.get("grounded"), contradicted=False,
                )  # fmt: skip
            s.title = s.title or e.get("title") or ""
            s.reachable = merge(s.reachable, e.get("reachable"))
            s.grounded = merge(s.grounded, e.get("grounded"))
            s.contradicted = s.contradicted or bool(e.get("contradicted"))
            for field, value in (("cited_by", by), (side, claim)):
                if field and value not in getattr(s, field):
                    getattr(s, field).append(value)
            ids.append(s.id)
        return ids

    claim_map: dict[str, list[ClaimItem]] = {name: [] for name in CLAIM_MAP}
    state_list = {state: name for name, state in CLAIM_MAP.items()}
    dissent: dict[str, Dissent] = {}

    def dissenter(seat: str) -> Dissent:
        held = positions.get(seat)
        return dissent.setdefault(
            seat, Dissent(seat=seat, position=held.position if held else None, holds=[], rejects=[])
        )

    for c in ledger["claims"]:
        owner = who(c["seat_id"])
        own = cite(c["evidence"], owner, c["label"], "supports")
        item = ClaimItem(label=c["label"], seat=owner, round=c["round"], text=c["text"],
                         evidence=own, replies=[])  # fmt: skip
        for r in c["replies"]:
            by = who(r["seat_id"])
            side = "supports" if by == owner else "against" if r["move"] == "rebut" else None
            cite(r["evidence"], by, c["label"], side)
            item.replies.append(ReplyItem(by=by, **{k: r[k] for k in ReplyItem.model_fields
                                                    if k != "by"}))  # fmt: skip
            standing = by != owner and r["move"] == "rebut" and r["withdrawn_round"] is None
            if standing and c["status"] != "conceded" and c["label"] not in dissenter(by).rejects:
                dissent[by].rejects.append(c["label"])
        if c["status"] == "conceded":
            gave_up = [r for r in item.replies if r.by == owner and r.move == "concede"]
            item.conceded_round = gave_up[-1].round if gave_up else None
            last = item.conceded_round or rounds
            before = [r for r in item.replies
                      if r.by != owner and r.move == "rebut" and r.round <= last]  # fmt: skip
            if before:
                item.cause = Cause(by=before[-1].by, round=before[-1].round, text=before[-1].text)
        if c["status"] == "contested" and owner in stance:
            dissenter(owner).holds.append(c["label"])
        claim_map[state_list[c["status"]]].append(item)

    questions = [
        OpenQuestion(label=q["label"], text=q["text"], to=q["to_seat_id"] and who(q["to_seat_id"]),
                     claim=q["claim"], status=q["status"], **{"from": who(q["seat_id"])})
        for q in ledger["questions"]
        if q["status"] != "answered"
    ]  # fmt: skip
    judge = next((s for s in seats if s["stance"] == "judge"), None) or next(
        (s for s in seats if s["kind"] in ("claude_code", "codex")), None
    )
    asked = synthesis.get("method") == "judge_seat" or synthesis.get("reason") == "JUDGE_FAILED"
    config = debate.get("config") or {}
    recalled = debate.get("recalled") or {}
    return Document(
        schema="debate-result/1", debate_id=debate["id"], topic=debate["topic"],
        language=debate.get("language"),
        status=debate["status"], status_reason=debate.get("status_reason"),
        started_at=debate.get("started_at"), ended_at=debate.get("ended_at"),
        rounds=rounds,
        seats=[Seat(seat_id=s["id"], letter=letter.get(str(s["id"])), name=s["name"],
                    stance=s["stance"], kind=s["kind"], model=s.get("model"),
                    external=s["kind"] == "a2a", speeches=s.get("speeches", 0),
                    failures=s.get("failures", 0)) for s in seats],
        synthesis=Synthesis(**synthesis),
        positions=[positions[k] for k in sorted(positions)],
        agreed=claim_map["agreed"], contested=claim_map["contested"],
        unanswered_attacks=claim_map["unanswered_attacks"], unexamined=claim_map["unexamined"],
        conceded=claim_map["conceded"],
        open_questions=questions,
        blind_spots=[BlindSpot(**s) for s in ledger["blind_spots"]],
        dissent=[dissent[k] for k in sorted(dissent)],
        evidence=list(sources.values()),
        method=Method(
            stages=[*stages, *(["judge"] if asked and "judge" not in stages else [])],
            early_stop=bool(debate.get("early_stop")),
            web_search=bool(config.get("web_search", True)),
            judge=JudgeSeat(
                kind=judge["kind"],
                model=judge.get("model") if judge_model is JUDGE_MODEL_UNKNOWN else judge_model,
            )
            if judge
            else None,
            footers=dict(footers), misses=dict(misses),
        ),
        memory=Memory(recalled=recalled.get("investigations") or [],
                      shared_with_remote=recalled.get("shared_with_remote") is True,
                      published=None),
        events=EventRange(first_seq=events[0], last_seq=events[1]),
        carried=[Carried(**{**item, "own_state": state, "own_label": label})
                 for item in recalled.get("carried") or []
                 for state, label in (own_state(ledger, item),)],  # fmt: skip
    )  # fmt: skip


def positions_text(
    messages: Iterable[Mapping[str, Any]], seats: Mapping[str, Mapping[str, Any]]
) -> list[str]:
    """Each seat's final position as one line for a prompt (design 11 section 7): ``positions``
    as ``build`` reads it, here from the transcript (``messages``, an accepted speech keeping its
    parsed footer in ``metadata``) and the engine's ``seats``. A line holds the position a seat
    stated in the last footer of its own that parsed, the round it was said in, the confidence it
    gave and what it said would change its mind; a seat that never spoke, or whose footers never
    parsed, is named as having none. The transcript keeps a speech's prose alone, so the judge
    reads a footer nowhere else. One line per seat, in seat order, whatever line breaks its texts
    hold; the texts are the seat's own, so the caller fences the block and may cut its end."""
    last = last_footers(
        (
            (m.get("agent_name"), m.get("round_number"), (m.get("metadata") or {}).get("footer"))
            for m in messages
        )
    )
    lines: list[str] = []
    for name, seat in seats.items():
        stance = getattr(seat["stance"], "value", seat["stance"])
        who = f"{seat.get('letter') or name} {stance}: "
        if name not in last:
            lines.append(f"{who}(no final position)")
            continue
        round_, footer = last[name]
        sure = (
            f", confidence {footer['confidence']}" if footer.get("confidence") is not None else ""
        )
        move = (
            f" Would change its mind: {' '.join(footer['would_change_my_mind'].split())}"
            if footer.get("would_change_my_mind")
            else ""
        )
        lines.append(f"{who}{' '.join(footer['position'].split())} (round {round_}{sure}){move}")
    return lines
