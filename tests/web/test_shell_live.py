"""The web app's shell in a real browser on real services (gate tier 2, plan row 6.1).

``agents-debate serve`` serves the built app (``pnpm -C web build``; the gate's web step runs it
first) on the API's origin, against the gate's agents_memory platform. Two browsers: an owner
signs in, makes a team, adds an existing account (an invite) and a new one (joins at once), and
makes an access key that shows once in a dialog Escape cannot close; the invitee accepts in the
second browser and then leaves. Chinese is chosen, survives a reload, and the next server error
is Chinese. The three mailed links agents_memory prints for this origin (B4) land in the app,
leave the address without the token, and sign in or set the password. The account menu's
"Workspace settings" (row K.1.4, I-058) opens the settings page of the workspace in the
address, or of the last one from a page outside every workspace. The app bar at 768, 820 and
1024 wide, in English and in Chinese: below 1024 the destinations are in the bottom bar and
the top bar fits; from 1024 the five are in the top bar, clear of the account button; and a
small button is a 44px target at 768px and below (K:WEB-1, K:WEB-14).
"""

from __future__ import annotations

import os
import re
import subprocess
import uuid

import pytest

from agents_debate.faces.webapp import DIST
from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests.service.support import PASSWORD, am_root, new_team, person, serving
from tests.tier2 import QA_DSN, pace_sign_in, requires_tier2

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def mailed(base: str, email: str, purpose: str) -> str:
    """The link agents_memory would mail, printed by its operator command, aimed at this origin."""
    root = am_root()
    done = subprocess.run(
        [str(root / ".venv/bin/python"), "-m", "extensions.memory.cli", "--profile", "local"]
        + ["accounts", "link", email, "--purpose", purpose],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=120,
        env={"PATH": os.environ["PATH"], "HOME": os.environ["HOME"], "AGENTS_MEMORY_DSN": QA_DSN,
             "AM_AUTH_LINK_BASE": base},  # fmt: skip
    )
    assert done.returncode == 0, done.stderr[-500:]
    return done.stdout.strip().splitlines()[-1]


def sign_in(page, base: str | None, email: str) -> None:
    pace_sign_in()
    if base:
        page.goto(f"{base}/signin")
    page.get_by_label("Email").fill(email)
    page.locator("input[type=password]").fill(PASSWORD)
    page.get_by_role("button", name="Sign in", exact=True).click()


