"""The live Check of Wave K's join-row gaps (gate tier 2) on real services, in real browsers.

What a browser can see of rows K.1.2, K.1.3, K.1.4, K.1.8, K.1.12, K.1.14 and K.1.15 (I-051,
I-057, I-058, I-056, I-063, I-066, I-067). The roster step's "Remote agent" button opens the
drawer of an ``a2a`` seat whose picker lists the workspace's endpoint agents; a confirm dialog's
sentence is its description; the account menu's "Workspace settings" opens the settings page of the
workspace in the address, or of the last one; the roster step of a follow-up shows, under each
human seat, the member who starts it (never the parent's holder) under a banner that says so; in
Chinese the room's live feed and the report's Transcript tab each have a word of their own, where
both said 记录; in a blind opening the turn form lists no question another opener put to the seat,
which the hub would have dropped; the Memory tab of a follow-up shows the reason of a recalled
concession in the published debate's language, as memory gives the line back; a changed card is
accepted only from a dialog that lists both cards (I-041). Each screen is then captured in English
and Chinese, light and dark, at 1440 and 390 wide (``gap-*.png`` in ``AD_WEB_SHOTS``) and walked
with the keyboard, by the join Check's helpers.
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
#: The app's catalogues: what a screen says in words is read from there, never typed here.
ENGLISH = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
CHINESE = json.loads((LOCALES / "zh.json").read_text(encoding="utf-8"))
SERVER = Path(__file__).resolve().parents[2] / "agents_debate/locales"  # the server's catalogues
SEATS = [{k: s[k] for k in ("name", "stance", "kind")} for s in fixture.SEATS]  # the API's form
B1 = "Output always falls."  # the claim the publish fixture's Omar concedes (tests/test_publish.py)


def concession_reason(lang: str) -> str:
    """The server's own line for that concession (B1: Omar conceded in round 3 after Lin's
    rebuttal, "Output held."), in the catalogue of ``lang``."""
    pattern = json.loads((SERVER / f"{lang}.json").read_text(encoding="utf-8"))
    return pattern["publish.reason.conceded_after_text"].format(
        seat="Omar", round=3, by="Lin", text="Output held."
    )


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
    described = page.locator(f"[id='{dialog.get_attribute('aria-describedby')}']")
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
        picker = drawer.get_by_label("Registered agent")
        expect(picker.locator("option")).to_have_text(["Choose an agent", f"{REMOTE} (unverified)"])
        picker.select_option(label=f"{REMOTE} (unverified)")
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

        # A confirm dialog's sentence is its description (I-057), read under the title; Escape
        # leaves the draft as it is.
        review = f"/w/{team}/debates/{debate}/setup/review"
        host.goto(base + review)
        host.get_by_test_id("delete-draft").click()
        confirm = host.get_by_role("dialog")
        expect(confirm).to_be_visible()
        expect(host.locator(f"[id='{confirm.get_attribute('aria-describedby')}']")).to_have_text(
            ENGLISH["debates.delete_text"]
        )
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


def account_menu(page) -> None:
    """Any page with the account menu open (its trigger is the avatar at the top right)."""
    page.get_by_test_id("account-menu-trigger").click()
    expect(page.get_by_role("menu")).to_be_visible()


def test_the_account_menu_opens_the_workspace_settings():
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    team = new_team(a)
    with serving() as base, playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        home = f"/w/{team}"
        host.goto(base + home)
        settings = f"/w/{team}/settings"

        host.get_by_test_id("account-menu-trigger").click()
        item = host.get_by_role("menu").get_by_test_id("menu-workspace-settings")
        expect(item).to_have_text("Workspace settings")
        item.click()
        expect(host).to_have_url(f"{base}{settings}")
        expect(host.get_by_text("Your role: Owner")).to_be_visible()

        # From a page outside every workspace: the last one this browser opened.
        host.goto(f"{base}/account/keys")
        host.get_by_test_id("account-menu-trigger").click()
        host.get_by_role("menu").get_by_test_id("menu-workspace-settings").click()
        expect(host).to_have_url(f"{base}{settings}")

        capture(browser, base, {"gap-account-menu": (home, account_menu)}, a.email)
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
        host.get_by_test_id("start-followup-btn").click()
        banner = host.get_by_test_id("followup-banner")
        expect(banner).to_contain_text(
            ENGLISH["setup.followup_hint"]
        )  # it says the seats are the starter's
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


def test_the_memory_tab_shows_a_recalled_concessions_reason_in_the_debates_language():
    """I-067: the server wrote the reason of a concession in English whatever the debate's
    language, so the line a Chinese debate's follow-up recalled came back in English. A Chinese
    debate and an English one are published with the same concession; the Memory tab of each one's
    follow-up shows the line as memory gives it back: the reason in the published debate's
    language, the server catalogue's own line, and in no other. The two tabs follow in the eight
    looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, reader = person(), person()
    team = new_team(a)
    join(a, team, reader)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        follows = {}
        for lang, question in (("zh", "每周四天工作制？"), ("en", "A four-day week?")):
            parent, _ = support.ended(
                api, a, team, f"{question} {uuid.uuid4().hex[:6]}", fixture.SEATS,
                fixture.LEDGER, fixture.VERDICT, language=lang,
            )  # fmt: skip
            published = api.post(f"/ad/v1/w/{team}/debates/{parent}/memory-publication")
            assert published.status_code == 200, published.text
            made = api.post(f"/ad/v1/w/{team}/debates", json={
                "topic": f"{question} Once more {uuid.uuid4().hex[:6]}",
                "seats": SEATS[:2], "from_debate_id": parent, "start": True})  # fmt: skip
            assert made.status_code == 201, made.text
            follows[lang] = made.json()["id"]

        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        for lang, follow in follows.items():
            host.goto(f"{base}/w/{team}/debates/{follow}/room")
            flow.ledger("memory")(host)
            listed = host.get_by_test_id("memory-recalled-list").inner_text()
            (line,) = [x for x in listed.split("\n") if B1 in x]
            assert line.endswith(concession_reason(lang)), (lang, line)
            other = concession_reason("en" if lang == "zh" else "zh")
            assert other not in listed, lang  # the reason is in one language only
        tab = flow.ledger("memory")
        look(
            browser,
            base,
            {
                "gap-memory-tab": (f"/w/{team}/debates/{follows['en']}/room", tab),
                "gap-memory-tab-zh-debate": (f"/w/{team}/debates/{follows['zh']}/room", tab),
            },
            reader.email,
        )
        browser.close()


