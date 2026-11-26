"""A human seat's editor that carries a duty in the room's column layout (gate tier 2; K:WEB-2).

The editor grows to three fifths of the column, and under a late joiner's catch-up card it left
the band between the turn strip and the composer a sliver on a desktop, nothing at all on a short
window. The band now keeps a floor while the composer's place keeps its own (``columnLayout.ts``):
the debate of the lineage Check is played to the human seat's turn with a duty, and its holder
opens the room at 1440x900 and changes the window to 1366x650, 768x800 and 1024x640, the card
shown all along: the browser's scroll that keeps the reader's place when the window changes is not
the reader's, so the card does not go with it (``follow.ts``; before, it went at the change into
one column). The band is as high as the floor the page gives it: its whole floor on the desktop,
less at the three smaller windows, where the card and the room bar leave the editor its own 160
and no more, so the band is short (under 100 pixels at 768x800 and at 1024x640, the smallest
windows of the layout, K:TRUTH-10); Pass and Submit are in the viewport and the window does not
scroll. With the card gone the band has its whole floor. On the tablet in portrait (768x800), where
one column is shown at a time, a ledger tab hides the composer's place and a change of the window
there leaves no floor; back on the stream the band has the floor of that window again (ADFIX-1).
Each size is captured as ``gap-room-editor-*.png``. The layout itself, with the host's composer, is
``tests/web/test_room_layout_live.py``.
"""

from __future__ import annotations

import os
import signal

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.runner.scripted import JOIN, JOIN_VERDICT, TOPIC, scripted_cli
from tests.service.support import join, new_team, person
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.lineage_support import ROSTER, WORDS, offered_to, played, runner_of
from tests.web.test_room_layout_live import BANDS, connected, shot, still_window
from tests.web.test_two_browsers_live import SHOTS, serve_with_runner, session

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

#: A desktop, a short window (a browser maximized on a 1366x768 laptop), the column layout's
#: smallest window by width (a tablet in portrait, where the room bar has two rows) and its
#: smallest by height: (width, height).
SIZES = [(1440, 900), (1366, 650), (768, 800), (1024, 640)]
SHORT = {(768, 800), (1024, 640)}  # under the card the band is short here: less than 100 pixels
FLOOR = 180  # columnLayout.ts: BAND_FLOOR
LEAST = 160  # columnLayout.ts: DOCK_FLOOR, the composer's place
#: The floor the page gave the band, in pixels, and the composer's own margin above it (Room.vue:
#: what the band and the composer's place share runs from the band's top to the composer's foot,
#: less that margin, which is neither's).
GIVEN = "() => parseFloat(getComputedStyle(document.querySelector('.room')).getPropertyValue('--band-floor'))"
ABOVE = "() => parseFloat(getComputedStyle(document.querySelector('.room .dock')).marginTop)"
#: A tablet in portrait: one column is shown at a time there, in the column layout.
TABLET = (768, 800)
THE_FLOOR = (
    "() => getComputedStyle(document.querySelector('.room')).getPropertyValue('--band-floor')"
)
THE_COLUMN = "() => Math.abs(document.querySelector('.room').getBoundingClientRect().bottom - innerHeight) <= 1"


def back_from_a_ledger_tab(page) -> None:
    """ADFIX-1, at ``TABLET``: the Ledger takes the panel and hides the composer's place; the window
    changes there, so the floor is measured with no place shown and there is none. Back on the
    Stream the place is shown again and reports its size: the band has the floor of this window
    again, the editor its least height, and the window does not scroll."""
    width, height = TABLET
    switch = page.locator(".segmented.switch button")
    switch.nth(1).click()  # the Ledger takes the panel: no composer's place is shown
    expect(page.locator(".dock")).to_be_hidden()
    page.set_viewport_size({"width": width, "height": height + 20})  # the window changes there
    page.set_viewport_size({"width": width, "height": height})
    page.wait_for_function(THE_COLUMN)
    page.wait_for_function(f"() => ({THE_FLOOR})() === ''")  # measured with no place: no floor
    switch.nth(0).click()  # back on the Stream
    expect(page.locator(".dock")).to_be_visible()
    page.wait_for_function(f"() => ({THE_FLOOR})() !== ''")
    page.wait_for_timeout(200)
    floor, boxes, above = (page.evaluate(GIVEN), page.evaluate(BANDS), page.evaluate(ABOVE))
    shared = boxes[".dock"]["bottom"] - above - boxes[".band"]["top"]
    assert floor == max(0, min(FLOOR, shared - LEAST)), (floor, shared, boxes)
    assert boxes[".band"]["height"] >= floor - 1, boxes
    assert boxes[".dock"]["height"] >= LEAST - 1, boxes
    still_window(page)
    shot(page, "gap-room-editor-back-from-ledger", width, height)


