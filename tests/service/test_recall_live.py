"""Recall at start on real services (gate tier 2; plan row 8.2; design 12 section 9.8).

Debate 1 is written to agents_memory as publish writes a result (labelled one-line summaries,
design 12 section 9.3), through the front door with its host's own bearer, plus one line another
tool wrote. Debate 2, on a Chinese topic that shares character pairs with debate 1's title,
recalls it by title (the gate's AM has no search index, so search is degraded): labelled lines
with speaker and stance, the unlabelled line marked, never itself, in the ``memory.recalled``
event before ``debate.queued`` and in the result's ``memory.recalled``. An unrelated topic
recalls nothing.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from tests.service.support import join, new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": "Lin", "stance": "support", "kind": "claude_code"},
    {"name": "Omar", "stance": "oppose", "kind": "claude_code"},
]
EARLIER_TITLE = "四天工作制试点：病假与产出"


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


def seed(door: MemoryFrontDoor, who, team: str, investigation: str, title: str) -> None:
    """One ended debate in memory, as publish (row 8.3) writes it."""

    def call(tool: str, key: str, **arguments) -> None:
        arguments |= {"investigation_id": investigation, "idempotency_key": f"ad:{key}"}
        door.call(tool, who.token, team, arguments)

    call("start_investigation", f"{investigation}:start", title=title)
    call("record_finding", f"{investigation}:claim:A1", status="decided",
         summary="[A1 agreed] Lin (support): 试点公司病假减少了 ZZ-RECALL-A1",
         detail={"schema": "debate/1", "kind": "claim", "label": "A1"})  # fmt: skip
    call("record_finding", f"{investigation}:question:Q2", status="open",
         summary="[Q2 unanswered question] Omar: 轮班岗位怎么办？",
         detail={"schema": "debate/1", "kind": "question", "label": "Q2"})  # fmt: skip
    call("record_ruled_out", f"{investigation}:conceded:B2",
         direction="[B2] Omar (oppose): 产出必然下降。",
         reason="conceded by Omar in round 3 after Lin: 试点公司产出持平。")  # fmt: skip
    call("record_finding", f"{investigation}:note", status="decided",
         summary="另一个工具写的笔记 ZZ-UNLABELLED", detail={})  # fmt: skip


def recalled(debate: str) -> tuple[list[str], dict]:
    with connect("owner") as conn:
        rows = conn.execute(
            "SELECT type, payload FROM agents_debate.events WHERE debate_id = %s ORDER BY seq",
            (debate,),
        ).fetchall()
    types = [t for t, _ in rows]
    return types, next(p for t, p in rows if t == "memory.recalled")


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def test_a_related_chinese_debate_recalls_the_earlier_one_with_labels_and_never_itself(api):
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    door = MemoryFrontDoor(Platform())
    earlier = str(uuid.uuid4())
    seed(door, a, team, earlier, EARLIER_TITLE)

    made = api.post(f"/ad/v1/w/{team}/debates", headers=auth(b),
                    json={"topic": "公司是否应该实行四天工作制？", "seats": SEATS}).json()  # fmt: skip
    debate = made["id"]
    seed(door, b, team, debate, "公司是否应该实行四天工作制？ ZZ-SELF")  # it must not see itself
    started = api.post(f"/ad/v1/w/{team}/debates/{debate}/start", headers=auth(b))
    assert started.status_code == 200 and started.json()["status"] == "queued", started.text

    types, event = recalled(debate)
    assert types[-2:] == ["memory.recalled", "debate.queued"]
    assert (event["status"], event["method"], event["shared_with_remote"]) == ("ok", "title", False)
    assert event["investigations"] == [{"id": earlier, "title": EARLIER_TITLE}]
    lines = event["lines"]
    assert not any("ZZ-SELF" in line for line in lines)
    prefix = f'"{EARLIER_TITLE}" ('
    assert all(line.split("] ", 1)[1].startswith(prefix) for line in lines), lines
    by_label = {line.split("]", 1)[0][1:]: line for line in lines}
    assert (
        "[A1 agreed] Lin (support): 试点公司病假减少了 ZZ-RECALL-A1" in by_label["早先已达成一致"]
    )
    assert "Ruled out: [B2] Omar (oppose): 产出必然下降。" in by_label["早先已被放弃"]
    assert "ZZ-UNLABELLED" in by_label["无标注"]
    assert "[Q2 unanswered question] Omar: 轮班岗位怎么办？" in by_label["未有定论"]
    # I-048 a (I18N-10): the still-open line is bare, no English note glued to it, and why it is
    # open is the gap code beside it in the event, one a line.
    (bare,) = [line for line in lines if "[Q2 " in line]
    assert bare.endswith("[Q2 unanswered question] Omar: 轮班岗位怎么办？")
    assert len(event["gaps"]) == len(lines)
    assert [code for code in event["gaps"] if code] == ["no_provenance"]

    stopped = api.post(f"/ad/v1/w/{team}/debates/{debate}/stop", headers=auth(b))
    assert stopped.json()["status"] == "stopped"  # nothing is left queued for a runner test
    result = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a)).json()
    assert result["memory"] == {
        "recalled": [{"id": earlier, "title": EARLIER_TITLE}],
        "shared_with_remote": False,
        "published": None,
    }


def test_an_unrelated_topic_recalls_nothing(api):
    a = person()
    door = MemoryFrontDoor(Platform())
    seed(door, a, a.user_id, str(uuid.uuid4()), EARLIER_TITLE)
    made = api.post("/ad/v1/w/me/debates", headers=auth(a), json={
        "topic": "Should cities ban cars downtown?", "seats": SEATS, "start": True}).json()  # fmt: skip
    _types, event = recalled(made["id"])
    assert (event["status"], event["method"], event["lines"]) == ("none", "title", [])
    api.post(f"/ad/v1/w/me/debates/{made['id']}/stop", headers=auth(a))
