"""The memory contract between agents_debate and agents_memory (design 12 section 9.9; row 8.4).

One file, run on real services by both repos' gates: agents_debate's ``scripts/gate_local.sh
--tier 2``, and agents_memory's ``scripts/gate_local.sh`` (step ``ad-contract``, through this
repo's ``scripts/gate_contract.sh``). Elsewhere it prints ``SKIPPED: AGENTS_MEMORY_TEST_QA_DSN``.
AD reaches memory only through AM's front door, with each caller's own bearer. A and B share a
team (B owns it, so B is a host of A's debate too); C is outside it.

1. The handshake passes, and is asked once per 10 minutes.
2. A publishes an ended debate on a Chinese topic: an agreed claim with a source, a conceded
   claim, a contested claim with a source, a contested claim with a contradicting source, an
   unanswered question, no judge.
3. B's recall shows the agreed line under decided and a ``Ruled out:`` line; each still-open
   line is its summary alone, with why it is open as the ``gap`` code of its item (I-048 a,
   I18N-10), asked for as recall at start asks; B's Workbench shows the sources.
4. A publishes again: the same publication, event ids and row counts; so does B.
5. While A owns an unfinished publish, B is refused with ``CONFLICT`` and nothing is written.
6. C is refused with ``WORKSPACE_NOT_AVAILABLE``, by AD and by AM.
7. No verdict is written.
8. A second debate on a Chinese topic that shares character pairs with the first recalls it by
   title (the gate's AM has no search index, so search is degraded), and not itself; the codes
   reach its ``memory.recalled`` event, one a line.
9. The same round trip works in A's personal workspace.
10. The fields the web app's pages read (row K.7) come through AD's HTTP face as AM sends them:
    a team's invites name each invitee by email, a person's own invites name the inviter, and a
    listed key carries its shape and when it was last used, never the key or its hash.
11. A claim still open that another seat examined keeps its source under its own line in recall,
    beside blind spots that repeat its words and its text and under a seat whose name holds two
    words: the label AD writes into the finding and into the source ties them (R2 lenses:AMMEM-2,
    CRITIC-5).
"""

import json
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agents_debate.engine.judge import no_synthesis
from agents_debate.errors import AmError
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from agents_debate.service.publish import INCLUDE, record
from agents_debate.service.recall import BUDGET_CHARS, LINE_CHARS, shown
from tests.service.support import PASSWORD, ended, join, new_team, person
from tests.store.support import connect
from tests.test_publish import A, B, claim, question, reply, src
from tests.tier2 import PLATFORM_URL, requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"id": A, "name": "Lin", "stance": "support", "kind": "claude_code"},
    {"id": B, "name": "Omar", "stance": "oppose", "kind": "claude_code"},
]
TOPIC = "四天工作制试点：病假与产出"
B2 = "[B2 contested] Omar (oppose): 轮班岗位的病假增加了。"
Q1 = "[Q1 unanswered question] Omar: 轮班岗位怎么办？"
#: The English notes agents_memory used to glue onto a still-open line: on none of them now.
NOTES = ("provenance recorded", "contradicting evidence")
LEDGER = {
    "claims": [
        claim("A1", A, "agreed", "试点公司的病假减少了。",
              [src("https://example.org/uk-pilot", "UK pilot results")],
              [reply(B, 2, "concede", "确实如此。")]),
        claim("B1", B, "conceded", "产出必然下降。",
              replies=[reply(A, 2, "rebut", "试点公司产出持平。"), reply(B, 3, "concede", "有道理。")]),
        claim("A2", A, "contested", "员工士气提高了。",
              [src("https://example.org/morale", "Morale survey")],
              [reply(B, 2, "rebut", "那只是自我报告。")]),
        claim("B2", B, "contested", "轮班岗位的病假增加了。",
              replies=[reply(A, 2, "rebut", "只有一个班组如此。",
                             [src("https://example.org/rota", "Rota log")])]),
    ],
    "questions": [question("Q1", B, "轮班岗位怎么办？")],
    "blind_spots": [{"source": "unanswered_question", "text": "轮班岗位怎么办？", "basis": ["Q1"]}],
}  # fmt: skip
NO_JUDGE = no_synthesis("no judge seat")
COUNTS = {"findings": 5, "open": 4, "ruled_out": 1, "sources": 3}
ROWS = (5, 1, 3)  # what another member reads back: findings, ruled-out directions, sources
#: A seat whose name holds two words, and a claim still open that another seat examined, with a
#: source of its own, beside a blind spot that repeats its words and one that repeats its text
#: (step 11). On the texts alone AM gives the source to the blind spot that repeats the text (its
#: line has fewer words the claim's line has not): the label AD writes into both keeps it under
#: the claim.
TWO_WORD_SEATS = [
    {"id": A, "name": "Nadia Haddad", "stance": "support", "kind": "claude_code"},
    {"id": B, "name": "Omar", "stance": "oppose", "kind": "claude_code"},
]
OPEN_CLAIM = "轮班岗位的病假需要逐月核对。"
SOURCE = "https://example.org/rota-sick"
OPEN_LINE = f"[A1 open] Nadia Haddad (support): {OPEN_CLAIM}"
SPOT = "[blind spot: unanswered_question] 轮班岗位怎么办？"
REPEATED = f"[blind spot: unexamined_claim] {OPEN_CLAIM}"
SHARED_WORDS = {
    "claims": [
        claim("A1", A, "open", OPEN_CLAIM, [src(SOURCE, "Rota sick log")],
              [reply(B, 2, "rebut", "样本太少。")]),
        claim("B1", B, "open", OPEN_CLAIM),  # never examined: written as its blind spot alone
    ],
    "questions": [question("Q1", B, "轮班岗位怎么办？")],
    "blind_spots": [
        {"source": "unanswered_question", "text": "轮班岗位怎么办？", "basis": ["Q1"]},
        {"source": "unexamined_claim", "text": OPEN_CLAIM, "basis": ["B1"]},
    ],
}  # fmt: skip


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


