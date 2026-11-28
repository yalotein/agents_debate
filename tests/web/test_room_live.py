"""The live room in two real browsers on real services (gate tier 2, plan row 6.3, the Wave 6 check).

The host and a member open one room while a real runner plays the debate: an agent seat on the
fake debater CLI of ``tests/runner/support.py`` and a human seat the member holds. Only the host
sees Pause and Stop. A message typed in each browser appears in both, in the server's order. The
current-speaker card names the seat with the turn and the next one. The member takes the human
seat's turn in the browser and the speech reaches the host's room. A reload loads what is stored
and follows on from the last event: nothing twice, the next speech arrives live. Pause, resume and
stop reach both rooms, and the stop leaves the report link. With config.interventions "hosts" a
participant only reads.
"""

from __future__ import annotations

import re
import signal
import time
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.runner.support import fake_cli, start_runner
from tests.service.support import join, new_team, person, serving
from tests.tier2 import requires_tier2
from tests.web.test_shell_live import sign_in

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def debate(api: httpx.Client, team: str, holder: str, interventions: str = "all") -> str:
    """A started debate: an agent seat, a human seat for ``holder`` and a judge."""
    body = {
        "topic": "Should rooms be live?",
        "seats": [{"name": "Ana", "stance": "support", "kind": "claude_code"},
                  {"name": "Lin", "stance": "oppose", "kind": "human"},
                  {"name": "Judge", "stance": "judge", "kind": "claude_code"}],
        "config": {"rounds": 3, "web_search": False, "interventions": interventions},
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body)
    assert made.status_code == 201, made.text
    found = made.json()
    lin = found["seats"][1]["id"]
    given = api.put(f"/ad/v1/w/{team}/debates/{found['id']}/seats/{lin}/assignee",
                    json={"user_id": holder})  # fmt: skip
    assert given.status_code == 200, given.text
    assert api.post(f"/ad/v1/w/{team}/debates/{found['id']}/start").status_code == 200
    return found["id"]


def messages(page) -> list[str]:
    """The text of each message the room's stream shows, in its order.

    By text content, not ``innerText`` (NEW-699). The stream's items are ``content-visibility:
    auto`` (``Transcript.vue``), and the browser paints the contents of an item in the frame after
    the item arrives, not when it lands: until then, and again once it is far from the window,
    Chromium gives the item an empty ``innerText`` while its text is in the DOM. ``has_text`` reads
    that text and ``to_be_visible`` asks for a box, which the item has from the start, so neither
    waits for the paint, and a reader of ``innerText`` on the next line reads a note that has just
    landed as blank unless that frame has run (the gate's tier 2 of 2026-11-28 read the second note
    as ``''``). ``textContent`` puts no line between a message's paragraphs and keeps the spacing as
    typed; the messages compared here are one line.
    """
    return [text.strip() for text in page.locator(".message .prose").all_text_contents()]


