"""The Agents and Settings pages in real browsers on real services (gate tier 2, plan row 6.4).

A member registers a connected agent; its seat token is shown once in a dialog Escape cannot
close, with the commands for the agent's machine (the token goes in on stdin, never in them). The
token opens the agent's turns and the page sees the agent ready; on the agent's page the member
revokes it and the token stops working. The owner sees who registered it and removes it; another
member's agent is read-only for the member. Settings: room preferences stay in the browser and set
the speech text size, the workspace tab shows the server's own check, and a member reads it
without owner actions.
"""

from __future__ import annotations

import re

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.service.support import join, new_team, person, serving
from tests.tier2 import requires_tier2
from tests.web.test_shell_live import sign_in

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def poll(base: str, team: str, token: str) -> httpx.Response:
    """What ``agents-debate seat`` does each time round: ask for the agent's next turn."""
    return httpx.post(f"{base}/ad/v1/w/{team}/turns/next", json={"wait_s": 0},
                      headers={"Authorization": f"Bearer {token}"})  # fmt: skip


def test_agents_seat_tokens_and_settings():
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        assert api.post(f"/ad/v1/w/{team}/agents", json={"name": "lab-runner"}).status_code == 201
        browser = pw.chromium.launch()
        member = browser.new_context().new_page()
        member.on("dialog", lambda d: pytest.fail(f"a script opened a dialog: {d.message}"))
        member.goto(f"{base}/w/{team}/agents")
        sign_in(member, None, b.email)
        expect(member.get_by_role("heading", name="Agents", level=1)).to_be_visible()
        expect(member.get_by_text("Not enabled", exact=True)).to_be_visible()  # Codex, ruling F35
        row = member.get_by_role("listitem").filter(has_text="lab-runner")
        expect(row.get_by_text("Registered by " + a.email)).to_be_visible()
        expect(row.get_by_text("Not connected yet")).to_be_visible()

        member.get_by_role("button", name="Register a remote agent").first.click()
        dialog = member.get_by_role("dialog")
        dialog.get_by_label("Name").fill("lin-laptop")
        dialog.get_by_role("button", name="Register a remote agent").click()
        expect(dialog.get_by_text("This is the only time the token is shown.")).to_be_visible()
        token = dialog.get_by_test_id("seat-token").inner_text()
        assert token.startswith("sk_ad_seat_")
        commands = dialog.locator("pre").all_inner_texts()
        assert commands == [
            f"export AGENTS_DEBATE_URL={base}",
            f"agents-debate --workspace {team} seat --agent=lin-laptop --provider claude_code"
            " --seat-token-stdin",
        ]
        member.keyboard.press("Escape")
        expect(dialog).to_be_visible()  # closes only on "I saved it"
        dialog.get_by_role("button", name="I saved it").click()
        expect(dialog).to_be_hidden()
        assert token not in member.content()  # not kept once the dialog is gone

        assert poll(base, team, token).status_code == 204  # no turn yet; the poll is the heartbeat
        member.reload()
        mine = member.get_by_role("listitem").filter(has_text="lin-laptop")
        expect(mine.get_by_text("Ready", exact=True)).to_be_visible()
        expect(mine.get_by_text("Registered by you")).to_be_visible()
        mine.get_by_role("link", name="lin-laptop").click()
        expect(member.get_by_role("heading", name="lin-laptop", level=1)).to_be_visible()
        tokens = member.get_by_role("listitem").filter(has_text="sk_ad_seat_")
        expect(tokens).to_have_count(1)
        expect(tokens.get_by_text("Active", exact=True)).to_be_visible()
        tokens.get_by_role("button", name="Revoke the token").click()
        member.get_by_role("dialog").get_by_role("button", name="Revoke the token").click()
        expect(tokens.get_by_text("Revoked", exact=True)).to_be_visible()
        assert poll(base, team, token).status_code == 401

        member.goto(f"{base}/w/{team}/agents")
        member.get_by_role("link", name="lab-runner").click()
        expect(
            member.get_by_text(f"Registered by {a.email}. Only they or an owner")
        ).to_be_visible()
        expect(member.get_by_role("button", name="Remove the agent")).to_have_count(0)
        expect(member.get_by_role("button", name="New seat token")).to_have_count(0)

        owner = browser.new_context(viewport={"width": 390, "height": 800}).new_page()
        owner.goto(f"{base}/w/{team}/agents")
        sign_in(owner, None, a.email)
        owner.get_by_role("link", name="lin-laptop").click()
        expect(owner.get_by_text("Registered by " + b.email)).to_be_visible()
        owner.get_by_role("button", name="Remove the agent").click()
        confirm = owner.get_by_role("dialog")
        expect(confirm.get_by_role("button", name="Remove the agent")).to_be_disabled()
        confirm.get_by_role("textbox").fill("lin-laptop")
        confirm.get_by_role("button", name="Remove the agent").click()
        expect(owner).to_have_url(f"{base}/w/{team}/agents")
        expect(owner.get_by_text("lin-laptop", exact=True)).to_have_count(0)
        names = [agent["name"] for agent in api.get(f"/ad/v1/w/{team}/agents").json()["items"]]
        assert names == ["lab-runner"]

        member.goto(f"{base}/account/settings")
        expect(member.get_by_role("heading", name="Settings", level=1)).to_be_visible()
        expect(member.get_by_text(b.email)).to_be_visible()
        member.get_by_role("radio", name="20").check()
        member.get_by_role("checkbox", name="Follow the newest speech").uncheck()
        member.reload()
        expect(member.get_by_role("radio", name="20")).to_be_checked()
        expect(member.get_by_role("checkbox", name="Follow the newest speech")).not_to_be_checked()
        member.get_by_role("link", name=re.compile("^Workspace: ")).click()
        expect(member).to_have_url(f"{base}/w/{team}/settings")
        expect(member.get_by_text("Your role: Member")).to_be_visible()
        expect(member.get_by_text("Members: 2")).to_be_visible()  # settings.members (ADWEB-24)
        expect(member.get_by_text("Row security binds the API")).to_be_visible()
        expect(member.get_by_text("Error", exact=True)).to_have_count(0)  # every check OK
        expect(member.get_by_text("Only owners can change this workspace.")).to_be_visible()
        owner.goto(f"{base}/w/{team}/settings")
        expect(owner.get_by_text("Your role: Owner")).to_be_visible()
        expect(owner.get_by_text("managed in the memory Workbench")).to_be_visible()
        browser.close()
