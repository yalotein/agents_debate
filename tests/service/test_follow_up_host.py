"""A follow-up is the host's on every face (gate tier 2; I-044, ruling F86).

Design 20 lists ``debates.create`` with ``from_debate_id`` as a member capability; design 30
section 6.4, 32 section 7.6 and 33 section 7.7 give the follow-up to the host, as the web button
has been since the join row. The service refuses a member who is not a host of the parent (its
creator or a workspace owner) with ``HOST_REQUIRED``, the rule ``memory.publish`` uses, and the
registry carries the typed refusal to HTTP, the CLI and MCP alike.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid

import httpx

from agents_debate.i18n import catalogue
from tests import test_publish as fixture
from tests.service import support
from tests.service.support import join, new_team, person, serving
from tests.test_face_behaviour import cli_face, http_face, mcp_face
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [{k: s[k] for k in ("name", "stance", "kind")} for s in fixture.SEATS][:2]
FOLLOW_UP = {"topic": "Once more, with the open claims", "seats": SEATS}


def ended_debate(api, who, team: str) -> str:
    """A debate ``who`` made in ``team`` that ended with the scripted ledger of ``test_publish``."""
    topic = f"A four-day week? {uuid.uuid4().hex[:6]}"
    return support.ended(api, who, team, topic, fixture.SEATS, fixture.LEDGER, fixture.VERDICT)[0]


def test_a_member_who_is_not_a_host_cannot_start_a_follow_up_on_any_face(tmp_path):
    owner, host, member = person(), person(), person()
    team = new_team(owner)
    join(owner, team, host)
    join(owner, team, member)
    with serving() as url:
        api = httpx.Client(base_url=url)  # the seeding helper sends the host's own bearer
        parent = ended_debate(api, host, team)
        faces = {"http": http_face(url), "cli": cli_face(url, tmp_path), "mcp": mcp_face(url)}
        for name, face in faces.items():
            refused = face("debates.create", member, team, **FOLLOW_UP, from_debate_id=parent)
            assert refused == "HOST_REQUIRED", (name, refused)
            for who in (host, owner):  # the parent's creator, and a workspace owner
                made = face("debates.create", who, team, **FOLLOW_UP, from_debate_id=parent)
                assert (made["from_debate_id"], made["created_by"]) == (parent, who.user_id), (
                    name,
                    who.user_id,
                )
        # The refusal is the registry's typed error on each face: over HTTP a 403 envelope; on
        # the CLI, with no --json, one line and the exit code of HOST_REQUIRED.
        refused = httpx.post(
            f"{url}/ad/v1/w/{team}/debates",
            json={**FOLLOW_UP, "from_debate_id": parent},
            headers={"Authorization": f"Bearer {member.token}"},
            trust_env=False,
        )
        assert refused.status_code == 403, refused.text
        assert (refused.json()["error"]["code"], refused.json()["error"]["details"]) == (
            "HOST_REQUIRED",
            {},
        )
        words = catalogue("en")
        env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": member.token}
        env.pop("AGENTS_MEMORY_WORKSPACE_ID", None)
        done = subprocess.run(
            [
                sys.executable, "-m", "agents_debate", "--workspace", team, "debates", "create",
                FOLLOW_UP["topic"], "--seat", "Lin:support:claude_code", "--seat",
                "Omar:oppose:claude_code", "--from-debate-id", parent,
            ],  # fmt: skip
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
            stdin=subprocess.DEVNULL,
        )
        assert done.returncode == 5, done.stderr  # the exit code of HOST_REQUIRED
        lines = [line for line in done.stderr.splitlines() if line.strip()]
        assert lines == [
            words["error.HOST_REQUIRED.message"],
            words["error.HOST_REQUIRED.hint"],
        ], lines

        # A member still makes a debate of her own, and nothing else was made for her: her own
        # debates are that one, with no parent.
        own = faces["http"]("debates.create", member, team, **FOLLOW_UP)
        assert (own["from_debate_id"], own["created_by"]) == (None, member.user_id), own
        mine = faces["http"]("debates.list", member, team, mine=True)
        assert [row["id"] for row in mine["items"]] == [own["id"]], mine