def test_two_browsers_share_one_live_room(tmp_path):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        debate_id = debate(api, team, b.user_id)
        room = f"{base}/w/{team}/debates/{debate_id}/room"
        runner = start_runner(fake_cli(tmp_path, seconds=2.0), tmp_path / "runner.log")
        browser = pw.chromium.launch()
        try:
            host = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            host.goto(f"{base}/w/{team}/debates/{debate_id}")
            sign_in(host, None, a.email)
            expect(host).to_have_url(room)  # a debate that has not ended opens its room
            member = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            member.goto(room)
            sign_in(member, None, b.email)
            for page in (host, member):
                expect(page.get_by_test_id("connection")).to_have_text("Connected")
            expect(host.get_by_role("button", name="Pause")).to_be_visible()
            expect(member.get_by_role("button", name="Pause")).to_have_count(0)
            expect(member.get_by_role("button", name="Stop")).to_have_count(0)
            # The roster and the watchers are the ledger's People tab (the join row); "n here" opens it.
            host.get_by_test_id("room-here").click()
            expect(host.get_by_test_id("watching")).to_contain_text(b.email.split("@")[0])

            host.get_by_placeholder("Type a message to the room").fill("first note")
            host.get_by_placeholder("Type a message to the room").press("Control+Enter")
            expect(host.locator(".message").filter(has_text="first note")).to_be_visible()
            member.get_by_placeholder("Type a message to the room").fill("second note")
            member.get_by_role("button", name="Send").click()
            for page in (host, member):
                expect(page.locator(".message").filter(has_text="second note")).to_be_visible()
                assert messages(page) == ["first note", "second note"]

            expect(host.locator("article").filter(has_text="A fake view")).to_have_count(
                1, timeout=60000
            )
            expect(member.get_by_text("Your turn")).to_be_visible(timeout=30000)
            expect(host.get_by_test_id("seat-Lin")).to_contain_text("Offered")
            expect(host.get_by_text("Waiting for Lin")).to_be_visible()
            member.get_by_role("button", name="Start writing").click()
            member.get_by_label("Your speech").fill("Hold it until the screen is done.")
            member.get_by_role("button", name="Submit").click()
            expect(
                host.locator("article").filter(has_text="Hold it until the screen")
            ).to_be_visible(timeout=30000)
            for page in (host, member):  # the delivered messages reached the speakers
                expect(page.locator(".message").get_by_text("Delivered")).to_have_count(
                    2, timeout=30000
                )

            spoken = member.locator("article").count()
            member.reload()
            expect(member.get_by_test_id("connection")).to_have_text("Connected")
            assert messages(member) == ["first note", "second note"]
            assert member.locator("article").count() >= spoken
            expect(member.locator("article").filter(has_text="A fake view")).to_have_count(1)
            # round 2 opens with Lin: the first speaker moves one seat each round (ruling A5)
            expect(member.get_by_text("Your turn")).to_be_visible(timeout=30000)
            expect(host.get_by_test_id("next-speakers")).to_contain_text("Ana")

            host.get_by_role("button", name="Pause").click()
            for page in (host, member):
                expect(page.locator(".status").get_by_text("Paused")).to_be_visible()
            expect(member.get_by_text(f"Paused by {a.email.split('@')[0]}.")).to_be_visible()
            host.get_by_role("button", name="Resume").click()
            expect(member.locator(".status").get_by_text("Paused")).to_have_count(0)
            host.get_by_role("button", name="Stop").click()
            host.get_by_role("dialog").get_by_role("button", name="Stop").click()
            for page in (host, member):
                expect(page.get_by_role("link", name="Read the report").first).to_be_visible(
                    timeout=30000
                )
            member.get_by_role("link", name="Read the report").first.click()
            expect(member).to_have_url(re.compile(r"/report$"))
            expect(member.get_by_text("Hold it until the screen is done.")).to_have_count(
                0
            )  # report tab
        finally:
            runner.send_signal(signal.SIGTERM)
            runner.wait(timeout=60)

        quiet = debate(api, team, b.user_id, interventions="hosts")  # no runner: it stays queued
        member.goto(f"{base}/w/{team}/debates/{quiet}")
        expect(member.get_by_test_id("observing")).to_be_visible()
        expect(member.get_by_placeholder("Type a message to the room")).to_have_count(0)
        host.goto(f"{base}/w/{team}/debates/{quiet}")
        expect(host.get_by_placeholder("Type a message to the room")).to_be_visible()
        expect(host.get_by_text("Waiting for a runner to start the debate.")).to_be_visible()
        assert api.post(f"/ad/v1/w/{team}/debates/{quiet}/stop").status_code == 200
        expect(host.get_by_role("link", name="Read the report").first).to_be_visible(timeout=30000)
        browser.close()


def test_the_room_says_why_a_queued_debate_waits(tmp_path):
    """I-088 (NEW-697): a debate queued behind two running ones of its workspace says so in the
    room, in English and in Chinese, where every queued debate read "Waiting for a runner to start
    the debate."; and when a place is freed the room says the runner by itself within its 15
    seconds, with no event of the waiting debate to tell it. The words and the reading itself, with
    nothing between the store and the strip, are ``web/src/roomWaiting.test.ts``."""
    from tests.store.support import connect
    from tests.web.test_two_browsers_live import session

    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        waiting = debate(api, team, b.user_id)
        taken = [debate(api, team, b.user_id) for _ in range(2)]
        # Two are taken by runners, as a claim leaves a workspace at its cap.
        with connect("owner") as conn:
            conn.execute(
                "UPDATE agents_debate.debates SET status = 'running', runner_id = 'room-runner',"
                " lease_until = now() + interval '10 minutes', started_at = now()"
                " WHERE id = ANY(%s)",
                (taken,),
            )
        browser = pw.chromium.launch()
        try:
            host = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            room = f"{base}/w/{team}/debates/{waiting}/room"
            host.goto(room)
            sign_in(host, None, a.email)
            at_cap = "Waiting its turn: two debates are already running in this workspace."
            for_runner = "Waiting for a runner to start the debate."
            expect(host.get_by_text(at_cap)).to_be_visible()
            expect(host.get_by_text(for_runner)).to_have_count(0)
            reader = browser.new_context(
                locale="zh-CN", viewport={"width": 1440, "height": 900},
                storage_state=session(browser, base, b.email),
            ).new_page()  # fmt: skip
            reader.goto(room)
            expect(reader.get_by_text("等待轮到：本空间已有两场辩论正在运行。")).to_be_visible()

            path = f"/ad/v1/w/{team}/debates/{taken[0]}"
            assert api.post(f"{path}/pause").status_code == 200
            assert api.post(f"{path}/stop").status_code == 200  # a paused one ends: a place is free
            expect(host.get_by_text(for_runner)).to_be_visible(timeout=25000)
            expect(host.get_by_text(at_cap)).to_have_count(0)
        finally:
            # The seeded runner ends its debates: none is left waiting.
            with connect("owner") as conn:
                conn.execute(
                    "UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL,"
                    " lease_until = NULL, ended_at = now() WHERE id = ANY(%s)"
                    " AND status IN ('queued', 'running', 'paused')",
                    ([waiting, *taken],),
                )
            browser.close()


