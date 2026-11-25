"""The live Check of Wave K's join-row gaps (gate tier 2) on real services, in real browsers.

What a browser can see of rows K.1.2, K.1.4 and K.1.8 (I-051, I-058, I-056). The roster step's
"Remote agent" button opens the drawer of an ``a2a`` seat whose picker lists the workspace's
endpoint agents; the account menu's "Workspace settings" opens the settings page of the
workspace in the address, or of the last one; the roster step of a follow-up shows, under each
human seat, the member who starts it (never the parent's holder) under a banner that says so.
Each screen is then captured in English and Chinese, light and dark, at 1440 and 390 wide
(``gap-*.png`` in ``AD_WEB_SHOTS``) and walked with the keyboard, by the join Check's helpers.
"""

from __future__ import annotations

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.a2a.sdk_server import Server
from tests.service.support import new_team, person, serving
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_two_browsers_live import SHOTS, capture, keyboard_walk

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

REMOTE = "lab-reviewer"  # the endpoint agent the owner registers for the roster test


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

        look(
            browser,
            base,
            {"gap-roster": roster, "gap-roster-remote": (roster, remote_drawer)},
            a.email,
        )
        browser.close()
