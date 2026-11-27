"""One scripted debate on real services, then a search for every credential it used.

Design 12 section 6 ends with this check and names ``tests/security/test_no_secret_leaks.py``,
which holds unit cases alone (R3 fixes:ADFIX-3-4): the search is this file's, and needs the
services. One scripted debate runs with marker values as bearer, seat token (the connected
agent's credential) and role password; then every event payload, the engine snapshot, both
exports (the result document and its markdown), the audit log and the captured log output are
searched for the markers. The markers are this test's own live credentials, read at run time
and written nowhere: two members' sessions, a seat token minted through the API, and the
store's connection strings with their role passwords. Nothing prints them: a failure names
the store that held one. Gate tier 2 only.
"""

import logging
import os
import signal
import time
from urllib.parse import unquote, urlsplit

from tests.integration.test_connected_seats import agent_with_token, answer, auth, take
from tests.runner.support import events, fake_cli, start_runner, status
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

#: Every table of the workspace, read whole as text: the event payloads and the audit log's
#: details with them, and the engine snapshot on the debate's row.
TABLES = (
    "debates",
    "seats",
    "events",
    "audit_log",
    "turns",
    "interventions",
    "agents",
    "seat_tokens",
    "results",
    "claims",
    "replies",
    "questions",
    "blind_spots",
    "bridge_bindings",
)
DSNS = ("AD_DSN", "AD_RUNNER_DSN", "AD_MIGRATE_DSN")


#: A shorter value would be found in any text (a date, an id): it is no marker.
SHORTEST = 12


def markers_of(*tokens: str) -> frozenset[str]:
    """The credentials in play: ``tokens`` (two sessions and a seat token) and, for each store
    DSN the gate exported, the connection string and the role password inside it."""
    found = set(tokens)
    for name in DSNS:
        dsn = os.environ.get(name, "")
        password = unquote(urlsplit(dsn).password or "") if dsn else ""
        found.update({dsn, password})
    return frozenset(m for m in found if len(m) >= SHORTEST)


def holding(texts, markers: frozenset[str]) -> bool:
    """Whether any of ``texts`` holds a marker; the answer says nothing of the marker."""
    return any(marker in text for text in texts for marker in markers)


def test_one_scripted_debate_leaves_none_of_its_credentials_in_its_stores_or_logs(
    room, tmp_path, caplog
):
    api, a, b, team = room
    seat = agent_with_token(api, a, team, "leak-box")
    markers = markers_of(a.token, b.token, seat)
    assert {a.token, b.token, seat} <= markers
    body = {
        "topic": "Who keeps a credential to themselves?",
        "start": True,
        "seats": [{"name": "Ada", "stance": "support", "kind": "connected", "agent": "leak-box"},
                  {"name": "Bo", "stance": "oppose", "kind": "human"}],
        "config": {"rounds": 3, "web_search": False},  # 3 is the least the service takes
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    debate, human = made["id"], next(s for s in made["seats"] if s["name"] == "Bo")
    given = api.put(f"/ad/v1/w/{team}/debates/{debate}/seats/{human['id']}/assignee",
                    json={"user_id": b.user_id}, headers=auth(a.token))  # fmt: skip
    assert given.status_code == 200, "the host could not give the human seat"

    caplog.set_level(logging.DEBUG)  # the API's own records, taken before its filter
    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    try:
        deadline = time.monotonic() + 240
        while status(debate)[0] != "completed":
            assert time.monotonic() < deadline, "the debate did not end in time"
            mine = take(api, team, seat, wait_s=2)
            if mine.status_code == 200:
                said = answer(api, team, seat, mine.json(), "A seat keeps its token to itself.")
                assert said.status_code == 200, "the connected seat's speech was refused"
            hers = take(api, team, b.token, debate_id=debate)
            if hers.status_code == 200:
                said = answer(
                    api, team, b.token, hers.json(), "A person keeps a session to themself."
                )
                assert said.status_code == 200, "the human seat's speech was refused"
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)
    assert status(debate) == ("completed", "max_rounds") and events(debate, "speech.accepted") >= 2

    exported = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(a.token))
    assert exported.status_code == 200 and exported.json()["markdown"], "no result to search"
    with connect("owner") as conn:  # the store's rows of the workspace, each table as text
        rows = {
            table: [
                text
                for (text,) in conn.execute(
                    f"SELECT t::text FROM agents_debate.{table} t WHERE tenant = %s", (team,)
                )
            ]
            for table in TABLES
        }
    assert len(rows["events"]) >= 4 and rows["audit_log"], "nothing stored to search"
    captured = {
        "result.get": [exported.text],  # the document, with its markdown
        "the runner's log": [(tmp_path / "runner.log").read_text(errors="replace")],
        "the API's log": [caplog.text],
    }
    held = [name for name, texts in {**rows, **captured}.items() if holding(texts, markers)]
    assert held == [], f"markers found in: {held}"