def publish(api, who, workspace: str, debate: str):
    return api.post(f"/ad/v1/w/{workspace}/debates/{debate}/memory-publication", headers=auth(who))


def tool(who, workspace: str, name: str, **arguments) -> dict:
    """A read the contract does not need, straight at AM's front door (as the Workbench does)."""
    if workspace.startswith("team_"):
        arguments["workspace_id"] = workspace
    return Platform().call("POST", f"/tools/{name}", bearer=who.token, json=arguments)[1]


def listed(who, workspace: str) -> dict[str, dict]:
    rows = tool(who, workspace, "list_investigations", limit=200)["investigations"]
    return {row["id"]: row for row in rows}


def rows(who, workspace: str, debate: str) -> tuple[int, int, int]:
    """Findings, ruled-out directions and sources of ``debate`` in AM, read as ``who``."""
    ruled_out = tool(who, workspace, "list_ruled_out", investigation_id=debate, limit=200)
    sources = tool(who, workspace, "get_provenance", investigation_id=debate)
    findings = listed(who, workspace)[debate]["finding_count"]
    return findings, len(ruled_out["ruled_out"]), len(sources["provenance"])


def replay(who, workspace: str, debate: str, doc) -> list:
    """Every call publish makes, sent again as ``who``: AM answers each with its first event."""
    door = MemoryFrontDoor(Platform())
    return [door.call(name, who.token, workspace, {"investigation_id": debate, **arguments})
            .get("event_id") for name, arguments in record(doc, INCLUDE)]  # fmt: skip


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture(scope="module")
def team():
    a, b, c = person(), person(), person()
    team = new_team(b)
    join(b, team, a)
    return SimpleNamespace(a=a, b=b, c=c, id=team)


@pytest.fixture(scope="module")
def published(api, team):
    """Step 2: A's debate, published by A with A's own credential."""
    debate, doc = ended(api, team.a, team.id, TOPIC, SEATS, LEDGER, NO_JUDGE, language="zh")
    done = publish(api, team.a, team.id, debate)
    assert done.status_code == 200, done.text
    return SimpleNamespace(debate=debate, doc=doc, publication=done.json())


def test_the_handshake_passes_once_and_is_cached():
    platform = Platform()
    asked: list[str] = []
    platform.http.hooks["response"].append(lambda r, *a, **k: asked.append(r.request.path_url))
    door, who = MemoryFrontDoor(platform), person()
    door.handshake(who.token)
    door.handshake(who.token)
    assert asked == ["/am/v1/tools"]


