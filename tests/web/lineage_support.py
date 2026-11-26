"""The follow-up and lineage Check's helpers (``tests/web/test_followup_lineage_live.py``): the
eight looks of a state with its keyboard walk, what a link brings into view, a human seat played
through the turn routes, a result waited for, and the follow-up dialog's fixtures and brief.

A ``prepare`` goes by test id, role and structure, never by a word: the states are captured in
Chinese too.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from agents_debate.service.publish import INCLUDE
from tests import test_publish as fixture
from tests.runner.scripted import JOIN, SPOKEN, TOPIC, say
from tests.service import support
from tests.web import join_support as flow
from tests.web.test_two_browsers_live import capture, keyboard_walk

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

PHONE = {"width": 390, "height": 844}
PICKED = re.compile(r"\bpicked\b")  # a class among others
#: Whether an element is on screen where a page's fixed bands leave it: below the room's turn strip
#: (and the catch-up card under it) and, when it fits in between, above the room's composer or a
#: phone's bottom tab bar.
CLEAR = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const box = el.getBoundingClientRect();
  const shown = (e) => e && e.getClientRects().length > 0 && getComputedStyle(e).position !== 'static';
  const strip = document.querySelector('.sticky-strip'), bar = document.querySelector('.dock, nav.bottom');
  const top = shown(strip) ? strip.getBoundingClientRect().bottom : 0;
  const bottom = shown(bar) ? bar.getBoundingClientRect().top : innerHeight;
  const fits = box.height <= bottom - top;
  return { clear: box.height > 0 && box.top >= top - 1 && (fits ? box.bottom <= bottom + 1 : box.top < bottom),
           at: [box.top, box.bottom].map(Math.round), free: [top, bottom].map(Math.round) };
}"""


def query_of(url: str) -> dict[str, list[str]]:
    """The query of an address, parsed."""
    return parse_qs(urlsplit(url).query)


def look(browser, base: str, states: dict, email: str) -> None:
    """The eight looks of every state, then the keyboard walk of each (the join Check's ``look``)."""
    capture(browser, base, states, email)
    keyboard_walk(browser, base, states, email)


def brought(page, selector: str) -> None:
    """The element is on screen, where the page's fixed bands leave it. The page is not yet as it will be
    when the element appears (the composer takes its full height, the catch-up card comes): it keeps
    what the link names clear as that lands, so this waits for it."""
    expect(page.locator(selector)).to_be_in_viewport()
    held = (
        f"() => {{ const shown = ({CLEAR})({json.dumps(selector)}); return shown && shown.clear }}"
    )
    try:
        page.wait_for_function(held)
    except playwright.TimeoutError:
        raise AssertionError(f"{selector} at {page.evaluate(CLEAR, selector)}") from None


#: The statuses a report has, once the debate has ended.
ENDED = ("completed", "stopped", "failed")


def played(api: httpx.Client, team: str, debate: str, holder, footer: dict | None = None, turns: int | None = None) -> bool:  # fmt: skip
    """The human seat of ``debate``, played by its holder through the turn routes until the debate
    has ended, or until ``turns`` turns are taken: each turn offered to the holder gets a speech
    (``turns.next``, ``turns.submit``), the prose alone, or the prose with ``footer`` as its
    ``speech-footer/2`` block. Returns whether the debate has ended."""
    mine = {"Authorization": f"Bearer {holder.token}"}
    text = SPOKEN if footer is None else f"{SPOKEN}\n\n```json\n{json.dumps(footer)}\n```"
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        found = api.get(f"/ad/v1/w/{team}/debates/{debate}").json()
        if found["status"] in ENDED:
            return True
        if turns is not None and turns <= 0:
            return False
        offered = api.post(
            f"/ad/v1/w/{team}/turns/next", json={"debate_id": debate, "wait_s": 2}, headers=mine
        )  # fmt: skip
        if offered.status_code == 200:
            turn = offered.json()
            sent = api.post(
                f"/ad/v1/w/{team}/turns/{turn['turn_id']}/speech",
                json={"turn_token": turn["turn_token"], "text": text},
                headers=mine,
            )  # fmt: skip
            assert sent.status_code == 200, sent.text
            turns = None if turns is None else turns - 1
    raise AssertionError(f"the debate did not end: {found['status']}")


