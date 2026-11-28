"""The join-row Check's helpers (``tests/web/test_join_live.py``): the flow and the states.

The flow drives real pages the way a member does. The host invites from Members > Invites and
types the question; the member opens the mailed link signed out, signs in to accept and lands in
the team; the host finishes the roster with the member on the human seat; the member waits in the
lobby and follows the host into the room, leaves the seat there and takes it again, then answers
each duty from the turn form.

The states are what ``capture`` and ``keyboard_walk`` (``test_two_browsers_live.py``) open: a
path and a ``prepare(page)`` that drives the open page into the state. A ``prepare`` goes by test
id, role and structure, never by a word: the states are captured in Chinese too.
"""

from __future__ import annotations

import re

import httpx
import pytest

from agents_debate.identity import Platform
from agents_debate.web_session import forward
from tests.service.support import PASSWORD, Person
from tests.tier2 import pace_sign_in
from tests.web.test_shell_live import sign_in

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect

SCREEN = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
SEAT = "Lin"  # the human seat's name in the roster the host builds


def dialog_description(page):
    """The sentence a reader gets as the open dialog's description (I-057)."""
    dialog = page.get_by_role("dialog")
    return page.locator(f"[id='{dialog.get_attribute('aria-describedby')}']")


def step_url(base: str, team: str, step: str, debate: str = "[^/]+") -> re.Pattern:
    """The page of a setup step (of any draft, or of ``debate``)."""
    return re.compile(rf"^{re.escape(base)}/w/{re.escape(team)}/debates/{debate}/setup/{step}$")


# The flow, in the two members' own browsers (English).


def opened(browser, base: str, email: str):
    """A member's browser, signed in."""
    page = browser.new_context(viewport=SCREEN).new_page()
    sign_in(page, base, email)
    expect(page).not_to_have_url(f"{base}/signin")
    return page


def signed_in_again(page, base: str, member: Person, path: str) -> None:
    """``member``'s browser signs in once more and comes back to ``path``. agents_memory keeps ten
    sessions per account, the newest ones, and one round of looks (``capture`` then
    ``keyboard_walk``) opens nine as the same member: after a second round as this member, the
    browser's own session is the oldest and is retired; the room then asks it to sign in again."""
    page.context.clear_cookies(name="ad_session")
    sign_in(page, base, member.email)
    expect(page).not_to_have_url(f"{base}/signin")
    page.goto(base + path)


def token(member: Person) -> str:
    """A fresh session token for ``member``, for calls made after a round of looks as this member
    (the token taken before it is the oldest session, the first the platform retires)."""
    pace_sign_in()
    _, session = forward(
        Platform(), "auth.login", body={"email": member.email, "password": PASSWORD}
    )
    return session["access_token"]


def invite(page, api: httpx.Client, base: str, team: str, emails: list[str]) -> list[dict]:
    """The host invites ``emails`` from Members > Invites, one result per address."""
    page.goto(f"{base}/w/{team}/members")
    page.get_by_role("tab", name="Invites").click()
    page.get_by_role("button", name="Invite people").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Emails or account ids").fill("\n".join(emails))
    dialog.get_by_role("button", name="Send the invites").click()
    expect(dialog.get_by_text("Invited", exact=True)).to_have_count(len(emails))
    dialog.get_by_role("button", name="Done").click()
    expect(page.get_by_test_id("invite-recipient")).to_have_count(len(emails))
    listed = api.get(f"/ad/v1/w/{team}/invites")
    assert listed.status_code == 200, listed.text
    return listed.json()["invites"]


def accept(browser, base: str, member: Person, invite_id: str, team: str):
    """The member opens the mailed link signed out, signs in to accept, lands in the team."""
    page = browser.new_context(viewport=SCREEN).new_page()
    page.goto(f"{base}/invites/{invite_id}")
    page.get_by_role("link", name="Sign in to accept").click()
    sign_in(page, None, member.email)
    expect(page.get_by_test_id("invite-details")).to_be_visible()
    page.get_by_role("button", name="Accept", exact=True).click()
    expect(page).to_have_url(f"{base}/w/{team}")
    return page


def ask(page, base: str, team: str, topic: str) -> str:
    """The host types the question in the workspace's box and goes on to the roster: the draft
    exists from here. Returns its id."""
    page.goto(f"{base}/w/{team}")
    page.get_by_placeholder("What should the debate decide?").fill(topic)
    page.locator("#question").press("Enter")
    expect(page.get_by_placeholder("State the question in one sentence.")).to_have_value(topic)
    page.get_by_role("button", name="Next: Roster").click()
    expect(page).to_have_url(step_url(base, team, "roster"))
    return page.url.split("/debates/")[1].split("/")[0]