def test_an_editor_with_a_duty_leaves_the_band_its_floor(tmp_path):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    host, holder = person(), person()
    team = new_team(host)
    join(host, team, holder)
    server, base = serve_with_runner(
        scripted_cli(tmp_path, JOIN, JOIN_VERDICT), tmp_path / "serve.log"
    )
    runner = runner_of(server)
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {host.token}"})
        served = f"/ad/v1/w/{team}/debates"
        made = api.post(served, json={"topic": TOPIC, "seats": ROSTER, "config": {"rounds": 3, "web_search": False}})  # fmt: skip
        assert made.status_code == 201, made.text
        debate = made.json()["id"]
        lin = next(seat["id"] for seat in made.json()["seats"] if seat["kind"] == "human")
        assert api.put(f"{served}/{debate}/seats/{lin}/assignee", json={"user_id": holder.user_id}).status_code == 200  # fmt: skip
        assert api.post(f"{served}/{debate}/start").status_code == 200
        assert played(api, team, debate, holder, turns=1) is False  # the blind opening: no duty yet
        offered_to(api, team, debate, lin, 2)  # Ana's rebuttal is in: the seat owes Q1 its answer
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_context(
                viewport={"width": 1440, "height": 900}, storage_state=session(browser, base, holder.email)
            ).new_page()  # fmt: skip
            page.goto(f"{base}/w/{team}/debates/{debate}/room")
            connected(page)
            flow.catch_up(page)  # opened with history behind it: the card is over the stream
            flow.turn_form(page)  # the editor with its duties
            expect(page.locator("#duty-question-Q1")).to_be_visible()
            for width, height in SIZES:
                page.set_viewport_size({"width": width, "height": height})
                # The column is as high as the viewport again, and the band has the floor that goes with it.
                page.wait_for_function(
                    "() => Math.abs(document.querySelector('.room').getBoundingClientRect().bottom - innerHeight) <= 1"
                )
                page.wait_for_timeout(200)
                expect(page.get_by_test_id("catchup-card")).to_be_visible()  # it stayed
                floor, boxes, above = (
                    page.evaluate(GIVEN),
                    page.evaluate(BANDS),
                    page.evaluate(ABOVE),
                )
                shared = (  # what the band and the editor share
                    boxes[".dock"]["bottom"] - above - boxes[".band"]["top"]
                )
                assert floor == max(0, min(FLOOR, shared - LEAST)), (
                    width,
                    height,
                    floor,
                    shared,
                    boxes,
                )
                assert boxes[".band"]["height"] >= floor - 1, (width, height, floor, boxes)
                if (
                    floor < FLOOR
                ):  # the band gave way, and no further than the editor's least height
                    assert boxes[".dock"]["height"] >= LEAST - 1, (width, height, floor, boxes)
                if (width, height) in SHORT:  # the card above and the editor under leave it little
                    assert 0 < floor < 100 and boxes[".band"]["height"] < 100, (width, height, floor, boxes)  # fmt: skip
                for word in (WORDS["room.pass"], WORDS["room.submit"]):
                    expect(page.locator(".editor").get_by_role("button", name=word, exact=True)).to_be_in_viewport(ratio=1.0)  # fmt: skip
                still_window(page)
                shot(page, "gap-room-editor", width, height)
                if (width, height) == TABLET:
                    back_from_a_ledger_tab(page)

            # The card goes: the band has its whole floor, the editor what is left.
            width, height = SIZES[-1]
            page.get_by_test_id("catchup-dismiss").click()
            page.wait_for_function(f"() => ({GIVEN})() === {FLOOR}")
            page.wait_for_timeout(200)
            boxes = page.evaluate(BANDS)
            assert boxes[".band"]["height"] >= FLOOR - 1, boxes
            still_window(page)
            shot(page, "gap-room-editor-no-card", width, height)
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)
