"""The Wave 6 check (plan row 6.5) on ``agents-debate serve --with-runner`` (gate tier 2).

The server starts the way an operator starts it on one machine, in its own process, with the fake
debater CLI of ``tests/runner/support.py`` first on PATH, so its runner plays the debate. Two
browsers signed in as two members of one team open one room: a message typed in each appears in
both in the server's order; the member reloads, gets the same stream back and follows on from the
last event to the host's stop. Then every page is captured in English and Chinese, light and dark,
at 1440 and 390 wide (PNG files outside the repository, in ``AD_WEB_SHOTS`` or /tmp/ad-web-shots),
each with its one h1, the chosen language and theme, and no sideways scroll; a keyboard walk
reaches every control of every page with a visible focus ring; and the contrast script passes.
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.runner.support import fake_cli
from tests.service.support import join, new_team, person
from tests.test_web_tokens import SCRIPT
from tests.tier2 import requires_tier2
from tests.web.test_room_live import messages
from tests.web.test_shell_live import sign_in

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

SHOTS = Path(os.getenv("AD_WEB_SHOTS", "/tmp/ad-web-shots"))
WIDTHS = {1440: 900, 390: 844}
#: What the Tab key can reach; a hidden or inert one is left out in the page itself.
FOCUSABLE = (
    'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]),'
    ' select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
)
MARK = """sel => {
  const all = [...document.querySelectorAll(sel)].filter(el => el.tabIndex >= 0
    && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden'
    && !el.closest('[inert], [aria-hidden="true"]'));
  all.forEach((el, i) => { el.dataset.kw = String(i) });
  return all.map(el => (el.getAttribute('aria-label') || el.textContent || el.tagName).trim());
}"""
#: What sticks out past the right edge when the page scrolls sideways (empty when it does not).
WIDE = """() => document.documentElement.scrollWidth <= innerWidth ? [] :
  [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth)
    .slice(-3).map(e => e.tagName.toLowerCase() + '.' + [...e.classList].join('.'))"""
FOCUSED = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const ring = e => { const s = getComputedStyle(e);
    return (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none' };
  // A roving group (Reka tabs) is a stop of its own that hands focus to its current item: once a
  // tab was chosen, that item is marked apart, and reaching it is reaching the group.
  const own = el.dataset.kw ?? null;
  const kw = own ?? el.parentElement?.closest('[data-kw]')?.dataset.kw ?? null;
  const tabs = el.closest('[role="tablist"]');
  const group = tabs && tabs !== el && tabs.dataset.kw !== undefined ? tabs.dataset.kw : null;
  return { own, kw, group, ring: ring(el) || (el.parentElement && ring(el.parentElement)) };
}"""
#: The marked radios of the group the focused radio belongs to. A radio group is one Tab stop too:
#: the arrow keys move inside it, so the walk steps through them there.
GROUP = """() => {
  const el = document.activeElement;
  if (!el || el.type !== 'radio') return [];
  return [...(el.form ?? document).querySelectorAll(`input[type="radio"][name="${el.name}"]`)]
    .filter(e => e.dataset.kw !== undefined).map(e => e.dataset.kw);
}"""