def roster_rows_on_a_phone(page) -> None:
    """The roster step at 390px (K:WEB-3): each seat's name is whole on one line of its own, with
    the seat line taking the row, and the two buttons sit under the line, not beside it. The
    window is put back to the screen size after."""
    page.set_viewport_size(PHONE)
    rows = page.locator("li.row")
    expect(rows.first).to_be_visible()
    for i in range(rows.count()):
        row = rows.nth(i)
        name, line, buttons = row.locator(".name"), row.locator(".seat"), row.locator("button")
        box = name.evaluate(
            "el => ({ h: el.getBoundingClientRect().height, lh: parseFloat(getComputedStyle(el).lineHeight) })"
        )
        assert box["h"] <= box["lh"] + 1, (name.inner_text(), box)  # one line: not broken mid-word
        assert (
            buttons.first.evaluate("el => el.getBoundingClientRect().top")
            >= line.evaluate("el => el.getBoundingClientRect().bottom") - 1
        ), name.inner_text()
    page.set_viewport_size(SCREEN)


def roster(page, base: str, team: str, debate: str, holder: Person, rounds: int = 3) -> None:
    """On the roster step: a local agent, the human seat for ``holder`` and the judge; then the
    protocol and the review step, ready to start."""
    for name in ("Agent B", "Agent C"):
        page.get_by_role("button", name=f"Remove {name}").click()
    drawer = page.get_by_role("dialog")

    def seat(button: str, name: str) -> None:
        page.get_by_role("button", name=button, exact=True).click()
        expect(drawer).to_be_visible()
        drawer.get_by_label("Display name").fill(name)

    seat("Edit Agent A", "Ana")
    drawer.get_by_role("button", name="Save the seat").click()
    expect(drawer).to_have_count(0)
    seat("Human seat", SEAT)
    drawer.get_by_role("button", name="Oppose", exact=True).click()
    who = drawer.get_by_label("Who takes this seat")
    expect(who.locator(f"option[value='{holder.user_id}']")).to_have_count(1)
    who.select_option(holder.user_id)
    drawer.get_by_role("button", name="Save the seat").click()
    expect(drawer).to_have_count(0)
    page.get_by_role("button", name="Next: Protocol").click()
    expect(page).to_have_url(step_url(base, team, "protocol", debate))
    fewer = page.get_by_role("button", name="One round fewer")
    for _ in range(5 - rounds):  # the protocol starts at the default of five rounds
        fewer.click()
    page.get_by_label("On for agent seats").uncheck()
    page.get_by_role("button", name="Next: Review").click()
    expect(page.get_by_text("Ready to start.", exact=True)).to_be_visible()


def lobby(page, base: str, team: str, debate: str, host) -> None:
    """The member opens the review step; the host's page lists the member as here."""
    page.goto(f"{base}/w/{team}/debates/{debate}/setup/review")
    expect(page.get_by_text("Waiting for the host to start", exact=False)).to_be_visible()
    expect(host.get_by_test_id(f"lobby-seat-status-{SEAT}")).to_have_text("(here)")


def connected(page) -> None:
    expect(page.get_by_test_id("connection")).to_have_text("Connected")


def start(base: str, team: str, debate: str, host, member) -> None:
    """The host starts the debate; both browsers are in the room, connected."""
    host.get_by_role("button", name="Start the debate").click()
    for page in (host, member):
        expect(page).to_have_url(f"{base}/w/{team}/debates/{debate}/room")
        connected(page)


def seat_taken(page, take: bool) -> None:
    """In the People panel: take the open human seat, or leave it (its event confirms)."""
    ledger("people")(page)
    row = page.get_by_test_id(f"seat-{SEAT}")
    row.get_by_role("button", name="Take this seat" if take else "Leave the seat").click()
    expect(row.get_by_role("button", name="Leave the seat" if take else "Take this seat")).to_be_visible()  # fmt: skip


#: Run in the page before Submit: the page itself records that the editor showed its "Sent" line
#: (``data-ad-join-sent`` on the body). The room drops the form, that line included, as soon as the
#: stream brings the speech back, and the runner stores a submitted speech any time in the second
#: after Submit (it reads the turn once a second). A line that lives a few milliseconds falls
#: between two looks of a retrying assertion, so a look that misses it says nothing.
SENT_NOTICE = """() => {
  const notice = 'Sent. It appears in the stream';
  const shown = () => {
    const editor = document.querySelector('.editor');
    return Boolean(editor && editor.textContent.includes(notice) && editor.getClientRects().length);
  };
  const watch = new MutationObserver(() => {
    if (shown()) {
      document.body.dataset.adJoinSent = 'true';
      watch.disconnect();
    }
  });
  document.body.dataset.adJoinSent = String(shown());
  watch.observe(document.body, { childList: true, subtree: true, characterData: true });
}"""