def offered_to(api: httpx.Client, team: str, debate: str, seat: str, round_: int) -> None:
    """Waits until the runner has offered ``seat`` its turn of ``round_``."""
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        items = api.get(f"/ad/v1/w/{team}/debates/{debate}/events", params={"after_seq": 0, "limit": 200}).json()["items"]  # fmt: skip
        if any(e["type"] == "turn.offered" and e.get("seat_id") == seat and e.get("round") == round_ for e in items):  # fmt: skip
            return
        time.sleep(1)
    raise AssertionError(f"seat {seat} was not offered round {round_}")


def the_stream_takes_the_row_out(page, base: str, room: str) -> None:
    """K:WEB-12: on a phone, from a ledger tab with a row picked, the Stream switch takes the row's
    key out of the address with the panel's: the stream shows no row, and a link that kept one
    opened the ledger's table of it for its reader. "Copy link" there copies a link that opens the
    stream, as the reader saw it."""
    page.locator(".segmented.switch button").nth(0).click()
    expect(page.locator(".stream-col")).to_be_visible()
    assert query_of(page.url) == {}, page.url
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.get_by_test_id("room-overflow-trigger").click()  # at 390px Copy link is in the menu
    page.get_by_test_id("menu-copy-link").click()
    expect(page.get_by_text(WORDS["room.link_copied"])).to_be_visible()
    copied = page.evaluate("navigator.clipboard.readText()")
    # The debate's one link, without the room's own part of the path, naming no row.
    assert (urlsplit(copied).path, query_of(copied)) == (
        urlsplit(page.url).path.removesuffix("/room"),
        {},
    ), copied
    page.goto(copied)
    flow.connected(page)
    expect(page.locator(".stream-col")).to_be_visible()  # the room as the reader saw it


def result_of(api: httpx.Client, one: str) -> dict:
    """The stored result of a debate that ended, once the runner has written it."""
    deadline = time.monotonic() + 60
    while (got := api.get(f"{one}/result")).status_code != 200:
        assert time.monotonic() < deadline, got.text
        time.sleep(0.5)
    return got.json()


#: Row K.4. The parent of the follow-up: the publish fixture's roster with a second human seat, its
#: ledger with one unanswered attack, and a brief of its own. ``WORDS``: the app's own catalogue.
CATALOGUE = Path(__file__).resolve().parents[2] / "web/src/locales/en.json"
WORDS = json.loads(CATALOGUE.read_text(encoding="utf-8"))
BRIEF = "Keep the pilot small."
SEATS = [*fixture.SEATS[:3], {"id": "00000000-0000-0000-0000-000000000005", "name": "Iris", "stance": "neutral", "kind": "human"}, *fixture.SEATS[3:]]  # fmt: skip
LEDGER = {**fixture.LEDGER, "claims": [*fixture.LEDGER["claims"], fixture.claim("A4", fixture.A, "unanswered", "Downtime fell.", replies=[fixture.reply(fixture.B, 2, "rebut", "One quarter only.")])]}  # fmt: skip
HEADINGS = {"question": "report.brief_questions", "claim": "report.brief_claims", "attack": "report.brief_attacks"}  # fmt: skip
TICKED = "els => els.map((e) => e.dataset.testid)"


