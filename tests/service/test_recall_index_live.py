"""The semantic recall on services with a search index (I-086, NEW-691; wave L row L.6).

Its run is the owner's. The case is written here, and by 2026-11-29 it had run on no platform
with a search index (the lane may start no search stack): what it stands on is read from the
code of both repositories, and the first run confirms it. What has run, on the gate's platform
through the tier-2 driver (2026-11-29; that platform has no index): the no-index case passed;
the index case stopped where it must on such a platform, at its wait; and with the index stood
in at the door for one uncommitted run, the rest of its body passed. The index's own answer is
what the owner's run shows.

Each test makes one person, one team of theirs, and one earlier debate in the team's memory,
written through agents_memory's front door with the calls publish makes (labelled one-line
summaries, design 12 section 9.3), its title sharing no token with a new debate's topic.
agents_memory copies each line into its search index on its own (a pool of two workers, each
waiting up to 30 s for the index to parse one line), so the index case asks the index as recall
at start asks (``search_memory`` with the topic, ten hits) until it points at the earlier debate
and at the new debate's own lines. Then:

1. With the index: starting the new debate recalls the earlier one. Before that the real rows
   and the real answer are held to recall's two rules: the title alone takes neither debate, and
   ``by_search`` on the real answer takes the earlier one. The ``memory.recalled`` event then
   says ``method: semantic`` with the earlier debate and its lines, never the new debate itself
   though the index points at its lines too, and the result's ``memory.recalled`` names it.
2. With no index: the same recall where the platform answers as one with no search index (an
   empty ``results`` and a ``RAGFLOW_UNCONFIGURED`` warning, put in place of the
   ``search_memory`` answer for this one debate; every other call is the real platform) finds
   nothing by title: ``none``, ``title``, no investigation and no line.

What the run needs, all from the environment and never from a secrets file (ruling F100: the
case opens no database and holds no DSN, so it runs on a live stack whatever its database is
named):

- agents_debate's own settings, as ``scripts/secrets.sh`` builds them, for the in-process API
  (``AD_DSN`` at least);
- ``AD_PLATFORM_URL``, the platform or its gateway;
- the person's credential, ``AD_SEARCH_INDEX_KEY``: a personal key (``sk_am_``, minted with
  ``am --profile local --as <name> keys create``) or a session (``ams_``), pinned to no
  workspace. Where the tier-2 settings are (a throwaway database named with ``qa`` or
  ``test``), an account is made instead, as the other tier-2 tests make one.

The opt-in is ``AD_SEARCH_INDEX_LIVE=1``. Without it the file prints
``SKIPPED: AD_SEARCH_INDEX_LIVE`` and carries no ``tier2`` mark, so the gate's tier-2 step,
which fails on a skipped marked test, does not select it.

Make the run with the runner stopped. A live runner that offers ``claude_code`` claims the case's
debates within a second of their start (it polls the queue every second,
``agents_debate/runner/__init__.py``, ``IDLE_SECONDS``), the seats being ``claude_code``: a claimed
debate runs on the owner's host (a readiness probe and the read canary, then a real Claude Code
child on its first turn) until the case's stop reaches its runner, which kills the child; and the
no-index control, which asks ``stop`` about a hundred milliseconds after its start and reads
``stopped`` at once, fails on a claimed debate, which is ``running`` until its runner ends it
(WS-3). The teardown stands a claim (``clean_up``): each debate is stopped, read until it is no
longer queued, running or paused (bounded, ``END_SECONDS``), then deleted, and every debate and
the team archive are tried whatever one answered, the failures raised together at the end; before,
the first refused delete stopped the teardown and the team was never archived. Its logic is read
on a stand-in API in ``tests/test_recall_index_cleanup.py``. A run that is killed runs no teardown
at all: its team, its debates and their lines in memory stay for the owner's retention run.

What the first run must confirm:

- that ``search_memory`` answers in full for the team (``results`` and ``workspace_id``, no
  ``warnings``), each hit's ``metadata`` holding ``namespace: "investigation"`` and
  ``thread_id``, the investigation id (agents_memory ``ragflow_memory_ops.py``,
  ``_search_httpx``);
- that a personal key or a session in ``AD_SEARCH_INDEX_KEY`` is accepted as the owner of the
  team, the writer of the memory calls and the host of the debates (the path that has run is
  the other one, an account made by the gate's command);
- that both debates' lines are in the index within ``INDEX_SECONDS``;
- that the answer comes within recall's bound (``SEARCH_SECONDS``, 1.5 s): past it recall keeps
  the title match and the event says ``title``; a failure says how long the direct ask took;
- that the topic's ten hits hold the earlier debate's lines beside the new debate's own (recall
  asks ``top_k=10`` and no minimum score);
- the cleanup: the debates are stopped, deleted through AD's face once ended, and the team is
  archived through agents_memory's (``DELETE /am/v1/teams/{id}``), as agents_memory's browser
  suite cleans up; the next retention run purges an archived team's memory.
"""

