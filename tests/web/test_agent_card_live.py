"""The live Check of row K.2 (I-041), on real services in a real browser (gate tier 2).

An endpoint agent registered against the stub changes its card, and a check is refused with both
cards typed. "Accept changed card" opens a dialog that lists the pinned card and the changed one,
field by field; Cancel leaves the agent unverified on the card it was pinned with. The two states
are captured in English and Chinese, light and dark, at 1440 and 390 wide (``gap-*.png`` in
``AD_WEB_SHOTS``) and walked with the keyboard, by the join Check's helpers. The other join-row
gaps are ``test_gap_pages_live.py`` and, for what agents_memory sends, ``test_gap_fields_live.py``.
"""

from __future__ import annotations

import json
import uuid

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


def look(browser, base: str, pages: dict, email: str) -> None:
    """The eight looks of every state, then the keyboard walk of each (the join Check's ``look``)."""
    capture(browser, base, pages, email)
    keyboard_walk(browser, base, pages, email)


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
