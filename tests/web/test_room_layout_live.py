"""The room's layout on a desktop (issue I-046, finding NEW-391) in a real browser (gate tier 2).

From 1024px wide and 640px high, or from 768px wide and 800px high, the room is a column as high
as the viewport under the app bar: the room bar, the turn strip and the composer stay where they
are, and the band between them is the one that scrolls, split into the stream and the ledger. A
running debate of twelve speeches is opened by its host as a late joiner at 1440x900 and at
1280x800: at the live end the bar's Pause and Stop, the turn strip, the ledger's tab row and the
composer's Send are in the viewport, the band is scrolled to its end and the window does not
scroll. There the follow rule holds in the band (scrolled up by the reader it waits behind "Jump to
live"), and Pause and Resume work from the bar. The Tab key reaches the band: the arrow and page
keys scroll it there and not the window, and every control the key reaches inside the band is ringed
and stands clear of the edges of the box that scrolls it. At 768px the room shows one column at a
time, with the ledger a switch away and its tab row at the top of the band. A pixel under either
edge of the query, and at 390x844, the page scrolls as before and does not scroll sideways. Two
states of the room are captured in the four looks and the three sizes as ``gap-room-*.png``.

The debate is played by the scripted CLI of ``tests/runner/scripted.py``: four agent seats and a
judge over four rounds give twelve speeches in three rounds, and the thirteenth waits at a gate for
at most ``HOLD`` seconds (under the 180 of a local agent's turn), so the room stays live at twelve
speeches while it is looked at.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.runner.scripted import say, scripted_cli
from tests.service.support import new_team, person
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_two_browsers_live import SHOTS, WIDE, serve_with_runner, session

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

DESK = {1440: 900, 1280: 800}  # the stream and the ledger side by side
WALK = (1440, 900)  # where the Tab key is walked
# The narrowest column and the shortest one (its floor, 800px: there the switch and a room bar of
# two rows stand in the column too), one column of the band at a time: (width, height, the ledger a
# switch away).
EDGE = [(768, 1024, True), (768, 800, False)]
PHONE = {390: 844}
SIZES = {**DESK, **PHONE}
HOLD = 170.0  # seconds the thirteenth speech waits at the gate
GATE_KEY = "D:closing"  # the thirteenth speech: round 4 opens with seat D (ruling A5)

CLAIM = {
    "A": "CI time halves when the suite is split by layer.",
    "B": "Only the full run catches failures that cross layers.",
    "C": "The unit layer is stable enough to run on every commit.",
    "D": "Flaky tests cost more than a slow suite.",
}  # fmt: skip
ASKS = {"A": "D", "B": "C", "C": "A", "D": "B"}  # round 2: a question put to a named claim
FIRST = {"A": "B", "B": "A", "C": "D", "D": "C"}  # the claim each seat rebuts in round 2
SECOND = {"A": "D", "B": "C", "C": "B", "D": "A"}  # and in round 3


def _prose(seat: str, lead: str, *rest: str) -> str:
    return " ".join([lead, *rest, f"Seat {seat} holds this until the evidence says otherwise."])


#: The twelve speeches. Every footer carries what its stage asks for (``protocol/stages.py``): a
#: claim in the blind opening, a question put to a named claim in the cross-examination, a reply in
#: the rebuttal, and what would change the seat's mind in the closing.
SCRIPTED = {
    **{
        f"{seat}:opening": say(
            _prose(seat, CLAIM[seat], "It follows from what the team measured last quarter."),
            claims=[{"text": CLAIM[seat], "sources": []}],
        )
        for seat in CLAIM
    },
    **{
        f"{seat}:cross_exam": say(
            _prose(seat, f"{FIRST[seat]}1 goes further than its evidence.", "A failure that crosses layers is rare."),
            replies=[{"claim": f"{FIRST[seat]}1", "move": "rebut", "text": "No failure that crossed layers was shown."}],
            open_questions=[{"text": "Which failure crossed layers in the last month?", "to": ASKS[seat], "claim": f"{ASKS[seat]}1"}],
        )
        for seat in CLAIM
    },
    **{
        f"{seat}:rebuttal": say(
            _prose(seat, f"{SECOND[seat]}1 has the same gap.", "The nightly run stays until a split run catches a regression."),
            replies=[{"claim": f"{SECOND[seat]}1", "move": "rebut", "text": "No split run has been shown to catch one."}],
        )
        for seat in CLAIM
    },
    **{
        f"{seat}:closing": say(
            _prose(seat, "Split by layer, and keep the full run nightly."),
            would_change_my_mind="A split run that catches every regression the full run catches.",
        )
        for seat in CLAIM
    },
}  # fmt: skip
VERDICT = (
    "1. Agreed: fast feedback matters.\n2. Contested: whether a split run hides failures.\n"
    "3. Conceded: none.\n4. Unanswered attacks: none.\n5. Blind spots: the flaky-test rate.\n"
    "6. Recommendation: split by layer and keep the nightly run.\n\n"
    '```json\n{"recommendation": "Split by layer and keep the nightly run.", "confidence": 0.5,'
    ' "decisive_claims": ["A1", "B1"], "blind_spots": [{"text": "The flaky-test rate was never'
    ' measured."}]}\n```'
)


def running_debate(api: httpx.Client, team: str) -> str:
    """Starts the debate of four agent seats and a judge over four rounds, and returns its id once
    twelve speeches are stored and the next turn is open: that speech waits at the gate."""
    body = {
        "topic": "Should the team split its test suite?",
        "seats": [
            {"name": name, "stance": stance, "kind": "claude_code"}
            for name, stance in (("Ada", "support"), ("Bo", "oppose"), ("Cy", "support"), ("Dee", "oppose"))
        ] + [{"name": "Judge", "stance": "judge", "kind": "claude_code"}],
        "config": {"rounds": 4, "web_search": False},
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body)
    assert made.status_code == 201, made.text
    debate = made.json()["id"]
    assert api.post(f"/ad/v1/w/{team}/debates/{debate}/start").status_code == 200
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        stored = api.get(  # one page holds the whole debate (a speech stores several events)
            f"/ad/v1/w/{team}/debates/{debate}/events", params={"after_seq": 0, "limit": 200}
        )
        assert stored.status_code == 200, stored.text
        items = stored.json()["items"]
        speeches = [event for event in items if event["type"] == "speech.accepted"]
        assert len(speeches) <= 12, f"the gate did not hold the thirteenth speech: {len(speeches)}"
        waiting = [
            event for event in items if event["type"] == "turn.claimed" and event["round"] == 4
        ]
        if len(speeches) == 12 and waiting:
            return debate
        time.sleep(2)  # events.list answers a credential 60 times a minute
    kinds = [event["type"] for event in items]
    raise AssertionError(f"the debate did not reach twelve speeches: {kinds}")


#: What scrolls: the band (the room's content in the column layout) and the page.
SCROLL = """() => {
  const band = document.querySelector('.band');
  return {
    band: { top: band.scrollTop, view: band.clientHeight, extent: band.scrollHeight },
    page: { top: scrollY, view: innerHeight, extent: document.documentElement.scrollHeight },
  };
}"""
#: Whether the band is now scrolled below (``BAND_BELOW``) or above (``BAND_ABOVE``) a place, and
#: whether its scroll has come to rest: the browser scrolls in its own time.
BAND_BELOW = "(from) => document.querySelector('.band').scrollTop < from"
BAND_ABOVE = "(from) => document.querySelector('.band').scrollTop > from"
#: The page and arrow keys on the focused band: each moves the band its own way.
KEYS = ("PageUp", "PageDown", "ArrowUp", "ArrowDown")
#: Whether the band's scroll has come to rest: the same place for eight frames (a browser's own
#: scroll moves every frame while it lasts).
REST = """() => new Promise((done) => {
  const band = document.querySelector('.band');
  let still = 0, last = band.scrollTop;
  const tick = () => {
    still = band.scrollTop === last ? still + 1 : 0;
    last = band.scrollTop;
    if (still >= 8) done(true); else requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})"""
#: The boxes of the room's bands, as the page lays them out (for a failure's message).
BANDS = """() => Object.fromEntries(['.room', '.room > .bar', '.sticky-strip', '.band', '.ledger-col', '.panel-tabs', '.dock', '.composer'].map((selector) => {
  const el = document.querySelector(selector);
  if (!el || !el.getClientRects().length) return [selector, null];
  const r = el.getBoundingClientRect();
  return [selector, { top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height) }];
}))"""
#: The focused control: whether it is the band itself or inside it, and in whose scroll area; its
#: focus ring; how far it stands from the edges of the box that scrolls it; and the window's place.
FOCUSED = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const band = document.querySelector('.band');
  const panel = el.closest('.panel-scroll');
  const box = panel ?? (band && band.contains(el) ? band : null);
  const r = el.getBoundingClientRect();
  const b = box ? box.getBoundingClientRect() : null;
  const ring = (e) => {
    const s = getComputedStyle(e);
    return (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none';
  };
  return {
    theBand: el === band,
    inBand: Boolean(band && band.contains(el)),
    label: (el.getAttribute('aria-label') || el.textContent || el.tagName).trim().slice(0, 40),
    ring: ring(el) || (el.parentElement && ring(el.parentElement)),
    above: b ? r.top - b.top : null,
    below: b ? b.bottom - r.bottom : null,
    pageTop: scrollY,
  };
}"""
#: The speech a reader who scrolled up is reading (the first speech card from the top edge of the
#: band) and where it stands on the screen; and where the card of that id stands now.
READING = """() => {
  const top = document.querySelector('.band').getBoundingClientRect().top;
  const card = [...document.querySelectorAll('.band article.speech')].find((el) => el.getBoundingClientRect().bottom > top);
  return card ? { seq: card.id, top: Math.round(card.getBoundingClientRect().top * 10) / 10 } : null;
}"""
WHERE = "(id) => { const el = document.getElementById(id); return el ? Math.round(el.getBoundingClientRect().top * 10) / 10 : null; }"
#: Whether the focused control stands ``margin`` clear of the edges of the box that scrolls it.
CLEAR = (
    f"(margin) => {{ const where = ({FOCUSED})();"
    " return !where || !where.inBand || where.theBand || (where.above >= margin && where.below >= margin); }"
)