def test_shell_identity_pages_in_two_browsers():
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    new = f"new-{uuid.uuid4().hex[:10]}@example.test"
    with serving() as base, playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        owner = browser.new_context().new_page()
        owner.goto(f"{base}/account/keys")
        expect(owner).to_have_url(f"{base}/signin?next=/account/keys")
        sign_in(owner, None, a.email)  # on the page the redirect opened: back to `next`
        expect(owner).to_have_url(f"{base}/account/keys")

        owner.goto(f"{base}/w")
        owner.get_by_role("button", name="Create a team").click()
        owner.get_by_label("Team name").fill("Web Team")
        owner.get_by_role("button", name="Create", exact=True).click()
        expect(owner.get_by_role("heading", name="Members")).to_be_visible()
        team = re.search(r"/w/([^/]+)/members", owner.url).group(1)

        add = owner.get_by_role("dialog")
        owner.get_by_role("button", name="Add a member").click()
        add.get_by_label("Email or account id").fill(b.email)
        add.get_by_role("button", name="Add a member").click()
        invite_link = add.locator(".mono").inner_text()
        assert invite_link.startswith(f"{base}/invites/")
        add.get_by_role("button", name="Done").click()
        owner.get_by_role("button", name="Add a member").click()
        add.get_by_label("Email or account id").fill(new)
        add.get_by_role("button", name="Add a member").click()
        expect(add.get_by_text("joined")).to_be_visible()
        add.get_by_role("button", name="Done").click()
        expect(owner.get_by_text("Has not set a password yet")).to_be_visible()

        owner.goto(f"{base}/account/keys")
        owner.get_by_role("button", name="Create a key").click()
        key = owner.get_by_role("dialog")
        key.get_by_label("Name").fill("laptop")
        key.get_by_label("Your password").fill(PASSWORD)
        key.get_by_role("button", name="Create a key").click()
        assert key.get_by_test_id("new-key").inner_text().startswith("sk_am_")
        owner.keyboard.press("Escape")
        expect(key).to_be_visible()  # closes only on "I saved it"
        key.get_by_role("button", name="I saved it").click()
        owner.get_by_role("button", name="Revoke the key").click()
        confirm = owner.get_by_role("dialog")
        expect(confirm.get_by_role("button", name="Revoke the key")).to_be_disabled()
        confirm.get_by_role("textbox").fill("laptop")
        confirm.get_by_role("button", name="Revoke the key").click()
        expect(owner.get_by_text("No access keys yet")).to_be_visible()

        guest = browser.new_context(viewport={"width": 390, "height": 800}).new_page()
        guest.goto(invite_link)
        guest.get_by_role("link", name="Sign in to accept").click()
        sign_in(guest, None, b.email)
        guest.get_by_role("button", name="Accept").click()
        expect(guest).to_have_url(f"{base}/w/{team}")  # accept opens the workspace's debates
        guest.get_by_role("link", name="Members").click()
        expect(guest.get_by_text("Only owners can change members.")).to_be_visible()
        guest.get_by_role("button", name="Leave the workspace").click()
        guest.get_by_role("dialog").get_by_role("button", name="Leave the workspace").click()
        expect(guest).to_have_url(f"{base}/w")

        owner.get_by_role("button", name="Chinese").first.click()
        owner.reload()
        expect(owner.locator("html")).to_have_attribute("lang", "zh-Hans")
        owner.get_by_role("button", name="创建密钥").click()
        key.get_by_label("名称").fill("x")
        key.get_by_label("你的密码").fill("not-the-password")
        key.get_by_role("button", name="创建密钥").click()
        text = key.get_by_role("alert").inner_text()
        assert re.search(r"[一-鿿]", text.replace("错误", "").replace("请求编号", "")), text

        landing = browser.new_context().new_page()
        landing.goto(mailed(base, a.email, "magic"))
        expect(landing).to_have_url(f"{base}/w")  # signed in; a new browser has no last workspace
        landing.goto(mailed(base, a.email, "reset"))
        expect(landing.locator("input[type=password]")).to_be_visible()
        assert "token" not in landing.url
        landing.locator("input[type=password]").fill(PASSWORD + "-new")
        landing.locator("form button[type=submit]").click()
        expect(landing).to_have_url(f"{base}/w")
        joiner = browser.new_context().new_page()
        joiner.goto(mailed(base, new, "invite"))
        expect(joiner.locator("input[type=password]")).to_be_visible()
        assert "token" not in joiner.url
        joiner.locator("input[type=password]").fill(PASSWORD)
        joiner.locator("form button[type=submit]").click()
        expect(joiner.get_by_text("Your password is set")).to_be_visible()
        sign_in(joiner, base, new)
        expect(joiner.get_by_text("Web Team")).to_be_visible()
        browser.close()


def account_menu(page) -> None:
    """Any page with the account menu open (its trigger is the avatar at the top right)."""
    page.get_by_test_id("account-menu-trigger").click()
    expect(page.get_by_role("menu")).to_be_visible()