def test_a_member_recalls_what_a_host_published_and_no_verdict(team, published):
    publication = published.publication
    assert (publication["investigation_id"], publication["by"]) == (
        published.debate,
        team.a.user_id,
    )
    assert publication["counts"] == COUNTS
    assert rows(team.b, team.id, published.debate) == ROWS

    # The string lists alone, a reader that asks for no items: no model narrative, so no
    # NARRATIVE_FALLBACK either.
    recalled = MemoryFrontDoor(Platform()).call("recall_investigation", team.b.token, team.id,
                                                {"investigation_id": published.debate,
                                                 "budget_chars": 4000,
                                                 "narrative": False})  # fmt: skip
    assert "warnings" not in recalled
    decided, still_open = recalled["decided"], recalled["still_open"]
    assert "[A1 agreed] Lin (support): 试点公司的病假减少了。" in decided
    assert any(line.startswith("Ruled out: [B1] Omar (oppose): 产出必然下降。") for line in decided)
    assert any(line.startswith("[A2 contested] Lin (support): 员工士气提高了。")
               for line in recalled["what_matters_now"])  # fmt: skip
    assert not [line for line in still_open if "[A2 " in line]  # a supporting source: no gap

    # I-048 a (I18N-10): a still-open line is its summary alone, and why it is open is the gap
    # code of its item, asked for as recall at start asks. No note is glued onto a line.
    coded = MemoryFrontDoor(Platform()).call("recall_investigation", team.b.token, team.id,
                                             {"investigation_id": published.debate,
                                              "budget_chars": BUDGET_CHARS,
                                              "narrative": False, "with_items": True})  # fmt: skip
    gaps = {item["summary"]: item["gap"] for item in coded["items"]["still_open"]}
    assert gaps == {Q1: "no_provenance",
                    "[blind spot: unanswered_question] 轮班岗位怎么办？": "no_provenance",
                    B2: "weak_evidence"}  # fmt: skip
    assert sorted(coded["still_open"]) == sorted(gaps)  # every line bare, every line with its code
    assert not [note for note in NOTES if note in json.dumps(coded, ensure_ascii=False)]
    # K:SVC-1: the budget recall at start asks holds every item of this publication, so each
    # line is still there beside its code; nothing is left for AM's placeholders.
    assert coded["budget"]["dropped"] == {
        "what_matters_now": 0, "why": 0, "still_open": 0, "decided": 0, "items": 0
    }  # fmt: skip
    assert "[verdict" not in json.dumps(
        recalled, ensure_ascii=False
    )  # step 7: no judge, no verdict


def test_publishing_again_writes_nothing(api, team, published):
    debate, before = published.debate, rows(team.b, team.id, published.debate)
    events = replay(team.a, team.id, debate, published.doc)
    assert all(events) and len(events) == 1 + 5 + 1 + 3  # start, findings, ruled out, sources
    assert publish(api, team.a, team.id, debate).json() == published.publication
    assert publish(api, team.b, team.id, debate).json() == published.publication  # done: stored
    assert replay(team.a, team.id, debate, published.doc) == events
    assert rows(team.b, team.id, debate) == before


def test_another_host_is_refused_while_the_first_owns_an_unfinished_publish(api, team):
    debate, _ = ended(api, team.a, team.id, TOPIC, SEATS, LEDGER, NO_JUDGE, language="zh")
    with connect("owner") as conn:  # as A's publish leaves it when it stops half-way
        conn.execute("UPDATE agents_debate.debates SET meta = jsonb_set(meta, '{memory}',"
                     " jsonb_build_object('publisher', %s::text)) WHERE id = %s",
                     (team.a.user_id, debate))  # fmt: skip
    refused = publish(api, team.b, team.id, debate)
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "CONFLICT"
    assert refused.json()["error"]["details"]["publisher"] == team.a.user_id
    assert debate not in listed(team.b, team.id)


def test_a_non_member_is_refused_by_both(api, team, published):
    refused = publish(api, team.c, team.id, published.debate)
    assert refused.json()["error"]["code"] == "WORKSPACE_NOT_AVAILABLE"
    with pytest.raises(AmError) as at_am:
        MemoryFrontDoor(Platform()).call("recall_investigation", team.c.token, team.id,
                                         {"investigation_id": published.debate})  # fmt: skip
    assert at_am.value.code == "WORKSPACE_NOT_AVAILABLE"