def serve_with_runner(bin_dir: Path, log: Path) -> tuple[subprocess.Popen, str]:
    """``agents-debate serve --with-runner`` on a free loopback port, the fake CLI first on PATH."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    server = subprocess.Popen(
        [sys.executable, "-m", "agents_debate", "serve", "--with-runner", "--port", str(port)],
        env=env, stdout=log.open("ab"), stderr=subprocess.STDOUT,
    )  # fmt: skip
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{base}/health").status_code == 200:
                return server, base
        except httpx.TransportError:
            time.sleep(0.3)
    server.kill()
    raise AssertionError(f"serve --with-runner did not answer: {log.read_text()[-2000:]}")


def debate(api: httpx.Client, team: str, holder: str, start: bool = True) -> str:
    """A Claude seat, a human seat for ``holder`` (the runner waits on its turn) and a judge."""
    body = {
        "topic": "Should every page work at phone width?",
        "seats": [{"name": "Ana", "stance": "support", "kind": "claude_code"},
                  {"name": "Lin", "stance": "oppose", "kind": "human"},
                  {"name": "Judge", "stance": "judge", "kind": "claude_code"}],
        "config": {"rounds": 3, "web_search": False},
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body)
    assert made.status_code == 201, made.text
    found = made.json()
    lin = found["seats"][1]["id"]
    given = api.put(f"/ad/v1/w/{team}/debates/{found['id']}/seats/{lin}/assignee",
                    json={"user_id": holder})  # fmt: skip
    assert given.status_code == 200, given.text
    if start:
        assert api.post(f"/ad/v1/w/{team}/debates/{found['id']}/start").status_code == 200
    return found["id"]


def shared_room(browser, room: str, a, b) -> None:
    """Two members in one room: one order, a reload that follows on, the host's stop."""
    host = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    host.goto(room)
    sign_in(host, None, a.email)
    member = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    member.goto(room)
    sign_in(member, None, b.email)
    for page in (host, member):
        expect(page).to_have_url(room)
        expect(page.get_by_test_id("connection")).to_have_text("Connected")
    host.get_by_placeholder("Type a message to the room").fill("first note")
    host.get_by_placeholder("Type a message to the room").press("Control+Enter")
    expect(host.locator(".message").filter(has_text="first note")).to_be_visible()
    member.get_by_placeholder("Type a message to the room").fill("second note")
    member.get_by_role("button", name="Send").click()
    for page in (host, member):
        expect(page.locator(".message").filter(has_text="second note")).to_be_visible()
        assert messages(page) == ["first note", "second note"]
    expect(host.locator("article").filter(has_text="A fake view")).to_have_count(1, timeout=60000)
    expect(member.get_by_text("Waiting for Lin")).to_be_visible(timeout=30000)

    spoken = member.locator("article").count()
    member.reload()  # the stored events, then the stream from the last one
    expect(member.get_by_test_id("connection")).to_have_text("Connected")
    assert messages(member) == ["first note", "second note"]
    expect(member.locator("article")).to_have_count(spoken)
    host.get_by_role("button", name="Stop").click()
    host.get_by_role("dialog").get_by_role("button", name="Stop").click()
    for page in (host, member):  # the stop arrives live in the reloaded room too
        expect(page.get_by_role("link", name="Read the report").first).to_be_visible(timeout=30000)
    assert messages(member) == ["first note", "second note"]


def session(browser, base: str, email: str | None):
    """A fresh signed-in session (None: signed out): each has its own events.list budget (B14)."""
    if email is None:
        return None
    context = browser.new_context()
    page = context.new_page()
    sign_in(page, base, email)
    expect(page).not_to_have_url(f"{base}/signin")
    storage = context.storage_state()
    context.close()
    return storage