#: The bar's own Pause, or Resume once paused, in any language (the other buttons: Stop, small Copy).
PAUSE = ".bar-controls .btn:not(.btn-danger):not(.btn-small)"


def connected(page) -> None:
    """The room's stream is open, whatever language the page is in: the connection chip carries
    its state in ``data-connection`` and says it in words besides."""
    page.wait_for_function(
        "() => document.querySelector('[data-testid=\"connection\"]')?.dataset.connection === 'connected'"
    )


def rest(page) -> None:
    """The band's scroll has come to rest."""
    page.wait_for_function(REST)


def laid_out_since(page) -> None:
    """The page has laid itself out once since now (the room's clock changes every second): what the
    browser still owed the band's scroll is done by then."""
    page.wait_for_function(
        "(before) => document.querySelector('.room > .bar').innerText !== before",
        arg=page.locator(".room > .bar").inner_text(),
        timeout=5000,
    )
    rest(page)


def where_the_reader_is(page) -> dict:
    return {
        "scroll": page.evaluate(SCROLL),
        "bands": page.evaluate(BANDS),
        "reading": page.evaluate(READING),
    }


def still_window(page) -> dict:
    """The window does not scroll: it is at its top and the page is no taller than it."""
    facts = page.evaluate(SCROLL)
    assert (
        facts["page"]["top"] == 0 and facts["page"]["extent"] <= facts["page"]["view"]
    ), f"the window scrolls: {facts} {page.evaluate(BANDS)}"
    return facts


