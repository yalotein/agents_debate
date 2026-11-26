"""The live Check of Wave K's join-row gaps (gate tier 2) on real services, in real browsers.

What a browser can see of rows K.1.2, K.1.3, K.1.4, K.1.8, K.1.12, K.1.14 and K.1.15
(I-051, I-057, I-058, I-056, I-063, I-066) and of K:WEB-8. The roster step's "Remote agent"
button opens the drawer of an ``a2a`` seat whose picker lists the workspace's endpoint agents; a
confirm dialog's sentence is its description; the account menu's "Workspace settings" opens the
settings page of the workspace in the address, or of the last one; the roster step of a follow-up
shows, under each human seat, the member who starts it (never the parent's holder) under a banner
that says so; in Chinese the room's live feed and the report's Transcript tab each have a word of
their own, where both said 记录; in a blind opening the turn form lists no question another opener
put to the seat, which the hub would have dropped; the workspace memory page counts every debate
on its chips and lists what the chosen one names, narrows the rows by the topic as the reader
types, and gives the host "Publish to memory" on a row that waits, the report's dialog. Each
screen is then captured in English and Chinese, light and dark, at 1440 and 390 wide (``gap-*.png``
in ``AD_WEB_SHOTS``) and walked with the keyboard, by the join Check's helpers. What agents_memory
sends back (row K.7) is ``test_gap_fields_live.py``; the accept-card dialog of the agents row
(I-041) is ``test_agent_card_live.py``.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import uuid
from pathlib import Path

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests import test_publish as fixture
from tests.a2a.sdk_server import Server
from tests.runner.scripted import JOIN, JOIN_VERDICT, TOPIC, scripted_cli
from tests.service import support
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_join_live import ANSWER, CLAIM, ORDER, REBUTTAL, footer_of
from tests.web.test_two_browsers_live import (
    SHOTS,
    capture,
    debate,
    keyboard_walk,
    serve_with_runner,
    session,
)

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

REMOTE = "lab-reviewer"  # the endpoint agent the owner registers for the roster test
HUMAN = "Hana"  # the human seat of the publish fixture's roster
LOCALES = Path(__file__).resolve().parents[2] / "web/src/locales"
#: The app's catalogues, each language's two files as one: what a screen says in words is read
#: from there, never typed here.
ENGLISH = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
CHINESE = json.loads((LOCALES / "zh.json").read_text(encoding="utf-8"))
for _lang, _words in (("en", ENGLISH), ("zh", CHINESE)):  # the keys page's words: the second file
    _words.update(json.loads((LOCALES / f"{_lang}.access.json").read_text(encoding="utf-8")))
SEATS = [{k: s[k] for k in ("name", "stance", "kind")} for s in fixture.SEATS]  # the API's form


def look(browser, base: str, pages: dict, email: str) -> None:
    """The eight looks of every state, then the keyboard walk of each (the join Check's ``look``)."""
    capture(browser, base, pages, email)
    keyboard_walk(browser, base, pages, email)


def remote_drawer(page) -> None:
    """The roster step with the drawer of a new remote agent seat open, its endpoint agent chosen
    (the select of the seat's agent is the first one the drawer draws for a remote seat)."""
    page.get_by_test_id("add-seat-a2a").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    dialog.locator("select").first.select_option(index=1)


def confirm_dialog(page) -> None:
    """The review step with the confirm dialog of "Delete the draft" open: the sentence under its
    title is what a reader gets as the dialog's description (I-057)."""
    expect(page.locator(".review")).to_be_visible()
    page.get_by_test_id("delete-draft").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    described = flow.dialog_description(page)
    expect(described).to_be_visible()
    expect(dialog.locator("h2 + *")).to_have_text(described.inner_text())  # right under the title


def test_the_roster_seats_a_remote_agent(tmp_path, monkeypatch):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")  # the endpoint agent is served on loopback
    a = person()
    team = new_team(a)
    with serving() as base, Server() as endpoint, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        made = api.post(
            f"/ad/v1/w/{team}/agents",
            json={"name": REMOTE, "kind": "a2a", "card_url": endpoint.url},
        )
        assert made.status_code == 201, made.text
        # A connected agent too: the remote seat's picker must leave it out.
        assert api.post(f"/ad/v1/w/{team}/agents", json={"name": "lab-plug"}).status_code == 201

        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        debate = flow.ask(host, base, team, "Should the roster seat a remote agent?")
        roster = f"/w/{team}/debates/{debate}/setup/roster"
        expect(host).to_have_url(flow.step_url(base, team, "roster", debate))

        host.get_by_role("button", name="Remote agent", exact=True).click()
        drawer = host.get_by_role("dialog")
        expect(drawer.get_by_role("heading", level=2)).to_have_text("Remote agent seat")
        # The dialog's sentence names the seat (K:WEB-13), and the agent's state is the
        # catalogue's word, not the server's code (K:WEB-6).
        described = flow.dialog_description(host)
        expect(described).to_have_text(ENGLISH["setup.seat_description_a2a"])
        expect(drawer.locator("h2 + *")).to_have_text(described.inner_text())  # under the title
        picker = drawer.get_by_label("Registered agent")
        state = ENGLISH["agents.health_unverified"]
        expect(picker.locator("option")).to_have_text(["Choose an agent", f"{REMOTE} ({state})"])
        picker.select_option(label=f"{REMOTE} ({state})")
        # The roster shows the seat at once and saves it after: wait for that save's answer.
        with host.expect_response(
            lambda answer: answer.request.method == "PATCH" and f"/debates/{debate}" in answer.url
        ) as saved_call:
            drawer.get_by_role("button", name="Save the seat").click()
        assert saved_call.value.ok, saved_call.value.text()
        expect(drawer).to_have_count(0)
        # The draft opens with the default three (A, B, C): the remote seat is the fourth debater.
        row = host.locator("li.row").filter(has_text="Agent D")
        expect(row).to_contain_text("Remote agent")
        expect(row).not_to_contain_text("Connected agent")
        saved = api.get(f"/ad/v1/w/{team}/debates/{debate}").json()["seats"]
        assert [(s["name"], s["kind"], s["agent"]) for s in saved if s["kind"] == "a2a"] == [
            ("Agent D", "a2a", REMOTE)
        ], saved
        # At 390px each name is whole on its line and the buttons sit under the seat line (K:WEB-3).
        flow.roster_rows_on_a_phone(host)

        # A confirm dialog's sentence is its description (I-057), read under the title; Escape
        # leaves the draft as it is.
        review = f"/w/{team}/debates/{debate}/setup/review"
        host.goto(base + review)
        host.get_by_test_id("delete-draft").click()
        confirm = host.get_by_role("dialog")
        expect(confirm).to_be_visible()
        expect(flow.dialog_description(host)).to_have_text(ENGLISH["debates.delete_text"])
        host.keyboard.press("Escape")
        expect(confirm).to_have_count(0)
        assert api.get(f"/ad/v1/w/{team}/debates/{debate}").status_code == 200

        look(
            browser,
            base,
            {
                "gap-roster": roster,
                "gap-roster-remote": (roster, remote_drawer),
                "gap-confirm-dialog": (review, confirm_dialog),
            },
            a.email,
        )
        browser.close()


def test_a_follow_up_roster_shows_who_will_hold_each_human_seat():
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        topic = f"A four-day week? {uuid.uuid4().hex[:6]}"
        parent, _ = support.ended(
            api, a, team, topic, fixture.SEATS, fixture.LEDGER, fixture.VERDICT
        )
        with connect("owner") as conn:  # in the parent, the member holds the human seat
            conn.execute(
                "UPDATE agents_debate.seats SET user_id = %s WHERE debate_id = %s AND kind ="
                " 'human'",
                (b.user_id, parent),
            )
        starter, holder = a.email.split("@")[0], b.email.split("@")[0]

        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(f"{base}/w/{team}/debates/{parent}/report")
        flow.follow_up_form(host)  # through the follow-up dialog (I-040)
        expect(host.get_by_test_id("followup-banner")).to_contain_text(ENGLISH["setup.followup_hint"])  # fmt: skip
        host.get_by_role("button", name="Next: Roster").click()
        expect(host).to_have_url(flow.step_url(base, team, "roster"))
        follow = host.url.split("/debates/")[1].split("/")[0]
        row = host.locator("li.row").filter(has_text=HUMAN)
        expect(row).to_contain_text(starter)  # who will hold the seat: the member who starts it
        expect(row).not_to_contain_text(holder)  # never the parent's holder
        stored = api.get(f"/ad/v1/w/{team}/debates/{follow}").json()["seats"]
        assert [(s["name"], s["user_id"]) for s in stored if s["kind"] == "human"] == [
            (HUMAN, a.user_id)
        ], stored

        look(
            browser,
            base,
            {
                "gap-followup-topic": (
                    f"/w/{team}/debates/new?from={parent}",
                    flow.follow_up_banner,
                ),
                "gap-followup-roster": f"/w/{team}/debates/{follow}/setup/roster",
            },
            a.email,
        )
        browser.close()


def test_the_live_feed_and_the_transcript_have_a_word_each():
    """I-063: the Chinese app labelled two things 记录, the room's live stream and the report's
    Transcript tab. Each has a word of its own, the catalogue's; the two are never one word. The
    report, its Transcript tab and the room follow in the eight looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, reader = person(), person()
    team = new_team(a)
    join(a, team, reader)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        done, _ = support.ended(
            api, a, team, f"A four-day week? {uuid.uuid4().hex[:6]}", fixture.SEATS,
            fixture.LEDGER, fixture.VERDICT,
        )  # fmt: skip
        waiting = debate(api, team, reader.user_id)  # started; no runner is up, so its room waits
        one = f"/w/{team}/debates/{done}"
        room = f"/w/{team}/debates/{waiting}/room"
        browser = pw.chromium.launch()
        said = {}
        for lang, locale, catalogue in (("zh", "zh-CN", CHINESE), ("en", "en-US", ENGLISH)):
            context = browser.new_context(
                locale=locale, storage_state=session(browser, base, reader.email),
                viewport={"width": 390, "height": 844},
            )  # fmt: skip
            page = context.new_page()
            page.goto(f"{base}{one}/report")
            tab = page.locator("nav.tabs a[href$='/transcript']")
            expect(tab).to_have_count(1)
            transcript = tab.inner_text().strip()
            page.goto(f"{base}{room}")
            switch = page.locator(
                ".segmented.switch button"
            )  # below 1024px: the feed or the ledger
            expect(switch).to_have_count(2)
            stream = switch.nth(0).inner_text().strip()
            context.close()
            assert stream == catalogue["room.stream"], lang
            assert transcript.startswith(catalogue["report.tab_transcript"].split("{")[0]), lang
            said[lang] = (stream, transcript.split("（")[0].split(" (")[0])
        assert said["zh"][0] != said["zh"][1], said  # the live feed and the transcript: two words
        look(
            browser,
            base,
            {
                "gap-report": f"{one}/report",
                "gap-report-transcript": f"{one}/transcript",
                "gap-room": room,
            },
            reader.email,
        )
        browser.close()


def test_a_question_put_in_an_opening_is_no_duty_of_the_other_openers_turn(tmp_path, monkeypatch):
    """I-066: in the blind opening the hub offers a seat no question another opener put to it and
    drops an answer to one; the turn form used to list that question from the browser's own ledger.
    Two browsers: the scripted agent's opening asks the human seat a question. The member's turn
    form in its own opening lists no duty while the question sits open in the ledger; in round 2
    it is the duty, the member answers it there, and the hub keeps the answer."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")  # the script cites example.org
    a, b = person(), person()
    team = new_team(a)
    gate = tmp_path / "go"  # the first speech starts when this file exists
    cli = scripted_cli(tmp_path, JOIN, JOIN_VERDICT, gate=gate, gate_wait=150.0)
    server, base = serve_with_runner(cli, tmp_path / "serve.log")
    runner = int(subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True,
                                text=True).stdout.split()[0])  # fmt: skip
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            host = flow.opened(browser, base, a.email)
            invited = flow.invite(host, api, base, team, [b.email])  # the host leaves for Members
            debate = flow.ask(host, base, team, TOPIC)  # and comes back on a new draft's roster
            member = flow.accept(browser, base, b, invited[0]["invite_id"], team)
            flow.roster(host, base, team, debate, b)
            lin = api.get(f"/ad/v1/w/{team}/debates/{debate}").json()["seats"][1]
            assert (lin["kind"], lin["user_id"]) == ("human", b.user_id)
            flow.lobby(member, base, team, debate, host)
            flow.start(base, team, debate, host, member)
            room = f"/w/{team}/debates/{debate}/room"

            # The agent's opening puts its question to the human seat: it is open in both ledgers,
            # and the member's own opening turn is offered with no duty on the form.
            gate.touch()
            for page in (host, member):
                expect(page.locator("article.speech").filter(has_text=ORDER[0])).to_be_visible(
                    timeout=60000
                )
            expect(member.locator(".editor button.btn-primary")).to_be_visible(timeout=60000)
            for page in (host, member):
                flow.ledger("questions")(page)
                expect(page.get_by_test_id("question-Q1")).to_be_visible()
                expect(page.get_by_test_id("question-Q1")).not_to_contain_text("Answered")
            expect(member.get_by_test_id("human-duty-count")).to_have_count(0)
            expect(member.locator("[data-testid^='duty-']")).to_have_count(0)
            look(browser, base, {"gap-opening-turn": (room, flow.turn_form)}, b.email)
            flow.signed_in_again(member, base, b, room)  # a look opens nine sessions as this member
            flow.connected(member)
            flow.speak(member, ORDER[1], claim=CLAIM)  # the opening, as the join Check speaks it

            # Round 2: the question is the duty; the answer is kept, not dropped as hidden.
            expect(member.get_by_test_id("human-duty-count")).to_have_text("Must answer (1)")
            flow.speak(member, ORDER[2], answer={"Q1": ANSWER}, reply=("A1", REBUTTAL))
            for page in (host, member):
                flow.ledger("questions")(page)
                expect(page.get_by_test_id("question-Q1")).to_contain_text(
                    "Answered", timeout=60000
                )
            footer = footer_of(api, team, debate, lin["id"], 2)  # nothing dropped, nothing missed
            assert footer["answers"] == [{"question": "Q1", "text": ANSWER}]
            flow.stop_dialog(host)
            host.get_by_role("dialog").get_by_role("button", name="Stop").click()
            for page in (host, member):
                expect(page.get_by_role("link", name="Read the report").first).to_be_visible(
                    timeout=30000
                )
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)