#: For the picture only. A full-page capture paints what a viewport has shown: speech cards the
#: browser skips off-screen (``content-visibility: auto``) come out blank, and a sticky composer or
#: the sticky turn strip is painted where it stuck, over the rows beneath it, so those parts were
#: verified by no file. Render every card whatever the viewport, and lay the bars in the flow of the
#: page: a phone's fixed bottom tab bar comes after ``main``, so with no position of its own it is
#: painted at the end of the page, in the picture and over no row (``BOTTOM_BAR`` reads that). It is
#: not hidden: a picture without the phone's navigation showed no file either. Nothing here
#: scrolls: the room dismisses its catch-up card on a reader's scroll (design 34 section 9.3), and
#: the picture must show the page as it opened. The app's Content-Security-Policy admits no inline
#: style and the capture does not loosen it: the rules go into a stylesheet the app itself serves.
#: The checks before it read the page as a reader gets it. Where the room is a column as high as the
#: viewport (row K.6: from 1024px wide and 640px high, or from 768px wide and 800px high) its
#: full-page capture is that viewport: the band keeps its own scroll, and what it holds beyond the
#: picture is in no file. What a reader reaches in it is the live Check ``test_room_layout_live.py``.
PAINTED = """async () => {
  const rules = [
    '.stream > li { content-visibility: visible !important }',
    'nav.bottom, .sticky-strip, .dock, .jump, .turn-footer, .bar { position: static !important }',
  ];
  const given = [...document.styleSheets].find((sheet) => {
    try {
      rules.forEach((rule) => sheet.insertRule(rule, sheet.cssRules.length));
      return true;
    } catch (refused) {
      return false; // a sheet another origin serves, or a rule it would not hold: the next sheet
    }
  });
  if (!given) throw new Error('no stylesheet of this origin takes the capture rules');
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
}"""
#: Where the capture put a phone's bottom tab bar (design 30 section 6.3): shown, out of its fixed
#: band and after the page's ``main``, so the picture has it at the end of the page over no row.
BOTTOM_BAR = """() => {
  const bar = document.querySelector('nav.bottom');
  if (!bar) return null;
  const box = bar.getBoundingClientRect(), flow = document.getElementById('content').getBoundingClientRect();
  const style = getComputedStyle(bar);
  return { shown: style.display !== 'none', inFlow: style.position === 'static', afterMain: box.top >= flow.bottom - 1 };
}"""


def capture(browser, base: str, pages: dict, email: str | None) -> None:
    """Every page in the eight looks. A value is a path, or ``(path, prepare)``: ``prepare(page)``
    drives the open page into a state (a tab, a dialog) before it is checked and captured."""
    for lang, locale in (("en", "en-US"), ("zh", "zh-CN")):
        for theme in ("light", "dark"):
            for width, height in WIDTHS.items():
                storage = session(browser, base, email)
                context = browser.new_context(
                    locale=locale, color_scheme=theme, storage_state=storage,
                    viewport={"width": width, "height": height},
                )  # fmt: skip
                page = context.new_page()
                for name, where in pages.items():
                    path, prepare = (where, None) if isinstance(where, str) else where
                    print("capture", name, lang, theme, width)  # pytest shows it on a failure
                    page.goto(base + path)
                    if prepare:
                        prepare(page)
                    expect(page.locator("h1")).to_have_count(1)
                    expect(page.locator("h1")).to_be_visible()
                    expect(page.locator("[aria-busy=true]")).to_have_count(0)
                    page.wait_for_timeout(300)  # the page's own reads land before the picture
                    assert page.evaluate("document.documentElement.lang") == (
                        "zh-Hans" if lang == "zh" else "en"
                    )
                    dark = page.evaluate("document.documentElement.classList.contains('dark')")
                    assert dark is (theme == "dark"), name
                    wide = page.evaluate(WIDE)
                    assert not wide, f"{name} scrolls sideways at {width} ({lang}, {theme}): {wide}"
                    page.evaluate(PAINTED)
                    # A phone's navigation is in the picture; a room and a bare page draw none.
                    bar = page.evaluate(BOTTOM_BAR) if width == 390 else None
                    assert bar is None or all(bar.values()), f"{name}: bottom tab bar {bar}"
                    page.screenshot(
                        path=SHOTS / f"{name}.{lang}.{theme}.{width}.png", full_page=True
                    )
                context.close()


