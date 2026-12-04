"""The Feishu integration page in real browsers on real services (gate tier 2, join row J.9).

An owner comes from the workspace settings, reads NOT READY in a badge that uses no error colour, with
the unticked checks and the expanded steps, binds a sender in the dialog (the accounts are picked from the
members, never typed), sees the row and the fourth check, opens the server-variables drawer, reads the
guide on the app's own origin, and unbinds through the confirm dialog; the API agrees at each step. A
member at 390px, in Chinese and in light, reads the status and the checks and has none of the owner's
controls. Nothing scrolls sideways.
"""

from __future__ import annotations

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.service.support import join, new_team, person, serving
from tests.tier2 import requires_tier2
from tests.web.test_shell_live import sign_in
from tests.web.test_two_browsers_live import WIDE

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def colour(page, selector: str, token: str) -> tuple[str, str]:
    """An element's text colour, and the design token it must not be."""
    return page.evaluate(
        "([s, t]) => [getComputedStyle(document.querySelector(s)).color,"
        " getComputedStyle(document.documentElement).getPropertyValue(t).trim()]",
        [selector, token],
    )


def test_feishu_page_an_owner_binds_and_unbinds_and_a_member_reads():
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b, bridge = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    join(a, team, bridge)
    page_path = f"/w/{team}/integrations/feishu"
    with serving() as base, playwright.sync_playwright() as pw:
        rows = f"{base}/ad/v1/w/{team}/bridges/feishu/bindings"
        browser = pw.chromium.launch()

        owner = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
        owner.on("dialog", lambda d: pytest.fail(f"a script opened a dialog: {d.message}"))
        owner.goto(f"{base}/w/{team}/settings")
        sign_in(owner, None, a.email)
        owner.get_by_test_id("settings-feishu-link").click()  # linked from the workspace settings
        expect(owner).to_have_url(f"{base}{page_path}")
        expect(owner.get_by_role("heading", name="Integrations: Feishu", level=1)).to_be_visible()
        expect(owner.get_by_test_id("feishu-badge")).to_have_text("Not ready")
        shown, error = colour(owner, "[data-testid=feishu-badge]", "--ds-error")
        assert shown != error  # not set up is neutral: never the error colour
        # The API holds no Feishu setting (design 50 section 3.3): its report names none, and the page
        # judges none of them on a server started as documented. What it checks is the sender bindings.
        report = httpx.get(f"{base}/ad/v1/doctor", headers=auth(a.token), timeout=30).json()
        assert report["bridges"] == {"channels": ["feishu"], "mode": "api_client"}
        # the rows of the list only: the "check again" button shares the prefix of a row's id
        assert owner.get_by_test_id("feishu-checks").locator(":scope > li").count() == 1
        expect(owner.get_by_test_id("feishu-check-senders")).to_have_attribute(
            "data-state", "missing"
        )
        expect(owner.get_by_test_id("feishu-bindings-none")).to_have_text("No sender is bound yet.")
        assert owner.locator("[data-testid=feishu-step-text]").count() == 7  # open on arrival
        assert owner.evaluate(WIDE) == []

        owner.get_by_test_id("feishu-bind-btn").click()
        dialog = owner.get_by_role("dialog")
        dialog.get_by_label("Feishu open_id").fill("ou_ann")
        dialog.get_by_label("Speaks as").select_option(b.user_id)
        dialog.get_by_label("Bridge account").select_option(bridge.user_id)
        dialog.get_by_label("Name shown in the debate (optional)").fill("Ann")
        dialog.get_by_test_id("feishu-bind-submit").click()
        expect(dialog).to_be_hidden()
        row = owner.get_by_test_id("feishu-binding-ou_ann")
        expect(row).to_contain_text("Ann")
        expect(row).to_contain_text("ou_ann")
        expect(owner.get_by_test_id("feishu-check-senders")).to_have_attribute("data-state", "set")
        listed = httpx.get(rows, headers=auth(a.token), timeout=30).json()["items"]
        assert [(i["external_id"], i["user_id"], i["bridge_user_id"], i["display_name"])
                for i in listed] == [("ou_ann", b.user_id, bridge.user_id, "Ann")]  # fmt: skip

        owner.get_by_test_id("feishu-variables-btn").click()
        drawer = owner.get_by_role("dialog")
        expect(drawer.get_by_test_id("feishu-variables")).to_contain_text("FEISHU_APP_SECRET")
        expect(drawer).to_contain_text("Values are never displayed")
        drawer.get_by_test_id("feishu-variables-close").click()
        expect(drawer).to_be_hidden()
        expect(owner.get_by_test_id("feishu-guide-link")).to_have_attribute(
            "href", "/docs/usage/feishu-bridge.md"
        )
        guide = owner.request.get(f"{base}/docs/usage/feishu-bridge.md")  # on the app's own origin
        assert guide.status == 200 and guide.headers["content-type"].startswith("text/plain")
        assert "# The Feishu bridge" in guide.text()

        owner.get_by_test_id("feishu-unbind-ou_ann").click()  # asks first
        confirm = owner.get_by_role("dialog")
        expect(confirm).to_contain_text("Unbind Ann?")
        confirm.get_by_role("button", name="Unbind", exact=True).click()
        expect(confirm).to_be_hidden()
        expect(owner.get_by_test_id("feishu-binding-ou_ann")).to_have_count(0)
        assert httpx.get(rows, headers=auth(a.token), timeout=30).json() == {"items": []}

        signed = browser.new_context()  # a member, at 390px, in Chinese and in light
        signing = signed.new_page()
        sign_in(signing, base, b.email)
        expect(signing).not_to_have_url(
            f"{base}/signin"
        )  # the session cookie is in before it is copied
        member = browser.new_context(
            viewport={"width": 390, "height": 844}, locale="zh-CN", color_scheme="light",
            storage_state=signed.storage_state(),
        ).new_page()  # fmt: skip
        signed.close()
        member.goto(f"{base}{page_path}")
        expect(member.get_by_role("heading", name="集成：飞书", level=1)).to_be_visible()
        # No readiness is claimed either way: a member cannot read the one check.
        expect(member.get_by_test_id("feishu-badge")).to_have_text("仅所有者可检查")
        expect(member.get_by_test_id("feishu-badge")).to_have_attribute("data-state", "owners")
        expect(member.get_by_test_id("feishu-check-senders")).to_have_attribute(
            "data-state", "owners"
        )
        expect(member.get_by_test_id("feishu-owners-only")).to_be_visible()
        for control in ("feishu-variables-btn", "feishu-bind-btn", "feishu-bindings"):
            expect(member.get_by_test_id(control)).to_have_count(0)
        assert member.evaluate("document.documentElement.classList.contains('dark')") is False
        assert member.evaluate(WIDE) == []
        browser.close()
