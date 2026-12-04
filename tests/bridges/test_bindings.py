"""The three bridge calls through the HTTP face on real services (join row J.9; design 12 section 7, ruling F65).

``tests/bridges/test_feishu_bridge_live.py`` covers an owner's bind and list on its way to the live check.
What it leaves out is here, in the shape the Integrations page calls them. A member is refused by each of
the three, ``bridges.list`` included: the bindings are an owner's to read, so the page never asks a
member's browser for them. An owner's unbind answers 204 and the sender is gone; unbinding what is not
bound is NOT_FOUND for a binding; a second bind of one sender replaces the first and an empty name is the
account id; a bad id is a field error; a workspace lists only its own bindings; each change is audited.
Gate tier 2 only.
"""

import httpx

from tests.service.support import join, new_team, person, serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def audit(team: str) -> list[tuple]:
    from tests.runner.support import one

    return one(
        "SELECT array_agg(action ORDER BY id) FROM agents_debate.audit_log"
        " WHERE tenant = %s AND action LIKE 'bridge.%%'",
        team,
    )[0]


def test_a_member_is_refused_by_all_three_and_an_owner_binds_lists_and_unbinds():
    a, b, bridge, other = person(), person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    join(a, team, bridge)
    elsewhere = new_team(other)
    with serving() as url:
        base = f"{url}/ad/v1/w/{team}"
        rows = f"{base}/bridges/feishu/bindings"
        body = {"user_id": b.user_id, "bridge_user_id": bridge.user_id, "name": "Bea"}  # fmt: skip

        # A member: refused by each of the three calls, and nothing was written.
        for answer in (
            httpx.get(rows, headers=auth(b.token), timeout=30),
            httpx.put(f"{rows}/ou_bea", headers=auth(b.token), json=body, timeout=30),
            httpx.delete(f"{rows}/ou_bea", headers=auth(b.token), timeout=30),
        ):
            assert answer.status_code == 403, answer.text
            assert answer.json()["error"]["code"] == "OWNER_REQUIRED"
        assert httpx.get(rows, headers=auth(a.token), timeout=30).json() == {"items": []}
        assert audit(team) is None

        # An owner binds: the row carries what the page shows, and no secret.
        bound = httpx.put(f"{rows}/ou_bea", headers=auth(a.token), json=body, timeout=30)
        assert bound.status_code == 200, bound.text
        row = bound.json()
        assert row["channel"] == "feishu" and row["external_id"] == "ou_bea"
        assert row["user_id"] == b.user_id and row["bridge_user_id"] == bridge.user_id
        assert row["display_name"] == "Bea" and row["created_by"] == a.user_id
        assert row["created_at"] and set(row) == {
            "channel", "external_id", "user_id", "bridge_user_id", "display_name", "created_by",
            "created_at",
        }  # fmt: skip
        listed = httpx.get(rows, headers=auth(a.token), timeout=30)
        assert listed.status_code == 200 and listed.json() == {"items": [row]}

        # Another workspace's owner sees none of it, even for the same sender id.
        stranger = httpx.put(
            f"{url}/ad/v1/w/{elsewhere}/bridges/feishu/bindings/ou_bea", headers=auth(other.token),
            json={"user_id": other.user_id, "bridge_user_id": other.user_id}, timeout=30,
        )  # fmt: skip
        assert stranger.status_code == 200, stranger.text
        assert [i["bridge_user_id"] for i in httpx.get(
            f"{url}/ad/v1/w/{elsewhere}/bridges/feishu/bindings", headers=auth(other.token),
            timeout=30).json()["items"]] == [other.user_id]  # fmt: skip
        assert [i["bridge_user_id"] for i in httpx.get(rows, headers=auth(a.token),
                                                      timeout=30).json()["items"]] == [bridge.user_id]  # fmt: skip

        # Unbind: 204 with no body, the row is gone, and a second unbind names what it could not find.
        gone = httpx.delete(f"{rows}/ou_bea", headers=auth(a.token), timeout=30)
        assert gone.status_code == 204 and gone.content == b""
        assert httpx.get(rows, headers=auth(a.token), timeout=30).json() == {"items": []}
        again = httpx.delete(f"{rows}/ou_bea", headers=auth(a.token), timeout=30)
        assert again.status_code == 404, again.text
        assert again.json()["error"]["code"] == "NOT_FOUND"
        assert again.json()["error"]["details"]["object"] == "binding"
        assert audit(team) == ["bridge.bound", "bridge.unbound"]


def test_a_second_bind_replaces_the_first_and_the_servers_field_errors_name_the_field():
    a, b, bridge = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    join(a, team, bridge)
    with serving() as url:
        rows = f"{url}/ad/v1/w/{team}/bridges/feishu/bindings"
        first = httpx.put(f"{rows}/ou_bea", headers=auth(a.token), timeout=30,
                          json={"user_id": a.user_id, "bridge_user_id": bridge.user_id,
                                "name": "First"})  # fmt: skip
        assert first.status_code == 200, first.text
        second = httpx.put(f"{rows}/ou_bea", headers=auth(a.token), timeout=30,
                           json={"user_id": b.user_id, "bridge_user_id": bridge.user_id,
                                 "name": None})  # fmt: skip
        assert second.status_code == 200, second.text
        rows_now = httpx.get(rows, headers=auth(a.token), timeout=30).json()["items"]
        assert rows_now == [second.json()]
        assert rows_now[0]["user_id"] == b.user_id
        assert rows_now[0]["display_name"] == b.user_id  # no name: the account it speaks as
        assert audit(team) == ["bridge.bound", "bridge.bound"]

        empty_name = httpx.put(f"{rows}/ou_bea", headers=auth(a.token), timeout=30,
                               json={"user_id": b.user_id, "bridge_user_id": bridge.user_id,
                                     "name": ""})  # fmt: skip
        assert empty_name.status_code == 400, empty_name.text
        assert empty_name.json()["error"]["details"]["fields"] == [
            {"field": "name", "reason": "too_short"},
        ]
        not_an_id = httpx.put(f"{rows}/ou%20bea", headers=auth(a.token), timeout=30, json={
            "user_id": b.user_id, "bridge_user_id": bridge.user_id})  # fmt: skip
        assert not_an_id.status_code == 400, not_an_id.text
        assert not_an_id.json()["error"]["code"] == "VALIDATION_ERROR"
        assert not_an_id.json()["error"]["details"]["fields"] == [
            {"field": "external_id", "reason": "invalid"},
        ]
        assert httpx.get(rows, headers=auth(a.token), timeout=30).json()["items"] == rows_now