def keyboard_walk(browser, base: str, pages: dict, email: str | None) -> None:
    """Tab from the top: every visible control is reached once and shows the focus ring.

    With a dialog open only its controls count: the page under it is hidden from keyboard and
    reader alike, as ``MARK`` reads it. ``pages`` takes what ``capture`` takes.

    A stop on what ``MARK`` did not list is passed over: a scroller the browser makes focusable
    when it holds no control, as the People list of a room in its column layout (row K.6), which
    lies inside the band, a control itself. The walk has wrapped round when a marked control
    itself is met again, not when something inside a control already reached takes the focus."""
    storage = session(browser, base, email)
    context = browser.new_context(storage_state=storage, viewport={"width": 1440, "height": 900})
    page = context.new_page()
    for name, where in pages.items():
        path, prepare = (where, None) if isinstance(where, str) else where
        page.goto(base + path)
        if prepare:
            prepare(page)
        expect(page.locator("h1")).to_be_visible()
        page.wait_for_timeout(300)  # late controls (a stream, a list) are in before the count
        controls = page.evaluate(MARK, FOCUSABLE)
        reached, unringed, order = set(), [], []

        def land(focused) -> None:  # one stop, with its roving group, reached and ringed
            for kw in (focused["kw"], focused["group"]):
                if kw is not None and kw not in reached:
                    reached.add(kw)
                    if not focused["ring"]:
                        unringed.append(controls[int(kw)])

        for _ in range(len(controls) + 5):
            page.keyboard.press("Tab")
            focused = page.evaluate(FOCUSED)
            order.append(focused and focused["kw"] and controls[int(focused["kw"])])
            if focused is None or focused["kw"] is None:
                continue
            if focused["own"] is not None and focused["own"] in reached:
                break  # wrapped round
            land(focused)
            group = page.evaluate(GROUP)
            for _ in range(len(group) - 1):  # the rest of a radio group: the arrow keys
                page.keyboard.press("ArrowRight")
                focused = page.evaluate(FOCUSED)
                assert (
                    focused and focused["kw"] in group
                ), f"{name}: arrow key left {group}: {focused}"
                land(focused)
        missed = [controls[i] for i in range(len(controls)) if str(i) not in reached]
        assert not missed, f"{name}: Tab never reaches {missed}; it went {order}"
        assert not unringed, f"{name}: no visible focus on {unringed}"
    context.close()


def test_two_browsers_every_page_and_the_keyboard(tmp_path):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b, c = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    join(a, team, c)  # holds the human seats; nobody plays them, so the rooms stay live
    server, base = serve_with_runner(fake_cli(tmp_path, seconds=1.0), tmp_path / "serve.log")
    children = subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True, text=True)
    runner = int(children.stdout.split()[0])  # the runner `--with-runner` started
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        shared = debate(api, team, c.user_id)
        live = debate(api, team, c.user_id)
        draft = debate(api, team, c.user_id, start=False)
        made = api.post(f"/ad/v1/w/{team}/agents", json={"name": "lab-runner"})
        assert made.status_code == 201, made.text
        agent = made.json()["id"]
        d = f"/w/{team}/debates"
        signed_in = {
            "workspaces": "/w", "debates": f"/w/{team}", "archive": f"/w/{team}/archive",
            "new": f"{d}/new", **{f"setup-{s}": f"{d}/{draft}/setup/{s}"
                                   for s in ("topic", "roster", "protocol", "review")},
            "room": f"{d}/{live}/room", "report": f"{d}/{shared}",
            "transcript": f"{d}/{shared}/transcript", "members": f"/w/{team}/members",
            "agents": f"/w/{team}/agents", "agent": f"/w/{team}/agents/{agent}",
            "workspace-settings": f"/w/{team}/settings", "keys": "/account/keys",
            "feishu": f"/w/{team}/integrations/feishu",
            "account-settings": "/account/settings",
        }  # fmt: skip
        signed_out = {
            "signin": "/signin", "reset": "/reset-password", "mailed-link": "/workbench",
            "invite": f"/invites/{uuid.uuid4()}", "not-found": "/no-such-page",
        }  # fmt: skip
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            shared_room(browser, f"{base}{d}/{shared}/room", a, b)
            capture(browser, base, signed_in, a.email)
            capture(browser, base, signed_out, None)
            keyboard_walk(browser, base, signed_in, a.email)
            keyboard_walk(browser, base, signed_out, None)
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True).returncode == 0
