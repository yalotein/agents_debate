"""The debate pages of the web app in a real browser on real services (gate tier 2, plan row 6.2).

An owner types a question on the workspace home, walks the four guided steps (question first,
ruling 35 A7), builds the roster with a human seat for a second member and a per-seat model
(NEW-086, ruling F24), sets the protocol and starts it; the member sees the draft read-only
before that. With no runner in the gate the debate stays queued in its room; a stop through the
API ends it there with a stored result, and its report says there is no synthesis. An old archive from the deleted
direct-API stack, imported into the team, is in the archive marked "Imported", its seat names
the provider (ruling F30), and its hostile text stays text. The list searches by topic and
deletes an ended debate.
"""

from __future__ import annotations

import json
import re
import time

import httpx
import pytest

from agents_debate.faces.webapp import DIST
from tests.service.support import join, new_team, person, serving
from tests.service.test_import_archive_live import import_archive
from tests.test_import_archive import archive
from tests.tier2 import requires_tier2
from tests.web.test_shell_live import sign_in

pytestmark = requires_tier2
playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect


def until(read, ok, seconds=10):
    """The last value ``read`` gave; it is read again until ``ok`` holds (saves are async)."""
    deadline = time.monotonic() + seconds
    while not ok(value := read()) and time.monotonic() < deadline:
        time.sleep(0.2)
    return value


HOSTILE = "<img src=x onerror=alert(1)> **Adopt** it [now](javascript:alert(2))"