def card_warning(page) -> None:
    """The endpoint agent's page after a check that found its card changed."""
    page.get_by_test_id("check-agent-btn").click()
    expect(page.get_by_test_id("card-changed-warning")).to_be_visible()


def accept_dialog(page) -> None:
    """The same page with the dialog of both cards open: the owner's button checks and opens it."""
    card_warning(page)
    page.get_by_test_id("accept-card-btn").click()
    expect(page.get_by_role("dialog")).to_be_visible()


def test_a_changed_card_is_accepted_only_from_a_dialog_that_lists_both(monkeypatch):
    """I-041: an endpoint agent registered against the stub changes its card, and the check is
    refused. "Accept changed card" sends no accept: it opens a dialog with both cards, field by
    field, and Cancel leaves the agent unverified on the card it was pinned with."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AD_A2A_ALLOW_LOOPBACK", "1")
    a = person()
    team = new_team(a)
    with serving() as base, Server() as endpoint, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        name = f"critic-{uuid.uuid4().hex[:6]}"
        made = api.post(f"/ad/v1/w/{team}/agents", json={"name": name, "kind": "a2a", "card_url": endpoint.url})  # fmt: skip
        assert made.status_code == 201, made.text
        pinned = made.json()["card_sha256"]
        endpoint.state.description = "A different agent now"  # served per request
        agent_page = f"/w/{team}/agents/{name}"
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(base + agent_page)
        card_warning(host)

        # The button is one more check, which sends no accept, and the dialog lists both cards.
        with host.expect_response(lambda answer: answer.url.endswith("/check")) as again:
            host.get_by_test_id("accept-card-btn").click()
        assert json.loads(again.value.request.post_data) == {}, again.value.request.post_data
        dialog = host.get_by_role("dialog")
        expect(dialog).to_be_visible()
        both = {"pinned-description": "A remote debater for tests",
                "changed-description": "A different agent now", "changed-url": endpoint.url}  # fmt: skip
        for part, text in both.items():  # pinned text, changed text, changed address
            expect(dialog.get_by_test_id(f"card-{part}")).to_have_text(text)
        expect(dialog.locator('tr[data-differs="true"]')).to_have_count(1)  # the description alone
        # It opens at its first field with the buttons in view: the list scrolls, not the dialog.
        tops = dialog.locator(".dialog-body, [data-testid='card-change']")
        assert tops.evaluate_all("els => els.every((el) => el.scrollTop === 0)")
        box = dialog.get_by_role("button", name="Cancel").bounding_box()
        assert box["y"] + box["height"] <= host.viewport_size["height"]

        # Cancel changes nothing: nothing was accepted, the agent stays on its pinned card.
        dialog.get_by_role("button", name="Cancel").click()
        expect(dialog).to_have_count(0)
        still = api.get(f"/ad/v1/w/{team}/agents/{name}").json()
        assert (still["status"], still["last_error_code"]) == ("unverified", "AGENT_NOT_VERIFIED")
        assert still["card_sha256"] == pinned
        look(browser, base, {"gap-agent-card-changed": (agent_page, card_warning),
                             "gap-accept-card-dialog": (agent_page, accept_dialog)}, a.email)  # fmt: skip
        browser.close()
