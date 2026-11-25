"""The join-row Check on ``agents-debate serve --with-runner`` (gate tier 2): the two-browser test,
extended (``test_two_browsers_live.py`` keeps the pages; this one keeps the story).

Two browsers, two members of one team, one debate with a human seat, played by the scripted
debater CLI of ``tests/runner/scripted.py``. The host creates the question in the browser; the
member joins through an invite and takes the human seat; both follow the debate live, in one
order; the member answers a duty from the turn form and the stored speech carries the footer the
form built; both read the result with its claims, evidence, a concession, an open question and
blind spots; the host publishes from the dialog; a follow-up started from the result recalls the
debate in its Memory tab. Then every page the join row added or changed is captured in English and
Chinese, light and dark, at 1440 and 390 wide, and walked with the keyboard, by the helpers the
existing test uses.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests.runner.scripted import JOIN, JOIN_VERDICT, TOPIC, scripted_cli
from tests.service.support import PASSWORD, new_team, person
from tests.test_web_tokens import SCRIPT
from tests.tier2 import requires_tier2
from tests.web import join_support as flow
from tests.web.test_two_browsers_live import SHOTS, capture, keyboard_walk, serve_with_runner

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

#: The debate's six speeches as both rooms show them, in order (a sentence of each).
ORDER = [
    "Fast feedback matters more than one big run.",  # A, opening: the gated first speech
    "Unit first, then end-to-end.",  # B, opening: the turn form, a new claim
    "Only the unit layer got faster in that report.",  # B, round 2: the duty's answer
    "Fair: the report measured the unit layer only",  # A, round 2: gives up A1, attacks B1
    "Split by layer, and keep the full run nightly until",  # A, closing
    "Keep the full run nightly.",  # B, closing: the duty's move
]  # fmt: skip
CLAIM = "A split suite hides failures only the full run catches."  # B's claim, from the form
ANSWER = "The unit layer first, the end-to-end layer last."
REBUTTAL = "Only the unit layer got faster."


def footer_of(api: httpx.Client, team: str, debate: str, seat_id: str, round_: int) -> dict:
    """The footer of the speech ``seat_id`` stored in ``round_`` (the event keeps the prose and the
    footer apart), and what the hub did with it."""
    stored = api.get(f"/ad/v1/w/{team}/debates/{debate}/events", params={"after_seq": 0})
    assert stored.status_code == 200, stored.text
    speech = next(
        event for event in stored.json()["items"]
        if event["type"] == "speech.accepted" and event["seat_id"] == seat_id
        and event["round"] == round_
    )  # fmt: skip
    payload = speech["payload"]
    parsed = (payload["ledger_parse"], payload.get("footer_code"))  # a code only when it failed
    assert parsed == ("ok", None), payload
    done = payload["ledger"]
    assert (done["dropped"], done["misses"]) == (0, []), done  # every field reached the ledger
    return payload["footer"]


def look(browser, base: str, states: dict, email: str) -> None:
    """The eight looks of every state, then the keyboard walk of each."""
    capture(browser, base, states, email)
    keyboard_walk(browser, base, states, email)


def signed_in_again(page, api: httpx.Client, base: str, member, path: str) -> str:
    """After a look ran as ``member``: its browser signs in again and ``api`` speaks as it with a
    new session, returned here (agents_memory keeps ten sessions per account, and a look opens
    nine as this member)."""
    flow.signed_in_again(page, base, member, path)
    token = flow.token(member)
    api.headers["Authorization"] = f"Bearer {token}"
    return token


def test_join_row_in_two_browsers(tmp_path, monkeypatch):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    SHOTS.mkdir(parents=True, exist_ok=True)
    # The scripted speeches cite example.org: nothing may go and probe those links.
    monkeypatch.setenv("AGENTS_DEBATE_CITATION_CHECK", "0")
    a, b, away = person(), person(), person()
    team = new_team(a)
    gate = tmp_path / "go"  # the first speech starts when this file exists
    cli = scripted_cli(tmp_path, JOIN, JOIN_VERDICT, gate=gate, gate_wait=150.0)
    server, base = serve_with_runner(cli, tmp_path / "serve.log")
    children = subprocess.run(["pgrep", "-P", str(server.pid)], capture_output=True, text=True)
    runner = int(children.stdout.split()[0])  # the runner `--with-runner` started
    try:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        with playwright.sync_playwright() as pw:
            browser = pw.chromium.launch()
            host = flow.opened(browser, base, a.email)
            invited = flow.invite(host, api, base, team, [b.email, away.email])
            by_user = {item["user_id"]: item["invite_id"] for item in invited}

            # 1. A creates the debate question first; the draft opens on its roster.
            debate = flow.ask(host, base, team, TOPIC)

            # 2. B joins the workspace through the mailed link, and takes the human seat.
            member = flow.accept(browser, base, b, by_user[b.user_id], team)
            flow.roster(host, base, team, debate, b)
            lin = api.get(f"/ad/v1/w/{team}/debates/{debate}").json()["seats"][1]
            assert (lin["kind"], lin["user_id"]) == ("human", b.user_id)
            flow.lobby(member, base, team, debate, host)
            flow.start(base, team, debate, host, member)
            room = f"/w/{team}/debates/{debate}/room"
            flow.ledger("people")(host)  # A follows the seat from the People panel
            flow.seat_taken(member, take=False)
            expect(host.get_by_test_id(f"seat-{flow.SEAT}")).to_contain_text("nobody holds")
            flow.seat_taken(member, take=True)
            # Ruling F40: the room calls a person by the part of the email before the @.
            expect(host.get_by_test_id(f"seat-{flow.SEAT}")).to_contain_text(
                f"{b.email.split('@')[0]} (here)"
            )

            # 3. Both follow it live: the first speech starts now, with both in the room.
            for page in (host, member):
                flow.ledger("claims")(page)
                expect(page.get_by_test_id("claim-A1")).to_have_count(0)
            gate.touch()
            for page in (host, member):
                expect(page.locator("article.speech").filter(has_text=ORDER[0])).to_be_visible(
                    timeout=60000
                )
                expect(page.get_by_test_id("claim-A1")).to_be_visible()  # the ledger follows
                expect(page.get_by_test_id("claim-A2")).to_be_visible()
            expect(member.locator(".editor button.btn-primary")).to_be_visible(timeout=60000)
            flow.speak(member, "Unit first, then end-to-end.", claim=CLAIM)
            for page in (host, member):
                expect(page.get_by_test_id("claim-B1")).to_be_visible(timeout=60000)

            # The running room as the host comes to it late (while B's second turn waits).
            look(browser, base, flow.live_states(base, room), a.email)
            a_token = signed_in_again(host, api, base, a, room)
            flow.connected(host)

            # 4. B answers the duty from the turn form: A's question, and a reply to A's claim.
            expect(member.get_by_test_id("human-duty-count")).to_have_text("Must answer (1)")
            look(browser, base, flow.turn_form_state(room, "question"), b.email)
            flow.signed_in_again(member, base, b, room)
            flow.connected(member)
            flow.speak(member, ORDER[2], answer={"Q1": ANSWER}, reply=("A1", REBUTTAL))
            for page in (host, member):
                flow.ledger("questions")(page)
                expect(page.get_by_test_id("question-Q1")).to_contain_text(
                    "Answered", timeout=60000
                )
            footer = footer_of(api, team, debate, lin["id"], 2)  # built from the form's fields
            assert footer["answers"] == [{"question": "Q1", "text": ANSWER}]
            assert [(r["claim"], r["move"], r["text"]) for r in footer["replies"]] == [
                ("A1", "rebut", REBUTTAL)]  # fmt: skip

            # A gives up A1 and attacks B1 (scripted): B's duty in the closing round.
            expect(member.locator(".editor button.btn-primary")).to_be_visible(timeout=60000)
            expect(member.locator(".editor")).to_contain_text("B1")
            look(browser, base, flow.turn_form_state(room, "claim"), b.email)
            flow.signed_in_again(member, base, b, room)
            flow.connected(member)
            flow.speak(
                member, ORDER[5], move={"B1": ("clarify", "The full run still runs nightly.")},
                would_change="A split run that caught every regression.",
            )  # fmt: skip
            for page in (host, member):
                expect(page.get_by_role("link", name="Read the report").first).to_be_visible(
                    timeout=120000
                )
                flow.in_order(page, ORDER)  # one order, in both

            # 5. Both read the result: claims, evidence, a concession, an open question, blind spots.
            # The concession names its cause: the rebut B typed in the turn form.
            for page in (host, member):
                page.get_by_role("link", name="Read the report").first.click()
                expect(page).to_have_url(f"{base}/w/{team}/debates/{debate}/report")
                for part, text in (
                    ("claim-map-section", "CI time halves"),
                    ("evidence-section", "example.org/ci-split"),
                    ("concessions-section", f"rebutted in round 2: {REBUTTAL}"),
                    ("questions-section", "Did a split run ever hide"),
                    ("blind-spots-section", "never measured"),
                ):
                    expect(page.get_by_test_id(part)).to_contain_text(text, timeout=60000)

            # 6. A publishes from the dialog, with what B wrote; B's page shows it too. The dialog
            # is captured first: the button is the host's, and leaves once the result is published.
            report = f"/w/{team}/debates/{debate}/report"
            look(browser, base, flow.publish_state(report), a.email)
            signed_in_again(host, api, base, a, report)
            host.get_by_test_id("publish-memory-btn").click()
            dialog = host.get_by_role("dialog")
            dialog.get_by_test_id("publish-human-text").check()
            dialog.get_by_test_id("publish-submit").click()
            expect(dialog).to_have_count(0, timeout=60000)
            expect(host.get_by_test_id("memory-status-badge")).to_have_text("Published to memory")
            member.reload()
            expect(member.get_by_test_id("memory-status-badge")).to_have_text("Published to memory")

            # 7. A follows up from the result: the follow-up dialog's "Edit before starting" opens
            # the create flow; the follow-up's room's Memory tab lists the earlier debate.
            flow.follow_up_form(host)
            expect(host.get_by_test_id("followup-banner")).to_contain_text(TOPIC)
            for step in ("Roster", "Protocol", "Review"):
                host.get_by_role("button", name=f"Next: {step}").click()
            expect(host).to_have_url(flow.step_url(base, team, "review"))
            follow = host.url.split("/debates/")[1].split("/")[0]
            later = api.get(f"/ad/v1/w/{team}/debates/{follow}").json()
            assert [s["name"] for s in later["seats"]] == ["Ana", "Lin", "Judge"]
            look(browser, base, flow.follow_up_states(team, debate, follow), a.email)
            review = f"/w/{team}/debates/{follow}/setup/review"
            a_token = signed_in_again(host, api, base, a, review)
            host.get_by_role("button", name="Start the debate").click()
            expect(host).to_have_url(f"{base}/w/{team}/debates/{follow}/room")
            flow.connected(host)
            expect(host.get_by_test_id("room-lineage")).to_contain_text(TOPIC)
            flow.ledger("memory")(host)
            expect(host.get_by_test_id("recalled-item").first).to_be_visible()
            earlier = host.get_by_test_id("memory-recalled-list").locator(
                f"a[href='/w/{team}/debates/{debate}/report']"
            )
            expect(earlier).to_be_visible()

            # 8. Every page and state of the join row, in the eight looks and by keyboard.
            forward(  # the keys page with a key listed
                Platform(), "keys.create", bearer=a_token, body={"label": "laptop", "password": PASSWORD}
            )  # fmt: skip
            look(browser, base, flow.ended_states(team, debate, follow), a.email)
            look(browser, base, flow.guest_states(by_user[away.user_id]), away.email)
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
        server.wait(timeout=90)
    with pytest.raises(ProcessLookupError):  # SIGTERM to serve also stops its runner
        os.kill(runner, 0)
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True).returncode == 0