def not_published(page) -> None:
    """The workspace memory page on its chip "Not published": the debates that wait, and the
    host's "Publish to memory" on each of their rows."""
    page.get_by_test_id("memory-chip-unpublished").click()
    expect(page.get_by_test_id("memory-chip-unpublished")).to_have_attribute("aria-pressed", "true")


def publish_dialog(page) -> None:
    """The memory page, its chip "Not published" chosen and a waiting row's "Publish to memory"
    clicked: the report's dialog is open on that debate."""
    not_published(page)
    page.get_by_test_id("memory-publish").click()
    expect(page.get_by_test_id("publish-submit")).to_be_visible()


def searched(page) -> None:
    """The memory page with "pilot" typed in its topic search: the two debates that ask of a pilot."""
    page.get_by_test_id("memory-search").fill("pilot")
    expect(page.locator("[data-testid^='memory-row-']")).to_have_count(2)


def test_the_workspace_memory_page_counts_searches_and_publishes_for_the_host():
    """K:WEB-8 (design 33 section 7.9): the three parts the page lacked. Three ended debates, one
    published through the API: the chips count every debate (Not published is a debate that has
    ended and is not in memory yet) and each lists what it names; the topic search narrows the rows
    as the reader types; the host's "Publish to memory" on a waiting row opens the report's dialog
    on that debate, and publishing there makes the row and the chips say so. A member who is not
    the host has no action. The waiting chip, the search and the dialog follow in the eight looks,
    with a debate still waiting."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        done, mine, later = [
            support.ended(
                api, a, team, f"{question} {uuid.uuid4().hex[:6]}", fixture.SEATS,
                fixture.LEDGER, fixture.VERDICT,
            )[0]
            for question in ("A four-day week?", "Ship the pilot?", "Run the pilot?")
        ]  # fmt: skip
        served = f"/ad/v1/w/{team}/debates"
        published = api.post(f"{served}/{done}/memory-publication")
        assert published.status_code == 200, published.text
        memory, at = f"{base}/w/{team}/memory", f"/w/{team}/memory"
        row = "[data-testid='memory-row-{}']"
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(memory)
        chips = {
            name: host.get_by_test_id(f"memory-chip-{name}")
            for name in ("all", "published", "unpublished")
        }
        expect(chips["all"]).to_have_text(ENGLISH["memory.filter_all"].format(n=3))
        expect(chips["published"]).to_have_text(ENGLISH["memory.filter_published"].format(n=1))
        expect(chips["unpublished"]).to_have_text(ENGLISH["memory.filter_unpublished"].format(n=2))
        # Each chip lists what it names.
        chips["unpublished"].click()
        expect(host.locator(row.format(mine))).to_be_visible()
        expect(host.locator(row.format(later))).to_be_visible()
        expect(host.locator(row.format(done))).to_have_count(0)
        chips["published"].click()
        expect(host.locator(row.format(done))).to_be_visible()
        expect(host.locator(row.format(mine))).to_have_count(0)
        # The topic search narrows the rows as the reader types, any case.
        chips["all"].click()
        host.get_by_test_id("memory-search").fill("PILOT")
        expect(host.locator("[data-testid^='memory-row-']")).to_have_count(2)
        expect(host.locator(row.format(done))).to_have_count(0)
        host.get_by_test_id("memory-search").fill("")
        expect(host.locator("[data-testid^='memory-row-']")).to_have_count(3)
        # A member who is not the host has no way to publish.
        member = browser.new_context(
            viewport=flow.SCREEN, storage_state=session(browser, base, b.email)
        ).new_page()  # fmt: skip
        member.goto(memory)
        expect(member.locator(row.format(mine))).to_be_visible()
        expect(member.get_by_test_id("memory-publish")).to_have_count(0)
        member.context.close()
        # The host's "Publish to memory" is on each waiting row: the report's dialog on that
        # debate, and the row and the chips say what it stored.
        expect(host.get_by_test_id("memory-publish")).to_have_count(2)
        host.locator(f"{row.format(mine)} [data-testid='memory-publish']").click()
        dialog = host.get_by_role("dialog")
        expect(dialog.get_by_test_id("publish-submit")).to_be_visible()
        dialog.get_by_test_id("publish-submit").click()
        expect(dialog).to_have_count(0)
        expect(
            host.locator(f"{row.format(mine)} [data-testid='memory-published']")
        ).to_contain_text(
            ENGLISH["memory.published_meta"].format(name=a.email.split("@")[0], at="").rstrip(" .")
        )
        expect(host.get_by_test_id("memory-publish")).to_have_count(1)  # the row still waiting
        expect(chips["published"]).to_have_text(ENGLISH["memory.filter_published"].format(n=2))
        expect(chips["unpublished"]).to_have_text(ENGLISH["memory.filter_unpublished"].format(n=1))
        listed = {item["id"]: item["published"] for item in api.get(served).json()["items"]}
        assert listed[mine]["by"] == a.user_id, listed

        look(
            browser,
            base,
            {
                "gap-memory-page-waiting": (at, not_published),
                "gap-memory-page-search": (at, searched),
                "gap-memory-page-publish": (at, publish_dialog),
            },
            a.email,
        )
        browser.close()