import os
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from agents_debate.service.debate_schema import (
    LIVE as LIVE_STATUSES,
)  # not the opt-in ``LIVE`` below
from agents_debate.service.recall import LISTED, SEARCH_SECONDS, by_search, by_title, topic_tokens
from tests.service.support import Person, new_team, person
from tests.tier2 import QA_DSN

#: The opt-in. Marked ``tier2`` only when it is set: the gate's tier-2 step selects that mark
#: and fails on a skipped test, and this case is skipped wherever the owner's stack is not up.
LIVE = os.environ.get("AD_SEARCH_INDEX_LIVE") == "1"
pytestmark = (
    [pytest.mark.tier2] if LIVE else [pytest.mark.skip(reason="SKIPPED: AD_SEARCH_INDEX_LIVE")]
)
KEY = "AD_SEARCH_INDEX_KEY"
SEATS = [
    {"name": "Lin", "stance": "support", "kind": "claude_code"},
    {"name": "Omar", "stance": "oppose", "kind": "claude_code"},
]
EARLIER_TITLE = "Housing supply policy"
TOPIC = "Does rent control work?"
#: The lines of each debate, as publish labels them (design 12 section 9.3).
EARLIER = {
    "agreed": "[A1 agreed] Lin (support): Permitting delays cut new housing supply.",
    "question": "[Q2 unanswered question] Omar: How long do building approvals take?",
    "ruled_out": "[B2] Omar (oppose): Developers withhold land.",
    "reason": "conceded by Omar in round 3 after Lin: Housing starts rose last year.",
}
OWN = {
    "agreed": "[A1 agreed] Lin (support): Rent control keeps rents below the market.",
    "question": "[Q2 unanswered question] Omar: Who gains from a rent cap?",
    "ruled_out": "[B2] Omar (oppose): Landlords leave the market.",
    "reason": "conceded by Omar in round 3 after Lin: Vacancy rates stayed flat.",
}
#: What a platform with no search index answers ``search_memory``: agents_memory's guard turns
#: its degraded flag into this warning entry (recall reads that there is one, never its text).
NO_INDEX = {"code": "RAGFLOW_UNCONFIGURED", "message": "No index.", "details": {}}
INDEX_SECONDS = 180  # how long the case waits for the platform to copy both debates into the index
ASK_EVERY = 2
#: The teardown's wait for a debate a runner claimed: a runner ends a stopped debate within
#: seconds of seeing the stop, and a lease runs out within about half a minute.
END_SECONDS = 60
POLL_EVERY = 0.5


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


def host() -> Person:
    """The one person of the case, the owner of its team and the host of its debates."""
    key = os.environ.get(KEY, "")
    if key:
        who = Platform().principal(key)
        return Person(who.user_id, who.email or "", key)
    if not QA_DSN:
        pytest.fail(f"set {KEY} to a personal key or a session of the stack's platform")
    return person()  # a stack with the tier-2 settings: an account made as the other tests make one


def seed(door: MemoryFrontDoor, who: Person, team: str, investigation: str, title: str, lines):
    """One ended debate in memory, as publish writes it."""

    def call(tool: str, key: str, **arguments) -> None:
        arguments |= {"investigation_id": investigation, "idempotency_key": f"ad:{key}"}
        door.call(tool, who.token, team, arguments)

    call("start_investigation", f"{investigation}:start", title=title)
    call("record_finding", f"{investigation}:claim:A1", status="decided", summary=lines["agreed"],
         detail={"schema": "debate/1", "kind": "claim", "label": "A1"})  # fmt: skip
    call("record_finding", f"{investigation}:question:Q2", status="open", summary=lines["question"],
         detail={"schema": "debate/1", "kind": "question", "label": "Q2"})  # fmt: skip
    call("record_ruled_out", f"{investigation}:conceded:B2", direction=lines["ruled_out"],
         reason=lines["reason"])  # fmt: skip


