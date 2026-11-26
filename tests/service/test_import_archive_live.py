"""``agents-debate import-archive`` on real services (gate tier 2; plan row 4.7).

Old archives become ended debates in the chosen workspace and every face lists them; the same
archive imported twice, by anyone in the workspace, is one debate; the archive's text is stored
as data; only a member can import into a team.
"""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime

import anyio
import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from tests.service.support import join, new_team, person, serving
from tests.service.test_debates_live import mcp_list
from tests.store.support import connect
from tests.test_import_archive import HOSTILE, archive
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def import_archive(path, token, workspace, home) -> tuple[int, dict]:
    env = {**os.environ, "HOME": str(home), "AGENTS_MEMORY_API_KEY": token or ""}
    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", "--json", "--workspace", workspace,
         "import-archive", str(path)],
        capture_output=True, text=True, timeout=60, env=env,
    )  # fmt: skip
    return done.returncode, json.loads(done.stdout)


def test_archives_become_ended_debates_once_on_every_face(api, tmp_path):
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    folder = tmp_path / "outputs"
    folder.mkdir()
    (folder / "debate_1.json").write_text(json.dumps(archive(metadata={
        "topic": HOSTILE, "status": "completed", "total_rounds": 3,
        "start_time": "2026-01-02T03:04:05+00:00", "end_time": "2026-01-02T04:00:00+00:00",
    })))  # fmt: skip
    (folder / "debate_2.json").write_text(json.dumps(archive(schema_version=99)))

    code, report = import_archive(folder, a.token, team, tmp_path)
    assert code == 3  # one file was skipped
    assert report["skipped"] == [{"file": "debate_2.json", "reason": "unsupported"}]
    [imported] = report["imported"]
    debate_id = imported["debate_id"]
    for who in (a, b):  # again, by the host and by another member: the same debate
        code, again = import_archive(folder / "debate_1.json", who.token, team, tmp_path)
        assert (code, again["imported"], again["existing"]) == (0, [], [imported])

    headers = {"Authorization": f"Bearer {b.token}"}
    listed = api.get(f"/ad/v1/w/{team}/debates", headers=headers).json()
    assert [(d["id"], d["status"], d["topic"]) for d in listed["items"]] == [
        (debate_id, "completed", HOSTILE)
    ]
    assert listed["items"][0]["created_by"] == a.user_id
    created = datetime.fromisoformat(listed["items"][0]["created_at"])
    assert created == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    debate = api.get(f"/ad/v1/w/{team}/debates/{debate_id}", headers=headers).json()
    assert (debate["round"], debate["last_seq"], debate["ended_at"] is not None) == (3, 2, True)
    assert [(s["name"], s["kind"], s["imported_provider"]) for s in debate["seats"]] == [
        ("Ana", "claude_code", "claude_code"), ("Ben", "codex", "codex"), ("Kim", "human", None),
    ]  # fmt: skip
    assert debate["imported"] and listed["items"][0]["imported"]  # the history says "imported"

    with serving() as url:
        env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": b.token}
        done = subprocess.run(
            [sys.executable, "-m", "agents_debate", "--json", "--workspace", team, "debates", "list"],
            capture_output=True, text=True, timeout=60, env=env,
        )  # fmt: skip
        _, by_mcp = anyio.run(mcp_list, url, b.token, team)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == listed == by_mcp

    with connect("owner") as conn:
        events = conn.execute(
            "SELECT e.seq, e.type, e.actor_kind, s.name, e.payload->>'text'"
            " FROM agents_debate.events e LEFT JOIN agents_debate.seats s ON s.id = e.seat_id"
            " WHERE e.debate_id = %s ORDER BY e.seq",
            (debate_id,),
        ).fetchall()
        tables = conn.execute(
            "SELECT count(*) FROM pg_tables WHERE schemaname = 'agents_debate'"
            " AND tablename = 'debates'"
        ).fetchone()
    assert events == [
        (1, "debate.imported", "user", None, None),
        (2, "speech.imported", "seat", "Ana", HOSTILE),
    ]
    assert tables == (1,)


def test_the_list_takes_an_imported_verdicts_confidence_only_when_it_is_a_number(api, tmp_path):
    """K:SVC-6: an old archive's synthesis is whatever its file said. One whose confidence is not a
    JSON number is listed with its verdict and no confidence, beside one whose is a number: before,
    the one word failed the list of the whole workspace."""
    a = person()
    team = new_team(a)
    said = [("high", None), ("0.7", None), (True, None), (0.7, 0.7)]
    for n, (confidence, _) in enumerate(said, 1):
        meta = {**archive()["metadata"], "topic": f"Option {n}?"}
        synthesis = {
            "decided": True,
            "recommendation": f"Adopt option {n}.",
            "confidence": confidence,
        }
        (tmp_path / f"debate_{n}.json").write_text(json.dumps(archive(metadata=meta, synthesis=synthesis)))  # fmt: skip
    code, report = import_archive(tmp_path, a.token, team, tmp_path)
    assert code == 0, report
    listed = api.get(f"/ad/v1/w/{team}/debates", headers={"Authorization": f"Bearer {a.token}"})
    assert listed.status_code == 200, listed.text
    assert {d["topic"]: d["verdict"] for d in listed.json()["items"]} == {
        f"Option {n}?": {"recommendation": f"Adopt option {n}.", "confidence": kept}
        for n, (_, kept) in enumerate(said, 1)
    }  # fmt: skip


def test_only_a_signed_in_member_imports_into_a_team(tmp_path):
    a, c = person(), person()
    team = new_team(a)
    path = tmp_path / "debate_1.json"
    path.write_text(json.dumps(archive()))
    code, body = import_archive(path, c.token, team, tmp_path)
    assert (code, body["error"]["code"]) == (6, "WORKSPACE_NOT_AVAILABLE")
    code, body = import_archive(path, None, team, tmp_path)
    assert (code, body["error"]["code"]) == (5, "UNAUTHORIZED")
    with connect("owner") as conn:
        row = conn.execute(
            "SELECT count(*) FROM agents_debate.debates WHERE tenant = %s", (team,)
        ).fetchone()
    assert row == (0,)