def test_create_start_report_and_imported_history(tmp_path):
    assert (DIST / "index.html").is_file(), "run `pnpm -C web build` (the gate's web step does)"
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as base, playwright.sync_playwright() as pw:
        api = httpx.Client(base_url=base, headers={"Authorization": f"Bearer {a.token}"})
        browser = pw.chromium.launch()
        owner = browser.new_context().new_page()
        owner.on("dialog", lambda d: pytest.fail(f"a script opened a dialog: {d.message}"))
        owner.goto(f"{base}/w/{team}")
        sign_in(owner, None, a.email)
        expect(owner.get_by_role("heading", name="Debates", level=1)).to_be_visible()
        expect(owner.get_by_text("No debate running.")).to_be_visible()
        expect(owner.get_by_text("No debates yet")).to_be_visible()

        owner.get_by_placeholder("What should the debate decide?").fill("Should we adopt X?")
        owner.get_by_role("button", name="New debate").first.click()
        expect(owner.get_by_label("The question")).to_have_value("Should we adopt X?")
        owner.get_by_role("button", name="Next: Roster").click()
        expect(owner).to_have_url(re.compile(r"/debates/[0-9a-f-]{36}/setup/roster$"))
        debate_id = owner.url.split("/debates/")[1].split("/")[0]
        expect(owner.get_by_text("Agent C", exact=True)).to_be_visible()
        expect(owner.get_by_text("All agents are the same model.")).to_be_visible()

        owner.get_by_role("button", name="Edit Agent A").click()
        drawer = owner.get_by_role("dialog")
        assert drawer.locator("option[value=codex]").get_attribute("disabled") is not None  # F35
        drawer.get_by_label("Model").select_option("haiku")
        drawer.get_by_role("button", name="Save the seat").click()
        expect(owner.get_by_text("All agents are the same model.")).to_be_hidden()
        owner.get_by_role("button", name="Human seat").click()
        drawer.get_by_label("Display name").fill("Dr. Lin")
        drawer.get_by_role("button", name="Oppose").click()
        drawer.get_by_label("Who takes this seat").select_option(label=b.email)
        drawer.get_by_role("button", name="Save the seat").click()
        expect(owner.get_by_text("Dr. Lin", exact=True)).to_be_visible()
        owner.get_by_role("button", name="Next: Protocol").click()
        expect(owner.get_by_text("Cross-examination")).to_be_visible()
        owner.get_by_role("button", name="One round more").click()
        holders = lambda d: [s["user_id"] for s in d["seats"]]  # noqa: E731
        stored = until(lambda: api.get(f"/ad/v1/w/{team}/debates/{debate_id}").json(),
                       lambda d: d["config"]["rounds"] == 6 and b.user_id in holders(d))  # fmt: skip
        assert stored["status"] == "draft" and stored["config"]["rounds"] == 6
        assert stored["config"]["interventions"] == "all"  # ruling F63: matches service default
        seats = [
            (s["name"], s["stance"], s["kind"], s["model"], s["user_id"]) for s in stored["seats"]
        ]
        assert seats == [
            ("Agent A", "support", "claude_code", "haiku", None),
            ("Agent B", "oppose", "claude_code", None, None),
            ("Agent C", "neutral", "claude_code", None, None),
            ("Dr. Lin", "oppose", "human", None, b.user_id),
            ("Judge", "judge", "claude_code", None, None),
        ]

        member = browser.new_context(viewport={"width": 390, "height": 800}).new_page()
        member.goto(f"{base}/w/{team}/debates/{debate_id}")
        sign_in(member, None, b.email)
        expect(member).to_have_url(f"{base}/w/{team}/debates/{debate_id}/setup/review")
        expect(member.get_by_text("Waiting for the host to start.")).to_be_visible()
        expect(member.get_by_role("button", name="Start the debate")).to_have_count(0)

        owner.get_by_role("button", name="Next: Review").click()
        expect(owner.get_by_text("Ready to start.")).to_be_visible()
        owner.get_by_role("button", name="Start the debate").click()
        expect(owner).to_have_url(f"{base}/w/{team}/debates/{debate_id}/room")  # row 6.3
        expect(owner.locator(".status").get_by_text("Starting")).to_be_visible()
        expect(owner.get_by_text("Waiting for a runner to start the debate.")).to_be_visible()
        stop = api.post(f"/ad/v1/w/{team}/debates/{debate_id}/stop")
        assert stop.status_code == 200, stop.text
        owner.get_by_role("link", name="Read the report").first.click()  # the room saw it end
        expect(owner.get_by_text("Stopped, partial record").first).to_be_visible()
        # the verdict card; the judge's text below it says it too since Wave 7 (row 7.5)
        expect(owner.get_by_text("No synthesis was written.", exact=True)).to_be_visible()
        expect(owner.get_by_text("The debate was stopped.").first).to_be_visible()
        expect(owner.get_by_text("The host stopped the debate.")).to_be_visible()

        old = archive(messages=[{"agent": "Ana", "content": HOSTILE, "round": 1, "stage": "opening",
                                 "resources": [{"url": "https://example.org/a", "title": "Source A"}]}],
                      conclusion={"content": "Adopt X in a trial.", "timestamp": "2026-01-02"})  # fmt: skip
        old["metadata"]["topic"] = "Imported question"
        old["config"]["agents"][0]["provider"] = "openrouter"
        path = tmp_path / "debate_1.json"
        path.write_text(json.dumps(old))
        code, report = import_archive(path, a.token, team, tmp_path)
        assert code == 0, report
        owner.goto(f"{base}/w/{team}/archive")
        expect(owner.get_by_role("heading", name="Archive", level=1)).to_be_visible()
        row = owner.get_by_role("row").filter(has_text="Imported question")
        expect(row.get_by_text("Imported", exact=True)).to_be_visible()
        row.get_by_role("link").click()
        expect(owner.get_by_text("Imported from openrouter")).to_be_visible()
        expect(owner.get_by_text("Adopt X in a trial.")).to_be_visible()
        owner.get_by_role("link", name=re.compile("^Transcript")).click()
        speech = owner.locator("article").filter(has_text="Ana")
        expect(speech.get_by_text("<img src=x onerror=alert(1)>", exact=False)).to_be_visible()
        assert (
            speech.locator("img").count() == 0
            and speech.locator("strong").text_content() == "Adopt"
        )
        assert speech.get_by_role("link").count() == 1  # the source; the javascript: link is text
        link = speech.get_by_role("link", name="Source A")
        assert link.get_attribute("rel") == "noopener noreferrer nofollow"

        owner.get_by_role("link", name="Archive").first.click()
        owner.get_by_role("button", name="Stopped, partial record").click()
        owner.get_by_placeholder("Search the topic").fill("adopt X")
        owner.get_by_placeholder("Search the topic").press("Enter")
        expect(owner).to_have_url(re.compile(r"status=stopped.*q=adopt"))
        owner.get_by_role("button", name="Delete").click()
        owner.get_by_role("dialog").get_by_role("button", name="Delete").click()
        # The empty words name the chip they are under: a finished debate may still exist.
        expect(owner.get_by_text("No stopped debate matches")).to_be_visible()
        assert api.get(f"/ad/v1/w/{team}/debates/{debate_id}").status_code == 404
        browser.close()