def recalled(api, who, team: str, debate: str) -> tuple[list[str], dict]:
    """The stored types of ``debate`` and its ``memory.recalled`` payload, as a member reads them."""
    items = api.get(f"/ad/v1/w/{team}/debates/{debate}/events", headers=auth(who),
                    params={"after_seq": 0, "limit": 200}).json()["items"]  # fmt: skip
    types = [item["type"] for item in items]
    return types, next(item["payload"] for item in items if item["type"] == "memory.recalled")


def pointed(answer: dict) -> set[str]:
    """The investigations an answer to ``search_memory`` points at."""
    found = set()
    for hit in answer.get("results") or []:
        meta = (hit.get("metadata") or {}) if isinstance(hit, dict) else {}
        if meta.get("namespace") == "investigation" and meta.get("thread_id"):
            found.add(meta["thread_id"])
    return found


def waited(
    door: MemoryFrontDoor, who: Person, team: str, *investigations: str
) -> tuple[dict, float]:
    """Ask the index as recall at start asks until it points at every one of ``investigations``:
    the last answer, and how long that ask took. Fails at once when the platform says it has no
    search index, and at ``INDEX_SECONDS`` otherwise, saying what the last answer held."""
    deadline = time.monotonic() + INDEX_SECONDS
    while True:
        began = time.monotonic()
        answer = door.call("search_memory", who.token, team, {"query": TOPIC, "top_k": 10})
        took = time.monotonic() - began
        missing = [one for one in investigations if one not in pointed(answer)]
        if not missing:
            return answer, took
        warnings = [warning.get("code") for warning in answer.get("warnings") or []]
        if "RAGFLOW_UNCONFIGURED" in warnings:
            pytest.fail(
                "the platform has no search index: search_memory answers"
                " RAGFLOW_UNCONFIGURED, so this stack cannot run the index case"
            )
        if time.monotonic() >= deadline:
            pytest.fail(
                f"after {INDEX_SECONDS} s the index points at none of {missing} for"
                f" {TOPIC!r}: the last answer held"
                f" {len(answer.get('results') or [])} hits pointing at {pointed(answer)},"
                f" warnings {warnings}, and took {took:.2f} s"
            )
        time.sleep(ASK_EVERY)


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def waited_ended(api, who, team: str, debate: str, *, clock, sleep) -> None:
    """Read ``debate`` until it is no longer queued, running or paused, and so may be deleted.
    Bounded by ``END_SECONDS``: a runner that claimed the debate ends it within seconds of the stop,
    where a debate no runner holds ends at the stop (``control.stop``)."""
    deadline = clock() + END_SECONDS
    while True:
        found = api.get(f"/ad/v1/w/{team}/debates/{debate}", headers=auth(who)).json()["status"]
        if found not in LIVE_STATUSES:
            return
        if clock() >= deadline:
            raise AssertionError(f"after {END_SECONDS} s the debate {debate} is still {found}")
        sleep(POLL_EVERY)


def clean_up(api, who, team: str, made: list, archive, *, clock=time.monotonic, sleep=time.sleep):
    """The teardown: each debate stopped, waited for until it is no longer live, then deleted, and
    the team archived (``archive``). Every debate and the archive are tried whatever the step
    before answered, and what was left behind is raised once at the end: before, the first refused
    delete stopped the teardown and the team was never archived (WS-3). Its logic is read on a
    stand-in API in ``tests/test_recall_index_cleanup.py``."""
    left = []
    for debate in made:
        try:
            api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(who))
            waited_ended(api, who, team, debate, clock=clock, sleep=sleep)
            deleted = api.delete(f"/ad/v1/w/{team}/debates/{debate}", headers=auth(who))
            assert deleted.status_code == 204, f"the debate {debate}: {deleted.text}"
        except Exception as error:  # named and raised below with the rest
            left.append(repr(error))
    try:
        archive()
    except Exception as error:
        left.append(f"the team {team}: {error!r}")
    assert not left, "the cleanup left behind: " + "; ".join(left)


@pytest.fixture
def workspace(api):
    """The person, their team, and the debates the test starts: each deleted afterwards, then
    the team archived, so nothing of the case stays in the owner's debate store or memory
    (``clean_up``)."""
    who = host()
    team = new_team(who)
    made = []
    yield SimpleNamespace(who=who, team=team, made=made)
    clean_up(
        api, who, team, made,
        lambda: Platform().call("DELETE", f"/teams/{team}", bearer=who.token, json={"confirm_name": team}),
    )  # fmt: skip


