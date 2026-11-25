"""The live Check of Wave K's join-row gaps (gate tier 2) on real services, in real browsers.

What a browser can see of rows K.1.2, K.1.3, K.1.4, K.1.8, K.1.12, K.1.14, K.1.15 and K.7
(I-051, I-057, I-058, I-056, I-063, I-066, I-067, I-048, I-055). The roster step's "Remote agent"
button opens the drawer of an ``a2a`` seat whose picker lists the workspace's endpoint agents; a
confirm dialog's sentence is its description; the account menu's "Workspace settings" opens the
settings page of the workspace in the address, or of the last one; the roster step of a follow-up
shows, under each human seat, the member who starts it (never the parent's holder) under a banner
that says so; in Chinese the room's live feed and the report's Transcript tab each have a word of
their own, where both said 记录; in a blind opening the turn form lists no question another opener
put to the seat, which the hub would have dropped; the Memory tab of a follow-up shows the reason
of a recalled concession in the published debate's language, as memory gives the line back, and
says why a still-open line is open in the reader's language, from the code the event holds beside
the line; the Invites tab names a pending invite by the email agents_memory sends, the accept
page names the inviter by theirs, and the keys page lists a new key by its first characters and
its last four, never used. Each screen is then captured in English and Chinese, light and dark,
at 1440 and 390 wide (``gap-*.png`` in ``AD_WEB_SHOTS``) and walked with the keyboard, by the join
Check's helpers. The accept-card dialog of the agents row (I-041) is ``test_agent_card_live.py``.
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
from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests import test_publish as fixture
from tests.a2a.sdk_server import Server
from tests.runner.scripted import JOIN, JOIN_VERDICT, TOPIC, scripted_cli
from tests.service import support
from tests.service.support import PASSWORD, join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_join_live import ANSWER, CLAIM, ORDER, REBUTTAL, footer_of
from tests.web.test_shell_live import sign_in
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

        # I-048 a: why a still-open line is open is said in the reader's language, from the code
        # the event holds beside the line, never as the English note memory used to glue onto it.
        stored = api.get(f"/ad/v1/w/{team}/debates/{follows['en']}/events", params={"after_seq": 0})
        coded = [code for event in stored.json()["items"] if event["type"] == "memory.recalled"
                 for code in event["payload"]["gaps"] if code]  # fmt: skip
        assert coded, "the follow-up recalled no still-open line: the looks below would say nothing"
        for locale, catalogue in (("en-US", ENGLISH), ("zh-CN", CHINESE)):
            context = browser.new_context(
                locale=locale, storage_state=session(browser, base, reader.email)
            )  # fmt: skip
            page = context.new_page()
            page.goto(f"{base}/w/{team}/debates/{follows['en']}/room")
            flow.ledger("memory")(page)
            expect(page.get_by_test_id("recalled-gap")).to_have_count(len(coded))
            words = sorted(page.get_by_test_id("recalled-gap").all_inner_texts())
            assert words == sorted(catalogue[f"memory.gap_{code}"] for code in coded), (
                locale,
                words,
            )
            shown = page.get_by_test_id("memory-recalled-list").inner_text()
            assert "provenance recorded" not in shown, locale  # nor "contradicting evidence":
            assert "uncertain/contradicting" not in shown, locale  # the notes glued before I-048 a
            context.close()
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


def test_the_invites_tab_and_the_accept_page_name_who_agents_memory_sends():
    """I-048 b: agents_memory sends an invitee's email with a team's invites and the inviter's with
    the caller's own. The owner invites from Members > Invites, and the tab names the invite by
    its email, not its account id; the invitee's accept page, signed in, says who sent it. The
    two screens follow in the eight looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b = person(), person()
    team = new_team(a)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        (invited,) = flow.invite(host, api, base, team, [b.email])
        assert invited["email"] == b.email  # what agents_memory sends with a team's invites
        expect(host.get_by_test_id("invite-recipient")).to_have_text(b.email)
        invite = f"/invites/{invited['invite_id']}"
        guest = browser.new_context(viewport=flow.SCREEN).new_page()  # the invitee, signed out
        guest.goto(base + invite)
        guest.get_by_role("link", name="Sign in to accept").click()
        sign_in(guest, None, b.email)
        inviter = a.email.split("@")[0]  # ruling F40: a person is named by the part before the @
        expect(guest.get_by_test_id("invite-details")).to_contain_text(
            f"Invited by {inviter} as Member."
        )
        guest.context.close()
        look(browser, base, {"gap-invites": (f"/w/{team}/members", flow.invites_tab)}, a.email)
        look(browser, base, {"gap-accept-invite": invite}, b.email)
        browser.close()


def test_the_keys_page_lists_a_new_key_by_its_shape_and_as_never_used():
    """I-055: agents_memory sends a key's shape (its first characters and its last four) and when
    it was last used. A key made as its owner is listed by that shape and as never used; the key
    itself is never listed. The screen follows in the eight looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    with serving() as base, playwright.sync_playwright() as pw:
        _, made = forward(  # as the page's dialog does
            Platform(), "keys.create", bearer=a.token,
            body={"label": "laptop cli", "password": PASSWORD},
        )  # fmt: skip
        head, tail = made["api_key"][:10], made["api_key"][-4:]  # the new key's own shape
        listed = httpx.get(f"{base}/ad/v1/keys", headers={"Authorization": f"Bearer {a.token}"})
        # The key itself is shown once by the call that made it; its shape comes with the list.
        assert [(k["key_id"], k["key_prefix"], k["key_last4"], k["last_used_at"])
                for k in listed.json()["keys"]] == [(made["key_id"], head, tail, None)]  # fmt: skip
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(f"{base}/account/keys")
        expect(host.get_by_test_id("key-masked")).to_have_text(f"{head}...{tail}")
        expect(host.get_by_test_id("key-last-used")).to_have_text(ENGLISH["keys.never_used"])  # fmt: skip
        look(browser, base, {"gap-keys": "/account/keys"}, a.email)
        browser.close()
