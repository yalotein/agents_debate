"""The live Check of the gaps filled by what agents_memory sends (gate tier 2; row K.7), on real
services, in real browsers.

What agents_memory sends back fills three screens (I-067, I-048 b, I-055): the Memory tab of a
follow-up shows the reason of a recalled concession in the published debate's language, as memory
gives the line back, and says why a still-open line is open in the reader's language, from the code
the event holds beside the line; the Invites tab names a pending invite by the email agents_memory
sends, the accept page names the inviter by theirs; and the keys page lists a new key by its first
characters and its last four, never used. Each screen is then captured in English and Chinese,
light and dark, at 1440 and 390 wide (``gap-*.png`` in ``AD_WEB_SHOTS``) and walked with the
keyboard, by the join Check's helpers. The join row's other gaps are
``test_gap_pages_live.py``; the accept-card dialog of the agents row (I-041) is
``test_agent_card_live.py``.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests import test_publish as fixture
from tests.service import support
from tests.service.support import PASSWORD, join, new_team, person, serving
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_gap_pages_live import CHINESE, ENGLISH, look
from tests.web.test_shell_live import sign_in
from tests.web.test_two_browsers_live import SHOTS, session

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

SERVER = Path(__file__).resolve().parents[2] / "agents_debate/locales"  # the server's catalogues
SEATS = [{k: s[k] for k in ("name", "stance", "kind")} for s in fixture.SEATS]  # the API's form
B1 = "Output always falls."  # the claim the publish fixture's Omar concedes (tests/test_publish.py)


def concession_reason(lang: str) -> str:
    """The server's own line for that concession (B1: Omar conceded in round 3 after Lin's
    rebuttal, "Output held."), in the catalogue of ``lang``."""
    pattern = json.loads((SERVER / f"{lang}.json").read_text(encoding="utf-8"))
    return pattern["publish.reason.conceded_after_text"].format(
        seat="Omar", round=3, by="Lin", text="Output held."
    )


def test_the_memory_tab_shows_a_recalled_concessions_reason_in_the_debates_language():
    """I-067: the server wrote the reason of a concession in English whatever the debate's
    language, so the line a Chinese debate's follow-up recalled came back in English. A Chinese
    debate and an English one are published with the same concession; the Memory tab of each one's
    follow-up shows the line as memory gives it back: the reason in the published debate's
    language, the server catalogue's own line, and in no other. The two tabs follow in the eight
    looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, reader = person(), person()
    team = new_team(a)
    join(a, team, reader)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        follows = {}
        for lang, question in (("zh", "每周四天工作制？"), ("en", "A four-day week?")):
            parent, _ = support.ended(
                api, a, team, f"{question} {uuid.uuid4().hex[:6]}", fixture.SEATS,
                fixture.LEDGER, fixture.VERDICT, language=lang,
            )  # fmt: skip
            published = api.post(f"/ad/v1/w/{team}/debates/{parent}/memory-publication")
            assert published.status_code == 200, published.text
            made = api.post(f"/ad/v1/w/{team}/debates", json={
                "topic": f"{question} Once more {uuid.uuid4().hex[:6]}",
                "seats": SEATS[:2], "from_debate_id": parent, "start": True})  # fmt: skip
            assert made.status_code == 201, made.text
            follows[lang] = made.json()["id"]

        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        for lang, follow in follows.items():
            host.goto(f"{base}/w/{team}/debates/{follow}/room")
            flow.ledger("memory")(host)
            listed = host.get_by_test_id("memory-recalled-list").inner_text()
            (line,) = [x for x in listed.split("\n") if B1 in x]
            assert line.endswith(concession_reason(lang)), (lang, line)
            other = concession_reason("en" if lang == "zh" else "zh")
            assert other not in listed, lang  # the reason is in one language only

        # I-048 a: why a still-open line is open is said in the reader's language, from the code
        # the event holds beside the line, never as the English note memory used to glue onto it.
        stored = api.get(f"/ad/v1/w/{team}/debates/{follows['en']}/events", params={"after_seq": 0})
        coded = [code for event in stored.json()["items"] if event["type"] == "memory.recalled"
                 for code in event["payload"]["gaps"] if code]  # fmt: skip
        assert coded, "the follow-up recalled no still-open line: the looks below would say nothing"
        for locale, catalogue in (("en-US", ENGLISH), ("zh-CN", CHINESE)):
            context = browser.new_context(
                locale=locale, storage_state=session(browser, base, reader.email)
            )  # fmt: skip
            page = context.new_page()
            page.goto(f"{base}/w/{team}/debates/{follows['en']}/room")
            flow.ledger("memory")(page)
            expect(page.get_by_test_id("recalled-gap")).to_have_count(len(coded))
            words = sorted(page.get_by_test_id("recalled-gap").all_inner_texts())
            assert words == sorted(catalogue[f"memory.gap_{code}"] for code in coded), (
                locale,
                words,
            )
            shown = page.get_by_test_id("memory-recalled-list").inner_text()
            assert "provenance recorded" not in shown, locale  # nor "contradicting evidence":
            assert "uncertain/contradicting" not in shown, locale  # the notes glued before I-048 a
            context.close()
        tab = flow.ledger("memory")
        look(
            browser,
            base,
            {
                "gap-memory-tab": (f"/w/{team}/debates/{follows['en']}/room", tab),
                "gap-memory-tab-zh-debate": (f"/w/{team}/debates/{follows['zh']}/room", tab),
            },
            reader.email,
        )
        browser.close()


