"""Two capabilities the frontend rulings need (design 35 B3 and B6), on every face.

Gate tier 2: real agents_memory, Postgres and one AD API. B3: ``members.remove`` with the
caller's own id leaves the workspace, for a member too; someone else's id still needs an
owner, and the last owner cannot leave. B6: ``debates.list`` takes ``q``, "the topic contains
this text" in any case, with ``%`` and ``_`` as plain text; HTTP, CLI and MCP list the same rows.
"""

from __future__ import annotations

from agents_debate.service.registry import BY_ID
from tests.service.support import join, new_team, person, serving
from tests.test_face_behaviour import SEATS, cli_face, http_face, mcp_face
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def test_a_member_leaves_by_their_own_id_on_http_and_the_cli(tmp_path):
    a, b, c, d = person(), person(), person(), person()
    team = new_team(a)
    for member in (b, c, d):
        join(a, team, member)
    assert BY_ID["members.remove"].mcp is None  # identity administration is never a tool
    with serving() as url:
        http, cli, mcp = http_face(url), cli_face(url, tmp_path), mcp_face(url)
        assert http("members.remove", b, team, user_id=c.user_id) == "OWNER_REQUIRED"
        assert http("members.remove", b, team, user_id=b.user_id) is None
        assert cli("members.remove", c, team, user_id=c.user_id) is None
        assert mcp("members.remove", d, team, user_id=d.user_id) == "NOT_FOUND"
        for gone in (b, c):
            assert http("members.list", gone, team) == "WORKSPACE_NOT_AVAILABLE"
        left = http("members.list", a, team)
        assert {row["user_id"] for row in left["members"]} == {a.user_id, d.user_id}, left
        assert http("members.remove", a, team, user_id=a.user_id) == "LAST_OWNER"


def test_the_debate_list_searches_the_topic_on_every_face(tmp_path):
    a = person()
    team = new_team(a)
    with serving() as url:
        faces = {"http": http_face(url), "cli": cli_face(url, tmp_path), "mcp": mcp_face(url)}
        make = faces["http"]
        topics = ("Move the API to Rust?", "Is rust ready for us", "Reach 100% test_coverage?")
        made = {t: make("debates.create", a, team, topic=t, seats=SEATS)["id"] for t in topics}
        for q, want in (("RUST", topics[:2]), ("100%", topics[2:]), ("_", topics[2:]),
                        ("%", topics[2:]), ("nothing like it", ())):  # fmt: skip
            pages = {name: face("debates.list", a, team, q=q) for name, face in faces.items()}
            assert pages["http"] == pages["cli"] == pages["mcp"], q
            assert {row["id"] for row in pages["http"]["items"]} == {made[t] for t in want}, q
        assert make("debates.list", a, team, q="") == "VALIDATION_ERROR"


def test_the_member_list_pages_like_every_list(tmp_path):
    """Row 6.1: agents_memory pages the roster at 50, so ``members.list`` takes ``limit`` and
    ``cursor`` (before, the 51st member was on no face and no page)."""
    a, b, c = person(), person(), person()
    team = new_team(a)
    for member in (b, c):
        join(a, team, member)
    with serving() as url:
        http, cli = http_face(url), cli_face(url, tmp_path)
        first = http("members.list", a, team, limit=2)
        assert len(first["members"]) == 2 and first["next_cursor"], first
        rest = cli("members.list", a, team, limit=2, cursor=first["next_cursor"])
        assert rest["next_cursor"] is None
        seen = {row["user_id"] for row in first["members"] + rest["members"]}
        assert seen == {a.user_id, b.user_id, c.user_id}
