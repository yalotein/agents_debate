"""The live Check of the follow-up and lineage gaps of Wave K (gate tier 2), on real services in
real browsers.

Row K.3 (I-050): the states a shared link carries (design 30 line 183). In a running room a host
selects a claim, a source and a question and opens panels: each writes its key into the address and
keeps the others; "Copy room link" copies the debate's address with all of it. Another member opens
that link and gets the room as the host saw it, and opens a link to each state alone: the claim's
speeches, the speech a permalink names, the Evidence row, the question and each panel, each brought
into view and not under the room's sticky turn strip. When the debate has ended, the permalink still
opens the transcript on its speech.

In the report of a debate the scripted CLI played to its end, a source and a question selected on
the report page and a claim selected on the Claims tab each write their key and keep the others;
the debate's own address opens the report on the tab that shows what the link names, the item in
view, a tab the link names is kept, and while the debate is live the same address opens the room
with what it names. Every state is then captured in English and Chinese, light and dark, at 1440
and 390 wide (``gap-*.png`` in ``AD_WEB_SHOTS``) and walked with the keyboard.

Row K.4 (I-040): the follow-up dialog with its three checklists (design 32 section 7.6), opened
by the questions the host ticks on the report or by "Start follow-up debate". "Same roster and
protocol" makes the draft with the parent and a brief holding the ticked items and opens its review
step; "Edit before starting" opens the create flow with the brief filled.

Row K.5 (I-039): a published debate and the follow-up that continues it, played to its end by the
scripted CLI with the human seat answering through the turn routes. The follow-up's result holds
each carried item with the state its own ledger gave the item of that label, the list says in short
what each record holds and what memory gave each debate and what each added; the follow-up's
Lineage tab shows the line with this debate marked and each carried item's state before and after,
with a link to where it was settled; the workspace memory page lists both debates. The helpers of
the three rows are in ``tests/web/lineage_support.py``.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import uuid
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests import test_publish as fixture
from tests.runner.scripted import JOIN, JOIN_VERDICT, scripted_cli
from tests.service import support
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.lineage_support import (
    BRIEF,
    LEDGER,
    PHONE,
    PICKED,
    SEATS,
    a_line_of_debates,
    brought,
    edit_before_starting,
    follow_up_dialog,
    look,
    played,
    query_of,
    result_of,
    runner_of,
    the_brief,
)
from tests.web.test_two_browsers_live import (
    SHOTS,
    debate,
    serve_with_runner,
    session,
)

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def test_a_room_link_opens_the_room_as_it_was_sent(tmp_path, monkeypatch):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")  # the script cites example.org
    a, reader, holder = person(), person(), person()
    team = new_team(a)
    join(a, team, reader)
    join(a, team, holder)  # holds the human seat and never plays it: the room stays live
    gate = tmp_path / "go"  # the first speech starts when this file exists
    cli = scripted_cli(tmp_path, JOIN, JOIN_VERDICT, gate=gate, gate_wait=150.0)
    server, base = serve_with_runner(cli, tmp_path / "serve.log")
    runner = int(subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True,
                                text=True).stdout.split()[0])  # fmt: skip
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        live = debate(api, team, holder.user_id)
        room = f"/w/{team}/debates/{live}/room"
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()

            # The host selects a claim, a source and a question and opens panels: each writes its key.
            host = flow.opened(browser, base, a.email)
            host.goto(f"{base}{room}")
            flow.connected(host)
            gate.touch()
            expect(host.get_by_test_id("claim-A2")).to_be_visible(timeout=60000)
            host.locator("[data-testid='claim-A1'] .claim-trigger").click()
            expect(host).to_have_url(re.compile(r"claim=A1"))
            expect(host.get_by_test_id("claim-stream-filter")).to_contain_text("A1")
            host.locator("#ledger-tab-evidence").click()
            host.locator("[data-testid='source-S2'] .pick").click()
            expect(host.locator("[data-testid='source-S2'] .pick")).to_have_attribute("aria-pressed", "true")  # fmt: skip
            host.locator("#ledger-tab-questions").click()
            host.locator("[data-testid='question-Q1'] .pick").click()
            expect(host.locator("[data-testid='question-Q1'] .pick")).to_have_attribute("aria-pressed", "true")  # fmt: skip
            host.get_by_test_id("room-here").click()  # "n here" opens People
            expect(host.locator("#ledger-panel-people")).to_be_visible()
            host.locator("#ledger-tab-memory").click()
            expect(host.locator("#ledger-panel-memory")).to_be_visible()
            sent = {"claim": ["A1"], "view": ["memory"], "source": ["S2"], "question": ["Q1"]}
            assert query_of(host.url) == sent, host.url  # each key written, the others kept
            host.context.grant_permissions(["clipboard-read", "clipboard-write"])
            copy = host.locator(".bar-controls button").first
            copy.click()
            expect(copy).to_have_text("Copied")
            copied = host.evaluate("navigator.clipboard.readText()")

            stored = api.get(f"/ad/v1/w/{team}/debates/{live}/events", params={"after_seq": 0}).json()  # fmt: skip
            seq = next(e["seq"] for e in stored["items"] if e["type"] == "speech.accepted")
            look(
                browser,
                base,
                {
                    "gap-room-claim": f"{room}?claim=A1",
                    "gap-room-speech": f"{room}?speech={seq}",
                    "gap-room-view-evidence": f"{room}?view=evidence&source=S2",
                    "gap-room-view-questions": f"{room}?view=questions&question=Q1",
                    "gap-room-view-people": f"{room}?view=people",
                    "gap-room-view-memory": f"{room}?view=memory",
                },
                reader.email,
            )

            # "Copy room link" copies the debate's one link with the room's state in it.
            parts = urlsplit(copied)
            assert (parts.path, parse_qs(parts.query)) == (
                f"/w/{team}/debates/{live}",
                sent,
            ), copied

            # The host's address, in another member's browser: the room as the host saw it.
            got = browser.new_context(viewport=flow.SCREEN, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            got.goto(host.url)
            flow.connected(got)
            expect(got.locator("#ledger-panel-memory")).to_be_visible()
            for tab, row in (("evidence", "source-S2"), ("questions", "question-Q1")):
                got.locator(f"#ledger-tab-{tab}").click()
                expect(got.get_by_test_id(row)).to_have_class(PICKED)
            got.locator("#ledger-tab-claims").click()
            expect(got.locator("[data-testid='claim-A1'] .claim-trigger[aria-pressed='true']")).to_be_visible()  # fmt: skip
            got.context.close()

            # A link to each state alone, on a phone where one column is shown at a time: the panel
            # that shows it is open, what it names is picked and brought into view clear of the
            # sticky bands, and a reload opens the same room.
            page = browser.new_context(viewport=PHONE, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            stream, chip = ".stream-col", "[data-testid='claim-stream-filter']"
            states = {
                "claim=A1": (stream, f"#seq-{seq}"),  # the speech that made the claim
                f"speech={seq}": (stream, f"#seq-{seq}"),
                "source=2": ("#ledger-panel-evidence", "[data-testid='source-S2']"),  # the design's number
                "question=Q1": ("#ledger-panel-questions", "[data-testid='question-Q1']"),
                "view=people": ("#ledger-panel-people", None),
                "view=memory": ("#ledger-panel-memory", None),
            }  # fmt: skip
            for query, (shown, item) in states.items():
                for again in range(2):  # opened, then opened again by a reload
                    if again:
                        page.reload()
                    else:
                        page.goto(f"{base}{room}?{query}")
                    flow.connected(page)
                    expect(page.locator(shown)).to_be_visible()
                    if item:
                        brought(page, item)
                if query == "claim=A1":
                    # The stream says what it shows.
                    expect(page.locator(chip)).to_contain_text("A1")
                if item and item.startswith("[data-testid"):
                    expect(page.locator(item)).to_have_class(PICKED)
            page.context.close()

            # The debate ends: a permalink still opens the transcript on its speech.
            flow.stop_dialog(host)
            host.get_by_role("dialog").get_by_role("button", name="Stop").click()
            expect(host.get_by_role("link", name="Read the report").first).to_be_visible(timeout=60000)  # fmt: skip
            later = browser.new_context(viewport=flow.SCREEN, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            later.goto(f"{base}{room}?speech={seq}")
            expect(later).to_have_url(
                f"{base}/w/{team}/debates/{live}/transcript?speech={seq}", timeout=60000
            )
            expect(later.locator(f"#seq-{seq}.speech-highlighted")).to_be_visible()
            brought(later, f"#seq-{seq}")
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)


def test_a_report_link_opens_the_report_on_what_it_names(tmp_path, monkeypatch):
    """Row K.3 in the report: a selection on the report page, on the Evidence tab and on the Claims
    tab writes its key and keeps the others; the debate's own address opens on the tab that shows
    what the link names, the item in view, and a tab the link names is kept; while the debate is
    live the same address opens the room with what it names; a permalink opens the transcript on
    its speech once the debate has ended."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")  # the script cites example.org
    a, reader, holder = person(), person(), person()
    team = new_team(a)
    join(a, team, reader)
    join(a, team, holder)  # holds the human seat and plays it through the API
    gate = tmp_path / "go"  # the first speech starts when this file exists
    cli = scripted_cli(tmp_path, JOIN, JOIN_VERDICT, gate=gate, gate_wait=150.0)
    server, base = serve_with_runner(cli, tmp_path / "serve.log")
    runner = int(subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True,
                                text=True).stdout.split()[0])  # fmt: skip
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        done = debate(api, team, holder.user_id)
        served = f"/ad/v1/w/{team}/debates/{done}"  # as the service names the debate
        one = f"/w/{team}/debates/{done}"  # and as the browser does
        gate.touch()
        played(api, team, done, holder)
        result_of(api, served)
        stored = api.get(f"{served}/events", params={"after_seq": 0}).json()
        seq = next(e["seq"] for e in stored["items"] if e["type"] == "speech.accepted")  # made A1
        waiting = debate(
            api, team, holder.user_id
        )  # its human seat is never played: the room stays live
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()

            # The host selects a source and a question on the report page and a claim on the Claims
            # tab: each writes its key and keeps the others; a claim opens the transcript.
            host = flow.opened(browser, base, a.email)
            host.goto(f"{base}{one}/report")
            host.locator("[data-testid='evidence-section'] [data-testid='source-S2'] .pick").click()  # fmt: skip
            expect(host).to_have_url(re.compile(rf"{one}/report\?source=S2$"))
            host.locator("[data-testid='questions-section'] [data-testid='question-Q1'] .pick").click()  # fmt: skip
            expect(host).to_have_url(re.compile(r"\?source=S2&question=Q1$"))  # the source is kept
            host.locator("nav.tabs a").filter(has_text=re.compile(r"^Claims")).click()
            host.locator("[data-testid='claim-A1'] .claim-trigger").click()
            expect(host).to_have_url(re.compile(rf"{one}/transcript\?claim=A1$"))
            expect(host.get_by_test_id("claim-stream-filter")).to_contain_text("A1")

            look(
                browser,
                base,
                {
                    "gap-report-claim": f"{one}/transcript?claim=A1",
                    "gap-report-speech": f"{one}/transcript?speech={seq}",
                    "gap-report-evidence-source": f"{one}/evidence?source=S2",
                    "gap-report-question": f"{one}/report?question=Q1",
                    "gap-report-claim-selected": f"{one}/claims?claim=A1",
                    "gap-report-picks": f"{one}/report?claim=A1&source=S1&question=Q1",
                },
                reader.email,
            )

            # A link to each state, in another member's browser: the debate's own address opens on
            # the tab that shows what it names, the item in view; a tab the link names is kept.
            opened = browser.new_context(viewport=flow.SCREEN, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            states = (
                ("?claim=A1", "/transcript?claim=A1", f"#seq-{seq}", "speech-highlighted"),
                (f"?speech={seq}", f"/transcript?speech={seq}", f"#seq-{seq}", "speech-highlighted"),
                ("?source=2", "/evidence?source=2", "[data-testid='source-S2']", "picked"),  # the design's number
                ("?question=Q1", "?question=Q1", "[data-testid='question-Q1']", "picked"),
                ("/report?claim=A1", "/report?claim=A1", "[data-testid='claim-A1']", "claim-selected"),
            )  # fmt: skip
            for link, lands, item, marked in states:
                opened.goto(f"{base}{one}{link}")
                expect(opened).to_have_url(re.compile(re.escape(f"{base}{one}{lands}") + "$"))
                brought(opened, item)
                expect(opened.locator(item)).to_have_class(re.compile(rf"\b{marked}\b"))
            opened.context.close()

            # The same on a phone.
            phone = browser.new_context(viewport=PHONE, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            for link, _lands, item, _marked in states[2:4]:  # the source and the question
                phone.goto(f"{base}{one}{link}")
                expect(phone.locator(item)).to_have_class(PICKED)
                brought(phone, item)
            phone.context.close()

            # While the debate is live, its own address opens the room with what the link names.
            live = browser.new_context(viewport=flow.SCREEN, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            live.goto(f"{base}/w/{team}/debates/{waiting}?view=memory&claim=A1")
            url = f"{base}/w/{team}/debates/{waiting}/room?view=memory&claim=A1"
            expect(live).to_have_url(url)
            flow.connected(live)
            expect(live.locator("#ledger-panel-memory")).to_be_visible()
            live.context.close()

            # A permalink to a speech of the ended debate: the transcript, on that speech, in view.
            later = browser.new_context(viewport=flow.SCREEN, storage_state=session(browser, base, reader.email)).new_page()  # fmt: skip
            later.goto(f"{base}{one}/room?speech={seq}")
            expect(later).to_have_url(
                re.compile(re.escape(f"{base}{one}/transcript?speech={seq}") + "$")
            )
            brought(later, f"#seq-{seq}")
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)


def test_the_follow_up_dialog_carries_what_was_ticked_into_the_brief():
    """Row K.4 (I-040): the dialog, both ways out, the draft's brief, and each human seat's holder."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        parent, _ = support.ended(api, a, team, f"A four-day week? {uuid.uuid4().hex[:6]}", SEATS, LEDGER, fixture.VERDICT)  # fmt: skip
        with connect("owner") as conn:  # the parent's brief, and its human seats
            conn.execute("UPDATE agents_debate.debates SET brief = %s WHERE id = %s", (BRIEF, parent))  # fmt: skip
            conn.execute("UPDATE agents_debate.seats SET user_id = %s WHERE debate_id = %s AND kind = 'human'", (b.user_id, parent))  # fmt: skip
        one, served = f"/w/{team}/debates/{parent}", f"/ad/v1/w/{team}/debates"
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(f"{base}{one}/report")
        expect(host.locator("[data-testid='questions-section'] input[type=checkbox]")).to_have_count(3)  # fmt: skip
        # "Follow up on the selected": the dialog on the ticked question, and on nothing else.
        host.get_by_test_id("carry-Q2").check()
        host.get_by_test_id("followup-selected").click()
        opened = host.get_by_role("dialog")
        expect(opened.locator("input[type=checkbox]:checked")).to_have_count(1)
        expect(opened.get_by_test_id("followup-question-Q2")).to_be_checked()
        opened.get_by_test_id("followup-cancel").click()  # Cancel makes nothing
        expect(opened).to_have_count(0)
        assert [d["id"] for d in api.get(served).json()["items"]] == [parent]
        # "Start follow-up debate" opens the dialog on everything; two items are unticked.
        ticked = follow_up_dialog(host, untick=("followup-question-Q1", "followup-claim-A2"))
        opened = host.get_by_role("dialog")
        assert len(ticked) == 5 and "followup-attack-A4" in ticked, ticked
        for text in ("What about shifts?", "Morale rose.", "One quarter only."):
            expect(opened).to_contain_text(text)  # of each list: its item, with its text
        # "Same roster and protocol": the draft, with the parent and the brief; then its review step.
        opened.get_by_test_id("followup-same").click()
        expect(host).to_have_url(flow.step_url(base, team, "review"))
        follow = host.url.split("/debates/")[1].split("/")[0]
        later = api.get(f"{served}/{follow}").json()
        assert (later["status"], later["from_debate_id"], later["brief"]) == ("draft", parent, the_brief(ticked)), later["brief"]  # fmt: skip
        review = host.locator(".review")
        expect(review.locator("a").first).to_have_attribute("href", f"{one}/report")
        expect(review).to_contain_text("- Q2: Who pays?")
        expect(review).not_to_contain_text("- Q1:")
        # Each human seat is the starter's, never the parent's holder (rulings F42, F87).
        expect(review.locator(".holder")).to_have_text([a.email.split("@")[0]] * 2)
        assert [s["user_id"] for s in later["seats"] if s["kind"] == "human"] == [a.user_id] * 2
        # Started, the follow-up still recalls the parent through memory.
        published = api.post(f"{served}/{parent}/memory-publication")
        assert published.status_code == 200, published.text
        host.get_by_role("button", name="Start the debate", exact=True).click()
        expect(host).to_have_url(f"{base}{one.replace(parent, follow)}/room")
        flow.ledger("memory")(host)
        listed = host.get_by_test_id("memory-recalled-list")
        expect(listed.locator(f"a[href='{one}/report']")).to_be_visible()
        # "Edit before starting": the create flow with the brief filled; its Next makes the draft.
        host.goto(f"{base}{one}/report")
        ticked = follow_up_dialog(host, "followup-edit", ("followup-question-Q3", "followup-claim-C1"))  # fmt: skip
        expect(host).to_have_url(f"{base}/w/{team}/debates/new?from={parent}")
        expect(host.locator("textarea[rows='6']")).to_have_value(the_brief(ticked))
        host.get_by_role("button", name="Next: Roster").click()
        expect(host).to_have_url(flow.step_url(base, team, "roster"))
        second = host.url.split("/debates/")[1].split("/")[0]
        later = api.get(f"{served}/{second}").json()
        assert (later["from_debate_id"], later["brief"]) == (parent, the_brief(ticked)), later["brief"]  # fmt: skip
        look(browser, base, {"gap-followup-report": f"{one}/report", "gap-followup-dialog": (f"{one}/report", follow_up_dialog),
                             "gap-followup-form": (f"{one}/report", edit_before_starting),
                             "gap-followup-review": f"/w/{team}/debates/{second}/setup/review"}, a.email)  # fmt: skip
        browser.close()


def test_the_lineage_tab_shows_the_line_and_what_became_of_what_was_carried(tmp_path, monkeypatch):
    """Row K.5 (I-039): a published debate and the follow-up that continues it, played to its end.
    The follow-up's result holds each carried item with the state its own ledger gave the item of
    that label; the list says in short what each debate's record holds, what memory gave it and
    what it added; the Lineage tab shows the line with this debate marked, each carried item's
    state before and after, and where each was settled; the host's "Start a follow-up debate" is
    the report's dialog, here and in the empty state; the workspace memory page lists both debates
    with a link to each one's Memory tab."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")  # the script cites example.org
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)  # holds the follow-up's human seat and plays it through the turn routes
    server, base = serve_with_runner(
        scripted_cli(tmp_path, JOIN, JOIN_VERDICT), tmp_path / "serve.log"
    )
    runner = runner_of(server)
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        one = f"/w/{team}/debates"
        line = a_line_of_debates(api, team, a, b)
        parent, follow, lone = line["parent"], line["follow"], line["lone"]
        speech = line["speech"]
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            host = flow.opened(browser, base, a.email)
            page = f"{one}/{follow}"
            host.goto(f"{base}{page}/lineage")
            expect(host).to_have_url(f"{base}{page}/lineage")
            first, here, below = (host.get_by_test_id(f"lineage-debate-{n}") for n in (1, 2, 3))
            expect(first).to_contain_text("A four-day week?")
            expect(first.get_by_test_id("lineage-record")).to_contain_text("Run a pilot. (Medium)")
            expect(here.get_by_test_id("lineage-here")).to_have_text("This debate")
            expect(here.get_by_test_id("lineage-taken")).to_have_text("Carried from its parent: A2, C1, Q1, Q2, Q3")  # fmt: skip
            expect(below).to_contain_text("Draft")
            # Before and after: A2 was contested there and is unanswered here; the question Q1 was
            # answered here; C1 was never taken up, and its link is where the parent left it.
            expect(host.get_by_test_id("lineage-item-A2")).to_contain_text("In parent: Contested")
            expect(host.get_by_test_id("lineage-item-A2")).to_contain_text("In this debate: Unanswered")  # fmt: skip
            expect(host.get_by_test_id("lineage-item-Q1").get_by_test_id("lineage-own-state")).to_have_text("In this debate: Answered")  # fmt: skip
            left = host.get_by_test_id("lineage-item-C1")
            expect(left.get_by_test_id("lineage-own-state")).to_have_text(
                "Not examined in this debate"
            )
            expect(left.get_by_test_id("lineage-settled-link")).to_have_attribute(
                "href", f"{one}/{parent}/report?claim=C1"
            )
            # The host's "Start a follow-up debate" is on the tab, once, and opens the report's dialog.
            expect(host.get_by_test_id("start-followup-btn")).to_have_count(0)
            host.get_by_test_id("lineage-followup").click()
            expect(host.get_by_role("dialog")).to_be_visible()
            host.get_by_test_id("followup-cancel").click()
            # Where each was settled: the claim's speeches, and the speech that answered the question.
            host.get_by_test_id("lineage-item-A2").get_by_test_id("lineage-settled-link").click()
            expect(host).to_have_url(f"{base}{page}/transcript?claim=A2")
            expect(host.get_by_test_id("claim-stream-filter")).to_contain_text("A2")
            host.goto(f"{base}{page}/lineage")
            host.get_by_test_id("lineage-item-Q1").get_by_test_id("lineage-settled-link").click()
            expect(host).to_have_url(f"{base}{page}/transcript?speech={speech}")
            expect(host.locator(f"#seq-{speech}.speech-highlighted")).to_be_visible()
            # A debate with no parent and no follow-up yet: the empty state, with the host's way in.
            host.goto(f"{base}{one}/{lone}/lineage")
            expect(host.get_by_test_id("lineage-empty")).to_contain_text("This debate has no parent and no follow-up yet.")  # fmt: skip
            host.get_by_test_id("lineage-followup").click()
            expect(host.get_by_role("dialog")).to_be_visible()
            host.get_by_test_id("followup-cancel").click()
            # The workspace memory page lists both: debate 1 published by the host, with the link to
            # its Memory tab; debate 2 told what it was told and not in memory yet.
            memory = f"{base}/w/{team}/memory"
            host.goto(memory)
            expect(host).to_have_url(memory)
            first = host.get_by_test_id(f"memory-row-{parent}")
            expect(first.get_by_test_id("memory-published")).to_contain_text(
                f"Published by {a.email.split('@')[0]} on"
            )
            expect(first.get_by_test_id("memory-recalled")).to_have_text("-")
            expect(first.get_by_test_id("memory-open")).to_have_attribute(
                "href", f"{one}/{parent}/memory"
            )
            second = host.get_by_test_id(f"memory-row-{follow}")
            expect(second.get_by_test_id("memory-recalled")).to_have_text(str(line["recalled"]))
            expect(second.get_by_test_id("memory-published")).to_have_text("Not in memory yet")
            expect(second.get_by_test_id("memory-open")).to_have_attribute("href", f"{page}/memory")
            # "Memory" is a destination of the app bar, and the one the reader is on.
            destination = host.get_by_role("navigation", name="Main").get_by_role(
                "link", name="Memory", exact=True
            )
            expect(destination).to_have_attribute("href", f"/w/{team}/memory")
            expect(destination).to_have_attribute("aria-current", "page")
            look(browser, base, {"gap-lineage-tab": f"{page}/lineage", "gap-lineage-empty": f"{one}/{lone}/lineage"}, a.email)  # fmt: skip
            look(browser, base, {"gap-memory-page": f"/w/{team}/memory"}, b.email)
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)