def test_the_invites_tab_and_the_accept_page_name_who_agents_memory_sends():
    """I-048 b: agents_memory sends an invitee's email with a team's invites and the inviter's with
    the caller's own. The owner invites from Members > Invites, and the tab names the invite by
    its email, not its account id; the invitee's accept page, signed in, says who sent it. The
    two screens follow in the eight looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a, b = person(), person()
    team = new_team(a)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        (invited,) = flow.invite(host, api, base, team, [b.email])
        assert invited["email"] == b.email  # what agents_memory sends with a team's invites
        expect(host.get_by_test_id("invite-recipient")).to_have_text(b.email)
        invite = f"/invites/{invited['invite_id']}"
        guest = browser.new_context(viewport=flow.SCREEN).new_page()  # the invitee, signed out
        guest.goto(base + invite)
        guest.get_by_role("link", name="Sign in to accept").click()
        sign_in(guest, None, b.email)
        inviter = a.email.split("@")[0]  # ruling F40: a person is named by the part before the @
        expect(guest.get_by_test_id("invite-details")).to_contain_text(
            f"Invited by {inviter} as Member."
        )
        guest.context.close()
        look(browser, base, {"gap-invites": (f"/w/{team}/members", flow.invites_tab)}, a.email)
        look(browser, base, {"gap-accept-invite": invite}, b.email)
        browser.close()


def test_the_keys_page_lists_a_new_key_by_its_shape_and_as_never_used():
    """I-055: agents_memory sends a key's shape (its first characters and its last four) and when
    it was last used. A key made as its owner is listed by that shape and as never used; the key
    itself is never listed. The screen follows in the eight looks."""
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    a = person()
    with serving() as base, playwright.sync_playwright() as pw:
        _, made = forward(  # as the page's dialog does
            Platform(), "keys.create", bearer=a.token,
            body={"label": "laptop cli", "password": PASSWORD},
        )  # fmt: skip
        head, tail = made["api_key"][:10], made["api_key"][-4:]  # the new key's own shape
        listed = httpx.get(f"{base}/ad/v1/keys", headers={"Authorization": f"Bearer {a.token}"})
        # The key itself is shown once by the call that made it; its shape comes with the list.
        assert [(k["key_id"], k["key_prefix"], k["key_last4"], k["last_used_at"])
                for k in listed.json()["keys"]] == [(made["key_id"], head, tail, None)]  # fmt: skip
        browser = pw.chromium.launch()
        host = flow.opened(browser, base, a.email)
        host.goto(f"{base}/account/keys")
        expect(host.get_by_test_id("key-masked")).to_have_text(f"{head}...{tail}")
        expect(host.get_by_test_id("key-last-used")).to_have_text(ENGLISH["keys.never_used"])  # fmt: skip
        look(browser, base, {"gap-keys": "/account/keys"}, a.email)
        browser.close()