def speak(
    page,
    prose: str,
    *,
    answer: dict[str, str] | None = None,
    move: dict[str, tuple[str, str]] | None = None,
    reply: tuple[str, str] | None = None,
    claim: str | None = None,
    would_change: str | None = None,
) -> None:
    """The human seat's turn from the form: Start writing, the fields that are given, Submit.

    ``answer`` is a duty's answer by question label; ``move`` is an attacked claim's move and
    summary by claim label; ``reply`` answers a claim nobody made this seat answer; ``claim`` is a
    new claim; ``would_change`` is what would change the seat's mind.
    """
    page.locator(".editor button.btn-primary").click()
    expect(page.locator("#human-speech-prose")).to_be_visible()
    for label, text in (answer or {}).items():
        page.locator(f"#duty-question-{label}").fill(text)
    for label, (kind, text) in (move or {}).items():
        page.locator(f"#duty-move-{label}-{kind}").check()
        page.locator(f"#duty-claim-{label}").fill(text)
    page.locator("#human-speech-prose").fill(prose)
    if claim:
        page.get_by_role("button", name="Add claim").click()
        page.locator("#claim-text-0").fill(claim)
    if reply:
        page.get_by_role("button", name="Reply to claim").click()
        page.locator("#extra-reply-claim-0").select_option(reply[0])
        page.locator("#extra-move-0-rebut").check()
        page.locator("#extra-reply-text-0").fill(reply[1])
    if would_change is not None:
        page.locator("#human-would-change").fill(would_change)
    page.evaluate(SENT_NOTICE)
    page.locator(".editor").get_by_role("button", name="Submit", exact=True).click()
    expect(page.locator("body")).to_have_attribute("data-ad-join-sent", "true")  # the Sent line


def in_order(page, sentences: list[str]) -> None:
    """The stream shows each of ``sentences``, each in a speech of its own, in this order.

    By text content, not ``innerText`` (NEW-699): the stream's items are ``content-visibility:
    auto``, and the browser paints an item's contents in the frame after the item arrives, not when
    it lands; until then, and again once it is far from the window, a speech has an empty
    ``innerText`` though its text is in the DOM. Each sentence lies within one line of its speech,
    where the two are the same words.
    """
    texts = page.locator("article.speech").all_text_contents()
    places = [
        next((i for i, text in enumerate(texts) if sentence in text), None)
        for sentence in sentences
    ]
    assert None not in places, (places, texts)
    assert places == sorted(set(places)), places


# The states: a ``prepare(page)`` drives the open page into them.


def ledger(name: str):
    """A tab of the ledger panel (the narrow switch first, where the panel starts hidden)."""

    def open(page) -> None:
        expect(page.locator(".layout")).to_be_visible()
        switch = page.locator(".segmented.switch button").nth(1)
        narrow = switch.is_visible()  # below 1024px: one column at a time
        if narrow:
            switch.click()
        page.locator(f"#ledger-tab-{name}").click()
        expect(page.locator(f"#ledger-panel-{name}")).to_be_visible()
        # Where one column is shown at a time the composer goes with the stream, so the tab's list is
        # not under it (design 32 line 324); both columns are shown from 1024px, composer included.
        dock = page.locator(".dock")
        if narrow:
            expect(dock).to_be_hidden()
        else:
            expect(dock).to_be_visible()

    return open


def catch_up(page) -> None:
    """A late joiner's room, opened at the live end: the catch-up card is on the first screen,
    over the stream, until the reader's own scroll dismisses it."""
    card = page.get_by_test_id("catchup-card")
    expect(card).to_be_visible()
    expect(card).to_be_in_viewport()


def stop_dialog(page) -> None:
    """The host's Stop, its confirm dialog open."""
    expect(page.locator(".layout")).to_be_visible()
    stop = page.locator(".bar-controls .btn-danger")
    if stop.is_visible():
        stop.click()
    else:  # 640px and narrower: the bar's controls live in the overflow menu
        page.get_by_test_id("room-overflow-trigger").click()
        page.get_by_test_id("menu-stop").click()
    expect(page.get_by_role("dialog")).to_be_visible()