def test_the_account_menu_opens_the_workspace_settings():
    """Row K.1.4 (I-058): the account menu's "Workspace settings" opens the settings page of the
    workspace in the address, or of the last one from a page outside every workspace."""
    from tests.web import join_support as flow  # it imports this file's ``sign_in``
    from tests.web.test_two_browsers_live import SHOTS, capture

    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    team = new_team(a)
    with serving() as base, playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        home = f"/w/{team}"
        host.goto(base + home)
        settings = f"/w/{team}/settings"

        host.get_by_test_id("account-menu-trigger").click()
        item = host.get_by_role("menu").get_by_test_id("menu-workspace-settings")
        expect(item).to_have_text("Workspace settings")
        item.click()
        expect(host).to_have_url(f"{base}{settings}")
        expect(host.get_by_text("Your role: Owner")).to_be_visible()

        # From a page outside every workspace: the last one this browser opened.
        host.goto(f"{base}/account/keys")
        host.get_by_test_id("account-menu-trigger").click()
        host.get_by_role("menu").get_by_test_id("menu-workspace-settings").click()
        expect(host).to_have_url(f"{base}{settings}")

        capture(browser, base, {"gap-account-menu": (home, account_menu)}, a.email)
        browser.close()


#: The height the page's own stylesheet gives a small button, measured on a probe of its own.
SMALL_BUTTON = """() => { const b = document.createElement('button'); b.className = 'btn btn-small';
  b.textContent = 'probe'; document.getElementById('content').append(b);
  const h = b.getBoundingClientRect().height; b.remove(); return h }"""


def test_the_app_bar_fits_at_tablet_widths_and_the_bottom_bar_stays_until_it_does():
    """K:WEB-1: with five destinations the English top bar needs 877px, and an iPad in portrait is
    768 to 834 wide: there the account button sat off-screen, the workspace switcher was an empty
    box and the page scrolled sideways. Below 1024px the destinations are in the bottom bar and
    the top bar fits, in English and in Chinese; from 1024px the five are in the top bar, clear of
    the account button, and the bottom bar is gone. K:WEB-14: a small button is a 44px target at
    768px and below. Each width is captured (``gap-app-bar``)."""
    from tests.web.test_two_browsers_live import SHOTS, WIDE, session

    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    _, made = forward(
        Platform(), "workspaces.create", bearer=a.token, body={"name": "Yalotein Lab"}
    )
    team = made["team_id"]
    with serving() as base, playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        signed_in = session(browser, base, a.email)  # the sign-in page's words are English only
        for lang, locale, switch, page_lang in (
            ("en", "en-US", "Switch workspace", "en"),
            ("zh", "zh-CN", "切换空间", "zh-Hans"),
        ):
            for width in (768, 820, 1024):
                context = browser.new_context(
                    locale=locale,
                    viewport={"width": width, "height": 1024},
                    storage_state=signed_in,
                )
                page = context.new_page()
                page.goto(f"{base}/w/{team}")
                expect(page.locator("html")).to_have_attribute("lang", page_lang)
                account = page.get_by_test_id("account-menu-trigger")
                expect(account).to_be_in_viewport(ratio=1.0)
                assert page.evaluate(WIDE) == [], (lang, width)  # nothing sticks out past the edge
                switcher = page.get_by_role("button", name=switch)
                expect(switcher).to_have_text("Yalotein Lab")  # its name: not an empty box
                expect(switcher.locator("span").first).to_be_visible()
                top, bottom = page.locator("header.bar nav"), page.locator("nav.bottom")
                if width < 1024:  # the destinations are in the bottom bar
                    expect(top).to_be_hidden()
                    expect(bottom).to_be_visible()
                else:  # in the top bar, each clear of the account button
                    expect(top).to_be_visible()
                    expect(bottom).to_be_hidden()
                    links = top.get_by_role("link")
                    expect(links).to_have_count(5)
                    edge = account.bounding_box()["x"]
                    boxes = links.evaluate_all(
                        "els => els.map((e) => e.getBoundingClientRect().toJSON())"
                    )
                    assert [box["x"] + box["width"] <= edge for box in boxes] == [True] * 5, boxes
                small = page.evaluate(SMALL_BUTTON)
                assert small == (44 if width <= 768 else 32), (lang, width, small)
                page.screenshot(path=SHOTS / f"gap-app-bar.{lang}.{width}x1024.png")
                context.close()
        browser.close()