def test_the_rooms_timer_follows_the_servers_clock(tmp_path):
    """I-080 (NEW-557): the room's timer reads the server's clock. The offset between the server's
    clock and the browser's is measured from the ``Date`` header of the room's answers, so a
    browser whose own clock stands 90 seconds from the server's shows the turn as every other
    reader sees it. A real runner offers the human seat's turn; the browser's clock is set 90
    seconds ahead of the server's, then 90 behind, then thirty seconds before the turn's deadline,
    and each time the room is opened anew (the measure is taken at connect): the strip counts the
    turn on the server's clock alone, and says nothing of time left with more than a minute of it.
    The arithmetic and the words are ``web/src/turnTimer.test.ts`` and ``web/src/serverClock.test.ts``.
    """
    from tests.store.support import connect
    from tests.web.test_two_browsers_live import session

    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        debate_id = debate(api, team, b.user_id)
        path = f"/ad/v1/w/{team}/debates/{debate_id}"
        lin = next(s["id"] for s in api.get(path).json()["seats"] if s["kind"] == "human")
        runner = start_runner(fake_cli(tmp_path, seconds=2.0), tmp_path / "runner.log")
        browser = pw.chromium.launch()
        try:
            offered = None
            for _ in range(120):  # the runner speaks for Ana, then the turn is offered to Lin
                events = api.get(f"{path}/events", params={"after_seq": 0}).json()["items"]
                offered = next(
                    (e for e in events if e["type"] == "turn.offered" and e["seat_id"] == lin),
                    None,
                )
                if offered:
                    break
                time.sleep(0.5)
            assert offered, "the human seat's turn was not offered"
            at = datetime.fromisoformat(offered["at"])
            deadline = datetime.fromisoformat(offered["payload"]["deadline_at"])
            assert deadline - at == timedelta(seconds=900)  # a human seat's speech limit

            host = browser.new_context(
                viewport={"width": 1440, "height": 900},
                storage_state=session(browser, base, a.email),
            ).new_page()  # fmt: skip
            room = f"{base}/w/{team}/debates/{debate_id}/room"
            ahead, behind = timedelta(seconds=90), timedelta(seconds=-90)
            clocks = [
                ("90 seconds ahead of the server's", lambda: datetime.now(UTC) + ahead),
                ("90 seconds behind the server's", lambda: datetime.now(UTC) + behind),
                ("thirty seconds before the deadline", lambda: deadline - timedelta(seconds=30)),
            ]
            for said, browser_clock in clocks:
                host.clock.set_fixed_time(browser_clock())  # Date alone: the page's timers run on
                host.goto(room)
                expect(host.get_by_text("Waiting for Lin")).to_be_visible(timeout=15000)
                read = re.fullmatch(
                    r"(\d+):(\d\d) / (\d+):(\d\d)",
                    host.locator(".timer .mono").text_content().strip(),
                )
                assert (
                    read
                ), f"the strip's timer, with the browser's clock {said}: {host.locator('.timer').text_content()}"
                used = int(read[1]) * 60 + int(read[2])
                served = (
                    datetime.now(UTC) - at
                ).total_seconds()  # how long the turn has been open, by the server
                assert (
                    abs(used - served) <= 5
                ), f"the strip read {read[0]} with the browser's clock {said}; the server's count is {served:.0f}"
                expect(host.locator(".timer")).not_to_contain_text(
                    "left"
                )  # a quarter of an hour is left
                expect(host.get_by_test_id("time-up")).to_have_count(0)

            assert api.post(f"{path}/stop").status_code == 200
            expect(host.get_by_role("link", name="Read the report").first).to_be_visible(
                timeout=30000
            )
        finally:
            runner.send_signal(signal.SIGTERM)
            runner.wait(timeout=60)
            if api.get(path).json()["status"] not in ("completed", "stopped", "failed"):
                with connect("owner") as conn:  # a failed run leaves no debate running
                    conn.execute(
                        "UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL,"
                        " lease_until = NULL, ended_at = now() WHERE id = %s"
                        " AND status IN ('queued', 'running', 'paused')",
                        (debate_id,),
                    )
            browser.close()