def what_became_of_the_carried(host, parent_report: str, page: str, speech: int) -> None:
    """The Lineage tab on what was carried (K:WEB-4): each item's state in the parent and in this
    debate, read from this debate's claim or question of the same words. A2 was contested there and
    is open here, claimed again as this debate's A3; Q1 was unanswered there and is answered here,
    asked again as this debate's Q2. This debate's own A2 and Q1 say something else and are never
    the match. C1 was not taken up, and its link is where the parent left it. Each link opens where
    the item was settled: the claim's speeches, and the speech that answered the question."""
    item, asked = host.get_by_test_id("lineage-item-A2"), host.get_by_test_id("lineage-item-Q1")
    expect(item).to_contain_text("In parent: Contested")
    expect(item).to_contain_text("In this debate: Open")
    expect(item).to_contain_text("This debate's A3: Morale rose.")
    expect(item).not_to_contain_text("A split suite isolates flaky end-to-end tests.")
    expect(asked.get_by_test_id("lineage-own-state")).to_have_text("In this debate: Answered")
    expect(asked).to_contain_text("This debate's Q2: What about shifts?")
    expect(asked).not_to_contain_text("Which layer would you run first?")
    left = host.get_by_test_id("lineage-item-C1")
    expect(left.get_by_test_id("lineage-own-state")).to_have_text("Not examined in this debate")
    expect(left.get_by_test_id("lineage-settled-link")).to_have_attribute(
        "href", f"{urlsplit(parent_report).path}?claim=C1"  # a link in the app: no origin
    )
    item.get_by_test_id("lineage-settled-link").click()
    expect(host).to_have_url(f"{page}/transcript?claim=A3")
    expect(host.get_by_test_id("claim-stream-filter")).to_contain_text("A3")
    host.goto(f"{page}/lineage")
    asked.get_by_test_id("lineage-settled-link").click()
    expect(host).to_have_url(f"{page}/transcript?speech={speech}")
    expect(host.locator(f"#seq-{speech}.speech-highlighted")).to_be_visible()


def the_brief(ticked: list[str]) -> str:
    """The brief the dialog writes for the items whose test ids are ``ticked``, in the words of an
    English debate: the parent's brief, then each list's ticked items under their heading."""
    attacked, opened = WORDS["claim.state_attacked"], WORDS["claim.state_open"]
    attack = WORDS["report.brief_attack"].format(by="Omar", n=2, text="One quarter only.")
    items = {  # each list, in the dialog's order: (the item's label, the lines the brief gets)
        "question": [("Q1", "- What about shifts?"), ("Q2", "- Who pays?"), ("Q3", "- Can I opt out?")],
        "claim": [("A2", f"- Morale rose. ({attacked})"), ("C1", f"- My team hated it. ({attacked})"), ("A3", f"- Costs are flat. ({opened})")],  # fmt: skip
        "attack": [("A4", f"- Downtime fell.\n  - {attack}")],
    }  # fmt: skip
    out = [BRIEF, "", WORDS["report.brief_intro"]]
    for (
        kind,
        listed,
    ) in items.items():  # each line is the item's text: no label of the parent (K:SVC-3)
        kept = [line for label, line in listed if f"followup-{kind}-{label}" in ticked]
        if kept:
            out += ["", WORDS[HEADINGS[kind]], *kept]
    return "\n".join(out)


def follow_up_dialog(page, way: str | None = None, untick: tuple[str, ...] = ()) -> list[str]:
    """The result's follow-up dialog, opened from its header button, the items of ``untick``
    unticked. Returns what is ticked, by test id; it is left through ``way`` when that is given."""
    page.get_by_test_id("start-followup-btn").click()
    opened = page.get_by_role("dialog")
    expect(opened).to_be_visible()
    for item in untick:
        opened.get_by_test_id(item).uncheck()
    ticked = opened.locator("input[type=checkbox]:checked").evaluate_all(TICKED)
    if way:
        opened.get_by_test_id(way).click()
    return ticked


def edit_before_starting(page) -> None:
    """The create flow as "Edit before starting" leaves it: the brief filled."""
    follow_up_dialog(page, "followup-edit", ("followup-attack-A4",))
    expect(page.get_by_test_id("followup-banner")).to_be_visible()


#: Row K.5. The follow-up's roster, which the scripted CLI plays: a local agent, a human seat and the
#: judge. The person's footer rebuts A2 and answers Q1; the script then leaves A2 unanswered.
ROSTER = [
    {"name": "Ana", "stance": "support", "kind": "claude_code"},
    {"name": "Lin", "stance": "oppose", "kind": "human"},
    {"name": "Judge", "stance": "judge", "kind": "claude_code"},
]