@pytest.fixture
def earlier(workspace):
    """The earlier debate, in the team's memory."""
    debate = str(uuid.uuid4())
    seed(MemoryFrontDoor(Platform()), workspace.who, workspace.team, debate, EARLIER_TITLE, EARLIER)
    return debate


def test_the_index_recalls_an_earlier_debate_whose_title_shares_no_token_with_the_topic(
    api, workspace, earlier
):
    who, team = workspace.who, workspace.team
    door = MemoryFrontDoor(Platform())
    debate = api.post(f"/ad/v1/w/{team}/debates", headers=auth(who),
                      json={"topic": TOPIC, "seats": SEATS}).json()["id"]  # fmt: skip
    workspace.made.append(debate)
    seed(
        door, who, team, debate, TOPIC, OWN
    )  # its own lines in memory, titled as publish titles them
    answer, took = waited(door, who, team, earlier, debate)

    rows = door.call("list_investigations", who.token, team, {"limit": LISTED})["investigations"]
    assert not topic_tokens(EARLIER_TITLE) & topic_tokens(TOPIC)
    assert by_title(rows, TOPIC, debate) == []  # the title alone takes neither debate
    assert [row["id"] for row in by_search(answer, rows, debate)] == [earlier]  # the rule on it

    started = api.post(f"/ad/v1/w/{team}/debates/{debate}/start", headers=auth(who))
    assert started.status_code == 200 and started.json()["status"] == "queued", started.text
    types, event = recalled(api, who, team, debate)
    assert types[-2:] == ["memory.recalled", "debate.queued"]
    assert (event["status"], event["method"]) == ("ok", "semantic"), (
        f"the index answered a hit in {took:.2f} s when asked directly; recall waits"
        f" {SEARCH_SECONDS} s for it"
    )
    # The earlier debate alone: never itself, though the index points at its lines too.
    assert event["investigations"] == [{"id": earlier, "title": EARLIER_TITLE}]
    lines = event["lines"]
    prefix = f'"{EARLIER_TITLE}" ('
    assert all(line.split("] ", 1)[1].startswith(prefix) for line in lines), lines
    assert any(line.endswith(EARLIER["agreed"]) for line in lines)
    assert len(event["gaps"]) == len(lines)
    api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(who))
    result = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(who)).json()
    assert result["memory"] == {
        "recalled": [{"id": earlier, "title": EARLIER_TITLE}],
        "shared_with_remote": False,
        "published": None,
    }


def test_with_no_index_the_same_recall_finds_nothing_by_title(api, workspace, earlier, monkeypatch):
    who, team = workspace.who, workspace.team
    real = MemoryFrontDoor.call

    def as_a_platform_with_no_index(self, tool, bearer, place, arguments, **options):
        if tool == "search_memory":
            return {"results": [], "workspace_id": arguments.get("workspace_id"),
                    "warnings": [NO_INDEX]}  # fmt: skip
        return real(self, tool, bearer, place, arguments, **options)

    monkeypatch.setattr(MemoryFrontDoor, "call", as_a_platform_with_no_index)
    made = api.post(f"/ad/v1/w/{team}/debates", headers=auth(who),
                    json={"topic": TOPIC, "seats": SEATS, "start": True}).json()  # fmt: skip
    workspace.made.append(made["id"])

    types, event = recalled(api, who, team, made["id"])
    assert types[-2:] == ["memory.recalled", "debate.queued"]
    assert (event["status"], event["method"], event["investigations"], event["lines"]) == (
        "none", "title", [], []
    )  # fmt: skip
    door = MemoryFrontDoor(Platform())
    rows = door.call("list_investigations", who.token, team, {"limit": LISTED})["investigations"]
    assert earlier in {row["id"] for row in rows}  # nothing was recalled though memory holds it
    assert (
        by_title(rows, TOPIC, made["id"]) == []
    )  # and no title there shares a token with the topic
    stopped = api.post(f"/ad/v1/w/{team}/debates/{made['id']}/stop", headers=auth(who))
    assert stopped.json()["status"] == "stopped"
    result = api.get(f"/ad/v1/w/{team}/debates/{made['id']}/result", headers=auth(who)).json()
    assert result["memory"]["recalled"] == []