def turn_form(page) -> None:
    """The human seat's turn, started: the form with its duties."""
    start_writing = page.locator(".editor button.btn-primary")
    expect(start_writing).to_be_visible()
    start_writing.click()
    expect(page.locator("#human-speech-prose")).to_be_visible()


def sign_in_dialog(base: str):
    """The room after the server ended this browser's session: a write is refused and the sign-in
    dialog opens over the room. Last state of its list: the page's session is gone."""

    def open(page) -> None:
        expect(page.locator(".composer form")).to_be_visible()
        token = next(c["value"] for c in page.context.cookies() if c["name"] == "ad_session")
        ended = httpx.delete(
            f"{base}/ad/v1/auth/session",
            headers={"Authorization": f"Bearer {token}", "X-AD-Client": "web"},
        )
        assert ended.status_code == 204, ended.status_code
        page.locator(".composer textarea").fill("Is the end-to-end layer next?")
        page.locator(".composer button[type=submit]").click()
        expect(page.get_by_test_id("room-signin-form")).to_be_visible()

    return open


def publish_dialog(page) -> None:
    """The result's Publish to memory, its dialog open (nothing published yet)."""
    page.get_by_test_id("publish-memory-btn").click()
    expect(page.get_by_test_id("publish-submit")).to_be_visible()


def publish_state(report: str) -> dict:
    """The publish dialog on the result that is not published yet, as the host sees it: the button
    is the host's and leaves once the result is published."""
    return {"join-publish-dialog": (report, publish_dialog)}


def invites_tab(page) -> None:
    """Members > Invites: the invites still pending."""
    page.get_by_role("tab").nth(1).click()
    expect(page.get_by_test_id("invite-recipient").first).to_be_visible()


def follow_up_banner(page) -> None:
    """A follow-up begun from the result: the banner names the parent debate above the steps."""
    expect(page.get_by_test_id("followup-banner")).to_be_visible()


def follow_up_form(page) -> None:
    """A follow-up begun from the result: "Start follow-up debate" opens the follow-up dialog
    (I-040), whose "Edit before starting" opens the create flow with the brief filled."""
    page.get_by_test_id("start-followup-btn").click()
    page.get_by_test_id("followup-edit").click()
    follow_up_banner(page)


def live_states(base: str, room: str) -> dict:
    """The running room as the host comes to it late: the catch-up card, each ledger tab, the stop
    dialog, the sign-in dialog."""
    return {
        "join-catch-up": (room, catch_up),
        "join-ledger-claims": (room, ledger("claims")),
        "join-ledger-evidence": (room, ledger("evidence")),
        "join-ledger-questions": (room, ledger("questions")),
        "join-ledger-people": (room, ledger("people")),
        "join-ledger-memory": (room, ledger("memory")),
        "join-stop-dialog": (room, stop_dialog),
        "join-signin-dialog": (room, sign_in_dialog(base)),
    }  # fmt: skip


def turn_form_state(room: str, duty: str) -> dict:
    """The human seat's form while its turn is offered, on the duty it carries (``question`` or
    ``claim``). Each of its contexts claims the turn and lets it go: the member's own browser
    claims the turn afterwards and holds the token that counts."""
    return {f"join-turn-form-{duty}": (room, turn_form)}


def follow_up_states(team: str, debate: str, follow_up: str) -> dict:
    """A follow-up begun from the result: its first step with the banner of the parent debate, and
    the review step of the draft it becomes, while it can still be started."""
    return {
        "join-follow-up-new": (f"/w/{team}/debates/new?from={debate}", follow_up_banner),
        "join-follow-up-review": f"/w/{team}/debates/{follow_up}/setup/review",
    }  # fmt: skip


def ended_states(team: str, debate: str, follow_up: str) -> dict:
    """The published result with its tabs, the started follow-up's room on the Memory tab, the
    invites panel, the keys page, the Integrations page."""
    one = f"/w/{team}/debates/{debate}"
    later = f"/w/{team}/debates/{follow_up}"
    return {
        "join-result": f"{one}/report",
        "join-result-claims": f"{one}/claims",
        "join-result-evidence": f"{one}/evidence",
        "join-result-transcript": f"{one}/transcript",
        "join-result-memory": f"{one}/memory",
        "join-follow-up-room-memory": (f"{later}/room", ledger("memory")),
        "join-invites": (f"/w/{team}/members", invites_tab),
        "join-keys": "/account/keys",
        "join-integrations": f"/w/{team}/integrations/feishu",
    }  # fmt: skip


def guest_states(invite_id: str) -> dict:
    """The accept-invite page as the one invited sees it, signed in: the details before Accept."""
    return {"join-accept-invite": f"/invites/{invite_id}"}