FOOTER = {
    "position": "Split later.",
    "claims": [],
    "replies": [{"claim": "A2", "move": "rebut", "text": "The flaky tests moved; they did not go."}],
    "answers": [{"question": "Q1", "text": "The unit layer first."},
                {"question": "Q2", "text": "The rota log shows they evened out."}],
}  # fmt: skip
def _follow() -> dict[str, str]:
    """The join script with Ana's rebuttal taking two carried items up again by their words (K:WEB-4):
    the parent's "Morale rose." is claimed again, as this debate's A3, and the parent's "What about
    shifts?" is asked again, as this debate's Q2, put to the human seat, whose footer answers it."""
    prose, block = JOIN["A:rebuttal"].split("\n\n```json\n")
    footer = json.loads(block.split("\n```")[0])
    footer["claims"] = [{"text": "Morale rose.", "sources": []}]
    footer["open_questions"].append({"text": "What about shifts?", "to": "B", "claim": None})
    return {**JOIN, "A:rebuttal": say(prose, **footer)}


FOLLOW = _follow()
#: A ledger with nothing in it, for a debate that ends at once.
EMPTY = {"claims": [], "questions": [], "blind_spots": []}


def runner_of(server) -> int:
    """The runner ``serve --with-runner`` started under ``server``."""
    return int(subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True, text=True).stdout.split()[0])  # fmt: skip