def at_live_end(page, tabs: bool = True) -> dict:
    """The column layout at the live end: the bar's Pause or Resume and its Stop, the turn strip and
    the composer's Send are in the viewport, and the ledger's tab row too where both columns are
    shown (``tabs``); the live block is in the band, the band is scrolled to its end, and the window
    does not scroll. Returns what scrolls."""
    for selector in (PAUSE, ".bar-controls .btn-danger", ".sticky-strip"):
        expect(page.locator(selector)).to_be_in_viewport(ratio=1.0)
    if tabs:
        expect(page.locator(".panel-tabs")).to_be_in_viewport(ratio=1.0)
    expect(page.locator(".composer button[type=submit]")).to_be_in_viewport(ratio=1.0)
    expect(page.locator(".turn-block")).to_be_in_viewport()  # the live end itself
    facts = still_window(page)
    band = facts["band"]
    assert band["extent"] > band["view"] + 1, f"the band does not scroll: {facts}"
    assert band["top"] > 0, f"the band is not scrolled: {facts}"
    assert band["top"] + band["view"] >= band["extent"] - 1, f"the band is not at its end: {facts}"
    return facts


def on_the_phone(page, sideways: bool = True) -> None:
    """Outside the column layout the page scrolls, as before: opened at the live end the window is
    scrolled and the band is no stop for the Tab key; at 390px (``sideways``) nothing scrolls sideways.
    """
    connected(page)
    flow.catch_up(page)
    if sideways:
        assert page.evaluate(WIDE) == []
    assert page.locator(".band").get_attribute("tabindex") is None
    assert page.evaluate(SCROLL)["page"]["top"] > 0  # opened at the live end


