"""The walk the demo camera follows: sign in, set up a debate, follow it live and answer from the
turn form, read the result, publish it, start a follow-up from the report's dialog, stop it and
read the line of debates it joins.

``record_demo.py`` drives it on the stack. Each ``take.shot`` is one caption on screen. Inside a
shot every wait for the page sits in a ``take.rest()``: ``record_demo_cut.cuts`` leaves those out
of the video, so the viewer sees what was done, at the pace it was done, on any machine. A shot
ends when the page its last click asked for is on screen, and the next opens on it.
"""

from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import expect

from scripts.record_demo_take import Hand, Take, hold, scroll_to, scroll_within, typing
from tests.service.support import PASSWORD

DELAYS = {"en": 14, "zh": 42}  # ms a character, as the person types


def arrive(page, hand: Hand, take: Take, words, t: dict, lang: str, base: str, team: str) -> str:
    """Sign in, open the team and start a debate from its question box. Returns the debate's id."""
    home = f"{base}/w/{team}"
    email = page.locator("input[type=email]")
    page.goto(f"{base}/signin")
    email.wait_for()  # the video opens on the sign-in page, rendered
    with take.shot("signin", 4.5):
        hold(page, 0.5)
        typing(page, hand, email, f"{words.account}@example.test", 45)
        typing(page, hand, page.locator("input[type=password]"), PASSWORD, 14)
        hold(page, 0.2)
        hand.click(page.locator("button[type=submit].btn-primary"), 0.35)
        with take.rest():
            expect(page).to_have_url(f"{base}/w")
            page.locator("article.card").first.wait_for()
        hold(page, 0.5)
    with take.shot("workspaces", 3.5):
        card = page.locator("article.card").filter(has_text=words.team)
        hold(page, 0.9)
        hand.click(card.locator("button.btn"))
        with take.rest():
            expect(page).to_have_url(home)
            page.locator("#question").wait_for()
        hold(page, 0.5)
    with take.shot("debates", 4.5):
        box, brief = page.locator("#question"), page.get_by_label(t["setup.brief"])
        hold(page, 0.8)
        typing(page, hand, box, words.topic, 55)
        hold(page, 0.25)
        hand.click(page.locator("#question + button"), 0.35)
        with take.rest():
            expect(page.get_by_placeholder(t["setup.question_placeholder"])).to_have_value(
                words.topic
            )
            brief.wait_for()
        hold(page, 0.4)
    with take.shot("question", 5.0):
        hold(page, 0.6)
        typing(page, hand, brief, words.brief, DELAYS[lang] // 2 + 2)
        hold(page, 0.25)
        hand.click(page.locator(".bar .btn-primary"), 0.35)
        with take.rest():
            expect(page).to_have_url(re.compile(r"/setup/roster$"))
            page.locator("ul.rows > li.row").first.wait_for()
        hold(page, 0.4)
    return page.url.split("/debates/")[1].split("/")[0]


def seats(page, hand: Hand, take: Take, words, t: dict) -> None:
    """The roster (the neutral seat removed, the local agent renamed, the human seat added), then
    the protocol and the review."""

    def named(key: str, letter: str) -> str:
        """What the roster says of the default seat ``letter``: ``Edit Agent A``, ``Remove ...``."""
        return t[key].format(name=t["setup.default_name"].format(letter=letter))

    def seat_gone(letter: str) -> None:
        """Waits, in a rest, until the roster no longer shows the default seat ``letter``."""
        with take.rest():
            page.get_by_role("button", name=named("setup.remove_seat", letter)).wait_for(
                state="hidden", timeout=30000
            )

    drawer = page.get_by_role("dialog")
    save = drawer.get_by_role("button", name=t["setup.seat_save"])
    with take.shot("roster", 4.5):
        hold(page, 0.8)
        hand.click(page.get_by_role("button", name=named("setup.remove_seat", "C")))
        seat_gone("C")
        hold(page, 0.4)
        hand.click(page.get_by_role("button", name=named("setup.edit_seat", "A")))
        field = drawer.get_by_label(t["setup.seat_name"])
        with take.rest():
            field.wait_for()
        hold(page, 0.2)
        typing(page, hand, field, words.agent, 110)
        hand.click(save, 0.35)
        with take.rest():
            expect(drawer).to_have_count(0)
        hold(page, 0.4)
    with take.shot("human", 4.5):
        hand.click(page.get_by_role("button", name=t["setup.add_human"], exact=True))
        field = drawer.get_by_label(t["setup.seat_name"])
        with take.rest():
            field.wait_for()
        hold(page, 0.2)
        typing(page, hand, field, words.human, 110)
        hand.click(drawer.get_by_role("button", name=t["debate.stance_oppose"], exact=True), 0.3)
        hold(page, 0.25)
        hand.click(save, 0.35)
        with take.rest():
            expect(drawer).to_have_count(0)
        hold(page, 0.4)
        hand.click(page.get_by_role("button", name=named("setup.remove_seat", "B")))
        seat_gone("B")
        hold(page, 0.4)
    with take.shot("protocol", 4.0):
        hand.click(page.locator(".bar .btn-primary"), 0.35)
        fewer = page.get_by_role("button", name=t["setup.fewer_rounds"])
        with take.rest():
            expect(page).to_have_url(re.compile(r"/setup/protocol$"))
            fewer.wait_for()
        hold(page, 0.9)
        hand.click(fewer)
        hold(page, 0.5)
        hand.click(fewer, 0.25)
        hold(page, 0.9)
    with take.shot("review", 3.5):
        hand.click(page.locator(".bar .btn-primary"), 0.35)
        with take.rest():
            expect(page.get_by_text(t["setup.ready"], exact=True)).to_be_visible()
        hold(page, 1.8)


def live(page, hand: Hand, take: Take, words, t: dict, lang: str, gate: Path) -> None:
    """The room while the debate runs: the agent's speeches and the person's three turns."""
    delay = DELAYS[lang]
    speech, editor = page.locator("article.speech"), page.locator(".editor")
    add_claim = editor.get_by_role("button", name=t["human.add_claim"], exact=True)
    add_reply = editor.get_by_role("button", name=t["human.add_reply"], exact=True)
    submit = editor.get_by_role("button", name=t["room.submit"], exact=True)
    prose = page.locator("#human-speech-prose")

    def begin() -> None:
        """The person's turn: Start writing."""
        with take.rest():
            editor.locator("button.btn-primary").wait_for(timeout=60000)
        hold(page, 0.3)
        hand.click(editor.locator("button.btn-primary"), 0.4)
        with take.rest():
            prose.wait_for()

    def tab(name: str) -> None:
        """Opens the ledger's ``name`` tab once its panel can be shown."""
        hand.click(page.locator(f"#ledger-tab-{name}"), 0.4)
        with take.rest():
            page.locator(f"#ledger-panel-{name}").wait_for()

    with take.shot("room", 4.0):
        hand.click(page.get_by_role("button", name=t["setup.start"], exact=True), 0.5)
        with take.rest():
            expect(page).to_have_url(re.compile(r"/room$"))
            expect(page.get_by_test_id("connection")).to_have_text(t["room.conn_connected"])
        hold(page, 0.7)
        tab("claims")
        hold(page, 1.0)
    with take.shot("opening", 4.5):
        hand.drift()  # the hand waits too
        gate.touch()  # the agent's first speech starts now, with the room on screen
        with take.rest():
            speech.first.wait_for(timeout=60000)
            page.get_by_test_id("claim-A1").wait_for(timeout=20000)
        hold(page, 1.9)
    with take.shot("sources", 3.5):
        tab("evidence")
        hold(page, 1.7)
        hand.click(page.locator("#ledger-tab-claims"), 0.3)
    with take.shot("people", 3.5):
        tab("people")
        hold(page, 1.5)
        hand.click(page.locator("#ledger-tab-claims"), 0.3)
    with take.shot("write", 4.5):
        begin()
        hold(page, 0.3)
        typing(page, hand, prose, words.turns["B:opening"].prose, delay)
    with take.shot("claim", 4.5):
        hand.click(add_claim, 0.35)
        claim = page.locator("#claim-text-0")
        with take.rest():
            claim.wait_for()
        hold(page, 0.2)
        typing(page, hand, claim, words.turns["B:opening"].claim, delay)
        hold(page, 0.2)
        hand.click(submit, 0.4)
        with take.rest():
            page.get_by_test_id("claim-B1").wait_for(timeout=20000)
        hold(page, 1.1)
    reply = words.turns["B:rebuttal"]
    with take.shot("reply", 4.5):
        begin()
        hold(page, 0.2)
        typing(page, hand, prose, reply.prose, delay)
    with take.shot("rebut", 5.0):
        hand.click(add_reply, 0.35)
        pick = page.locator("#extra-reply-claim-0")
        with take.rest():
            pick.wait_for()
        hold(page, 0.2)
        hand.click(pick, 0.3)
        pick.select_option(reply.reply[0])
        hold(page, 0.25)
        hand.click(page.locator("label[for='extra-move-0-rebut']"), 0.25)
        hold(page, 0.2)
        typing(page, hand, page.locator("#extra-reply-text-0"), reply.reply[2], delay)
        hold(page, 0.2)
        hand.click(submit, 0.4)
        hold(page, 0.7)

    def told(key: str):
        """Robin's speech ``key`` as the stream shows it."""
        return speech.filter(has_text=words.speeches[key][:24]).first

    with take.shot("concession", 4.5):
        hand.drift()
        with take.rest():
            told("A:rebuttal").wait_for(timeout=60000)
            # The closing follows the rebuttal within a second, and the page moves with each
            # speech that comes in: until both are there, a click lands beside what it meant.
            told("A:closing").wait_for(timeout=60000)
        hand.to(told("A:rebuttal"), 0.6)
        hold(page, 1.2)
        hand.click(page.locator("#ledger-tab-questions"), 0.4)
        with take.rest():
            page.locator("#ledger-panel-questions").wait_for()
            page.get_by_test_id("question-Q1").wait_for()
        hold(page, 1.0)
    with take.shot("closing", 3.5):
        hand.to(told("A:closing"), 0.6)  # Robin's summing-up, with Dana's turn under it
        hold(page, 2.4)
    closing = words.turns["B:closing"]
    label, move, summary = closing.move
    with take.shot("duty", 4.5):
        begin()
        hold(page, 0.6)
        typing(page, hand, prose, closing.prose, 6)
        field = page.locator(f"#duty-question-{closing.answer[0]}")
        typing(page, hand, field, closing.answer[1], delay)
    with take.shot("move", 4.5):
        hand.click(page.locator(f"label[for='duty-move-{label}-{move}']"), 0.3)
        hold(page, 0.25)
        typing(page, hand, page.locator(f"#duty-claim-{label}"), summary, delay)
        typing(page, hand, page.locator("#human-would-change"), closing.would_change, delay)
        hand.click(submit, 0.4)
        with take.rest():
            page.get_by_role("link", name=t["room.read_report"]).first.wait_for(timeout=120000)
    with take.shot("ended", 3.0):
        hold(page, 2.2)


def result(
    page, hand: Hand, take: Take, words, t: dict, base: str, team: str, debate: str, gate: Path
) -> None:
    """The result screen and its publishing, then a follow-up from the report's dialog: its room,
    its end, and the Lineage tab of its report."""
    one, dialog = f"{base}/w/{team}/debates/{debate}", page.get_by_role("dialog")
    with take.shot("verdict", 4.0):
        hand.click(page.get_by_role("link", name=t["room.read_report"]).first, 0.45)
        with take.rest():
            expect(page).to_have_url(f"{one}/report")
            page.get_by_test_id("verdict-section").wait_for()
        hold(page, 2.8)
    with take.shot("positions", 4.0):
        scroll_to(page, 'section[aria-labelledby="positions-heading"]')
        hold(page, 2.0)
    with take.shot("map", 3.5):
        scroll_to(page, '[data-testid="claim-map-section"]')
        hold(page, 1.6)
    with take.shot("evidence", 4.0):
        scroll_to(page, '[data-testid="evidence-section"]')
        hold(page, 1.8)
    with take.shot("spots", 4.5):
        scroll_to(page, '[data-testid="concessions-section"]')
        hold(page, 1.0)
        scroll_to(page, '[data-testid="blind-spots-section"]')
        hold(page, 1.2)
    with take.shot("publish", 4.5):
        scroll_to(page, '[data-testid="report-memory-section"]')
        hand.click(page.get_by_test_id("publish-memory-btn"), 0.4)
        with take.rest():
            dialog.wait_for()
        hold(page, 1.0)
        hand.click(dialog.locator("label.check-label.font-bold"), 0.35)
        with take.rest():
            expect(dialog.get_by_test_id("publish-human-text")).to_be_checked()
        hold(page, 0.8)
    with take.shot("published", 3.5):
        hand.click(page.get_by_test_id("publish-submit"), 0.3)
        with take.rest():
            expect(dialog).to_have_count(0, timeout=60000)
            page.get_by_test_id("memory-status-badge").wait_for()
        hold(page, 2.2)
    with take.shot("transcript", 3.5):
        hand.click(page.locator(f"a.tab[href$='/debates/{debate}/transcript']"), 0.45)
        with take.rest():
            expect(page).to_have_url(f"{one}/transcript")
            page.locator("ol.stream article.speech").first.wait_for()
        hold(page, 1.8)
    with take.shot("followup", 4.5):
        hand.click(page.locator(f"a.tab[href$='/debates/{debate}/report']"), 0.45)
        with take.rest():
            expect(page).to_have_url(f"{one}/report")
        hand.click(page.get_by_test_id("start-followup-btn"), 0.45)
        with take.rest():
            dialog.wait_for()  # the follow-up dialog and its three checklists (I-040)
            dialog.get_by_test_id("followup-attacks").wait_for()  # the last of the three is drawn
        hand.to(dialog.get_by_test_id("followup-questions"), 0.5)  # the hand goes down the lists
        hand.to(dialog.get_by_test_id("followup-claims"), 0.5)
        hand.to(dialog.get_by_test_id("followup-attacks"), 0.5)
    with take.shot("followbrief", 4.0):
        hand.click(dialog.get_by_test_id("followup-edit"), 0.45)
        brief = page.get_by_label(t["setup.brief"])
        with take.rest():
            page.get_by_test_id("followup-banner").wait_for()
            brief.wait_for()
        hand.to(brief, 0.4)
        scroll_within(page, brief)  # what was ticked is written at the end of the brief
    with take.shot("followstart", 4.5):
        for step in ("roster", "protocol", "review"):
            hand.click(page.locator(".bar .btn-primary"), 0.3)
            with take.rest():
                expect(page).to_have_url(re.compile(rf"/setup/{step}$"))
            hold(page, 0.25)
        follow = page.url.split("/debates/")[1].split("/")[0]
        gate.unlink()  # the follow-up's first speech waits too, until the host stops the debate
        hand.click(page.get_by_role("button", name=t["setup.start"], exact=True), 0.45)
        with take.rest():
            expect(page).to_have_url(re.compile(r"/room$"))
            page.get_by_test_id("connection").wait_for()
        hold(page, 0.9)
    with take.shot("memory", 4.0):
        with take.rest():
            page.get_by_test_id("room-lineage").wait_for()
        hold(page, 1.0)
        hand.click(page.locator("#ledger-tab-memory"), 0.45)
        with take.rest():
            page.get_by_test_id("recalled-item").first.wait_for()
        hold(page, 1.7)
    with take.shot("stop", 4.0):
        hand.click(page.locator(".bar-controls .btn-danger"), 0.5)
        with take.rest():
            dialog.wait_for()
        hold(page, 2.4)
    with take.shot("stopped", 3.5):
        confirm = dialog.get_by_role("button", name=t["room.stop"], exact=True)
        with take.rest():
            expect(confirm).to_be_enabled()
        hand.click(confirm, 0.35)
        with take.rest():
            expect(dialog).to_have_count(0)
            # The room stays live until the server has ended the debate, seconds on a slow machine:
            # waited for here, so that the shot shows the stopped room, not a live one.
            page.locator(".composer").get_by_text(t["room.ended_line"]).wait_for(timeout=60000)
        hold(page, 2.4)
    own = f"{base}/w/{team}/debates/{follow}"
    with take.shot("lineage", 5.0):
        hand.click(page.locator(".composer").get_by_role("link", name=t["room.read_report"]), 0.45)
        with take.rest():
            expect(page).to_have_url(f"{own}/report")
            page.locator("nav.tabs").wait_for()
        hold(page, 0.5)
        hand.click(page.locator(f"a.tab[href$='/debates/{follow}/lineage']"), 0.45)
        with take.rest():
            expect(page).to_have_url(f"{own}/lineage")
            # What became of each item carried into the debate is read from its result, which a
            # stopped debate has written only after its end: waited for here.
            page.get_by_test_id("lineage-own-state").first.wait_for(timeout=60000)
        hold(page, 1.1)
        scroll_to(page, "#lineage-heading")  # the line, and under it every item carried, in view
        hold(page, 1.3)