def a_line_of_debates(api: httpx.Client, team: str, host, holder) -> dict:
    """Row K.5's debates, as its flow makes them, and what the service answers for them. Debate 1
    ends and is published with what the person wrote (five items are left open); debate 2 continues
    it and ends, played by ``FOLLOW`` with ``holder`` answering through the turn routes; a draft
    follows debate 2, and a lone debate ends apart. Asserts that each carried item's own state is
    what debate 2's ledger computed for the claim or question of the same words, under whichever
    label (never for the item of the carried label alone: K:WEB-4), that the list says in short what
    each record holds and what memory gave each debate and what each added. Returns the four ids,
    the seq of the speech that answered the carried question, and how many earlier debates debate 2
    recalled."""
    served = f"/ad/v1/w/{team}/debates"
    # Debate 1 ends and is published, with what the person wrote: five items are left open.
    parent, _ = support.ended(api, host, team, "A four-day week?", fixture.SEATS, fixture.LEDGER, fixture.VERDICT)  # fmt: skip
    groups = {"include": [*INCLUDE, "human_text"]}
    publication = api.post(f"{served}/{parent}/memory-publication", json=groups)
    assert publication.status_code == 200, publication.text
    published = publication.json()
    # Debate 2 continues it and ends: its script makes A1 and A2 and asks Q1, and in its rebuttal
    # claims "Morale rose." again (A3) and asks "What about shifts?" again (Q2); the person rebuts
    # A2 and answers Q1 and Q2.
    follow = api.post(served, json={"topic": TOPIC, "seats": ROSTER, "config": {"rounds": 3, "web_search": False}, "from_debate_id": parent}).json()  # fmt: skip
    lin = next(seat["id"] for seat in follow["seats"] if seat["kind"] == "human")
    assert api.put(f"{served}/{follow['id']}/seats/{lin}/assignee", json={"user_id": holder.user_id}).status_code == 200  # fmt: skip
    assert api.post(f"{served}/{follow['id']}/start").status_code == 200
    played(api, team, follow["id"], holder, FOOTER)
    document = result_of(api, f"{served}/{follow['id']}")
    carried, recalled = document["carried"], len(document["memory"]["recalled"])
    assert [(c["label"], c["state"]) for c in carried] == [
        ("A2", "contested"), ("C1", "contested"), ("Q1", "unanswered"),
        ("Q2", "unanswered"), ("Q3", "unanswered"),
    ]  # fmt: skip
    # A carried item's own state is what this debate's ledger computed for the claim or question of
    # the same words, and `own_label` names it: the carried A2 is this debate's A3, the carried Q1
    # is its Q2. Its own A2 and Q1 say something else, so they are never the match; C1, Q2 and Q3
    # of the parent were not taken up.
    book = api.get(f"{served}/{follow['id']}/ledger").json()
    said = {
        " ".join(row["text"].split()).casefold(): (row["status"], row["label"])
        for row in [*book["claims"], *book["questions"]]
    }
    assert [(c["label"], c["own_state"], c["own_label"]) for c in carried] == [
        ("A2", "open", "A3"), ("C1", "not_examined", None), ("Q1", "answered", "Q2"),
        ("Q2", "not_examined", None), ("Q3", "not_examined", None),
    ] == [(c["label"], *said.get(c["text"].partition(": ")[2].casefold(),
                                   ("not_examined", None))) for c in carried]  # fmt: skip
    # This debate's own A2 and Q1, of other words, as its ledger states them
    # (``tests/runner/test_scripted_cli.py`` replays the same): a match by the label alone would
    # read the carried A2 as unanswered and the carried Q1 as answered.
    assert (
        said["a split suite isolates flaky end-to-end tests."],
        said["which layer would you run first?"],
    ) == (("unanswered", "A2"), ("answered", "Q1"))
    # The list says what each record holds.
    lone, _ = support.ended(api, host, team, "A lone debate?", fixture.SEATS[:2], EMPTY, fixture.VERDICT)  # fmt: skip
    draft = api.post(served, json={"topic": "Follow-up on Q1", "seats": ROSTER[:2], "from_debate_id": follow["id"]}).json()  # fmt: skip
    rows = {row["id"]: row for row in api.get(served, params={"limit": 200}).json()["items"]}
    verdict = {"recommendation": "Try the split for one release while the full run stays on.", "confidence": 0.6}  # fmt: skip
    assert (rows[follow["id"]]["carried"], rows[follow["id"]]["claims"], rows[follow["id"]]["verdict"]) == (  # fmt: skip
        [c["label"] for c in carried], {"agreed": 0, "contested": 0, "unanswered": 1, "open": 1, "conceded": 1}, verdict)
    # fmt: skip
    # The fixture's parent keeps its ledger in its stored result alone: no row was ever written to
    # the ledger's tables, which are what the list counts, as the Claims tab does.
    assert (rows[parent]["claims"], rows[parent]["verdict"]) == (
        {"agreed": 0, "contested": 0, "unanswered": 0, "open": 0, "conceded": 0},
        {"recommendation": "Run a pilot.", "confidence": fixture.VERDICT["confidence"]},
    )
    assert (rows[draft["id"]]["from_debate_id"], rows[draft["id"]]["verdict"], rows[draft["id"]]["carried"]) == (  # fmt: skip
        follow["id"], None, [])
    # What memory gave each debate and what each added: debate 2 recalled as many earlier debates
    # as its result says and published nothing; debate 1 was published by the host, with the counts
    # the publication answered; the fixture and the draft never started, so nothing was recalled.
    assert (rows[follow["id"]]["recalled"], rows[follow["id"]]["published"]) == (recalled, None)
    assert (rows[parent]["recalled"], rows[parent]["published"]["by"], rows[parent]["published"]["counts"]) == (  # fmt: skip
        None, host.user_id, published["counts"])
    assert (rows[draft["id"]]["recalled"], rows[draft["id"]]["published"]) == (None, None)
    stored = api.get(f"{served}/{follow['id']}/events", params={"after_seq": 0}).json()["items"]  # fmt: skip
    marked = next(
        e["seq"]
        for e in stored
        if e["type"] == "question.answered" and e["payload"]["label"] == "Q2"
    )
    speech = max(e["seq"] for e in stored if e["type"] == "speech.accepted" and e["seq"] < marked)
    return {
        "parent": parent,
        "follow": follow["id"],
        "lone": lone,
        "draft": draft["id"],
        "speech": speech,
        "recalled": recalled,
    }