def shot(page, name: str, width: int, height: int, look: str = "") -> None:
    """The viewport at this size; ``look`` names the language and theme of the four looks."""
    page.screenshot(path=SHOTS / f"{name}{look}.{width}x{height}.png")


def follows_and_waits(page) -> None:
    """At the live end the band follows. Scrolled up by the reader it stays where the reader left
    it, and so does the window: the catch-up card goes once that scroll has come to rest without
    moving what they look at, and, while the debate goes on, the host's pause puts a line in the
    stream that waits behind "Jump to live". The jump brings the band back to its end, and so does
    what arrives after the resume."""
    before = at_live_end(page)["band"]["top"]
    flow.catch_up(page)  # the late joiner's card, on the first screen over the stream
    box = page.locator(".band").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.wheel(0, -600)  # the reader scrolls up to read
    page.wait_for_function(BAND_BELOW, arg=before - 200)  # a page up, as the wheel scrolls
    rest(page)
    still_window(page)
    reading = page.evaluate(READING)
    assert reading is not None and reading["seq"]
    expect(
        page.get_by_test_id("catchup-card")
    ).to_be_hidden()  # the reader's scroll closed it, at rest
    assert page.evaluate(WHERE, reading["seq"]) == reading["top"], (  # fmt: skip
        f"the card's going moved the speech the reader looks at: {reading} {page.evaluate(BANDS)}"
    )
    laid_out_since(page)
    left = page.evaluate(SCROLL)["band"]["top"]
    blocks = page.locator(".stream > li")

    count = blocks.count()
    page.locator(PAUSE).click()  # the host pauses from the bar, which stayed where it was
    expect(page.locator(".status").get_by_text("Paused")).to_be_visible()
    grown(page, count)  # the pause put its line in the stream
    expect(page.locator(".jump")).to_be_visible()  # where it waits
    assert abs(page.evaluate(SCROLL)["band"]["top"] - left) <= 1, (  # fmt: skip
        f"the pause moved the reader from {left}: {where_the_reader_is(page)}"
    )

    page.locator(".jump").click()
    at_live_end(page)
    count = blocks.count()
    page.locator(PAUSE).click()  # and resumes from there
    expect(page.locator(".status").get_by_text("Live")).to_be_visible()
    grown(page, count)
    at_live_end(page)  # the band followed the line to the live end


def grown(page, count: int) -> None:
    """The stream has more blocks than ``count``."""
    page.wait_for_function("(n) => document.querySelectorAll('.stream > li').length > n", arg=count)


def from_the_keyboard(page) -> None:
    """Tab from the top of the page. The band is a stop: from it the page keys scroll the band and
    not the window, and the reader's scroll closes the catch-up card when it comes to rest. Every control the key reaches inside the band is brought into view by the
    band's scroll, has its focus ring and stands clear of the edges of the box that scrolls it (the
    band, or the ledger panel's own area), and the window does not move."""
    band_stops, reached, tops = False, [], []
    for _ in range(300):
        page.keyboard.press("Tab")
        where = page.evaluate(FOCUSED)
        assert where is not None, "Tab left the page"
        if not band_stops:
            if not where["theBand"]:
                continue  # the app bar, the room bar and the turn strip come first
            band_stops = True
            laid_out_since(page)  # the key is the reader's now, not the frame the focus came in
            for key in KEYS:
                moved = BAND_BELOW if key.endswith("Up") else BAND_ABOVE
                before = page.evaluate(SCROLL)["band"]["top"]
                page.keyboard.press(key)  # scrolls the band, where the key is, in its own time
                try:
                    page.wait_for_function(moved, arg=before, timeout=3000)
                except playwright.TimeoutError:
                    raise AssertionError(
                        f"{key} from the band did not scroll it: {page.evaluate(FOCUSED)}"
                        f" {page.evaluate(SCROLL)} {page.evaluate(BANDS)}"
                    ) from None
                rest(page)
                still_window(page)  # and not the window
            # The reader's scroll closed the catch-up card once it came to rest, and what they look at stayed.
            expect(page.get_by_test_id("catchup-card")).to_be_hidden()
            rest(page)
            continue
        if not where["inBand"]:
            break  # the key left the band for the composer: everything in the band was reached
        try:
            page.wait_for_function(CLEAR, arg=3.5, timeout=2000)
        except playwright.TimeoutError:
            raise AssertionError(
                f"a control under an edge of what scrolls it: {page.evaluate(FOCUSED)}"
            ) from None
        where = page.evaluate(FOCUSED)
        assert where["ring"], f"no visible focus on {where}"
        assert where["pageTop"] == 0, where
        reached.append(where["label"])
        tops.append(page.evaluate(SCROLL)["band"]["top"])
        if len(reached) == 8:
            shot(page, "gap-room-focus", *WALK)  # a control deep in the band, ringed
    assert band_stops, "Tab never reaches the band"
    assert len(reached) >= 12, reached  # the twelve speeches each have their permalink
    assert min(tops) < max(tops), "the band's controls were reached without scrolling the band"


