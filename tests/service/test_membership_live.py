"""Membership is checked live: a removed member's next request fails with no restart.

The Wave 4 check, on the real agents_memory platform and Postgres (gate tier 2). Identity is
cached 30 s (design 12 TB2) but membership is not: the database gate ``ad_set_context`` asks
``am_member_role`` on every transaction. Here B's identity stays cached while A removes B
through AD's pass-through, and B's very next transaction is refused.

The bound of the lookup cache (NEW-254), pinned here: ``members.list`` and ``workspaces.list``
are cached 30 s per credential, and only a change made through AD drops them. A removal made in
agents_memory itself leaves the cache as it was: the roster is not answered, because
``members.list`` passes the store gate on every call; the workspace list is, for at most those
30 seconds, and it opens nothing, since the gate refuses B in that team at once.
"""

import pytest
from psycopg import errors

from agents_debate.errors import AmError, ApiError
from agents_debate.identity import Platform, workspace_of
from agents_debate.service import context, debates, identity
from agents_debate.service.registry import BY_ID
from agents_debate.web_session import forward
from tests.service.support import join, new_team, person
from tests.store.support import connect, gate
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def as_member(cap_id: str, api: Platform, who, team: str):
    return context.run(
        BY_ID[cap_id], identity.Page(), platform=api, bearer=who.token, workspace=team,
        lang="en", request_id="req-membership",
    )  # fmt: skip


def test_a_removed_member_is_refused_on_the_next_request():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    api = Platform()  # one long-lived API process: its identity cache survives the removal
    sent: list[str] = []
    api.http.hooks["response"].append(lambda r, *args, **kw: sent.append(r.request.path_url))

    def request_as_b() -> str:
        principal = api.principal(b.token)
        with connect("AD_DSN") as conn:
            return gate(conn, workspace_of(principal, team), principal.user_id)

    assert request_as_b() == "member"
    status, _ = forward(
        api, "members.remove", bearer=a.token, path={"ws": team, "user_id": b.user_id}
    )
    assert status == 204
    with pytest.raises(errors.InsufficientPrivilege):
        request_as_b()
    assert sent.count("/am/v1/me") == 1  # B was still cached: the database said no
    # AM agrees, and its code passes through unchanged.
    with pytest.raises(AmError) as caught:
        forward(api, "members.list", bearer=b.token, path={"ws": team})
    assert caught.value.code == "WORKSPACE_NOT_AVAILABLE"


def test_a_member_removed_in_agents_memory_itself_is_refused_before_the_cached_roster():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    api = Platform()  # one long-lived API process: its lookup cache survives what follows
    roster = as_member("members.list", api, b, team).members
    assert sorted(m["user_id"] for m in roster) == sorted([a.user_id, b.user_id])
    # agents_memory's own route, as its CLI or Workbench calls it: AD's invalidation never runs.
    assert api.call("DELETE", f"/teams/{team}/members/{b.user_id}", bearer=a.token)[0] == 204

    with pytest.raises(ApiError) as caught:
        as_member("members.list", api, b, team)
    assert caught.value.code == "WORKSPACE_NOT_AVAILABLE"  # the gate, not agents_memory
    # The roster is still in the cache; it was the store gate that answered first.
    assert api.lookup_get(b.token, "members.list", team, {"limit": 50})[0] == 200
    # The workspace list is the one answer that stays behind for at most the cache's life: it
    # opens nothing, because the gate refuses B's next call in that team at once.
    with pytest.raises(ApiError) as refused:
        context.run(
            BY_ID["debates.list"], debates.ListRequest(), platform=api, bearer=b.token,
            workspace=team, lang="en", request_id="req-debates",
        )  # fmt: skip
    assert refused.value.code == "WORKSPACE_NOT_AVAILABLE"