def test_a_member_sees_the_sources_in_the_workbench(team, published):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(locale="en-US")
            page.goto(f"{PLATFORM_URL}/workbench#/signin")
            page.get_by_label("Email").fill(team.b.email)
            page.get_by_label("Password", exact=True).fill(PASSWORD)
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.wait_for_url("**/workbench#/workspaces")
            # The credential lives in the page only: a change of the hash alone does not reload it.
            page.goto(
                f"{PLATFORM_URL}/workbench#/w/{team.id}/memory/investigations/{published.debate}"
            )
            expect(page.locator("#investigation-title")).to_have_text(TOPIC)
            for title in ("UK pilot results", "Morale survey"):
                expect(page.get_by_text(title)).to_be_visible()
            expect(page.get_by_text("Supports")).to_have_count(2)
            agreed = page.get_by_text(
                "[A1 agreed] Lin (support): 试点公司的病假减少了。", exact=True
            )
            expect(agreed).to_be_visible()
            # Each source sits under its own claim (AD sends the bare claim, the summary is labelled).
            expect(page.locator("li").filter(has=agreed)).to_contain_text("UK pilot results")
            expect(page.get_by_role("heading", name="Other sources")).to_have_count(0)
        finally:
            browser.close()


def test_a_related_chinese_debate_recalls_it_by_title_and_not_itself(api, team, published):
    made = api.post(f"/ad/v1/w/{team.id}/debates", headers=auth(team.b), json={
        "topic": "公司是否应该实行四天工作制？", "seats": [{k: s[k] for k in ("name", "stance", "kind")} for s in SEATS],
        "start": True})  # fmt: skip
    assert made.status_code == 201, made.text
    debate = made.json()["id"]
    with connect("owner") as conn:
        (event,) = conn.execute("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                                " AND type = 'memory.recalled'", (debate,)).fetchone()  # fmt: skip
    api.post(f"/ad/v1/w/{team.id}/debates/{debate}/stop", headers=auth(team.b))
    assert (event["status"], event["method"]) == ("ok", "title")
    assert event["investigations"] == [{"id": published.debate, "title": TOPIC}]
    lines, gaps = event["lines"], event["gaps"]
    assert any("[A1 agreed] Lin (support): 试点公司的病假减少了。" in line for line in lines)
    # Why a still-open line is open reaches the event as a code, one a line; the line is bare.
    assert len(gaps) == len(lines)
    by_code = {line: code for line, code in zip(lines, gaps) if code}
    assert {line.split("): ", 1)[1]: code for line, code in by_code.items()} == {
        Q1: "no_provenance",
        "[blind spot: unanswered_question] 轮班岗位怎么办？": "no_provenance",
        B2: "weak_evidence",
    }  # fmt: skip
    assert not [line for line in lines if any(note in line for note in NOTES)]


def test_the_same_round_trip_works_in_a_personal_workspace(api):
    a = person()
    debate, doc = ended(api, a, "me", f"A four-day week? {uuid.uuid4().hex[:6]}", SEATS, LEDGER,
                        NO_JUDGE)  # fmt: skip
    done = publish(api, a, "me", debate)
    assert done.status_code == 200 and done.json()["counts"] == COUNTS, done.text
    recalled = MemoryFrontDoor(Platform()).call(
        "recall_investigation", a.token, a.user_id, {"investigation_id": debate}
    )
    assert "[A1 agreed] Lin (support): 试点公司的病假减少了。" in recalled["decided"]
    assert rows(a, a.user_id, debate) == ROWS
    assert replay(a, a.user_id, debate, doc) == replay(a, a.user_id, debate, doc)


def test_the_fields_the_pages_read_come_through_agents_debates_http_face(api, team):
    """Step 10 (K:CONTRACT-5): the gap codes are held above; these are the five other fields the
    wave added, each read by a page. AM renames or drops one, its own tests change with it and
    its gate stays green unless this step goes through AD's face as the pages do."""
    guest = person()
    made = api.post(
        f"/ad/v1/w/{team.id}/invites",
        headers=auth(team.b),
        json={"user": guest.email, "role": "member"},
    )
    assert made.status_code == 201, made.text
    listed = api.get(f"/ad/v1/w/{team.id}/invites", headers=auth(team.b))  # its owner reads it
    assert listed.status_code == 200, listed.text
    pending = listed.json()["invites"]
    assert {invite["email"] for invite in pending} == {guest.email}  # the Invites tab
    mine = api.get("/ad/v1/invites", headers=auth(guest)).json()["invites"]
    assert [(invite["invited_by_email"], invite["role"]) for invite in mine] == [
        (team.b.email, "member")
    ]  # the accept page
    key = api.post("/ad/v1/keys", headers=auth(team.a), json={"label": "cli", "password": PASSWORD})
    assert key.status_code == 201, key.text
    minted = key.json()  # the one answer that shows the key
    (listed,) = api.get("/ad/v1/keys", headers=auth(team.a)).json()["keys"]  # the keys page
    assert (listed["key_id"], listed["last_used_at"]) == (minted["key_id"], None)
    assert (listed["key_prefix"], listed["key_last4"]) == (
        minted["api_key"][:10],
        minted["api_key"][-4:],
    )
    assert len(listed["key_prefix"]) <= 10 and len(listed["key_last4"]) <= 4
    assert not {"key_hash", "api_key"} & set(listed)
    assert minted["api_key"] not in json.dumps(listed)


def test_a_large_publication_keeps_its_lines_because_nothing_is_dropped(team, published):
    """K:SVC-1 on AM's own packer: asked as recall at start asks, the answer still holds every
    line of the publication beside every item, so ``shown`` reads each line with its code. The
    live round trip of a publication over the old budget is
    ``tests/service/test_publish_live.py``."""
    coded = MemoryFrontDoor(Platform()).call("recall_investigation", team.b.token, team.id,
                                             {"investigation_id": published.debate,
                                              "budget_chars": BUDGET_CHARS,
                                              "narrative": False, "with_items": True})  # fmt: skip
    found = shown({"title": TOPIC, "last_activity": "2026-11-20"}, coded, "zh")
    said = [(line.split("): ", 1)[1], code) for line, code in found]
    assert said[:2] == [  # the decided lines come first
        ("[A1 agreed] Lin (support): 试点公司的病假减少了。", None),
        ("Ruled out: [B1] Omar (oppose): 产出必然下降。 — Omar 在第 3 轮因 Lin 的反驳让步：试点公司产出持平。", None),
    ]  # fmt: skip
    # Then the still-open lines, each with its code; their order among themselves is AM's.
    assert dict(said[2:]) == {
        Q1: "no_provenance",
        "[blind spot: unanswered_question] 轮班岗位怎么办？": "no_provenance",
        B2: "weak_evidence",
    }  # fmt: skip
    assert len(said) == 5
    assert sum(len(line.split("): ", 1)[1]) + 4 for line, _ in found) <= LINE_CHARS


def test_a_source_stays_under_its_open_claim_beside_blind_spots_that_repeat_its_words(api, team):
    """Step 11 (R2 lenses:AMMEM-2, CRITIC-5). AM gives each source to one finding: the one with
    the label AD writes into the finding's ``detail`` and into the source's ``source_metadata``.
    A blind spot repeats the words, or the whole text, of the claim or question it names, and the
    seat's name holds two words, so on the texts alone the source would go to the blind spot and
    the claim would read as ``no_provenance``. The label, on both sides, keeps it under the claim.
    """
    debate, _ = ended(api, team.a, team.id, "轮班岗位的病假记录要不要逐月核对？", TWO_WORD_SEATS,
                      SHARED_WORDS, NO_JUDGE, language="zh")  # fmt: skip
    done = publish(api, team.a, team.id, debate)
    assert done.status_code == 200, done.text
    assert done.json()["counts"] == {"findings": 4, "open": 4, "ruled_out": 0, "sources": 1}

    coded = MemoryFrontDoor(Platform()).call("recall_investigation", team.b.token, team.id,
                                             {"investigation_id": debate,
                                              "budget_chars": BUDGET_CHARS,
                                              "narrative": False, "with_items": True})  # fmt: skip
    gaps = {item["summary"]: item["gap"] for item in coded["items"]["still_open"]}
    assert gaps == {Q1: "no_provenance", SPOT: "no_provenance", REPEATED: "no_provenance"}
    assert OPEN_LINE in coded["what_matters_now"] and OPEN_LINE not in coded["still_open"]
    # Why: the claim's receipt, under its own line and under no other.
    assert coded["why"] == f"{OPEN_LINE} — support via {SOURCE}"
    provenance = tool(team.b, team.id, "get_provenance", investigation_id=debate)["provenance"]
    assert [(row["claim"], row["stance"], row["source_ref"]) for row in provenance] == [
        (OPEN_CLAIM, "support", SOURCE)
    ]