def at_the_edge(page, base: str, room: str) -> None:
    """At 768px, where one column of the band is shown at a time: the same room on the stream, at
    the live end, and the ledger a switch away with its tab row at the top of the band. At the
    shortest window of the query (800px) the bands above and under the band still leave it a scroll.
    A pixel under either edge of the query, the page scrolls again."""
    for width, height, ledger in EDGE:
        page.set_viewport_size({"width": width, "height": height})
        page.goto(base + room)
        connected(page)
        at_live_end(page, tabs=False)
        shot(page, "gap-room-edge", width, height)
        if ledger:
            flow.ledger("evidence")(page)  # the switch, then the tab
            expect(page.locator(".panel-tabs")).to_be_in_viewport(ratio=1.0)
            still_window(page)
            shot(page, "gap-room-edge-ledger", width, height)
    for width, height in ((767, 1024), (768, 799)):  # a pixel under either edge of the query
        page.set_viewport_size({"width": width, "height": height})
        page.goto(base + room)
        on_the_phone(page, sideways=False)


def looks(browser, base: str, room: str, email: str) -> None:
    """The room as it opens at the live end, and its ledger on the Evidence tab: English and
    Chinese, light and dark, at the three sizes."""
    for lang, locale in (("en", "en-US"), ("zh", "zh-CN")):
        for theme in ("light", "dark"):
            # One sign-in for the three sizes of a look: agents_memory keeps ten sessions per account.
            context = browser.new_context(
                locale=locale, color_scheme=theme, storage_state=session(browser, base, email),
                viewport={"width": 1440, "height": 900},
            )  # fmt: skip
            page = context.new_page()
            for width, height in SIZES.items():
                page.set_viewport_size({"width": width, "height": height})
                page.goto(base + room)
                connected(page)
                page.wait_for_timeout(300)  # the page's own reads land before the picture
                assert page.evaluate("document.documentElement.lang") == (
                    "zh-Hans" if lang == "zh" else "en"
                )
                assert page.evaluate("document.documentElement.classList.contains('dark')") is (
                    theme == "dark"
                )
                if width in DESK:
                    at_live_end(page)
                else:
                    on_the_phone(page)
                look = f".{lang}.{theme}"
                shot(page, "gap-room-live", width, height, look)
                page.get_by_test_id("catchup-dismiss").click()
                flow.ledger("evidence")(page)
                if (
                    page.locator(".segmented.switch button").nth(1).is_visible()
                ):  # one column at a time
                    page.locator(".panel-tabs").scroll_into_view_if_needed()
                shot(page, "gap-room-ledger", width, height, look)
            context.close()


def test_room_layout_on_a_desktop(tmp_path):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    team = new_team(a)
    gate = tmp_path / "go"  # the thirteenth speech starts when this file exists
    cli = scripted_cli(
        tmp_path, SCRIPTED, VERDICT, seconds=0.3, gate=gate, gate_key=GATE_KEY, gate_wait=HOLD
    )
    server, base = serve_with_runner(cli, tmp_path / "serve.log")
    children = subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True, text=True)
    runner = int(children.stdout.split()[0])  # the runner `--with-runner` started
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        room = f"/w/{team}/debates/{running_debate(api, team)}/room"
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            host = flow.opened(browser, base, a.email)
            for width, height in DESK.items():
                host.set_viewport_size({"width": width, "height": height})
                host.goto(base + room)
                connected(host)
                follows_and_waits(host)
            host.set_viewport_size({"width": WALK[0], "height": WALK[1]})
            host.goto(base + room)  # from the top, with nothing focused
            connected(host)
            from_the_keyboard(host)
            at_the_edge(host, base, room)
            host.close()
            looks(browser, base, room, a.email)
            browser.close()
        gate.touch()  # the debate may end: the runner is stopped with the server
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)
